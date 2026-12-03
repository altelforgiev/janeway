"""Aggregation for the geography map. Returns plain dicts, never IP addresses.

Two sources:
  visits - src/metrics/map_stats_archive.jsonl (site visits, with IP/ASN/city)
  reads  - metrics.ArticleAccess (article views/downloads; country only)

The public view only ever gets country counts (unique readers, bots/VPN/
hosting/relays excluded, small numbers merged into "Other"). Everything else
is built only when the caller was authorised as an editor by the view.
"""
import json
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone as dt_timezone

from django.conf import settings
from django.utils import timezone

from . import classify
from .plugin_settings import PUBLIC_MIN_COUNT

ARCHIVE_NAME = "map_stats_archive.jsonl"
MAX_GLOW_CITIES = 400
TOP_ROWS = 30
CC_RE = re.compile(r"^[A-Z]{2}$")

FORMATS = ("pdf", "xml", "html", "other")


def archive_path():
    return os.path.join(settings.BASE_DIR, "metrics", ARCHIVE_NAME)


def _parse_ts(value):
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_timezone.utc)
    return timezone.localtime(dt)


def iter_records(path=None):
    path = path or archive_path()
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                yield rec


class Filters(object):
    """Validated request filters. Public requests use the defaults only."""

    __slots__ = (
        "year", "month", "country", "network", "page", "article", "quality",
        "unit", "source", "type", "fmt", "session", "org",
    )

    def __init__(self, **kw):
        self.year = "all"
        self.month = None
        self.country = None
        self.network = None
        self.page = None
        self.article = None
        self.quality = "human"
        self.unit = "readers"
        self.source = "visits"
        self.type = None
        self.fmt = None
        self.session = False
        self.org = None
        for k, v in kw.items():
            setattr(self, k, v)

    def cache_key(self):
        return "|".join("%s=%s" % (k, getattr(self, k)) for k in self.__slots__)


class _Bucket(object):
    __slots__ = ("ips", "n")

    def __init__(self):
        self.ips = set()
        self.n = 0

    def add(self, ip):
        self.ips.add(ip)
        self.n += 1

    def value(self, unit):
        return len(self.ips) if unit == "readers" else self.n


def _rollup(buckets, country, unit, keyfn):
    """Collapse {(cc, *rest): bucket} into {keyfn(rest): value} for one/all countries."""
    merged = {}
    for key, b in buckets.items():
        if country and key[0] != country:
            continue
        k = keyfn(key)
        if k in merged:
            merged[k].ips |= b.ips
            merged[k].n += b.n
        else:
            c = _Bucket()
            c.ips = set(b.ips)
            c.n = b.n
            merged[k] = c
    return {k: v.value(unit) for k, v in merged.items()}


def _years_range(first_year, current_year, last_year=None):
    """First year with data .. max(current year, last year with data): new years appear on their own."""
    end = max(current_year, last_year or current_year)
    if first_year is None or first_year > end:
        first_year = end
    return list(range(first_year, end + 1))


def visits(f, extended, journal=None):
    """Aggregate the visits archive. `extended` must come from a permission check."""
    now_year = timezone.localtime().year
    unit = f.unit if f.unit in ("readers", "visits") else "readers"
    if not extended:
        unit = "readers"

    first_year = None
    last_year = None
    first_date = None
    excluded = Counter()

    countries = defaultdict(_Bucket)
    cities = {}      # (cc, city) -> [bucket, lon, lat]
    orgs = {}        # (cc, asn, name, ntype) -> bucket
    nets = {}        # (cc, ntype) -> bucket
    pages = {}       # (cc, kind) -> bucket
    articles = {}    # (cc, article_id) -> bucket

    year = f.year
    for rec in iter_records():
        dt = _parse_ts(rec.get("timestamp"))
        if dt is None:
            continue
        if first_year is None or dt.year < first_year:
            first_year = dt.year
        if last_year is None or dt.year > last_year:
            last_year = dt.year
        d = dt.date()
        if first_date is None or d < first_date:
            first_date = d
        if year != "all" and dt.year != year:
            continue
        if f.month and dt.month != f.month:
            continue
        ip = rec.get("ip")
        cc = str(rec.get("country_code") or "").upper()
        if not ip or not CC_RE.match(cc):
            continue
        ntype = classify.network_type(rec)
        if ntype not in classify.HUMAN_TYPES:
            excluded[ntype] += 1
            if not (extended and f.quality == "all"):
                continue
        kind, art = classify.page_info(rec.get("page_url")) if extended else (None, None)
        if extended:
            if f.network and ntype != f.network:
                continue
            if f.page and kind != f.page:
                continue
            if f.article and art != f.article:
                continue
            if f.org and str(rec.get("asn") or "") != f.org:
                continue
        countries[cc].add(ip)
        if not extended:
            continue
        nets.setdefault((cc, ntype), _Bucket()).add(ip)
        pages.setdefault((cc, kind), _Bucket()).add(ip)
        if art:
            articles.setdefault((cc, art), _Bucket()).add(ip)
        asn = str(rec.get("asn") or "")
        name = str(rec.get("asn_org") or "")
        if name:
            orgs.setdefault((cc, asn, name, ntype), _Bucket()).add(ip)
        city = rec.get("city_name")
        lat, lon = rec.get("lat"), rec.get("lon")
        if city and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            ck = (cc, str(city))
            if ck not in cities:
                cities[ck] = [_Bucket(), lon, lat]
            cities[ck][0].add(ip)

    years = _years_range(first_year, now_year, last_year)
    cvals = {cc: b.value(unit) for cc, b in countries.items()}
    cvals = {cc: n for cc, n in cvals.items() if n > 0}
    out = {
        "source": "visits",
        "unit": unit,
        "year": year,
        "years": years,
        "since": first_date.isoformat() if first_date else None,
        "staff": bool(extended),
    }

    if not extended:
        shown = {cc: n for cc, n in cvals.items() if n >= PUBLIC_MIN_COUNT}
        hidden = {cc: n for cc, n in cvals.items() if n < PUBLIC_MIN_COUNT}
        out.update({
            "countries": shown,
            "other": {"countries": len(hidden), "readers": sum(hidden.values())},
            "total": sum(cvals.values()),
            "min_count": PUBLIC_MIN_COUNT,
        })
        return out

    # ---- extended payload (editors only) ----
    glow = []
    for (cc, city), (b, lon, lat) in cities.items():
        glow.append({"name": "%s, %s" % (city, cc), "coords": [lon, lat], "count": b.value(unit)})
    glow.sort(key=lambda x: -x["count"])

    sel = f.country
    city_rows = [
        {"name": g["name"].rsplit(", ", 1)[0], "country": g["name"].rsplit(", ", 1)[1], "count": g["count"]}
        for g in glow
        if not sel or g["name"].endswith(", " + sel)
    ][:TOP_ROWS]
    org_vals = _rollup(orgs, sel, unit, lambda k: (k[1], k[2], k[3]))
    org_rows = sorted(
        ({"asn": k[0], "name": k[1], "type": k[2], "count": v} for k, v in org_vals.items()),
        key=lambda r: -r["count"],
    )[:TOP_ROWS]
    net_vals = _rollup(nets, sel, unit, lambda k: k[1])
    page_vals = _rollup(pages, sel, unit, lambda k: k[1])
    art_vals = _rollup(articles, sel, unit, lambda k: k[1])
    top_art = sorted(art_vals.items(), key=lambda kv: -kv[1])[:TOP_ROWS]
    out.update({
        "countries": cvals,
        "total": sum(cvals.values()),
        "cities": glow[:MAX_GLOW_CITIES],
        "tables": {
            "cities": city_rows,
            "organizations": org_rows,
            "networks": net_vals,
            "pages": page_vals,
            "articles": _with_titles(top_art, journal),
        },
        "excluded": dict(excluded),
        "min_count": 0,
    })
    return out


