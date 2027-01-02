"""Collect EVERY Namakkal-district news item from many outlets (Dinamalar list + Google News + Bing News RSS, any extra
listing pages in sources.json), tag each one Rasipuram ('R') or rest-of-district ('N'), merge duplicates reported by several
outlets, and give the owner a full list to analyse. Nothing here writes posts; collect.py ranks and writes the best ones.
Every request is wrapped so one broken outlet never stops the others."""
import datetime, difflib, email.utils, html, json, re, time, urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
import requests
from pathlib import Path as _Here      # noqa: E402
from sys import path as _path      # noqa: E402
_path.append(str(_Here(__file__).resolve().parent.parent / "poster"))
import safeerr      # noqa: E402,F401 - errors without the token (public logs)
import sources as dinamalar

HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "ta-IN,ta;q=0.9,en;q=0.5"}
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

# Rasipuram town + its taluk villages (same list as rules.md) -> posted on Namakkal 360 + Rasipuram 360 (collab)
RASIPURAM = ["ராசிபுரம்", "நாமகிரிப்பேட்டை", "வெண்ணந்தூர்", "புதுச்சத்திரம்", "மெட்டாலா", "ஆயில்பட்டி", "சீராப்பள்ளி",
             "சிங்களாந்தபுரம்", "ஆண்டகளூர்", "அத்தனூர்", "மல்லசமுத்திரம்", "குருக்கபுரம்", "அணைப்பாளையம்", "முத்துக்காளிப்பட்டி",
             "காக்காவேரி", "வடுகம்", "ஆர்.புதுப்பட்டி", "ராசிபுரத்தில்", "ராசிபுரம்",
             # owner 2 Nov: the rest of Rasipuram taluk + the spellings papers use (RN-273 "ஆண்டகலூர் கேட்" went to Namakkal 360)
             "ஆண்டகலூர்", "பிள்ளாநல்லூர்", "பிள்ளாநல்லுார்", "குருசாமிபாளையம்", "முள்ளுக்குறிச்சி", "பட்டணம் பேரூராட்சி"]
# searches that cover the whole district (every taluk and big town)
QUERIES = ["நாமக்கல்", "ராசிபுரம்", "திருச்செங்கோடு", "பரமத்தி வேலூர்", "குமாரபாளையம்", "பள்ளிபாளையம்", "சேந்தமங்கலம்", "கொல்லிமலை",
           "மோகனூர்", "நாமகிரிப்பேட்டை", "வெண்ணந்தூர்", "எருமப்பட்டி", "நாமக்கல் மாவட்டம்", "நாமக்கல் முட்டை விலை",
           # government / TNEB announcements (owner 26 Oct): the newspapers carry the official notices every day
           "நாமக்கல் மின்தடை", "ராசிபுரம் மின்தடை", "திருச்செங்கோடு மின்தடை", "பரமத்தி வேலூர் மின்தடை", "குமாரபாளையம் மின்தடை",
           "நாமக்கல் ஆட்சியர் அறிவிப்பு", "நாமக்கல் மாவட்ட நிர்வாகம்", "நாமக்கல் வேலைவாய்ப்பு முகாம்", "நாமக்கல் ஆட்சேர்ப்பு",
           "நாமக்கல் சிறப்பு முகாம்", "நாமக்கல் குறைதீர் கூட்டம்", "Namakkal power shutdown", "Namakkal collector",
           # 27 Oct cross-check: the other spelling, smaller towns and English reports are searched too
           "இராசிபுரம்", "பரமத்தி", "புதுச்சத்திரம்", "மல்லசமுத்திரம்",
           # owner 2 Nov: Rasipuram taluk villages - their news often does not name Rasipuram (1 Rasipuram candidate vs 76 per round)
           "பிள்ளாநல்லூர்", "ஆர்.புதுப்பட்டி", "அத்தனூர்", "சீராப்பள்ளி", "ஆண்டகளூர்", "சிங்களாந்தபுரம்", "குருசாமிபாளையம்",
           "முள்ளுக்குறிச்சி", "மெட்டாலா", "ஆயில்பட்டி", "பட்டணம் ராசிபுரம்", "கபிலர்மலை", "ஜேடர்பாளையம்", "வேலகவுண்டம்பட்டி", "எலச்சிபாளையம்",
           "Namakkal", "Rasipuram", "Tiruchengode", "Kumarapalayam", "Pallipalayam", "Paramathi Velur", "Kolli Hills",
           # owner 20 Dec: Rasipuram 360 must cover Rasipuram town and its municipality (நகராட்சி) / town panchayat news
           "ராசிபுரம் நகராட்சி", "ராசிபுரம் நகர்மன்ற", "இராசிபுரம் நகராட்சி", "ராசிபுரம் செய்திகள்", "Rasipuram municipality",
           "நாமகிரிப்பேட்டை பேரூராட்சி", "வெண்ணந்தூர் பேரூராட்சி", "பிள்ளாநல்லூர் பேரூராட்சி", "பட்டணம் பேரூராட்சி", "அத்தனூர் பேரூராட்சி"]
# every outlet is also searched on its own (so a channel like News7 Tamil or NDTV Tamil is never missed)
SITES = {"நியூஸ்7 தமிழ்": "news7tamil.live", "என்டிடிவி தமிழ்": "ndtv.com/tamil", "மாலைமலர்": "maalaimalar.com", "தினத்தந்தி": "dailythanthi.com",
         "தினமணி": "dinamani.com", "இந்து தமிழ்": "hindutamil.in", "தினகரன்": "dinakaran.com", "புதிய தலைமுறை": "puthiyathalaimurai.com",
         "விகடன்": "vikatan.com", "பாலிமர்": "polimernews.com", "சமயம் தமிழ்": "tamil.samayam.com",
         "தினமலர்": "dinamalar.com", "DT Next": "dtnext.in", "ஜீ தமிழ்": "zeenews.india.com", "ABP நாடு": "tamil.abplive.com",
         "Oneindia தமிழ்": "tamil.oneindia.com", "நக்கீரன்": "nakkheeran.in", "தினபூமி": "dinaboomi.com", "தமிழ் முரசு": "tamilmurasu.com.sg",
         "The Hindu": "thehindu.com", "New Indian Express": "newindianexpress.com", "Times of India": "timesofindia.indiatimes.com"}
SITE_QUERIES = ["நாமக்கல்", "ராசிபுரம்", "திருச்செங்கோடு", "Namakkal"]      # English for the English papers
OUTLET_WORDS = ["தினமலர்", "தினத்தந்தி", "தினமணி", "மாலைமலர்", "தினகரன்", "இந்து தமிழ்", "தி இந்து", "புதிய தலைமுறை", "நியூஸ்18", "நியூஸ் 18",
                "விகடன்", "ஏபிபி", "சமயம்", "polimer", "பாலிமர்", "தந்தி டிவி", "ஜீ தமிழ்", "நக்கீரன்", "டைம்ஸ்"]


