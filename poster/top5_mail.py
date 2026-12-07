"""owner 6 Dec: "News Creation" top-5 mail - every morning (7 AM IST) and evening (4 PM IST) ONE e-mail for ALL 8 pages with the
top 5 news of each page and its news SOURCE LINK only, so the owner can make carousel posts by hand. Sent through the Promo Hub
("digest" action - the same Gmail flow as the posted report). Nothing else is touched: it only reads the public poster/posted/*.json
records of the 7 repositories (via posted_report's helpers) and remembers what it sent in poster/top5_mail_state.json.

Rules (owner 6 Dec):
  - power cut / shutdown news first, also power cut POSTPONED and CANCELLED news;
  - then the most useful local news (public safety, civic problems, public notices, crime with arrests, then the rest), newest first;
  - never the same news or the same event again (state of the last KEEP_DAYS days: page+RN, source link, similar headline);
  - only news of the page's own district (the caption's "📍 place" line or a place of the page in the headline);
  - only when the source link really is this news (found 6 Dec: many posts carry the link of a different article) - a link whose
    slug shares no word with the story is left out; links without a readable slug (pukaarpetti ...) are kept.
owner 7 Dec: the mail is now the input of the ChatGPT poster project (news360-tn/chatgpt-news-poster): every news carries its page,
story number, publisher name (the poster footer shows it) and link, and the mail names its batch (date + AM/PM). The owner tells
ChatGPT "Top 5 news is ready"; ChatGPT reads this mail ONCE, makes the carousel posters and replies to this same mail with one ZIP.
Usage: python poster/top5_mail.py [--dry] [--hours 24]      (--dry prints the e-mail and does not remember anything)"""
import difflib
import html
import os
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import posted_report as R      # noqa: E402  (api / raw helpers, REPOS, OWNER)

IST = timezone(timedelta(hours=5, minutes=30))
STATE = HERE / "top5_mail_state.json"
KEEP_DAYS = 3
PER_PAGE = 5
ORDER = ("namakkal", "rasipuram", "coimbatore", "erode", "karur", "salem", "tirupur", "trichy")
TITLE = {"namakkal": "நாமக்கல் 360 (Namakkal)", "rasipuram": "இராசிபுரம் 360 (Rasipuram)", "coimbatore": "கோவை 360 (Coimbatore)",
         "erode": "ஈரோடு 360 (Erode)", "karur": "கரூர் 360 (Karur)", "salem": "சேலம் 360 (Salem)",
         "tirupur": "திருப்பூர் 360 (Tirupur)", "trichy": "திருச்சி 360 (Trichy)"}
