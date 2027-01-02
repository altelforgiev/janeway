from django.db import models
from django.utils.translation import gettext_lazy as _


class IssueCoverCredit(models.Model):
    """Cover photo credit shown as an info icon on the issue cover (BTE theme)."""

    issue = models.OneToOneField(
        "journal.Issue",
        on_delete=models.CASCADE,
        related_name="bte_cover_credit",
        verbose_name=_("Issue"),
    )
    source_url = models.URLField(
        max_length=500,
        blank=True,
        verbose_name=_("Source URL"),
        help_text=_(
            "Link to the photo source page. The info icon is shown on the "
            "cover only when this field is filled in."
        ),
    )
    author = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Photo author"),
    )
    source_name = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Source name"),
        help_text=_("For example: Unsplash"),
    )
    license = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("License"),
    )
    note = models.TextField(
        blank=True,
        verbose_name=_("Note"),
        help_text=_("Internal note, not shown on the site."),
    )
    last_modified = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Issue cover credit")
        verbose_name_plural = _("Issue cover credits")

    def __str__(self):
        return "Cover credit for issue {0}".format(self.issue_id)

    @property
    def credit_label(self):
        """Accessible label: 'Cover photo: Author / Source', with fallbacks."""
        from django.utils.translation import gettext as _

        parts = [p.strip() for p in (self.author, self.source_name) if p and p.strip()]
        if parts:
            return _("Cover photo: %(credit)s") % {"credit": " / ".join(parts)}
        return _("Cover photo source")