def _get(url, timeout=40, headers=None):
    """owner 2 Nov (review): 38 of 77 articles 'could not be opened' in one round - a server error / timeout is tried again (3 tries)"""
    last = None
    for k in range(3):
        try:
            r = requests.get(url, headers=headers or UA, timeout=timeout, allow_redirects=True)
            r.raise_for_status()
            return r
        except requests.HTTPError as e:
            last = e
            if e.response is not None and e.response.status_code < 500 and e.response.status_code != 429:
                raise      # 403 / 404: trying again does not help
        except (requests.ConnectionError, requests.Timeout) as e:
            last = e
            if k >= 1:
                break      # a server that timed out twice is given up (a round must not wait minutes per link)
        time.sleep(3 * (k + 1))
    raise last


# Namakkal district places (town / taluk / union / well-known villages). A story that names none of them AND names a state-wide or
# another district's place is not Namakkal district news (e.g. "17 districts rain alert", "Chennai yellow alert").
NAMAKKAL_WORDS = ["நாமக்கல்", "ராசிபுரம்", "திருச்செங்கோடு", "பரமத்தி", "குமாரபாளையம்", "பள்ளிபாளையம்", "சேந்தமங்கலம்", "கொல்லிமலை", "மோகனூர்",
                  "நாமகிரிப்பேட்டை", "வெண்ணந்தூர்", "எருமப்பட்டி", "புதுச்சத்திரம்", "கபிலர்மலை", "பாண்டமங்கலம்", "ஜேடர்பாளையம்", "மல்லசமுத்திரம்",
                  "எலச்சிபாளையம்", "வேலகவுண்டம்பட்டி", "நல்லிபாளையம்", "பிள்ளாநல்லூர்", "மெட்டாலா", "ஆயில்பட்டி", "சீராப்பள்ளி", "Namakkal", "Rasipuram",
                  "Tiruchengode", "Kumarapalayam", "Paramathi", "Pallipalayam", "Mohanur", "Sendamangalam", "Kolli"]
OUTSIDE_WORDS = ["தமிழகத்தில்", "தமிழ்நாட்டில்", "மாவட்டங்களில்", "மாவட்டங்களுக்கு", "மாவட்டங்கள்", "தென் மாவட்ட", "டெல்டா", "சென்னை", "மதுரை", "கோவை",
                 "கோயம்புத்தூர்", "திருச்சி", "சேலம்", "ஈரோடு", "திருப்பூர்", "நெல்லை", "தூத்துக்குடி", "வேலூர்", "தஞ்சை", "கடலூர்", "காஞ்சிபுரம்", "புதுச்சேரி",
                 "தமிழக", "இந்தியா", "பிரதமர்", "முதல்வர் ஸ்டாலின்", "விஜய்", "டெல்லி", "கேரளா", "கர்நாடக", "Chennai", "Tamil Nadu"]


# other districts and their towns (Namakkal's neighbours first): a headline that names one of these and no Namakkal place is not ours
OTHER_PLACES = ["சேலம்", "சங்ககிரி", "எடப்பாடி", "ஓமலூர்", "மேட்டூர்", "தம்மம்பட்டி", "கெங்கவல்லி", "வாழப்பாடி", "ஆத்தூர்", "தலைவாசல்", "ஏற்காடு",
                "மல்லூர்", "பனமரத்துப்பட்டி", "ஆட்டையாம்பட்டி", "பவானி", "புகழூர்", "வேலாயுதம்பாளையம்", "மேச்சேரி", "காட்டுப்புத்தூர்",
                "ஈரோடு", "பவானி", "கோபி", "பெருந்துறை", "சத்தியமங்கலம்", "கரூர்", "குளித்தலை", "திருச்சி", "முசிறி", "தொட்டியம்", "துறையூர்", "தர்மபுரி",
                "கிருஷ்ணகிரி", "ஓசூர்", "திருப்பூர்", "உடுமலை", "பல்லடம்", "கோவை", "கோயம்புத்தூர்", "பொள்ளாச்சி", "நீலகிரி", "ஊட்டி", "குன்னூர்",
                "சென்னை", "கோயம்பேடு", "காசிமேடு", "செங்கல்பட்டு", "காஞ்சிபுரம்", "திருவள்ளூர்", "வேலூர் மாவட்ட", "ராணிப்பேட்டை", "திருப்பத்தூர்",
                "திருவண்ணாமலை", "விழுப்புரம்", "கள்ளக்குறிச்சி", "கடலூர்", "பெரம்பலூர்", "அரியலூர்", "தஞ்சா", "திருவாரூர்", "நாகை", "நாகப்பட்டினம்",
                "மயிலாடுதுறை", "புதுக்கோட்டை", "சிவகங்கை", "ராமநாதபுரம்", "மதுரை", "தேனி", "திண்டுக்கல்", "விருதுநகர்", "தூத்துக்குடி",
                "திருநெல்வேலி", "நெல்லை", "தென்காசி", "கன்னியாகுமரி", "நாகர்கோவில்", "புதுச்சேரி", "பெங்களூரு", "கேரளா", "கர்நாடக"]
STATE_WIDE = ["TN Rain", "Tamil Nadu", "தமிழகம்", "தமிழ்நாடு", "புயல் எதிரொலி", "புயல் எச்சரிக்கை", "தீவிர புயல்", "புயல் உருவாக", "வங்கக்கடலில்", "அரபிக்கடலில்"]


def _forms(w):
    """a place name and the forms it takes before a Tamil ending: திருவாரூர் -> திருவாரூரில், சேலம் -> சேலத்தில்"""
    out = [w]
    if w.endswith("\u0bcd") and len(w) > 3:
        out.append(w[:-1])
    if w.endswith("ம்") and len(w) > 3:
        out.append(w[:-2] + "த்")
    if w.endswith("டு") and len(w) > 3:      # ஏற்காடு -> ஏற்காட்டில், திருச்செங்கோடு -> திருச்செங்கோட்டில்
        out.append(w[:-1] + "்ட")
    return out


OTHER_EN = ["salem", "yercaud", "erode", "ooty", "nilgiris", "coimbatore", "chennai", "madurai", "trichy", "tiruchirappalli", "tiruvarur",
            "udumalai", "tiruppur", "karur", "dharmapuri", "krishnagiri", "hosur", "vellore", "thanjavur", "kanniyakumari", "kanyakumari",
            "tirunelveli", "thoothukudi", "puducherry", "bengaluru", "kerala", "karnataka"]


DINAMANI_ELSEWHERE = ("thiruvallur|tiruvallur|chennai|kancheepuram|kanchipuram|chengalpattu|vellore|tiruvannamalai|villupuram|viluppuram|cuddalore|"
                      "thanjavur|tiruvarur|thiruvarur|nagapattinam|mayiladuthurai|pudukkottai|sivagangai|ramanathapuram|virudhunagar|tirunelveli|"
                      "tenkasi|thoothukudi|tuticorin|kanyakumari|nagercoil|theni|dindigul|dharmapuri|krishnagiri|nilgiris|perambalur|ariyalur|"
                      "tirupathur|tirupattur|puducherry")


def url_district(url):
    """the district a newspaper filed the article under, read from its link ('' when the link does not say)"""
    u = (url or "").lower()
    for pat in (r"district-news-([a-z]+)", r"/edition-[a-z]+/([a-z]+)/", r"dinakaran\.com/district/([a-z]+)[-_/]", r"tamil\.oneindia\.com/news/([a-z]+)/",
                r"/districts?/([a-z]+)[-_/]", r"/news/district/([a-z]+)",
                r"dinamani\.com/(" + DINAMANI_ELSEWHERE + r")/\d{4}/"):      # owner 29 Dec: a lorry at Tiruttani came to Salem 360 (RN-1118)
        m = re.search(pat, u)
        if m:
            return m.group(1)
    return ""


