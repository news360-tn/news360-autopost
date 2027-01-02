"""owner 31 Dec: every day at 4 PM (in the mailbox by 4:15) one e-mail for EACH page (its own mail, never all together):
  1. what was posted automatically since yesterday 4 PM (time, headline, link)
  2. what waits in the automatic queue (the owner does not make these)
  3. what was found but NOT posted, in the order of the page's own news score (research_free/typescore.py), each with its type, score, paper, link and the reason
  4. a video or poster that was made but did not go out (the day's 15 were full): its download link, caption and first comment, so that the owner posts it as it is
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
WAITING = HERE / "evening_waiting.json"      # {page: the news the last mail told as "goes out by itself"}: what did not go out is in the next mail
SPARE = 3      # the evening's rounds weigh the age too: so many more news than free places are not told as "not posted" yet (a full day has none)
BACK_DAYS = 3      # a news is compared with the posts of these days too, not only with the last 24 hours
NO_USE = re.compile(r"^(?:duplicate|twice|already|stale|not a Tamil|article has no text|only a headline|could not open|no title)", re.I)      # a second report, or nothing to make a post from
HOUR = 16
TOP = 10      # the first ones of the list, marked in the mail
DAY_MAX = 15      # news a day on a page (news_poster.day_max of every page)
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
        k = learned.topic(title)
        return "accident" if k == "other" and re.search(r"accident|விபத்", title, re.I) else k      # a headline that says it in English
    except Exception:
        return "other"


def rated(title, data):
    """{"name" (the news type), "score", "order"} from the page's own table, None without one"""
    try:
        import typescore
        return typescore.rate(title, data=data) if data and typescore.usable(data) else None
    except Exception:
        return None


def score(title, data=None):
    """how far this news is likely to go on this page: the score the automatic pick uses. data = the page's own table (poster/insights/type_score_<page>.json)"""
    r = rated(title, data)
    if r:
        return float(r["order"])
    try:
        import learned
        s = learned.news_score(title)[0]
        return -9.0 if s is None else 50 + 25 * float(s)
    except Exception:
        return -9.0


def politics(title):
    """Instagram may block it in India (topicmix): never posted by itself"""
    try:
        import topicmix
        return topicmix.dropped(title)
    except Exception:
        return False


def no_police(v):
    """a suicide news whose report tells nothing of the police"""
    return str(v.get("w") or "").startswith("suicide")


WHY = (("bar", "மதிப்பெண் குறைவு"), ("places", "இன்றைய இடங்கள் முடிந்தன"), ("politics", "அரசியல் செய்தி"), ("suicide", "போலீஸ் வழக்கு / தகவல் செய்தியில் இல்லை"), ("obituary", "மறைவு செய்தி"),
       ("ceremony", "விழா / ஷாப்பிங் செய்தி"), ("writer", "எழுதும்போது சரிபார்ப்பில் நின்றது"))


def one_event(a, b):
    """two papers tell one event in other words, judged by what their articles say"""
    try:
        import samenews
        return bool(a.get("e") and b.get("e") and samenews.same(a, b))
    except Exception:
        return False


def why_not(v):
    """why it was not posted, in a few words"""
    import topicmix
    if topicmix.FLAG.search(v["t"]):
        return "தேசியக் கொடி சட்டம்"
    w = "politics" if politics(v["t"]) else str(v.get("w") or "")
    return next((ta for k, ta in WHY if w.startswith(k)), "தானாகத் தேர்வாகவில்லை" if w else "இன்றைய இடங்கள் முடிந்தன" if v.get("written") else "தானாகத் தேர்வாகவில்லை")


def label(v):
    """the news type and its score ("வீட்டில் திருட்டு 77"); without a table the topic"""
    return f"{v['type']} {v['points']}" if v.get("type") else TOPIC.get(v["topic"], v["topic"])


