"""owner 14 Dec: the Instagram duplicate check of Namakkal / Rasipuram 360 also knows one power cut written twice (same cut day + same
place, freshness.same_power_cut) - as on the other pages."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "poster"))
import freshness      # noqa: E402
import post      # noqa: E402


class SamePowerCut(unittest.TestCase):
    def test_same_cut_on_the_page_is_a_duplicate(self):
        row = {"headline_ta": "நாமக்கல் மாவட்டத்தில் நாளை (டிசம்பர் 15) மின்தடை", "headline_en": "", "caption": "", "published": "2026-12-14"}
        with mock.patch.object(post, "ig_recent", lambda p: [("2026-12-14T10:00:00+0000", "வேறு சொற்களில் அதே மின்தடை\\nx")]), \
                mock.patch.object(freshness, "similar", lambda *a, **k: False), \
                mock.patch.object(freshness, "same_power_cut", lambda *a, **k: True) as same:
            self.assertEqual(post.ig_duplicate(row, "namakkal"), "2026-12-14T10:00:00+0000")
            self.assertTrue(same)


if __name__ == "__main__":
    unittest.main()