NON_NEWS = ("weekly-supplements", "/tidbits", "/tit-bits", "/health-tip", "/beauty-tip", "/cinema", "/entertainment", "/lifestyle", "/recipe", "/food/", "/health/", "/technology", "/tech/",
            "/astrology", "/photogallery", "/videos/", "/video/", "/sports/", "/world/", "/national/", "/trending/", "/web-stories")


LISTING = re.compile(r"/(topic|topics|tag|tags|author|authors|search)/|/page-?\d+(/|$)|[?&]page=\d", re.I)


def is_listing(url):
    """a topic / tag / author / search page lists many stories from everywhere - it is not one news article
    (29 Oct RN-194: tamil.abplive.com/topic/missing-girl/page-2 gave a Panruti (Cuddalore) story to Namakkal 360)"""
    return bool(LISTING.search(url or ""))


def local_ok(url, title):
    """the link and headline allow this to be Namakkal-district news: not filed under another district, not a supplement / cinema / recipe
    page, no other district or state-wide wording in the headline - unless the headline itself names a Namakkal-district place"""
    if is_listing(url):
        return False
    if other_district(title):
        return False
    if has_place(title):
        return True
    d = url_district(url)
    if d and d != "namakkal":
        return False
    return not any(s in (url or "").lower() for s in NON_NEWS)


def other_district(title):
    """headline names another district / town / the whole state and no Namakkal-district place"""
    t = re.sub(r"பழனி\s*(?:ச்)?சாமி", " ", title or "")      # owner 23 Nov: Palaniswami is a person (EPS, K.C. Palaniswami), not the town Palani
    low = t.lower()
    return not has_place(t) and (any(_word_start(f, t) for w in OTHER_PLACES for f in _forms(w)) or any(w in t for w in STATE_WIDE)
                                 or any(re.search(r"\b" + w + r"\b", low) for w in OTHER_EN))


# these headlines are never Namakkal-district news, even when Namakkal is one name in a long list
ALWAYS_OUTSIDE = ["மாவட்டங்களில்", "மாவட்டங்களுக்கு", "மாவட்டங்கள்", "தமிழகத்தில்", "தமிழ்நாட்டில்", "தமிழகம் முழுவதும்", "மாநிலம் முழுவதும்",
                  "மத்தியப் பிரதேச", "மத்திய பிரதேச"]
# national and election politics: outside only when the headline names no place of ours - a by-election in our own constituency, the Prime
# Minister's visit or a court order about our town is local news (owner 29 Dec: political news is posted too, none is missed)
POLITICS_OUTSIDE = ["ராஜ்யசபா", "மாநிலங்களவை", "பிரதமர்", "இடைத்தேர்தல்", "தேர்தல் ஆணையம்", "உச்ச நீதிமன்றம்"]
# weather forecasts / alerts are not local reporting
WEATHER_FORECAST = ["மழை எச்சரிக்கை", "மஞ்சள் எச்சரிக்கை", "ஆரஞ்சு எச்சரிக்கை", "சிவப்பு எச்சரிக்கை", "வானிலை", "ரெட் அலர்ட்", "ஆரஞ்சு அலர்ட்", "மஞ்சள் அலர்ட்", "மழைக்கு வாய்ப்பு", "மழை பெய்ய வாய்ப்பு",
                    "கனமழை பெய்யும்", "கனமழைக்கு வாய்ப்பு", "காற்றழுத்த", "புயல் உருவாக", "வளிமண்டல", "பள்ளிகளுக்கு விடுமுறை"]


# places next to Rasipuram: used for the Rasipuram page only when Rasipuram town itself has less than a round's worth of news
RASI_NEAR = ["சேந்தமங்கலம்", "எருமப்பட்டி", "புதுச்சத்திரம்", "பட்டணம்", "ஆர்.புதுப்பட்டி", "முள்ளுக்குறிச்சி", "மோகனூர்", "ஆத்தூர்", "கொல்லிமலை"]


# Tamil joins a place name to its ending (சேந்தமங்கலம் -> சேந்தமங்கலத்தில், திருச்செங்கோடு -> திருச்செங்கோட்டில்), so match the stems too
PLACE_STEMS = [w[:-1] if w.endswith("ம்") else w for w in NAMAKKAL_WORDS if not w.isascii()] + [
    "திருச்செங்கோட்", "ராசிபுரத்", "இராசிபுரத்", "இராசிபுர", "குமாரபாளையத்", "பள்ளிபாளையத்", "ப.வேலூ", "ப.வேலு", "பொத்தனூ", "பொத்தனு", "தும்மங்குறிச்சி", "பேளுக்குறிச்சி",
    "தலைமலை", "கபிலக்குறிச்சி", "அணியாபுரம்", "ஆண்டகளூர்", "பிள்ளாநல்லுார்", "பரமத்தி", "சீராப்பள்ளி", "மல்லசமுத்திர", "நாமகிரிப்பேட்", "வெண்ணந்துார்",
    "பள்ளிப்பாளைய", "குமாரப்பாளைய", "எலச்சிப்பாளைய", "கொக்கராயன்பேட்"]      # 29 Oct: spellings with ப் (பள்ளிப்பாளையம்) were not found


def _stem_forms(w):
    """a Tamil place name and the stem it keeps before an ending (மோகனூர் -> மோகனூரில், சேந்தமங்கலம் -> சேந்தமங்கலத்தில்),
    plus the old print spelling some outlets use (மோகனுார்) - the same rule as the Coimbatore copy"""
    if w.endswith("ம்") and len(w) > 4:
        st = w[:-2]
    elif w.endswith(("\u0bcd", "\u0bc1")) and len(w) > 3:
        st = w[:-1]
    else:
        st = w
    return list(dict.fromkeys([st, st.replace("\u0bc2", "\u0bc1\u0bbe")]))


# owner 2 Nov (review): 'மோகனூரில்', 'பிள்ளாநல்லூரில்', 'வெண்ணந்தூரில்' were not recognised as Namakkal places
PLACE_STEMS += [f for w in NAMAKKAL_WORDS + RASIPURAM if not w.isascii() for f in _stem_forms(w) if len(f) >= 5 and f not in PLACE_STEMS]


# owner 26 Oct (final): ONLY Namakkal-district news - no towns outside the district (the nearby-area lists were removed)
NEAR_RASIPURAM, NEAR_NAMAKKAL = [], []


def _word_start(f, t):
    """owner 14 Dec (Karur: சின்னதாராபுரம் is not Dharapuram): the place name starts a word (or follows கீழ் / மேல் / புது ...), never the middle of a longer name"""
    i = t.find(f)
    while i >= 0:
        if i == 0 or not re.match(r"[\u0B80-\u0BFF]", t[i - 1]) or t[:i].endswith(_PRE_OK):
            return True
        i = t.find(f, i + 1)
    return False


