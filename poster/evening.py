"""owner 31 Dec: every day at 5 PM one e-mail for EACH page (its own mail, never all together):
  1. what was posted automatically since yesterday 5 PM (time, headline, link)
  2. what waits in the automatic queue (the owner does not make these)
  3. what was found but NOT posted, by category, each with its paper and link
  and a document (.md) with the same list and a prompt: the owner gives it to his own AI tool, names the numbers he wants, and gets poster pages, a
  caption and a first comment made with this page's own design and rules (poster/make_by_hand.py). He posts them himself.
It reads only the public files of the 7 repositories: poster/posted, research_free/archive/day_list.json and the month's archive. A page Instagram
suspended (poster/pages_off.json) gets no mail. Sent once a day per page (poster/evening_state.json).
Usage: python poster/evening.py [--dry [folder]] [page ...]"""
import base64
import csv
import difflib
import hashlib
import html
import io
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "research_free")]
import guard  # noqa: E402
import posted_report as pr  # noqa: E402

IST, E = pr.IST, html.escape
STATE = HERE / "evening_state.json"
HOUR = 17
NEW_PAGES = {"madurai": "Madurai 360", "ranipet": "Ranipet 360", "kallakurichi": "Kallakurichi 360", "news360tn": "news360.tn"}
LABEL = {**pr.LABEL, **NEW_PAGES}
PAGES = [(repo, p) for repo, ps in pr.REPOS for p in ps] + [("trichy360-autopost", p) for p in NEW_PAGES]
TOPIC = {"power_cut": "மின் தடை", "crime": "குற்றம்", "accident": "விபத்து", "civic": "மக்கள் பிரச்சனை", "weather": "வானிலை", "politics": "அரசியல்", "jobs": "வேலை வாய்ப்பு",
         "education": "கல்வி", "poultry_agri": "விவசாயம்", "temple": "கோவில்", "sports_culture": "விளையாட்டு / கலை", "other": "பொது"}
SUICIDE, SEXUAL = re.compile(r"தற்கொலை|தூக்கிட்|தீக்குளி|விஷம்"), re.compile(r"பாலியல்|போக்சோ|பலாத்கார|வன்கொடுமை|\bpocso\b", re.I)


def norm(u):
    u = str(u or "").strip().split("?")[0].split("#")[0].rstrip("/")
    return re.sub(r"/amp$", "", u.replace("://l-www.", "://www.").replace("/amp/story/", "/"))


def code(u):
    return hashlib.sha1(norm(u).encode()).hexdigest()[:12]


def _time(v):
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=IST)
    except ValueError:
        return None


def _json(repo, path, empty):
    try:
        return json.loads(pr.raw(repo, path) or "")
    except ValueError:
        return empty


def topic(title):
    try:
        import learned
        return learned.topic(title)
    except Exception:
        return "other"


def care(title):
    """what the owner must not do with this news ('' = nothing special)"""
    if SUICIDE.search(title):
        return "தற்கொலை செய்தி: போட வேண்டாம்"
    if SEXUAL.search(title):
        return "பெயர், வயது, உறவு, பள்ளி, கிராமம் சொல்லக்கூடாது; மாவட்டம் / பெரிய ஊர் மட்டும்"
    try:
        import noname
        if noname.is_crime(title):
            return "யார் பெயரும் வேண்டாம்: 'ஒருவர்' என்று மட்டும்"
    except Exception:
        pass
    return ""


def same(a, b):
    """the same news in other words (the picker's own check), so a posted news is not offered again from a second paper"""
    if not a or not b:
        return False
    if difflib.SequenceMatcher(None, a, b).ratio() > .6:
        return True
    try:
        import collect
        return collect.same_news(a, b)
    except Exception as e:
        pr.log("same-news check not done:", str(e)[:80])
        return False


def filed_rows(repo, since, until):
    """(link, our headline) of the news written for the automatic queue (the archive file of the month, of both months on the 1st)"""
    out = []
    for m in dict.fromkeys((since.astimezone(IST).strftime("%Y-%m"), until.astimezone(IST).strftime("%Y-%m"))):
        for r in csv.DictReader(io.StringIO(pr.raw(repo, f"research_free/archive/{m}.csv") or "")):
            t = _time(str(r.get("collected_ist") or "").replace(" ", "T"))
            if t and since <= t < until and str(r.get("status") or "").startswith("filed"):
                out.append((r.get("url") or "", r.get("story") or r.get("title") or ""))
    return out


