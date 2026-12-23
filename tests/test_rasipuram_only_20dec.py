"""owner 20 Dec: "Rasipuram page Rasipuram news only collaboration ... Namakkal district already posted that news - not for Rasipuram
... Rasipuram area news post only, that also max 20 news per day". Rasipuram 360 is invited ONLY on Rasipuram-area news (Rasipuram
town, its municipality, its taluk villages - no Salem towns, no district-wide news), at most 20 a day, counted apart from Namakkal 360's
own 20; the collection searches Rasipuram municipality / town panchayat news. Later the same day: Namakkal 360 posts as before
(Rasipuram 360 collaborates); a Rasipuram news Namakkal 360 does not post goes on Rasipuram 360 alone, at most 5 a day.
Then ("Rasipuram has its own followers"): no collaboration for news; every Rasipuram-area news is posted on Rasipuram 360 itself
(its own post), at most 20 a day, and Namakkal 360 posts as before.
owner 23 Dec: Rasipuram 360 alone posts it and invites Namakkal 360 as collaborator (tests/test_collab_rasipuram_23dec.py)."""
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
        self.assertEqual(8, post.CONFIG["rasipuram_daily_max"])      # owner 22 Dec: 8 (was 10)

    def test_only_rasipuram_area(self):
        self.assertTrue(post.near_rasipuram(RASI))
        self.assertTrue(post.near_rasipuram({"headline_ta": "வெண்ணந்தூர் அருகே விபத்து"}))
        self.assertFalse(post.near_rasipuram({"headline_ta": "தலைவாசல் அருகே லாரி மீது வேன் மோதி 3 பேர் உயிரிழப்பு"}))
        self.assertFalse(post.near_rasipuram({"headline_ta": "சேலம் ஆத்தூர் பகுதியில் நாளை மின்தடை"}))
        self.assertFalse(post.near_rasipuram({"headline_ta": "ராசிபுரம், திருச்செங்கோடு பகுதிகளில் கனமழை"}))      # district-wide
        self.assertFalse(post.near_rasipuram({"headline_ta": "நாமக்கல் மாவட்டத்தில் ராசிபுரம் உள்பட 5 இடங்களில் முகாம்"}))

    def test_only_the_rasipuram_post_invites(self):      # owner 23 Dec
        self.assertEqual("", post.collab_page(RASI, "namakkal"))
        self.assertEqual("namakkal", post.collab_page(RASI, "rasipuram"))

    def test_rasipuram_news_on_rasipuram_only(self):      # owner 23 Dec: one post, Namakkal 360 is the collaborator
        self.assertEqual(["rasipuram"], post.pages_of(RASI))
        near = {"story_id": "RN-3", "headline_ta": "வெண்ணந்தூர் அருகே விபத்து", "post_to": "Namakkal 360"}
        self.assertEqual(["rasipuram"], post.pages_of(near))
        self.assertEqual(["namakkal"], post.pages_of(NAM))      # a district news never goes to Rasipuram 360
        self.assertEqual(["namakkal"], post.pages_of({"headline_ta": "நாமக்கல் மாவட்டத்தில் ராசிபுரம் உள்பட 5 இடங்களில் முகாம்"}))

    def test_rasipuram_cap_eight(self):      # owner 21 Dec: 10 a day (December's busiest day had 8)
        now = datetime.now(timezone.utc)
        for i in range(8):
            (self.dir / f"{now:%Y%m%d-%H%M%S}{i:02d}-rasipuram-RN-7{i:02d}.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(post, "evening_hold", return_value=""):
            self.assertIn("at most 8", post.cap_wait(RASI, "rasipuram"))
            self.assertEqual("", post.cap_wait(RASI, "namakkal"))      # Namakkal 360 counts only its own

    def test_a_failed_rasipuram_post_never_holds_the_news(self):
        with mock.patch.object(post, "CACHE", self.dir), mock.patch.object(post, "PAGE", "rasipuram"), \
                mock.patch.object(post, "LIMIT", {}), mock.patch.object(post, "bridge_post") as bp, \
                mock.patch.object(post, "_tries_save") as ts:
            post.report_failure(dict(RASI, row=5), "reel", "Invalid OAuth access token")
            bp.assert_not_called()      # no Hold, no error report
            ts.assert_not_called()
            self.assertTrue(post.rasipuram_solo_off())
            self.assertEqual(["namakkal"], post.pages_of(RASI))      # Namakkal 360 still posts it
            # posted on Rasipuram 360 with the invite: never a second post on Namakkal 360
            self.assertEqual(["rasipuram"], post.pages_of(dict(RASI, reel_link="இராசிபுரம் 360: https://x")))
        tomorrow = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() + 86400, timezone.utc)
        with mock.patch.object(post, "CACHE", self.dir):
            self.assertEqual("", post.rasipuram_solo_off(tomorrow))

    def test_second_page_is_not_a_duplicate_of_the_first(self):
        calls = []
        with mock.patch.dict(post.CONFIG, {"collab_with": ""}), mock.patch.object(post, "page_done", return_value=False), mock.patch.object(post, "limit_reached", return_value=False), \
                mock.patch.object(post, "cap_wait", return_value=""), \
                mock.patch.object(post, "ig_duplicate", side_effect=lambda r, p: "dup" if p in calls else ""), \
                mock.patch.object(post, "run_story_page", side_effect=lambda r, p: calls.append(p) or [("reel", p)]):
            post.run_story(dict(RASI))
        self.assertEqual(["namakkal", "rasipuram"], calls)

    def test_never_in_the_carousel(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn("is_ready_reel(row) or is_rasipuram_area(row) or", src)

    def test_collection_searches_the_municipality(self):
        import allnews
        for q in ("ராசிபுரம் நகராட்சி", "ராசிபுரம் நகர்மன்ற", "Rasipuram municipality", "நாமகிரிப்பேட்டை பேரூராட்சி"):
            self.assertIn(q, allnews.QUERIES)


if __name__ == "__main__":
    unittest.main()
