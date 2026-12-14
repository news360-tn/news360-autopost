"""Regression tests built from real cases the pipeline got wrong (26-27 Oct 2026). Run before every push:

    python3 -m unittest discover -s tests -v

Each test names the real story that broke, so a failure says which old problem has come back."""
from unittest import mock
import ast, datetime, json, os, re, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("poster", "research_free", "reel"):
    sys.path.insert(0, str(ROOT / d))

import freshness as fr          # noqa: E402
import allnews                  # noqa: E402
import collect                  # noqa: E402
import post                     # noqa: E402

IST = fr.IST
TODAY = datetime.datetime.now(IST).date()


def from_file(path, names, extra=None):
    """load only some top-level functions/assignments of a file (reel4.py needs a browser library to import as a whole)"""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    body = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in names)
            or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in names)]
    ns = {"os": os, "sys": sys, "json": json, "re": re, "Path": Path, "__file__": str(path), "html": __import__("html")}
    ns.update(extra or {})
    exec(compile(ast.Module(body, []), str(path), "exec"), ns)
    return ns


class DuplicateCheck(unittest.TestCase):
    def test_prisoner_is_not_the_rss_march(self):      # 27 Oct: the escaped-prisoner news was skipped as a 'duplicate'
        self.assertFalse(fr.similar("நாமக்கல்லில் நீதிமன்ற உத்தரவுப்படி ஆர்எஸ்எஸ் அணிவகுப்பு ஊர்வலம்",
                                    "நாமக்கல் நீதிமன்றத்திலிருந்து  தப்பியோடிய கைதி பிடிப்பு", 0.55))

    def test_bus_death_is_not_roof_fall(self):
        self.assertFalse(fr.similar("வேலகவுண்டம்பட்டி அருகே தனியார் பேருந்து மோதி தொழிலாளி உயிரிழப்பு",
                                    "வீட்டின் கூரை மேலிருந்து விழுந்த தொழிலாளி உயிரிழப்பு", 0.55))

    def test_same_news_other_words_still_duplicate(self):
        self.assertTrue(fr.similar("100 ஆண்டுகளான புளியமரம் சாலையின் குறுக்கே சாய்ந்தது",
                                   "சேந்தமங்கலம் அருகே 100 ஆண்டு புளியமரம் சாலையில் சாய்ந்தது", 0.55))
        self.assertTrue(fr.similar("நாமக்கல்லில் நீதிமன்ற உத்தரவுப்படி ஆர்எஸ்எஸ் அணிவகுப்பு ஊர்வலம்",
                                   "நாமக்கல்லில் ஆா்எஸ்எஸ் அணிவகுப்பு ஊா்வலம்", 0.55))      # old print form ா் = ர்

    def test_different_numbers_are_different_events(self):      # 26 Oct: RN-111 vs RN-62
        self.assertTrue(fr.different_numbers("சூதாடிய 8 பேர் கைது", "சூதாடிய 6 பேர் கைது"))

    def test_power_cut_other_place_not_duplicate(self):      # 27 Oct: RN-131 skipped as a 'duplicate' of an older power cut
        a = "காளப்பநாயக்கன்பட்டி துணை மின் நிலையப் பராமரிப்பு: நாளை காலை 9 முதல் மதியம் 2 வரை மின் தடை"
        b = "பூளவாடி துணை மின் நிலையப் பராமரிப்பு: நாளை காலை 9 முதல் மதியம் 2 வரை மின் தடை"
        self.assertFalse(fr.similar(b, a, 0.62, f"{TODAY:%d %b %Y}, 02:00"))
        self.assertTrue(fr.similar(a, a, 0.62, f"{TODAY:%d %b %Y}, 02:00"))
        old = TODAY - datetime.timedelta(days=15)
        self.assertFalse(fr.similar(a, a, 0.62, f"{old:%d %b %Y}, 10:00"))      # same substation, an older notice

    def test_writer_same_news(self):
        self.assertTrue(collect.same_news("மழையால் நாமக்கல் கலெக்டர் குடியிருப்பின் சுற்றுச்சுவர் இடிந்தது",
                                          "கனமழை: நாமக்கல் ஆட்சியர் பங்களா சுவர் இடிந்து விழுந்தது"))

    def test_writer_other_news_not_duplicate(self):      # 28 Oct: three new stories were skipped as 'similar to a filed story'
        now = f"{TODAY:%d %b %Y}, 06:00"
        old = f"{TODAY - datetime.timedelta(days=6):%d %b %Y}, 06:00"
        self.assertFalse(collect.same_news("நாமக்கல்லில் மரவள்ளி விவசாயிகள் பிரச்னை: அக். 30-ல் முத்தரப்புக் கூட்டம்",
                                           "30ல் விவசாயிகள் குறைதீர் கூட்டம்", now))      # RN-140: two shared words only
        self.assertFalse(collect.same_news("🗑️ குப்பையுடன் தேங்கிய மழைநீர் – சுகாதார சீர்கேடு",
                                           "சர்வீஸ் சாலையில் குவிக்கும் குப்பையால் சுகாதார சீர்கேடு", old))      # RN-69: days older
        self.assertTrue(collect.same_news("கலெக்டர் அலுவலகத்தில் முதியவர் தீக்குளிக்க முயற்சி: நிலத் தகராறு",
                                          "முதியவர் தீக்குளிக்க முயற்சி கலெக்டர் ஆபீசில் பரபரப்பு", now))      # RN-146: real repeat


class LearnedPriority(unittest.TestCase):
    """28 Oct: power cuts and jobs (our most watched news) were scored -0.5 as 'civic' / 'education_jobs'"""

    def test_power_cut_and_jobs_have_own_topic(self):
        import learned
        self.assertEqual("power_cut", learned.topic("நாளை காளப்பநாயக்கன்பட்டி உள்ளிட்ட 9 பகுதிகளில் மின் தடை: சாலை பணி"))
        self.assertEqual("jobs", learned.topic("நாமக்கல்லில் 23ஆம் தேதி தனியார் வேலைவாய்ப்பு முகாம்"))
        self.assertEqual("education", learned.topic("TNPSC குரூப் 4 தேர்வுக்கு இலவசப் பயிற்சி"))      # 'தேர்' (chariot) is not temple
        real = learned.load
        learned.load = lambda: {"topic_weight": {"civic": -0.5, "education": -0.5}}      # not measured yet: the starting weight is used
        try:
            self.assertGreater(learned.boost("நாளை 9 பகுதிகளில் மின் தடை"), 0)
            self.assertGreater(learned.boost("தனியார் வேலைவாய்ப்பு முகாம்"), 0)
        finally:
            learned.load = real


class PowerCutTiming(unittest.TestCase):
    A = "காளப்பநாயக்கன்பட்டி துணை மின் நிலையப் பராமரிப்பு: நாளை காலை 9 முதல் மதியம் 2 வரை மின் தடை"

    def at(self, h, m=0):
        return datetime.datetime.combine(TODAY, datetime.time(h, m), IST)

    def test_late_notice_not_posted(self):      # 27 Oct: RN-131 (cut until 2 pm) went out at 13:42
        y = TODAY - datetime.timedelta(days=1)
        self.assertIn("too late", fr.power_cut_over(self.A, "", f"{y} 18:33", self.at(13, 35)))
        self.assertEqual("", fr.power_cut_over(self.A, "", f"{y} 18:33", self.at(10, 0)))

    def test_tomorrow_cut_posted_today(self):
        self.assertEqual("", fr.power_cut_over(self.A, "", f"{TODAY} 18:33", self.at(21, 0)))

    def test_english_and_evening_end(self):
        y = TODAY - datetime.timedelta(days=1)
        self.assertIn("14:00", fr.power_cut_over("Power cut in Rasipuram tomorrow", "Power cut from 9 am to 2 pm", f"{y}", self.at(13, 45)))
        self.assertIn("17:00", fr.power_cut_over("நாமக்கல்லில் இன்று காலை 9 முதல் மாலை 5 வரை மின்தடை", "", f"{TODAY}", self.at(16, 45)))


class NewsDate(unittest.TestCase):
    def test_date_from_link(self):      # 27 Oct: the Sheet had no publish date for RN-131
        self.assertEqual(datetime.date(2026, 10, 26), fr.news_date("", "https://www.dinamani.com/all-editions/edition-dharmapuri/namakkal/2026/Oct/26/x"))
        self.assertEqual(datetime.date(2026, 10, 23), fr.news_date("", "https://www.dinakaran.com/district/namakkal-231026-3/"))
        self.assertEqual(datetime.date(2026, 10, 25), fr.news_date("2026-10-25T09:00:00Z", ""))


class PostingGate(unittest.TestCase):
    def setUp(self):
        post.ALL_ROWS = []

    def row(self, **k):
        r = {"story_id": "RN-T1", "headline_ta": "மோகனூரில் தடை செய்யப்பட்ட புகையிலை விற்ற 2 பேர் கைது", "headline_en": "Two held for selling banned tobacco in Mohanur",
             "category": "குற்றம்", "location": "மோகனூர், நாமக்கல்", "caption": "மோகனூரில் புகையிலை விற்ற இருவர் கைது",
             "published": f"{TODAY}", "source": "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/x/1",
             "researched": f"{TODAY:%d %b %Y}, 06:25", "post_status": "", "notes": "", "batch": "", "review": "Auto"}
        r.update(k)
        return r

    def test_today_news_posts(self):
        self.assertEqual("", post.skip_reason(self.row()))

    def test_two_day_old_news_not_posted(self):      # 27 Oct: RN-103 (25 Oct RSS march) went out two days late
        old = TODAY - datetime.timedelta(days=2)
        self.assertIn("older than yesterday", post.skip_reason(self.row(published=f"{old}", researched=f"{old:%d %b %Y}, 01:50")))

    def test_old_news_by_link_date(self):
        old = TODAY - datetime.timedelta(days=3)
        self.assertIn("older than yesterday", post.skip_reason(self.row(
            published="", source=f"https://www.dinamani.com/all-editions/edition-dharmapuri/namakkal/{old:%Y/%b/%d}/x")))

    def test_other_district_not_posted(self):      # 26 Oct: Attur / Salem stories slipped through
        self.assertTrue(post.skip_reason(self.row(headline_ta="ஆத்தூரில் பேருந்து விபத்து: 5 பேர் காயம்", location="ஆத்தூர், சேலம்",
                                                  caption="ஆத்தூர் அருகே விபத்து")))


class DistrictFilter(unittest.TestCase):
    def test_link_district(self):
        self.assertEqual("namakkal", allnews.url_district("https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/central-media-crowds/4360211"))
        self.assertEqual("namakkal", allnews.url_district("https://www.dinamani.com/all-editions/edition-dharmapuri/namakkal/2026/Oct/26/x"))
        self.assertEqual("virudhunagar", allnews.url_district("https://www.dinamani.com/all-editions/edition-madurai/virudhunagar/2026/Oct/26/x"))

    def test_places(self):
        for t in ("இராசிபுரத்தில்", "மல்லசமுத்திரத்தில் தீ", "Kolli Hills rain", "வேலகவுண்டம்பட்டியில்"):
            self.assertTrue(allnews.has_place(t), t)
        self.assertTrue(allnews.other_district("சேலத்தில் கனமழை"))


class Recheck(unittest.TestCase):
    URL = "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/central-media-crowds/4360211"

    def test_rejected_district_page_story_checked_again_once(self):      # 27 Oct: centre-median / Star 3.0 stayed 'checked earlier'
        st = {"s": "notdistrict", "n": 0}
        self.assertTrue(collect.recheck_once(st, self.URL))
        self.assertNotIn("s", st)      # the writer must not see the old verdict
        st["s"] = "notdistrict"
        self.assertFalse(collect.recheck_once(st, self.URL))      # only once

    def test_old_duplicate_checked_again(self):      # the escaped-prisoner news
        st = {"s": "dup", "n": 0}
        self.assertTrue(collect.recheck_once(st, "https://news.google.com/x"))

    def test_other_district_not_rechecked(self):
        self.assertFalse(collect.recheck_once({"s": "notdistrict"}, "https://www.dinamani.com/all-editions/edition-madurai/virudhunagar/2026/Oct/26/x"))


class DinamalarList(unittest.TestCase):
    def test_reads_whole_list(self):      # 27 Oct: only the first 8 stories were read; the 140 mm rain report was missed
        import sources
        page = ('<a href="/news/tamil-nadu-district-news-namakkal/2-held-for-selling-tobacco/4360215">x</a>'
                '{"url":"/news/tamil-nadu-district-news-namakkal/4360205/140--rain-recorded-in-district-people-rejoice"}')
        old = sources._get
        sources._get = lambda u: page
        try:
            links = sources.candidate_links(60)
        finally:
            sources._get = old
        self.assertEqual(2, len(links))
        self.assertTrue(any(l.endswith("/140--rain-recorded-in-district-people-rejoice/4360205") for l in links))


class Reel(unittest.TestCase):
    def test_no_b_tags_on_screen(self):      # 27 Oct: '<b>90,703</b>' showed in a reel
        E = from_file(ROOT / "reel" / "reel4.py", {"E"})["E"]
        self.assertEqual("90,703", E("<b>90,703</b>"))
        self.assertEqual("5 &lt; 7", E("5 < 7"))

    def test_google_voice_free_only(self):      # owner 27 Oct: Google voice only inside the free allowance, else Valluvar
        ns = from_file(ROOT / "reel" / "reel4.py", {"voice_setting", "pick_voice", "google_used_this_month", "google_record", "_gv_dir", "_GV"})
        with tempfile.TemporaryDirectory() as tmp:
            ns["_gv_dir"] = lambda: Path(tmp)
            os.environ["GOOGLE_TTS_API_KEY"] = "test"
            try:
                spec = {"story": "RN-142", "sentences": [{"say": "அ" * 1300}]}
                self.assertEqual("google", ns["pick_voice"](spec)[0].get("engine"))
                self.assertEqual("google", ns["pick_voice"]({"story": "RN-143", "sentences": spec["sentences"]})[0].get("engine"))      # every reel, odd numbers too
                month = datetime.datetime.now(IST).strftime("%Y-%m")
                (Path(tmp) / f"RN-2_gvoice_{month}.json").write_text(json.dumps({"chars": 699500}))
                self.assertEqual("edge", ns["pick_voice"]({"story": "RN-144", "sentences": spec["sentences"]})[0].get("engine"))
                cfg = json.loads((ROOT / "poster" / "config.json").read_text())
                self.assertLessEqual(cfg["reel_voice_alt"]["free_chars_per_month"], 1000000, "never above Google's free tier")
            finally:
                os.environ.pop("GOOGLE_TTS_API_KEY", None)
        os.environ.pop("GOOGLE_TTS_API_KEY", None)
        self.assertEqual("edge", ns["pick_voice"]({"story": "RN-146", "sentences": [{"say": "அ"}]})[0].get("engine"))      # no key -> Valluvar


class Images(unittest.TestCase):
    def test_cover_dev_scenes_schnell(self):      # owner 27 Oct: cost saving, every picture still made for this news
        import imagegen
        calls = []
        old_fal, old_size, old_key = imagegen._fal, imagegen.to_story_size, os.environ.get("FAL_KEY")
        imagegen._fal = lambda p, s, k, model=None: calls.append(model) or b"img"
        imagegen.to_story_size = lambda b: b
        os.environ["FAL_KEY"] = "test"
        try:
            imagegen.generate("p", 1); imagegen.generate("p", 1, cheap=True)
        finally:
            imagegen._fal, imagegen.to_story_size = old_fal, old_size
            if old_key is None:
                os.environ.pop("FAL_KEY", None)
            else:
                os.environ["FAL_KEY"] = old_key
        self.assertEqual(["fal-ai/flux/dev", "fal-ai/flux/schnell"], calls)
        self.assertNotEqual("1", os.environ.get("REUSE_IMAGES"), "older pictures are never reused")


class PrimeTime(unittest.TestCase):
    """owner 19 Nov: news posts in the best-performing windows (05:00-12:00, 15:00-18:00 IST) - when a window opens every ready news posts
    at once, news written inside a window posts at once, news written outside waits for the next window; power cuts post at once;
    nothing is dropped (a news waiting 18 h posts anyway)"""
    def at(self, h, m=0, day=0):
        return datetime.datetime.combine(TODAY, datetime.time(h, m), IST) + datetime.timedelta(days=day)

    def row(self, title, h, m=0):
        return {"story_id": "RN-T", "headline_ta": title, "headline_en": "", "category": "", "researched": self.at(h, m).strftime("%d %b %Y, %H:%M")}

    def wait(self, row, now, waited=1.0, urgent_topics=()):
        pt = json.loads((ROOT / "tests" / "data" / "prime_time_10dec.json").read_text(encoding="utf-8"))      # owner 12 Dec: the 10 Dec window rules, frozen
        sys.path.insert(0, str(ROOT / "research_free"))
        import learned
        with mock.patch.object(post, "age_hours", return_value=waited), mock.patch.dict(post.CONFIG, {"prime_time": pt}), \
                mock.patch.object(learned, "load", return_value={"urgent_topics": list(urgent_topics)}):
            return post.prime_wait(row, now)

    def test_windows_switched_on(self):      # owner 27 Nov: 06:00-22:00 every news at once; at night only urgent news (frozen 10 Dec copy)
        pt = json.loads((ROOT / "tests" / "data" / "prime_time_10dec.json").read_text(encoding="utf-8"))
        self.assertTrue(pt["enabled"])
        self.assertEqual(pt["windows"], [["06:00", "12:00"], ["14:00", "22:00"]])      # owner 10 Dec: 12:00-14:00 urgent news only (per-page time study)
        self.assertEqual(pt["quiet_ist"], [])
        self.assertEqual(pt["immediate"], "priority")
        self.assertFalse(pt["starts"])

    def test_inside_a_window_at_once_outside_waits(self):
        news = "கோவில் கும்பாபிஷேக விழா"
        for now, expect in (((3, 30), "night"), ((5, 59), "night"), ((6, 0), ""), ((9, 30), ""), ((14, 30), ""), ((16, 0), ""), ((21, 59), ""),
                            ((22, 0), "night"), ((23, 59), "night"), ((0, 0), "night")):
            got = self.wait(self.row(news, 0, 30), self.at(*now))
            if expect:
                self.assertIn(expect, got, now)
            else:
                self.assertEqual("", got, now)

    def test_urgent_news_posts_at_night(self):      # owner 27 Nov: an upcoming power cut or a 10k-view topic posts at any hour
        for h in (23, 2, 5):
            self.assertEqual("", self.wait(self.row("காளப்பநாயக்கன்பட்டி பகுதியில் நாளை மின் தடை", 21, 30), self.at(h)), h)
        crime = "ராசிபுரத்தில் நகை திருட்டு: 2 பேர் கைது"
        self.assertEqual("", self.wait(self.row(crime, 1, 0), self.at(2), urgent_topics=["crime"]))
        self.assertIn("night", self.wait(self.row(crime, 1, 0), self.at(2), urgent_topics=["accident"]))
        for title in ("தனியார் பேருந்து மோதி தொழிலாளி உயிரிழப்பு", "கனமழை எச்சரிக்கை", "ஆட்சியர் அறிவிப்பு: சிறப்பு முகாம்"):
            self.assertEqual("", self.wait(self.row(title, 13, 50), self.at(13, 55)), title)

    def test_long_wait_never_posts_at_night(self):      # owner 27 Nov: outside 06:00-22:00 only urgent news, however long it waited
        self.assertIn("night", self.wait(self.row("கோவில் கும்பாபிஷேக விழா", 21, 30), self.at(3, day=1), waited=19))
        self.assertEqual("", self.wait(self.row("கோவில் கும்பாபிஷேக விழா", 21, 30), self.at(6, day=1), waited=21))


