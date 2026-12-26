# news360-autopost - project context

Automatic Namakkal-district news for Instagram pages **நாமக்கல் 360** (@namakkal360.official) and **இராசிபுரம் 360** (@rasipuram360.official),
and for the website **www.namakkal360.workers.dev** (repo: news360-tn/namakkal360-web).
Everything runs on GitHub Actions; the Google Sheet (through the Apps Script bridge) is the working store.

## How it works (end to end)

```
6 a day     research_free.yml   collect news (newspaper sites, Google/Bing News, 42 searches) -> open + check each article
                                 -> only Namakkal-district news of today/yesterday -> queue (research_free/archive/queue.json)
every 20 min write_stories.yml  write each queued news by priority (LLM chain) -> 3 AI images (free services first)
                                 -> story saved in the Sheet -> starts posting at once
every 5 min  post.yml           checks (Namakkal only, not stale, no duplicate, daily limits) -> reel (reel/reel4.py) -> Instagram
                                 -> the posted story is sent to the website (poster/website.py); important news also to Facebook and YouTube
every 30 min powercut.yml       power-cut notices 05:15-22:15 IST, written and posted first
daily        insights.yml       Instagram insights -> learned topic weights (writer priority)
```

## Rules the owner decided (keep them)

| Area | Rule |
|---|---|
| News scope | Only Namakkal-district news, published today or yesterday. owner 23 Dec: a Rasipuram-area news (Rasipuram town, its municipality and its taluk villages; never district-wide news or Salem towns) is posted by Rasipuram 360 with Namakkal 360 invited as collaborator (config collab_with); both pages post it themselves only when that cannot work. At most 8 a day on Rasipuram 360 (config rasipuram_daily_max). Rasipalan and gold rate keep their group collaboration |
| Never miss news | Everything eligible is queued and written; duplicates and other-district news are skipped; nothing eligible is dropped |
| Posting time | owner 21-24 Dec (config time_shape): posts go out 24 hours a day, inside the block limits of the row Daily cap; urgent news never waits for a block. 5 minutes between two posts, 30 minutes between two power-cut reels. News rounds 6 a day (00:15, 04:15, 08:15, 12:15, 16:15, 20:15 IST); power-cut check every 30 minutes 05:15-22:15 |
| Errors and blocks | owner 27 Nov: after an error 5 tries 10 minutes apart, then 1 try 1 hour later, then Hold - never retried at once; a temporary block waits the time the platform states, else 2 hours on Instagram; a Facebook limit with no stated time waits 6 hours, doubled each time it comes back within 12 hours (at most 24 hours). No manual work for the owner (config.json owner_emails false) |
| Daily cap | owner 24 Dec: 24 normal news a day per page (IST day; post.yml DAILY_CAP); up to 25 (DAILY_MAX) only a must topic or a news this page's insights rate viral; a power cut is outside the count and always goes. At most 3 / 5 / 4 / 2 / 4 / 4 / 2 normal news in the blocks 00-06, 06-09, 09-12, 12-15, 15-18, 18-21, 21-24 h and 1-2 in any hour (config time_shape, poster/timeshape.py). The evening reserve is off. A news the cap keeps back goes in the news carousel (lowcar: 5-7 news in one Instagram post, at most 2 a day). Rasipalan / gold rate / carousel not counted |
| Facebook / YouTube | owner 24 Dec: at most 10 posts a day on each (config fb_daily_max / yt_daily_max): power cuts, the daily rasipalan, the morning gold rate and IMPORTANT news only - no carousel. Facebook: urgent / must-topic news at once, other news only in the page's top 30% of Instagram views after 2 hours. YouTube: alerts and the page's best topics, 06:00-22:00. A power cut still goes after the 10. Gold rate once a day, morning only. Switch: config.json `important_news_only`; the older `power_cut_only` rule (17 Dec) is off |
| YouTube hashtags | owner 28 Nov: 40 hashtags on every YouTube Short (YouTube allows 60) - 25 for the video (from its own keyword line; sensitive news gets general tags only), 5 for the page, 5 for the district, 5 for the area of the news (poster/yt_hashtags.py). The first line stays `#<Page> #TamilNews #Shorts`; title, hidden Tags, Instagram and Facebook are not changed. Switch off: config.json `"youtube_hashtags": false` |
| Add news (backend) | owner 28 Nov: a news typed in the News360 Backend ("Add news": content, extra details, follow-up of an earlier post, link, picture, note with extra instructions) is taken within 5-10 minutes (research_free/backend_news.py, backend_news.yml), written by the usual writer chain, and posted on Instagram, Facebook and YouTube through every usual check. Only the logins in the store setting DASH_POSTERS may add news. A follow-up is never held as a duplicate of the news it continues; the owner's own words are not fact-checked against a link |
| Campaigns (backend) | owner 28 Nov: a sponsor's ad in the bottom space of news reels, added in the News360 Backend ("Campaigns": sponsor, title, message, picture, pages, start / end date, every news or a number a day or a number in total, normal / priority / all news, notes). A SAMPLE reel is made first (poster/promo.py samples, promo.yml) and shown in the backend; the ad reaches posted reels ONLY after the owner presses Approve there. Reject, or Retry sample with points. A second source beside the Google Form promotions; caption says "Sponsored: name" |
| Priority | owner 27 Nov: by this page's Instagram views per topic (research_free/learned.json); urgent = an upcoming power cut (first) or a topic whose reels often pass 10,000 views (1 in 5) |
| Voice | Google Chirp 3 HD **Charon** only while the secret `GOOGLE_TTS_API_KEY` is set and Google's free allowance lasts (code stops at 700,000 characters/month); otherwise Valluvar (edge-tts). Never paid |
| Reel opening | Striking fact spoken first with the big headline; no double reading when the one-line story already says it; then one-line story, then full news |
| Reel language | Formal news Tamil, no slang; everyday Tamil Nadu words in voice, subtitles and cards (பஸ், டூவீலர், போலீசார், கலெக்டர் ...); dates always with the month |
| Images | New AI images for every story, made from the story's own scenes; posted pictures are never reused |
| Picture library | Owner 26 Dec: ready-made pictures shared by all pages (news360-autopost: full pictures in the Releases `library-1`, `library-2` ..., catalog.json and thumbs/ in the branch `library-pictures`). `research_free/imagelib.py` uses one only when the headline words fit AND two vision models both give 90+ of 100 for this news; at most 2 per reel, the FIRST picture is an opening picture of the kind of news (arrest, fraud, farming, temple ...; `themes`, two models give 75+) or new, power cuts never. The same page does not use a picture twice on one day, another page any time (`research_free/archive/library_used.json`). Nothing close enough = all pictures are made new. Settings: `image_library` in poster/config.json. Pictures still to create: `image_library/to_create/` (README.md there). Read first from the PRIVATE repo `news360-library` (secret `LIBRARY_KEY`, a read-only deploy key of that repo only), else from the public copy; the public copy stays until about a week after the private one works well live |
| First comment, caption, end card | Owner 26 Dec: first comment on every news except a power cut: source, date, link, one line for its kind of news (`COMMENT_PURPOSE` in poster/post.py). How to ask for a correction / update / removal (comment and the small box on the END card) only on crime, death / accident, court, missing-person, sexual-offence and politics news. Caption: apply link (from the article), source and link just above the hashtags; a power cut names no source. `first_comment_all: false` = sensitive news only |
| Broadcast channel | Owner 26 Dec: Instagram has no API for broadcast channels, so nothing is posted there by code. The backend screen "Broadcast channel" (dashboard/, SETUP.md section 9) lists each page's own Instagram posts of the last 30 hours that were not sent (posts made by hand too, but not a shop's own video: he sends those himself), most important first, 5 ticked; the owner copies the text (kind, title, link), sends it himself at about 6:30 AM and 6:30 PM and presses அனுப்பிட்டேன். 8 pages; Madurai, Ranipet, Kallakurichi have no channel yet. |
| Text | No `<b>` marks on screen; website never shows long dashes |
| Proofread | The last Tamil proofread only fixes small spelling/sandhi mistakes of whole words; never page/place names, the follow line, English lines, words the article itself uses, or anything that changes meaning |
| Costs | Free tiers first (Gemini, Groq; pictures: Cloudflare, Pollinations, NVIDIA); Claude Haiku and FAL pictures only as backup |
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
| 2026-12-26 | `2fa94bd` | Rasipalan and gold reels: bigger words, the panchangam times side by side, the gold rates on screen from the first frame |
| 2026-12-26 | `b247f89` | stories shared / Instagram pause |
| 2026-12-26 | `5384c4f` | powercut: notices written |
| 2026-12-26 | `c9da75d` | facebook RN-1507 |
| 2026-12-26 | `b9d245a` | posted RN-1507 |
| 2026-12-26 | `be5abcb` | stories shared / Instagram pause |
| 2026-12-26 | `f00e470` | stories shared / Instagram pause |
| 2026-12-26 | `0554c06` | First comment and end card: 'news video link' instead of 'Reel link' |
| 2026-12-26 | `7a3fb30` | facebook RN-1504 |
| 2026-12-26 | `63e7d58` | posted RN-1504 |
| 2026-12-26 | `aa06399` | Broadcast channel: the link line says it is the news video |
| 2026-12-26 | `2173c79` | Rasipalan: whole sentences only, one lucky list for cover, voice and caption, cards inside the mat, long names fit; Pudukottai notice page address |
| 2026-12-26 | `f82005d` | stories shared / Instagram pause |
| 2026-12-26 | `0565d81` | End card: no condolence line on the release or bail of an accused person |
| 2026-12-26 | `0b1cafc` | stories shared / Instagram pause |
| 2026-12-26 | `f73c2f3` | stories shared / Instagram pause |
| 2026-12-26 | `ee00612` | Picture library: the picking job has the key of the private copy too |
| 2026-12-26 | `b79b7bf` | Broadcast channel: the exact kind of each news above its title; a shop's own video is not listed |
| 2026-12-26 | `5825230` | powercut: notices written |
| 2026-12-26 | `772fa16` | autofix: corrected held news |
| 2026-12-26 | `117ee1b` | stories shared / Instagram pause |
| 2026-12-26 | `8f8e984` | stories shared / Instagram pause |
| 2026-12-26 | `071fd3c` | stories shared / Instagram pause |
| 2026-12-26 | `0330d3e` | Backend: Broadcast channel screen - unsent news of each page in order of importance, copy, mark as sent; the e-mail version is removed |
| 2026-12-26 | `cf26368` | stories shared / Instagram pause |
| 2026-12-26 | `3a39d62` | stories shared / Instagram pause |
| 2026-12-26 | `ba4f901` | stories shared / Instagram pause |
| 2026-12-26 | `42bf82e` | Channel list: only the pages that have a broadcast channel |
| 2026-12-26 | `2a7ac57` | powercut: notices written |
| 2026-12-26 | `7e06788` | stories shared / Instagram pause |
<!-- recent-changes:end -->
