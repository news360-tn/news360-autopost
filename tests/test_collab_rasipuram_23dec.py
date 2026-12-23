"""owner 23 Dec: Rasipuram-area news is posted only by Rasipuram 360 with Namakkal 360 invited as collaborator (accepted by the job);
Namakkal 360 posts its own copy only when that cannot work."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "poster"))
sys.path.insert(0, str(ROOT / "research_free"))
import collab  # noqa: E402
import post    # noqa: E402

RASI = {"story_id": "RN-1", "row": 5, "headline_ta": "ராசிபுரத்தில் சட்டவிரோத நிலத்தடி நீர் விற்பனை",
        "post_to": "Rasipuram 360 (collab: Namakkal 360)"}
NEAR = {"story_id": "RN-3", "row": 6, "headline_ta": "வெண்ணந்தூர் அருகே விபத்து", "post_to": "Namakkal 360"}
WIDE = {"story_id": "RN-4", "row": 7, "headline_ta": "ராசிபுரத்தில் ஆட்சியர் அறிவிப்பு", "post_to": "Namakkal 360 (collab: Rasipuram 360)"}


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setattr(post, "POSTED_DIR", tmp_path / "posted")
    monkeypatch.setattr(post, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(post, "COLLAB_DIR", tmp_path / "collab_state")
    monkeypatch.setattr(post, "LIMIT", {})
    monkeypatch.setattr(post, "_PROBE", {})
    monkeypatch.setattr(post, "DRY", False)
    monkeypatch.setattr(post, "PREBUILD", False)
    monkeypatch.setattr(post, "MANUAL", False)
    monkeypatch.setitem(post.CONFIG, "collab_with", "namakkal360.official")
    monkeypatch.setattr(post.time, "sleep", lambda s: None)
    return monkeypatch


def fill_cap(n=8):
    post.POSTED_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    for i in range(n):
        (post.POSTED_DIR / f"{now:%Y%m%d-%H%M%S}-rasipuram-RN-7{i:02d}.json").write_text("{}", encoding="utf-8")


def run(env, row, refused=False, readable=True):
    """run_story with publishing faked: [pages posted]"""
    calls = []

    def page(r, pg):
        calls.append(pg)
        post.PAGE = pg
        env.setattr(post, "COLLAB", post.collab_page(r, pg))
        post.collab_sent(r["story_id"], "m-" + pg, not refused)
        return [("reel", "https://ig/" + pg)]
    env.setattr(post, "PAGE", post.PAGE)
    env.setattr(post, "run_story_page", page)
    env.setattr(post, "limit_reached", lambda p: False)
    env.setattr(post, "cap_wait", lambda r, p: "")
    env.setattr(post, "ig_duplicate", lambda r, p: "")
    if readable:
        env.setattr(collab, "invites", lambda *a, **k: {"data": []})
    else:
        env.setattr(collab, "invites", mock.Mock(side_effect=RuntimeError("no permission")))
    post.run_story(dict(row))
    return calls


def test_config_is_on():
    cfg = json.loads((ROOT / "poster" / "config.json").read_text(encoding="utf-8"))
    assert cfg["collab_with"] == "namakkal360.official"


@pytest.mark.parametrize("row", [RASI, NEAR])
def test_rasipuram_alone_invites_namakkal(env, row):
    assert post.pages_of(row) == ["rasipuram"]
    assert post.collab_page(row, "rasipuram") == "namakkal"
    assert post.collab_page(row, "namakkal") == ""
    env.setattr(post, "COLLAB", "namakkal")
    assert post.collab_user() == "namakkal360.official"


def test_flag_off_is_the_old_way(env):
    env.setitem(post.CONFIG, "collab_with", "")
    assert post.pages_of(RASI) == ["namakkal", "rasipuram"]
    assert post.pages_of(NEAR) == ["rasipuram", "namakkal"]
    assert post.collab_page(RASI, "rasipuram") == ""


def test_district_wide_is_never_a_collaboration(env):
    assert post.pages_of(WIDE) == ["namakkal"]
    assert post.collab_page(WIDE, "rasipuram") == ""
    assert post.pages_of({"headline_ta": "நாமக்கல்லில் முட்டை விலை உயர்வு", "post_to": "Namakkal 360"}) == ["namakkal"]


def test_over_the_cap_namakkal_posts_it(env):
    fill_cap()
    assert post.pages_of(RASI) == ["namakkal"]
    assert post.collab_page(RASI, "rasipuram") == ""
    assert post.pages_of(dict(RASI, category="மின் தடை")) == ["rasipuram"]      # a power cut is outside Rasipuram's maximum


def test_rasipuram_failed_or_paused_namakkal_posts_it(env):
    env.setattr(post, "PAGE", "rasipuram")
    assert post.rasipuram_solo_failed(RASI, "Invalid OAuth access token")
    assert post.pages_of(RASI) == ["namakkal"]
    post._solo_off_file().unlink()
    env.setattr(post, "LIMIT", {"rasipuram": True})
    assert post.pages_of(RASI) == ["namakkal"]


def test_namakkal_already_posted_it(env):
    assert post.pages_of(dict(NEAR, reel_link="நாமக்கல் 360: https://x")) == ["namakkal"]


def test_one_post_when_the_invite_goes_out(env):
    assert run(env, RASI) == ["rasipuram"]
    assert post.collab_state("RN-1")["mode"] == "collab"
    env.setattr(post, "rasipuram_daily_max", lambda: 0)      # nothing later makes Namakkal 360 post it again
    assert post.pages_of(RASI) == ["rasipuram"]
    assert post.with_owed([]) == []


@pytest.mark.parametrize("row", [RASI, NEAR])
def test_unreadable_invites_post_on_both_pages(env, row):
    assert sorted(run(env, row, readable=False)) == ["namakkal", "rasipuram"]
    assert post.collab_state(row["story_id"])["mode"] == "own"


@pytest.mark.parametrize("row", [RASI, NEAR])
def test_refused_invite_namakkal_posts_its_own_copy(env, row):
    assert run(env, row, refused=True) == ["rasipuram", "namakkal"]
    assert "row" not in post.collab_state(row["story_id"])
    assert post.with_owed([]) == []


def test_namakkals_copy_stays_owed_when_it_has_to_wait(env):
    env.setattr(post, "cap_wait", lambda r, p: "")

    def page(r, pg):
        if pg == "namakkal":
            return []      # gap not over: not published now
        env.setattr(post, "COLLAB", "namakkal")
        post.collab_sent(r["story_id"], "m1", False)
        return [("reel", "https://ig/r")]
    env.setattr(post, "run_story_page", page)
    env.setattr(post, "limit_reached", lambda p: False)
    env.setattr(post, "ig_duplicate", lambda r, p: "")
    env.setattr(collab, "invites", lambda *a, **k: {"data": []})
    post.run_story(dict(RASI))
    rows = post.with_owed([])      # the Sheet has called the row Posted: it comes back from the record
    assert [r["story_id"] for r in rows] == ["RN-1"]
    assert post.page_done(rows[0], "rasipuram") and not post.page_done(rows[0], "namakkal")
    assert "namakkal" in post.pages_of(rows[0])
    assert run(env, rows[0]) == ["namakkal"]
    assert post.with_owed([]) == []


def test_accept_is_tried_again_after_publishing(env):
    env.setattr(post, "COLLAB", "namakkal")
    post.collab_sent("RN-1", "m1", True)
    acc = mock.Mock(side_effect=[RuntimeError("not there yet"), RuntimeError("not there yet"), {"success": True}])
    env.setattr(collab, "accept", acc)
    post.accept_collab("namakkal", "m1")
    assert acc.call_count == 3 and acc.call_args[0][:2] == ("namakkal", "m1")
    assert post.collab_state("RN-1")["media"]["m1"]["accepted"]


def test_failed_accept_is_retried_later_alerts_once_and_never_reposts(env):
    env.setattr(post, "COLLAB", "namakkal")
    post.collab_sent("RN-1", "m1", True)
    env.setattr(collab, "accept", mock.Mock(side_effect=RuntimeError("refused")))
    env.setattr(collab, "invites", lambda *a, **k: {"data": [{"media_id": "m1"}]})
    alerts = []
    env.setattr(post, "owner_alert", lambda s, t: alerts.append(s))
    post.accept_collab("namakkal", "m1")
    for _ in range(10):
        post.collab_retry()
    assert len(alerts) == 1 and "RN-1" in alerts[0]
    assert post.pages_of(RASI) == ["rasipuram"] and post.with_owed([]) == []
    env.setattr(collab, "accept", mock.Mock(return_value={"success": True}))
    post.collab_retry()
    assert post.collab_state("RN-1")["media"]["m1"]["accepted"]


def test_sheet_post_to_is_rasipuram_first(env):
    import collect
    near = {"tamil_headline": "வெண்ணந்தூர் அருகே விபத்து", "location": "Vennandur", "category": "accident"}
    assert collect.post_to_for(near, "N") == collect.post_to_for(near, "R") == "Rasipuram 360 (collab: Namakkal 360)"
    wide = {"tamil_headline": "மாவட்ட அளவில் வேலைவாய்ப்பு முகாம்", "location": "Namakkal", "category": "jobs"}
    assert collect.post_to_for(wide, "R") == collect.post_to_for(wide, "N") == "Namakkal 360 (collab: Rasipuram 360)"
    assert collect.post_to_for({"tamil_headline": "நாமக்கல்லில் முட்டை", "location": "Namakkal"}, "N") == "Namakkal 360"
    env.setitem(post.CONFIG, "collab_with", "")
    assert collect.post_to_for(near, "N") == "Namakkal 360"
    assert collect.post_to_for(wide, "R") == "Rasipuram 360 (collab: Namakkal 360)"
