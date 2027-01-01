from django import forms
from django.utils.translation import gettext_lazy as _

from plugins.bte_cover_credit.models import IssueCoverCredit


class IssueCoverCreditForm(forms.ModelForm):
    class Meta:
        model = IssueCoverCredit
        fields = ("source_url", "author", "source_name", "license", "note")
        widgets = {
            "note": forms.Textarea(attrs={"rows": 2}),
            "source_url": forms.URLInput(attrs={"placeholder": "https://"}),
        }

    def clean_source_url(self):
        url = (self.cleaned_data.get("source_url") or "").strip()
        if url and not url.lower().startswith(("http://", "https://")):
            raise forms.ValidationError(
                _("Enter a full link starting with http:// or https://.")
            )
        return url
