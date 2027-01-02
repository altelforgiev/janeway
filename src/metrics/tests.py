import datetime
import pytz

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from freezegun import freeze_time

from metrics import bot_filter
from metrics.models import ArticleAccess
from utils import install
from utils.testing import helpers
from utils.shared import clear_cache


# The Django test client connects from 127.0.0.1, which the bot filter treats as
# one of our own check addresses, so the access tests disable that list.
@override_settings(METRICS_INTERNAL_NETWORKS=[])
class ArticleAccessTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        helpers.create_roles(["author"])
        cls.press = helpers.create_press()
        cls.journal_one, cls.journal_two = helpers.create_journals()
        install.update_settings(management_command=False)

    @override_settings(URL_CONFIG="domain")
    def setUp(self):
        self.article = helpers.create_article(
            self.journal_one,
            with_author=True,
            date_published=datetime.datetime(1988, 4, 24, tzinfo=pytz.UTC),
            stage="Published",
        )
        clear_cache()
        self.article_url = f"/article/id/{self.article.id}"

    def test_article_access_when_view_abstract(self):
        self.client.get(
            self.article_url,
            SERVER_NAME=self.journal_one.domain,
            HTTP_USER_AGENT="Chrome/39.0.2171.95 Safari/537.36",
            follow=True,
        )
        self.assertTrue(
            ArticleAccess.objects.filter(
                article=self.article,
                type="view",
                galley_type=None,
            ).exists(),
            "A 'view' has not been recorded for abstract when no render galley",
        )

    def test_article_access_when_view_render_galley(self):
        galley_type = "html"
        galley = helpers.create_galley(self.article, type=galley_type, public=True)
        self.article.render_galley = galley
        self.article.save()

        self.client.get(
            self.article_url,
            SERVER_NAME=self.journal_one.domain,
            HTTP_USER_AGENT="Chrome/39.0.2171.95 Safari/537.36",
            follow=True,
        )
        self.assertTrue(
            ArticleAccess.objects.filter(
                article=self.article,
                type="view",
                galley_type=galley_type,
            ).exists(),
            "A 'view' has not been recorded for rendered galley",
        )

    def test_NO_article_access_when_view_non_render_galley(self):
        galley_type = "pdf"
        galley = helpers.create_galley(self.article, type=galley_type, public=True)
        self.article.save()

        self.client.get(
            self.article_url,
            SERVER_NAME=self.journal_one.domain,
            HTTP_USER_AGENT="Chrome/39.0.2171.95 Safari/537.36",
            follow=True,
        )
        self.assertFalse(
            ArticleAccess.objects.filter(
                article=self.article,
                type="view",
                galley_type=galley_type,
            ).exists(),
            "A 'view' has mistakenly been recorded against a non-render galley",
        )
        self.assertTrue(
            ArticleAccess.objects.filter(
                article=self.article,
                type="view",
                galley_type=None,
            ).exists(),
            "A 'view' has not been recorded for abstract when no render galley",
        )

    def test_article_access_when_download_galley(self):
        galley_type = "pdf"
        galley = helpers.create_galley(self.article, type=galley_type, public=True)

        galley_url = f"/article/{self.article.pk}/galley/{galley.pk}/download/"
        self.client.get(
            galley_url,
            SERVER_NAME=self.journal_one.domain,
            HTTP_USER_AGENT="Chrome/39.0.2171.95 Safari/537.36",
            follow=True,
        )
        self.assertTrue(
            ArticleAccess.objects.filter(
                article=self.article,
                type="download",
                galley_type=galley_type,
            ).exists(),
            "No 'download' recorded when downloading PDF galley",
        )


BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:135.0) "
    "Gecko/20100101 Firefox/135.0"
)


