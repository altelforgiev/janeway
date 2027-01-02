import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("journal", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="IssueCoverCredit",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "source_url",
                    models.URLField(
                        blank=True,
                        help_text="Link to the photo source page. The info icon is shown on the cover only when this field is filled in.",
                        max_length=500,
                        verbose_name="Source URL",
                    ),
                ),
                (
                    "author",
                    models.CharField(
                        blank=True, max_length=255, verbose_name="Photo author"
                    ),
                ),
                (
                    "source_name",
                    models.CharField(
                        blank=True,
                        help_text="For example: Unsplash",
                        max_length=255,
                        verbose_name="Source name",
                    ),
                ),
                (
                    "license",
                    models.CharField(
                        blank=True, max_length=255, verbose_name="License"
                    ),
                ),
                (
                    "note",
                    models.TextField(
                        blank=True,
                        help_text="Internal note, not shown on the site.",
                        verbose_name="Note",
                    ),
                ),
                ("last_modified", models.DateTimeField(auto_now=True)),
                (
                    "issue",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="bte_cover_credit",
                        to="journal.issue",
                        verbose_name="Issue",
                    ),
                ),
            ],
            options={
                "verbose_name": "Issue cover credit",
                "verbose_name_plural": "Issue cover credits",
            },
        ),
    ]
