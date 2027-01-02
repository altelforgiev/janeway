from django.db import migrations

# Link that was hardcoded in themes/BTE issue_top.html for issue pk == 1.
SEED_ISSUE_PK = 1
SEED_URL = (
    "https://unsplash.com/photos/"
    "a-large-white-structure-sitting-in-the-middle-of-a-body-of-water-Lk6k4nDCOD8"
)


def seed(apps, schema_editor):
    Issue = apps.get_model("journal", "Issue")
    IssueCoverCredit = apps.get_model("bte_cover_credit", "IssueCoverCredit")
    issue = Issue.objects.filter(pk=SEED_ISSUE_PK, journal__isnull=False).first()
    if issue is None:
        return
    IssueCoverCredit.objects.get_or_create(
        issue=issue,
        defaults={"source_url": SEED_URL, "source_name": "Unsplash"},
    )


def unseed(apps, schema_editor):
    # Only remove the untouched seed row; editor changes are kept.
    IssueCoverCredit = apps.get_model("bte_cover_credit", "IssueCoverCredit")
    IssueCoverCredit.objects.filter(
        issue_id=SEED_ISSUE_PK,
        source_url=SEED_URL,
        author="",
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("bte_cover_credit", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