class BotFilterUnitTests(SimpleTestCase):
    def test_bot_user_agents_are_filtered(self):
        for ua in (
            "Mozilla/5.0 (Macintosh) Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)",
            "Mozilla/5.0 Chrome/145.0.0.0 Safari/537.36 (compatible; meta-webindexer/1.1)",
            "Mozilla/5.0 Chrome/145.0.0.0 Safari/537.36 (compatible; meta-externalagent/1.1)",
            "Mozilla/5.0 (Linux; Android 7.0;) (compatible; PetalBot;+https://webmaster.petalsearch.com/site/petalbot)",
            "Mozilla/5.0 (X11; Linux x86_64) HeadlessChrome/156.0.0.0 Safari/537.36",
            "curl/8.14.1",
            "python-requests/2.32.4",
            "Mozilla/5.0 (compatible; UptimeScan/1.0)",
            "7Siters/1.1 (+https://7ooo.ru/siters/)",
            "Mozilla/5.0 AppleWebKit/537.36 (compatible; GPTBot/1.1)",
            "Mozilla/5.0 AppleWebKit/537.36 (compatible; ChatGPT-User/1.0)",
            "BTE-ops-check/1.0",
            "Mozilla/5.0",
            "",
            None,
        ):
            self.assertTrue(bot_filter.is_bot_user_agent(ua), ua)

    def test_real_browsers_are_kept(self):
        for ua in (
            BROWSER_UA,
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.2 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Mobile Safari/537.36",
        ):
            self.assertFalse(bot_filter.is_bot_user_agent(ua), ua)

    def test_crawler_networks(self):
        # Tencent, Meta, BytePlus, Huawei Cloud sample addresses from the logs
        for ip in ("43.157.147.3", "57.141.20.54", "145.223.149.114", "114.119.133.253"):
            self.assertTrue(bot_filter.is_crawler_ip(ip), ip)
            self.assertEqual(bot_filter.classify(ip, BROWSER_UA), "crawler_network")

    def test_real_reader_ips_are_kept(self):
        # 201.182.50.254 (BR, Firefox, from home page), Kar-Tel KZ, Orange PL,
        # a generic hosting/VPN address and Apple Private Relay style address
        for ip in ("201.182.50.254", "89.42.61.197", "37.99.122.14", "85.92.121.163",
                   "179.56.200.66", "2001:db8::1", "17.241.75.10"):
            self.assertIsNone(bot_filter.classify(ip, BROWSER_UA), ip)

    def test_internal_ips(self):
        for ip in ("94.192.72.0", "94.192.72.3", "127.0.0.1", "::1"):
            self.assertEqual(bot_filter.classify(ip, BROWSER_UA), "internal_ip", ip)
        self.assertIsNone(bot_filter.classify("94.192.72.4", BROWSER_UA))

    @override_settings(METRICS_EXTRA_BOT_NETWORKS=["203.0.113.0/24"])
    def test_extra_networks_setting(self):
        self.assertEqual(bot_filter.classify("203.0.113.9", BROWSER_UA), "crawler_network")

    def test_bad_ip_does_not_raise(self):
        self.assertIsNone(bot_filter.classify("not-an-ip", BROWSER_UA))
        self.assertIsNone(bot_filter.classify(None, BROWSER_UA))


@override_settings(METRICS_INTERNAL_NETWORKS=[])
class BotFilterArticleAccessTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        helpers.create_roles(["author"])
        cls.press = helpers.create_press()
        cls.journal_one, cls.journal_two = helpers.create_journals()
        install.update_settings(management_command=False)

    @override_settings(URL_CONFIG="domain")
    def setUp(self):
        self.article = helpers.create_article(
            self.journal_one,
            with_author=True,
            date_published=datetime.datetime(1988, 4, 24, tzinfo=pytz.UTC),
            stage="Published",
        )
        clear_cache()
        self.article_url = f"/article/id/{self.article.id}"

    def get(self, ua, remote_addr="201.182.50.254", **extra):
        return self.client.get(
            self.article_url,
            SERVER_NAME=self.journal_one.domain,
            HTTP_USER_AGENT=ua,
            REMOTE_ADDR=remote_addr,
            follow=True,
            **extra,
        )

    def test_browser_is_counted_once(self):
        response = self.get(BROWSER_UA)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 1)

    def test_bot_user_agents_are_not_counted(self):
        for ua in ("curl/8.14.1", "(compatible; Applebot/0.1)", "meta-webindexer/1.1"):
            self.assertEqual(self.get(ua).status_code, 200)
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 0)

    def test_crawler_network_is_not_counted(self):
        self.assertEqual(self.get(BROWSER_UA, remote_addr="43.157.147.3").status_code, 200)
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 0)

    def test_forwarded_ip_is_used_behind_proxy(self):
        # direct peer is private (nginx): X-Real-IP is the client address
        self.get(BROWSER_UA, remote_addr="172.18.0.1", HTTP_X_REAL_IP="43.157.147.3")
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 0)
        self.get(BROWSER_UA, remote_addr="172.18.0.1", HTTP_X_REAL_IP="201.182.50.254")
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 1)

    def test_forwarded_ip_is_ignored_from_public_peer(self):
        # a public peer cannot spoof X-Real-IP to dodge or trigger the filter
        self.get(BROWSER_UA, remote_addr="201.182.50.254", HTTP_X_REAL_IP="43.157.147.3")
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 1)

    @override_settings(METRICS_INTERNAL_NETWORKS=None)
    def test_internal_ip_is_not_counted(self):
        self.get(BROWSER_UA, remote_addr="94.192.72.1")
        self.assertEqual(ArticleAccess.objects.filter(article=self.article).count(), 0)
