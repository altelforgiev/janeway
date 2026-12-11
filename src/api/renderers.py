"""JAN-22: browsable DRF API only for Django staff; anonymous users get JSON.

For non-staff requests the HTML browsable renderer is dropped before content
negotiation. If the client (e.g. a browser sending ``Accept: text/html``) then
has no matching renderer, JSON is returned instead of HTTP 406.
OAI-PMH and KBART are plain Django views and are not affected.
"""
from rest_framework.exceptions import NotAcceptable
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.renderers import BrowsableAPIRenderer, JSONRenderer


def _is_staff(request):
    user = getattr(request, "user", None)
    return bool(
        user is not None
        and user.is_authenticated
        and user.is_active
        and user.is_staff
    )


class StaffBrowsableAPIRenderer(BrowsableAPIRenderer):
    """Marker subclass so the negotiation class can recognise the browsable UI."""


class StaffOnlyBrowsableNegotiation(DefaultContentNegotiation):
    def select_renderer(self, request, renderers, format_suffix=None):
        if _is_staff(request):
            return super().select_renderer(request, renderers, format_suffix)
        filtered = [r for r in renderers if not isinstance(r, BrowsableAPIRenderer)]
        if filtered:
            renderers = filtered
        try:
            return super().select_renderer(request, renderers, format_suffix)
        except NotAcceptable:
            for r in renderers:
                if isinstance(r, JSONRenderer):
                    return (r, r.media_type)
            raise
