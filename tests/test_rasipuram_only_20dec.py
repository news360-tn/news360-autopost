"""owner 20 Dec: "Rasipuram page Rasipuram news only collaboration ... Namakkal district already posted that news - not for Rasipuram
... Rasipuram area news post only, that also max 20 news per day". Rasipuram 360 is invited ONLY on Rasipuram-area news (Rasipuram
town, its municipality, its taluk villages - no Salem towns, no district-wide news), at most 20 a day, counted apart from Namakkal 360's
own 20; the collection searches Rasipuram municipality / town panchayat news."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "poster"))
sys.path.insert(0, str(ROOT / "research_free"))
import post  # noqa: E402

RASI = {"story_id": "RN-1", "headline_ta": "ராசிபுரத்தில் சட்டவிரோத நிலத்தடி நீர் விற்பனை", "post_to": "Rasipuram 360 (collab: Namakkal 360)"}
NAM = {"story_id": "RN-2", "headline_ta": "நாமக்கல்லில் முட்டை விலை உயர்வு", "post_to": "Namakkal 360"}


class RasipuramOnly20Dec(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.p = mock.patch.object(post, "POSTED_DIR", self.dir)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def _posted(self, n, collab):
        now = datetime.now(timezone.utc)
        for i in range(n):
            rec = {"page": "namakkal", "story": f"RN-{900 + i}{collab}"}
            if collab:
                rec["collab"] = collab
            (self.dir / f"{now:%Y%m%d-%H%M%S}{i:02d}-namakkal-RN-{900 + i}{collab}.json").write_text(json.dumps(rec), encoding="utf-8")

    def test_config(self):
        words = post.CONFIG["collab_near_words"]
        for w in ("ஆத்தூர்", "attur", "வாழப்பாடி", "தலைவாசல்", "பெத்தநாயக்கன்பாளையம்"):
            self.assertNotIn(w, words)
        self.assertEqual(20, post.CONFIG["rasipuram_daily_max"])

    def test_only_rasipuram_area(self):
        self.assertTrue(post.near_rasipuram(RASI))
        self.assertTrue(post.near_rasipuram({"headline_ta": "வெண்ணந்தூர் அருகே விபத்து"}))
        self.assertFalse(post.near_rasipuram({"headline_ta": "தலைவாசல் அருகே லாரி மீது வேன் மோதி 3 பேர் உயிரிழப்பு"}))
        self.assertFalse(post.near_rasipuram({"headline_ta": "சேலம் ஆத்தூர் பகுதியில் நாளை மின்தடை"}))
        self.assertFalse(post.near_rasipuram({"headline_ta": "ராசிபுரம், திருச்செங்கோடு பகுதிகளில் கனமழை"}))      # district-wide
        self.assertFalse(post.near_rasipuram({"headline_ta": "நாமக்கல் மாவட்டத்தில் ராசிபுரம் உள்பட 5 இடங்களில் முகாம்"}))
        self.assertEqual("", post.collab_page(NAM, "namakkal"))
        self.assertEqual("", post.collab_page({"headline_ta": "நாமக்கல் மாவட்ட ஆட்சியர் அறிவிப்பு", "post_to": "Namakkal 360 (collab: Rasipuram 360)"}, "namakkal"))

    def test_twenty_a_day(self):
        self._posted(19, "rasipuram")
        self.assertEqual(19, post.rasipuram_today())
        self.assertEqual("rasipuram", post.collab_page(RASI, "namakkal"))
        self._posted(1, "rasipuram2")
        (next(self.dir.glob("*rasipuram2.json"))).write_text(json.dumps({"collab": "rasipuram"}), encoding="utf-8")
        self.assertEqual(20, post.rasipuram_today())
        self.assertEqual("", post.collab_page(RASI, "namakkal"))      # the 21st goes out on Namakkal 360 only

    def test_counted_apart_from_namakkal(self):
        self._posted(20, "")      # Namakkal 360's own 20 are out
        with mock.patch.object(post, "evening_hold", return_value=""):
            self.assertEqual("", post.cap_wait(RASI, "namakkal"))      # Rasipuram news still goes
            self.assertIn("already has 20 news", post.cap_wait(NAM, "namakkal"))
        self.tmp2 = None

    def test_rasipuram_news_do_not_fill_namakkal(self):
        self._posted(12, "rasipuram")
        self._posted(5, "")
        with mock.patch.object(post, "evening_hold", return_value=""):
            self.assertEqual("", post.cap_wait(NAM, "namakkal"))

    def test_record_keeps_the_collaborator(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn('rec["collab"] = COLLAB', src)

    def test_collection_searches_the_municipality(self):
        import allnews
        for q in ("ராசிபுரம் நகராட்சி", "ராசிபுரம் நகர்மன்ற", "Rasipuram municipality", "நாமகிரிப்பேட்டை பேரூராட்சி"):
            self.assertIn(q, allnews.QUERIES)


if __name__ == "__main__":
    unittest.main()
