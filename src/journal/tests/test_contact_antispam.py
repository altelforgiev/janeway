__copyright__ = "Copyright 2026"
__license__ = "AGPL v3"

import logging
import shutil
import tempfile

from django.core import mail
from django.core.cache import cache
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse

from core import models as core_models
from journal import contact_antispam
from journal.contact_antispam import REPLACEMENT, strip_links
from utils import setting_handler
from utils.testing import helpers

R = REPLACEMENT


class StripLinksTests(TestCase):
    def assertStripped(self, text, expected):
        self.assertEqual(strip_links(text), expected)

    def test_urls_with_scheme_and_www(self):
        self.assertStripped("see http://spam.example/buy now", "see %s now" % R)
        self.assertStripped("see https://spam.example/a?b=1#c now", "see %s now" % R)
        self.assertStripped("HTTPS://SPAM.EXAMPLE", R)
        self.assertStripped("www.spam.example/x", R)
        self.assertStripped("hxxp://spam.example", R)
        self.assertStripped("hxxps://spam[.]example", R)
        self.assertStripped("ftp://files.example.org/x", R)

    def test_bare_domains(self):
        self.assertStripped("visit example.com today", "visit %s today" % R)
        self.assertStripped("visit site.ru/path/page.html", "visit %s" % R)
        self.assertStripped("my shop: shop.example.co.uk/deals?id=3", "my shop: %s" % R)
        self.assertStripped("t.me/spamchannel", R)
        self.assertStripped("bit.ly/3abcde", R)
        self.assertStripped("example[.]com", R)
        self.assertStripped("пример.рф/страница", R)
        self.assertStripped("spam.example.com:8080/x", R)

    def test_trailing_punctuation_is_kept(self):
        self.assertStripped("Go to example.com.", "Go to %s." % R)
        self.assertStripped("(see www.example.com), please", "(see %s), please" % R)
        self.assertStripped("Is it example.com?", "Is it %s?" % R)

    def test_allow_list(self):
        for ok in [
            "https://doi.org/10.1234/abc.def",
            "http://dx.doi.org/10.1234/abc",
            "doi.org/10.1234/abc",
            "https://btejournal.kz/article/id/13/",
            "btejournal.kz",
            "www.btejournal.kz/articles/",
            "https://mail.btejournal.kz/",
            "HTTPS://BTEJOURNAL.KZ/",
        ]:
            self.assertStripped("read %s ok" % ok, "read %s ok" % ok)

    def test_allow_list_cannot_be_spoofed(self):
        self.assertStripped("btejournal.kz.evil.ru", R)
        self.assertStripped("https://evil.ru/btejournal.kz", R)
        self.assertStripped("https://evil.ru/?u=doi.org", R)
        self.assertStripped("https://doi.org@evil.ru/x", R)
        self.assertStripped("https://evil.ru\\@doi.org", R)
        self.assertStripped("notbtejournal.kz", R)
        self.assertStripped("evildoi.org", R)

    def test_dois_are_kept(self):
        for doi in [
            "10.52209/3136-7542.2024II01",
            "doi:10.1016/j.matdes.2020.109150",
            "10.1000/xyz123.com",
            "10.3390/machines11060658",
        ]:
            self.assertStripped("DOI %s here" % doi, "DOI %s here" % doi)

    def test_emails_are_kept(self):
        for mail_addr in ["john.doe@example.com", "a@mail.ru", "x_y+z@sub.site.kz"]:
            self.assertStripped("write to %s." % mail_addr, "write to %s." % mail_addr)

    def test_no_false_positives(self):
        for text in [
            "e.g. this and i.e. that",
            "et al. found 3.5 and 0.25 and 10.5%",
            "Fig.3 and Eq.(2) and Table 4.1",
            "Version 2.0.1, ASP version v1.2",
            "Ph.D. student, U.S.A. and a.m./p.m.",
            "No.5, p.12, pp.3-8, vol.2",
            "The sample was 12.5 mm long.The next one",
            "St.Petersburg, Dr.Smith, approx.100",
            "file report.pdf, data.csv, main.py, run.sh, README.md",
            "Hello, I am writing about my paper. Thanks!",
            "Prices rose by 3.14 percent in 2.5 years.",
        ]:
            self.assertStripped(text, text)

    def test_multiple_and_idempotent(self):
        text = "a http://x.example b www.y.example c z.com d doi.org/10.1/x"
        once = strip_links(text)
        self.assertEqual(once, "a %s b %s c %s d doi.org/10.1/x" % (R, R, R))
        self.assertEqual(strip_links(once), once)

    def test_html_anchor_and_bbcode(self):
        self.assertStripped(
            '<a href="http://spam.example/x">click</a>',
            "click",
        )
        self.assertStripped("[url=http://spam.example]click[/url]", "click")

    def test_html_body_from_tinymce(self):
        # a link must never swallow the surrounding markup or &nbsp;
        self.assertStripped(
            "<p>Visit http://spam.example/x</p>", "<p>Visit %s</p>" % R
        )
        self.assertStripped("<p>See www.spam.example.</p>", "<p>See %s.</p>" % R)
        self.assertStripped(
            "<p>spam.example.com&nbsp;and more</p>", "<p>%s&nbsp;and more</p>" % R
        )
        self.assertStripped(
            "<p>http://spam.example/a?b=1&amp;c=2&nbsp;next</p>",
            "<p>%s&nbsp;next</p>" % R,
        )
        self.assertStripped(
            '<p><a href="https://spam.example/x">https://spam.example/x</a></p>',
            "<p>%s</p>" % R,
        )
        self.assertStripped(
            '<p>Mine: <a href="https://doi.org/10.1234/abc">https://doi.org/10.1234/abc</a></p>',
            "<p>Mine: https://doi.org/10.1234/abc</p>",
        )
        self.assertStripped("<p>10.1234/abc.def</p>", "<p>10.1234/abc.def</p>")
        self.assertStripped(
            "<p>mail: john@example.com&nbsp;thanks</p>",
            "<p>mail: john@example.com&nbsp;thanks</p>",
        )

    def test_empty(self):
        self.assertEqual(strip_links(""), "")
        self.assertIsNone(strip_links(None))

    @override_settings(CONTACT_FORM_ALLOWED_DOMAINS=("example.org",))
    def test_allow_list_setting(self):
        self.assertStripped("example.org/x doi.org/10.1/x", "example.org/x %s" % R)


