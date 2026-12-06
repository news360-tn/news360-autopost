"""owner 6 Dec: the "News Creation" top-5 mail (poster/top5_mail.py) - power cut first, only a source link that is this news,
only news of the page's own district, never the same news twice."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "poster"))
import top5_mail as T  # noqa: E402


def rec(story, head, caption, src, page="namakkal", at="2026-12-06T10:00:00+00:00"):
    return {"page": page, "story": story, "headline": head, "at": at,
            "caption": caption, "source_comment": f"📰 News Source: தினமலர் - {src}\n📅 News Date: 6 டிசம்பர் 2026"}


POWER = rec("RN-1", "புதன்சந்தையில் செவ்வாய்க்கிழமை மின்தடை",
            "⚡ ...\n\nPudhanchanthai power cut Tuesday 10 AM to 3 PM | Namakkal news\n📍 புதன்சந்தை, நாமக்கல் மாவட்டம் | 8 டிசம்பர் 2026",
            "https://www.dinamani.com/all-editions/edition-dharmapuri/namakkal/2026/Dec/05/power-outage-in-pudhansanthai-on-dec-8",
            at="2026-12-06T04:00:00+00:00")
KOLAR = rec("RN-2", "மாலூரில் எஸ்.சி., எஸ்.டி. தொழில்முனைவோருக்கு நில ஒதுக்கீட்டில் அநீதி",
            "...\n\nKolar SC ST industrial land allotment issue | Narayanaswamy MLA assembly speech\n📍 Malur, Kolar | 06 December 2026",
            "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-apply-for-a-home-garden/4395880")
WATER = rec("RN-3", "திருச்செங்கோடு அருகே கோக்கலையில் உடைந்து கிடக்கும் குடிநீர் குழாய்: மக்கள் அவதி",
            "...\n\nKokkalai broken water pipe | Namakkal news\n📍 கோக்கலை, திருச்செங்கோடு, நாமக்கல் மாவட்டம் | 6 டிசம்பர் 2026",
            "https://pukaarpetti.dailythanthi.com/water/news-69121", at="2026-12-06T12:00:00+00:00")


class TopFiveMail6Dec(unittest.TestCase):
    def test_power_cut_kinds(self):
        self.assertEqual(T.power_kind(POWER), "cut")
        self.assertEqual(T.power_kind(dict(POWER, headline="ராசிபுரம் மின்தடை ரத்து")), "cancelled")
        self.assertEqual(T.power_kind(dict(POWER, headline="ராசிபுரம் மின்தடை ஒத்திவைப்பு")), "postponed")
        self.assertEqual(T.power_kind(WATER), "")

    def test_source_link_must_be_this_news(self):
        self.assertTrue(T.source_matches(POWER, T.source_link(POWER)))
        self.assertFalse(T.source_matches(KOLAR, T.source_link(KOLAR)))      # Kolar story with a home-garden link
        self.assertTrue(T.source_matches(WATER, T.source_link(WATER)))       # no readable slug: kept

    def test_section_is_not_the_slug(self):
        self.assertIn("leopard", T._slug("https://www.dinamalar.com/news/tamil-nadu-district-news-coimbatore/toddler-killed-by-leopard/4395780"))

    def test_only_own_district(self):
        self.assertTrue(T.is_local(POWER, "namakkal", []))
        self.assertFalse(T.is_local(KOLAR, "namakkal", []))

    def test_power_first_and_no_repeat(self):
        now = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)
        chosen, skipped = T.pick({"namakkal": [WATER, KOLAR, POWER]}, {"namakkal": []}, {"sent": {}}, now)
        self.assertEqual([r["story"] for r in chosen["namakkal"]], ["RN-1", "RN-3"])
        self.assertEqual(skipped["source"], 1)
        st = {"sent": {"namakkal:RN-1": {"day": "2026-12-06", "src": "x", "head": POWER["headline"]}}}
        chosen, _ = T.pick({"namakkal": [WATER, POWER]}, {"namakkal": []}, st, now)
        self.assertEqual([r["story"] for r in chosen["namakkal"]], ["RN-3"])

    def test_mail_subject_and_rn_line(self):
        now = datetime(2026, 12, 6, 1, 30, tzinfo=timezone.utc)      # 7 AM IST
        chosen, _ = T.pick({"namakkal": [POWER]}, {"namakkal": []}, {"sent": {}}, now)
        subject, text, _ = T.email(chosen, now)
        self.assertEqual(subject, "News Creation | Top 5 | 06 Dec 2026 | Morning 7 AM")
        self.assertIn("1. ⚡ புதன்சந்தையில்", text)
        self.assertIn("RN numbers: namakkal:RN-1", text)
        self.assertIn("புதிய செய்தி இல்லை", text)


if __name__ == "__main__":
    unittest.main()
