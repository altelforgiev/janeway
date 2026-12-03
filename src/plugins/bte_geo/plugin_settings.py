"""BTE Geography: year-filtered readers map data + editor analytics.

Self-contained Janeway plugin (no models, no migrations, no core imports other
than public Janeway APIs). It only reads data that already exists:
  * src/metrics/map_stats_archive.jsonl  (written by core record_geo_view)
  * metrics.ArticleAccess                (written by Janeway core)
and serves it from /plugins/bte-geo/api/ with server-side permission checks.
"""
from django.db.utils import OperationalError, ProgrammingError

from utils import models
from utils.logger import get_logger

logger = get_logger(__name__)

PLUGIN_NAME = "bte_geo"
DISPLAY_NAME = "bte-geo"  # best_name(slug=True) -> URL prefix /plugins/bte-geo/
DESCRIPTION = "Readers geography by year (public) and extended analytics (editors)."
AUTHOR = "BTE Journal"
VERSION = "1.0"
JANEWAY_VERSION = "1.5.0"

# Public view: countries with fewer unique readers than this are merged into "Other".
PUBLIC_MIN_COUNT = 5


def get_self():
    try:
        return models.Plugin.objects.get(name=PLUGIN_NAME)
    except models.Plugin.DoesNotExist:
        return None


def install():
    plugin, created = models.Plugin.objects.get_or_create(
        name=PLUGIN_NAME,
        defaults={
            "version": VERSION,
            "enabled": True,
            "display_name": DISPLAY_NAME,
            "press_wide": True,
        },
    )
    if created:
        logger.debug("Plugin %s created", PLUGIN_NAME)
    return plugin, created


def hook_registry():
    try:
        install()
    except (OperationalError, ProgrammingError):
        pass
    return {}
