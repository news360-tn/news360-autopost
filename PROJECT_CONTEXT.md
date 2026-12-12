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
| 2026-12-13 | `ab177a8` | News reels (owner 13 Dec): our own news music (reel/newsmusic.py - mood from the news, 4 tracks a mood, 17 dB under the voice, end-card sting, -14 LUFS, config music.enabled); voice Valluvar +5% (reel_voice.ab A/B list, off); AI Illustration label kept but very small; no paper's name on the video; end card at most 1.8 s |
| 2026-12-13 | `2deb1c0` | One news carousel a day (owner 12 Dec): only with 5-7 news (low-interest news and the news over the day's reel limit), at the page's best evening time from its own views (16:00 / 18:00 / 20:00, default 18:00); the watchdog follows that time |
| 2026-12-12 | `cae94b4` | stories shared / Instagram pause |
| 2026-12-13 | `4651cfd` | News reel voice 40-60 s (owner 13 Dec): 66-103 words (Anbu +5% 14.6 letters/s, our scripts 7.96 letters/word, ~4 s cards), about 40 s by default, longer only for key points; never incomplete - a script that never says the place or leaves out a headline number is rewritten (follow line + ending already required); power cuts keep up to 160 words |
| 2026-12-12 | `a5543fd` | stories shared / Instagram pause |
| 2026-12-12 | `89450d8` | Top 5 removed (owner 12 Dec: not needed): top5.yml, poster/top5.py, top5 state, Top 5 mail (news360), the watchdog's Top 5 start and the Top 5 tests |
| 2026-12-12 | `34a76a4` | Reel length (owner 12 Dec, ~5,200 reels: 35-45 s best, 55 s+ worst): news voice script 55-75 words (about 35-45 s with Anbu +5%), power cuts keep up to 160 words; sentence 1 of 6-9 words (1-5 words had the fewest views) |
| 2026-12-12 | `4fd0963` | stories shared / Instagram pause |
| 2026-12-12 | `3877238` | Topic ranking (owner 12 Dec): no topic weight below 0 when news is picked or scored - Coimbatore's education -0.50 kept school news at rank 20-55 (13k-23k views on Kovai Minnal) |
| 2026-12-12 | `fee0a8a` | stories shared / Instagram pause |
| 2026-12-12 | `98cc81a` | Writing (from Kovai Minnal, 12 Dec): a draft that keeps the paper's நாளை when that day is already today is sent back (freshness.tomorrow_is_late + run.day_problems in the free and Claude loops); OWN WORDS rule in rules.md |
| 2026-12-12 | `5ae461c` | Like Kovai Minnal but first (owner 12 Dec): 20 news a day + 5 only for a power cut or a news our insights rate viral (max 25; a power cut is never stopped); 6 rounds 00:15/04:15/08:15/12:15/16:15/20:15 IST (45 min before Kovai Minnal's), 19 news a day, no extra; a written news posts as soon as it is ready 05:45-24:00 (night news at 05:45, power cut at any hour); power-cut check every 30 min 05:15-22:15 |
| 2026-12-12 | `2096e11` | stories shared / Instagram pause |
| 2026-12-12 | `ab3918c` | Audit 12 Dec: held news are rewritten by Claude Haiku when the free models fail (every page, not only power cuts); a picked news that is ready and waiting its turn in the posting queue no longer turns the pick run red |
| 2026-12-12 | `aebc769` | stories shared / Instagram pause |
| 2026-12-12 | `82d087b` | First comment off (owner 12 Dec): no source comment on Instagram or Facebook; the 📰 Source line stays in the caption |
| 2026-12-12 | `5eb2a3b` | stories shared / Instagram pause |
| 2026-12-12 | `423016c` | stories shared / Instagram pause |
| 2026-12-12 | `1c31d6b` | stories shared / Instagram pause |
| 2026-12-12 | `27cbfcd` | Missed news (Kovai Minnal comparison, 12 Dec): Claude Haiku always writes when the free models fail (one more try after a transient error / bad JSON; no credit / wrong key stops Claude for the run, logged as an error, news kept for the next round); Groq 413 skips that model 30 min, one more Groq model; writer-busy news offered 4 times (was 2); Dinamalar own-story block read by newsid; a draft that shares no word with its article's headline is not filed; a story the paper filed on our district page is not refused for another place in its first lines |
| 2026-12-12 | `9241973` | stories shared / Instagram pause |
| 2026-12-12 | `f838dbe` | stories shared / Instagram pause |
| 2026-12-12 | `43d6896` | stories shared / Instagram pause |
| 2026-12-12 | `f7ba4a2` | stories shared / Instagram pause |
| 2026-12-12 | `18744ee` | stories shared / Instagram pause |
| 2026-12-12 | `95090c4` | Facebook only for news that did well on Instagram: 2 h after the post, the page's top 30% of views (last 3 days) go to Facebook, the rest stays Instagram only; a power cut never waits (config facebook_views, all pages) |
| 2026-12-12 | `7b6a320` | stories shared / Instagram pause |
| 2026-12-12 | `7722190` | Facebook on Meta-limited pages (Erode, Karur, Tirupur, Trichy - 368 since 7-8 Dec): only important news (power cut / urgent, best topics, owner news), 5 a day, only today's news, no rasipalan / gold / carousel / top 5; a repeated limit waits up to 48 h (config facebook_limited) |
| 2026-12-12 | `f20ed2b` | stories shared / Instagram pause |
| 2026-12-12 | `0af80b9` | stories shared / Instagram pause |
<!-- recent-changes:end -->