def _with_titles(pairs, journal):
    if not pairs:
        return []
    from django.utils.html import strip_tags
    from submission import models as sm

    qs = sm.Article.objects.filter(pk__in=[a for a, _ in pairs], stage=sm.STAGE_PUBLISHED)
    if journal is not None:
        qs = qs.filter(journal=journal)
    titles = {a.pk: strip_tags(a.title or "").strip() for a in qs.only("pk", "title")}
    return [
        {"id": a, "title": titles[a], "count": n}
        for a, n in pairs
        if a in titles
    ]


def _bounds(year, month):
    tz = timezone.get_current_timezone()
    if year == "all":
        return None, None
    if month:
        start = datetime(year, month, 1)
        end = datetime(year + (month == 12), (month % 12) + 1, 1)
    else:
        start, end = datetime(year, 1, 1), datetime(year + 1, 1, 1)
    return timezone.make_aware(start, tz), timezone.make_aware(end, tz)


def reads(f, journal=None):
    """Article reads from metrics.ArticleAccess (editors only). Country level."""
    from django.db.models import Count, Min
    from django.db.models.functions import Length
    from metrics import models as mm

    unit = f.unit if f.unit in ("readers", "events") else "readers"
    base = mm.ArticleAccess.objects.all()
    if journal is not None:
        base = base.filter(article__journal=journal)

    now_year = timezone.localtime().year
    first = base.aggregate(m=Min("accessed"))["m"]
    first_year = timezone.localtime(first).year if first else None

    qs = base.filter(country__isnull=False)
    start, end = _bounds(f.year, f.month)
    if start:
        qs = qs.filter(accessed__gte=start, accessed__lt=end)
    if f.article:
        qs = qs.filter(article_id=f.article)
    if f.type in ("view", "download"):
        qs = qs.filter(type=f.type)
    if f.fmt in FORMATS:
        qs = qs.filter(galley_type=f.fmt)
    if f.session:
        qs = qs.annotate(_l=Length("identifier")).filter(_l=36)

    agg = Count("identifier", distinct=True) if unit == "readers" else Count("id")
    rows = qs.values("country__code").annotate(n=agg)
    cvals = {r["country__code"]: r["n"] for r in rows if r["country__code"] and CC_RE.match(r["country__code"])}
    by_type = {r["type"]: r["n"] for r in qs.values("type").annotate(n=Count("id"))}
    by_fmt = {(r["galley_type"] or "other"): r["n"] for r in qs.values("galley_type").annotate(n=Count("id"))}
    art_rows = (
        qs.values("article_id", "article__title").annotate(n=Count("id")).order_by("-n")[:TOP_ROWS]
    )
    from django.utils.html import strip_tags

    arts = [
        {"id": r["article_id"], "title": strip_tags(r["article__title"] or "").strip(), "count": r["n"]}
        for r in art_rows
    ]
    return {
        "source": "reads",
        "unit": unit,
        "year": f.year,
        "years": _years_range(first_year, now_year),
        "since": timezone.localtime(first).date().isoformat() if first else None,
        "staff": True,
        "countries": cvals,
        "total": sum(cvals.values()),
        "cities": [],
        "tables": {"cities": [], "organizations": [], "networks": {}, "pages": {}, "articles": arts,
                   "types": by_type, "formats": by_fmt},
        "excluded": {},
        "min_count": 0,
    }
