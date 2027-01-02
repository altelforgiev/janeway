"""Write-time bot filter for metrics.ArticleAccess (JAN-28).

A request is NOT recorded as an article view/download when any of these hold:
  1. the User-Agent contains a bot keyword or is an empty/placeholder UA;
  2. the client IP is inside a known crawler network (crawler_networks.py,
     plus the optional Django setting METRICS_EXTRA_BOT_NETWORKS);
  3. the client IP is one of our own monitoring/check addresses
     (INTERNAL_NETWORKS, overridable with METRICS_INTERNAL_NETWORKS).
The existing user_agents ``is_bot`` check in logic.store_article_access stays.

The client IP must come from utils.shared.get_ip_address (X-Real-IP is trusted
only when the direct peer is private/loopback, i.e. our nginx).

Hosting providers, VPNs and Apple Private Relay are deliberately not blocked.
"""
import ipaddress
from functools import lru_cache

from django.conf import settings

from metrics.crawler_networks import CRAWLER_NETWORKS

# Lower-case substrings. Superset of core.views.BOT_UA_KEYWORDS (the bte-geo map
# list); kept here so metrics does not import the large core.views module.
BOT_UA_KEYWORDS = (
    "bot", "crawler", "spider", "headless", "ahrefs", "semrush",
    "mj12bot", "dotbot", "petalbot", "bytespider", "gptbot", "curl", "python-requests",
    # added for JAN-28 (seen in the 25.11-09.12 logs)
    "meta-webindexer", "meta-externalagent", "facebookexternalhit", "applebot",
    "chatgpt-user", "uptimescan", "uptimerobot", "7siters", "turnitin",
    "wget", "scrapy", "go-http-client", "python-urllib", "python-httpx", "aiohttp",
    "libwww", "zgrab", "censys", "l9explore", "dataforseo", "baiduspider",
    "yandex", "sogou", "bingpreview", "monitor",
    # our own deployment checks (BTE-ops-check, BTE-JAN17-check, ...)
    "bte-", "deploy-check",
)

# UAs that are placeholders rather than real browsers.
PLACEHOLDER_UAS = frozenset(("", "-", "unknown", "mozilla/5.0", "mozilla/4.0"))

# Our own check addresses: Fastly egress used by ops checks and localhost.
INTERNAL_NETWORKS = (
    "94.192.72.0/30",
    "127.0.0.0/8",
    "::1/128",
)


@lru_cache(maxsize=None)
def _parse_networks(networks):
    parsed = []
    for item in networks:
        try:
            parsed.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            continue
    return tuple(parsed)


def _crawler_networks():
    extra = tuple(getattr(settings, "METRICS_EXTRA_BOT_NETWORKS", ()) or ())
    return _parse_networks(tuple(CRAWLER_NETWORKS) + extra)


def _internal_networks():
    nets = getattr(settings, "METRICS_INTERNAL_NETWORKS", None)
    if nets is None:
        nets = INTERNAL_NETWORKS
    return _parse_networks(tuple(nets))


def _ip_in(ip, networks):
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return False
    return any(addr in net for net in networks if net.version == addr.version)


def is_bot_user_agent(ua_string):
    ua = (ua_string or "").strip().lower()
    if ua in PLACEHOLDER_UAS:
        return True
    return any(keyword in ua for keyword in BOT_UA_KEYWORDS)


def is_crawler_ip(ip):
    return _ip_in(ip, _crawler_networks())


def is_internal_ip(ip):
    return _ip_in(ip, _internal_networks())


def classify(ip, ua_string):
    """Return None for a countable request, else a short reason string."""
    if is_internal_ip(ip):
        return "internal_ip"
    if is_bot_user_agent(ua_string):
        return "bot_user_agent"
    if is_crawler_ip(ip):
        return "crawler_network"
    return None
