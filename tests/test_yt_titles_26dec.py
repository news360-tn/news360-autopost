"""26 Dec: the YouTube title rules of Trichy (27 Nov) on this page too: a long headline is cut at a word end, and the English search word comes
from the HEADLINE (the whole caption once made an accident 'sports news')"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "poster"))
import youtube      # noqa: E402

PAGE = "namakkal"
NAME = youtube.PAGE_EN.get(PAGE, PAGE.title())


class YouTubeTitles(unittest.TestCase):
    def title(self, head, body=""):
        return youtube.details({"caption": head + "\n\n" + body + "\n#News", "timestamp": "2026-11-26T05:00:00+0000"}, PAGE, "x")["title"]

    def test_long_headline_is_cut_at_a_word(self):
        head = "காட்டுப்புத்தூரில் இளைஞரைக் குத்திக் கொன்ற மூவருக்கு ஆயுள் தண்டனை விதித்து தீர்ப்பு"
        t = self.title("🚨 " + head)
        self.assertLessEqual(len(t), youtube.TITLE_MAX)
        self.assertIn("…", t)
        kept = t.split("…")[0].strip()
        self.assertTrue(head.startswith(kept))
        self.assertEqual(" ", head[len(kept)])      # the cut is at a word end
        self.assertTrue(t.endswith(f"| {NAME}"), t)

    def test_topic_comes_from_the_headline(self):
        t = self.title("🚨 பைக் விபத்தில் இளைஞர் பலி", "கபடி போட்டி விளையாட்டு விருது")
        self.assertTrue(t.endswith(f"| {NAME} accident news"), t)

    def test_daily_reels_keep_their_search_word(self):
        t = self.title("இன்றைய ராசிபலன் | 26 நவம்பர் 2026, வியாழக்கிழமை")
        self.assertTrue(t.endswith(f"| {NAME} rasi palan today"), t)
        self.assertNotIn("…", t)


if __name__ == "__main__":
    unittest.main()