def care(title, v=None):
    """what the owner must not do with this news ('' = nothing special)"""
    if politics(title):
        import topicmix
        return topicmix.FLAG_WARN if topicmix.FLAG.search(title) else topicmix.WARN
    if no_police(v or {}):
        return "தற்கொலை செய்தி: போலீஸ் வழக்கு / தகவல் இல்லை, போட வேண்டாம்"
    if SUICIDE.search(title):
        return "தற்கொலை செய்தி: போலீஸ் வழக்கு / தகவல் இருந்தால் மட்டும். எப்படி என்று, கடிதம், பெயர் வேண்டாம்; தலைப்பில் 'உயிரிழப்பு'; உதவி எண் 14416"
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


def _made(url):
    """when a stored file was made: from its address (Cloudinary: /v<seconds>/, R2: /YYYYMMDD/)"""
    m = re.search(r"/v(\d{10})/", str(url or ""))
    if m:
        return datetime.fromtimestamp(int(m.group(1)), timezone.utc)
    m = re.search(r"/(20\d{6})/", str(url or ""))
    return datetime.strptime(m.group(1), "%Y%m%d").replace(hour=12, tzinfo=IST) if m else None


def _alive(url):
    import requests
    import safeerr      # noqa: E402,F401 - errors without the token (public logs)
    try:
        return requests.head(url, timeout=20, allow_redirects=True).status_code == 200
    except Exception:
        return False


def made_not_posted(repo, page, since, until, filed):
    """[{t, u, files, caption}] - videos / posters made in the window (poster/prebuilt/RN-<n>.json holds their address) that no post has used; never raises"""
    try:
        main = next(ps[0] for r, ps in pr.REPOS if r == repo)
        tail = "" if page == main else f"_{page}"
        names = [str(x.get("path")) for x in (pr.api(f"repos/{pr.OWNER}/{repo}/git/trees/main:poster/prebuilt") or {}).get("tree") or []]
        used = {m.group(1) for x in (pr.api(f"repos/{pr.OWNER}/{repo}/git/trees/main:poster/posted") or {}).get("tree") or [] for m in [re.search(rf"-{page}-RN-(\d+)", str(x.get("path")))] if m}      # the tree: a folder listing stops at 1,000 files
        nums = sorted((int(m.group(1)) for n in names for m in [re.fullmatch(rf"RN-(\d+){tail}\.json", n)] if m), reverse=True)
        out = []
        for n in nums[:40]:
            if str(n) in used:
                continue
            d = _json(repo, f"poster/prebuilt/RN-{n}{tail}.json", {})
            pages = d.get("carousel") if isinstance(d.get("carousel"), list) else []
            files = [str(u) for u in [d.get("reel"), *pages] if str(u or "").startswith("http")]
            at = _made(files[0]) if files else None
            if not at or not since - timedelta(hours=12) <= at < until + timedelta(hours=12) or not _alive(files[0]):
                continue
            cap = str(d.get("caption") or "").strip()
            head = re.sub(r"^[^\w\u0B80-\u0BFF]+", "", cap.split("\n")[0]).strip()
            link = next((u for u, h in filed if same(head, h)), "")
            if head:
                out.append({"t": head, "u": link, "files": files, "video": bool(d.get("reel")), "caption": cap, "at": at.isoformat()})
        return out
    except Exception as e:
        pr.log(page, "made but not posted: not read -", str(e)[:120])
        return []


def paper(name):
    """"dinamalar.com" -> "தினமலர்" (the list of post.py); any other name stays"""
    import ast
    src = (HERE / "post.py").read_text(encoding="utf-8")
    m = re.search(r"^SOURCE_NAMES = (\[.*?\n?\])$", src, re.M | re.S)
    return next((ta for dom, ta in (ast.literal_eval(m.group(1)) if m else []) if dom in str(name or "").lower()), str(name or ""))


def first_comment(v):
    """the first comment for a post the owner makes by hand: the same lines as the automatic one, with the number that lets a LINK comment find its news"""
    import daylist
    src = (HERE / "post.py").read_text(encoding="utf-8")
    line = lambda k: next(iter(re.findall(rf'^{k} = "(.*?)"', src, re.M)), "")      # noqa: E731
    paper = f"📰 {v['s']} இணையதளச் செய்தியின் அடிப்படையில் இந்த நியூஸ் உருவாக்கப்பட்டது." if v.get("s") else ""
    return "\n\n".join(x for x in (paper, line("LINK_LINE") if v.get("u") else "", line("FIX_LINE"), f"Ref: {daylist.key_of(v['u'])[:8]}" if v.get("u") else "") if x)


