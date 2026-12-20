"""owner 20 Dec: "Rasipuram page Rasipuram news only collaboration ... Namakkal district already posted that news - not for Rasipuram
... Rasipuram area news post only, that also max 20 news per day". Rasipuram 360 is invited ONLY on Rasipuram-area news (Rasipuram
town, its municipality, its taluk villages - no Salem towns, no district-wide news), at most 20 a day, counted apart from Namakkal 360's
own 20; the collection searches Rasipuram municipality / town panchayat news. Later the same day: Namakkal 360 posts as before
(Rasipuram 360 collaborates); a Rasipuram news Namakkal 360 does not post goes on Rasipuram 360 alone, at most 5 a day."""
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

    def _namakkal_full(self):
        self._posted(20, "")      # Namakkal 360's 20 news of the day are out

    def test_namakkal_posts_rasipuram_news_while_it_has_room(self):
        self._posted(10, "")
        self.assertEqual(["namakkal"], post.pages_of(RASI))
        self.assertEqual("rasipuram", post.collab_page(RASI, "namakkal"))      # one post, Rasipuram 360 collaborates

    def test_missed_rasipuram_news_goes_on_rasipuram_alone(self):
        self._namakkal_full()
        with mock.patch.object(post, "limit_reached", return_value=False):
            self.assertEqual(["rasipuram"], post.pages_of(RASI))
            self.assertEqual("", post.collab_page(RASI, "rasipuram"))
            self.assertEqual(["namakkal"], post.pages_of(NAM))      # a district news never goes to Rasipuram 360
            self.assertEqual(["namakkal"], post.pages_of(dict(RASI, category="மின் தடை")))      # a power cut stays on Namakkal 360
            self.assertEqual(["namakkal"], post.pages_of(dict(RASI, reel_link="நாமக்கல் 360: https://x")))      # already on Namakkal

    def test_five_a_day_on_rasipuram(self):
        self._namakkal_full()
        now = datetime.now(timezone.utc)
        for i in range(5):
            (self.dir / f"{now:%Y%m%d-%H%M%S}{i:02d}-rasipuram-RN-7{i}.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(post, "limit_reached", return_value=False):
            self.assertEqual(5, post.rasipuram_solo_today())
            self.assertEqual(["namakkal"], post.pages_of(RASI))      # the 6th waits for Namakkal 360
            self.assertEqual(["rasipuram"], post.pages_of(dict(RASI, reel_link="இராசிபுரம் 360: https://x")))      # one already there stays

    def test_rasipuram_paused_falls_back(self):
        self._namakkal_full()
        with mock.patch.object(post, "limit_reached", return_value=True):
            self.assertEqual(["namakkal"], post.pages_of(RASI))

    def test_a_failed_rasipuram_post_goes_back_to_namakkal(self):
        self._namakkal_full()
        with mock.patch.object(post, "CACHE", self.dir), mock.patch.object(post, "PAGE", "rasipuram"), \
                mock.patch.object(post, "LIMIT", {}), mock.patch.object(post, "bridge_post") as bp, \
                mock.patch.object(post, "_tries_save") as ts:
            post.report_failure(dict(RASI, row=5), "reel", "Invalid OAuth access token")
            bp.assert_not_called()      # no Hold, no error report
            ts.assert_not_called()      # no retry count on Rasipuram 360
            self.assertTrue(post.rasipuram_solo_off())
            self.assertTrue(post.LIMIT["rasipuram"])
            with mock.patch.object(post, "limit_reached", return_value=False):
                self.assertEqual(["namakkal"], post.pages_of(RASI))      # back to Namakkal 360 (with the collaboration)
        tomorrow = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() + 86400, timezone.utc)
        with mock.patch.object(post, "CACHE", self.dir):
            self.assertEqual("", post.rasipuram_solo_off(tomorrow))

    def test_namakkal_cap_unchanged(self):
        self._namakkal_full()
        with mock.patch.object(post, "evening_hold", return_value=""):
            self.assertIn("already has 20 news", post.cap_wait(NAM, "namakkal"))
            self.assertIn("already has 20 news", post.cap_wait(RASI, "namakkal"))      # Namakkal 360 counts it as before
        self.assertEqual(5, post.CONFIG["rasipuram_solo_max"])

    def test_never_in_the_carousel(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn("is_ready_reel(row) or is_rasipuram_area(row) or", src)

    def test_record_keeps_the_collaborator(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn('rec["collab"] = COLLAB', src)

    def test_collection_searches_the_municipality(self):
        import allnews
        for q in ("ராசிபுரம் நகராட்சி", "ராசிபுரம் நகர்மன்ற", "Rasipuram municipality", "நாமகிரிப்பேட்டை பேரூராட்சி"):
            self.assertIn(q, allnews.QUERIES)


if __name__ == "__main__":
    unittest.main()
