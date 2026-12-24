"""owner 23 Dec: views gained per day, followers per day, the watchdog's hourly start and the store's inbox / YouTube days"""
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dashboard"))
sys.path.insert(0, str(ROOT / "poster"))
import dash_collect as dc  # noqa: E402
import watchdog  # noqa: E402

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def p(i, t, views):
    return {"platform": "instagram", "page": "salem", "id": i, "t": t, "views": views}


def test_views_gained_today_yesterday_and_in_seven_days():
    posts = [p("old", "2026-12-20T05:00:00+00:00", 1000), p("new", "2026-12-23T05:00:00+00:00", 70), p("unknown", "2026-12-15T05:00:00+00:00", 9000)]
    starts = {"2026-12-23": {"old": 900}, "2026-12-22": {"old": 600}, "2026-12-17": {}}
    daily = dc.add_gains(posts, starts, NOW)
    assert (posts[0]["g1"], posts[0]["gy"], posts[0]["g7"]) == (100, 300, 1000)
    assert posts[1]["g1"] == 70
    assert "g1" not in posts[2] and "g7" not in posts[2]      # its earlier views are unknown: never counted as new
    assert daily["salem"]["2026-12-23"] == 170 and daily["salem"]["2026-12-22"] == 300


def test_a_day_begins_at_midnight_ist():
    late = datetime(2026, 12, 23, 19, 0, tzinfo=timezone.utc)      # 00:30 IST on the 24th
    assert dc.day_starts(late)[0][0] == "2026-12-24"


def test_followers_per_day_never_hide_a_missed_day():
    f = dc.follower_days([("2026-12-19", 100), ("2026-12-21", 150), ("2026-12-22", 140)])
    assert f["n"] == 140 and f["days"] == {"2026-12-22": -10}


def test_watchdog_starts_the_numbers_every_hour():
    assert watchdog.dashboard_due(NOW, [("completed", NOW - timedelta(minutes=61))])
    assert not watchdog.dashboard_due(NOW, [("completed", NOW - timedelta(minutes=30))])
    assert not watchdog.dashboard_due(NOW, [("in_progress", NOW - timedelta(minutes=90))])
    assert not watchdog.dashboard_due(NOW, None)      # a repository without dashboard.yml


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_store_and_website_end_to_end():
    r = subprocess.run(["node", str(ROOT / "dashboard" / "e2e_test.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "FAIL" not in r.stdout, r.stdout[-1500:] + r.stderr[-1500:]
    assert "messages only for" in r.stdout


def test_seven_page_menu_and_rasipuram():
    assert json.dumps(sorted(k for v in dc.REPOS.values() for k in v)).count(",") == 10      # 11 pages
