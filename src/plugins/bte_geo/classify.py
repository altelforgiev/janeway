"""Visit classification for the geography map (heuristics, no IP lookups).

Input is one record of map_stats_archive.jsonl. Output is a network type.
Only HUMAN_TYPES are counted on the public map.
"""
import re

HUMAN_TYPES = ("education", "mobile", "isp", "other")
NON_HUMAN_TYPES = ("bot", "hosting_vpn", "relay", "legacy")
ALL_TYPES = HUMAN_TYPES + NON_HUMAN_TYPES

_EDU = re.compile(
    r"univers|college|institut|academ|educat|school|polytech|research|scien(?:ce|tific)"
    r"|laborator|\bedu\b|унив|институт|академ|колледж|школ|лицей|гимназ|білім|ғылым",
    re.I,
)
_MOBILE = re.compile(
    r"mobil|wireless|cellular|gsm|\blte\b|kar-tel|beeline|tele2|kcell|altel|ucell"
    r"|uzmobile|unitel|viettel|vodafone|telenor",
    re.I,
)
# Privacy relays / CDNs: the visible address is not the reader's real location.
_RELAY = re.compile(r"fastly|cloudflare|akamai|apple|icloud|zscaler|netskope|private relay", re.I)
_ISP = re.compile(
    r"telecom|telekom|communicat|broadband|internet|cable|network|\bnet\b|fib(?:er|re)"
    r"|\bisp\b|telephone|связь|телеком",
    re.I,
)


def network_type(rec):
    """Return one of ALL_TYPES for an archive record (dict)."""
    if "is_bot" not in rec:
        return "legacy"  # records before 13.11.2026 have no bot/VPN flags
    if rec.get("is_bot"):
        return "bot"
    anon = rec.get("anonymous_ip")
    if isinstance(anon, dict) and anon.get("is_anonymous"):
        return "hosting_vpn"
    org = rec.get("asn_org") or ""
    if _RELAY.search(org):
        return "relay"
    if _EDU.search(org):
        return "education"
    if _MOBILE.search(org):
        return "mobile"
    if _ISP.search(org):
        return "isp"
    return "other"


_LANG = re.compile(r"^/(?:en|ru|kk)(?=/|$)")
_ARTICLE_ID = re.compile(r"^/article/(?:id/|view/)?(\d+)(?:/|$)")


def page_info(page_url):
    """Return (kind, article_id) for the page the visit happened on."""
    if not page_url or page_url == "Direct":
        return "other", None
    try:
        from urllib.parse import urlparse

        path = urlparse(page_url).path or "/"
    except ValueError:
        return "other", None
    path = _LANG.sub("", path) or "/"
    if path == "/":
        return "home", None
    if path.startswith("/article/"):
        m = _ARTICLE_ID.match(path)
        return "article", (int(m.group(1)) if m else None)
    if path.startswith(("/issue/", "/issues")):
        return "issue", None
    if path.startswith(("/login", "/register", "/submit", "/review", "/edit", "/profile", "/manager", "/dashboard")):
        return "account", None
    if path.startswith(("/site/", "/editorial", "/about", "/news", "/contact", "/page", "/keywords", "/search", "/articles", "/policies")):
        return "info", None
    return "other", None


PAGE_KINDS = ("home", "article", "issue", "info", "account", "other")
