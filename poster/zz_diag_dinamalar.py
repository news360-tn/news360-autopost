import sys
sys.path.insert(0, "research_free")
import sources as S
for u in ["https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-apply-for-a-home-garden/4395880",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/7-declared-organ-donors/4395886",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-cultivate-sanna-variety-of-paddy-to-get-higher-yield/4395879",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/farmers-stage-protest-in-front-of-private-firm/4395037",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-coimbatore/two-transgenders-snatch-rs-174-lakh-money-from-lorry-driver/4395688",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-coimbatore/toddler-killed-by-leopard/4395780"]:
    try:
        a = S.article(u)
    except Exception as e:
        print("ERR", u, e); continue
    print("=====", u.split("/")[-2]); print("TITLE", a["title"]); print("PUB", a["published"], "LEN", len(a["text"]))
    print("TEXT", a["text"][:300].replace("\n", " / ")); print("END", a["text"][-150:].replace("\n", " / "))
