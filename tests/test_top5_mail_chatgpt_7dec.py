"""owner 7 Dec: the top-5 mail is the input of the ChatGPT poster project - every news carries its page, handle, publisher name
(shown in the poster footer) and link, and the mail names its batch (date + AM/PM) so ChatGPT processes each mail once."""
import os
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "poster"))
import top5_mail as T  # noqa: E402
from test_top5_mail_6dec import POWER, WATER  # noqa: E402


class TopFiveMailForChatGPT7Dec(unittest.TestCase):
    def test_publisher_from_the_source_comment(self):
        self.assertEqual(T.publisher(POWER, T.source_link(POWER)), "தினமலர்")

    def test_publisher_from_the_site_when_not_named(self):
        rec = dict(WATER, source_comment="")
        self.assertEqual(T.publisher(rec, "https://pukaarpetti.dailythanthi.com/water/news-69121"), "தினத்தந்தி")
        self.assertEqual(T.publisher(rec, "https://www.example.org/a"), "example.org")

    def test_mail_has_batch_page_handle_and_source(self):
        now = datetime(2026, 12, 7, 1, 30, tzinfo=timezone.utc)      # 7 AM IST
        chosen, _ = T.pick({"namakkal": [POWER]}, {"namakkal": []}, {"sent": {}}, now)
        with mock.patch.dict(os.environ, {"TOP5_SLOT": "AM"}):
            subject, text, html_body = T.email(chosen, now)
        self.assertTrue(subject.startswith("News Creation | Top 5 | 07 Dec 2026"))
        self.assertIn("Batch: 2026-12-07-AM | News: 1", text)
        self.assertIn("==== நாமக்கல் 360 (Namakkal) | page: namakkal | @namakkal360.official ====", text)
        self.assertIn("==== திருப்பூர் 360 (Tirupur) | page: tirupur | @tiruppur360.official ====", text)
        lines = text.split("\n")
        i = lines.index(next(l for l in lines if l.startswith("1. ⚡")))
        self.assertEqual(lines[i + 1], "   Source: தினமலர்")
        self.assertTrue(lines[i + 2].strip().startswith("https://www.dinamani.com/"))
        self.assertIn("Top 5 news is ready", text)
        self.assertIn("Source: தினமலர்", html_body)

    def test_no_rasipuram_page(self):      # owner 7 Dec: Rasipuram 360 is not needed - 7 pages
        self.assertNotIn("rasipuram", T.ORDER)
        self.assertEqual(len(T.ORDER), 7)
        now = datetime(2026, 12, 7, 1, 30, tzinfo=timezone.utc)
        self.assertNotIn("இராசிபுரம் 360", T.email({}, now)[1])
        self.assertTrue(T.is_local(dict(POWER, headline="ராசிபுரத்தில் மின்தடை", caption=""), "namakkal", []))      # the town stays Namakkal news


if __name__ == "__main__":
    unittest.main()