class ReelOpening(unittest.TestCase):
    """owner 27 Oct (change 1): the most striking fact is spoken first"""
    def test_punch_line(self):
        ns = from_file(ROOT / "reel" / "reel4.py", {"punch_line", "punch_on", "end_mark", "QUESTION_END"})
        self.assertEqual("90,703 குழந்தைகளுக்கு வைட்டமின் ஏ முகாம்!", ns["punch_line"]({"hook": ["குழந்தைகளுக்கு வைட்டமின் ஏ முகாம்", "<b>90,703</b>"]}))
        self.assertEqual("நாளை மின் தடை!", ns["punch_line"]({"hook": ["நாளை மின் தடை", "9 பகுதிகளில் மின் தடை - முழுப் பட்டியல் கீழே பாருங்கள்"]}))
        self.assertEqual("எழுத்தாளர் வரி", ns["punch_line"]({"punch": "<b>எழுத்தாளர்</b> வரி", "hook": ["x", "1"]}))
        # owner 14 Dec: a question headline stays a question ("...நிற்கிறதா!" was spoken as an exclamation); never "?!" / ".!"
        self.assertEqual("கோவையில் நடைபாதை நீக்கம் நிற்கிறதா?", ns["punch_line"]({"hook": ["கோவையில் நடைபாதை நீக்கம் நிற்கிறதா", ""]}))
        self.assertEqual("மேம்பாலப் பணி தொடர்கிறதா?", ns["punch_line"]({"hook": ["மேம்பாலப் பணி தொடர்கிறதா?", ""]}))
        self.assertEqual("பஸ் சேவை மீண்டும் தொடருமா?", ns["punch_line"]({"hook": ["பஸ் சேவை மீண்டும் தொடருமா", ""]}))
        self.assertEqual("கொலையாளி யார்?", ns["punch_line"]({"hook": ["கொலையாளி யார்", ""]}))
        self.assertEqual("நாளை மின் தடை!", ns["punch_line"]({"hook": ["நாளை மின் தடை!", ""]}))
        self.assertEqual("மெட்ரோ ரயில் திட்டம்.", ns["punch_line"]({"hook": ["மெட்ரோ ரயில் திட்டம்.", ""]}))
        self.assertEqual("கவுன்சிலர் ராஜினாமா!", ns["punch_line"]({"hook": ["கவுன்சிலர் ராஜினாமா", ""]}))      # -மா that is not a question
        # owner 28 Oct: the reel opens with the one-line story itself (first 2-3 s), not a separate punch line
        self.assertFalse(json.loads((ROOT / "poster" / "config.json").read_text()).get("reel_punch"))


class ReelWords(unittest.TestCase):
    """owner 27 Oct: no double reading, full dates, everyday Tamil Nadu words in voice, subtitles and cards"""
    ns = None

    @classmethod
    def setUpClass(cls):
        cls.ns = from_file(ROOT / "reel" / "reel4.py", {"everyday", "everyday_on", "EVERYDAY", "fix_dates", "strip_phones", "MONTHS_TA", "repeats", "_words", "punch_line", "end_mark", "QUESTION_END"})

    def test_everyday_words(self):
        e = self.ns["everyday"]
        self.assertEqual("தனியார் பஸ் மோதி டூவீலரில் சென்ற", e("தனியார் பேருந்து மோதி இருசக்கர வாகனத்தில் சென்ற"))
        self.assertEqual("மாவட்ட கலெக்டர் மதுபாலன், கலெக்டரிடம் மனு", e("மாவட்ட ஆட்சியர் மதுபாலன், ஆட்சியரிடம் மனு"))
        self.assertEqual("போலீசார் விசாரணை", e("காவல்துறையினர் விசாரணை"))
        self.assertEqual("திமுக ஆட்சியில்", e("திமுக ஆட்சியில்"))      # 'in rule' is not 'Collector'

    def test_full_dates(self):
        f, T = self.ns["fix_dates"], datetime.date(2026, 10, 27)
        self.assertEqual("முகாம் அக்டோபர் 30ஆம் தேதி வரை நடைபெறும்.", f("முகாம் <b>30</b> வரை நடைபெறும்.", T))
        self.assertEqual("அக்டோபர் 22ஆம் தேதி மணிகட்டிபுதூர்", f("22-ஆம் தேதி மணிகட்டிபுதூர்", T))
        for keep in ("அக்டோபர் 28 அன்று", "மாலை 4:30 வரை", "10.30 வரை", "5 வயது வரையுள்ள"):
            self.assertEqual(keep, f(keep, T))

    def test_no_double_reading(self):
        self.assertTrue(self.ns["repeats"]("தனியார் பஸ் மோதி தொழிலாளி பலி!", "வேலகவுண்டம்பட்டி அருகே தனியார் பஸ் மோதி ஒரு கூலித் தொழிலாளி உயிரிழந்தார்."))
        self.assertFalse(self.ns["repeats"]("நாளை மின் தடை!", "ராசிபுரம் துணை மின் நிலையத்தில் பராமரிப்பு பணி நடைபெறுகிறது."))
        self.assertEqual("தனியார் பேருந்து மோதி தொழிலாளி பலி!", self.ns["punch_line"]({"hook": ["தனியார் பேருந்து மோதி தொழிலாளி பலி", "22 விபத்து, ஞாயிறு"]}))


class Website(unittest.TestCase):
    """owner 27 Oct: every posted story goes to the website with all its details; a website problem never stops posting"""
    def test_payload_has_everything(self):
        import website
        row = {"story_id": "RN-140", "researched": "27 Oct 2026, 10:14", "published": "2026-10-27", "headline_ta": "மரவள்ளி கூட்டம்",
               "headline_en": "Tapioca meeting", "category": "Government & Services", "location": "நாமக்கல்", "source": "https://www.dinamalar.com/x/1",
               "caption": "📰 முழு விவரம்:\n🕘 நேரம்: மாலை 4:30", "reel_script": "கூட்டம் நடைபெறும்.",
               "images": '["https://res.cloudinary.com/a.jpg", "NOIMAGE", "http://insecure.jpg"]', "reel_link": "நாமக்கல் 360: https://www.instagram.com/reel/De_Cu6Pj3zR/"}
        p = website.payload(row, "", {"title_en": "Collector calls meeting", "story_en": "A meeting will be held."})
        self.assertEqual("2026-10-27T10:14:00+05:30", p["filed_at"])      # exact India time, not 12:00
        self.assertEqual(["https://res.cloudinary.com/a.jpg"], p["images"])
        self.assertEqual("Collector calls meeting", p["headline_en"])
        self.assertIn("instagram.com/reel/", p["reel_link"])
        for k in ("location", "category", "source", "caption", "reel_script"):
            self.assertTrue(p[k], k)

    def test_never_raises_without_key(self):
        import website
        os.environ.pop("WEBSITE_INGEST_KEY", None)
        self.assertFalse(website.send({"story_id": "RN-1", "headline_ta": "x", "_en": {"title_en": "x", "story_en": "y" * 50}}, ""))


class FullDetail(unittest.TestCase):
    """28 Oct: reels were 50-90 words while the source article had more detail; owner: full detail, at most 90 seconds"""

    def length_problems(self, words, article_words):
        import validate
        d = dict(json.loads((ROOT / "research_free" / "examples.json").read_text(encoding="utf-8"))[1]["output"])
        d["reel_script"] = " ".join(["தகவல்"] * words) + " " + validate.LAST
        art = " ".join(f"சொல்{i}" for i in range(article_words))
        return [x for x in validate.validate(d, art) if x.startswith("reel_script has")]

    def test_short_reel_of_long_article_is_rewritten(self):
        self.assertTrue(self.length_problems(40, 300))      # owner 12 Dec: 55-75 words (35-45 s); fewer is rewritten
        self.assertFalse(self.length_problems(70, 300))      # owner 12 Dec: a long article is told in 55-75 words, the caption keeps the rest
        self.assertTrue(self.length_problems(135, 300))      # owner 12 Dec: 55 s and longer is watched least - rewritten shorter

    def test_short_article_keeps_a_short_reel(self):
        self.assertFalse(self.length_problems(70, 80))

    def test_never_more_words_than_60_seconds(self):
        self.assertTrue(self.length_problems(175, 400))      # owner 31 Oct: never more words than 90 seconds

    def test_examples_are_full_detail(self):
        for e in json.loads((ROOT / "research_free" / "examples.json").read_text(encoding="utf-8")):
            self.assertGreaterEqual(len(e["output"]["reel_script"].split()), 80)

    def test_reel_max_seconds(self):
        self.assertEqual(json.loads((ROOT / "poster" / "config.json").read_text())["reel_max_seconds"], 88)      # owner 29 Oct
        self.assertIn("fit_max(work, len(texts), lead, gap, max_seconds(spec))", (ROOT / "reel" / "reel4.py").read_text(encoding="utf-8"))      # a power cut keeps 88 s

class Proofread(unittest.TestCase):
    """28 Oct: the last Tamil proofread damaged posted reels (RN-158 'செல்லாமல் சென்றனர் செல்லாமல்', RN-155 நம்மக்கல்,
    RN-145 'வர வேண்டிய' -> 'வரத் தேவையற்ற', RN-150 மீட்டப்பட்டனர், RN-157 follow line 'மூன்று அறுபது')"""

    def setUp(self):
        import tamilcheck
        self.T = tamilcheck

    def test_bad_fixes_are_refused(self):
        art = "மனைப்பட்டா கேட்டு மனு. சிறுவர்கள் மீட்கப்பட்டனர்."
        for w, ok in [("நாமக்கல்", "நம்மக்கல்"), ("வர வேண்டிய", "வரத் தேவையற்ற"), ("த்ரீ சிக்ஸ்டி", "மூன்று அறுபது"),
                      ("Follow", "பின்தொடருங்கள்"), ("கடுமையாக", ""), ("செல்லாமல்", "செல்லாமல் சென்றனர் செல்லாமல்"),
                      ("மீட்கப்பட்டனர்.", "மீட்டப்பட்டனர்."), ("மனைப்பட்டா,", "மனப்பெட்டா,"), ("பரமத்தி வேலூர்", "ப.வேலுார்")]:
            self.assertTrue(self.T.unsafe(w, ok, art), f"{w} -> {ok} must be refused")

    def test_verb_not_turned_into_noun(self):      # 29 Oct Coimbatore RN-1: 'அரசு நிர்வாகிக்க' -> 'அரசு நிர்வாகம்'
        self.assertTrue(self.T.unsafe("அரசு நிர்வாகிக்க", "அரசு நிர்வாகம்", ""))
        self.assertEqual(self.T.unsafe("அரசு நிர்வாகிக்க", "அரசு நிர்வகிக்க", ""), "")      # the real spelling fix still goes in

    def test_real_spelling_fixes_still_go_in(self):
        for w, ok in [("வெளியிட்டுுள்ளார்.", "வெளியிட்டுள்ளார்."), ("இயக்குனர்", "இயக்குநர்"), ("கீழ்கண்ட", "கீழ்க்கண்ட")]:
            self.assertEqual(self.T.unsafe(w, ok, ""), "")

    def test_rn158_no_word_inside_a_word(self):
        import llm
        row = {"headline_ta": "x", "caption": "பள்ளிக்குச் செல்லாமல்", "slides_spec": "{}",
               "reel_script": "பள்ளிக்குச் செல்லாமல் பிறந்த நாள். ராஜா பள்ளிக்குச் செல்லவில்லை. " + self.T.LAST}
        before = dict(row)
        old = llm.ask_json
        llm.ask_json = lambda *a, **k: ({"fixes": [{"wrong": "செல்ல", "right": "செல்லாமல் சென்ற"}]}, "test")
        try:
            self.T.proofread(row, log=lambda *a: None, article="")
        finally:
            llm.ask_json = old
        self.assertEqual(row, before)

    def test_age_shorthand_sent_back(self):
        import validate
        d = dict(json.loads((ROOT / "research_free" / "examples.json").read_text(encoding="utf-8"))[1]["output"])
        d["reel_script"] = "வீராச்சாமி தனது மகன் ராஜா, 12, பள்ளிக்குச் செல்லவில்லை. " + validate.LAST
        self.assertTrue([p for p in validate.validate(d, "") if "ages" in p])


class ClearReading(unittest.TestCase):
    """owner 28 Oct: one-line story in the first 2-3 seconds; every number heard with its meaning (age, count, date with month)"""

    def problems(self, script):
        import validate
        d = dict(json.loads((ROOT / "research_free" / "examples.json").read_text(encoding="utf-8"))[0]["output"])
        d["reel_script"] = script + " " + validate.LAST
        return validate.validate(d, "")

    def test_long_opening_sent_back(self):
        self.assertTrue([p for p in self.problems("பள்ளிக்குச் செல்லாமல் பிறந்த நாள் கொண்டாடச் சென்ற மூன்று மாணவர்கள் குமாரபாளையம் பஸ் நிலையத்தில் போலீசாரால் மீட்கப்பட்டனர்.") if p.startswith("sentence 1")])
        self.assertFalse([p for p in self.problems("குமாரபாளையத்தில் மூன்று மாணவர்கள் மீட்பு.") if p.startswith("sentence 1")])

    def test_bare_numbers_sent_back(self):
        self.assertTrue([p for p in self.problems("மாணவர்கள் மீட்பு. கவுசிக், 14, ஸ்ரீதர், 15, காணவில்லை.") if "without their meaning" in p])
        for ok in ("மாணவர்கள் மீட்பு. 14 வயது கவுசிக் காணவில்லை.", "மாணவர்கள் மீட்பு. அக்டோபர் 28, 2026 அன்று கூட்டம்.",
                   "மாணவர்கள் மீட்பு. 30 பாட்டில்கள், ரூ.5,000 பறிமுதல்.", "மாணவர்கள் மீட்பு. விலை 5.70 ரூபாய்."):
            self.assertFalse([p for p in self.problems(ok) if "without their meaning" in p], ok)


class FollowUpAndPage(unittest.TestCase):
    """28 Oct: RN-159 (3 arrested for the laptop theft) was blocked as a duplicate of RN-42 (the theft, 6 days earlier);
    RN-161 (the district Collector's Diwali sweets notice on the paper's Namakkal page) was blocked as not Namakkal news"""

    def test_arrest_after_the_theft_is_new_news(self):
        old = {"story_id": "RN-42", "researched": "22 Oct 2026, 10:26", "headline_en": "Four laptops and a phone stolen from students' room near Thiruchengode",
               "headline_ta": "மாணவர்களின் லேப்டாப் திருட்டு: 4 லேப்டாப், செல்போன் மாயம்"}
        new = {"story_id": "RN-159", "researched": "28 Oct 2026, 06:39", "headline_en": "Three arrested for stealing laptops and mobile phones from student rooms near Tiruchengode",
               "headline_ta": "திருச்செங்கோடு அருகே மடிக்கணினி, கைப்பேசி திருட்டு: 3 பேர் கைது"}
        self.assertTrue(fr.follow_up(old, new))

    def test_same_day_report_stays_a_duplicate(self):
        a = {"researched": "27 Oct 2026, 17:10", "headline_ta": "ஓமலூரில் காணாமல் போன 4 பள்ளி சிறுவர்கள் குமாரபாளையத்தில் மீட்பு"}
        b = {"researched": "28 Oct 2026, 05:46", "headline_ta": "பள்ளி செல்லாமல் பிறந்த நாள் கொண்டாடிய 3 மாணவர்கள் குமாரபாளையத்தில் மீட்பு"}
        self.assertFalse(fr.follow_up(a, b))

    def test_paper_namakkal_page_is_namakkal_news(self):
        row = {"source": "https://www.dinamani.com/all-editions/edition-dharmapuri/namakkal/2026/Oct/27/தீபாவளி-இனிப்பு-காரம்-விற்பனைக்கு-உரிமம்-பெறுவது-கட்டாயம்",
               "headline_ta": "தீபாவளி இனிப்பு, காரம் விற்பனைக்கு உரிமம் கட்டாயம்", "caption": "உரிமம் கட்டாயம்", "location": "Tamil Nadu"}
        self.assertEqual(post.not_namakkal(row), "")
        row["headline_ta"] = "சேலத்தில் இனிப்பு விற்பனைக்கு உரிமம் கட்டாயம்"
        self.assertTrue(post.not_namakkal(row))


class Ages(unittest.TestCase):
    """28 Oct RN-156: 'செல்வம், 47,' / 'செல்வம் (47)' was heard as a bare number - the age is said with வயது, also for stories written earlier"""

    def test_newspaper_ages(self):
        import names
        self.assertEqual(names.ages("வசிக்கும் செல்வம், 47, நிதி"), "வசிக்கும் செல்வம், நிதி")
        self.assertEqual(names.ages("உரிமையாளர் செல்வம் (47), செவ்வாய்"), "உரிமையாளர் செல்வம், செவ்வாய்")
        self.assertEqual(names.ages("கவுசிக், 14, ஸ்ரீதர், 15, ஆகியோரும்"), "கவுசிக் (14 வயது), ஸ்ரீதர் (15 வயது), ஆகியோரும்")
        for same in ("அக்டோபர் 13, 14, 15ஆம் தேதிகளில்", "அக்டோபர், 12, கூட்டம்", "பழனியம்மாள் (75 வயது) வந்தார்", "ரூ.5,000 அபராதம்"):
            self.assertEqual(names.ages(same), same)
        self.assertIn("(14 வயது)", names.spoken("வசிக்கும் கவுசிக், 14, நிதி"))



class DateLineNotAStrayNumber(unittest.TestCase):
    """owner 2 Nov: '📍 இடம் | 02 நவம்பர் 2026' in every caption was 'numbers not found in the article: 02' - nothing posted on 1-9 Nov"""

    def test_zero_padded_numbers_count_by_value(self):
        import validate
        self.assertEqual(validate._num("02"), "2")
        self.assertEqual(validate._num("000"), "0")
        self.assertEqual(validate._num("120"), "120")
        self.assertIn("10000", validate._scaled_digits("ரூ.10 ஆயிரம் அபராதம்"))
        self.assertIn("200000", validate._scaled_digits("2 லட்சம் மதிப்பு"))

    def test_validate_does_not_flag_the_date_line(self):
        import validate, inspect
        src = inspect.getsource(validate.validate)
        self.assertIn("_num(n) not in src", src)
        self.assertIn("_scaled_digits(article)", src)

    def test_hold_ignores_only_zero_padded_dates(self):
        sys.path.insert(0, str(ROOT / "poster"))
        import post
        self.assertEqual(post._real_numbers("numbers not found in the article: 02"), "")
        self.assertEqual(post._real_numbers("numbers not found in the article: 000, 01"), "")
        self.assertEqual(post._real_numbers("numbers not found in the article: 02, 547, 9"), "numbers not found in the article: 547, 9")
        self.assertEqual(post._real_numbers("fact-check: wrong name"), "fact-check: wrong name")
        row = {"verification": "DRAFT - NOT CLEAN, held from posting - problems: numbers not found in the article: 02", "location": "கொல்லிமலை, நாமக்கல்"}
        self.assertEqual(post.news_hold(row), "")
        row["verification"] = "DRAFT - NOT CLEAN, held from posting - problems: numbers not found in the article: 02, 1000"
        self.assertIn("1000", post.news_hold(row))