def day_of(repo, page, since, until):
    """{posted, waiting, left} of one page"""
    if page in NEW_PAGES:
        st = _json(repo, f"poster/pcpages_state/{page}.json", {})
        posted = [dict(at=r.get("at"), headline=r.get("headline"), link=r.get("ig") or r.get("fb"), source=r.get("source")) for r in (st.get("posted") or []) + (st.get("news") or [])
                  if (r.get("ig") or r.get("fb")) and since <= (_time(r.get("at")) or since - timedelta(1)) < until]
        found, filed = _json(repo, f"poster/pcpages_state/{page}_day.json", {}), []
    else:
        posted = [r for r in pr.posted_records(repo, since, until, since)[0] if r.get("page") == page and not re.search(r"rasipalan|gold", str(r.get("story")), re.I)]
        found, filed = _json(repo, "research_free/archive/day_list.json", {}), filed_rows(repo, since, until)
    posted.sort(key=lambda r: str(r.get("at")))
    codes = {r.get("src") or (code(r["source"]) if r.get("source") else "") for r in posted} - {""}
    heads = [str(r.get("headline") or "") for r in posted]
    waiting, left = [], []
    filed_codes = {code(u): h for u, h in filed}
    for v in sorted(found.values(), key=lambda v: str(v.get("at"))):
        t = _time(v.get("at"))
        if not t or not since <= t < until or code(v["u"]) in codes or any(same(v["t"], h) for h in heads):
            continue
        if any(same(v["t"], x["t"]) for x in left):      # the same news from a second paper
            continue
        if code(v["u"]) in filed_codes:
            waiting.append(v)
        else:
            left.append(dict(v, topic=topic(v["t"]), care=care(v["t"])))
    order = list(TOPIC)
    left.sort(key=lambda v: (order.index(v["topic"]) if v["topic"] in order else 99, str(v.get("at"))))
    for i, v in enumerate(left, 1):
        v["no"] = i
    return dict(posted=posted, waiting=waiting, left=left)


PROMPT = """நான் {label} Instagram page நடத்துகிறேன். கீழே உள்ள பட்டியலில் இருந்து இந்த எண் news-க்கு poster pages செய்து கொடு: ____ (எண்களை இங்கே எழுதவும்)

Work in ~/Music/Workspace/Personal/{repo}. Never commit, push or post anything: I post it myself.

1. Run `git pull --ff-only` there. Read research_free/rules.md (names, children, crime, sexual offences) and keep every rule in it.
2. For each number open its link and read the whole report. If it cannot be opened, tell me; never write from the headline alone.
3. Write ~/Music/Workspace/Personal/manual-posts/{day}/{page}-<number>.json:
   {{"page": "{page}", "headline": "...", "headline_en": "...", "place": "<town>", "category": "...", "source": "<the link>", "published": "<date of the report>",
     "caption": "<headline>\\n\\n<the full news in simple spoken Tamil, every important detail: who, what, where, when, how much, last date, contact office>"}}
   - Own words, not the paper's sentences. Every number, date and place exactly as in the report.
   - Crime, court, fraud, fight: name nobody. The accused is only 'இந்த ஊரைச் சேர்ந்த ஒரு நபர்', with 'கூறப்படுகிறது' / 'போலீசார் தெரிவித்தனர்'.
   - A child under 18 is never named (only an honour or a prize may name a child). A sexual offence: only the district or the big town, no relation, school or village.
   - Never a suicide news.
4. Run `python poster/make_by_hand.py <the json>` with the Python that has this repository's packages (~/.local/share/n360/venv/bin/python on my computer,
   with CHROME_PATH=/usr/bin/google-chrome). It checks the rules, draws 1 to 3 pages in this page's design and writes caption.txt and first_comment.txt.
   A problem it names: correct the text and run it again. Never switch a check off.
5. Look at every page picture (a cut word, a wrong number, an empty page) and show me the folder.

நான் post செய்யும்போது: AI label ON; கடைசி post-க்குப் பின் 1 மணி நேரம் கழித்து; caption.txt-ஐ caption-ஆக, first_comment.txt-ஐ முதல் comment-ஆக."""


def document(page, repo, d, until):
    day = until.astimezone(IST)
    lines = [f"# {LABEL[page]}: நானே போடும் news ({day:%d-%m-%Y}, மாலை 5 மணி)", "", "## Prompt (இதை முழுவதும் copy செய்து, எண்களை எழுதி அனுப்பவும்)", "", "```text",
             PROMPT.format(label=LABEL[page], repo=repo, page=page, day=f"{day:%Y-%m-%d}"), "```", "", f"## Post ஆகாத news ({len(d['left'])})"]
    last = None
    for v in d["left"]:
        if v["topic"] != last:
            last = v["topic"]
            lines += ["", f"### {TOPIC.get(last, last)}", ""]
        lines.append(f"{v['no']}. {v['t']}" + (f"\n   - ⚠️ {v['care']}" if v["care"] else "") + f"\n   - {v.get('s') or 'Source'}: {v['u']}")
    return "\n".join(lines) + "\n"


