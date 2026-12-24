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
| News scope | Only Namakkal-district news, published today or yesterday. Namakkal 360 posts every news (no collaboration for news). owner 20 Dec (Rasipuram 360 has its own followers): every Rasipuram-area news (Rasipuram town, its municipality and its taluk villages; never district-wide news or Salem towns) is ALSO posted on Rasipuram 360 itself, its own post and logo, at most 10 a day (owner 21 Dec; config rasipuram_daily_max; poster/post.py pages_of / rasipuram_direct). The collection also searches Rasipuram municipality / town panchayat news. Rasipalan and gold rate keep their group collaboration |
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
| 2026-12-24 | `b317df7` | Backend: own logos for Rasipuram, Madurai, Ranipet and Kallakurichi |
| 2026-12-24 | `a6dfbf6` | Backend: reply to comments and messages, only on a click and only when REPLY_ON is set |
| 2026-12-24 | `12ea957` | Backend: every page's posts, comments, messages and insights in one place (read only), with a permission check screen |
| 2026-12-24 | `75530aa` | autofix: corrected held news |
| 2026-12-24 | `b78ae6b` | stories shared / Instagram pause |
| 2026-12-24 | `e17712f` | stories shared / Instagram pause |
| 2026-12-24 | `30a9edf` | stories shared / Instagram pause |
| 2026-12-24 | `4436e5d` | powercut: notices written |
| 2026-12-24 | `1dc1e0f` | stories shared / Instagram pause |
| 2026-12-24 | `b5265af` | YouTube: a power cut also uploads at night (after 22:00 and just after midnight) |
| 2026-12-24 | `9fb21cc` | stories shared / Instagram pause |
| 2026-12-24 | `59102c0` | Posting limits: Instagram 24 a day, Facebook and YouTube 10 a day |
| 2026-12-24 | `08be198` | stories shared / Instagram pause |
| 2026-12-24 | `7de5405` | stories shared / Instagram pause |
| 2026-12-24 | `579b052` | stories shared / Instagram pause |
| 2026-12-24 | `c9aca99` | stories shared / Instagram pause |
| 2026-12-24 | `551a2e7` | powercut: notices written |
| 2026-12-24 | `60124e6` | autofix: corrected held news |
| 2026-12-24 | `fa7d952` | stories shared / Instagram pause |
| 2026-12-24 | `3ff97e8` | Every reel ends with the same spoken line: Follow <page> Three Sixty for more local news; no spoken share request |
| 2026-12-24 | `a55e0fa` | stories shared / Instagram pause |
| 2026-12-24 | `f7049f5` | stories shared / Instagram pause |
| 2026-12-24 | `ad7be66` | facebook RN-1476 |
| 2026-12-24 | `6b59bd7` | posted RN-1476 |
| 2026-12-24 | `937842e` | stories shared / Instagram pause |
| 2026-12-24 | `16797a2` | Reel header: the page name at its medium size again; a taller red band with the place half on its yellow edge; the boxes back to their 23 Dec size |
| 2026-12-24 | `e97799a` | powercut: notices written |
| 2026-12-24 | `9a8d41e` | stories shared / Instagram pause |
| 2026-12-24 | `d333c35` | stories shared / Instagram pause |
| 2026-12-24 | `701fe08` | stories shared / Instagram pause |
<!-- recent-changes:end -->