# the district's own names (English for the caption's 📍 line, Tamil stems for the headline); the page's place_tags are added
HOME = {
    "namakkal": (("namakkal", "rasipuram", "tiruchengode", "kumarapalayam", "paramathi", "mohanur", "kolli", "pallipalayam",
                  "sendamangalam", "velur", "jedarpalayam", "erumapatti", "puduchatram", "vennandur", "namagiripettai"), ("நாமக்கல்", "ராசிபுர", "இராசிபுர")),
    "rasipuram": (("rasipuram", "namagiripettai", "vennandur", "puduchatram", "pattanam", "mettala", "ayilpatti", "seerapalli",
                   "singalandapuram", "namakkal"), ("ராசிபுர", "இராசிபுர", "நாமக்கல்")),
    "coimbatore": (("coimbatore", "kovai", "pollachi", "valparai", "mettupalayam", "sulur", "annur", "thondamuthur", "madukkarai",
                    "kinathukadavu", "anaimalai", "karamadai", "periyanaickenpalayam", "perur"), ("கோவை", "கோயம்புத்தூர்", "பொள்ளாச்சி", "வால்பாறை", "மேட்டுப்பாளைய")),
    "erode": (("erode", "gobichettipalayam", "gobi", "sathyamangalam", "bhavani", "perundurai", "anthiyur", "kodumudi", "modakurichi",
               "chennimalai", "thalavadi", "nambiyur", "kanjikovil", "punjai puliampatti"), ("ஈரோடு", "ஈரோட்", "கோபி", "சத்தியமங்கல", "பவானி", "பெருந்துறை", "அந்தியூ")),
    "karur": (("karur", "kulithalai", "aravakurichi", "krishnarayapuram", "pugalur", "kadavur", "velayuthampalayam", "pallapatti",
               "mayanur", "thogaimalai", "manmangalam", "thanthonimalai", "velliyanai", "minnampalli"), ("கரூர்", "குளித்தலை")),
    "salem": (("salem", "attur", "omalur", "mettur", "edappadi", "sankagiri", "vazhapadi", "yercaud", "gangavalli", "thalaivasal",
               "belur", "magudanchavadi", "kadayampatti", "panamarathupatti"), ("சேலம்", "ஆத்தூ", "மேட்டூ", "ஓமலூ", "எடப்பாடி", "வாழப்பாடி", "ஏற்காடு")),
    "tirupur": (("tirupur", "tiruppur", "avinashi", "palladam", "dharapuram", "udumalaipettai", "udumalpet", "kangeyam", "madathukulam",
                 "uthukuli", "vellakoil", "mulanur", "kundadam", "chinnakarai"), ("திருப்பூ", "அவிநாசி", "பல்லட", "தாராபுர", "உடுமலை", "காங்கேய", "மடத்துக்குள")),
    "trichy": (("trichy", "tiruchirappalli", "tiruchi", "srirangam", "manapparai", "lalgudi", "musiri", "thuraiyur", "thottiyam",
                "samayapuram", "manachanallur", "thiruverumbur", "jeeyapuram", "ponmalai"), ("திருச்சி", "ஸ்ரீரங்க", "மணப்பாறை", "லால்குடி", "முசிறி", "துறையூ", "தொட்டிய", "சமயபுர")),
}
REPO_OF = {pg: repo for repo, pgs in R.REPOS for pg in pgs}
HANDLE = {"namakkal": "@namakkal360.official", "rasipuram": "@rasipuram360.official", "coimbatore": "@coimbatore360.official",
          "erode": "@erode360.official", "karur": "@karur360.official", "salem": "@salem360.official",
          "tirupur": "@tiruppur360.official", "trichy": "@trichy360.official"}
# publisher by the link's site, when the record's source comment does not name it (the poster footer shows the name)
PUBLISHER = (("dinamalar", "தினமலர்"), ("dinamani", "தினமணி"), ("dailythanthi", "தினத்தந்தி"), ("maalaimalar", "மாலைமலர்"),
             ("hindutamil", "இந்து தமிழ் திசை"), ("vikatan", "விகடன்"), ("puthiyathalaimurai", "புதிய தலைமுறை"),
             ("news18", "நியூஸ்18 தமிழ்"), ("oneindia", "ஒன்இந்தியா தமிழ்"), ("abplive", "ஏபிபி நாடு"), ("polimer", "பாலிமர் செய்திகள்"),
             ("sunnews", "சன் நியூஸ்"), ("thanthitv", "தந்தி டிவி"), ("kalaignarseithigal", "கலைஞர் செய்திகள்"),
             ("thehindu", "The Hindu"), ("timesofindia", "Times of India"), ("indiatimes", "Times of India"),
             ("newindianexpress", "The New Indian Express"), ("dtnext", "DT Next"), ("tnebnet", "TNEB / TANGEDCO"))

POWER = re.compile(r"மின்\s*தடை|மின்தடை|மின்\s*நிறுத்த|power\s*(cut|shut|outage)|shutdown", re.I)
POSTPONED = re.compile(r"ஒத்திவை|தள்ளிவை|மாற்றம்|வேறு\s*தேதி|postpon|resched", re.I)
CANCELLED = re.compile(r"ரத்து|cancel", re.I)
# lower = shown first: 1 public safety, 2 civic problem, 3 public notice / camp / deadline, 4 crime with arrest, 5 the rest
BUCKETS = ((1, r"தீ\s*விபத்து|தீப்ப|விபத்து|பலி|உயிரிழ|சிறுத்தை|யானை|மழை|வெள்ள|எச்சரிக்கை|காட்டாற்று|மீட்பு"),
           (2, r"குடிநீர்|குப்பை|சாலை|பள்ளம்|கழிவுநீர்|தெருவிளக்கு|அவதி|கோரிக்கை|போக்குவரத்து|நெரிசல்|பேருந்து|பஸ்"),
           (3, r"முகாம்|விண்ணப்ப|கலெக்டர்|ஆட்சியர்|அரசு|திட்ட|வேலைவாய்ப்பு|கடைசி\s*நாள்|அறிவிப்பு|ரயில்|சிறப்பு\s*ரயில்"),
           (4, r"கைது|பறிமுதல்|மோசடி|திருட்டு|கொலை|குண்டர்"))
