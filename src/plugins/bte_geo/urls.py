from django.urls import re_path

from plugins.bte_geo import views

urlpatterns = [
    re_path(r"^api/$", views.api, name="bte_geo_api"),
]
