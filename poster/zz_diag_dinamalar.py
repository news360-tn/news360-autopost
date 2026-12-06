import sys
sys.path.insert(0, "research_free")
import sources as S
for u in ["https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/call-to-apply-for-a-home-garden/4395880",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/7-declared-organ-donors/4395886",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-namakkal/farmers-stage-protest-in-front-of-private-firm/4395037",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-coimbatore/toddler-killed-by-leopard/4395780",
          "https://www.dinamalar.com/news/tamil-nadu-district-news-trichy"]:
    try:
        a = S.article(u)
    except Exception as e:
        print("ERR", u, e); continue
    print("=====", u.split("/")[-2]); print("TITLE", a["title"]); print("LEN", len(a["text"]), "blocks", a["text"].count("\n") + 1)
    print("TEXT", a["text"][:160].replace("\n", " / ")); print("END", a["text"][-160:].replace("\n", " / "))
for u in S.candidate_links(3) if hasattr(S, "candidate_links") else []:
    a = S.article(u); print("LIST", u.split("/")[-2], "|", a["title"][:50], "| LEN", len(a["text"]), "|", a["text"][:80])
