from django.template import Context, Template
from django.test import TestCase, override_settings

from utils.testing import helpers

from plugins.bte_cover_credit import plugin_settings
from plugins.bte_cover_credit.models import IssueCoverCredit
from plugins.bte_cover_credit.templatetags.bte_cover_credit import get_credit

UNSPLASH = (
    "https://unsplash.com/photos/"
    "a-large-white-structure-sitting-in-the-middle-of-a-body-of-water-Lk6k4nDCOD8"
)
MANAGER_PATH = "/plugins/bte-cover-credit/manager/"


def render_tag(issue):
    t = Template("{% load bte_cover_credit %}{% cover_credit issue %}")
    return t.render(Context({"issue": issue}))


class CoverCreditTagTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        helpers.create_press()
        cls.journal_one, cls.journal_two = helpers.create_journals()

    def setUp(self):
        plugin_settings.install()
        self.issue = helpers.create_issue(self.journal_one, vol=1, number=1)

    def test_no_credit_renders_nothing(self):
        self.assertEqual(render_tag(self.issue).strip(), "")

    def test_credit_without_url_renders_nothing(self):
        IssueCoverCredit.objects.create(issue=self.issue, author="Someone")
        self.assertEqual(render_tag(self.issue).strip(), "")

    def test_credit_with_url_renders_icon(self):
        IssueCoverCredit.objects.create(
            issue=self.issue,
            source_url=UNSPLASH,
            author="Jane Doe",
            source_name="Unsplash",
        )
        html = render_tag(self.issue)
        self.assertIn('class="cover-credit-link"', html)
        self.assertIn('href="{0}"'.format(UNSPLASH), html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn('target="_blank"', html)
        self.assertIn("Cover photo: Jane Doe / Unsplash", html)

    def test_label_fallback(self):
        c = IssueCoverCredit.objects.create(issue=self.issue, source_url=UNSPLASH)
        self.assertEqual(c.credit_label, "Cover photo source")
        c.source_name = "Unsplash"
        self.assertEqual(c.credit_label, "Cover photo: Unsplash")

    def test_missing_table_is_safe(self):
        from django.db import connection

        with connection.schema_editor() as editor:
            editor.delete_model(IssueCoverCredit)
        try:
            self.assertIsNone(get_credit(self.issue))
            self.assertEqual(render_tag(self.issue).strip(), "")
        finally:
            with connection.schema_editor() as editor:
                editor.create_model(IssueCoverCredit)


@override_settings(
    ROOT_URLCONF="plugins.bte_cover_credit.test_urls",
    ALLOWED_HOSTS=["*"],
)
class CoverCreditManagerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        helpers.create_press()
        cls.journal_one, cls.journal_two = helpers.create_journals()
        cls.editor = helpers.create_editor(cls.journal_one)
        cls.reader = helpers.create_user("reader@example.com")

    def setUp(self):
        plugin_settings.install()
        self.issue = helpers.create_issue(self.journal_one, vol=1, number=1)
        self.other = helpers.create_issue(self.journal_two, vol=1, number=1)

    def form_data(self, issue, **fields):
        data = {"issue_id": issue.pk}
        for name in ("source_url", "author", "source_name", "license", "note"):
            data["issue{0}-{1}".format(issue.pk, name)] = fields.get(name, "")
        return data

    def get(self, host=None):
        return self.client.get(
            MANAGER_PATH, SERVER_NAME=host or self.journal_one.domain
        )

    def post(self, data):
        return self.client.post(
            MANAGER_PATH, data, SERVER_NAME=self.journal_one.domain
        )

    def test_anonymous_redirected_to_login(self):
        resp = self.get()
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp["Location"])

    def test_reader_denied(self):
        self.client.force_login(self.reader)
        resp = self.get()
        self.assertIn(resp.status_code, (302, 403))
        self.assertFalse(
            resp.status_code == 200,
        )

    def test_editor_sees_only_own_journal_issues(self):
        self.client.force_login(self.editor)
        resp = self.get()
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="issue_id" value="{0}"'.format(self.issue.pk))
        self.assertNotContains(
            resp, 'name="issue_id" value="{0}"'.format(self.other.pk)
        )

    def test_editor_saves_credit(self):
        self.client.force_login(self.editor)
        resp = self.post(
            self.form_data(
                self.issue,
                source_url=UNSPLASH,
                author="Jane Doe",
                source_name="Unsplash",
            )
        )
        self.assertEqual(resp.status_code, 302)
        credit = IssueCoverCredit.objects.get(issue=self.issue)
        self.assertEqual(credit.source_url, UNSPLASH)
        self.assertEqual(credit.author, "Jane Doe")
        self.assertIn("cover-credit-link", render_tag(self.issue))

    def test_editor_cannot_edit_other_journal_issue(self):
        self.client.force_login(self.editor)
        resp = self.post(self.form_data(self.other, source_url=UNSPLASH))
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(IssueCoverCredit.objects.filter(issue=self.other).exists())

    def test_rejects_non_http_url(self):
        self.client.force_login(self.editor)
        for bad in ("javascript:alert(1)", "link"):
            resp = self.post(self.form_data(self.issue, source_url=bad))
            self.assertEqual(resp.status_code, 200)
            self.assertFalse(
                IssueCoverCredit.objects.filter(issue=self.issue).exists()
            )

    def test_clearing_url_hides_icon(self):
        IssueCoverCredit.objects.create(issue=self.issue, source_url=UNSPLASH)
        self.client.force_login(self.editor)
        resp = self.post(self.form_data(self.issue))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(render_tag(self.issue).strip(), "")
