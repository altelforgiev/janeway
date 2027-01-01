"""BTE Cover Credit: per-issue cover photo credit (source link, author, source).

Replaces the cover-credit links that used to be hardcoded by issue pk in
themes/BTE/templates/elements/journal/issue_top.html. Editors manage the data
in Manager > Plugins > BTE Cover Credit (/plugins/bte-cover-credit/manager/).
The BTE template renders it with {% load bte_cover_credit %}{% cover_credit issue %}.
"""
from django.db.utils import OperationalError, ProgrammingError

from utils import models
from utils.logger import get_logger

logger = get_logger(__name__)

PLUGIN_NAME = "bte_cover_credit"
DISPLAY_NAME = "bte-cover-credit"  # best_name(slug=True) -> /plugins/bte-cover-credit/
DESCRIPTION = "Cover photo credit (source link, author, source) for each issue."
AUTHOR = "BTE Journal"
VERSION = "1.0"
JANEWAY_VERSION = "1.5.0"
MANAGER_URL = "bte_cover_credit_manager"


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
            "press_wide": False,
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
