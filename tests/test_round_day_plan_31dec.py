"""owner 31 Dec: a whole Namakkal round (research_free/collect.py main) with the day plan of research_free/dayplan.py: the count of the hour, at most two crime
news a round and four a day, the rest of the crime news stays in the queue. Nothing is read from the net, written by a model or sent."""
import concurrent.futures as cf
import datetime as dt
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in ("poster", "research_free", "reel"):
    sys.path.insert(0, str(ROOT / p))
import collect as C  # noqa: E402
import post  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
CRIME = ["நாமக்கல்லில் வீட்டில் நகை திருட்டு", "பரமத்தியில் கஞ்சா விற்ற வாலிபர் கைது", "மோகனூரில் செல்போன் பறிப்பு: இருவர் கைது", "சேந்தமங்கலத்தில் மோசடி: பெண் கைது",
         "எருமப்பட்டியில் ஆடு திருட்டு: ஒருவர் கைது"]
CALM = ["நாமக்கல் பள்ளியில் அறிவியல் கண்காட்சி", "பரமத்தியில் சாலை பணி தொடக்கம்", "மோகனூரில் மருத்துவ முகாம்", "சேந்தமங்கலத்தில் புதிய நூலகம்", "எருமப்பட்டியில் குடிநீர் குழாய் சீரமைப்பு",
        "கொல்லிமலையில் மிளகு அறுவடை", "திருச்செங்கோட்டில் கோவில் விழா", "குமாரபாளையத்தில் விசைத்தறி கூட்டம்", "பள்ளிபாளையத்தில் பூங்கா திறப்பு", "ராசிபுரத்தில் பட்டு ஏலம்"]


class Now(dt.datetime):
    hour_ = 4

    @classmethod
    def now(cls, tz=None):
        t = cls(2027, 1, 5, cls.hour_, 20, tzinfo=IST)
        return t.astimezone(tz) if tz else t.replace(tzinfo=None)


class Pool:
    def __init__(self, **k):
        pass

    def submit(self, f, n, area):
        x = cf.Future()
        x.set_result({"art": {"title": n["title"], "url": n["url"], "text": n["title"]}, "res": ({"tamil_headline": n["title"]}, "m", [], 1), "scenes": None, "area": area})
        return x

    def shutdown(self, **k):
        pass


@pytest.fixture
def a_round(monkeypatch, tmp_path):
    monkeypatch.setenv("NEWS_POSTER", "1")
    monkeypatch.setitem(post.CONFIG["posting"], "gap_for_all", True)
    monkeypatch.setattr(C, "DRY", True)
    monkeypatch.setattr(C, "MODE", "both")
    monkeypatch.setattr(C, "PICK_ONLY", False)
    monkeypatch.setattr(C, "BRIDGE_URL", "")
    monkeypatch.setattr(C, "DEADLINE", C.time.time() + 3000)
    monkeypatch.setattr(C, "DAILY_CAP", 21)
    monkeypatch.setattr(C, "ARCHIVE", tmp_path)
    monkeypatch.setattr(C, "HERE", tmp_path)
    monkeypatch.setattr(C, "PRIORITY_ONLY", [False])
    monkeypatch.setattr(C.datetime, "datetime", Now)
    monkeypatch.setattr(cf, "ThreadPoolExecutor", Pool)
    saved = {}
    monkeypatch.setattr(C, "load_state", lambda: {})
    monkeypatch.setattr(C, "save_state", lambda s: None)
    monkeypatch.setattr(C, "load_queue", lambda: [])
    monkeypatch.setattr(C, "save_queue", lambda w: saved.update(queue=[x["title"] for x in w]) or len(w))
    monkeypatch.setattr(C, "mark_run", lambda k: None)
    monkeypatch.setattr(C, "file_story", lambda art, res, *a, **k: ({"tamil_headline": art["title"], "slides_spec": {}, "importance": "Medium"}, ""))
    monkeypatch.setattr(C.allnews, "local_ok", lambda *a: True)
    monkeypatch.setattr(C, "fresh", lambda *a: True)
    import daylist
    monkeypatch.setattr(daylist, "add", lambda *a, **k: None)
    import willpost
    monkeypatch.setattr(willpost, "refused", lambda *a, **k: "")      # the made-up news have no link and no text

    def go(hour, written=()):
        Now.hour_ = hour
        news = [{"key": f"k{i}", "url": f"https://x.in/{i}", "title": t, "source": "தினமலர்", "published": "2027-01-05T03:00:00+05:30", "via": "dinamalar-list", "query": "", "snippet": "",
                 "outlets": ["தினமலர்"], "alts": [], "mentions": 1, "area": "N", "verified": True} for i, t in enumerate(CRIME + CALM)]
        monkeypatch.setattr(C.allnews, "collect", lambda log: news)

        def today():
            C.TODAY[0], C.FILED_TODAY[:], C.TODAY_TOPICS[:] = len(written), list(written), list(written)
            return []
        monkeypatch.setattr(C, "pending_ids", today)
        C.main()
        import json
        return [s["tamil_headline"] for s in json.loads((tmp_path / "results" / "collect.json").read_text(encoding="utf-8"))["stories"]], saved.get("queue", [])
    return go


def test_the_morning_round_leaves_places_for_the_evening(a_round):
    out, queue = a_round(4)
    assert len(out) == 7 and len(queue) == 8      # 6 places until 08:00 and one more, the others wait; before: all fifteen


def test_no_kind_of_news_has_a_fixed_number_of_places(a_round):
    """owner 2 Jan 2027: no limit for crime news and no share for other news, the order of the score decides"""
    assert sum(t in CRIME for t in a_round(4)[0]) == 5
    out, _ = a_round(12, CRIME[:4] + ["அ", "ஆ"])
    assert len(out) == 6 and sum(t in CRIME for t in out) == 5


def test_a_full_day_writes_nothing_more(a_round):
    out, _ = a_round(4, ["அ"] * 9)
    assert out == []
