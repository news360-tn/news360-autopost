"""owner 31 Dec, evening: the 4 PM mail - what went out, and what did not, in the order of priority with its kind of news and its link"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "poster"), str(ROOT / "research_free")]
import evening as M      # noqa: E402

NOW = datetime(2026, 12, 31, 16, 0, tzinfo=M.IST)
HEADS = ["சேலத்தில் லாரி மோதி வாலிபர் பலி", "ஓமலூரில் தக்காளி விலை உயர்வு", "ஆத்தூர் அரசு பள்ளிக்கு புதிய கட்டிடம்", "மேட்டூர் அணை நீர்மட்டம் சரிவு", "சங்ககிரியில் ரயில் நிறுத்தம் கோரி மனு"]


@pytest.fixture
def day(monkeypatch):
    def make(posted_today, written, made=()):
        links = [f"https://www.dinamalar.com/n/{i}" for i in range(len(HEADS))]
        posted = [{"page": "salem", "story": f"RN-{i}", "at": (NOW - timedelta(hours=1, minutes=i)).isoformat(), "headline": f"பதிவு எண் {i} {'அஆஇஈஉஊஎஏ'[i % 8] * 6}", "link": "https://ig/x"} for i in range(posted_today)]
        monkeypatch.setattr(M.pr, "posted_records", lambda *a: (posted, []))
        monkeypatch.setattr(M, "_json", lambda *a: {str(i): {"t": h, "u": links[i], "s": "தினமலர்", "at": (NOW - timedelta(hours=5)).isoformat()} for i, h in enumerate(HEADS)})
        monkeypatch.setattr(M, "filed_rows", lambda *a: [(links[i], HEADS[i]) for i in written])
        monkeypatch.setattr(M, "same", lambda a, b: a == b)
        monkeypatch.setattr(M, "score", lambda t, data=None: float(HEADS.index(t)))
        monkeypatch.setattr(M, "made_not_posted", lambda *a: [dict(t=HEADS[i], u=links[i], files=[f"https://res.cloudinary.com/x/video/upload/v1798700000/RN-{i}.mp4"], video=True, caption=f"{HEADS[i]}\n\nமுழு செய்தி") for i in made])
        return M.day_of("salem360-autopost", "salem", NOW - timedelta(days=1), NOW)
    return make


def test_not_posted_news_come_best_first_with_kind_and_link(day):
    d = day(3, [])
    assert [v["t"] for v in d["left"]] == HEADS[::-1] and [v["no"] for v in d["left"]] == [1, 2, 3, 4, 5]
    subject, text, html = M.email("salem", d, NOW)
    assert "3 posted, 5 not posted" in subject and "[விபத்து]" in text and all(v["u"] in text and v["u"] in html for v in d["left"])


def test_only_as_many_written_news_wait_as_the_day_has_places(day):
    d = day(13, [0, 1, 2, 3])      # 2 of the 15 places are free: the best two written news go out by themselves
    assert [v["t"] for v in d["waiting"]] == [HEADS[3], HEADS[2]]
    assert [v["t"] for v in d["left"]] == [HEADS[4], HEADS[1], HEADS[0]]
    assert not day(15, [0, 1])["waiting"] and len(day(15, [0, 1])["left"]) == 5


def test_an_accident_told_in_english_is_an_accident():
    assert M.topic("Salem Accident பக்தர்களுக்கு நேர்ந்த பரிதாபம்") == "accident"


def test_a_finished_video_over_the_limit_comes_ready_to_post(day):
    d = day(15, [0, 1], made=[1, 0])      # the day is full: both videos stay
    assert [v["t"] for v in d["ready"]] == [HEADS[1], HEADS[0]] and [v["t"] for v in d["left"]] == [HEADS[4], HEADS[3], HEADS[2]]      # best first, never twice
    subject, text, html = M.email("salem", d, NOW)
    assert "2 ready to download" in subject
    for v in d["ready"]:
        assert v["files"][0] in text and v["files"][0] in html and v["caption"] in text and "LINK" in M.first_comment(v) and "Ref: " in M.first_comment(v)


def test_a_finished_video_that_goes_out_by_itself_is_not_offered(day):
    assert not day(13, [0, 1], made=[1, 0])["ready"]      # two places are free: the poster takes them
    assert not day(15, [])["ready"] and "ready" not in M.email("salem", day(15, []), NOW)[0]


def test_finished_files_are_found_and_the_posted_ones_left_out(monkeypatch):
    made = int((NOW - timedelta(hours=3)).timestamp())
    files = {f"RN-{n}": {"reel": f"https://res.cloudinary.com/x/video/upload/v{made - 86400 * (n == 4) * 3}/{n}.mp4", "caption": f"🔥 செய்தி {n}\nவிவரம்"} for n in (1, 2, 3, 4)}
    files["RN-3"] = {"carousel": [f"https://pub.r2.dev/a/{NOW:%Y%m%d}/3_{k}.jpg" for k in (1, 2)], "caption": "செய்தி 3"}
    monkeypatch.setattr(M.pr, "api", lambda path, **k: {"tree": [{"path": x + ".json"} for x in files] + [{"path": "RN-9_rasipuram.json"}, {"path": "RN-2_text.json"}]}
                        if "prebuilt" in path else {"tree": [{"path": "20261231-090000-salem-RN-2.json"}]})
    monkeypatch.setattr(M, "_json", lambda repo, path, empty: files[path.split("/")[-1][:-5]])
    monkeypatch.setattr(M, "_alive", lambda u: True)
    got = M.made_not_posted("salem360-autopost", "salem", NOW - timedelta(days=1), NOW, [("https://a/1", "செய்தி 1")])
    assert [(v["t"], len(v["files"]), v["video"]) for v in got] == [("செய்தி 3", 2, False), ("செய்தி 1", 1, True)]      # RN-2 is posted, RN-4 is days old


def test_the_mail_stays_small_enough_for_gmail(day):
    d = day(0, [])
    d["left"] = [dict(d["left"][0], no=i, t="சேலத்தில் நீளமான தலைப்பு கொண்ட செய்தி " * 3, u="https://www.dinamani.com/" + "x" * 120) for i in range(1, 74)]
    assert len(M.email("salem", d, NOW)[2].encode()) < 100_000      # Gmail cuts a longer mail


def test_a_paper_is_named_in_tamil():
    assert M.paper("dinamalar.com") == "தினமலர்" and M.paper("மாலைமலர் + தினமணி") == "மாலைமலர் + தினமணி" and M.paper("") == ""
