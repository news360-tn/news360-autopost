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
| Posting time | owner 27 Nov: 06:00-22:00 IST every reel posts as soon as it is ready; 22:00-06:00 only urgent news. News is collected every 2 hours |
| Errors and blocks | owner 27 Nov: after an error 5 tries 10 minutes apart, then 1 try 1 hour later, then Hold - never retried at once; a temporary block waits the time the platform states, else 2 hours (owner 28 Nov: a Facebook block with no stated time waits 24 hours - retrying every 2 hours kept five pages blocked). No manual work for the owner (config.json owner_emails false) |
| Daily cap | owner 27 Nov: 30 news a day per page on Instagram, Facebook and YouTube each (IST day; rasipalan / gold rate extra); after 30 only urgent news |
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
| 2026-11-29 | `8086977` | Captions: the word for evidence is no longer deleted (owner 29 Nov - Coimbatore RN-806 went out as a broken line); only its use as a source label is removed or reported |
| 2026-11-29 | `7adddde` | stories shared / Instagram pause |
| 2026-11-29 | `f14cf47` | stories shared / Instagram pause |
| 2026-11-29 | `3598cfc` | facebook RN-892 |
| 2026-11-29 | `27b1a4b` | posted RN-892 |
| 2026-11-29 | `48df64e` | stories shared / Instagram pause |
| 2026-11-29 | `515c355` | Backend Add news: a news added in the backend is started by hand - it posts at once, no gap (owner 28 Nov rule for manual news; 29 Nov Coimbatore RN-806 waited in line) |
| 2026-11-29 | `19ce324` | stories shared / Instagram pause |
| 2026-11-29 | `cd7bf20` | stories shared / Instagram pause |
| 2026-11-29 | `12d5e7c` | stories shared / Instagram pause |
| 2026-11-29 | `43582a4` | stories shared / Instagram pause |
| 2026-11-29 | `d130daf` | stories shared / Instagram pause |
| 2026-11-29 | `b1b6384` | stories shared / Instagram pause |
| 2026-11-29 | `64831de` | stories shared / Instagram pause |
| 2026-11-29 | `3705e56` | POCSO news names nobody and tells only the town (owner 29 Nov) - the writer rule (research_free/rules.md), a check that sends a story with a name, an age in brackets or a village / street / school back to be rewritten and holds it if it stays (research_free/pocso.py, validate.py); the news reader is never on news about a sexual offence |
| 2026-11-29 | `a28ddd7` | history posted |
| 2026-11-29 | `6250cea` | stories shared / Instagram pause |
| 2026-11-29 | `44a242a` | stories shared / Instagram pause |
| 2026-11-29 | `44875a9` | stories shared / Instagram pause |
| 2026-11-29 | `7d2acb3` | history reel live (owner 29 Nov): one story a day at 07:15 IST on Namakkal and Rasipuram - the pages this repository posts to; the news voice, no approval hold; the daily run posts and records it, a run started by hand stays a dry run unless dry=0; the watchdog starts it when GitHub skips the schedule |
| 2026-11-29 | `816e727` | stories shared / Instagram pause |
| 2026-11-29 | `1429355` | stories shared / Instagram pause |
| 2026-11-29 | `527f57b` | Backend Add news: a news the owner typed in the backend needs no source link (owner 29 Nov - Coimbatore RN-806, typed without a link, was held by the 21 Nov source-link rule) |
| 2026-11-29 | `b5cc2e6` | goldrate posted |
| 2026-11-29 | `9685584` | stories shared / Instagram pause |
| 2026-11-29 | `72f4e4b` | stories shared / Instagram pause |
| 2026-11-29 | `b37b4e6` | facebook RN-899 |
| 2026-11-29 | `5f7f5ee` | posted RN-899 |
| 2026-11-29 | `52edcac` | autofix: corrected held news |
| 2026-11-29 | `a65fd90` | stories shared / Instagram pause |
<!-- recent-changes:end -->
