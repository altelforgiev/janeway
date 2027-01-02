"""Anti-spam helpers for the public contact form (JAN-32).

- link stripping (server side, applied to subject and body)
- per-IP rate limiting (shared file cache for the hourly limit, DB for a daily cap)
- honeypot field name / helper

The regular expressions are kept free of Python-only syntax so that the very
same pattern source can be handed to the browser (see `js_config`) and used by
the convenience script on the contact page.
"""

import logging
import os
import re
import tempfile
import time

from django.conf import settings
from django.core.cache.backends.filebased import FileBasedCache
from django.utils import timezone

from core import models as core_models

logger = logging.getLogger(__name__)

HONEYPOT_FIELD_NAME = "website"
REPLACEMENT = "[link removed]"

DEFAULT_ALLOWED_DOMAINS = ("doi.org", "dx.doi.org", "btejournal.kz")
DEFAULT_MAX_PER_HOUR = 3
DEFAULT_MAX_PER_DAY = 10

# Top-level domains that count as "a link" when written without a scheme.
# Deliberately a list (not "any letters") so that "end.Next", "e.g." or
# "Eq.in" style text is not touched. Extensions that are far more often file
# names than domains (py, sh, rs, md, zip, mov) are left out.
_GENERIC_TLDS = (
    "com net org info biz edu gov mil int name pro mobi asia tel travel jobs "
    "xyz top site online shop store club app dev tech link click work live "
    "life world today space website fun icu vip cyou cfd sbs bond rest buzz "
    "cloud ai email page blog news agency solutions services network digital "
    "media group company center zone city guru ninja ltd inc llc casino bet "
    "poker game games win loan trade date download stream review party "
    "science racing cam bar bid men host press pics photo photos "
    "run wiki art design studio academy education school university "
    "finance money cash fund bank credit insurance health care clinic "
    "pharmacy dental med sex xxx adult porn sexy dating singles love "
    "рф рус онлайн сайт қаз бел укр"
)
_CC_TLDS = (
    "ac ad ae af ag al am ao aq ar as at au aw ax az ba bb bd be bf bg bh bi "
    "bj bm bn bo br bs bt bw by bz ca cc cd cf cg ch ci ck cl cm cn co cr cu "
    "cv cw cx cy cz de dj dk dm do dz ec ee eg er es et eu fi fj fk fm fo fr "
    "ga gd ge gf gg gh gi gl gm gn gp gq gr gs gt gu gw gy hk hm hn hr ht hu "
    "id ie il im in io iq ir is it je jm jo jp ke kg kh ki km kn kp kr kw ky "
    "kz la lb lc li lk lr ls lt lu lv ly ma mc me mg mh mk ml mm mn mo mp mq "
    "mr ms mt mu mv mw mx my mz na nc ne nf ng ni nl no np nr nu nz om pa pe "
    "pf pg ph pk pl pm pn pr ps pt pw qa re ro rs ru rw sa sb sc sd se sg si "
    "sk sl sm sn so sr ss st su sv sx sy sz tc td tf tg th tj tk tl tm tn to "
    "tr tt tv tw tz ua ug uk us uy uz va vc ve vg vi vn vu wf ws ye yt za zm "
    "zw"
).split()
_EXCLUDED_TLDS = {"py", "sh", "rs", "md", "zip", "mov"}
TLDS = sorted(
    (set(_GENERIC_TLDS.split()) | set(_CC_TLDS)) - _EXCLUDED_TLDS,
    key=lambda t: (-len(t), t),
)

# Explicit character classes instead of \w so that Python and JavaScript
# agree on what a "word" character is.
_W = r"A-Za-z0-9_\u00c0-\u024f\u0400-\u04ff"
_DOT = r"(?:\.|\[\.\]|\(\.\)|\[dot\]|\(dot\))"
_LABEL = r"[" + _W + r"](?:[" + _W + r"-]*[" + _W + r"])?"

_EMAIL = r"[" + _W + r".+-]+@[" + _W + r"-]+(?:\.[" + _W + r"-]+)+"
# The message body is HTML (TinyMCE): a link must stop at a tag, a quote or
# an &nbsp; entity, otherwise "http://x.example</p>" would eat the markup.
_URLCHAR = r'(?:(?!&nbsp;)[^\s<>"])'
_DOI = r"\b10\.\d{4,9}/" + _URLCHAR + "+"
_SCHEME = r"(?:https?|hxxps?|ftp|sftp|ws|wss)://" + _URLCHAR + "+"
_WWW = r"www\d{0,3}" + _DOT + _URLCHAR + "+"
_BARE = (
    r"(?<![" + _W + r"@./\\-])"
    r"(?:" + _LABEL + _DOT + r")+"
    r"(?:" + "|".join(TLDS) + r")"
    r"(?![" + _W + r"-])"
    r"(?::\d{1,5})?(?:[/?#]" + _URLCHAR + "*)?"
)