@override_settings(CAPTCHA_TYPE="none")
class ContactFormViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.press = helpers.create_press()
        cls.journal_one, cls.journal_two = helpers.create_journals()
        core_models.Contacts.objects.create(
            content_type=ContentType.objects.get_for_model(cls.journal_one),
            object_id=cls.journal_one.pk,
            name="Editor",
            email="editor@example.kz",
            role="Editor-in-Chief",
        )

    def setUp(self):
        self.rate_dir = tempfile.mkdtemp(prefix="contact-rl-test-")
        self.addCleanup(shutil.rmtree, self.rate_dir, True)
        override = override_settings(CONTACT_FORM_RATE_LIMIT_DIR=self.rate_dir)
        override.enable()
        self.addCleanup(override.disable)
        contact_antispam._rate_cache = None
        self.url = reverse("contact")
        mail.outbox = []

    def post(self, ip="203.0.113.7", **extra):
        data = {
            "recipient": "editor@example.kz",
            "sender": "author@example.com",
            "subject": "Question about my paper",
            "body": "Hello, when will the issue be published?",
            "captcha": "",
        }
        data.update(extra)
        return self.client.post(self.url, data, REMOTE_ADDR=ip, follow=False)

    def test_normal_message_is_saved_and_sent(self):
        response = self.post()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(core_models.Contact.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            core_models.Contact.objects.get().client_ip, "203.0.113.7"
        )

    def test_honeypot_is_silently_dropped(self):
        # Janeway silences logging while running tests
        logging.disable(logging.NOTSET)
        self.addCleanup(logging.disable, logging.CRITICAL)
        with self.assertLogs("journal.views", level="INFO") as logs:
            response = self.post(website="http://spam.example")
        # same response as a real submission: redirect back to the form
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.url)
        self.assertEqual(core_models.Contact.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(any("honeypot" in line for line in logs.output))
        # and the success message is shown, exactly like a real message
        page = self.client.get(self.url)
        self.assertContains(page, "Your message has been sent.")

    def test_honeypot_does_not_count_towards_rate_limit(self):
        for _ in range(5):
            self.post(website="x")
        self.assertEqual(self.post().status_code, 302)
        self.assertEqual(core_models.Contact.objects.count(), 1)

    def test_rate_limit_per_ip_per_hour(self):
        for i in range(3):
            self.assertEqual(self.post().status_code, 302, i)
        self.assertEqual(core_models.Contact.objects.count(), 3)
        self.assertEqual(len(mail.outbox), 3)

        blocked = self.post()
        self.assertEqual(blocked.status_code, 200)
        self.assertContains(blocked, "Too many messages")
        self.assertEqual(core_models.Contact.objects.count(), 3)
        self.assertEqual(len(mail.outbox), 3)

        # another address is unaffected
        self.assertEqual(self.post(ip="198.51.100.9").status_code, 302)
        self.assertEqual(core_models.Contact.objects.count(), 4)

    def test_rate_limit_window_expires(self):
        import time as time_module
        from unittest import mock

        real_time = time_module.time()
        for _ in range(3):
            self.post()
        with mock.patch("journal.contact_antispam.time.time", return_value=real_time + 3700):
            self.assertEqual(self.post().status_code, 302)

    def test_invalid_form_does_not_count(self):
        for _ in range(5):
            self.assertEqual(self.post(sender="not-an-email").status_code, 200)
        self.assertEqual(self.post().status_code, 302)

    @override_settings(CONTACT_FORM_MAX_PER_DAY=2, CONTACT_FORM_MAX_PER_HOUR=100)
    def test_daily_cap_uses_database(self):
        self.post()
        self.post()
        # a fresh cache directory (e.g. container recreated) does not reset the daily cap
        contact_antispam._rate_cache = None
        with override_settings(CONTACT_FORM_RATE_LIMIT_DIR=tempfile.mkdtemp()):
            self.assertEqual(self.post().status_code, 200)
        self.assertEqual(core_models.Contact.objects.count(), 2)

    def test_proxy_ip_is_used_behind_nginx(self):
        # private peer (docker bridge) -> X-Real-IP is trusted
        for _ in range(3):
            self.client.post(
                self.url,
                {"recipient": "editor@example.kz", "sender": "a@b.com",
                 "subject": "s", "body": "b", "captcha": ""},
                REMOTE_ADDR="172.18.0.1",
                HTTP_X_REAL_IP="203.0.113.50",
            )
        self.assertEqual(
            core_models.Contact.objects.filter(client_ip="203.0.113.50").count(), 3
        )
        other_visitor = self.client.post(
            self.url,
            {"recipient": "editor@example.kz", "sender": "a@b.com",
             "subject": "s", "body": "b", "captcha": ""},
            REMOTE_ADDR="172.18.0.1",
            HTTP_X_REAL_IP="203.0.113.51",
        )
        self.assertEqual(other_visitor.status_code, 302)
        # a spoofed X-Real-IP sent by a public peer is ignored: the peer address counts
        statuses = []
        for i in range(4):
            statuses.append(
                self.client.post(
                    self.url,
                    {"recipient": "editor@example.kz", "sender": "a@b.com",
                     "subject": "s", "body": "b", "captcha": ""},
                    REMOTE_ADDR="93.184.216.34",
                    HTTP_X_REAL_IP="198.51.100.%d" % (i + 1),
                ).status_code
            )
        self.assertEqual(statuses, [302, 302, 302, 200])

    def test_links_are_stripped_before_saving_and_emailing(self):
        self.post(
            subject="Buy now http://spam.example",
            body="Cheap pills at pills.example.com/shop!\nMy paper: https://doi.org/10.1234/abc "
            "and doi 10.52209/3136-7542.2024II01, mail me: author@example.com",
        )
        contact = core_models.Contact.objects.get()
        self.assertEqual(contact.subject, "Buy now %s" % R)
        self.assertNotIn("spam.example", contact.body)
        self.assertNotIn("pills.example.com", contact.body)
        self.assertIn("%s!" % R, contact.body)
        self.assertIn("https://doi.org/10.1234/abc", contact.body)
        self.assertIn("10.52209/3136-7542.2024II01", contact.body)
        self.assertIn("author@example.com", contact.body)
        sent = mail.outbox[0]
        self.assertNotIn("spam.example", sent.subject + sent.body)
        self.assertNotIn("pills.example.com", sent.body)
        self.assertIn(R, sent.body)

    def test_form_renders_honeypot_and_help_text(self):
        page = self.client.get(self.url)
        html = page.content.decode()
        self.assertIn('name="website"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('tabindex="-1"', html)
        self.assertIn('autocomplete="off"', html)
        self.assertNotIn('name="website" type="hidden"', html)
        self.assertIn("Links are not allowed, except doi.org and btejournal.kz.", html)
        self.assertIn("contact-antispam-config", html)

    def test_form_renders_in_bte_theme(self):
        setting_handler.save_setting("general", "journal_theme", self.journal_one, "BTE")
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200)
        html = page.content.decode()
        # markers of the BTE theme template (the one production renders)
        self.assertIn('<h1 class="sr-only">Contact us</h1>', html)
        self.assertEqual(html.count('name="website"'), 1)
        self.assertIn("Links are not allowed, except doi.org and btejournal.kz.", html)
        self.assertIn("contact-antispam-config", html)


@override_settings(CAPTCHA_TYPE="simple_math")
class ContactFormCaptchaStillWorksTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.press = helpers.create_press()
        cls.journal_one, cls.journal_two = helpers.create_journals()

    def test_math_captcha_is_still_required(self):
        page = self.client.get(reverse("contact"))
        self.assertContains(page, "What is")
        response = self.client.post(
            reverse("contact"),
            {"recipient": "editor@example.kz", "sender": "a@b.com",
             "subject": "s", "body": "b", "captcha_0": "1", "captcha_1": "+"},
            REMOTE_ADDR="198.51.100.20",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(core_models.Contact.objects.count(), 0)
