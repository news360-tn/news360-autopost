import re, requests, json, html
UA = {"User-Agent": "Mozilla/5.0 (compatible; Namakkal360-research/1.0)"}
for u in ["https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-apply-for-a-home-garden/4395880",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/7-declared-organ-donors/4395886"]:
    r = requests.get(u, headers=UA, timeout=40)
    h = r.text
    nid = re.search(r"/(\d{6,})/?$", u).group(1)
    print("=====", u, r.status_code, r.url, len(h))
    for pat in [r"<title>([^<]+)</title>", r'property="og:title"\s+content="([^"]+)"', r'content="([^"]+)"\s+property="og:title"', r'rel="canonical"\s+href="([^"]+)"', r'property="og:url"\s+content="([^"]+)"']:
        m = re.search(pat, h); print("META", pat[:22], (m.group(1)[:120] if m else None))
    ts = [(m.start(), m.group(1)[:70]) for m in re.finditer(r'"newstitle"\s*:\s*"([^"]+)"', h)]
    print("newstitle count", len(ts))
    for pos, t in ts[:12]:
        win = h[max(0, pos - 600):pos + 600]
        keys = re.findall(r'"([a-zA-Z_]{2,30})"\s*:\s*("?[0-9]{5,}"?)', win)
        print(" NT@", pos, t, "| id-ish keys:", keys[:6], "| has nid:", nid in win)
    ids = [m.start() for m in re.finditer(nid, h)]
    print("nid positions", ids[:20])
    for p in ids[:6]:
        s = h[max(0, p - 160):p + 160]
        s = re.sub(r"[஀-௿]+", "T", s)
        print("  ctx:", s.replace("\n", " "))
    ds = [m.start() for m in re.finditer(r'"newsdescription"', h)]
    print("newsdescription positions", ds[:10])
    ab = [m.start() for m in re.finditer(r'"articleBody"', h)]
    print("articleBody positions", ab[:5])
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        for x in (d if isinstance(d, list) else [d]):
            if isinstance(x, dict):
                print("LD", x.get("@type"), str(x.get("headline"))[:80], str(x.get("url") or x.get("mainEntityOfPage"))[:120])
