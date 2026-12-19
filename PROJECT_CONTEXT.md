# news360-autopost - project context

Automatic Namakkal-district news for Instagram pages **நாமக்கல் 360** (@namakkal360.official) and **இராசிபுரம் 360** (@rasipuram360.official),
and for the website **www.namakkal360.workers.dev** (repo: news360-tn/namakkal360-web).
Everything runs on GitHub Actions; the Google Sheet (through the Apps Script bridge) is the working store.

## How it works (end to end)

```
every 4 h   research_free.yml   collect news (newspaper sites, Google/Bing News, 42 searches) -> open + check each article
                                 -> only Namakkal-district news of today/yesterday -> queue (research_free/archive/queue.json)
every 20 min write_stories.yml  write each queued news by priority (LLM chain) -> 3 AI images (cover FLUX dev, scenes FLUX schnell)
                                 -> story saved in the Sheet -> starts posting at once
every 5 min  post.yml           checks (Namakkal only, not stale, no duplicate, prime time) -> reel (reel/reel4.py) -> Instagram
                                 -> the posted story is sent to the website (poster/website.py)
daily        insights.yml       Instagram insights -> learned topic weights (writer priority)
```

## Rules the owner decided (keep them)

| Area | Rule |
|---|---|
| News scope | Only Namakkal-district news, published today or yesterday. Rasipuram-area news -> Rasipuram 360 (Namakkal 360 invited as collab); district-wide news -> Namakkal 360 (Rasipuram 360 collab) |
| Never miss news | Everything eligible is queued and written; duplicates and other-district news are skipped; nothing eligible is dropped |
| Posting time | owner 12 Dec (config prime_time): a written news posts as soon as it is ready 05:45-24:00 IST; 00:00-05:45 it waits for 05:45 - also a news that has waited long (owner 14 Dec). Only a power cut posts at any hour. News rounds 6 a day (00:15, 04:15, 08:15, 12:15, 16:15, 20:15 IST); power-cut check every 30 minutes 05:15-22:15 |
| Errors and blocks | owner 27 Nov: after an error 5 tries 10 minutes apart, then 1 try 1 hour later, then Hold - never retried at once; a temporary block waits the time the platform states, else 2 hours (owner 28 Nov: a Facebook block with no stated time waits 24 hours - retrying every 2 hours kept five pages blocked). No manual work for the owner (config.json owner_emails false) |
| Daily cap | owner 12 Dec: 20 normal news a day per page (IST day; post.yml DAILY_CAP, the same default in poster/post.py); news 21-25 only a power cut, a must topic or a news this page's insights rate viral (DAILY_MAX 25); after 25 only a power cut. owner 13 Dec: before 17:00 at most 14 normal news (config evening_reserve: 6 kept for the evening). A news the cap keeps back goes in the news carousel (lowcar). Facebook: 20 news a day (FB_TOP_PER_DAY; urgent news after it too). Rasipalan / gold rate / carousel not counted |
| Facebook / YouTube | owner 17 Dec: ONLY power cut news (மின்தடை, also its cancellation / change), the daily rasipalan and the morning gold rate go to Facebook and YouTube, on every page - no other news, no carousel. Gold rate once a day, morning only, on every platform (no 3:30 PM update). Instagram news unchanged. Switch: config.json `"power_cut_only": {"facebook": true, "youtube": true}` (poster/facebook.py power_only_gate, poster/ytupload.py choose, poster/expired.py power_cut_strict) |
| YouTube hashtags | owner 28 Nov: 40 hashtags on every YouTube Short (YouTube allows 60) - 25 for the video (from its own keyword line; sensitive news gets general tags only), 5 for the page, 5 for the district, 5 for the area of the news (poster/yt_hashtags.py). The first line stays `#<Page> #TamilNews #Shorts`; title, hidden Tags, Instagram and Facebook are not changed. Switch off: config.json `"youtube_hashtags": false` |
| Add news (backend) | owner 28 Nov: a news typed in the News360 Backend ("Add news": content, extra details, follow-up of an earlier post, link, picture, note with extra instructions) is taken within 5-10 minutes (research_free/backend_news.py, backend_news.yml), written by the usual writer chain, and posted on Instagram, Facebook and YouTube through every usual check. Only the logins in the store setting DASH_POSTERS may add news. A follow-up is never held as a duplicate of the news it continues; the owner's own words are not fact-checked against a link |
| Campaigns (backend) | owner 28 Nov: a sponsor's ad in the bottom space of news reels, added in the News360 Backend ("Campaigns": sponsor, title, message, picture, pages, start / end date, every news or a number a day or a number in total, normal / priority / all news, notes). A SAMPLE reel is made first (poster/promo.py samples, promo.yml) and shown in the backend; the ad reaches posted reels ONLY after the owner presses Approve there. Reject, or Retry sample with points. A second source beside the Google Form promotions; caption says "Sponsored: name" |
| Priority | owner 27 Nov: by this page's Instagram views per topic (research_free/learned.json); urgent = an upcoming power cut (first) or a topic whose reels often pass 10,000 views (1 in 5) |
| Voice | Google Chirp 3 HD **Charon** for every reel, ONLY inside Google's free allowance (code stops at 700,000 characters/month), then Valluvar (edge-tts). Never paid |
| Reel opening | Striking fact spoken first with the big headline; no double reading when the one-line story already says it; then one-line story, then full news |
| Reel language | Formal news Tamil, no slang; everyday Tamil Nadu words in voice, subtitles and cards (பஸ், டூவீலர், போலீசார், கலெக்டர் ...); dates always with the month |
| Images | New AI images for every story, made from the story's own scenes; older pictures are never reused |
| Text | No `<b>` marks on screen; website never shows long dashes |
| Proofread | The last Tamil proofread only fixes small spelling/sandhi mistakes of whole words; never page/place names, the follow line, English lines, words the article itself uses, or anything that changes meaning |
| Costs | Free tiers first (Gemini/Groq/NVIDIA/Cloudflare/Mistral...); Claude Haiku only as backup; FAL images ~₹2.7 per reel |
| Privacy | Personal project: commits only as **news360-tn**; no office account, office email or Claude lines in commits; files only in the owner's personal folder |