_PRE_OK = ("கீழ்", "மேல்", "கீழ", "மேல", "புது", "பழைய", "தென்", "வட", "மில்")      # சின்ன / பெரிய are NOT here: சின்னதாராபுரம் is not தாராபுரம்
_SFX = ("்", "ு", "ார்", "ார", "ம்", "த்", "ில்", "ின்", "ிலிருந்து", "ிற்கு", "ிலுள்ள", "ை", "ுக்கு", "ுடன்", "ால்", "ாவ", "ோடு", "ொடு", "ே", "ோ", "ும்", "உம்",
        "யில்", "யின்", "யை", "யிலிருந்து", "யிலுள்ள", "க்கு", "ப்", "ச்", "ட்", "ற்", "ய்", "ந்", "ன்", "ுள்ள", "ர்")


def _stem_in(stem, t):
    """owner 14 Dec (Karur RN-558, a trough 'தொட்டியின்' matched the stem of Thottiyam): a place stem counts only at the start of a word and
    followed by a proper ending of the place name (a name ending in ம் takes ம் / த்த..., never ின்)"""
    if not stem:
        return False
    mt = None
    i = t.find(stem)
    while i >= 0:
        if stem.startswith("பரமத்") and re.search(r"(?<![\u0B80-\u0BFF])க\.\s*$", t[:i]):      # owner 14 Dec: க.பரமத்தி is Karur's, not Paramathi Velur
            i = t.find(stem, i + 1)
            continue
        if i == 0 or not re.match(r"[\u0B80-\u0BFF]", t[i - 1]) or t[:i].endswith(_PRE_OK):
            j = k = i + len(stem)
            while k < len(t) and re.match(r"[\u0B80-\u0BFF]", t[k]):
                k += 1
            rest = t[j:k]
            if not rest:
                return True
            if mt is None:
                ws = {_place_norm(x) for n, v in globals().items() if n.endswith(("_WORDS", "TOWNS", "RASIPURAM")) and isinstance(v, list) for x in v if isinstance(x, str)}
                mt = (_place_norm(stem) + "ம்") in ws
            if mt:
                if rest.startswith(("ம்", "த்")):
                    return True
            elif rest.startswith(_SFX) or (stem.endswith("்") and len(stem) > 2 and rest.startswith(stem[-2])):      # திருச்செங்கோட் + டில்
                return True
        i = t.find(stem, i + 1)
    return False


def has_place(text):
    t = re.sub(r"நாமக்கல்\s*கவிஞர்(?:\s*மாளிகை\S*)?", " ", text or "")      # owner 29 Dec: the poet, and the Secretariat building in Chennai named after him
    return (any(_stem_in(w, t) for w in PLACE_STEMS) or any(w in t for w in NAMAKKAL_WORDS if w.isascii())
            or any(w[:-1] in t if w.endswith("ர்") else w in t for w in NEAR_RASIPURAM + NEAR_NAMAKKAL))


def written_elsewhere(headline, script):
    """a written story whose headline names no Namakkal-district place and whose first two sentences name another district / town /
    the whole state is not Namakkal news (29 Oct RN-195: Erode onion prices at Punjai Puliyampatti; earlier Sankagiri, Attur, Pollachi)"""
    try:      # owner 29 Dec: a town name two districts share (Narasingapuram, Puduchatram, Kolathur) - the first lines say whose it is
        import samename
        why = samename.elsewhere(headline or "", script or "")
        if why:
            return why
    except Exception:
        pass
    if has_place(headline or ""):
        return ""
    body = re.sub(r"மேலும் செய்திகளுக்கு.*$", "", script or "")
    first2 = " ".join(re.split(r"(?<=[.!?])\s+", body.strip())[:2])
    if first2 and other_district(first2):
        return "not Namakkal district news (the story's first lines name another place and no Namakkal place)"
    return ""


def outside_district(text, via=""):
    """True when the headline is clearly NOT Namakkal-district news: state-wide / multi-district / national news, weather forecasts, or a headline
    that names another place and none of ours. A headline that names no place at all is KEPT (many local reports omit it) - the article itself
    is checked for a Namakkal place before anything is written (collect.py)."""
    text = text or ""
    if any(w in text for w in POLITICS_OUTSIDE) and not has_place(text):
        return True
    if any(w in text for w in ALWAYS_OUTSIDE) or any(w in text for w in WEATHER_FORECAST):
        return True
    if has_place(text):
        return False
    if via == "dinamalar-list":
        return False
    if "முட்டை" in text and any(w in text for w in ("விலை", "கொள்முதல்")):
        return False          # Namakkal is the egg-price centre; the daily rate is local news
    return any(w in text for w in OUTSIDE_WORDS)


def area_of(text, default="N"):
    """owner 2 Nov: 'புதுச்சத்திரத்தில்', 'குருசாமிபாளையத்தில்' were missed (the old stem cut only the last letter of a -ம் name)"""
    t = _place_norm(text or "")
    forms = lambda k: [k] + [f for f in _stem_forms(k) if len(f) >= 5]      # 'வடுக' (4 letters) would catch வடுகப்பட்டி of other districts
    return "R" if any(_place_norm(f) in t for k in RASIPURAM + NEAR_RASIPURAM for f in forms(k)) else default


def area_of_story(title, lead):
    """Rasipuram page when the HEADLINE names Rasipuram or a place around it, or (headline names no place) the opening lines do.
    District-wide news ("நாமக்கல் மாவட்டத்தில் ...") that only lists Rasipuram among the taluks stays on the Namakkal page."""
    if area_of(title or "") == "R":
        return "R"
    if "மாவட்ட" in (title or "") or has_place(title or ""):
        return "N"
    return area_of((lead or "")[:250])


def _clean_title(t):
    t = html.unescape(t or "").strip()
    return re.sub(r"\s+[-|–]\s+[^-|–]{2,40}$", "", t).strip()      # drop the " - outlet" suffix of RSS titles


def _outlet(t, fallback=""):
    m = re.search(r"\s[-|–]\s+([^-|–]{2,40})$", html.unescape(t or ""))
    return (m.group(1).strip() if m else fallback) or fallback


def _parse_pub(s):
    try:
        return email.utils.parsedate_to_datetime(s).astimezone(IST).isoformat()
    except Exception:
        return ""


_GMETA = {}      # google news link -> (headline, publisher site) of this run


def _from_google_raw(q):
    url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:2d") + "&hl=ta&gl=IN&ceid=IN:ta"
    root = ET.fromstring(_get(url).content)
    out = []
    for it in root.iter("item"):
        title = it.findtext("title") or ""
        src = it.find("source")
        out.append({"key": it.findtext("guid") or it.findtext("link"), "url": it.findtext("link"), "title": _clean_title(title),
                    "source": (src.text if src is not None and src.text else _outlet(title, "Google News")), "published": _parse_pub(it.findtext("pubDate") or ""),
                    "via": "google", "query": q, "snippet": re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))[:300]})
    for x in out:      # owner 24 Nov: kept so resolve() can find the article on Bing when Google refuses the decoder (429)
        _GMETA[x.get("url") or ""] = (x.get("title") or "", x.get("site") or "")
    return out


_GCB = {"fails": 0, "until": 0.0}      # owner 14 Dec: Google News RSS answered 503 to all 48 power-cut searches (33-minute run) - after 3 failures in a row it is left alone for 10 minutes