def may_go(v):
    """a news the evening's rounds can still take by themselves: taken already and being written, or a good one that waited for a free place. Owner 2 Jan 2027 (the mail
    of that day told six news as not posted that went out between 16:09 and 16:46)"""
    w = str(v.get("w") or "")
    return not politics(v["t"]) and bool(v.get("written") or w.startswith("places") or (v.get("k") and not w))


def day_of(repo, page, since, until, before=()):
    """{posted, waiting, left, ready} of one page. before = the news of yesterday's mail that should have gone out by themselves"""
    if page in NEW_PAGES:
        st = _json(repo, f"poster/pcpages_state/{page}.json", {})
        posted = [dict(at=r.get("at"), headline=r.get("headline"), link=r.get("ig") or r.get("fb"), source=r.get("source")) for r in (st.get("posted") or []) + (st.get("news") or [])
                  if (r.get("ig") or r.get("fb")) and since <= (_time(r.get("at")) or since - timedelta(1)) < until]
        found, filed, older = _json(repo, f"poster/pcpages_state/{page}_day.json", {}), [], []
    else:
        posted = [r for r in pr.posted_records(repo, since - timedelta(days=BACK_DAYS), until, since)[0] if r.get("page") == page and not re.search(r"rasipalan|gold", str(r.get("story")), re.I)]
        older = [r for r in posted if (_time(r.get("at")) or since) < since]
        posted = [r for r in posted if (_time(r.get("at")) or since) >= since]
        found, filed = _json(repo, "research_free/archive/day_list.json", {}), filed_rows(repo, since, until)
    data = _json(repo, f"poster/insights/type_score_{page}.json", {})      # owner 2 Jan 2027: the page's own scores
    posted.sort(key=lambda r: str(r.get("at")))
    codes = {r.get("src") or (code(r["source"]) if r.get("source") else "") for r in posted + older} - {""}
    heads = [str(r.get("headline") or "") for r in posted + older]
    heads += [v["t"] for v in found.values() if code(v["u"]) in codes and v.get("t")]      # the paper's own headline of what was posted: a second paper's is nearer to it than ours
    waiting, left = [], []
    filed_codes = {code(u): h for u, h in filed}
    marks_ = {code(v["u"]): v.get("e") or {} for v in found.values()}      # owner 2 Jan 2027: what each report says of its event (research_free/samenews.py)
    told = [{"t": h, "e": marks_.get(r.get("src") or (code(r["source"]) if r.get("source") else ""), {})} for r, h in zip(posted + older, heads)]
    for v in sorted(found.values(), key=lambda v: str(v.get("at"))):
        t = _time(v.get("at"))
        late = code(v["u"]) in before and t and since - timedelta(days=1) <= t < since      # yesterday's mail said that it goes out by itself
        if not t or not (late or since <= t < until) or code(v["u"]) in codes or any(same(v["t"], h) for h in heads):
            continue
        if NO_USE.search(str(v.get("w") or "")) or (not v.get("k") and not v.get("w") and not re.search(r"[\u0B80-\u0BFF]{3}", v["t"])):
            continue
        if str(v.get("w") or "").startswith("twice") or any(one_event(v, x) for x in told):      # a second report of an event that is posted or that is in this list
            continue
        if any(same(v["t"], x["t"]) or one_event(v, x) for x in left + waiting):      # the same news from a second paper
            continue
        written = code(v["u"]) in filed_codes
        r = rated(v["t"], data) or {}
        row = dict(v, topic=topic(v["t"]), care=care(v["t"], v), score=score(v["t"], data), written=written, type=r.get("name"), points=r.get("score"))
        row["why"] = why_not(row)
        (waiting if may_go(row) and not late else left).append(row)
    # the automatic posting still has this many places today: the best news go there, the others are in the list (a news the
    # owner posts by hand is not posted a second time: post.ig_duplicate reads the page)
    day = until.astimezone(IST).date()
    free = max(0, DAY_MAX - sum(1 for r in posted if (_time(r.get("at")) or since).astimezone(IST).date() == day))
    waiting.sort(key=lambda v: (-v["score"], str(v.get("at"))))
    made, unmade = [v for v in waiting if v["written"]], [v for v in waiting if not v["written"]]      # what is written may be held by a rule: it does not take the place of the others
    n = free + SPARE if free else 0
    more = made[free:] + unmade[n:]
    waiting = sorted(made[:free] + unmade[:n], key=lambda v: (-v["score"], str(v.get("at"))))
    left += [v for v in more if not any(same(v["t"], x["t"]) for x in left)]
    ready = []
    for v in made_not_posted(repo, page, since, until, filed) if page not in NEW_PAGES else []:
        if any(same(v["t"], x) for x in heads) or any(same(v["t"], w["t"]) or (v["u"] and code(v["u"]) == code(w["u"])) for w in waiting):
            continue      # posted, or it goes out by itself today
        row = next((x for x in left if same(v["t"], x["t"]) or (v["u"] and code(v["u"]) == code(x["u"]))), None)
        r = rated(v["t"], data) or {}
        ready.append(dict(row or dict(topic=topic(v["t"]), care=care(v["t"]), score=score(v["t"], data), type=r.get("name"), points=r.get("score"), s=""), **{k: v[k] for k in ("t", "files", "video", "caption")}, u=v["u"] or (row or {}).get("u", "")))
        left = [x for x in left if x is not row]
    ready.sort(key=lambda v: -v["score"])
    for v in left + ready:
        v["s"] = paper(v.get("s"))
    left.sort(key=lambda v: (-v["score"], str(v.get("at"))))      # owner 31 Dec, evening: in the order of priority, the category beside each
    for i, v in enumerate(left, 1):
        v["no"] = i
    return dict(posted=posted, waiting=waiting, left=left, ready=ready)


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
   - A suicide news only when the report says that the police have a case, were informed or inquire: headline with உயிரிழப்பு, never how it happened, no note, no name,
     and the line 'Tele-MANAS 14416'.
   - No party politics and no name of a party or a leader (Instagram may block it in India).
