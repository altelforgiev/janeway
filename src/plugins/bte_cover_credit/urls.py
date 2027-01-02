from django.urls import re_path

from plugins.bte_cover_credit import views

urlpatterns = [
    re_path(r"^manager/$", views.manager, name="bte_cover_credit_manager"),
    re_path(r"^$", views.manager, name="bte_cover_credit_index"),
]