def from_google(q):
    if time.time() < _GCB["until"]:
        raise RuntimeError("Google News RSS paused (3 failures in a row) - skipped")
    try:
        r = _from_google_raw(q)
    except (requests.ConnectionError, requests.Timeout) as e:
        _GCB["fails"] += 1
        if _GCB["fails"] >= 3:
            _GCB["until"] = time.time() + 600
        raise
    except requests.HTTPError as e:
        code = getattr(e.response, "status_code", 0) or 0
        if code >= 500 or code == 429:
            _GCB["fails"] += 1
            if _GCB["fails"] >= 3:
                _GCB["until"] = time.time() + 600
        raise
    _GCB["fails"] = 0
    return r


def from_bing(q):
    url = "https://www.bing.com/news/search?q=" + urllib.parse.quote(q) + "&format=rss&setmkt=ta-IN&qft=sortbydate%3d%221%22"
    root = ET.fromstring(_get(url).content)
    out = []
    for it in root.iter("item"):
        link = it.findtext("link") or ""
        real = urllib.parse.parse_qs(urllib.parse.urlparse(link).query).get("url", [link])[0]
        title = it.findtext("title") or ""
        src = [e.text for e in it if e.tag.lower().endswith("source")]
        out.append({"key": real, "url": real, "title": _clean_title(title), "source": (src[0] if src else _outlet(title, "Bing News")),
                    "published": _parse_pub(it.findtext("pubDate") or ""), "via": "bing", "query": q,
                    "snippet": re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))[:300]})
    return out


def from_dinamalar_list():
    out = []
    for u in dinamalar.candidate_links(60):
        out.append({"key": u, "url": u, "title": "", "source": "தினமலர்", "published": "", "via": "dinamalar-list", "query": "district list", "snippet": ""})
    return out


def from_listing(cfg):
    """extra outlet pages from sources.json: {"name","url","link_regex"} -> article links (the article page gives title/date/text)"""
    h = _get(cfg["url"]).text
    base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(cfg["url"]))
    seen, out = set(), []
    for m in re.finditer(cfg.get("link_regex", r'href="([^"#?]+/\d{5,}[^"]*)"'), h):
        u = urllib.parse.urljoin(base, m.group(1))
        if u not in seen:
            seen.add(u)
            out.append({"key": u, "url": u, "title": "", "source": cfg["name"], "published": "", "via": "listing", "query": cfg["url"], "snippet": ""})
    return out[: cfg.get("limit", 30)]


def collect(log):
    """every item from every source, merged. Returns a list of dicts (see keys above + area, mentions, outlets)."""
    items = []

    def add(fn, *a, label=""):
        try:
            got = fn(*a)
            log.append(f"source {label or fn.__name__}: {len(got)} items")
            items.extend(got)
        except Exception as e:
            log.append(f"source {label or fn.__name__} FAILED: {str(e)[:120]}")
    add(from_dinamalar_list, label="dinamalar list")
    add(from_dinamalar_siblings, label="dinamalar neighbour lists")      # owner 13 Dec: our news filed on a neighbour district's page
    for q in QUERIES:
        add(from_google, q, label=f"google '{q}'")
        add(from_bing, q, label=f"bing '{q}'")
    for name, dom in SITES.items():
        for q in SITE_QUERIES:
            add(from_google, f"{q} site:{dom}", label=f"google {name} '{q}'")
            add(from_bing, f"{q} site:{dom}", label=f"bing {name} '{q}'")
    def from_sitemaps():      # owner 28 Dec: the papers' own news sitemaps (every news of two days, with its headline)
        import sitemaps
        return sitemaps.items(lambda title, url: has_place(title) and not other_district(title), log)
    add(from_sitemaps, label="news sitemaps")
    try:
        for cfg in json.loads((HERE / "sources.json").read_text(encoding="utf-8")):
            add(from_listing, cfg, label=cfg["name"])
    except FileNotFoundError:
        pass
    # owner 3 Dec: News18 Tamil is not working (its pages answer 403 Forbidden) - its items are dropped, never opened or retried
    items = [it for it in items if "news18.com" not in str(it.get("url") or "")]
    # merge: same URL or very similar headline = one story reported by several outlets
    merged = []
    for it in items:
        if not it.get("key"):
            continue
        hit = None
        for m in merged:
            if m["key"] == it["key"] or m["url"] == it["url"]:
                hit = m
                break
            if it["title"] and m["title"] and difflib.SequenceMatcher(None, it["title"], m["title"]).ratio() > 0.62:
                hit = m
                break
        if hit:
            hit["outlets"].add(it["source"])
            hit["alts"].append(it["url"])
            if not hit["title"] and it["title"]:
                hit["title"] = it["title"]
            if not hit["published"] and it["published"]:
                hit["published"] = it["published"]
            if len(it.get("snippet", "")) > len(hit.get("snippet", "")):
                hit["snippet"] = it["snippet"]
            if it["via"] == "dinamalar-list" or (it["via"] == "bing" and hit["via"] == "google"):
                hit["url"] = it["url"]          # prefer a direct publisher link
                hit["via"] = it["via"]
        else:
            it = dict(it)
            it["outlets"] = {it["source"]}
            it["alts"] = [it["url"]]
            merged.append(it)
    for m in merged:
        m["mentions"] = len(m["outlets"])
        m["area"] = area_of(m["title"] + " " + m.get("snippet", ""))
        m["outlets"] = sorted(m["outlets"])
    log.append(f"all sources: {len(items)} items -> {len(merged)} different news ({sum(1 for m in merged if m['area'] == 'R')} Rasipuram)")
    return merged


# ---------------------------------------------------------------- article text
def resolve(url):
    """Google News links are redirects; turn one into the publisher's page (needs the googlenewsdecoder package)."""
    if "news.google.com" not in url:
        return url
    err = ""
    for attempt in range(3):      # the decoder is rate-limited when many links come at once: pause and try again
        try:
            from googlenewsdecoder import gnewsdecoder
            r = gnewsdecoder(url, interval=2)
            if (r.get("success") or r.get("status")) and r.get("decoded_url"):      # 0.2.x answers "success", older versions "status"
                return r["decoded_url"]
            err = str(r.get("message") or "no decoded url")[:80]
        except Exception as e:
            err = f"decoder: {str(e)[:70]}"
        time.sleep(6 * (attempt + 1))
    try:
        final = _get(url, timeout=30).url
        if "news.google.com" not in final:
            return final
        raise RuntimeError("google page, not the article")
    except Exception as e:
        via = _bing_same_article(url)      # owner 24 Nov: Google refused the decoder (429) - the same headline on Bing gives the real link
        if via:
            return via
        raise RuntimeError(f"google news link not decoded ({err}; {str(e)[:60]})")


def _bing_same_article(gurl):
    """the publisher's own link for a Google News item, found by its exact headline on Bing (same newspaper only); '' when not found"""
    import difflib
    title, site = _GMETA.get(gurl, ("", ""))
    dom = urllib.parse.urlparse(site).netloc.replace("www.", "") if site else ""
    if not title or not dom:
        return ""
    try:
        for x in from_bing(f"{title} site:{dom}"):
            u = x.get("url") or ""
            if dom in u and difflib.SequenceMatcher(None, title, x.get("title") or "").ratio() >= 0.6:
                return u
    except Exception:
        pass
    try:      # owner 27 Nov evening: not found on that paper (Namakkal's egg-price news was lost 10 times to Google's 403): the same
        # headline at ANOTHER of our trusted outlets - a near-identical headline (ratio >= 0.75) is the same news
        trusted = set(SITES.values())
        for x in from_bing(title):
            u = x.get("url") or ""
            host = urllib.parse.urlparse(u).netloc.replace("www.", "")
            if any(host == d or host.endswith("." + d) for d in trusted) and \
                    difflib.SequenceMatcher(None, title, x.get("title") or "").ratio() >= 0.75:
                return u
    except Exception:
        pass
    return ""


