import logging

from django import template
from django.apps import apps
from django.db import DatabaseError, transaction

register = template.Library()
logger = logging.getLogger(__name__)


def get_credit(issue):
    """Return the IssueCoverCredit for an issue, or None.

    Never raises: if the plugin app is missing, or its table has not been
    created yet (code deployed before migrate), the icon is simply not shown.
    """
    if issue is None or not getattr(issue, "pk", None):
        return None
    try:
        model = apps.get_model("bte_cover_credit", "IssueCoverCredit")
    except LookupError:
        return None
    try:
        # savepoint so a failed query does not break an outer transaction
        with transaction.atomic():
            credit = model.objects.filter(issue_id=issue.pk).first()
    except DatabaseError:
        logger.debug("bte_cover_credit table unavailable", exc_info=True)
        return None
    if credit is None or not (credit.source_url or "").strip():
        return None
    return credit


@register.inclusion_tag("bte_cover_credit/cover_credit.html")
def cover_credit(issue):
    return {"credit": get_credit(issue)}
