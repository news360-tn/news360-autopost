"""owner 2 Jan 2027: the 4 PM mail names the news a rule held, each with the rule in Tamil, and once a month what only the owner can look at (Account Status)"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "poster"), str(ROOT / "research_free")]
import evening  # noqa: E402
import rulegate  # noqa: E402

UNTIL = datetime(2027, 1, 3, 10, 30, tzinfo=timezone.utc)
SINCE = UNTIL - timedelta(days=1)


def news(t, u, **k):
    return dict({"t": t, "u": u, "topic": "crime", "care": "", "score": 1.0, "no": 1, "s": "Dinamalar", "files": [], "video": False, "caption": t}, **k)


def day(monkeypatch, held):
    monkeypatch.setattr(evening.pr, "raw", lambda repo, path: json.dumps(held) if path.endswith("rule_held.json") else "")
    d = dict(posted=[dict(at="2027-01-03T05:00:00+00:00", headline="போட்ட செய்தி", link="https://instagram.test/p/1", source="https://x.test/posted")],
             waiting=[news("நகரில் பெண் கொலை", "https://x.test/2")], left=[news("நகரில் என்.ஐ.ஏ. சோதனை", "https://x.test/3"), news("நகரில் பைக் திருட்டு", "https://x.test/4", no=2)], ready=[])
    return evening.with_rules(d, "karur360-autopost", "karur", SINCE, UNTIL)


def test_a_held_news_has_its_own_place_with_the_rule(monkeypatch):
    when = {"day": "2027-01-03", "at": "09:00", "page": "karur"}
    d = day(monkeypatch, {"RN-1": dict(when, rule="cruel", source="https://x.test/2"), "RN-2": dict(when, rule="named", source="https://x.test/posted"),
                          "RN-3": dict(when, rule="child", source="https://x.test/9"), "RN-4": dict(when, rule="cruel", source="https://x.test/8", day="2026-12-20")})
    assert [v["u"][-1] for v in d["held"]] == ["2", "3", "9"]      # held, a forbidden subject found in the list, held without a title; the rewritten one is posted, the old one is over
    assert not d["waiting"] and [v["u"][-1] for v in d["left"]] == ["4"] and d["left"][0]["no"] == 1
    subject, text, html = evening.email("karur", d, UNTIL)
    for name in ("cruel", "sovereignty", "child"):
        assert rulegate.RULES[name][0] in text and rulegate.RULES[name][0] in html
    assert "நீங்களும் போட வேண்டாம்" in d["held"][1]["ta"] and "நீக்கி எழுதினால்" in d["held"][0]["ta"] and "Account Status" not in text


def test_once_a_month_the_owner_looks_at_account_status(monkeypatch):
    d = day(monkeypatch, {})
    first = datetime(2027, 2, 1, 10, 30, tzinfo=timezone.utc)
    _, text, html = evening.email("karur", d, first)
    assert "Account Status" in text and "Account Status" in html and "AI-generated" in text


def test_a_file_that_cannot_be_read_changes_nothing(monkeypatch):
    monkeypatch.setattr(evening.pr, "raw", lambda repo, path: None)
    d = evening.with_rules(dict(posted=[], waiting=[], left=[news("நகரில் பைக் திருட்டு", "https://x.test/4")], ready=[]), "karur360-autopost", "karur", SINCE, UNTIL)
    assert d["held"] == [] and len(d["left"]) == 1