def email(page, d, until):
    day, n, m = until.astimezone(IST), len(d["posted"]), len(d["left"])
    subject = f"[{LABEL[page]}] {day:%d %b} 5 PM: {n} posted, {m} not posted"
    text = [subject, "", f"நேற்று மாலை 5 முதல் இன்று மாலை 5 வரை. Post ஆனவை {n}, வரிசையில் {len(d['waiting'])}, post ஆகாதவை {m}.", "", "POST ஆனவை"]
    h = [f"<div style='font-family:Arial,sans-serif;font-size:15px;line-height:1.5'><h2 style='margin:0'>{E(LABEL[page])}</h2>"
         f"<p>நேற்று மாலை 5 முதல் இன்று மாலை 5 வரை: <b>{n}</b> post ஆனது, <b>{len(d['waiting'])}</b> வரிசையில், <b>{m}</b> post ஆகவில்லை.</p><h3>✅ Post ஆனவை ({n})</h3><ol>"]
    for r in d["posted"]:
        t = pr.ist_time(r.get("at") or "")
        text.append(f"  {t}  {r.get('headline') or r.get('story')}  {r.get('link') or ''}")
        h.append(f"<li>{E(t)} - {E(str(r.get('headline') or r.get('story') or ''))}" + (f" - <a href='{E(r['link'])}'>Instagram</a>" if r.get("link") else "") + "</li>")
    h.append("</ol>")
    if d["waiting"]:
        text += ["", "வரிசையில் (தானாக post ஆகும், நீங்கள் செய்ய வேண்டாம்)"] + [f"  {v['t']}" for v in d["waiting"]]
        h.append(f"<h3>🕒 வரிசையில் ({len(d['waiting'])}): தானாக post ஆகும், நீங்கள் செய்ய வேண்டாம்</h3><ul>" + "".join(f"<li>{E(v['t'])}</li>" for v in d["waiting"]) + "</ul>")
    text += ["", "POST ஆகாதவை"]
    h.append(f"<h3>📝 Post ஆகாதவை ({m})</h3>")
    last = None
    for v in d["left"]:
        if v["topic"] != last:
            last = v["topic"]
            text.append(f" {TOPIC.get(last, last)}")
            h.append(f"<h4 style='margin:14px 0 4px'>{E(TOPIC.get(last, last))}</h4>")
        text.append(f"  {v['no']}. {v['t']}{' (' + v['care'] + ')' if v['care'] else ''}  {v.get('s') or ''} {v['u']}")
        h.append(f"<p style='margin:4px 0'>{v['no']}. {E(v['t'])} - <a href='{E(v['u'])}'>{E(v.get('s') or 'Source')}</a>"
                 + (f"<br><span style='color:#c62828;font-size:13px'>⚠️ {E(v['care'])}</span>" if v["care"] else "") + "</p>")
    h.append("<p style='color:#555'>இணைப்பில் உள்ள document-ல் prompt இருக்கு: அதை copy செய்து, வேண்டிய எண்களை எழுதினால் poster pages, caption, முதல் comment கிடைக்கும்.</p></div>")
    return subject, "\n".join(text), "".join(h)


def window(now):
    """(yesterday 5 PM, today 5 PM) IST for a run after 5 PM; a run before 5 PM: until now"""
    end = now.astimezone(IST).replace(hour=HOUR, minute=0, second=0, microsecond=0)
    if now < end:
        return end - timedelta(days=1), now
    return end - timedelta(days=1), end


def main(argv):
    now, dry = datetime.now(timezone.utc), "--dry" in argv
    args = [a for a in argv if not a.startswith("--")]
    out = Path(args.pop(0)) if dry and args and "/" in args[0] else None
    since, until = window(now)
    try:
        st = json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    today, failed = f"{until.astimezone(IST):%Y-%m-%d}", 0
    for repo, page in PAGES:
        if args and page not in args:
            continue
        if guard.is_off(page) and not (dry and args):
            pr.log(page, "is off - no mail")
            continue
        if st.get(page) == today and not dry:
            continue
        try:
            d = day_of(repo, page, since, until)
            if not dry and not any(d.values()):      # posting and collecting are stopped: an empty mail helps nobody
                pr.log(page, "has nothing to tell - no mail")
                continue
            subject, text, body = email(page, d, until)
            doc = document(page, repo, d, until)
            if dry:
                print(text, "\n")
                if out:
                    out.mkdir(parents=True, exist_ok=True)
                    (out / f"{page}.html").write_text("<meta charset=utf-8>" + body, encoding="utf-8")
                    (out / f"{page}_{today}.md").write_text(doc, encoding="utf-8")
                continue
            import promo
            if not promo.enabled():
                pr.log("not sent (PROMO_URL / PROMO_KEY not set)")
                return 1
            promo.hub_post("digest", {"subject": subject, "text": text, "html": body, "attachment": {
                "name": f"{page}_{today}.md", "type": "text/markdown", "data": base64.b64encode(doc.encode("utf-8")).decode()}})
            if now.astimezone(IST).hour >= HOUR:      # a mail started by hand earlier does not replace the 5 PM one
                st[page] = today
            STATE.write_text(json.dumps(st, indent=1, sort_keys=True), encoding="utf-8")
            pr.log("sent:", subject)
        except Exception as e:      # one page never stops the other mails
            failed = 1
            print(f"::error title=5 PM mail::{page}: {type(e).__name__}: {str(e)[:200]}", flush=True)
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