# owner 13 Nov: the daily STATE-WIDE power-cut lists (News18, ABP Live, Samayam: "தமிழகத்தில் நாளை மின்தடை ...") name the areas
# district by district - Namakkal's cuts are often printed ONLY there (12 Nov: "நாமக்கல்: சமயசங்கிலி, ஆலையபட்டி, பருத்திப்பள்ளி").
# Such a link carries SECTION_MARK (research_free/powercut.py adds it); reading it gives only the intro (date, hours) + OUR district's part.
SECTION_MARK = "#district-section"
SECTION_NAMES = ("நாமக்கல்",)
TN_DISTRICTS = ("அரியலூர்", "செங்கல்பட்டு", "சென்னை", "கோவை", "கோயம்புத்தூர்", "கடலூர்", "தருமபுரி", "தர்மபுரி", "திண்டுக்கல்", "ஈரோடு",
                "கள்ளக்குறிச்சி", "காஞ்சிபுரம்", "கன்னியாகுமரி", "கரூர்", "கிருஷ்ணகிரி", "மதுரை", "மயிலாடுதுறை", "நாகப்பட்டினம்", "நாகை",
                "நாமக்கல்", "நீலகிரி", "உதகை", "பெரம்பலூர்", "புதுக்கோட்டை", "ராமநாதபுரம்", "ராணிப்பேட்டை", "சேலம்", "சிவகங்கை", "தென்காசி",
                "தஞ்சாவூர்", "தஞ்சை", "தேனி", "தூத்துக்குடி", "திருச்சி", "திருச்சிராப்பள்ளி", "திருநெல்வேலி", "நெல்லை", "திருப்பத்தூர்",
                "திருப்பூர்", "திருவள்ளூர்", "திருவண்ணாமலை", "திருவாரூர்", "வேலூர்", "விழுப்புரம்", "விருதுநகர்", "புதுச்சேரி")
_SECTION_HEAD = re.compile(r'(?:^|(?<=[\s.,;:|>\-–"]))(' + "|".join(sorted(TN_DISTRICTS, key=len, reverse=True)) +
                           r')(?:\s*/\s*[^\s":,.]+)?'      # Samayam: "கோவை/மெட்ரோ மின் தடை பகுதிகள்":- "..."
                           r'(?:\s*(?:மாவட்டத்தில்|மாவட்டம்)\s*(?:பகுதிகள்)?\s*[:\-–]?|\s*(?:மின்\s*தடை|மின்தடை|மின்வெட்டு)?\s*(?:பகுதிகள்)?\s*"?\s*[:\-–])')


def _hours_in(text):
    """True when a text gives the cut's time ('காலை 9 மணி முதல் மாலை 4 மணி வரை', 'காலை 10 – மாலை 3', '9 am to 5 pm')"""
    try:
        import sys as _s
        p = str(Path(__file__).resolve().parent.parent / "poster")
        if p not in _s.path:
            _s.path.append(p)
        import freshness
        return any(freshness.cut_window(text or ""))
    except Exception:
        return bool(re.search(r"\d\s*(?:மணி|முதல்)", text or ""))


def _list_day(text, published=""):
    """the cut day (iso) a state-wide list is for ('நாளை (15.12.2026)', 'டிசம்பர் 15') - '' when unknown"""
    try:
        import sys as _s
        p = str(Path(__file__).resolve().parent.parent / "poster")
        if p not in _s.path:
            _s.path.append(p)
        import cutdate
        d, _ = cutdate.text_cut_day(text, published)
        return d.isoformat() if d else ""
    except Exception:
        return ""


def _paper_hours(day, areas):
    """owner 14 Dec (Samayam's district lists print no hours - such a cut posted without its time line): {hours: [areas]} - the hours
    the district papers' own notices of that cut day print for these areas, from the power-cut check's list (archive/powercut_state.json,
    committed: the post run's fact check reads the same file - no paper is opened here). A notice (or one substation of it) counts only
    when 2+ of the areas are in it (the one area of a 1-area list). Papers in the power-cut check's order; the first one wins."""
    if not day or not areas:
        return {}
    try:
        st = json.loads((Path(__file__).resolve().parent / "archive" / "powercut_state.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    try:
        import powercut
        rank = powercut.site_rank
    except Exception:
        rank = lambda u: 9
    canon = lambda x: places_in(x) or {_place_norm(str(x)).strip()}
    notes = sorted((v for v in (st.get("done") or {}).values()
                    if day in [str(v.get("cut_day") or "")] + [str(x) for x in v.get("days") or []] and SECTION_MARK not in str(v.get("url") or "")),
                   key=lambda v: rank(str(v.get("url") or "")))
    left = [a for a in dict.fromkeys(x.strip(' ."') for x in areas) if len(a) >= 3]
    got = {}
    for v in notes:
        parts = ([(sb.get("hours") or v.get("hours"), sb.get("areas") or []) for sb in v.get("subs") or [] if str(sb.get("day") or day) == day]
                 or [(v.get("hours"), v.get("areas") or [])])
        for hrs, ars in parts:
            if not hrs or not left:
                continue
            keys = set().union(*[canon(a) for a in ars]) if ars else set()
            hit = [a for a in left if canon(a) & keys]
            if len(hit) >= min(2, len(left)):
                got.setdefault(str(hrs), []).extend(hit)
                left = [a for a in left if a not in hit]
    return got


def _synopsis(url):
    """the page's own summary line (og:description / description) - Samayam prints the state-wide hours only there"""
    try:
        h = _get(url, timeout=20).text
        m = re.search(r'(?:property="og:description"|name="description")\s+content="([^"]+)"', h)
        return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""
    except Exception:
        return ""


def district_section(url, names=None):
    """the article at url (a state-wide power-cut list) cut down to its intro (date, hours) and the part about OUR district.
    No such part -> the original title with an empty text (the power-cut check then refuses it as 'not this district')."""
    names = names or SECTION_NAMES
    base = url.split("#")[0]
    art = article_any(base)
    text = re.sub(r"[ \t]+", " ", art.get("text") or "")
    heads = list(_SECTION_HEAD.finditer(text))
    own = [m for m in heads if m.group(1) in names]
    if not own:
        return dict(art, url=url, text="")
    m = own[0]
    parts = []      # every part about our district (Samayam splits one district: "கோவை/மெட்ரோ", "கோவை/வடக்கு")
    for h in own:
        nxt = next((x.start() for x in heads if x.start() > h.end()), len(text))
        p = text[h.end():min(nxt, h.end() + 700)].strip(' .,:;-–"\n')
        if p and p not in parts:
            parts.append(p)
    part = "; ".join(parts)
    first = heads[0].start() if heads else 0
    intro = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text[:first]) if s.strip()]
    others = [d for d in TN_DISTRICTS if d not in names]
    intro = " ".join(s for s in intro if ("மணி" in s or "பராமரிப்பு" in s) and not any(d in s for d in others))[:400]
    title = art.get("title") or ""
    when = re.search(r"நாளை\s*(?:\(|மறுநாள்)?\s*\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4}\)?|\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4}|நாளை", title)
    areas = [x.strip(' "') for x in re.split(r"[,،;]\s*", part)]
    name = m.group(1)
    new_title = f"{name} மாவட்டத்தில் {when.group(0) if when else 'நாளை'} மின்தடை: {', '.join(a.strip() for a in areas[:4] if a.strip())}"
    # owner 14 Dec (the power-cut format needs the time line; Samayam's lists print no hours in the body): 1) the hours of the same areas
    # from the district papers' own notices of that day (the power-cut check's list); 2) else the page's own summary line. Never holds a
    # power cut: no hours found = the list as before
    extra = ""
    if not _hours_in(intro + " " + part):
        try:
            got = _paper_hours(_list_day(title + " " + text[:300], art.get("published") or ""), areas)
        except Exception as e:
            print("power-cut hours from the papers skipped:", str(e)[:120])
            got = {}
        extra = " ".join(f"{', '.join(a)} ஆகிய பகுதிகளில் {h} மின்தடை (மின்வாரிய அறிவிப்பு)." for h, a in got.items())
        if got:
            print("power-cut hours from the papers:", "; ".join(f"{h}: {len(a)} areas" for h, a in got.items()))
        else:
            desc = _synopsis(base)
            if _hours_in(desc) and not any(d in desc for d in others):
                intro = (desc + " " + intro).strip()
    body = (intro + "\n" if intro else "") + f"{name} மாவட்டம் - மின்தடை ஏற்படும் பகுதிகள்: {part}." + ("\n" + extra if extra else "")
    return dict(art, url=url, title=new_title[:200], text=body)