## Main files

| Path | What |
|---|---|
| `research_free/collect.py`, `allnews.py`, `sources.py` | collection, district checks, queue, writer, images |
| `research_free/rules.md`, `examples.json`, `names.py` | writing rules and spoken-word fixes |
| `poster/post.py` | posting checks, prime time, Instagram publishing |
| `poster/freshness.py` | stale / duplicate / power-cut timing rules |
| `poster/website.py` | sends posted stories to the website (+ English version); `backfill` for old stories |
| `poster/config.json` | voice, prime time, punch line, design switches |
| `reel/reel4.py` | reel renderer (design A, voice, opening, dates, everyday words) |
| `apps_script/Code.gs` | Google Sheet bridge (redeploy in Apps Script after changes) |
| `tests/test_regressions.py` | regression tests from real cases (run before every push) |

## Secrets (GitHub -> Settings -> Secrets -> Actions; values never in the repo)

BRIDGE_URL, BRIDGE_KEY, GEMINI_API_KEY, GROQ_API_KEY, NVIDIA_API_KEY, MISTRAL_API_KEY, GH_MODELS_TOKEN, CLOUDFLARE_API_TOKEN,
CLOUDFLARE_ACCOUNT_ID, OPENROUTER_API_KEY, ANTHROPIC_API_KEY, FAL_KEY, CLOUDINARY_CLOUD, CLOUDINARY_PRESET, GOOGLE_TTS_API_KEY,
WEBSITE_INGEST_KEY. Local copies live only in `.env` (git-ignored).

## Run and check

```
python3 -m unittest discover -s tests        # regression tests (also run by tests.yml on every code push)
python3 poster/website.py backfill --from RN-1   # (Actions: website-backfill) resend posted stories to the website
python3 tools/repost.py RN-158                   # (Actions: repost) post a reel again after it was removed from Instagram
```

## Recent changes
<!-- recent-changes:start (updated automatically by .github/workflows/context.yml - do not edit by hand) -->
| Date | Commit | Change |
|---|---|---|
| 2026-12-19 | `b1f72bb` | Reels: one thing on screen at a time, design by news type, TV-news sounds and music on every reel |
| 2026-12-19 | `2f52d60` | stories shared / Instagram pause |
| 2026-12-19 | `1b5155d` | stories shared / Instagram pause |
| 2026-12-19 | `71363e2` | stories shared / Instagram pause |
| 2026-12-19 | `d50ccc8` | stories shared / Instagram pause |
| 2026-12-19 | `edbfb0f` | stories shared / Instagram pause |
| 2026-12-19 | `5ba3ddd` | stories shared / Instagram pause |
| 2026-12-19 | `869b512` | Very long text: a long category keeps its first whole words, A's long headline zooms before the captions, a long Photo Card fact gets a smaller font |
| 2026-12-19 | `7e43f81` | stories shared / Instagram pause |
| 2026-12-19 | `248f190` | stories shared / Instagram pause |
| 2026-12-19 | `086d118` | stories shared / Instagram pause |
| 2026-12-19 | `a3e66aa` | stories shared / Instagram pause |
| 2026-12-19 | `9e57ac3` | Power-cut design H: red edges, clear picture in the middle (owner's choice #6) |
| 2026-12-19 | `d5ed1a9` | stories shared / Instagram pause |
| 2026-12-19 | `5cf6f58` | Power-cut design H on: natural picture, red badge, yellow headline, white time box, red ticker of the areas |
| 2026-12-19 | `c1b0d22` | Reels: TV news ticker with this news's own details (A, B, C); power-cut design H ready but off until the owner checks it |
| 2026-12-19 | `b07c43f` | autofix: corrected held news |
| 2026-12-19 | `95fa121` | stories shared / Instagram pause |
| 2026-12-19 | `315441f` | stories shared / Instagram pause |
| 2026-12-19 | `81db9ea` | stories shared / Instagram pause |
| 2026-12-19 | `1a04cd2` | stories shared / Instagram pause |
| 2026-12-19 | `e023226` | stories shared / Instagram pause |
| 2026-12-19 | `57fe13b` | stories shared / Instagram pause |
| 2026-12-19 | `98c0b89` | Captions: one very long word shrinks the line instead of running under the like/share icons |
| 2026-12-19 | `8d3c5be` | stories shared / Instagram pause |
| 2026-12-19 | `3a5c916` | Designs: on/off switch list A-G and Studio in rotation (Namakkal config) |
| 2026-12-19 | `d1d8bcf` | stories shared / Instagram pause |
| 2026-12-19 | `2180c00` | Design audit: Tamil vowel signs no longer count as a cut line (strip text kept its size); a zoomed long headline keeps its margins |
| 2026-12-19 | `c31708c` | Design audit: Instagram safe margins, no cut lines, label by kind of news, short place line, headline effects, Studio design live, designs A-G with on/off |
| 2026-12-19 | `ac6d6f2` | stories shared / Instagram pause |
<!-- recent-changes:end -->