# Group 1 = e-mail, 2 = bare DOI (both kept untouched); the rest are links.
_STRONG_SRC = "(" + _EMAIL + ")|(" + _DOI + ")|" + _SCHEME + "|" + _WWW
LINK_PATTERN = _STRONG_SRC + "|" + _BARE
STRONG_LINK_PATTERN = _STRONG_SRC

_LINK_RE = re.compile(LINK_PATTERN, re.IGNORECASE)
_HTML_ANCHOR_RE = re.compile(r"</?a(?:\s[^>]*)?>", re.IGNORECASE)
_BBCODE_URL_RE = re.compile(r"\[/?url(?:=[^\]]*)?\]", re.IGNORECASE)
_TRAILING = ".,;:!?)]}>\"'\u2019\u201d"
_DOT_VARIANTS_RE = re.compile(r"\[\.\]|\(\.\)|\[dot\]|\(dot\)", re.IGNORECASE)


def allowed_domains():
    domains = getattr(settings, "CONTACT_FORM_ALLOWED_DOMAINS", DEFAULT_ALLOWED_DOMAINS)
    return tuple(d.lower().strip(".") for d in domains)


def _host_of(token):
    host = re.sub(r"^[a-z]+://", "", token, flags=re.IGNORECASE)
    host = re.split(r"[/?#\\]", host, maxsplit=1)[0]
    host = host.rsplit("@", 1)[-1]
    host = re.sub(r":\d*$", "", host)
    host = _DOT_VARIANTS_RE.sub(".", host)
    return host.strip(".").lower()


def _is_allowed(token, domains):
    host = _host_of(token)
    return any(host == d or host.endswith("." + d) for d in domains)


def strip_links(text):
    """Replace links in `text` with "[link removed]".

    Kept as they are: e-mail addresses, bare DOIs (10.xxxx/...) and links to
    allow-listed domains (doi.org, btejournal.kz and their subdomains).
    """
    if not text:
        return text
    domains = allowed_domains()
    text = _HTML_ANCHOR_RE.sub("", text)
    text = _BBCODE_URL_RE.sub("", text)

    def _sub(match):
        token = match.group(0)
        if match.group(1) or match.group(2):
            return token
        core = token.rstrip(_TRAILING)
        tail = token[len(core):]
        if not core or _is_allowed(core, domains):
            return token
        return REPLACEMENT + tail

    return _LINK_RE.sub(_sub, text)


def js_config():
    """Data for the convenience script on the contact page."""
    return {
        "pattern": LINK_PATTERN,
        "strongPattern": STRONG_LINK_PATTERN,
        "allowed": list(allowed_domains()),
        "replacement": REPLACEMENT,
    }


def allowed_domains_text():
    shown = [d for d in allowed_domains() if not d.startswith("dx.")]
    if len(shown) > 1:
        return ", ".join(shown[:-1]) + " and " + shown[-1]
    return "".join(shown)


# --- rate limiting --------------------------------------------------------

_rate_cache = None


def _get_rate_cache():
    """File based cache, shared by all gunicorn workers of the container.

    The default cache of this deployment is a per-process LocMemCache, which
    cannot enforce a limit when there is more than one worker.
    """
    global _rate_cache
    location = getattr(
        settings,
        "CONTACT_FORM_RATE_LIMIT_DIR",
        os.path.join(tempfile.gettempdir(), "janeway_contact_ratelimit"),
    )
    if _rate_cache is None or _rate_cache._dir != location:
        _rate_cache = FileBasedCache(
            location, {"TIMEOUT": 7200, "OPTIONS": {"MAX_ENTRIES": 5000}}
        )
    return _rate_cache


def _key(ip):
    return "contact-rl-" + re.sub(r"[^0-9a-fA-F:.]", "_", str(ip))


def _recent(ip):
    cutoff = time.time() - 3600
    stamps = _get_rate_cache().get(_key(ip)) or []
    return [s for s in stamps if s > cutoff]


def is_rate_limited(ip):
    """True when this IP already sent too many messages (hour/day)."""
    if not ip:
        return False
    max_hour = getattr(settings, "CONTACT_FORM_MAX_PER_HOUR", DEFAULT_MAX_PER_HOUR)
    max_day = getattr(settings, "CONTACT_FORM_MAX_PER_DAY", DEFAULT_MAX_PER_DAY)
    try:
        if len(_recent(ip)) >= max_hour:
            return True
    except Exception:  # a broken cache must never block real users
        logger.exception("Contact form rate limit cache error")
    today = timezone.now().date()
    sent_today = core_models.Contact.objects.filter(
        client_ip=ip, date_sent=today
    ).count()
    return sent_today >= max_day


def register_submission(ip):
    if not ip:
        return
    try:
        stamps = _recent(ip)
        stamps.append(time.time())
        _get_rate_cache().set(_key(ip), stamps)
    except Exception:
        logger.exception("Contact form rate limit cache error")
