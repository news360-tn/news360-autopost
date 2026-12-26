"""owner 26 Dec: ONE e-mail a day (8:30 PM IST, channel_list.yml) with the news of the day, ready to copy into every page's Instagram
broadcast channel: per page a numbered list "headline + Instagram link" (the reel itself is never uploaded again - the link brings the
views to it). Instagram has no API for broadcast channels, so the owner pastes the list himself.
A message holds 1,000 characters: a long list is cut into parts between two news, never inside one. News of every page that has a channel (NO_CHANNEL = not yet):
poster/posted/*.json of the 7 repositories and poster/pcpages_state/<page>.json (Madurai, Ranipet, Kallakurichi). Since the last list
(at most 26 hours). A power cut that was only for today is left out (it is over). Sent once a day: poster/channel_state.json.
Usage: python poster/channel_list.py [--dry]      (--dry prints the e-mail instead of sending it)"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone

import posted_report as R

STATE = R.HERE / "channel_state.json"
SMALL = ("trichy360-autopost", ("madurai", "ranipet", "kallakurichi"))
NAME = {"namakkal": "நாமக்கல் 360", "rasipuram": "இராசிபுரம் 360", "coimbatore": "கோயம்புத்தூர் 360", "salem": "சேலம் 360",
        "erode": "ஈரோடு 360", "karur": "கரூர் 360", "tirupur": "திருப்பூர் 360", "trichy": "திருச்சி 360", "madurai": "மதுரை 360",
        "ranipet": "ராணிப்பேட்டை 360", "kallakurichi": "கள்ளக்குறிச்சி 360"}
MONTH = ("ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்")
NO_CHANNEL = ("madurai", "ranipet", "kallakurichi")      # owner 26 Dec: no channel until they have more followers - take a page out of this list when its channel is made
LIMIT = 950      # characters of one message (Instagram takes 1,000)


def state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def since(now):
    try:
        last = datetime.fromisoformat(state()["last"])
        if timedelta(0) < now - last < timedelta(hours=26):
            return last
    except Exception:
        pass
    return now - timedelta(hours=24)


def over(head):
    """a power cut of today only"""
    return bool(re.search(r"மின்\s?தடை|மின்\s?நிறுத்த|மின்\s?விநியோக", head)) and "இன்று" in head and "நாளை" not in head


def small_records(repo, page, lo, hi):
    out = []
    d = json.loads(R.raw(repo, f"poster/pcpages_state/{page}.json") or "{}")
    for r in (d.get("posted") or []) + (d.get("news") or []):
        try:
            if lo <= datetime.fromisoformat(str(r.get("at"))) < hi:
                out.append({"headline": r.get("headline"), "link": r.get("ig"), "at": r["at"]})
        except (ValueError, TypeError):
            continue
    return out


def collect(now):
    """({page: [(headline, link)]}, [problem])"""
    lo, pages, bad = since(now), {}, []
    for repo, pgs in R.REPOS:
        try:
            recs = R.posted_records(repo, lo, now, lo)[0]
        except Exception as e:
            bad.append(f"{', '.join(R.LABEL[p] for p in pgs)}: list not read ({str(e)[:80]})")
            recs = []
        for p in pgs:
            pages[p] = [r for r in recs if r.get("page") == p]
    for p in (x for x in SMALL[1] if x not in NO_CHANNEL):
        try:
            pages[p] = small_records(SMALL[0], p, lo, now)
        except Exception as e:
            bad.append(f"{NAME[p]}: list not read ({str(e)[:80]})")
            pages[p] = []
    for p, recs in pages.items():
        seen, out = set(), []
        for r in sorted(recs, key=lambda r: datetime.fromisoformat(str(r["at"]).replace("Z", "+00:00"))):
            head, link = " ".join(str(r.get("headline") or "").split()), str(r.get("link") or "")
            if head and link.startswith("https://www.instagram.com/") and link not in seen and not over(head):
                seen.add(link)
                out.append((head, link))
        pages[p] = out
    return pages, bad


def messages(page, news, now):
    """the texts to paste, each at most LIMIT characters"""
    t = now.astimezone(R.IST)
    head = f"📰 {NAME[page]} - இன்றைய செய்திகள் ({t.day} {MONTH[t.month - 1]})"
    parts = [[]]
    for i, (h, link) in enumerate(news, 1):
        item = f"{i}. {h}\n👉 {link}"
        if parts[-1] and len("\n\n".join([head + " 00/00"] + parts[-1] + [item])) > LIMIT:
            parts.append([])
        parts[-1].append(item)
    n = len(parts)
    return ["\n\n".join([head + (f" {k}/{n}" if n > 1 else "")] + p) for k, p in enumerate(parts, 1)] if news else []


def email(now, pages, bad):
    total = sum(map(len, pages.values()))
    subject = f"[News 360 CHANNEL] {now.astimezone(R.IST):%d %b} - {total} news to paste in the broadcast channels"
    text, blocks = [subject, ""], []
    for p, news in pages.items():
        msgs = messages(p, news, now)
        text += [f"===== {NAME[p]}: {len(news)} =====", *(m + "\n-----" for m in msgs)]
        blocks.append(f"<h3 style='margin:20px 0 6px'>{R.E(NAME[p])} - {len(news)}</h3>" + ("".join(
            "<div style='white-space:pre-wrap;border:1px solid #ccc;border-radius:8px;padding:12px;margin:0 0 10px;background:#fafafa'>"
            + R.E(m) + "</div>" for m in msgs) or "<p style='color:#888'>செய்தி இல்லை</p>"))
    warn = "".join(f"<p style='color:#c62828'>{R.E(b)}</p>" for b in bad)
    return subject, "\n".join(text + bad), (
        "<div style='font-family:Arial,sans-serif;font-size:15px'><p>ஒவ்வொரு பெட்டியையும் copy பண்ணி அந்த page-ஓட broadcast channel-ல paste பண்ணுங்க. "
        f"ஒரு பெட்டி = ஒரு message.</p>{warn}{''.join(blocks)}</div>")


def main(dry=False):
    now = datetime.now(timezone.utc)
    today = now.astimezone(R.IST).strftime("%Y-%m-%d")
    if not dry and state().get("day") == today:
        R.log("channel list of", today, "already sent - not sent again")
        return
    pages, bad = collect(now)
    subject, text, html_body = email(now, pages, bad)
    if dry:
        print(text)
        return
    import promo
    if not promo.enabled():
        R.log("channel list not sent (PROMO_URL / PROMO_KEY not set)")
        return
    promo.hub_post("digest", {"subject": subject, "text": text, "html": html_body})
    STATE.write_text(json.dumps({"day": today, "last": now.isoformat(timespec="seconds")}, indent=1), encoding="utf-8")
    R.log("sent:", subject)


if __name__ == "__main__":
    main("--dry" in sys.argv)