# owner 11 Dec: News18 Tamil prints power cuts as PHOTO GALLERIES (tamil.news18.com/photogallery/<district>/...) - the notice is in the
# photo captions, often the same caption twice. The text is the captions in order, each once.
CAPTION_KEY = re.compile(r"caption|description", re.I)


def _plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()


def _tamil_len(s):
    return len(re.findall(r"[஀-௿]", s or ""))


def _caption_lists(o, out):
    """every list of 2+ dicts that carry a caption - the gallery's photos (a list of related stories has headlines, not captions)"""
    if isinstance(o, dict):
        for v in o.values():
            _caption_lists(v, out)
    elif isinstance(o, list):
        caps = [next((_plain(d[k]) for k in d if CAPTION_KEY.search(str(k)) and isinstance(d[k], str) and _tamil_len(_plain(d[k])) >= 15), "")
                for d in o if isinstance(d, dict)]
        caps = [c for c in caps if c]
        if len(caps) >= 2:
            out.append(caps)
        for v in o:
            _caption_lists(v, out)


def unique_lines(lines):
    """each caption once: an exact repeat, or a caption already inside a longer one, is dropped (order kept)"""
    out = []
    for c in lines:
        k = re.sub(r"[^\w\u0B80-\u0BFF]+", "", c)
        if not k or any(k in re.sub(r"[^\w\u0B80-\u0BFF]+", "", o) for o in out):
            continue
        inside = [j for j, o in enumerate(out) if re.sub(r"[^\w\u0B80-\u0BFF]+", "", o) in k]
        if inside:      # a longer caption that holds an earlier one takes its place
            out[inside[0]] = c
            out = [o for j, o in enumerate(out) if j not in inside[1:]]
        else:
            out.append(c)
    return out


def gallery_captions(h):
    """the photo captions of a gallery page: JSON-LD ImageObject captions, else the page data's caption list, else <figcaption>"""
    found = []
    for blk in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', h, flags=re.S):
        try:
            data = json.loads(blk)
        except Exception:
            continue
        caps = []

        def walk(o):
            if isinstance(o, dict):
                if "ImageObject" in str(o.get("@type", "")):
                    c = _plain(o.get("caption") or o.get("description") or "")
                    if _tamil_len(c) >= 15:
                        caps.append(c)
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(data)
        if len(caps) >= 2:
            found = caps
            break
    if not found:
        m = re.search(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, flags=re.S)
        lists = []
        if m:
            try:
                _caption_lists(json.loads(m.group(1)), lists)
            except Exception:
                pass
        if lists:
            found = max(lists, key=lambda x: sum(map(len, x)))
    if not found:
        found = [c for c in (_plain(x) for x in re.findall(r"<figcaption[^>]*>(.*?)</figcaption>", h, flags=re.S)) if _tamil_len(c) >= 15]
    return [c if re.search(r"[.!?]$", c) else c + "." for c in unique_lines(found)]


def news18_gallery(url):
    """a News18 Tamil photo gallery as an article: its title, date and the captions (each once) as the text"""
    h = _get(url, timeout=40).text
    m = re.search(r'property="og:title"\s+content="([^"]+)"', h) or re.search(r"<title>([^<]+)</title>", h)
    title = html.unescape(m.group(1)).strip() if m else ""
    m = (re.search(r'property="article:published_time"\s+content="([^"]+)"', h) or re.search(r'"datePublished"\s*:\s*"([^"]+)"', h))
    pub = m.group(1) if m else ""
    text = "\n".join(gallery_captions(h))
    return {"url": url, "title": title, "published": pub, "text": text}

def article_any(url):
    """title / published / text from any outlet's article page (JSON-LD first, then page paragraphs)."""
    if SECTION_MARK in url:
        return district_section(url)
    if "news18.com/photogallery/" in url:      # owner 11 Dec: a News18 photo gallery - the captions are the notice
        return news18_gallery(url)
    if "dinamalar.com" in url:
        return dinamalar.article(url)
    h = _get(url, timeout=40).text
    title = pub = body = ""
    for blk in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', h, flags=re.S):
        try:
            data = json.loads(blk)
        except Exception:
            continue
        for d in (data if isinstance(data, list) else [data]):
            for e in (d.get("@graph", [d]) if isinstance(d, dict) else []):
                if isinstance(e, dict) and "Article" in str(e.get("@type", "")):
                    title = title or e.get("headline", "")
                    pub = pub or e.get("datePublished", "")
                    body = body or e.get("articleBody", "")
    if not title:
        m = re.search(r'property="og:title"\s+content="([^"]+)"', h) or re.search(r"<title>([^<]+)</title>", h)
        title = html.unescape(m.group(1)).strip() if m else ""
    if not pub:
        m = re.search(r'property="article:published_time"\s+content="([^"]+)"', h)
        pub = m.group(1) if m else ""
    body = dinamalar.clean_body(body) if body else ""
    if len(body) < 200:      # owner 31 Oct: the paragraphs INSIDE the article body (short ones too, never side columns / other stories)
        body = max(body, dinamalar.article_paragraphs(h), key=len)
    if len(body) < 200:      # last resort: the page's long Tamil lines
        body = max(body, dinamalar.long_lines(h), key=len)
    return {"url": url, "title": html.unescape(title).strip(), "published": pub, "text": html.unescape(body).strip()}


SENTENCE_END = re.compile(r"[.!?।\u0964\u201d\"')\]]\s*$")