4. Run `python poster/make_by_hand.py <the json>` with the Python that has this repository's packages (~/.local/share/n360/venv/bin/python on my computer,
   with CHROME_PATH=/usr/bin/google-chrome). It checks the rules, draws 1 to 3 pages in this page's design and writes caption.txt and first_comment.txt.
   A problem it names: correct the text and run it again. Never switch a check off.
5. Look at every page picture (a cut word, a wrong number, an empty page) and show me the folder.

நான் post செய்யும்போது: AI label ON; கடைசி post-க்குப் பின் 15 நிமிடம் கழித்து; caption.txt-ஐ caption-ஆக, first_comment.txt-ஐ முதல் comment-ஆக (கடைசி வரி 'Ref'-ஐ எடுக்க வேண்டாம்: LINK கேட்பவருக்கு link அனுப்ப அது வேண்டும்)."""


def with_rules(d, repo, page, since, until):
    """owner 2 Jan 2027: the news the rule gate held (poster/rulegate.py) go out of the other lists into their own, each with the rule in Tamil"""
    try:
        import rulegate
        got = _json(repo, "poster/rule_held.json", {})
        key = lambda x: x.get("mark") or (code(x["source"]) if x.get("source") else "")      # noqa: E731 - a private news has only its link's mark in the public file
        rule_of = {key(x): x["rule"] for x in got.values() if key(x) and x.get("rule") in rulegate.RULES and x.get("page") == page
                   and since <= (_time(f"{x.get('day')}T{x.get('at')}") or since - timedelta(1)) < until}

        def told(rule):
            return rulegate.RULES[rule][0] + (". நீங்களும் போட வேண்டாம்" if rule in rulegate.SUBJECT + ("politics",) else ". இதை நீக்கி எழுதினால் மட்டும் போடலாம்")
        out, seen = [], {code(r["source"]) for r in d["posted"] if r.get("source")}
        for k in ("waiting", "left", "ready"):
            stay = []
            for v in d[k]:
                c = code(v["u"]) if v.get("u") else ""
                sub = re.match(r"rule (\w+)", rulegate.title(v["t"]))
                rule = rule_of.pop(c, None) or (sub and sub.group(1))
                (out.append(dict(t=v["t"], u=v.get("u") or "", ta=told(rule))) if rule else stay.append(v))
            d[k] = stay
        for i, v in enumerate(d["left"], 1):
            v["no"] = i
        filed = {code(u): (h, u) for u, h in filed_rows(repo, since, until)} if rule_of else {}
        out += [dict(t=filed.get(c, ("", ""))[0] or "(தலைப்பு இல்லை)", u=filed.get(c, ("", ""))[1] or next((x["source"] for x in got.values() if x.get("source") and key(x) == c), ""), ta=told(r))
                for c, r in rule_of.items() if c not in seen]      # rewritten and posted since: nothing to tell
        d["held"] = out
    except Exception as e:
        pr.log("news held by a rule not listed:", str(e)[:120])
        d["held"] = []
    return d


MONTHLY = ("மாதம் ஒருமுறை பாருங்கள்: Instagram app > Settings > Account Status. 'Unavailable in India' அல்லது சிவப்பு / மஞ்சள் குறி இருந்தால் screenshot எடுத்து வையுங்கள் (இதை code-ஆல் படிக்க முடியாது). "
           "'AI-generated' profile label ON-ல் உள்ளதா என்றும் பாருங்கள்.")


def rules_part(d, until):
    """(text lines, html) of the news held by a rule, and once a month the two things only the owner can look at"""
    text, h = [], ""
    if until.astimezone(IST).day == 1:
        text += ["", MONTHLY]
        h += f"<tr><td style='padding:16px 20px 0'><div style='background:#fff6e5;border-radius:6px;padding:12px;font-size:14px;line-height:1.6'>{E(MONTHLY)}</div></td></tr>"
    if d.get("held"):
        text += ["", "விதிகளை மீறுவதால் POST செய்யாதவை"] + [f"  {v['t']} - {v['ta']}  {v['u']}" for v in d["held"]]
        h += _part(f"⛔ விதிகளை மீறுவதால் post செய்யாதவை ({len(d['held'])})", "Meta, சட்டம், பத்திரிகை விதிகள்.",
                   [_row(i, f"{E(v['t'])}<br><span style='color:#c62828;font-size:13px'>{E(v['ta'])}</span>" + (f"<br><a href='{E(v['u'])}' style='font-size:14px;color:#1a4fa3'>news link</a>" if v["u"] else ""))
                    for i, v in enumerate(d["held"], 1)])
    return text, h


def document(page, repo, d, until):
    day = until.astimezone(IST)
    lines = [f"# {LABEL[page]}: நானே போடும் news ({day:%d-%m-%Y}, மாலை 4 மணி)", "", "## Prompt (இதை முழுவதும் copy செய்து, எண்களை எழுதி அனுப்பவும்)", "", "```text",
             PROMPT.format(label=LABEL[page], repo=repo, page=page, day=f"{day:%Y-%m-%d}"), "```", "", f"## Post ஆகாத news ({len(d['left'])})"]
    lines += ["", "அதிகம் போகும் வாய்ப்பு உள்ளது முதலில்.", ""]
    for v in d["left"]:
        lines.append(f"{v['no']}. [{label(v)}] {v['t']}" + (f"\n   - {v['why']}" if v.get("why") else "") + (f"\n   - ⚠️ {v['care']}" if v["care"] else "") + f"\n   - {v.get('s') or 'Source'}: {v['u']}")
    return "\n".join(lines) + "\n"


RED, GREY = "#D7191F", "#5a6270"


def _chip(v):
    hot = v["topic"] in ("crime", "accident")
    return (f"<span style='background:{'#fde7e9' if hot else '#e8f0fe'};color:{'#b3141a' if hot else '#1a4fa3'};border-radius:4px;padding:2px 7px;font-size:12px'>"
            f"{E(label(v))}</span>")


def _button(label, url, color=RED):
    return f"<a href='{E(url)}' style='display:inline-block;background:{color};color:#fff;text-decoration:none;border-radius:6px;padding:7px 14px;font-size:14px;margin:6px 8px 0 0'>{E(label)}</a>"


def _part(title, note, rows):
    return (f"<tr><td style='padding:22px 20px 0'><div style='font-size:18px;font-weight:bold'>{title}</div>"
            + (f"<div style='font-size:13px;color:{GREY};margin-top:2px'>{note}</div>" if note else "")
            + f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='margin-top:8px'>{''.join(rows)}</table></td></tr>")


def _row(no, body):
    return (f"<tr><td width='30' valign='top' style='padding:10px 0;border-top:1px solid #e8eaee;color:{GREY};font-size:14px'>{no}</td>"
            f"<td valign='top' style='padding:10px 0;border-top:1px solid #e8eaee;font-size:15px;line-height:1.5'>{body}</td></tr>")


def email(page, d, until):
    """(subject, plain text, html): what the owner can do comes first (ready to post, then the list by priority), what is done comes last"""
    day, n, m, w, k = until.astimezone(IST), len(d["posted"]), len(d["left"]), len(d["waiting"]), len(d["ready"])
    subject = f"[{LABEL[page]}] {day:%d %b} 4 PM: {n} posted, {m} not posted" + (f", {k} ready to download" if k else "")
    text = [subject, "", f"நேற்று மாலை 4 முதல் இன்று மாலை 4 வரை. Post ஆனவை {n}, தானாக போகும் {w}, ரெடி {k}, post ஆகாதவை {m}."]
    box = lambda num, name, col: (f"<td width='25%' align='center' style='padding:12px 4px;border:1px solid #e8eaee'><div style='font-size:24px;font-weight:bold;color:{col}'>{num}</div>"      # noqa: E731
                                  f"<div style='font-size:12px;color:{GREY}'>{name}</div></td>")
    h = [f"<div style='background:#f4f5f7;padding:12px 0'><table role='presentation' align='center' width='100%' cellpadding='0' cellspacing='0' style='max-width:640px;margin:0 auto;background:#fff;"
         f"color:#15181d;font-family:Arial,\"Noto Sans Tamil\",sans-serif'><tr><td style='background:{RED};color:#fff;padding:16px 20px'><div style='font-size:22px;font-weight:bold'>{E(LABEL[page])}</div>"
         f"<div style='font-size:14px'>{day:%d-%m-%Y}: நேற்று மாலை 4 முதல் இன்று மாலை 4 வரை</div></td></tr><tr><td style='padding:16px 20px 0'>"
         f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='border-collapse:collapse'><tr>{box(n, 'Post ஆனது', '#1c7c3c')}{box(w, 'தானாக போகும்', '#1a4fa3')}"
         f"{box(k, 'ரெடி, post ஆகல', RED)}{box(m, 'Post ஆகாதது', '#b26a00')}</tr></table></td></tr>"]
    if k:
        text += ["", "ரெடி: DOWNLOAD செய்து அப்படியே போடலாம்"]
        rows = []
        for i, v in enumerate(d["ready"], 1):
            names = ["Video"] if v["video"] and len(v["files"]) == 1 else [("Video" if v["video"] and not x else f"Page {x + (0 if v['video'] else 1)}") for x in range(len(v["files"]))]
            com = first_comment(v)
            text += [f"  {i}. [{label(v)}] {v['t']}"] + [f"     {a}: {u}" for a, u in zip(names, v["files"])] + ["     --- Caption ---", v["caption"], "     --- First comment ---", com, ""]
            pre = "white-space:pre-wrap;background:#f6f7f9;border-radius:6px;padding:10px;margin-top:4px;font-size:13px"
            rows.append(_row(i, f"{_chip(v)} <b>{E(v['t'])}</b><br>" + "".join(_button(f"⬇ {a} download", u) for a, u in zip(names, v["files"]))
                             + f"<div style='font-size:13px;color:{GREY};margin-top:10px'>Caption (copy)</div><div style='{pre}'>{E(v['caption'])}</div>"
                             + f"<div style='font-size:13px;color:{GREY};margin-top:10px'>First comment (copy)</div><div style='{pre}'>{E(com)}</div>"
                             + (f"<div style='color:#c62828;font-size:13px;margin-top:6px'>⚠️ {E(v['care'])}</div>" if v["care"] else "")))
        h.append(_part("🎬 ரெடி: download செய்து அப்படியே போடலாம்", "இன்றைய 15 முடிந்ததால் தானாக போகாது. AI label ON; கடைசி post-க்குப் பின் 15 நிமிடம். Download link 2 நாள் மட்டும் இருக்கும்.", rows))
    text += ["", "POST ஆகாதவை (அதிகம் போகும் வாய்ப்பு உள்ளது முதலில்)"]
    rows = []
    for v in d["left"]:
        hot = "🔥 " if v["no"] <= TOP and v["score"] > -9 else ""
        text.append(f"  {v['no']}. {hot}[{label(v)}] {v['t']}{' - ' + v['why'] if v.get('why') else ''}{' (' + v['care'] + ')' if v['care'] else ''}  {v.get('s') or ''} {v['u']}")
        rows.append(_row(v["no"], f"{hot}{_chip(v)} {E(v['t'])}<br><a href='{E(v['u'])}' style='font-size:14px;color:#1a4fa3'>{E(v.get('s') or 'Source')} - news link</a>"
                         + (f"<div style='color:{GREY};font-size:13px'>{E(v['why'])}</div>" if v.get("why") else "")
                         + (f"<div style='color:#c62828;font-size:13px'>⚠️ {E(v['care'])}</div>" if v["care"] else "")))
    h.append(_part(f"📝 Post ஆகாதவை ({m})", f"அதிகம் போகும் வாய்ப்பு உள்ளது முதலில். 🔥 = முதல் {TOP}. Poster செய்ய: இணைப்பில் உள்ள document-ல் prompt இருக்கு, அதை copy செய்து வேண்டிய எண்களை எழுதுங்கள்.", rows))
    if w:
        text += ["", "தானாக போகும் (நீங்கள் செய்ய வேண்டாம்)"] + [f"  {v['t']}" for v in d["waiting"]]
        h.append(_part(f"🕒 தானாக போகும் ({w})", "நீங்கள் செய்ய வேண்டாம். போகாமல் நின்றால் நாளைய மெயிலில் 'Post ஆகாதவை' பட்டியலில் வரும்.", [_row(i, E(v["t"])) for i, v in enumerate(d["waiting"], 1)]))
    more, part = rules_part(d, until)
    text += more
    h.append(part)
    text += ["", "POST ஆனவை"]
    rows = []
    for i, r in enumerate(d["posted"], 1):
        at, head = pr.ist_time(r.get("at") or ""), str(r.get("headline") or r.get("story") or "")
        text.append(f"  {at}  {head}  {r.get('link') or ''}")
        rows.append(_row(i, f"<span style='color:{GREY};font-size:13px'>{E(at)}</span> {E(head)}" + (f" <a href='{E(r['link'])}' style='color:#1a4fa3'>Instagram</a>" if r.get("link") else "")))
    h.append(_part(f"✅ Post ஆனவை ({n})", "", rows) + "<tr><td style='padding:20px'></td></tr></table></div>")
    return subject, "\n".join(text), "".join(h)


def window(now):
    """(yesterday 4 PM, today 4 PM) IST for a run after 4 PM; a run before 4 PM: until now"""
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
    try:
        auto = json.loads(WAITING.read_text(encoding="utf-8"))
    except Exception:
        auto = {}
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
            d = with_rules(day_of(repo, page, since, until, set(auto.get(page) or ())), repo, page, since, until)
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
            if now.astimezone(IST).hour >= HOUR:      # a mail started by hand earlier does not replace the 4 PM one
                st[page], auto[page] = today, sorted(code(v["u"]) for v in d["waiting"])
                WAITING.write_text(json.dumps(auto, indent=1, sort_keys=True), encoding="utf-8")
            STATE.write_text(json.dumps(st, indent=1, sort_keys=True), encoding="utf-8")
            pr.log("sent:", subject)
        except Exception as e:      # one page never stops the other mails
            failed = 1
            print(f"::error title=4 PM mail::{page}: {type(e).__name__}: {str(e)[:200]}", flush=True)
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
