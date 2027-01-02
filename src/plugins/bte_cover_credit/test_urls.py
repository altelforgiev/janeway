# Test-only URLconf: the real one plus the plugin URLs.
# In a fresh test database the plugin row does not exist when the URLconf is
# built, so core.include_urls does not route /plugins/bte-cover-credit/.
from django.urls import include, re_path

from core.urls import urlpatterns as base_urlpatterns

urlpatterns = list(base_urlpatterns) + [
    re_path(
        r"^plugins/bte-cover-credit/",
        include("plugins.bte_cover_credit.urls"),
    ),
]