class HoldsOnlyRealProblems(unittest.TestCase):
    """owner 2 Nov: a missing detail, an abbreviated town, a look-alike letter must not stop good news; a fresh hold is visible"""

    def test_caption_missing_a_fact_posts(self):
        row = {"verification": "DRAFT - NOT CLEAN, held from posting - problems: caption misses facts of the article (put every one in 📰 முழு விவரம்): 60",
               "location": "கோவை மாநகராட்சி"}
        self.assertEqual(post.news_hold(row), "")
        row["verification"] += "; fact-check: wrong name"
        self.assertIn("wrong name", post.news_hold(row))

    def test_abbreviated_town_is_grounded(self):
        import validate
        art = "நாமக்கல் மாவட்டம், ப.வேலுார் அருகே பாண்டமங்கலத்தில் உள்ள கோவில். பாண்டமங்கலம் மக்கள் திரண்டனர்."
        d = {"slides_spec": {"loc": "பாண்டமங்கலம், பரமத்தி வேலூர்"}, "tamil_headline": "", "reel_script": "", "caption": ""}
        self.assertFalse([p for p in validate.grounding_problems(d, art) if "location" in p])
        d["slides_spec"]["loc"] = "பாண்டமங்கலம், திருச்செங்கோடு"
        self.assertTrue([p for p in validate.grounding_problems(d, art) if "திருச்செங்கோடு" in p])
        d["slides_spec"]["loc"] = "விவரம் இல்லை"
        self.assertTrue([p for p in validate.grounding_problems(d, art) if "not a place" in p])

    def test_lookalike_letters_repaired(self):
        import known_issues
        fixed = known_issues.repair({"caption": "Mah\u0430 Kumbabhishekam", "reel_script": "", "slides_spec": "{}"})
        self.assertEqual(fixed["caption"], "Maha Kumbabhishekam")
        self.assertEqual(known_issues.latin_lookalikes("\u041c\u043e\u0441\u043a\u0432\u0430"), "\u041c\u043e\u0441\u043a\u0432\u0430")      # a whole Russian word is left alone

    def test_fresh_hold_warns_on_the_run_page(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn("::warning title=Held from posting", src)



class LocationOnTheFirstScreen(unittest.TestCase):
    """owner 2 Nov: people share news of their own area - the town is in loc and in the headline the reel opens with"""

    def test_district_only_and_missing_place_are_reported(self):
        import validate
        d = {"slides_spec": {"loc": "நாமக்கல் மாவட்டம்", "hl1": "கும்பாபிஷேகம் விழா", "hl2": ""}}
        self.assertTrue(validate.place_problems(d))
        d["slides_spec"]["loc"] = "குமாரபாளையம்"
        self.assertTrue([p for p in validate.place_problems(d) if "hl1" in p])
        d["slides_spec"]["hl1"] = "குமாரபாளையம்த்தில் கும்பாபிஷேகம்" if "குமாரபாளையம்".endswith("ம்") else "குமாரபாளையம்யில் கும்பாபிஷேகம்"
        self.assertEqual(validate.place_problems(d), [])

    def test_autofix_puts_the_town_in_front(self):
        import validate
        d = {"slides_spec": {"loc": "குமாரபாளையம்", "hl1": "கணபதி ஆலய கும்பாபிஷேகம்", "hl2": "நாளை காலை", "slides": []}}
        sp = validate.autofix(d)["slides_spec"]
        self.assertTrue(sp["hl1"].startswith("குமாரபாளையம்: "))
        self.assertLessEqual(len(sp["hl1"]), 40)
        d = {"slides_spec": {"loc": "நாமக்கல் மாவட்டம்", "hl1": "கணபதி ஆலய கும்பாபிஷேகம்", "hl2": "", "slides": []}}
        self.assertEqual(validate.autofix(d)["slides_spec"]["hl1"], "கணபதி ஆலய கும்பாபிஷேகம்")      # a district is not put in front



class OldLocationNoteJudgedAgain(unittest.TestCase):
    """owner 2 Nov (RN-284): a 'location not in the article' note written before the check was fixed does not hold the story for ever"""

    def test_note_lifted_when_the_article_has_the_place(self):
        from unittest import mock
        import allnews
        row = {"story_id": "RN-284", "source": "https://www.dinamalar.com/news/x/1", "location": "Pandamangalam near P.Velur",
               "verification": "DRAFT - NOT CLEAN, held from posting - problems: not grounded: location 'பரமத்தி' is not in the article",
               "slides_spec": json.dumps({"loc": "பாண்டமங்கலம், பரமத்தி வேலூர்"}, ensure_ascii=False)}
        art = "நாமக்கல் மாவட்டம், ப.வேலுார் அருகே பாண்டமங்கலத்தில் உள்ள கோவில் இடிப்பு. " * 6
        post._ARTICLE_TEXT.clear()
        with mock.patch.object(allnews, "article_any", return_value={"text": art}):
            self.assertEqual(post.news_hold(row), "")
        post._ARTICLE_TEXT.clear()
        with mock.patch.object(allnews, "article_any", return_value={"text": art.replace("ப.வேலுார்", "மோகனூர்")}):
            self.assertIn("பரமத்தி", post.news_hold(row))
        post._ARTICLE_TEXT.clear()
        with mock.patch.object(allnews, "article_any", side_effect=OSError("offline")):
            self.assertIn("held", post.news_hold(row))      # article not readable: stays held
        post._ARTICLE_TEXT.clear()



class ReviewFixes2Nov(unittest.TestCase):
    """owner 2 Nov: every fix of the full review stays fixed"""

    def wf(self, name):
        return (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")

    def test_a_crashed_check_is_red_and_saves_are_retried(self):
        y = self.wf("post.yml")
        self.assertIn("CHECK_RC=${PIPESTATUS[0]}", y)
        self.assertIn('if [ "${CHECK_RC:-0}" != "0" ]; then echo "::error::post.py check crashed', y)
        self.assertIn("bash tools/push_state.sh", y)      # owner 14 Dec: retried saves with the JSON state merge

    def test_power_cut_state_is_saved_and_runs_twice_an_hour(self):
        y = self.wf("powercut.yml")
        self.assertIn('for f in research_free/archive/powercut_state.json', y)
        self.assertIn('- cron: "15 0-16 * * *"', y)      # owner 13 Dec: :45 IST, twice an hour with :15
        src = (ROOT / "research_free" / "powercut.py").read_text(encoding="utf-8")
        self.assertIn('if why.startswith("could not open"):', src)      # a 502 is not 'not a power cut'
        self.assertIn('not written last time - tried again', src)

    def test_long_reel_drops_the_least_informative_sentence_and_keeps_it_in_the_caption(self):
        s = ("கோவையில் லாரி மோதி இருவர் பலி. இந்த சம்பவம் அப்பகுதியில் பரபரப்பை ஏற்படுத்தியது. விபத்து காலை 7 மணிக்கு நடந்தது. "
             "போலீசார் ஓட்டுநரை கைது செய்தனர். மேலும் செய்திகளுக்கு பக்கத்தை பின்தொடருங்கள்.")
        out, dropped = post.shorten_script_detail(s, 0.8)
        self.assertTrue(out.startswith("கோவையில் லாரி மோதி இருவர் பலி."))      # the one-line story stays
        self.assertEqual(dropped, ["இந்த சம்பவம் அப்பகுதியில் பரபரப்பை ஏற்படுத்தியது."])      # no number, no outcome: goes first
        self.assertIn("7 மணிக்கு", out)
        self.assertIn("கைது", out)
        cap = post.add_to_caption("📰 முழு விவரம்:\nவிபத்து\n#Kovai #News", dropped)
        self.assertLess(cap.index("பரபரப்பை"), cap.index("#Kovai"))

    def test_spaced_posting_and_quota_count_the_story(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn('per_story = 2 if CONFIG.get("post_stories", True) else 1', src)
        self.assertIn('minutes_since_last_post(p) < spacing', src)
        self.assertNotIn('"slot": k * 6, "prebuild": ""} for k, i in enumerate(ids)', src)      # no 12-story runs sleeping for an hour
        post.IG_RECENT["testpage"] = [("2026-11-02T09:00:00+0000", "x")]
        self.assertGreater(post.minutes_since_last_post("testpage"), 0)
        post.IG_RECENT["testpage"] = []
        self.assertEqual(post.minutes_since_last_post("testpage"), 1e9)
        post.IG_RECENT.pop("testpage", None)

    def test_no_publish_when_the_sheet_cannot_be_read(self):
        from unittest import mock
        with mock.patch.object(post, "bridge_get", side_effect=OSError("down")), mock.patch.object(post.time, "sleep"):
            self.assertFalse(post.still_needed("RN-1", "x", "reel"))

    def test_posted_is_recorded_right_after_publishing(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        i = src.index("mid, link, collab_ok, why = publish_reel(token, url, caption, collab, cover_url)")
        seg = src[i:i + 1200]
        self.assertLess(seg.index('bridge_post("posted"'), seg.index("first_comment(token, mid, sid, row)"))
        self.assertIn("NOT posted again", src)

    def test_story_room_reads_the_quota_fresh(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn("LIMIT.pop(PAGE, None)", src)

    def test_photo_fixes(self):
        rp = (ROOT / "research_free" / "realphoto.py").read_text(encoding="utf-8")
        self.assertIn("if x1 > 0 and y1 > 0]", rp)      # marks inside the kept photo are removed
        self.assertIn("NEEDS_RETRY[0] = True", rp)
        self.assertIn("real photo check out of free quota", (ROOT / "poster" / "post.py").read_text(encoding="utf-8"))
        r4 = (ROOT / "reel" / "reel4.py").read_text(encoding="utf-8")
        self.assertIn("h.style.opacity=(t<D.hook_end)?(1-hout):0;", r4)      # headline from frame 0
        self.assertIn("ffmpeg encoder failed", r4)

    def test_different_towns_are_different_news(self):
        a, b = "வெண்ணந்தூர் அருகே லாரி மோதி பைக்கில் சென்றவர் பலி", "மோகனூர் அருகே லாரி மோதி பைக்கில் சென்றவர் பலி"
        self.assertFalse(fr.similar(a, b, 0.55))
        self.assertTrue(fr.similar(a, a.replace("அருகே", "அருகில்"), 0.55))
        self.assertTrue(allnews.different_places(a, b))
        self.assertFalse(collect.same_news(a + " போலீஸ் விசாரணை", b + " போலீஸ் விசாரணை"))

    def test_short_town_names_are_grounded(self):
        import validate
        d = {"slides_spec": {"loc": "குமாரபாளையம்"}, "tamil_headline": "", "reel_script": "", "caption": ""}
        self.assertFalse([p for p in validate.grounding_problems(d, "கு.பாளையம் அருகே லாரி மோதி விபத்து. இருவர் காயம். போலீசார் விசாரணை. பள்ளிபாளையம் சாலையில் நடந்தது.") if "location" in p])

    def test_writer_rules_tell_the_full_news(self):
        rules = (ROOT / "research_free" / "rules.md").read_text(encoding="utf-8")
        self.assertNotIn('say "விவரம் இன்னும் தெரியவரவில்லை"', rules)
        self.assertNotIn("Say the KEY facts once each", rules)
        self.assertIn("Tell the KEY facts of the article once each", rules)
        self.assertNotIn("ராஜா\", \"14 வயதான கவுசிக்", rules)
        run_py = (ROOT / "research_free" / "run.py").read_text(encoding="utf-8")
        self.assertIn("66-103 words: the voice is 40-60 seconds", run_py)
        self.assertNotIn("the reel is at most 60 seconds", run_py)

    def test_event_cache_is_thread_safe_and_followers_tracked(self):
        src = (ROOT / "research_free" / "collect.py").read_text(encoding="utf-8")
        self.assertIn("df = _EVENT_DF.get(key)", src)
        self.assertIn('fields="followers_count,media_count"', (ROOT / "poster" / "insights.py").read_text(encoding="utf-8"))

    def test_namakkal_place_endings_and_rasipuram_pin(self):
        self.assertTrue(allnews.has_place("மோகனூரில் விபத்து"))
        self.assertTrue(allnews.has_place("வெண்ணந்தூரில் கிராம சபை"))
        self.assertIn("ஆர்.புதுப்பட்டி", allnews.RASIPURAM)
        self.assertIn('("இராசிபுரம்" if PAGE == "rasipuram" else "நாமக்கல்")', (ROOT / "poster" / "post.py").read_text(encoding="utf-8"))



class SpacedPostingMatrix(unittest.TestCase):
    """owner 2 Nov (review): one story per page per run, 12+ minutes after the page's last post; urgent news never waits;
    a reel + its story count 2 in Instagram's 50"""

    def run_check(self, since):
        from unittest import mock
        import tempfile as _t
        rows = [{"story_id": f"RN-{i}", "row": i} for i in (1, 2, 3)]
        out = _t.NamedTemporaryFile("w+", delete=False)
        patches = [mock.patch.object(post, n, v) for n, v in {
            "live_allowed": lambda: True, "missing_setup": lambda: False, "story_catchup": lambda *a, **k: None,
            "bridge_get": lambda a, **k: {"rows": rows if a == "queue" else []}, "pick_all": lambda rs: list(rows),
            "pages_of": lambda r: ["pg"], "page_done": lambda r, p: False, "limit_reached": lambda p: False,
            "prime_wait": lambda r, now=None: "", "is_urgent": lambda r: r["story_id"] == "RN-3",
            "is_priority_news": lambda r: r["story_id"] == "RN-3", "must_go": lambda r: r["story_id"] == "RN-3", "news_today": lambda p, now=None: 10,      # owner 27 Nov: news-only day count
            "minutes_since_last_post": lambda p: since, "ready": lambda r: False, "set_started": lambda r: True,
            "age_hours": lambda r: 1.0, "auto_images": lambda: None, "PREBUILD": "", "TOTAL": {"pg": 50}, "USED": {"pg": 10},
        }.items()]
        for p in patches:
            p.start()
        try:
            with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": out.name}), mock.patch.object(sys, "argv", ["post.py", "check"]):
                post.main()
        finally:
            for p in patches:
                p.stop()
        txt = open(out.name).read()
        os.unlink(out.name)
        return json.loads(txt.split("matrix=", 1)[1].split("\n")[0])["include"]

    def test_no_gap_every_ready_news_at_once(self):      # owner 19 Nov: spacing_min 0 - no gap, no stagger (kept working when set)
        from unittest import mock
        self.assertEqual(json.loads((ROOT / "poster" / "config.json").read_text(encoding="utf-8"))["posting"]["spacing_min"], 5)      # owner 21 Nov
        with mock.patch.dict(post.CONFIG, {"posting": {"spacing_min": 0}}):
            self.no_gap()

    def no_gap(self):
        for since in (1e9, 5.0, 0.0):
            inc = self.run_check(since)
            self.assertEqual([(x["story"], x["slot"]) for x in inc], [("RN-1", 0), ("RN-2", 0), ("RN-3", 0)], since)

    def test_old_gap_still_works_when_set(self):
        from unittest import mock
        off = dict(post.CONFIG.get("prime_time") or {}, pace={"enabled": False})      # 28 Nov: "enabled false = as before" - the old gap alone
        with mock.patch.dict(post.CONFIG, {"posting": {"spacing_min": 12}, "prime_time": off}):
            self.assertEqual([(x["story"], x["slot"]) for x in self.run_check(1e9)], [("RN-1", 0), ("RN-3", 6)])
            self.assertEqual([(x["story"], x["slot"]) for x in self.run_check(5.0)], [("RN-3", 0)])



class EnglishAbbreviationsOnScreen(unittest.TestCase):
    """owner 2 Nov: the reel SHOWS MLA / LPG / DSP in English letters; the VOICE still says them in Tamil"""

    def test_screen_text(self):
        import names
        cases = {"எம்எல்ஏ ராமலிங்கம் ஆய்வு": "MLA ராமலிங்கம் ஆய்வு", "எல்பிஜி சிலிண்டர் விலை": "LPG சிலிண்டர் விலை",
                 "டி.எஸ்.பி. விசாரணை": "DSP விசாரணை", "டிஎஸ்பி விசாரணை": "DSP விசாரணை", "எம்எல்ஏ-வின் அலுவலகம்": "MLA-வின் அலுவலகம்",
                 "காவல் துணை கண்காணிப்பாளர் விசாரணை": "DSP விசாரணை", "சிசிடிவி கேமரா": "CCTV கேமரா", "ஜிஎஸ்டி மோசடி": "GST மோசடி",
                 "பிடிஓ அலுவலகம்": "BDO அலுவலகம்", "டிஎன்இபி அறிவிப்பு": "TNEB அறிவிப்பு"}
        for ta, shown in cases.items():
            self.assertEqual(names.latin_abbr(ta), shown, ta)

    def test_tamil_words_are_never_changed(self):
        import names
        for t in ("இடி மின்னலுடன் மழை", "பிடி வாரண்ட்", "ஓடி வந்தார்", "கேடி கைது", "தி.மு.க. கூட்டம்"):
            self.assertEqual(names.latin_abbr(t), t)

    def test_subtitles_keep_their_timing_and_the_voice_is_unchanged(self):
        import names
        w = [(x, i, i + 1) for i, x in enumerate("டி என் பி எஸ் சி தேர்வு எல் பி ஜி. காவல் துணை கண்காணிப்பாளர் கூறினார்".split())]
        out = names.latin_abbr_words(w)
        self.assertEqual([x[0] for x in out], ["TNPSC", "தேர்வு", "LPG.", "DSP", "கூறினார்"])
        self.assertEqual((out[0][1], out[0][2]), (0, 5))      # 'TNPSC' shown while the 5 letters are spoken
        self.assertEqual(names.spoken("டி.எஸ்.பி. விசாரணை"), "காவல் துணை கண்காணிப்பாளர் விசாரணை")      # the voice is not changed
        src = (ROOT / "reel" / "reel4.py").read_text(encoding="utf-8")
        self.assertIn("wt = names.latin_abbr_words(wt)", src)
        self.assertIn('spec["hook"] = [names.latin_abbr(h) for h in spec["hook"]]', src)



class IndependentReviewFixes(unittest.TestCase):
    """owner 2 Nov: the second (independent) review's findings stay fixed"""

    def test_a_failed_article_fetch_is_fetched_once(self):
        from unittest import mock
        calls = []
        row = {"story_id": "RN-9", "source": "https://x.example/a", "slides_spec": "{}"}
        post._ARTICLE_TEXT.clear()
        with mock.patch.object(allnews, "article_any", side_effect=lambda u: calls.append(u) or (_ for _ in ()).throw(OSError("down"))):
            for _ in range(4):
                self.assertTrue(post._location_still_wrong(row, "not grounded: location 'x' is not in the article"))
        self.assertEqual(len(calls), 1)
        post._ARTICLE_TEXT.clear()

    def test_over_the_cap_only_urgent_news_is_scheduled(self):
        from unittest import mock
        with mock.patch.object(post, "SOFT_CAP", 10):
            inc = SpacedPostingMatrix.run_check(self, 1e9)
        self.assertEqual([x["story"] for x in inc], ["RN-3"])

    def test_cache_caption_watchdog_powercut_photos(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertIn("save_cache(sid, key, dict(media, caption=caption), checks)", src)
        self.assertIn('caption = cached.get("caption") or caption', src)
        self.assertIn('srcs = {x.get("story_id"): x.get("source") for x in bridge_get("queue")', src)
        y = (ROOT / ".github" / "workflows" / "post.yml").read_text(encoding="utf-8")
        self.assertEqual(y.count("if: always() && github.event_name == 'schedule' && env.BRIDGE_URL != ''"), 2)
        pc = (ROOT / "research_free" / "powercut.py").read_text(encoding="utf-8")
        self.assertIn("tries < most", pc)      # owner 11 Dec: 4 tries for a writer failure, 2 for another refusal
        rp = (ROOT / "research_free" / "realphoto.py").read_text(encoding="utf-8")
        self.assertIn("never a stale flag from the story before", rp)
        self.assertIn("source: r.source", (ROOT / "apps_script" / "Code.gs").read_text(encoding="utf-8"))



class RasipuramAreaCovered(unittest.TestCase):
    """owner 2 Nov: all of Rasipuram taluk goes to Rasipuram 360 - endings and paper spellings included (RN-211, RN-252, RN-273, RN-287
    went to Namakkal 360); the villages are searched too (1 Rasipuram candidate vs 76 others per round)"""

    def test_villages_with_endings_and_spellings_go_to_rasipuram(self):
        for t in ("மல்லசமுத்திரத்தில் லாட்டரி விற்ற வாலிபர் கைது", "புதுச்சத்திரத்தில் 4 கடைகளுக்கு சீல்",
                  "ஆண்டகலூர் கேட்டில் சர்வீஸ் சாலை பணி", "பிள்ளாநல்லூரில் குடிநீர் தட்டுப்பாடு", "குருசாமிபாளையத்தில் நெசவாளர்கள் போராட்டம்",
                  "வெண்ணந்தூரில் கிராம சபை", "ராசிபுரத்தில் விபத்து", "பட்டணம் பேரூராட்சியில் சாலை பணி", "வடுகம் கிராமத்தில் விழா"):
            self.assertEqual(allnews.area_of_story(t, ""), "R", t)

    def test_other_places_stay_on_namakkal(self):
        for t in ("மோகனூரில் விபத்து", "திருச்செங்கோட்டில் விபத்து", "சென்னைப் பட்டணம் போல மாறும் நாமக்கல்", "நாமக்கல் மாவட்டத்தில் கனமழை",
                  "வடுகப்பட்டியில் கொலை"):
            self.assertEqual(allnews.area_of_story(t, ""), "N", t)

    def test_village_searches(self):
        for q in ("பிள்ளாநல்லூர்", "ஆர்.புதுப்பட்டி", "அத்தனூர்", "சீராப்பள்ளி", "ஆண்டகளூர்", "குருசாமிபாளையம்", "முள்ளுக்குறிச்சி"):
            self.assertIn(q, allnews.QUERIES)



class InsightsBeforeEveryRound(unittest.TestCase):
    """owner 2 Nov: before every collection round the latest Instagram insights are read, so the round's news follow what viewers
    watch and share now (was once a day at 02:10)"""

    def test_insights_step_runs_before_collecting_and_is_saved(self):
        y = (ROOT / ".github" / "workflows" / "research_free.yml").read_text(encoding="utf-8")
        i, j = y.index("Read the latest Instagram insights"), y.index("- name: Collect, write, validate, send")
        self.assertLess(i, j)
        self.assertIn("python -u poster/insights.py 2>&1 | tail -4 || true", y)      # never stops the round
        self.assertIn("research_free/learned.json", y[j:])

    def test_one_call_per_reel(self):
        src = (ROOT / "poster" / "insights.py").read_text(encoding="utf-8")
        self.assertIn('metric=",".join(MET)', src)



class HashtagPattern2Nov(unittest.TestCase):
    """owner 2 Nov: 5 tags from fixed lists - page + area + town + local topic + Tamil place; never the writer's own tags;
    a Rasipuram reel never carries a Namakkal page tag; a village maps to its town tag (no #AndagalurGate)"""

    def setUp(self):
        # owner 4 Dec: the district + News + BreakingNews + Trending + Viral rule replaces this older hashtag set; these tests check the older set
        patcher = mock.patch.dict(post.CONFIG["reach"], {"hashtag_rule": None})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tags(self, page_tag, head, cap_tags="#Namakkal360 #TamilNews #Trichy #AndagalurGate #இராசிபுரம்"):
        row = {"headline_ta": head, "headline_en": "x", "location": "", "caption": head + "\n\n📍 நாமக்கல் | 2 நவம்பர் 2026\n\n" + cap_tags}
        old = post.TAG
        post.TAG = page_tag
        try:
            return [l for l in post.final_caption(row).strip().split("\n") if l.startswith("#")][-1].split()
        finally:
            post.TAG = old

    def test_rasipuram_reel(self):
        t = self.tags("#Rasipuram360", "ஆண்டகலூர் கேட்டில் சர்வீஸ் சாலை பணி முடியாததால் விபத்துகள்")
        self.assertEqual(sorted(t), sorted(["#Rasipuram360", "#Rasipuram", "#Namakkal", "#RasipuramAccident", "#ராசிபுரம்"]))      # 13 Dec: #<City><Topic>
        self.assertIn("#Namagiripettai", self.tags("#Rasipuram360", "நாமகிரிப்பேட்டையில் விபத்து"))
        self.assertIn("#RasipuramPowerCut", self.tags("#Rasipuram360", "ராசிபுரத்தில் நாளை மின் தடை"))

    def test_namakkal_reel(self):
        t = self.tags("#Namakkal360", "திருச்செங்கோட்டில் கனமழை: வீடுகளுக்குள் வெள்ளம்")
        self.assertEqual(sorted(t), sorted(["#Namakkal360", "#Namakkal", "#Tiruchengode", "#NamakkalRain", "#நாமக்கல்"]))
        t = self.tags("#Namakkal360", "நாமக்கல்லில் லாரி மோதி இருவர் பலி")
        self.assertIn("#NamakkalDistrict", t)
        for bad in ("#TamilNews", "#Trichy", "#AndagalurGate", "#இராசிபுரம்", "#Rasipuram360"):
            self.assertNotIn(bad, t)


class FacebookEverything2Nov(unittest.TestCase):
    """owner 2 Nov: every Instagram post (reel, carousel, ready reel, rasipalan) also goes to the page's Facebook page with a story;
    never twice, never breaks Instagram, failed ones tried again at most 2 more times, location line first, 3 hashtags"""

    def setUp(self):
        import facebook
        self.fb = facebook
        self.tmp = tempfile.mkdtemp()
        self.old = (facebook.STATE, dict(os.environ), facebook.FB_STORIES)
        facebook.FB_STORIES = True      # stories are off for the owner (23 Nov); this checks the mechanism
        facebook.STATE = Path(self.tmp)
        self._route = facebook.ROUTE
        facebook.ROUTE = {}      # owner 22 Nov: these check the posting mechanism on a page with its own Facebook page
        self.addCleanup(setattr, facebook, "ROUTE", self._route)
        os.environ.update(FB_PAGE_ID_RASIPURAM="111", FB_TOKEN_RASIPURAM="tok")
        os.environ.pop("FB_PAGE_ID_NAMAKKAL", None)
        self.calls = []

    def tearDown(self):
        self.fb.STATE = self.old[0]
        self.fb.FB_STORIES = self.old[2]
        os.environ.clear(); os.environ.update(self.old[1])

    PAGE_NAME = "rasipuram"
    CAP = "நாமகிரிப்பேட்டையில் விபத்து\n\n📍 நாமகிரிப்பேட்டை | 2 நவம்பர் 2026\n\n#Namakkal #Namagiripettai #RasipuramNews #ராசிபுரம் #Rasipuram360"

    def test_caption_location_first_three_tags(self):
        c = self.fb.fb_caption(self.CAP, "#Rasipuram360")
        self.assertTrue(c.startswith("நாமகிரிப்பேட்டையில்"))
        self.assertIn("📍 நாமகிரிப்பேட்டை", c)
        self.assertEqual(c.split("\n")[-1].split(), ["#Namagiripettai", "#RasipuramNews", "#Rasipuram360"])
        self.assertEqual(self.fb.fb_caption("x\n\n#ராசிபலன் #RasiPalan #a #b #Rasipuram360", "#Rasipuram360", tags=["#ராசிபலன்", "#RasiPalan"]).split("\n")[-1],
                         "#ராசிபலன் #RasiPalan #Rasipuram360")

    def _fake(self, fail=False):
        fb = self
        def reel(pid, tok, url, cap):
            fb.calls.append(("reel", pid, url))
            if fail:
                raise RuntimeError("Facebook down")
            return "v1", "https://www.facebook.com/reel/v1"
        def photos(pid, tok, urls, cap):
            fb.calls.append(("photos", pid, tuple(urls)))
            return "p1", "https://www.facebook.com/p1", "ph1"
        self.fb.publish_reel, self.fb.publish_photos = reel, photos
        self.fb.story_video = lambda pid, tok, url: fb.calls.append(("story_video", url)) or "s1"
        self.fb.story_photo = lambda pid, tok, image_url="", photo_id="": fb.calls.append(("story_photo", photo_id or image_url)) or "s2"

    def tearDown_fns(self):
        import importlib
        importlib.reload(self.fb)

    def test_reel_and_story_once(self):
        self.addCleanup(self.tearDown_fns)
        self._fake()
        link = self.fb.share("rasipuram", "RN-1", "reel", ["https://v/1.mp4"], self.CAP, "#Rasipuram360")
        self.assertEqual(link, "https://www.facebook.com/reel/v1")
        self.assertEqual([c[0] for c in self.calls], ["reel", "story_video"])
        self.assertEqual(self.fb.share("rasipuram", "RN-1", "reel", ["https://v/1.mp4"], self.CAP, "#Rasipuram360"), link)
        self.assertEqual(len(self.calls), 2)      # never posted twice
        rec = self.fb.state(self.calls and "%s" % self.PAGE_NAME, "RN-1", "reel")
        self.assertEqual((rec["story"], rec["fb_story"]), ("RN-1", "s1"))      # 2 Nov: the Facebook story id was overwritten by the news id

    def test_carousel_photos_and_story(self):
        self.addCleanup(self.tearDown_fns)
        self._fake()
        self.fb.share("rasipuram", "RN-2", "photos", ["a.jpg", "b.jpg"], self.CAP, "#Rasipuram360")
        self.assertEqual(self.calls, [("photos", "111", ("a.jpg", "b.jpg")), ("story_photo", "a.jpg")])      # 4 Nov: a fresh upload, not the feed photo

    def test_not_set_up_page_and_dry_run_post_nothing(self):
        self.addCleanup(self.tearDown_fns)
        self._fake()
        self.assertEqual(self.fb.share("namakkal", "RN-3", "reel", ["v"], self.CAP, "#Namakkal360"), "")
        self.assertEqual(self.fb.share("rasipuram", "RN-3", "reel", ["v"], self.CAP, "#Rasipuram360", dry=True), "")
        self.assertEqual(self.calls, [])

    def test_failure_is_retried_10_min_5_times_then_1_hour_once_and_never_raises(self):      # owner 27 Nov
        self.addCleanup(self.tearDown_fns)
        self._fake(fail=True)
        self.assertEqual(self.fb.share("rasipuram", "RN-4", "reel", ["v"], self.CAP, "#Rasipuram360"), "")
        self.fb.retry_failed()
        self.assertEqual(len(self.calls), 1)      # owner 25 Nov: not again within 10 minutes of the error
        with mock.patch.object(self.fb, "RETRY_WAIT_MIN", 0):
            for _ in range(8):
                self.fb.retry_failed()
        self.assertEqual(len(self.calls), 6)      # first try + 5 retries; the last one waits 1 hour
        with mock.patch.object(self.fb, "RETRY_WAIT_MIN", 0), mock.patch.object(self.fb, "LAST_WAIT_MIN", 0):
            for _ in range(4):
                self.fb.retry_failed()
        self.assertEqual(len(self.calls), 7)      # + the last try, then never again
        self.assertEqual(self.fb.state("rasipuram", "RN-4", "reel")["status"], "failed")

    def test_post_py_shares_every_instagram_post(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        self.assertEqual(src.count('share_facebook(sid, "reel"'), 3)      # news reel (live + dry) and the ready reel
        self.assertEqual(src.count('share_facebook(sid, "photos"'), 2)    # news carousel (live + dry)
        self.assertIn("facebook.share(", (ROOT / "rasipalan" / "rasi_daily.py").read_text(encoding="utf-8"))
        wf = (ROOT / ".github" / "workflows" / "post.yml").read_text(encoding="utf-8")
        for k in ("FB_TOKEN_NAMAKKAL", "FB_TOKEN_RASIPURAM", "facebook.py retry", "git add -f poster/fb_posted"):
            self.assertIn(k, wf)


class CheckSkipsInstagramDuplicates11Nov(unittest.TestCase):
    """11 Nov: RN-220/236/295 were already on Instagram; the post job skipped them but the check chose them again every 5 minutes
    (6-11 Nov) and every other ready news waited. The check now runs the same duplicate rule first."""

    def test_same_rule_as_the_post_job(self):
        old = post.ig_duplicate
        post.ig_duplicate = lambda row, page: "2026-11-07T05:34:17+0000" if row.get("story_id") == "RN-236" else ""
        try:
            self.assertTrue(post._ig_dup_for_check({"story_id": "RN-236", "slides_spec": "{}"}, "coimbatore"))
            self.assertEqual(post._ig_dup_for_check({"story_id": "RN-300", "slides_spec": "{}"}, "coimbatore"), "")
            self.assertEqual(post._ig_dup_for_check({"story_id": "RN-236", "slides_spec": json.dumps({"ready_reel": True})}, "coimbatore"), "")
            self.assertEqual(post._ig_dup_for_check({"story_id": "RN-236", "slides_spec": "{}", "reel_link": "x"}, "coimbatore"), "")
        finally:
            post.ig_duplicate = old

    def test_check_loop_uses_it_before_choosing(self):
        src = (ROOT / "poster" / "post.py").read_text(encoding="utf-8")
        loop = src[src.index("for r in (pacing.order(pick_all(rows), "):]      # 28 Nov: the same loop, the order now comes from poster/pacing.py
        self.assertLess(loop.index("_ig_dup_for_check"), loop.index("ids.append"))


class FacebookTopNewsOnly11Nov(unittest.TestCase):
    """11 Nov: Facebook limited the new pages (error 368) after 13-17 API reels a day. Now only top news (urgent / the page's best
    topics by insights), at most 5 a day, 2 h apart; a 368 pauses the page 24 h and is never retried; the rasipalan always goes"""

    def setUp(self):
        _rule = mock.patch.dict(post.CONFIG["reach"], {"hashtag_rule": None})      # owner 4 Dec: older Instagram tag set for this check
        _rule.start()
        self.addCleanup(_rule.stop)
        import importlib, facebook
        self.fb = importlib.reload(facebook)
        _own = mock.patch.object(facebook, "_owner_tags", return_value=None)      # owner 4 Dec: older Facebook tag set for this check
        _own.start()
        self.addCleanup(_own.stop)
        self.fb.STATE = Path(tempfile.mkdtemp())
        self.env = dict(os.environ)
        os.environ.update(FB_PAGE_ID_T="1", FB_TOKEN_T="tok")
        self.calls = []
        self.fb.publish_reel = lambda pid, tok, url, cap: self.calls.append(url) or ("v", "https://www.facebook.com/reel/v")
        self.fb.story_video = lambda *a: "s"

    def tearDown(self):
        os.environ.clear(); os.environ.update(self.env)
        import importlib, facebook
        importlib.reload(facebook)
        _own = mock.patch.object(facebook, "_owner_tags", return_value=None)      # owner 4 Dec: older Facebook tag set for this check
        _own.start()
        self.addCleanup(_own.stop)

    def share(self, sid, rank, **kw):
        return self.fb.share("t", sid, "reel", [f"https://v/{sid}.mp4"], "செய்தி\n\n#a #b #c", "#T360", rank=rank, **kw)

    def test_only_top_news(self):
        self.fb.TOP_ONLY = True      # owner 20 Nov: off by default now (every news goes); the switch still works
        self.assertEqual(self.share("RN-1", {"urgent": False, "topic": "education", "weight": -0.5, "best": False}), "")
        self.assertEqual(self.fb.state("t", "RN-1", "reel")["status"], "skipped")
        self.assertTrue(self.share("RN-2", {"urgent": False, "topic": "crime", "weight": 1.5, "best": True}))
        self.assertEqual(self.calls, ["https://v/RN-2.mp4"])

    def test_spacing_and_daily_limit_but_urgent_goes(self):
        top = {"urgent": False, "topic": "crime", "weight": 1.5, "best": True}
        self.assertTrue(self.share("RN-1", top))
        self.assertEqual(self.share("RN-2", top), "")      # less than 45 min after the last Facebook post
        self.assertTrue(self.share("RN-3", {"urgent": True, "topic": "power_cut", "weight": 1.5, "best": True}))      # a power cut never waits

    def test_368_pauses_the_page_and_is_not_retried(self):
        def limited(*a):
            raise RuntimeError("Facebook video_reels: 400 368/1390008 We limit how often you can post")
        self.fb.publish_reel = limited
        top = {"urgent": True, "topic": "power_cut", "weight": 1.5, "best": True}
        self.assertEqual(self.share("RN-1", top, ig_media="ig-1"), "")      # it has its Instagram video, so it can be posted later
        self.assertTrue(self.fb.paused("t"))
        self.assertEqual(self.fb.state("t", "RN-1", "reel")["status"], "waiting")      # owner 1 Dec: a blocked news waits, it is not dropped
        self.fb.publish_reel = lambda *a: self.calls.append("x") or ("v", "l")
        self.assertEqual(self.share("RN-2", top), "")      # paused 15 minutes - even urgent news stays Instagram-only while blocked
        self.assertEqual(self.share("RN-3", None, always=True), "")      # the pause holds for the rasipalan too
        self.assertEqual(self.fb.retry_failed(), 0)
        self.assertEqual(self.calls, [])

    def test_article_link_in_facebook_caption(self):
        seen, calls = [], []
        self.fb.publish_reel = lambda pid, tok, url, cap: seen.append(cap) or ("v", "l")
        self.fb._call = lambda method, path, tok, **d: calls.append((path, d)) or {}
        self.share("RN-1", None, source_link="https://www.dinamalar.com/news/x/1")
        self.assertNotIn("dinamalar", seen[0])      # owner 20 Nov: the link is the first comment, not in the text
        self.assertTrue(seen[0].rstrip().endswith("#T360"))
        self.assertEqual(calls[0][0], "v/comments")
        self.assertIn("https://www.dinamalar.com/news/x/1", calls[0][1]["message"])

    def test_link_goes_to_the_text_when_the_comment_is_refused(self):
        calls = []
        def call(method, path, tok, **d):
            calls.append((path, d))
            if path.endswith("/comments"):
                raise RuntimeError("Facebook comments: 403 (#200) permission")
            return {}
        self.fb.publish_reel = lambda pid, tok, url, cap: ("v", "l")
        self.fb._call = call
        self.share("RN-1", None, source_link="https://www.dinamalar.com/news/x/1")
        self.assertEqual(calls[1][0], "v")
        self.assertIn("🔗 https://www.dinamalar.com/news/x/1", calls[1][1]["description"])
        self.assertEqual(self.fb.state("t", "RN-1", "reel")["source_in"], "text")

    def test_the_instagram_source_comment_is_used_on_facebook(self):
        calls = []
        self.fb.publish_reel = lambda pid, tok, url, cap: ("v", "l")
        self.fb._call = lambda method, path, tok, **d: calls.append((path, d)) or {}
        msg = "📰 News Source: தினமலர் - https://www.dinamalar.com/news/x/1\n\nசெய்தி தொடர்பான திருத்தம் ... DM மூலம் தெரிவிக்கலாம்."
        self.fb.share("t", "RN-9", "reel", ["https://v/9.mp4"], "செய்தி\n\n#a #b #c", "#T360", rank=None,
                      source_link="https://www.dinamalar.com/news/x/1", comment=msg)
        self.assertEqual(calls[0], ("v/comments", {"message": msg}))


class NewsSourceShown11Nov(unittest.TestCase):
    """11 Nov: viewers called news 'fake' - every news names its paper + publish date (reel header, end card, captions);
    an unknown site is never named (no guessed source)"""

    def row(self, **kw):
        r = {"story_id": "RN-1", "headline_ta": "ராசிபுரம் அருகே 9 பேர் கைது", "headline_en": "9 held near Rasipuram", "location": "ராசிபுரம்",
             "source": "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/x/1", "published": "2026-11-10T09:00:00+05:30",
             "caption": "ராசிபுரம் அருகே 9 பேர் கைது\n\n📍 ராசிபுரம் | 10 நவம்பர் 2026\n\n#Rasipuram360", "importance": "Medium", "category": "Crime"}
        r.update(kw)
        return r

    def test_credit(self):
        self.assertEqual(post.source_credit(self.row()), ("தினமலர்", "தினமலர் (10 நவம்பர் 2026)"))
        two = self.row(other_sources="https://www.dinamani.com/a/b https://www.dinamalar.com/c")
        self.assertEqual(post.source_credit(two)[1], "தினமலர், தினமணி (10 நவம்பர் 2026)")
        self.assertEqual(post.source_credit(self.row(source="https://unknown-blog.example/x")), ("", ""))

    def test_caption_line_after_place(self):
        self.assertTrue(post.final_caption(self.row()).endswith("📰 Source: தினமலர் (10 நவம்பர் 2026): https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/x/1"))
        # owner 11 Dec: every caption carries its Source line - an unknown paper is named by its site
        self.assertTrue(post.final_caption(self.row(source="https://unknown-blog.example/x")).endswith("📰 Source: unknown-blog.example: https://unknown-blog.example/x"))

    def test_reel_shows_it(self):
        src = (ROOT / "reel" / "reel4.py").read_text(encoding="utf-8")
        # owner 14 Dec: the source is back on the video as "செய்தி: <paper>" under the date (reel/source360.py); the end card stays clean
        self.assertIn('''class="src">' + head_icon('newspaper') + E(source360.line(spec)) + '</div>''', src)
        self.assertNotIn('class="e5">Source: ', src)
        self.assertIn('"source": source_credit(row)[0]', (ROOT / "poster" / "post.py").read_text(encoding="utf-8"))


class CommentRepliesNeedOwner11Nov(unittest.TestCase):
    """11 Nov: new comments get 3 reply options e-mailed to the owner; nothing is posted by the job; comment text never in the public log;
    a comment is sent once; the page's own replies are ignored"""

    def test_flow(self):
        import io, contextlib, importlib, datetime as d
        import comments
        importlib.reload(comments)
        now = d.datetime.now(d.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")
        sent, calls = [], []
        fake_media = {"data": [{"id": "m1", "caption": "ராசிபுரம் அருகே 9 பேர் கைது\n📰 ஆதாரம்: தினமலர் (10 நவம்பர் 2026)", "timestamp": now,
                                "permalink": "https://instagram.com/p/m1", "comments_count": 3}]}
        fake_comments = {"data": [{"id": "c1", "text": "SECRET-TEXT இது பொய் செய்தி", "username": "viewer_one", "timestamp": now},
                                  {"id": "c2", "text": "old one", "username": "viewer_two", "timestamp": now},
                                  {"id": "c3", "text": "நன்றி", "username": comments.HANDLES.get("rasipuram", "x"), "timestamp": now},
                                  {"id": "c4", "text": "answered by hand", "username": "viewer_three", "timestamp": now,
                                   "replies": {"data": [{"username": comments.HANDLES.get("rasipuram", "x")}]}}]}
        old = (comments.post.bridge_get, comments.post.bridge_post, comments.post.ig, comments.post.ig_account, comments.options_for, comments.DRY)
        comments.post.bridge_get = lambda a, **k: {"token": "t"} if a == "token" else {"ids": ["c2"]}
        comments.post.bridge_post = lambda a, payload: sent.append((a, payload)) or {"ok": True, "added": len(payload["items"])}
        comments.post.ig = lambda m, path, tok, **k: calls.append((m, path)) or (fake_media if path.endswith("/media") else fake_comments)
        comments.post.ig_account = lambda tok: ("u1", "x")
        comments.options_for = lambda cap, text: ("doubt_or_fake_claim", ["நன்றி! ஆதாரம்: தினமலர் (10 நவம்பர் 2026).", "b", "c"])
        comments.DRY = False
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                n = comments.run("rasipuram")
        finally:
            (comments.post.bridge_get, comments.post.bridge_post, comments.post.ig, comments.post.ig_account, comments.options_for, comments.DRY) = old
        self.assertEqual(n, 1)                                   # c2 handled, c3 the page's own, c4 already answered in the app
        self.assertEqual(sent[0][0], "commentNew")
        self.assertEqual(sent[0][1]["items"][0]["comment_id"], "c1")
        self.assertTrue(all(m == "GET" for m, _ in calls))        # the job only reads - it never posts on Instagram
        self.assertNotIn("SECRET-TEXT", out.getvalue())          # the log is public
        self.assertNotIn("viewer_one", out.getvalue())

    def test_bridge_has_the_approval_step(self):
        gs = (ROOT / "apps_script" / "Code.gs").read_text(encoding="utf-8")
        self.assertIn("FormApp.create", gs)                      # 11 Nov: a Google Form, like the news picks (works anywhere)
        self.assertIn("setRequireLogin(false)", gs)
        self.assertIn("setCollectEmail(false)", gs)
        for fn in ("commentNew_", "commentFormMake_", "commentMail_"):      # building the form and e-mailing it never posts
            body = gs.split("function %s(" % fn)[1].split("\nfunction ")[0]
            self.assertNotIn("/replies", body)
        handle = gs.split("function commentHandle_(")[1].split("\nfunction ")[0]
        self.assertIn("/replies", handle)                        # the only place a reply is posted: after the owner's submit
        self.assertIn("function setupCommentPoll", gs)
        self.assertIn("COMMENT_ACTIONS", gs)
        code = (ROOT / "apps_script" / "Code.gs").read_text(encoding="utf-8")
        self.assertIn("commentNew_(body)", code)

    def test_last_line(self):
        row = {"story_id": "RN-1", "headline_ta": "ராசிபுரம் அருகே 9 பேர் கைது", "headline_en": "9 held", "location": "ராசிபுரம்",
               "source": "https://www.dinamalar.com/news/x/1", "published": "2026-11-10T09:00:00+05:30", "importance": "Medium",
               "caption": "ராசிபுரம் அருகே 9 பேர் கைது\n\n📍 ராசிபுரம் | 10 நவம்பர் 2026\n\n#Rasipuram360", "category": "Crime"}
        cap = post.final_caption(row)
        self.assertEqual(cap.split("\n")[-1], "📰 Source: தினமலர் (10 நவம்பர் 2026): https://www.dinamalar.com/news/x/1")
        self.assertEqual(cap.count("Source:"), 1)
        self.assertEqual(post.final_caption(dict(row, source="https://unknown.example/x")).count("Source:"), 1)      # owner 11 Dec: site name for an unknown paper
        # owner 19 Nov (was 11 Nov: no source comment): the caption keeps its source line above AND the page's own first comment gives
        # the source + news date automatically (post.SOURCE_COMMENT)
        self.assertTrue(post.source_comment(row).startswith("📰 News Source: தினமலர் - https://www.dinamalar.com/news/x/1\n📅 News Date: 10 நவம்பர் 2026\n"))


class PowercutRefusalRemembered11Nov(unittest.TestCase):
    """11 Nov 13:09: the பழங்கரை notice was refused ('duplicate after write') in an EARLIER run; the next run's check called it
    'not written' and went red. Refusals are now kept in the committed state for 2 days."""

    def test_earlier_refusal_is_skipped(self):
        import importlib, powercut
        importlib.reload(powercut)
        now = datetime.datetime.now(IST)
        u = "https://x/palangarai"
        k = powercut.pid(u)
        st = {"done": {k: {"at": now.isoformat(), "title": "நாளைய மின்தடை: பழங்கரை", "published": now.isoformat(),
                           "cut_day": (now.date() + datetime.timedelta(days=1)).isoformat(), "url": u}}}
        run1, run2 = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (run1 / "results").mkdir(); (run2 / "results").mkdir()
        (run1 / "results" / "pick_refused.json").write_text(json.dumps({u: "not filed: duplicate after write"}), encoding="utf-8")
        old = (powercut.load, powercut.save, powercut.bridge_get, powercut.HERE)
        powercut.load, powercut.save = (lambda: st), (lambda x: None)
        posted = [{"source": "https://x/posted", "story_id": "RN-280", "headline_ta": "நாளைய மின்தடை: பழங்கரை", "published": now.isoformat(),
                   "post_status": "Posted"}]      # owner 11 Dec: the duplicate refusal is right only because this cut IS posted
        powercut.bridge_get = lambda a: {"rows": posted}
        try:
            powercut.HERE = run1
            powercut.remember_refused()            # run 1: the workflow's save step
            powercut.HERE = run2                   # run 2: a fresh checkout - its own writer refused nothing
            self.assertEqual(powercut.cmd_verify(), 0)
            st["refused"] = {}
            self.assertEqual(powercut.cmd_verify(), 3)      # an unknown 'not written' is still reported
        finally:
            powercut.load, powercut.save, powercut.bridge_get, powercut.HERE = old
        self.assertIn("powercut.py remember", (ROOT / ".github" / "workflows" / "powercut.yml").read_text(encoding="utf-8"))


class PowerCutCancelledIsNews11Nov(unittest.TestCase):
    """11 Nov (owner): a power cut cancelled / postponed after it was posted was never posted - every duplicate test took it for the
    original notice (same place, same day). A cut and its cancellation / change are different news; two cancellations still match."""
    CUT = "சூலூரில் நாளை மின்தடை: காலை 9 முதல் மாலை 5 வரை"
    CANCEL = "சூலூரில் நாளை மின்தடை ரத்து"
    MOVED = "சூலூர் மின்தடை 15ம் தேதிக்கு மாற்றம்"

    def test_never_the_same_news(self):
        self.assertTrue(fr.cut_change(self.CANCEL)); self.assertTrue(fr.cut_change("பொள்ளாச்சியில் மின் நிறுத்தம் ஒத்திவைப்பு"))
        self.assertFalse(fr.cut_change(self.CUT)); self.assertFalse(fr.cut_change("பேருந்து சேவை ரத்து"))      # not a power cut
        self.assertTrue(fr.cut_change(self.MOVED)); self.assertFalse(fr.cut_change("சூலூரில் மின்மாற்றி பழுது: நாளை மின்தடை"))      # a transformer
        for other in (self.CANCEL, self.MOVED):
            self.assertFalse(fr.similar(self.CUT, other, 0.3))
            self.assertTrue(fr.different_power_cut(self.CUT, other))
        self.assertFalse(fr.cancel_differs(self.CANCEL, "சூலூர் நாளை மின்தடை ரத்து அறிவிப்பு"))      # two cancellations: same news allowed

    def test_power_cut_job_and_post_check(self):
        import powercut
        F = powercut.fr()
        today = datetime.datetime.now(IST).date().isoformat()
        self.assertFalse(F.same_power_cut(self.CUT, today, self.CANCEL, today))
        self.assertIn("cancel_differs", (ROOT / "poster" / "post.py").read_text(encoding="utf-8").split("def ig_duplicate")[1][:900])
        self.assertIn("POWER CUT CANCELLED OR CHANGED", (ROOT / "research_free" / "rules.md").read_text(encoding="utf-8"))

    def test_only_when_we_posted_that_cut(self):      # owner 11 Nov: a cancellation is posted only for a cut this page posted
        self.assertTrue(fr.change_of_posted(self.CANCEL, self.CUT))
        self.assertTrue(fr.change_of_posted(self.MOVED, "⚡ " + self.CUT))
        self.assertFalse(fr.change_of_posted(self.CANCEL, "பொள்ளாச்சியில் நாளை மின்தடை: காலை 9 முதல் 5 வரை"))      # another place
        self.assertFalse(fr.change_of_posted(self.CANCEL, "சூலூரில் நாளை மின்தடை ரத்து"))      # the earlier post is itself a change
        old = (post.ig_recent, post.pages_of)
        post.pages_of = lambda row: ["p"]
        row = {"headline_ta": self.CANCEL, "headline_en": ""}
        try:
            post.ig_recent = lambda pg: [("2026-11-11T08:00:00+0000", "⚡ " + self.CUT + "\n...")]
            self.assertEqual(post.change_hold(row), "")
            post.ig_recent = lambda pg: [("2026-11-11T08:00:00+0000", "பொள்ளாச்சியில் நாளை மின்தடை\n...")]
            self.assertEqual(post.change_hold(row), "")      # owner 27 Nov: posted even when this page never posted that cut
            post.ig_recent = lambda pg: []      # Instagram not readable: never blocked on missing data
            self.assertEqual(post.change_hold(row), "")
            self.assertEqual(post.change_hold({"headline_ta": self.CUT}), "")      # an ordinary power cut is not affected
        finally:
            post.ig_recent, post.pages_of = old
        import powercut
        rec = [{"headline_ta": self.CUT, "post_status": "Posted"}]
        self.assertFalse(powercut._change_without_original({"title": self.CANCEL}, rec))
        self.assertFalse(powercut._change_without_original({"title": self.CANCEL}, [dict(rec[0], post_status="Queued")]))      # owner 27 Nov
        self.assertFalse(powercut._change_without_original({"title": self.CUT}, []))
        self.assertFalse(powercut._change_without_original({"title": self.CANCEL}, []))      # Sheet not readable: not blocked


if __name__ == "__main__":
    unittest.main()


class ReelTooLong(unittest.TestCase):
    """owner 28 Oct (RN-153): a reel over 90 s is shortened automatically, never held"""
    SCRIPT = ("பொத்தனூர் சந்தையில் இரண்டு வாரங்களாக தேங்காய் ஏலம் நடைபெறவில்லை. விவசாயிகள் பாதிக்கப்பட்டுள்ளனர். "
              "வாரந்தோறும் செவ்வாய், வியாழக்கிழமைகளில் ஏலம் நடைபெறுவது வழக்கம். பல ஊர்களைச் சேர்ந்த விவசாயிகள் இங்கு வருகின்றனர். "
              "வியாபாரிகள் ஏலத்தில் பங்கேற்க மறுத்தனர். வெளிச் சந்தைகளில் குறைந்த விலையே கிடைக்கும். "
              "மேலும் செய்திகளுக்கு நாமக்கல் த்ரீ சிக்ஸ்டி பக்கத்தை பின்தொடருங்கள்.")

    def test_shorter_keeps_first_and_follow_line(self):
        out = post.shorten_script(self.SCRIPT, 0.5)
        self.assertLess(len(out), len(self.SCRIPT))
        self.assertTrue(out.startswith("பொத்தனூர் சந்தையில்"))
        self.assertTrue(out.endswith("பின்தொடருங்கள்."))
        self.assertGreaterEqual(len(re.split(r"(?<=[.!?])\s+", out)), 3)

    def test_short_script_unchanged(self):
        s = "ஒன்று. இரண்டு. மேலும் செய்திகளுக்கு பின்தொடருங்கள்."
        self.assertEqual(post.shorten_script(s, 0.5), s)


class NotNews(unittest.TestCase):
    """owner 29 Oct (RN-189 egg price): a story that only says the article has no details is never filed or posted;
    a real story with one such sentence keeps its facts and loses only that sentence (RN-112)"""
    EMPTY = ("முட்டை விலை நிலவரம் குறித்த விவரம் இந்தக் கட்டுரையில் வெளியிடப்படவில்லை. கட்டுரையில் முட்டை விலை எவ்வளவு என்ற எண்ணோ தகவலோ இல்லை. "
             "வேறு ஒரு செய்தி உள்ளது. அந்தச் செய்தி முட்டை விலையுடன் தொடர்புடையது அல்ல. முட்டை விலை விவரம் தெரியவந்ததும் பகிரப்படும். "
             "மேலும் செய்திகளுக்கு நாமக்கல் த்ரீ சிக்ஸ்டி பக்கத்தை பின்தொடருங்கள்.")
    REAL = ("நாமக்கல்லில் ஓய்வு பெற்றோர் நலச்சங்கக் கூட்டம் நடைபெற்றது. அகவிலைப்படியுடன் ஓய்வூதியம் வழங்க வேண்டும் என கோரிக்கை விடுக்கப்பட்டது. "
            "மாவட்டத் தலைவர் தலைமை வகித்தார். 2003க்குப் பின் பணியில் சேர்ந்தோர் இக்கோரிக்கையின் கீழ் வருகின்றனர். "
            "மொத்தப் பண பலன்கள் குறித்த முழு விவரம் இன்னும் தெரியவரவில்லை. மேலும் செய்திகளுக்கு நாமக்கல் த்ரீ சிக்ஸ்டி பக்கத்தை பின்தொடருங்கள்.")

    def setUp(self):
        import freshness
        self.f = freshness

    def test_empty_story_rejected(self):
        self.assertTrue(self.f.no_news("முட்டை விலை நிலவரம்", self.EMPTY, "").startswith("not news"))

    def test_headline_saying_no_detail_rejected(self):
        self.assertTrue(self.f.no_news("முட்டை விலை - விவரம் இன்னும் தெரியவில்லை", "", ""))

    def test_real_story_kept_and_cleaned(self):
        self.assertEqual(self.f.no_news("ஓய்வு பெற்றோர் நலச்சங்கக் கூட்டம்", self.REAL, ""), "")
        out = self.f.strip_no_news(self.REAL)
        self.assertNotIn("தெரியவரவில்லை", out)
        self.assertIn("அகவிலைப்படியுடன்", out)
        self.assertTrue(out.endswith("பின்தொடருங்கள்."))

    def test_posting_gate_blocks_it(self):
        row = {"source": "https://example.com/news/test_posting_gate_blocks_it-1", "story_id": "RN-189", "headline_ta": "முட்டை விலை நிலவரம்", "headline_en": "Egg price update", "category": "Business & Prices",
               "published": post.datetime.now(post.IST).isoformat(), "researched": post.datetime.now(post.IST).strftime("%d %b %Y, %H:%M"),
               "reel_script": self.EMPTY, "caption": "", "slides_spec": "{}"}
        self.assertTrue(post.skip_reason(row).startswith(("not news", "known issue meta_article")))      # blocked either way


class OwnerFixes29Oct(unittest.TestCase):
    """29 Oct: RN-189 (deleted by the owner) wrote about the article; RN-188 + RN-189 were both today's egg price; Claude backup model id"""

    def test_script_about_the_article_refused(self):
        import validate
        d = dict(json.loads((ROOT / "research_free" / "examples.json").read_text(encoding="utf-8"))[0]["output"])
        d["reel_script"] = ("முட்டை விலை நிலவரம் குறித்த விவரம் இந்தக் கட்டுரையில் வெளியிடப்படவில்லை. "
                            "முட்டை விலை விவரம் தெரியவந்ததும் பகிரப்படும். " + validate.LAST)
        self.assertTrue([x for x in validate.validate(d, "") if "talks about the article" in x])
        d = dict(json.loads((ROOT / "research_free" / "examples.json").read_text(encoding="utf-8"))[0]["output"])
        self.assertFalse([x for x in validate.validate(d, "") if "talks about the article" in x])

    def test_one_egg_price_a_day(self):
        now = f"{TODAY:%d %b %Y}, 06:40"
        a = {"story_id": "RN-188", "researched": now, "headline_ta": "நாமக்கல் மண்டலத்தில் முட்டை விலை ரூ.5.70-ஆக நீடிப்பு", "headline_en": "Egg price stays"}
        b = {"story_id": "RN-189", "researched": now, "headline_ta": "முட்டை விலை நிலவரம்", "headline_en": ""}
        self.assertEqual("egg", fr.same_day_recurring(a, b))
        y = dict(a, researched=f"{TODAY - datetime.timedelta(days=1):%d %b %Y}, 06:40")
        self.assertEqual("", fr.same_day_recurring(y, b))      # tomorrow's price is a new post
        self.assertEqual("", fr.same_day_recurring(a, {"researched": now, "headline_ta": "ராசிபுரத்தில் பைக் திருட்டு"}))
        post.ALL_ROWS = [dict(a, post_status="Posted")]
        try:
            with mock.patch.object(post, "link_hold", return_value=""):      # owner 21 Nov: the source-link rule is tested in test_source_link_21nov.py
                self.assertIn("one egg price post a day", post.skip_reason(dict(b, source="", category="", published=f"{TODAY}", notes="", batch="", review="Auto")))
        finally:
            post.ALL_ROWS = []

    def test_claude_model_exists(self):
        # owner 29 Oct: the newest Haiku by default, with the older one only as an automatic fallback if the name is refused
        src = (ROOT / "research_free" / "llm.py").read_text()
        self.assertIn('os.environ.get("ANTHROPIC_MODEL") or "claude-haiku-5-5"', src)
        self.assertIn('model = body["model"] = "claude-haiku-4-5"', src)


class FreeImagesFirst(unittest.TestCase):
    """owner 29 Oct: Cloudflare and NVIDIA (free) first; FAL only when they fail (cover dev, scenes schnell)"""

    def order(self, fail, cheap=False):
        import imagegen
        calls = []
        def src(name):
            def f(*a, **k):
                calls.append(name)
                if name in fail:
                    raise RuntimeError(name + " 429: daily free allocation used")
                return b"img"
            return f
        saved = {k: getattr(imagegen, k) for k in ("_cf", "generate_nvidia", "_fal", "to_story_size")}
        env = {k: os.environ.get(k) for k in ("FAL_KEY", "NVIDIA_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")}
        imagegen._cf, imagegen.generate_nvidia, imagegen.to_story_size = src("cloudflare"), src("nvidia"), (lambda b: b)
        imagegen._fal = lambda p, s, k, model=None: src(model)()
        os.environ.update({k: "test" for k in env})
        imagegen.DEAD.clear()
        try:
            imagegen.generate("p", 1, cheap=cheap)
        finally:
            for k, v in saved.items():
                setattr(imagegen, k, v)
            for k, v in env.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            imagegen.DEAD.clear()
        return calls

    def test_free_first_then_fal(self):
        self.assertEqual(["cloudflare"], self.order(set()))
        self.assertEqual(["cloudflare", "nvidia"], self.order({"cloudflare"}))
        self.assertEqual(["cloudflare", "nvidia", "fal-ai/flux/dev"], self.order({"cloudflare", "nvidia"}))      # cover
        self.assertEqual(["cloudflare", "nvidia", "fal-ai/flux/schnell"], self.order({"cloudflare", "nvidia"}, cheap=True))      # scenes 2-3


class NewsImagePrompt(unittest.TestCase):
    """owner 29 Oct: a clean, detailed prompt so the picture shows THIS news - the scene first, generic covers sent back"""
    GOOD = ("Two police constables in khaki unload seized liquor bottles from a white mini lorry onto a long table outside the Pallipalayam "
            "police station while four men in shirts and veshti stand in a line nearby; the bottles are stacked in cartons, a police jeep is "
            "parked behind, neem trees shade the station compound, late morning sunlight, light clouds, eye-level 35 mm wide shot showing the "
            "table, the lorry and the station gate.")

    def test_scene_first(self):
        p = collect.IMG_TEMPLATE.format(scene=self.GOOD)
        self.assertTrue(p.startswith("Two police constables"))
        self.assertIn("No text", p)

    def test_generic_cover_sent_back(self):
        head = "Police seize 120 liquor bottles from a mini lorry near Pallipalayam"
        self.assertTrue(collect.scene_ok(self.GOOD, head))
        self.assertFalse(collect.scene_ok("A quiet village road in Tamil Nadu with trees and houses in daylight. " * 4, head))
        self.assertFalse(collect.scene_ok("Police seize liquor bottles from a lorry.", head))      # too short



class HeadlineOnlyAndMadeUp(unittest.TestCase):
    """owner 29 Oct (RN-12 Coimbatore, K.N. Nehru raid): a page that is only a headline is not written (the writer invented
    the rest), and a draft whose words mostly do not come from a Tamil article is not filed. Short real briefs still pass."""
    def test_headline_only_page_has_no_body(self):
        a = {"title": "KN Nehru Raid| எதிர்பாரா ட்விஸ்ட்டாக கோவையிலும்.. அதிரும் சிங்காநல்லூர்",
             "text": "KN Nehru Raid| எதிர்பாரா ட்விஸ்ட்டாக கோவையிலும்.. அதிரும் சிங்காநல்லூர் எதிர்பாரா ட்விஸ்ட்டாக கோவையிலும்"}
        self.assertLess(len(collect.body_words(a)), collect.HEADLINE_ONLY_MIN)

    def test_short_real_brief_passes(self):
        a = {"title": "சூதாட்டம் ஆடிய 6 பேருக்கு காப்பு",
             "text": "சூதாட்டம் ஆடிய 6 பேருக்கு காப்பு. பரமத்தி வேலூர் போலீசார் ரோந்து சென்றபோது பணம் வைத்து சூதாடிய ஆறு பேரை கைது செய்து ரூ.11,600 பறிமுதல் செய்தனர். அனைவரும் ஜாமீனில் விடுவிக்கப்பட்டனர்."}
        self.assertGreaterEqual(len(collect.body_words(a)), collect.HEADLINE_ONLY_MIN)

    def test_made_up_draft_rejected(self):
        art = {"url": "https://example.com/a", "title": "t", "published": collect.datetime.datetime.now(collect.IST).isoformat(),
               "text": " ".join(["நாமக்கல்லில்", "போலீசார்", "விசாரணை", "நடத்தினர்", "பொதுமக்கள்", "கோரிக்கை"] * 15)}
        d = {"tamil_headline": "நாமக்கல் செய்தி", "english_headline": "x", "category": "c", "location": "l", "scenes": ["s"],
             "reel_script": "", "caption": "", "slides_spec": {}}
        story, why = collect.file_story(art, (d, "test", ["not grounded: only 37% of the words come from the article"], 1), [], [])
        self.assertIsNone(story)
        self.assertIn("likely made up", why)


class OtherScriptLetters(unittest.TestCase):
    """owner 29 Oct (Coimbatore RN-5, 7, 17, 20, 22): letters of another script inside Tamil words are repaired, so the voice
    reads the word and the card shows Tamil letters; Chinese/Korean letters are removed"""
    def test_indic_letters_become_tamil(self):
        import verify
        self.assertEqual(verify.fix_scripts("ஒண்டிப்புதூர் மின்பிரிவில்".replace("ர்", "র்", 1)), "ஒண்டிப்புதூர் மின்பிரிவில்")
        self.assertEqual(verify.clean_text("நির்देசம்"), "நிர்தேசம்")
        self.assertEqual(verify.clean_text("போலீस் நிலையம்"), "போலீஸ் நிலையம்")

    def test_cjk_removed_and_tamil_untouched(self):
        import verify
        self.assertNotRegex(verify.clean_text("தேனி சிறை탈출்க்குப் பின்னர்"), "[가-힯]")
        s = "சாதாரண தமிழ் வாக்கியம்: ரூ.1,109 கட்டணம், 26ஆம் தேதி."
        self.assertEqual(verify.clean_text(s), s)


class TamilSourcesOnly(unittest.TestCase):
    """owner 29 Oct: news only from Tamil-language articles; English pages are skipped (a hand-given link still goes)"""
    def test_english_article_skipped(self):
        a = {"title": "Coimbatore court sentences six to 10 years in prison in 2015 child trafficking case",
             "text": "A Coimbatore court on Wednesday sentenced six people to ten years in prison in a 2015 case of selling a one-year-old girl. " * 4}
        self.assertFalse(collect.tamil_source(a))

    def test_tamil_article_kept(self):
        a = {"title": "கோவையில் விளக்கேற்றும்போது சேலை தீப்பிடித்து மூதாட்டி உயிரிழப்பு",
             "text": "சாய்பாபா காலனி, கே.கே.புதூர் 7ஆம் வீதியில் வசிக்கும் லட்சுமி பூஜை அறையில் விளக்கேற்றியபோது சேலையில் தீ பற்றியது. Coimbatore."}
        self.assertTrue(collect.tamil_source(a))


class OldEventAndSameEvent(unittest.TestCase):
    """owner 29 Oct: an old event re-told in a new article (Coimbatore RN-29, a Dec 2025 wedding) is not posted; the same event
    from another outlet in other words (Coimbatore RN-13 / RN-24 bus fight) is not posted twice"""
    def test_old_event(self):
        import freshness, datetime
        t = "நடிகை சமந்தா, இயக்குநர் ராஜ் திருமணம் செய்துகொண்டனர். 1 டிசம்பர் 2025 அன்று லிங்க பைரவி கோயிலில் திருமணம் நடந்தது."
        self.assertTrue(freshness.old_event(t, datetime.date(2026, 10, 29)))
        self.assertEqual(freshness.old_event("2015 ஜூலை 28 குழந்தை விற்பனை வழக்கில் புதன்கிழமை தீர்ப்பு: 6 பேருக்கு சிறை", datetime.date(2026, 10, 29)), "")
        self.assertEqual(freshness.old_event("பள்ளிப்பாளையத்தில் தெருநாய் தொல்லை அதிகரிப்பு, மக்கள் கோரிக்கை", datetime.date(2026, 10, 29)), "")

    def test_same_event_other_words(self):
        import freshness
        a = ("கோவையில் பேருந்து ஓட்டுநர்கள் நடுரோட்டில் தாக்கிக்கொண்ட சம்பவம் வைரல். இரண்டு தனியார் பேருந்துகளின் ஓட்டுநர்கள் மற்றும் நடத்துநர்கள் "
             "பயணிகளை ஏற்றுவதில் ஏற்பட்ட போட்டியால் நடுரோட்டில் அடிதடியில் ஈடுபட்டனர். வீடியோ இணையத்தில் பரவியது. பீளமேடு போக்குவரத்து பாதிப்பு.")
        b = ("பீளமேடுவில் இரண்டு பேருந்து ஊழியர்கள் நடுரோட்டில் அடிதடி. தனியார் பேருந்துகளின் ஓட்டுனர்கள் நடத்துனர்கள் பயணிகளை ஏற்றுவதில் "
             "போட்டியால் மோதல். நடுரோட்டில் சரமாரியாக தாக்கினர். காட்சிகள் இணையத்தில் பரவியது. பீளமேடு போக்குவரத்து பாதிப்பு.")
        other = ["எருமப்பட்டியில் குப்பை எரித்தபோது தீ விபத்து", "நாமக்கல்லில் முட்டை விலை ரூ.5.70", "மோகனூரில் மணல் திருட்டு"] * 10
        df = freshness.event_df([a, b] + other)
        self.assertTrue(freshness.same_event(a, b, df))
        self.assertFalse(freshness.same_event(a, other[0] * 3, df))


class SameEventAtWriteTime(unittest.TestCase):
    """29 Oct RN-193: the online cracker scam (posted as RN-168 on 28 Oct) was written again from another outlet,
    because the headlines differ by one number ('2 நாட்களில்') - the article text is now checked against filed reel scripts"""
    RN168 = 'ஆன்லைனில் குறைந்த விலை பட்டாசு என்ற போலி விளம்பரங்களை நம்பி நாமக்கல் மாவட்டத்தில் 25 பேர் ஏமாந்துள்ளனர். 2 நாட்களில் அவர்கள் மொத்தம் ரூ.1.50 லட்சம் இழந்துள்ளனர். தீபாவளி பண்டிகை நவம்பர் 8ஆம் தேதி கொண்டாடப்படுகிறது. இதையொட்டி பொதுமக்கள் பட்டாசுகளை ஆன்லைனில் ஆர்டர் செய்கின்றனர். இதை பயன்படுத்தி மோசடி கும்பல்கள் போலி இணையதளங்கள் மற்றும் சமூக வலைதளங்களில் விளம்பரம் செய்கின்றன. சிவகாசி பட்டாசுகளுக்கு 75 முதல் 80 சதவீதம் வரை தள்ளுபடி என்று கூறி ஏமாற்றுகின்றனர். முதலீடு செய்தால் இரட்டிப்பு பணம் கிடைக்கும் என்றும் ஆசை காட்டுகின்றனர். நாமக்கல் மாவட்ட சைபர் கிரைம் போலீஸ் ஏடிஎஸ்பி விஜயராகவன், பட்டாசு ஆர்டர் செய்வதற்கு முன் இணையதளம் அல்லது நிறுவனத்தின் நம்பகத்தன்மையை உறுதி செய்ய வேண்டும் என அறிவுறுத்தியுள்ளார்.'
    ART = 'ஆன்லைன் பட்டாசு விளம்பரத்தை நம்பி நாமக்கல் மாவட்டத்தில் 25 பேர் ரூ.1.50 லட்சம் பணத்தை இழந்துள்ள சம்பவம் பெரும் பரபரப்பை ஏற்படுத்தியுள்ளது. வரும் நவம்பர் 8ஆம் தேதி தீபாவளி பண்டிகை கொண்டாடப்பட உள்ள நிலையில், சிவகாசியில் இருந்து ஆன்லைன் மூலம் பொதுமக்கள் பட்டாசுகளைத் தேர்வு செய்து ஆர்டர் செய்து வருகின்றனர். இதைப் பயன்படுத்திக் கொள்ளும் மோசடிக் கும்பல்கள், போலி இணையதளங்கள் மற்றும் சமூக வலைதளங்கள் மூலம் விளம்பரம் செய்து பொதுமக்களை ஏமாற்றி வருகின்றன. குறிப்பாக, சிவகாசி பட்டாசுகளுக்கு 75 முதல் 80 சதவீதம் வரை தள்ளுபடி தருவதாகக் கூறி போலி விளம்பரங்கள் வாயிலாகப் பணம் பறிக்கப்படுகிறது. இது குறித்து எச்சரிக்கை விடுத்துள்ள நாமக்கல் மாவட்ட சைபர் கிரைம் காவல் கூடுதல் கண்காணிப்பாளர் விஜயராகவன், பொதுமக்கள் பட்டாசு ஆர்டர் செய்யும் முன் இணையதளத்தின் நம்பகத்தன்மையை உறுதி செய்ய வேண்டும் எனத் தெரிவித்துள்ளார்.'
    OTHER = [("RN-%d" % i, "நாமக்கல் %s சாலை பணி %d கோடி ரூபாய் ஒதுக்கீடு செய்யப்பட்டு பணிகள் தொடக்கம் ஊராட்சி தலைவர் தகவல்" % (w, i))
             for i, w in enumerate(["மோகனூர்", "சேந்தமங்கலம்", "எருமப்பட்டி", "கொல்லிமலை", "பரமத்தி", "வெண்ணந்தூர்"], 1)]

    def recent(self, when):
        rows = [{"story_id": "RN-168", "researched": when, "reel_script": self.RN168}]
        rows += [{"story_id": s, "researched": when, "reel_script": t} for s, t in self.OTHER]
        return rows

    def test_same_event_other_outlet_is_not_written(self):
        art = {"title": "ஆன்லைன் பட்டாசு மோகம்: நாமக்கல்லில் 2 நாட்களில் 25 பேர் ரூ.1.50 லட்சம் இழப்பு", "text": self.ART,
               "published": TODAY.isoformat()}
        y = (TODAY - datetime.timedelta(days=1)).strftime("%d %b %Y, 22:32")
        self.assertEqual(collect.same_event_filed(art, self.recent(y)), "RN-168")

    def test_old_story_or_other_news_is_not_a_duplicate(self):
        art = {"title": "x", "text": self.ART, "published": TODAY.isoformat()}
        old = (TODAY - datetime.timedelta(days=5)).strftime("%d %b %Y, 22:32")
        self.assertEqual(collect.same_event_filed(art, self.recent(old)), "")
        other = {"title": "ராசிபுரம் ஏரியில் கழிவுநீர்", "text": self.OTHER[0][1], "published": TODAY.isoformat()}
        rows = [r for r in self.recent(TODAY.strftime("%d %b %Y, 10:00")) if r["story_id"] != "RN-1"]
        self.assertEqual(collect.same_event_filed(other, rows), "")


class ListingPagesAreNotArticles(unittest.TestCase):
    """29 Oct RN-194: tamil.abplive.com/topic/missing-girl/page-2 (a list of stories from all districts) was written as one story"""
    def test_listing_urls(self):
        for u in ("https://tamil.abplive.com/topic/missing-girl/page-2/amp", "https://www.example.com/tag/namakkal",
                  "https://tamil.news18.com/author/x/", "https://site.in/news?page=3"):
            self.assertTrue(allnews.is_listing(u), u)
            self.assertFalse(allnews.local_ok(u, "நாமக்கல்லில் சிறுமி மீட்பு"), u)
        for u in ("https://www.dinamani.com/all-editions/edition-dharmapuri/namakkal/2026/Oct/29/x",
                  "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/pallipalayam-farmers-worr/1"):
            self.assertFalse(allnews.is_listing(u), u)


class WrittenForAnotherDistrict(unittest.TestCase):
    """29 Oct RN-195: Erode (Punjai Puliyampatti) onion prices were written for Namakkal 360; spellings with ப் were not seen as ours"""
    def test_other_place_in_first_lines(self):
        s = "சின்ன வெங்காயம் விலை கிலோ ரூ.150 வரை உயர்ந்துள்ளது. ஈரோடு மாவட்டம் புஞ்சை புளியம்பட்டி வாரச்சந்தையில் இன்று விற்பனையானது."
        self.assertTrue(allnews.written_elsewhere("சின்ன வெங்காயம் விலை கிடுகிடு உயர்வு", s))
        self.assertTrue(post.not_namakkal({"source": "https://www.dailythanthi.com/news/tamilnadu/x", "headline_ta": "சின்ன வெங்காயம் விலை உயர்வு",
                                           "reel_script": s, "caption": s}))

    def test_namakkal_stories_pass(self):
        self.assertEqual(allnews.written_elsewhere("நாமக்கல்லில் தர்ணா", "சேலம் சாலையில் நாமக்கல்லில் தர்ணா நடந்தது."), "")
        self.assertEqual(allnews.written_elsewhere("தெருநாய் தொல்லை", "பள்ளிப்பாளையம் யூனியன் பகுதியில் தெருநாய் தொல்லை அதிகரித்து வருகிறது."), "")
        self.assertTrue(allnews.has_place("கொக்கராயன்பேட்டையில் பயிற்சி"))


class CaptionCleanRuns(unittest.TestCase):
    """29 Oct: clean_caption used verify without importing it - every post job crashed with NameError for ~2.5 hours"""
    def test_clean_caption_runs(self):
        out = post.clean_caption({"caption": "செய்தி வரி ஒன்று\n\n#News", "headline_ta": "செய்தி", "story_id": "RN-1"})
        self.assertIn(out, (True, False, None) if not isinstance(out, str) else (out,))      # it must simply run


class KnownIssuesNeverRepeat(unittest.TestCase):
    """owner 29 Oct: once an issue is found it must never repeat - every entry of research_free/known_issues.py catches its own
    bad example and lets its good example through, at writing (validate) and at posting (skip_reason)"""

    def test_every_issue_catches_its_example(self):
        import known_issues
        for iid, seen, check, bad, good in known_issues.ISSUES:
            self.assertIn(iid, [x for x, _ in known_issues.problems(bad)], f"{iid} ({seen}) no longer caught")
            self.assertNotIn(iid, [x for x, _ in known_issues.problems(good)], f"{iid} blocks a good story")

    def test_checked_at_posting(self):
        import known_issues
        post.ALL_ROWS = []
        for iid, seen, check, bad, good in known_issues.ISSUES:
            row = dict(bad, story_id="RN-T", source="", published="", researched="", notes="", batch="", review="Auto")
            import verify
            fixed = known_issues.repair(dict(row, **{k: verify.clean_text(row.get(k) or "") for k in ("headline_ta", "reel_script", "caption")}))
            repaired = iid not in [x for x, _ in known_issues.problems(fixed)]      # e.g. stray letters of another script are repaired
            self.assertTrue(repaired or f"known issue {iid}" in post.skip_reason(row), f"{iid} would be posted again")


class ReachPlan29Oct(unittest.TestCase):
    """owner 29 Oct views plan: 60 s reels, full details in the caption, English search line, 5 focused hashtags, location tags"""

    def setUp(self):
        # owner 4 Dec: the district + News + BreakingNews + Trending + Viral rule replaces this older hashtag set; these tests check the older set
        patcher = mock.patch.dict(post.CONFIG["reach"], {"hashtag_rule": None})
        patcher.start()
        self.addCleanup(patcher.stop)
    ROW = {"headline_ta": "ராசிபுரத்தில் பைக் திருட்டு: வாலிபர் கைது", "headline_en": "Youth arrested for bike thefts in Rasipuram", "location": "ராசிபுரம், நாமக்கல்",
           "caption": "🚨 ராசிபுரத்தில் பைக் திருட்டு: வாலிபர் கைது\n\n📰 முழு விவரம்:\nராசிபுரத்தில் தொடர்ந்து பைக்குகள் திருடப்பட்டன.\n\n"
                      "📍 ராசிபுரம், நாமக்கல் | 29 அக்டோபர் 2026\n\n#Namakkal360 #Namakkal #ராசிபுரம்திருட்டு #NamakkalNews"}

    def tags(self, page_tag):
        old = post.TAG
        post.TAG = page_tag
        try:
            out = post.final_caption(dict(self.ROW))
        finally:
            post.TAG = old
        return out, [l for l in out.strip().split("\n") if l.startswith("#")][-1].split()

    def test_five_focused_hashtags_both_pages(self):
        for page_tag, want in (("#Namakkal360", ("#Namakkal360", "#Namakkal", "#Rasipuram", "#NamakkalCrime", "#நாமக்கல்")),      # 13 Dec: #<City><Topic>
                               ("#Rasipuram360", ("#Rasipuram360", "#Rasipuram", "#Namakkal", "#RasipuramCrime", "#ராசிபுரம்"))):
            out, tags = self.tags(page_tag)
            self.assertEqual(sorted(want), sorted(tags), page_tag)      # owner 2 Nov pattern

    def test_english_search_line_added_whole_words(self):
        out, _ = self.tags("#Namakkal360")
        self.assertIn("Youth arrested for bike thefts in Rasipuram | Namakkal news", out)
        row = dict(self.ROW, headline_en="Rasipuram substation maintenance: today's power cut shortened to 9 AM-2 PM instead of the usual full day schedule")
        line = next(l for l in post.final_caption(row).split("\n") if l.endswith("| Namakkal news"))
        self.assertTrue(line.split(" | ")[0].split()[-1].isalpha() or line.split(" | ")[0][-1].isdigit(), line)

    def test_switches(self):
        c = json.loads((ROOT / "poster" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(88, c["reel_max_seconds"])      # owner 31 Oct: 90 s (88 = under the 90 s check)
        self.assertTrue(c["location_tags"])
        self.assertTrue(c["locations"].get("default") and c["locations"].get("rasipuram"))
        self.assertIn("no brand names", collect.IMG_TEMPLATE)


class CaptionAllFacts(unittest.TestCase):
    """owner 29 Oct: the caption must hold ALL the information of the news (Namakkal RN-175, 178, 181: a date, ages, a percentage were missing)"""
    ART = ("ராசிபுரம், அக்.29: ராசிபுரம் பகுதியில் தொடர்ந்து பைக்குகள் திருடப்பட்டு வந்தன. "
           "அதை தொடர்ந்து, கடந்த 17ல், பேளுக்குறிச்சி முத்துராஜ் என்பவரின் பைக் திருடப்பட்டது; அந்த திருட்டிலும் வாலிபர் சம்பந்தப்பட்டார். "
           "பைக் திருட்டு வழக்கில் போலீசார் 23 வயது வாலிபரை கைது செய்தனர். "
           "நாமக்கல்லில் நவ.1ல் குரூப் 2 தேர்வு: 14,199 பேர் பங்கேற்பு")      # the last line is another headline on the same page
    STORY = "ராசிபுரத்தில் பைக் திருட்டு: வாலிபர் கைது. பேளுக்குறிச்சி முத்துராஜ் பைக் திருடப்பட்டது. போலீசார் வாலிபரை கைது செய்தனர்."

    def test_missing_fact_found(self):
        import validate
        miss = validate.caption_missing_facts("📰 முழு விவரம்:\nபைக் திருட்டு வழக்கில் 23 வயது வாலிபர் கைது.", self.ART, self.STORY)
        self.assertTrue(any(m.startswith("17") for m in miss), miss)

    def test_other_headlines_and_dateline_ignored(self):
        import validate
        cap = "📰 முழு விவரம்:\nராசிபுரத்தில் 17ஆம் தேதி பைக் திருடப்பட்டது; பைக் திருட்டு வழக்கில் 23 வயது வாலிபர் கைது."
        self.assertEqual([], validate.caption_missing_facts(cap, self.ART, self.STORY))


class RepairNotLose(unittest.TestCase):
    """owner 30 Oct: RN-199, RN-200, RN-203 were held back for a card cut mid-phrase / a sentence said twice - repair them, never lose the news"""

    def test_card_and_repeat_repaired(self):
        import known_issues
        row = {"headline_ta": "பயிற்சி வகுப்பு", "caption": "📰 முழு விவரம்:\nவிவரம் இங்கே.",
               "reel_script": "இன்று பயிற்சி வகுப்பு தொடங்கியது. இன்று பயிற்சி வகுப்பு தொடங்கியது. மாணவர்கள் கலந்துகொண்டனர்.",
               "slides_spec": json.dumps({"slides": [{"lines": ["மாணவர்களுக்கு இலவச பயிற்சி வகுப்புகளுக்குப்", "நாளை தொடக்கம்"]}]}, ensure_ascii=False)}
        fixed = known_issues.repair(row)
        self.assertEqual([], known_issues.problems(fixed))
        self.assertEqual(1, fixed["reel_script"].count("இன்று பயிற்சி வகுப்பு தொடங்கியது"))
        self.assertIn("மாணவர்கள் கலந்துகொண்டனர்", fixed["reel_script"])
        post.ALL_ROWS = []
        self.assertNotIn("known issue", post.skip_reason(dict(row, story_id="RN-T", source="", published="", researched="", review="Auto")))


class CodeBugsNeverRepeat(unittest.TestCase):
    """owner 30 Oct: a bug fixed once must never come back. 29 Oct every posting job crashed: 'verify' was used in clean_caption without
    being imported. (1) No file may use a name that is not defined (checked by pyflakes on GitHub). (2) The caption and posting-check
    steps are run end to end on a sample story, so a crash there fails the tests, not the live posting."""

    def test_no_undefined_names(self):
        try:
            from pyflakes import api, reporter
        except ImportError:
            self.skipTest("pyflakes is installed by tests.yml on GitHub")
        import io, glob
        out, err = io.StringIO(), io.StringIO()
        for f in sorted(glob.glob(str(ROOT / "poster" / "*.py")) + glob.glob(str(ROOT / "research_free" / "*.py")) + glob.glob(str(ROOT / "reel" / "*.py"))):
            api.checkPath(f, reporter.Reporter(out, err))
        bad = [l for l in out.getvalue().splitlines() if "undefined name" in l or "referenced before assignment" in l]
        self.assertEqual([], bad)

    def test_posting_text_steps_run(self):
        post.ALL_ROWS = []
        row = {"story_id": "RN-T", "headline_ta": "சோதனை செய்தி: சாலை விபத்து", "headline_en": "Road accident test", "category": "Accident",
               "location": "", "source": "", "published": "", "researched": "", "notes": "", "batch": "", "review": "Auto", "post_to": "",
               "caption": "🚗 சோதனை செய்தி\n\n📰 முழு விவரம்:\nசாலையில் விபத்து நடந்தது.\n\n#Test",
               "reel_script": "சாலையில் விபத்து நடந்தது. மேலும் செய்திகளுக்கு பின்தொடருங்கள்.", "slides_spec": json.dumps({"v": 3, "slides": []})}
        post.clean_caption(dict(row))
        post.final_caption(dict(row))
        post.check_text(dict(row), json.loads(row["slides_spec"]))
        post.skip_reason(dict(row))


class FreePicturesFirst30Oct(unittest.TestCase):
    """owner 30 Oct: free pictures first - Cloudflare (pictures only) -> SiliconFlow -> Together -> Pollinations -> NVIDIA -> FAL last;
    2 pictures per reel; a service without its key is skipped (nothing changes until the owner adds it)"""

    def run_order(self, fail, keys):
        import imagegen
        calls = []
        def src(name):
            def f(*a, **k):
                calls.append(name)
                if name in fail:
                    raise RuntimeError(name + " 429: daily limit (per day)")
                return b"img"
            return f
        saved = {k: getattr(imagegen, k) for k in ("_cf", "generate_nvidia", "_fal", "to_story_size", "EXTRA_FREE")}
        names = ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "NVIDIA_API_KEY", "FAL_KEY", "TOGETHER_API_KEY", "POLLINATIONS_API_KEY")
        env = {k: os.environ.get(k) for k in names}
        imagegen._cf, imagegen.generate_nvidia, imagegen.to_story_size = src("cloudflare"), src("nvidia"), (lambda b: b)
        imagegen._fal = lambda p, s, k, model=None: src("fal")()
        imagegen.EXTRA_FREE = [(n, e, src(n)) for n, e, _ in saved["EXTRA_FREE"]]
        for k in names:
            os.environ.pop(k, None)
        os.environ.update({k: "test" for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "NVIDIA_API_KEY", "FAL_KEY") + keys})
        imagegen.DEAD.clear()
        real_sleep, imagegen.time.sleep = imagegen.time.sleep, (lambda *a: None)      # no real waiting between retries in tests
        try:
            imagegen.generate("A police jeep at Rasipuram bus stand", 1)
        except Exception:
            pass
        finally:
            imagegen.time.sleep = real_sleep
            for k, v in saved.items():
                setattr(imagegen, k, v)
            for k, v in env.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
            imagegen.DEAD.clear()
        return calls

    def test_order_with_all_keys(self):      # owner 30 Oct: Cloudflare -> Pollinations -> NVIDIA -> FAL (SiliconFlow removed, Together not used)
        keys = ("POLLINATIONS_API_KEY",)
        self.assertEqual(["cloudflare"], self.run_order(set(), keys))
        self.assertEqual("pollinations", self.run_order({"cloudflare"}, keys)[-1])
        calls = self.run_order({"cloudflare", "pollinations", "nvidia"}, keys)
        self.assertEqual("fal", calls[-1], calls)      # paid FAL only after every free one
        self.assertNotIn("fal", self.run_order({"cloudflare"}, keys))
        import imagegen
        self.assertNotIn("siliconflow", [n for n, _, _ in imagegen.EXTRA_FREE])

    def test_missing_key_means_skipped(self):
        calls = self.run_order({"cloudflare"}, ())
        self.assertNotIn("pollinations", calls)
        self.assertEqual("nvidia", calls[-1])      # without the new keys the order is exactly as before

    def test_cloudflare_kept_for_pictures(self):
        import llm
        old = {k: os.environ.get(k) for k in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "GEMINI_API_KEY", "GROQ_API_KEY", "GH_MODELS_TOKEN", "NVIDIA_API_KEY", "MISTRAL_API_KEY", "OPENROUTER_API_KEY")}
        for k in old:
            os.environ.pop(k, None)
        os.environ.update(CLOUDFLARE_API_TOKEN="t", CLOUDFLARE_ACCOUNT_ID="a")
        try:
            self.assertFalse([c for c in llm.chain() if c[0] == "cloudflare"])
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def test_two_pictures_per_reel(self):
        self.assertEqual(3, collect.pictures_per_reel())
        self.assertEqual(3, json.loads((ROOT / "poster" / "config.json").read_text(encoding="utf-8"))["free_images"]["pictures_per_reel"])


class FreeWriters30Oct(unittest.TestCase):
    """owner 30 Oct: only free writing models that really work - Gemini 3.6/3.5 first (3.8/3.7 skipped), Sarvam, Gemma 4, Groq;
    Cerebras removed (needs a card);
    GitHub Models, Mistral, OpenRouter, NVIDIA text removed; a provider without its key is skipped; Claude (paid) only after all of them"""
    KEYS = ("GEMINI_API_KEY", "SARVAM_API_KEY", "CEREBRAS_API_KEY", "GROQ_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
            "GH_MODELS_TOKEN", "MISTRAL_API_KEY", "OPENROUTER_API_KEY", "NVIDIA_API_KEY")

    def build(self, keys):
        import llm
        old = {k: os.environ.get(k) for k in self.KEYS}
        saved = (llm.gemini_models, llm.groq_models)
        for k in self.KEYS:
            os.environ.pop(k, None)
        os.environ.update({k: "t" for k in keys})
        llm.gemini_models = lambda key: ["gemini-3.6-flash", "gemini-3.5-flash"]
        llm.groq_models = lambda key: ["openai/gpt-oss-120b"]
        try:
            return [(p, m) for p, m, _, _ in llm.chain()]
        finally:
            llm.gemini_models, llm.groq_models = saved
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def test_order_and_removed(self):
        everything = ("GEMINI_API_KEY", "SARVAM_API_KEY", "CEREBRAS_API_KEY", "GROQ_API_KEY", "GH_MODELS_TOKEN", "MISTRAL_API_KEY",
                      "OPENROUTER_API_KEY", "NVIDIA_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID")
        ch = self.build(everything)
        providers = list(dict.fromkeys(p for p, _ in ch))
        self.assertEqual(["gemini", "groq"], providers)      # Sarvam off until writer-compare proves it (30 Oct: empty answers)      # Gemma ready but not live until proven (30 Oct test: 503/500)
        self.assertEqual(("gemini", "gemini-3.6-flash"), ch[0])
        import llm
        self.assertFalse(hasattr(llm, "_cerebras"))      # 30 Oct: Cerebras needs a card - paid, not used

    def test_without_new_keys_same_as_before(self):
        providers = list(dict.fromkeys(p for p, _ in self.build(("GEMINI_API_KEY", "GROQ_API_KEY"))))
        self.assertEqual(["gemini", "groq"], providers)      # Sarvam skipped until its key exists
        os.environ["WRITERS_ORDER"] = "gemma"
        try:
            self.assertEqual(["gemma"], list(dict.fromkeys(p for p, _ in self.build(("GEMINI_API_KEY",)))))      # writer-compare can test one
        finally:
            os.environ.pop("WRITERS_ORDER", None)

    def test_gemini_never_answering_models_last(self):
        import llm
        class R:
            status_code = 200
            def raise_for_status(self): pass
            def json(self):
                return {"models": [{"name": "models/" + n, "supportedGenerationMethods": ["generateContent"]}
                                   for n in ("gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash")]}
        real = llm.requests.get
        llm.requests.get = lambda *a, **k: R()
        try:
            got = llm.gemini_models("k")
        finally:
            llm.requests.get = real
        self.assertEqual(["gemini-3.6-flash", "gemini-3.5-flash"], got[:2])
        self.assertNotIn("gemini-3.8-flash", got)

    def test_gemma_reads_the_answer_not_the_thinking(self):
        import llm
        class R:
            status_code = 200
            text = ""
            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": "thinking...", "thought": True}, {"text": '{"ta": "சரி"}'}]}}]}
        real = llm.requests.post
        llm.requests.post = lambda *a, **k: R()
        try:
            self.assertEqual('{"ta": "சரி"}', llm._gemma("gemma-4-26b-a4b-it", "s", "u", "k"))
        finally:
            llm.requests.post = real

    def test_groq_retries_shorter_prompt_on_413(self):
        import llm
        sent = []
        class R:
            def __init__(self, code): self.status_code, self.text = code, "Request too large"
            def json(self): return {"choices": [{"message": {"content": "{}"}}]}
        def post(url, headers=None, json=None, timeout=None):
            sent.append(json["messages"][1]["content"])
            return R(413 if len(sent) == 1 else 200)
        real = llm.requests.post
        llm.requests.post = post
        try:
            llm._groq("m", "rules", "EXAMPLE ARTICLE: long example\n\nTODAY (IST): 30 Oct\nARTICLE: news", "k")
        finally:
            llm.requests.post = real
        self.assertEqual(2, len(sent))
        self.assertTrue(sent[1].startswith("TODAY (IST)") and "EXAMPLE" not in sent[1])

    def test_empty_answer_is_explained(self):
        import llm
        class R:
            status_code = 200
            def json(self):
                return {"choices": [{"finish_reason": "length", "message": {"content": None, "reasoning_content": "x" * 50}}]}
        old = llm.requests.post
        llm.requests.post = lambda *a, **k: R()
        try:
            with self.assertRaisesRegex(RuntimeError, "empty answer .*length"):
                llm._sarvam("sarvam-105b", "s", "u", "k")
        finally:
            llm.requests.post = old


class SameEventShortScripts(unittest.TestCase):
    """30 Oct RN-214 = RN-209: the Salem-road poultry-feed godown fire from two outlets, short scripts, 8 shared rare words.
    The poster picked RN-214 eight times and its last check refused it every time (same news on Instagram)"""
    A = ("நாமக்கல்லில் கோழித்தீவன குடோனில் திடீர் தீ விபத்து ஏற்பட்டது. நாமக்கல்-சேலம் சாலையில் கண்ணன் என்பவருக்குச் சொந்தமான குடோன் உள்ளது. "
         "கோழித்தீவன மூலப்பொருள் மூட்டைகள் அடுக்கி வைக்கப்பட்டிருந்த குடோனில் புகை வந்தது. தகவல் அறிந்த நாமக்கல் தீயணைப்புத் துறையினர் "
         "விரைந்து சென்று தீயை அணைத்தனர். இந்த தீ விபத்தில் 10 மூட்டைகள் மட்டும் சேதமடைந்தன.")
    B = ("நாமக்கல் சேலம் சாலை சுவாமி நகரில் கோழித்தீவன குடோனில் தீ விபத்து ஏற்பட்டது. இதில் ரூ.5 லட்சம் மதிப்புள்ள பொருட்கள் எரிந்து நாசமடைந்தன. "
         "கண்ணன் (48 வயது) என்பவர் இந்தக் குடோனை நடத்தி வருகிறார். இங்கு கோழித்தீவன மூலப்பொருட்கள் சேகரித்து வைக்கப்பட்டிருந்தன. "
         "தகவல் அறிந்து தீயணைப்பு வீரர்கள் சம்பவ இடத்திற்கு வந்தனர். பின்னர் தீயணைப்பு வீரர்கள் தீயை அணைத்தனர்.")
    OTHER = ["மோகனூர் சாலையில் புதிய பேருந்து நிழற்குடை திறப்பு விழா நடைபெற்றது ஊராட்சி தலைவர் திறந்து வைத்தார் பயணிகள் மகிழ்ச்சி",
             "ராசிபுரம் உழவர் சந்தையில் தக்காளி வரத்து அதிகரிப்பு விலை சரிவு விவசாயிகள் கவலை வியாபாரிகள் தகவல்",
             "கொல்லிமலை அரப்பளீஸ்வரர் கோவிலில் ஐப்பசி திருவிழா கொடியேற்றம் பக்தர்கள் திரளாக பங்கேற்பு சிறப்பு பூஜை"]

    def test_short_reports_of_one_event(self):
        self.assertTrue(fr.same_event(self.A, self.B, fr.event_df([self.A, self.B] + self.OTHER * 3)))

    def test_writer_sees_stories_of_its_own_round(self):
        today = datetime.datetime.now(IST).strftime("%d %b %Y, %H:%M")
        recent = [{"story_id": "a story filed this round", "researched": today, "reel_script": self.A}] + \
                 [{"story_id": f"RN-{i}", "researched": today, "reel_script": t} for i, t in enumerate(self.OTHER * 3)]
        self.assertTrue(collect.same_event_filed({"title": "குடோனில் தீ", "text": self.B, "published": TODAY.isoformat()}, recent))


class RefusedNotWrittenAgain(unittest.TestCase):
    """30 Oct (Namakkal): 'தினப்படியை உயர்த்த கோரி தொமுச ஆர்ப்பாட்டம்' and 'எஸ்.ஐ.ஆர்., போராட்டம் குறித்த கருத்தரங்கு' were written and refused
    as 'not Namakkal district news' 9 and 8 times - a refused story went back to the queue every round (a free-model call each time)"""
    NOT_HERE = "not Namakkal district news (the story's first lines name another place and no Namakkal place)"

    def blocked(self, st):
        # the rule at the start of every round: an item with one of these verdicts is 'checked earlier' and never queued again
        return st.get("s") in ("filed", "dup", "notext", "old", "notdistrict")

    def test_not_namakkal_gets_one_more_try_then_stops(self):
        st = {"n": 1}
        self.assertEqual("", collect.refusal_verdict(self.NOT_HERE, st))      # the model's wording may have hidden the Namakkal place
        self.assertEqual("notdistrict", collect.refusal_verdict(self.NOT_HERE, st))
        st["s"] = "notdistrict"
        self.assertTrue(self.blocked(st))

    def test_date_old_event_and_duplicate_stop_at_once(self):
        for why, v in (("stale: announced date 28 Oct has passed", "old"), ("old event: the story is about 12 Mar 2024", "old"),
                       ("duplicate after write", "dup")):
            self.assertEqual(v, collect.refusal_verdict(why, {}), why)

    def test_not_news_gets_one_more_try(self):
        st = {}
        why = "not news: draft not grounded in the article (only 30% of its words come from it) - likely made up"
        self.assertEqual("", collect.refusal_verdict(why, st))
        self.assertEqual("notext", collect.refusal_verdict(why, st))

    def test_model_failures_are_always_tried_again(self):
        st = {}
        for _ in range(5):
            self.assertEqual("", collect.refusal_verdict("all free models failed: no usable answer from the models", st))
            self.assertEqual("", collect.refusal_verdict("bad draft: 'scenes'", st))
        self.assertFalse(self.blocked(st))

    def test_every_refusal_of_file_story_is_known(self):
        # a new refusal added to file_story must be sorted here too (final / one more try / model failure)
        src = (ROOT / "research_free" / "collect.py").read_text(encoding="utf-8")
        body = src[src.index("def file_story("):src.index("\ndef ", src.index("def file_story(") + 10)]
        fixed = [m for m in re.findall(r'return None, f?"([^"{:]+)', body)]
        known = [k for k, _ in collect.REFUSED_FINAL + collect.REFUSED_ONCE_MORE] + ["all free models failed", "bad draft"]
        for r in fixed:
            self.assertTrue(any(r.startswith(k.rstrip(":")) or k.startswith(r) for k in known), r)


class PriorityFromInsights(unittest.TestCase):
    """owner 31 Oct: the writing order follows our own Instagram insights (193 posts): power cut > weather, crime > accident > jobs
    > notices, roads, prices > temple, civic > school / college. Before, prices were 9 and crime / accidents 4 - crime (most shared)
    waited behind every egg-price story"""
    def s(self, t):
        return collect.interest({"title": t, "text": ""})

    def test_order(self):
        cut, rain = self.s("காளப்பநாயக்கன்பட்டியில் நாளை மின் தடை"), self.s("நாமக்கல் மாவட்டத்தில் 4 நாள்களுக்கு கனமழை வாய்ப்பு")
        crime, acc = self.s("எருமப்பட்டியில் தொடர் கைவரிசை: 4 வாலிபர்கள் கைது"), self.s("தனியார் பேருந்து மோதி தொழிலாளி உயிரிழப்பு")
        jobs, price = self.s("தனியார் வேலைவாய்ப்பு முகாம்"), self.s("முட்டை விலை ரூ.5.70 ஆக நீடிப்பு")
        temple, school = self.s("அரப்பளீஸ்வரர் கோவில் திருவிழா"), self.s("அரசு பள்ளியில் ஆண்டு விழா")
        # owner 2 Nov (insights, 234 reels): crime is the most watched and shared after power cuts; prices / temple / school last
        self.assertTrue(cut >= crime > rain > acc > jobs > price and jobs > temple and jobs > school, (cut, rain, crime, acc, jobs, price, temple, school))

    def test_exam_and_election_are_not_temple_news(self):      # 'தேர்' (temple car) is inside தேர்வு / தேர்தல்
        self.assertNotIn("தேர்", [k for score, keys in collect.INTEREST for k in keys])


class LocationTags(unittest.TestCase):
    """31 Oct: every location tag was refused ('Param location_id is not a valid location page ID') - 30 of 30 posts on 30-31 Oct, both
    accounts, 10 different ids: config.json held old Instagram explore ids, the API wants the Facebook Page id of the place. Only ids the
    ig-probe check found valid are used; none until then (no more refused calls)."""
    ROW = {"headline_ta": "ராசிபுரம் அருகே சாலை விபத்து", "headline_en": "", "location": ""}

    def with_ok(self, ids):
        real = post.verified_locations
        post.verified_locations = lambda: set(ids)
        return real

    def test_no_location_until_an_id_is_verified(self):
        real = self.with_ok(set())
        try:
            self.assertEqual("", post.pick_location(self.ROW, {}))
        finally:
            post.verified_locations = real

    def test_verified_id_is_used_and_town_wins_over_district(self):
        real = self.with_ok({post.CONFIG["locations"]["rasipuram"], post.CONFIG["locations"]["namakkal"]})
        try:
            self.assertEqual(post.CONFIG["locations"]["rasipuram"], post.pick_location(self.ROW, {}))
        finally:
            post.verified_locations = real

    def test_refused_id_is_never_tried(self):
        real = self.with_ok({post.CONFIG["locations"]["namakkal"]})      # Rasipuram's id refused -> the district tag, never the bad id
        try:
            self.assertEqual(post.CONFIG["locations"]["namakkal"], post.pick_location(self.ROW, {}))
        finally:
            post.verified_locations = real



class SameEventNeverTwice(unittest.TestCase):
    """31 Oct: the same event from two outlets was posted twice - Coimbatore RN-96 = RN-95 (prisoner Raghavan's escape, written in one round),
    RN-39 = RN-76 (courts moved to Tatabad), RN-17 = RN-54 (child-sale verdict), Namakkal RN-184 = RN-215 (Pavithram worker's shirt fire).
    Word overlap alone cannot tell one event from one KIND of story (two temple poojas share as many rare words), so an incident is the same
    event when both reports name the same person or the same distinctive number"""
    A = ("கோவை மத்திய சிறை நுழைவுவாயிலில் வழிப்பறி வழக்கு கைதி ஒருவர் போலீசாரின் பிடியில் இருந்து தப்பியோடியுள்ளார். அன்னூர் போலீசார் "
         "வழிப்பறி வழக்கில் ராகவன் என்பவரைக் கைது செய்திருந்தனர். நீதிமன்றக் காவலில் சிறையில் அடைக்க நீதிபதி உத்தரவிட்டார்.")
    B = ("கோவை அன்னூர் போலீஸ் நிலைய வழக்கில் கைது செய்யப்பட்ட ராகவன் (25), சிறை வாசலில் இருந்து தப்பி ஓடியுள்ளார். "
         "கர்நாடக போலீசார் அழைத்து வந்தனர். தனிப்படை அமைத்து தேடி வருகின்றனர்.")
    OTHER = ["பீளமேட்டில் பைக் திருட்டு வழக்கில் 4 பேர் கைது செய்யப்பட்டனர்", "சிங்காநல்லூரில் தெருநாய் கடித்து சிறுவன் காயமடைந்தான்",
             "உக்கடம் பேருந்து நிலையத்தில் புதிய நிழற்குடை திறக்கப்பட்டது", "மருதமலை கோவிலில் கந்தசஷ்டி விழா தொடங்கியது"] * 3

    def df(self, *texts):
        return fr.event_df(list(texts) + self.OTHER)

    def test_same_escape_from_two_outlets(self):
        self.assertTrue(fr.same_event(self.A, self.B, self.df(self.A, self.B)))

    def test_same_verdict_by_its_year(self):
        a = "2015ஆம் ஆண்டு ஒரு வயதுக் குழந்தையை விற்ற வழக்கில் தந்தை உட்பட 6 பேருக்கு தலா 10 ஆண்டுகள் சிறை தண்டனை விதித்து நீதிமன்றம் தீர்ப்பளித்தது."
        b = "குழந்தையை ரூ.2.25 லட்சத்துக்கு விற்ற கணவன் உட்பட 6 பேருக்கு 10 ஆண்டு சிறை தண்டனை. இந்த வழக்கு 2015ஆம் ஆண்டு பதிவு செய்யப்பட்டது."
        self.assertTrue(fr.same_event(a, b, self.df(a, b)))

    def test_two_poojas_are_not_one_event(self):      # no incident: never matched by name / number
        a = "உக்கடம் ஜலகண்டேஸ்வரர் சித்தர் பீடத்தில் வாராஹி அம்மனுக்கு சிறப்பு அபிஷேகம், பூஜைகள், அலங்காரம் நடைபெற்றது. ஏராளமான பக்தர்கள் வழிபட்டனர்."
        b = "கணபதி சூலக்கல் மாரியம்மன் கோவிலில் சிறப்பு அபிஷேகம், பூஜைகள், அலங்காரம் நடைபெற்றது. ஏராளமான பக்தர்கள் வழிபட்டனர்."
        self.assertFalse(fr.same_incident(a, b, self.df(a, b)))

    def test_role_words_and_round_amounts_are_no_identity(self):
        self.assertEqual(set(), fr._names("இளைஞர் (25) கைது. பெண் (40) காயம். 32 வயதுடைய தொழிலாளி"))
        self.assertIn("ராகவன", fr._names(self.B))
        self.assertEqual({"2015", "2.25"}, fr._numbers("2015ஆம் ஆண்டு, ரூ.2.25 லட்சம், 1,000 போலீசார், ரூ.500"))

    def test_different_arrests_stay_different(self):
        a = "பீளமேட்டில் பைக் திருடிய வழக்கில் கார்த்திக் (24) என்பவர் கைது செய்யப்பட்டார்."
        b = "சூலூரில் நகை பறித்த வழக்கில் சுரேஷ் (31) என்பவர் கைது செய்யப்பட்டார்."
        self.assertFalse(fr.same_event(a, b, self.df(a, b)))

    def test_writer_refuses_the_same_event_filed_earlier_this_round(self):
        today = datetime.datetime.now(IST).strftime("%d %b %Y, %H:%M")
        recent = [{"story_id": "a story filed this round", "headline_ta": "கோவை மத்திய சிறை வாசலில் கைதி தப்பியோட்டம்", "researched": today,
                   "source": "https://a", "reel_script": self.A}] + [{"story_id": f"RN-{i}", "researched": today, "reel_script": t, "source": f"https://o{i}"}
                                                                     for i, t in enumerate(self.OTHER)]
        art = {"url": "https://b", "title": "கைதி தப்பியோட்டம்!", "published": TODAY.isoformat()}
        self.assertTrue(collect.is_dup(art, {"tamil_headline": "அன்னூர் சிறை வாசலில் கைதி ராகவன் தப்பி ஓட்டம்", "reel_script": self.B}, recent))
        self.assertFalse(collect.is_dup(art, {"tamil_headline": "உக்கடத்தில் புதிய சாலை", "reel_script": "உக்கடத்தில் புதிய சாலை அமைக்கும் பணி தொடங்கியது."}, recent))

    def test_posted_script_is_not_hidden_by_the_media_file(self):      # 75 of 113 Namakkal scripts were missed by the same-event check
        old_cache, old_scripts = post.CACHE, post._SCRIPTS
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "RN-999.json").write_text(json.dumps({"reel": "x"}), encoding="utf-8")
            (Path(d) / "RN-999_namakkal_text.json").write_text(json.dumps({"reel_script": "எருமப்பட்டியில் தீ விபத்து."}), encoding="utf-8")
            post.CACHE, post._SCRIPTS = Path(d), None
            try:
                self.assertEqual("எருமப்பட்டியில் தீ விபத்து.", post.script_of({"story_id": "RN-999"}))
                self.assertEqual("எருமப்பட்டியில் தீ விபத்து.", collect._filed_script({"story_id": "RN-999"}))
            finally:
                post.CACHE, post._SCRIPTS = old_cache, old_scripts


class RepeatsWithinTwoDays(unittest.TestCase):
    """owner 31 Oct: RN-115 repeated RN-86 (collector wall, 24 h 8 min later); a fight told by two outlets is one incident"""

    def test_two_day_window(self):
        src = (Path(__file__).resolve().parents[1] / "research_free" / "collect.py").read_text(encoding="utf-8")
        self.assertIn("abs((today - od).days) <= 2)", src)

    def test_fight_is_an_incident(self):
        self.assertIn("fight", fr._incidents("பேருந்து ஓட்டுநர்கள் நடுரோட்டில் அடிதடி"))


class CollapseIsAnIncident(unittest.TestCase):
    """owner 31 Oct: Namakkal RN-86 = RN-115, one wall collapse told by Dinamani and Dinamalar a day apart"""

    def test_collapse(self):
        self.assertIn("collapse", fr._incidents("நாமக்கல் கலெக்டர் குடியிருப்பின் சுற்றுச்சுவர் கனமழையால் இடிந்து விழுந்தது"))


class HeadlineOnlyPageIsNotNews(unittest.TestCase):
    """owner 31 Oct (Coimbatore RN-102): a Thanthi TV 'breaking' page with only its headline, a video and hashtags was written as a
    story - the 'Also Read' cards (other stories' headlines) were taken as its text"""

    THANTHI = ('<html><head><title>கோவை சிறை தப்பியோட்டம்: மீண்டும் கைதி தப்பியதால் எஸ்பி அதிரடி நடவடிக்கை.</title></head><body>'
               '<h1 class="header-card__Headline">Kovai Prison Escape| மீண்டும் ஒரு கைதி தப்பியோட்டம்.. எஸ்பி எடுத்த அதிரடி முடிவு</h1>'
               '<h2 class="header-card__SubHeadline"> மீண்டும் ஒரு கைதி தப்பியோட்டம்.. எஸ்பி எடுத்த அதிரடி முடிவு</h2>'
               '<amp-youtube data-videoid="QTFvezMm97g"></amp-youtube><div class="text"><p>#kovaiprisonescape #prisonescapeissue  </p></div>'
               '<h2 class="related-stories__Heading">Also Read</h2><div><a href="https://www.thanthitv.com/news/breaking/x">'
               '<h1 class="related-story-card__Headline">Vellore Girls Missing | வேலூரில் காணாமல் போன 2 மாணவிகளும் சென்னையில் மீட்பு</h1></a>'
               '<a href="https://www.thanthitv.com/news/breaking/y"><h1>Krishnagiri | Crime | ரத்த வெள்ளத்தில் சடலமாக கிடந்த மூதாட்டி.. நள்ளிரவில் கொடூர சம்பவம்</h1></a>'
               '<a href="https://www.thanthitv.com/news/breaking/z"><h1>Breaking | Thoothukudi | Jail | தேனியில் கைதிகள் தப்பியோடிய சம்பவம் | திடீரென மூடப்பட்ட பழமையான சிறை</h1></a>'
               '</div></body></html>')
    ARTICLE = ('<html><head><title>சிறை கதவருகே போலீசாரை ஏமாற்றி தப்பிய கைதி</title></head><body><h1>சிறை கதவருகே போலீசாரை ஏமாற்றி தப்பிய கைதி</h1>'
               '<p>கோவை மாவட்டம் அன்னூர் காவல் எல்லைக்குட்பட்ட பகுதியில் நடைபெற்ற வழிப்பறி வழக்கு தொடர்பாக ராகவன் என்பவரை அன்னூர் போலீசார் கைது செய்தனர்.</p>'
               '<p>சிறையின் நுழைவுவாயிலை அடைந்ததும், காவல்துறையினரின் கவனத்தைத் திசைதிருப்பி ராகவன் மின்னல் வேகத்தில் தப்பியோடினார். '
               '<a href="/tags/chennai">சென்னை</a> புழல் சிறையிலிருந்து கடந்த வாரம் இரு கைதிகள் தப்பி ஓடினார்கள்.</p></body></html>')

    def _art(self, page, url):
        class R:
            text = page
        old = allnews._get
        allnews._get = lambda u, timeout=40, headers=None: R()
        try:
            return allnews.article_any(url)
        finally:
            allnews._get = old

    def test_breaking_stub_has_no_text(self):
        art = self._art(self.THANTHI, "https://www.thanthitv.com/amp/story/news/breaking/another-prisoner-escapes-sp-takes-swift-action")
        self.assertLess(len(collect.body_words(art)), collect.HEADLINE_ONLY_MIN)

    def test_real_article_keeps_its_text(self):
        art = self._art(self.ARTICLE, "https://tamil.indianexpress.com/tamilnadu/x-12770329")
        self.assertGreater(len(collect.body_words(art)), 25)
        self.assertIn("ராகவன்", art["text"])


class SamePrisonEscapeAndEmptyFollowUps(unittest.TestCase):
    """owner 31 Oct (Coimbatore RN-102 / RN-103 = RN-95): the follow-ups of one escape named no prisoner"""

    A = ("கோவை மத்திய சிறை வாசலில் போலீசாரை ஏமாற்றி கைதி தப்பியோட்டம். அன்னூர் போலீசார் வழிப்பறி வழக்கில் ராகவன் என்பவரைக் கைது செய்திருந்தனர்.")
    B = "கோவை சிறையில் மீண்டும் ஒரு கைதி தப்பியோடியுள்ளார். இதையடுத்து கோவை மாவட்ட எஸ்பி அதிரடி நடவடிக்கை எடுத்துள்ளார்."
    C = "கோவை மத்தியச் சிறையில் இருந்து ஒரு கைதி தப்பிச் சென்றுள்ளார். புழல், தேனி சிறைகளைத் தொடர்ந்து இந்தச் சம்பவம் நடந்துள்ளது."
    D = "சேலம் மத்திய சிறையில் இருந்து கைதி தப்பியோட்டம். போலீசார் தேடுதல்."

    def test_same_town_prison_escape(self):
        df = fr.event_df([self.A, self.B, self.C, self.D])
        self.assertTrue(fr.same_event(self.A, self.B, df))
        self.assertTrue(fr.same_event(self.A, self.C, df))
        self.assertFalse(fr.same_event(self.A, self.D, df))

    def test_details_not_yet_known_is_no_news(self):
        s = ("கோவை சிறையில் மீண்டும் ஒரு கைதி தப்பியோடியுள்ளார். இதையடுத்து கோவை மாவட்ட எஸ்பி அதிரடி நடவடிக்கை எடுத்துள்ளார். "
             "தப்பியோடிய கைதி குறித்த முழு விவரங்கள் இன்னும் தெரியவரவில்லை. சிறைப் பாதுகாப்பு குறித்த மேலும் தகவல்கள் வெளியானதும் தெரிவிக்கப்படும்.")
        self.assertTrue(fr.no_news("கோவை சிறையில் மீண்டும் கைதி தப்பியோட்டம்", s))


class OwnerHashtagRule(unittest.TestCase):
    """owner 6 Dec: every Instagram caption ends with 5 tags - district EN + Tamil, district news, #TamilNadu, topic"""

    def test_five_owner_tags(self):
        row = {"headline_ta": "திருச்சியில் லாரி மோதி இருவர் பலி", "headline_en": "Lorry accident in Trichy", "location": "",
               "caption": "திருச்சியில் லாரி மோதி இருவர் பலி\n\n📍 திருச்சி | 4 டிசம்பர் 2026\n\n#Trichy360 #Accident"}
        with mock.patch.dict(post.CONFIG["reach"], {"hashtag_rule": "district_tamil_local"}):      # owner 13 Dec: off in the config now
            last = [l for l in post.final_caption(row).strip().split("\n") if l.startswith("#")][-1].split()
        hs = post.CONFIG["reach"]["hashtag_set"]
        self.assertEqual(last, [hs["en"], hs["ta"], hs["news"], hs["extra"], "#TamilNews"])


_LEGACY_PATCHES = []


def setUpModule():
    # owner 4 Dec: these checks test the older Facebook / YouTube hashtag sets; the 5-tag rule is tested in OwnerHashtagRule
    import facebook
    import yt_hashtags
    _LEGACY_PATCHES[:] = [mock.patch.object(facebook, "_owner_tags", return_value=None),
                          mock.patch.object(yt_hashtags, "owner_tags", return_value=None)]
    for p in _LEGACY_PATCHES:
        p.start()


def tearDownModule():
    for p in _LEGACY_PATCHES:
        p.stop()
