"""27 Dec (RN-1525): one Rasipuram news whose fact-check could not be corrected switched Rasipuram 360 off for the whole day. Now only that news
waits; an Instagram / account failure still stops the page for the day (20 Dec rule)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "poster"))
import post  # noqa: E402

RASI = {"story_id": "RN-1", "row": 5, "headline_ta": "ராசிபுரத்தில் சட்டவிரோத நிலத்தடி நீர் விற்பனை", "post_to": "Rasipuram 360 (collab: Namakkal 360)"}
OTHER = dict(RASI, story_id="RN-2", row=6, headline_ta="ராசிபுரத்தில் புதிய பேருந்து நிலையம் திறப்பு")


@pytest.fixture
def env(monkeypatch, tmp_path):
    for k, v in {"POSTED_DIR": tmp_path / "posted", "CACHE": tmp_path / "cache", "LIMIT": {}, "PAGE": "rasipuram"}.items():
        monkeypatch.setattr(post, k, v)
    monkeypatch.setitem(post.CONFIG, "collab_with", "namakkal360.official")
    monkeypatch.setattr(post.time, "sleep", lambda s: None)
    calls = {"pause": [], "bridge": []}
    monkeypatch.setattr(post, "ig_pause", lambda *a, **k: calls["pause"].append(a))
    monkeypatch.setattr(post, "bridge_post", lambda *a, **k: calls["bridge"].append(a) or {"ok": True})
    return calls


@pytest.mark.parametrize("why", ["Fact check: could not correct fact-check: Headline adds a word", "Reel check failed: no voice", "Build failed: x"])
def test_one_bad_news_never_stops_the_page(env, why):
    post.report_failure(RASI, "reel", why)
    assert not post._solo_off_file().exists() and not post.LIMIT.get("rasipuram") and not env["pause"]
    assert post.pages_of(OTHER) == ["rasipuram"]
    assert post.retry_waits("RN-1") and not post.retry_waits("RN-2")      # only this news waits


def test_bad_news_is_held_after_its_tries_and_never_lost(env):
    for _ in range(len(post.RETRY_PLAN_MIN) + 1):
        post.report_failure(RASI, "reel", "Fact check: could not correct x")
    assert len(env["bridge"]) == 3 and all(c[1]["row"] == 5 for c in env["bridge"])      # the sheet's Hold, as on Namakkal 360
    assert post.pages_of(OTHER) == ["rasipuram"]


def test_instagram_failure_still_stops_the_page_for_the_day(env):
    post.report_failure(RASI, "reel", "Invalid OAuth access token")
    assert post.rasipuram_solo_off() and post.pages_of(OTHER) == ["namakkal"] and not env["bridge"]


def test_a_stop_saved_by_the_old_rule_is_ignored(env):
    day = datetime.now(timezone.utc).astimezone(post.IST).strftime("%Y-%m-%d")
    post._solo_off_file().write_text(json.dumps({"day": day, "why": "Fact check: could not correct x"}), encoding="utf-8")
    assert post.rasipuram_solo_off() == ""
    post._solo_off_file().write_text(json.dumps({"day": day, "why": "Invalid OAuth access token"}), encoding="utf-8")
    assert post.rasipuram_solo_off()
