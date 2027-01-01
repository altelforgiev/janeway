from django.contrib import admin

from plugins.bte_cover_credit.models import IssueCoverCredit


@admin.register(IssueCoverCredit)
class IssueCoverCreditAdmin(admin.ModelAdmin):
    list_display = ("issue", "source_url", "author", "source_name", "last_modified")
    search_fields = ("source_url", "author", "source_name")
    raw_id_fields = ("issue",)