def incomplete(text):
    """owner 31 Oct: an article that stops in the middle of a sentence (RN-241: '... அரசு பஸ்சை') or is only a few lines - the writer
    must not write a reel from a fragment"""
    t = (text or "").strip()
    return len(re.findall(r"[஀-௿]", t)) < 120 or not SENTENCE_END.search(t)


def _place_norm(t):
    return (t or "").replace("\u0bc1\u0bbe", "\u0bc2").replace("ப்ப", "ப")      # மோகனுார் = மோகனூர், பள்ளிப்பாளையம் = பள்ளிபாளையம்


CANON_PLACES = [w for w in dict.fromkeys(NAMAKKAL_WORDS + RASIPURAM + RASI_NEAR) if not w.isascii() and w not in ("நாமக்கல்", "ராசிபுரத்தில்")]


def places_in(text):
    """the district's towns / villages a text names (the district / city name itself is not counted) - owner 2 Nov (review)"""
    t = text or ""
    try:
        import names
        t = names.full_places(t)      # ப.வேலூர் -> பரமத்தி வேலூர், மே.பாளையம் -> மேட்டுப்பாளையம்
    except Exception:
        pass
    for w in globals().get("NOT_PLACE", []):
        t = t.replace(w, " ")
    if "_no_city_roads" in globals():
        t = globals()["_no_city_roads"](t)      # 'மேட்டுப்பாளையம் சாலை' is a road inside the city
    t = _place_norm(t)
    return {w for w in CANON_PLACES if any(_stem_in(_place_norm(f), t) for f in _stem_forms(w) if len(f) >= 4)}


def different_places(a, b):
    """True when both headlines name a town / village of the district and they share none: 'வெண்ணந்தூர் கிராம சபை' and
    'மோகனூர் கிராம சபை' are two news, never one (owner 2 Nov review: 30 of ~40 writer skips were such false duplicates)"""
    x, y = places_in(a), places_in(b)
    return bool(x and y and not (x & y))


# owner 23 Nov: towns of OTHER Tamil Nadu districts that came through as ours ("திருச்செந்தூர்" - Thoothukudi district - was posted as
# Trichy news, RN-123). A headline that names one of these and no place of this page's district is not our news.
SOUTH_AND_OTHER_TOWNS = ["திருத்தணி", "ஊத்துக்கோட்டை", "கும்மிடிப்பூண்டி", "திருச்செந்தூர்", "தூத்துக்குடி", "கோவில்பட்டி", "திருநெல்வேலி", "நெல்லை", "நாகர்கோவில்", "கன்னியாகுமரி", "ராமேஸ்வரம்",
                         "காரைக்குடி", "சிவகங்கை", "விருதுநகர்", "சிவகாசி", "திண்டுக்கல்", "கொடைக்கானல்", "கும்பகோணம்", "மயிலாடுதுறை", "நாகப்பட்டினம்",
                         "வேளாங்கண்ணி", "திருவண்ணாமலை", "விழுப்புரம்", "கள்ளக்குறிச்சி", "பெரம்பலூர்", "அரியலூர்", "புதுக்கோட்டை", "தருமபுரி",
                         "கிருஷ்ணகிரி", "ஓசூர்", "தஞ்சாவூர்", "திருவாரூர்", "மதுரை", "சென்னை", "திருப்பரங்குன்றம்",
                         "திண்டிவனம்", "செஞ்சி", "சிதம்பரம்", "நெய்வேலி", "பண்ருட்டி", "விருத்தாசலம்", "செங்கல்பட்டு", "ஆம்பூர்", "வாணியம்பாடி"]      # owner 23 Nov: Tindivanam news was posted on Trichy (RN-129)
OTHER_PLACES += [w for w in SOUTH_AND_OTHER_TOWNS if w not in OTHER_PLACES]
OTHER_EN += [w for w in ("tiruchendur", "kovilpatti", "nagercoil", "rameswaram", "karaikudi", "sivakasi", "kumbakonam", "tiruvannamalai",
                         "villupuram", "pudukkottai", "perambalur", "ariyalur", "tindivanam", "gingee", "chidambaram", "neyveli", "panruti", "vriddhachalam", "chengalpattu", "ambur", "vaniyambadi") if w not in OTHER_EN]

# owner 23 Nov: the main towns of the 7 neighbouring districts we cover (Pugalur news - Karur district - went out on Salem 360). A headline
# that names one of these and no place of this page's district is another page's news. This page's own towns are left out (has_place).
NEIGHBOUR_TOWNS = ["நாமக்கல்", "ராசிபுரம்", "திருச்செங்கோடு", "குமாரபாளையம்", "பள்ளிப்பாளையம்", "பரமத்தி வேலூர்", "மோகனூர்", "சேந்தமங்கலம்",
                   "கொல்லிமலை", "எலச்சிபாளையம்", "வெண்ணந்தூர்", "நாமகிரிப்பேட்டை", "மல்லசமுத்திரம்",
                   "சேலம்", "ஆத்தூர்", "மேட்டூர்", "ஓமலூர்", "சங்ககிரி", "வாழப்பாடி", "தாரமங்கலம்", "ஏற்காடு", "கெங்கவல்லி", "தலைவாசல்", "பனமரத்துப்பட்டி",
                   "ஈரோடு", "கோபிசெட்டிபாளையம்", "சத்தியமங்கலம்", "அந்தியூர்", "பெருந்துறை", "சென்னிமலை", "கொடுமுடி", "தாளவாடி", "பவானிசாகர்", "மொடக்குறிச்சி",
                   "கரூர்", "குளித்தலை", "அரவக்குறிச்சி", "கிருஷ்ணராயபுரம்", "புகழூர்", "புகளூர்", "தவிட்டுப்பாளையம்", "வேலாயுதம்பாளையம்", "பள்ளப்பட்டி",
                   "மாயனூர்", "தோகைமலை", "லாலாபேட்டை",
                   "திருப்பூர்", "அவிநாசி", "பல்லடம்", "உடுமலை", "தாராபுரம்", "காங்கேயம்", "வெள்ளக்கோவில்", "மடத்துக்குளம்", "ஊத்துக்குளி",
                   "கோவை", "கோயம்புத்தூர்", "பொள்ளாச்சி", "மேட்டுப்பாளையம்", "சூலூர்", "அன்னூர்", "வால்பாறை", "கிணத்துக்கடவு", "காரமடை",
                   "திருச்சி", "திருச்சிராப்பள்ளி", "ஸ்ரீரங்கம்", "மணப்பாறை", "துறையூர்", "முசிறி", "லால்குடி", "மண்ணச்சநல்லூர்", "தொட்டியம்", "சமயபுரம்", "திருவெறும்பூர்"]
OTHER_PLACES += [w for w in NEIGHBOUR_TOWNS if w not in OTHER_PLACES and not has_place(w)]


def from_dinamalar_siblings():
    """owner 13 Dec: links from the neighbour districts' Dinamalar pages (sources.SIBLINGS) - 'listing' items, so they must name our place"""
    try:
        links = dinamalar.sibling_links(60)
    except Exception:
        return []
    return [{"key": u, "url": u, "title": "", "source": "தினமலர்", "published": "", "via": "listing", "query": "neighbour district list",
             "snippet": "", "sibling": True} for u in links]
