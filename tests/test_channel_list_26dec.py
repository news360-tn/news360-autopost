"""owner 26 Dec: one e-mail a day with every page's news (headline + Instagram link) to paste into the broadcast channels."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "poster"))
import channel_list as C      # noqa: E402
import watchdog as W      # noqa: E402

NOW = datetime(2026, 12, 26, 15, 0, tzinfo=timezone.utc)      # 8:30 PM IST
IG = "https://www.instagram.com/reel/"


def test_a_long_list_is_cut_between_news_and_nothing_is_lost():
    news = [("நாமக்கல் அருகே நீளமான ஒரு செய்தித் தலைப்பு " + "அ" * 60, f"{IG}A{i}/") for i in range(23)]
    msgs = C.messages("namakkal", news, NOW)
    assert len(msgs) > 1 and all(len(m) <= 950 for m in msgs)
    assert all(sum(f"👉 {link}" in m for m in msgs) == 1 for _, link in news)
    assert msgs[0].startswith(f"📰 நாமக்கல் 360 - இன்றைய செய்திகள் (26 டிசம்பர்) 1/{len(msgs)}\n\n1. ")
    assert C.messages("salem", news[:1], NOW)[0].split("\n")[0].endswith("(26 டிசம்பர்)") and C.messages("salem", [], NOW) == []


def test_a_page_without_a_channel_is_not_in_the_list(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "STATE", tmp_path / "s.json")
    monkeypatch.setattr(C.R, "posted_records", lambda *a: ([], {}))
    monkeypatch.setattr(C.R, "raw", lambda *a: None)
    assert set(C.collect(NOW)[0]) == set(C.NAME) - set(C.NO_CHANNEL)


def test_all_eleven_pages_each_link_once_and_no_finished_power_cut(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "NO_CHANNEL", ())
    monkeypatch.setattr(C, "STATE", tmp_path / "s.json")
    at = "2026-12-26T07:00:00+00:00"
    recs = [{"page": "salem", "headline": "சேலத்தில் இன்று மின்தடை", "link": IG + "1/", "at": at}, {"page": "salem", "headline": "சேலத்தில் நாளை மின்தடை", "link": IG + "2/", "at": at},
            {"page": "salem", "headline": "ஏரி நிரம்பியது", "link": IG + "3/", "at": at}, {"page": "salem", "headline": "ஏரி நிரம்பியது", "link": IG + "3/", "at": at},
            {"page": "salem", "headline": "link இல்லை", "link": "", "at": at}]
    monkeypatch.setattr(C.R, "posted_records", lambda repo, *a: (recs, {}) if repo.startswith("salem") else (_ for _ in ()).throw(RuntimeError("down")) if repo.startswith("karur") else ([], {}))
    small = {"posted": [], "news": [{"headline": "மதுரை செய்தி", "ig": IG + "9/", "at": "2026-12-26T10:00:00+05:30"}, {"headline": "பழையது", "ig": IG + "8/", "at": "2026-12-24T10:00:00+05:30"}]}
    monkeypatch.setattr(C.R, "raw", lambda repo, path: json.dumps(small) if "madurai" in path else None)
    pages, bad = C.collect(NOW)
    assert set(pages) == set(C.NAME) and len(pages) == 11
    assert [x for _, x in pages["salem"]] == [IG + "2/", IG + "3/"] and pages["madurai"] == [("மதுரை செய்தி", IG + "9/")]
    assert len(bad) == 1 and "Karur" in bad[0]      # one page that cannot be read never stops the list
    subject, text, page = C.email(NOW, pages, bad)
    assert "3 news" in subject and "Karur" in text and page.count("white-space:pre-wrap") == 2


def test_sent_once_a_day_and_the_next_list_starts_where_the_last_ended(monkeypatch, tmp_path):
    import promo
    sent = []
    monkeypatch.setattr(C, "STATE", tmp_path / "s.json")
    monkeypatch.setattr(C, "collect", lambda now: ({p: [] for p in C.NAME}, []))
    monkeypatch.setattr(promo, "enabled", lambda: True)
    monkeypatch.setattr(promo, "hub_post", lambda a, d: sent.append((a, d["subject"])))
    C.main()
    C.main()
    assert len(sent) == 1 and sent[0][0] == "digest"
    last = datetime.fromisoformat(C.state()["last"])
    assert C.since(last + timedelta(hours=24)) == last and C.since(last + timedelta(hours=40)) == last + timedelta(hours=16)


def test_a_skipped_list_is_started_by_the_watchdog():
    at = lambda h, m: datetime(2026, 12, 26, h, m, tzinfo=W.IST)
    assert W.channel_list_due(at(21, 0), [], "2026-12-25") and not W.channel_list_due(at(20, 40), [], "2026-12-25")
    assert not W.channel_list_due(at(21, 0), [], "2026-12-26") and not W.channel_list_due(at(21, 0), None, "")
    assert not W.channel_list_due(at(21, 0), [("in_progress", at(20, 55))], "")
    assert '"0 15 * * *"' in (ROOT / ".github/workflows/channel_list.yml").read_text(encoding="utf-8")
