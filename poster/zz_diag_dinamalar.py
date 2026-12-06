import re, requests, html, json
UA = {"User-Agent": "Mozilla/5.0 (compatible; Namakkal360-research/1.0)"}
T = lambda s: re.sub(r"[஀-௿]+", "T", s)
for u in ["https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-apply-for-a-home-garden/4395880",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/7-declared-organ-donors/4395886"]:
    h = requests.get(u, headers=UA, timeout=40).text
    nid = re.search(r"/(\d{6,})/?$", u).group(1)
    print("=====", u)
    m = re.search(r'property="og:description"\s+content="([^"]+)"', h)
    od = html.unescape(m.group(1)) if m else ""
    print("og:desc len", len(od), T(od[:120]))
    probe = od.split(":", 1)[-1].strip()[:25]
    print("probe positions", [x.start() for x in re.finditer(re.escape(probe), h)][:10] if probe else None)
    for x in list(re.finditer(re.escape(probe), h))[:4]:
        print("  around:", T(h[max(0, x.start() - 300):x.start() + 80]).replace("\n", " "))
    # keys of the own record(s)
    for x in re.finditer(r'"newsid"\s*:\s*"?%s"?' % nid, h):
        seg = h[max(0, x.start() - 3000):x.start() + 3000]
        ks = [(k.group(1), len(k.group(2))) for k in re.finditer(r'"([a-zA-Z_]{3,30})"\s*:\s*"((?:[^"\\]|\\.)*)"', seg)]
        print(" own record @", x.start(), ks[:60])
    ps = re.findall(r"<p[^>]*>(.*?)</p>", h, re.S)
    print("p tags with Tamil:", [len(p) for p in ps if re.search(r"[஀-௿]", p)][:20])
    # where the html body of the own article is
    for cls in re.findall(r'<div[^>]+class="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*[஀-௿]{3}', h)[:15]:
        print(" div class before tamil:", cls[:80])
