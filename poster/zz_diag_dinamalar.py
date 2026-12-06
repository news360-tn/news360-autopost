import re, requests, html
UA = {"User-Agent": "Mozilla/5.0 (compatible; Namakkal360-research/1.0)"}
for u in ["https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-apply-for-a-home-garden/4395880",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/7-declared-organ-donors/4395886"]:
    h = requests.get(u, headers=UA, timeout=40).text
    print("=====", u.split("/")[-2], "detleft at", h.find('id="detleft"'), "dmr-pg at", [m.start() for m in re.finditer("dmr-pg", h)][:10])
    print(" h1/h2 titles:", [(m.start(), re.sub("<[^>]+>", "", m.group(0))[:50]) for m in re.finditer(r"<h[12][^>]*>.*?</h[12]>", h, re.S)][:8])
    for m in re.finditer(r'<div[^>]+class="([^"]*allow-copy[^"]*)"[^>]*>', h):
        seg = h[m.end():m.end() + 3000]
        txt = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", seg)))
        print(" allow-copy @", m.start(), m.group(1)[-30:], "|", txt[:90])
    for m in re.finditer(r'id="([a-zA-Z]{3,20})"', h):
        if m.start() > 150000: print(" id", m.group(1), m.start())
