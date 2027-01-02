import hashlib
import re

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from plugins.bte_geo import aggregate, classify

PUBLIC_TTL = 300
STAFF_TTL = 60
CACHE_PREFIX = "bte_geo_v1:"
CC_RE = re.compile(r"^[A-Z]{2}$")


def can_see_extended(request):
    """Editors, journal managers and Django staff. Decided on the server only."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_active:
        return False
    if user.is_staff:
        return True
    journal = getattr(request, "journal", None)
    if journal is None:
        return False
    try:
        return bool(user.is_editor(request) or user.is_journal_manager(journal))
    except Exception:
        return False


def _int(value, lo, hi):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if lo <= n <= hi else None


def _parse_year(value):
    if value == "all" or value is None or value == "":
        return "all"
    return _int(value, 2000, 2100) or "all"


def _parse(get, extended):
    f = aggregate.Filters(year=_parse_year(get.get("year")))
    if not extended:
        return f  # anonymous / non-editor requests ignore every other parameter
    f.month = _int(get.get("month"), 1, 12) if f.year != "all" else None  # a month without a year is ambiguous
    country = (get.get("country") or "").upper()
    f.country = country if CC_RE.match(country) else None
    net = get.get("network")
    f.network = net if net in classify.ALL_TYPES else None
    page = get.get("page")
    f.page = page if page in classify.PAGE_KINDS else None
    f.article = _int(get.get("article"), 1, 10**9)
    f.quality = "all" if get.get("quality") == "all" else "human"
    f.source = "reads" if get.get("source") == "reads" else "visits"
    if f.source == "reads":
        f.unit = "events" if get.get("unit") == "events" else "readers"
        f.type = get.get("type") if get.get("type") in ("view", "download") else None
        f.fmt = get.get("fmt") if get.get("fmt") in aggregate.FORMATS else None
        f.session = get.get("session") == "1"
    else:
        f.unit = "visits" if get.get("unit") == "visits" else "readers"
        org = (get.get("org") or "").upper()[:12]
        m = re.match(r"^(?:AS)?(\d+)$", org)
        f.org = "AS" + m.group(1) if m else None
    return f


@require_GET
def api(request):
    extended = can_see_extended(request)
    f = _parse(request.GET, extended)
    journal = getattr(request, "journal", None)
    key = CACHE_PREFIX + hashlib.sha1(
        ("%s|%s|%s" % ("x" if extended else "p", getattr(journal, "pk", 0), f.cache_key())).encode()
    ).hexdigest()
    data = cache.get(key)
    if data is None:
        if extended and f.source == "reads":
            data = aggregate.reads(f, journal)
        else:
            data = aggregate.visits(f, extended, journal)
        cache.set(key, data, STAFF_TTL if extended else PUBLIC_TTL)
    if not extended and isinstance(data, dict) and "staff" in data:
        # JAN-22: публичный ответ без служебного поля staff
        data = {k: v for k, v in data.items() if k != "staff"}
    resp = JsonResponse(data)
    resp["X-Robots-Tag"] = "noindex"
    resp["Vary"] = "Cookie"
    resp["Cache-Control"] = "private, no-store" if extended else "public, max-age=60"
    return resp
