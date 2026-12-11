"""Dry-run for the ArticleAccess bot filter (JAN-28). Writes nothing.

    manage.py check_bot_filter --ip 57.141.20.1 --ua "meta-webindexer/1.1"
    manage.py check_bot_filter --log /var/log/nginx/access.log
"""
import re
from collections import Counter

from django.core.management.base import BaseCommand

from metrics import bot_filter

LOG_RE = re.compile(
    r'^(\S+) \S+ \S+ \[[^\]]+\] "(\S+) (\S+)[^"]*" (\d+) \S+ "[^"]*" "([^"]*)"'
)
COUNTED = re.compile(
    r"^/(?:en/|ru/|kk/)?article/(?:id/\d+/(?:print/|download/(?:pdf|xml)/)?"
    r"|\d+/galley/\d+/(?:download|view)/)$"
)


class Command(BaseCommand):
    help = "Show what the ArticleAccess bot filter would do (no database writes)."

    def add_arguments(self, parser):
        parser.add_argument("--ip")
        parser.add_argument("--ua", default="")
        parser.add_argument("--log", help="nginx access.log to summarise")

    def handle(self, *args, **options):
        if options["log"]:
            return self.summarise(options["log"])
        reason = bot_filter.classify(options["ip"], options["ua"])
        self.stdout.write(reason or "counted")

    def summarise(self, path):
        total = Counter()
        with open(path, errors="replace") as handle:
            for line in handle:
                m = LOG_RE.match(line)
                if not m:
                    continue
                ip, method, url, status, ua = m.groups()
                if method != "GET" or status != "200":
                    continue
                if not COUNTED.match(url.split("?")[0]):
                    continue
                total[bot_filter.classify(ip, ua) or "counted"] += 1
        for key, value in total.most_common():
            self.stdout.write("%-16s %d" % (key, value))