STOP = {"news", "tamil", "nadu", "district", "with", "from", "that", "this", "will", "have", "after", "over", "into", "near", "amp",
        "edition", "editions", "all", "today", "tomorrow", "html", "dinamalar", "dinamani", "dailythanthi", "abplive", "oneindia",
        "kalvimalar", "chennai"}
DISTRICT_STEMS = {"namak", "coimb", "erode", "karur", "salem", "tirup", "trich", "kovai", "tiruc", "rasip"}


def log(*a):
    print("top5:", *a, flush=True)


def state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"sent": {}}


def save(st, now):
    cut = (now.astimezone(IST) - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    st["sent"] = {k: v for k, v in st.get("sent", {}).items() if str(v.get("day", "")) >= cut}
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def source_link(rec):
    """the article link from the record's source comment (else the caption's '📰 Source' line)"""
    for text in (rec.get("source_comment") or "", rec.get("caption") or ""):
        for line in text.split("\n"):
            if "📰" in line:
                m = re.search(r"https?://\S+", line)
                if m:
                    return m.group(0).rstrip(").,")
    return ""


def publisher(rec, url):
    """the news source's name for the poster footer: the record's '📰 News Source: <name> - <link>' line, else by the link's site"""
    for line in (rec.get("source_comment") or "").split("\n"):
        m = re.search(r"📰[^:]*:\s*(.+?)\s*[-–|]\s*https?://", line)
        if m and m.group(1).strip():
            return m.group(1).strip()
    host = urlparse(url or "").netloc.lower()
    for key, name in PUBLISHER:
        if key in host:
            return name
    return re.sub(r"^www\.", "", host) or "Source"


def caption_lines(rec):
    """(English keyword line, 📍 place line) of the caption"""
    lines = [l.strip() for l in (rec.get("caption") or "").split("\n")]
    place, eng = "", ""
    for i, l in enumerate(lines):
        if l.startswith("📍") and "|" in l:
            place = l
            for back in range(i - 1, max(-1, i - 3), -1):
                cand = lines[back]
                if cand and sum(c.isascii() for c in cand) > 0.8 * len(cand):
                    eng = cand
                    break
    return eng, place


def power_kind(rec):
    head = rec.get("headline") or ""
    text = head + " " + (rec.get("caption") or "")[:300]
    if not POWER.search(text):
        return ""
    if CANCELLED.search(head):
        return "cancelled"
    if POSTPONED.search(head):
        return "postponed"
    return "cut"


def _slug(url):
    """the readable words of the link ('' when it has none, e.g. pukaarpetti .../road/news-69071)"""
    path = unquote(urlparse(url).path)
    segs = [[w for w in re.split(r"[-_.\s]+", s.lower()) if w] for s in path.split("/") if s]

    def useful(ws):      # the article title, not the section ("tamil-nadu-district-news-coimbatore")
        return sum(1 for w in ws if w not in STOP and not w.isdigit() and w[:5] not in DISTRICT_STEMS and re.search(r"[a-z஀-௿]", w))
    best = max(segs, key=useful, default=[])
    return best if useful(best) >= 3 else []


def _stems(text, n=4):
    return {w[:n] for w in re.findall(r"[஀-௿]+", text or "") if len(w) >= 3}


def source_matches(rec, url):
    """True when the link is about this news (or has no readable words to judge); False for a link of another article"""
    words = _slug(url)
    if not words:
        return True
    tamil = [w for w in words if re.search(r"[஀-௿]", w)]
    if len(tamil) >= len(words) / 2:      # a Tamil slug: shares at least 2 word stems with the headline
        return len(_stems(" ".join(tamil)) & _stems(rec.get("headline"))) >= 2
    eng, place = caption_lines(rec)
    if not eng and not place:      # an older caption without the English keyword line: nothing to compare with
        return True
    story = " ".join([eng, place] + re.findall(r"#(\w+)", rec.get("caption") or "")).lower()
    have = {w[:5] for w in re.findall(r"[a-z]{4,}", story)}
    slug = {w[:5] for w in words if len(w) >= 4 and w.isascii() and w.isalpha() and w not in STOP}
    return len(slug & have - DISTRICT_STEMS) >= 1


def is_local(rec, page, places):
    eng_names, ta_names = HOME[page]
    _, place = caption_lines(rec)
    pl = place.lower()
    if place and (any(n in pl for n in eng_names) or any(t in place for t in ta_names) or any(k in place for k in places)):
        return True
    head = rec.get("headline") or ""
    if any(t in head for t in ta_names) or any(k in head for k in places):
        return True
    return False


def bucket(rec):
    head = rec.get("headline") or ""
    for n, pat in BUCKETS:
        if re.search(pat, head):
            return n
    return 5


def similar(a, b):
    return difflib.SequenceMatcher(None, a or "", b or "").ratio() >= 0.6


def place_tags(repo):
    try:
        cfg = json.loads(R.raw(repo, "poster/config.json") or "{}")
        return list(((cfg.get("reach") or {}).get("place_tags") or {}).keys())
    except Exception:
        return []


def collect(now, hours):
    since = now - timedelta(hours=hours)
    day_start = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    out, places = {}, {}
    for repo, pgs in R.REPOS:
        recs, _ = R.posted_records(repo, since, now, day_start)
        tags = place_tags(repo)
        for pg in pgs:
            places[pg] = tags
        for rec in recs:
            pg = rec.get("page")
            if pg in pgs:
                out.setdefault(pg, []).append(rec)
    return out, places


def pick(pages, places, st, now):
    """{page: [rows]} and counts of what was left out"""
    sent = st.get("sent", {})
    sent_links = {v.get("src") for v in sent.values() if v.get("src")}
    chosen, skipped = {}, {"source": 0, "local": 0, "repeat": 0, "nolink": 0}
    for pg in ORDER:
        rows = []
        for rec in sorted(pages.get(pg, []), key=lambda r: r.get("at", ""), reverse=True):
            key = f"{pg}:{rec.get('story')}"
            url = source_link(rec)
            head = rec.get("headline") or ""
            if not url:
                skipped["nolink"] += 1
                continue
            if key in sent or url in sent_links or any(similar(head, v.get("head")) for k, v in sent.items() if k.startswith(pg + ":")):
                skipped["repeat"] += 1
                continue
            if not source_matches(rec, url):
                skipped["source"] += 1
                continue
            if not is_local(rec, pg, places.get(pg, [])):
                skipped["local"] += 1
                continue
            if any(r["src"] == url or similar(head, r["head"]) for r in rows):
                skipped["repeat"] += 1
                continue
            pk = power_kind(rec)
            rows.append({"key": key, "story": rec.get("story"), "head": head, "src": url, "power": pk, "pub": publisher(rec, url),
                         "rank": (0 if pk else bucket(rec)), "at": rec.get("at", "")})
        rows.sort(key=lambda r: r["at"], reverse=True)
        rows.sort(key=lambda r: r["rank"])
        chosen[pg] = rows[:PER_PAGE]
    return chosen, skipped


def batch_id(now):
    """the ChatGPT batch name of this mail: 2026-12-07-AM / 2026-12-07-PM (the slot the run is for)"""
    return current_slot(now, os.environ).replace(" ", "-")


def email(chosen, now):
    ist = now.astimezone(IST)
    slot = (os.environ.get("TOP5_SLOT") or "").upper()      # the slot the run is for (a manual run passes it)
    edition = "Morning 7 AM" if (slot == "AM" or (not slot and ist.hour < 12)) else "Evening 4 PM"
    subject = f"News Creation | Top 5 | {ist.strftime('%d %b %Y')} | {edition}"
    bid = batch_id(now)
    total = sum(len(chosen.get(pg) or []) for pg in ORDER)
    text = [f"Batch: {bid} | News: {total}", ""]
    parts = [f"<p style='margin:0 0 10px'><b>Batch:</b> {html.escape(bid)} | <b>News:</b> {total}</p>"]
    for pg in ORDER:
        rows = chosen.get(pg) or []
        text.append(f"==== {TITLE[pg]} | page: {pg} | {HANDLE[pg]} ====")
        parts.append(f"<h3 style='margin:18px 0 6px'>{html.escape(TITLE[pg])} <small style='color:#666'>page: {pg} | "
                     f"{html.escape(HANDLE[pg])}</small></h3>")
        if not rows:
            text.append("புதிய செய்தி இல்லை")
            parts.append("<p>புதிய செய்தி இல்லை</p>")
        items = []
        for i, r in enumerate(rows, 1):
            mark = "⚡ " if r["power"] else ""
            note = {"postponed": " (ஒத்திவைப்பு)", "cancelled": " (ரத்து)"}.get(r["power"], "")
            pub = r.get("pub") or "Source"
            text += [f"{i}. {mark}{r['head']}{note}", f"   Source: {pub}", f"   {r['src']}"]
            items.append(f"<li style='margin-bottom:8px'>{mark}{html.escape(r['head'])}{note}<br>"
                         f"<span style='color:#666'>Source: {html.escape(pub)}</span><br>"
                         f"<a href='{html.escape(r['src'], quote=True)}'>{html.escape(r['src'])}</a></li>")
        if items:
            parts.append("<ol>" + "".join(items) + "</ol>")
        text.append("")
    keys = [r["key"] for pg in ORDER for r in chosen.get(pg) or []]
    text.append("RN numbers: " + ", ".join(keys))
    howto = ("ChatGPT posters: open the News360 Poster project in ChatGPT and send \"Top 5 news is ready\". "
             "It reads this mail once, makes the carousel posters (max 4 slides per news) and replies here with one ZIP.")
    text += ["", howto]
    html_body = "<div style='font-family:sans-serif;font-size:15px'>" + "".join(parts) + \
        f"<p style='color:#666;font-size:12px'>RN numbers: {html.escape(', '.join(keys))}</p>" + \
        f"<p style='color:#666;font-size:12px'>{html.escape(howto)}</p></div>"
    return subject, "\n".join(text), html_body


def slot_of(now):
    """one mail per slot: the IST day + AM (before 12:00 IST) or PM"""
    ist = now.astimezone(IST)
    return ist.strftime("%Y-%m-%d") + (" AM" if ist.hour < 12 else " PM")


def current_slot(now, env):
    """the workflow passes TOP5_SLOT (AM / PM) from the schedule that fired; a manual run uses the clock"""
    ist = now.astimezone(IST)
    part = (env or {}).get("TOP5_SLOT") or ""
    return ist.strftime("%Y-%m-%d") + (" " + part if part else slot_of(now)[10:])


def main(dry=False, hours=24):
    now = datetime.now(timezone.utc)
    st = state()
    pages, places = collect(now, hours)
    chosen, skipped = pick(pages, places, st, now)
    subject, text, html_body = email(chosen, now)
    log("left out:", skipped)
    if dry:
        print(subject + "\n\n" + text)
        return
    slot = current_slot(now, os.environ)
    if slot in (st.get("slots") or {}):      # owner 7 Dec: one mail per slot - the backup run stops here when the mail already went out
        log("already sent for", slot, "- nothing to do")
        return
    import promo
    if not promo.enabled():
        log("not sent (PROMO_URL / PROMO_KEY not set)\n" + text)
        return
    promo.hub_post("digest", {"subject": subject, "text": text, "html": html_body})
    day = now.astimezone(IST).strftime("%Y-%m-%d")
    for pg in ORDER:
        for r in chosen.get(pg) or []:
            st.setdefault("sent", {})[r["key"]] = {"day": day, "src": r["src"], "head": r["head"]}
    st.setdefault("slots", {})[slot] = now.isoformat(timespec="minutes")
    save(st, now)
    log("sent:", subject, {pg: len(chosen.get(pg) or []) for pg in ORDER})


if __name__ == "__main__":
    args = sys.argv[1:]
    h = float(args[args.index("--hours") + 1]) if "--hours" in args else 24
    main("--dry" in args, h)
