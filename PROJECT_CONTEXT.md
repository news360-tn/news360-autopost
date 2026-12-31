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
| Daily cap (only while `news_poster` is off) | owner 24 Dec: 24 normal news a day per page (IST day; post.yml DAILY_CAP); up to 25 (DAILY_MAX) only a must topic or a news this page's insights rate viral; a power cut is outside the count and always goes. At most 3 / 5 / 4 / 2 / 4 / 4 / 2 normal news in the blocks 00-06, 06-09, 09-12, 12-15, 15-18, 18-21, 21-24 h and 1-2 in any hour (config time_shape, poster/timeshape.py). The evening reserve is off. A news the cap keeps back goes in the news carousel (lowcar: 5-7 news in one Instagram post, at most 2 a day). Rasipalan / gold rate / carousel not counted |
| Reels + posters, 30 a day | owner 28 Dec, one switch `news_poster` in `poster/config.json`: 30 normal news a day on Instagram for Namakkal 360 (Rasipuram 360 keeps reels only), at least 15 minutes apart, 15-20 reels and the rest portrait posters: ONE page for a simple news, else 2 or 3 airy pages (owner 29 Dec; a text is never crowded, cut or left out). Which is which (owner 30 Dec, `newsposter.decide()`, the reason stands in the log as `format: poster/reel - why`): always a reel = power cut (outside the count), urgent / must-see news and everything sad or criminal (`SENSITIVE`: death, accident, arrest, theft, smuggling, bribe, threat, missing person ...); the other news get the page's learned score (`research_free/learned.py`) plus a small `lean()` for the kind of news: the best are reels, the rest posters; the day limits come last (6 weeks of insights: the reels keep 78% of the views and 86% of the best news). `poster/newsposter.py` = choice and text (only sentences of the checked caption), `poster/posterdesign.py` = the look (owner 30 Dec: "look like a news poster, colours and design from the content, no fixed theme, brush strokes"): the news gives the colours (theme of its subject in several tones, never the tone of the page's last poster) and the kind of news the layout (`LAYOUTS`); the headline is painted: `brush` = each line on its own dry-brush stroke, `stroke` = only the key line, `paint` = the whole headline on one torn band; the amount of text decides which layouts come first (`size_of`); the design is saved with the post (`design` in `poster/posted/*.json`) and the page's next posters look different. A picture is used only when the check says that it shows this news (`imagegen.matches(..., poster=True)`), else the poster is made without a photo. The reel design is separate and unchanged. The poster's one picture comes from the library or a free service, never a paid one. Facebook and YouTube are unchanged: reels only. Instagram takes 50 posts of a page in 24 hours: the last 6 are kept for power cuts, the rasipalan and the gold rate, the last 3 also from urgent news (`quota_keep` in `poster/config.json`, `quota_keep()` in `poster/post.py`). |
| Political news | owner 29 Dec: posted again like any other news of the district (`topic_mix.drop` in `poster/config.json` is `[]`; `["politics"]` drops it). Neutral words only (`research_free/rules.md`), a paper's gossip column stays out, state-only politics is still no district news. The day limit stays 30, so crime, accident, civic and weather news still go first. |
| News sitemaps | owner 28 Dec: `research_free/sitemaps.py` reads the news lists the Tamil papers publish themselves (named in their robots.txt), beside the district pages and the Google / Bing searches |
| Rasipalan + gold rate | One reel per group on Instagram (owner 27 Dec): Namakkal 360 with Salem, Karur; Coimbatore 360 with Erode, Tirupur, Trichy (`poster/collab.py` GROUPS, `rasipalan/rasi_daily.py` COLLAB_GROUPS). At most 5 pages in one collaboration. Rasipuram 360: none of the two, only news. Madurai / Ranipet / Kallakurichi 360: only news and power cuts for now, added to the groups when they have more followers |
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
| Writing | Free models first: Gemini flash (20 calls a day per model), then Flash-Lite (about 500), then Groq. A draft with problems is repaired by short prompts (`research_free/mend.py`), not written again. Paid Claude Haiku is the backup (owner 27 Dec): it writes when no free model answers and repairs what they could not (3 calls a news at most; `autofix.yml` 12 calls a run); a power cut our code can write is never paid for; owner 29 Dec: only a news that would be lost is paid for - what is left of its form (line lengths, a voice up to 10% short) goes out as it is; `autofix.py` uses it in the last try only |
| Checks that held right news | Owner 27 Dec: the writer turns நேற்று / சனிக்கிழமை / 24-ஆம் தேதி into a date counted from the article's published day; `research_free/daynote.py` tells the fact-checker those dates and drops a flag that is only about one of them (a wrong date is still a problem). `validate.py` `_home_words()`: only the word with the place ending is a home town (சிறுமி, வயது, ஆற்றில் are not). A voice script up to 2 words short posts. |
| Picture check | Owner 29 Dec: `imagegen.matches()` is told that the picture is an illustration: it refuses another subject, another country, deformed people and large boards with garbled letters. Before, it asked for proof of the real event and refused 3 of 4 good pictures. A second try is made by the free services only |
| Skip rate | Owner 29 Dec: `poster/insights.py` keeps `reels_skip_rate` (share of viewers gone in the first 3 seconds) of every reel, also in its `r24` / `r48` numbers. Never ask it together with `reposts`: one refused metric refuses the whole call |
| Shared news score | Owner 29 Dec: `research_free/sharedscore.py` learns ONE score from the reels of all 7 district pages (headline words + topic, 2-35 days old; the other pages' `history.json` are read from their public repositories). `poster/insights.py` renews `poster/insights/shared_score.json` at most every 12 hours. `learned.news_score` uses it for 'reel or poster' and the order of the ready news; the pick from the papers keeps the page's own engine. File missing or older than 10 days = the own engine. The same file in every repository |
| Same-name towns | Owner 29 Dec: `research_free/samename.py` - a town that exists in two districts (Narasingapuram, Puduchatram, Kolathur) is refused when the headline or first lines put the other district right before it and never name ours. Called by `allnews.written_elsewhere`. Owner 30 Dec: `place_elsewhere` also reads the story's own place line ('ஆத்தூர், செங்கல்பட்டு', Salem RN-1173) and 'X மாவட்டத்தில்' in the first sentences; called by `districtguard.wrong_district` before every post. The same file in every repository |
| Own district only | Owner 30 Dec: a page tells only its own district's news. `poster/districtguard.py` (same file in all 7 repos): `no_place_of_ours` refuses a news that names no place of ours in headline, place line or script and is not on our page of the paper (star list on Erode, RN-1138); a place of a comparison ('ஸ்ரீரங்கத்தைப் போல', Trichy RN-719) does not count. `PAGE_TOWNS` = towns of every page's district; one of a sister district is refused also on our own page of the paper (கபிலர்மலை on Karur, RN-843), except in train news. A leader's name is no place: `no_leaders` ('எடப்பாடி பழனிசாமி' and in party news the bare 'எடப்பாடி'), so his statements in Chennai are not Salem news (RN-1111, RN-1142); what he does in the district stays. Works at the pick (`article_problem`), at the posting gate (`wrong_district`) and once more on the article itself right before posting (`sourcematch.elsewhere`). Tests: `tests/test_own_district_only_30dec.py`. |
| Seat of an MP / MLA | Owner 30 Dec (Trichy RN-770 'திருச்சி எம்பி அருண் நேரு', his seat is Perambalur): `sourcematch.no_made_up_seat` leaves the town before எம்பி / எம்எல்ஏ out when the article never joins the two; a headline keeps the town as 'திருச்சி: ...'. Runs when a story is written and once more before it is posted. Tests: `tests/test_seat_30dec.py`. |
| Names and addresses | Owner 29 Dec: an ADULT accused may be named, with the town or area only - never the home street or door number (`research_free/legal.py` accused_street; the street where it happened and a victim's address may be told). A person UNDER 18 is never named in crime, accident, death, missing or other sensitive news, but is named in good news (`research_free/pocso.py` minors_named). In POCSO / sexual-offence news nobody is named. A held story is written again by `autofix.py` |
| Suicide news | A suicide is recognised by the word or by a clear method with a death or a hospital (`legal.is_suicide`), and in an article also by its address and opening lines (`legal.suicide_article`): it is not written. The method is never told and the helpline line is always in the caption |
| Reviews | A review of a book, a novel, a film or a story is not news and is never written (`research_free/reviews.py`); a book fair or a release function in the district is |
| Star lists, photo stories | A list of film / sports stars, a year's rewind or a photo story (`/ampstories/`, `/photo-story/`) is not written, unless its headline names a place of the district (29 Dec, `research_free/reviews.py`). A known person whose name holds a place name (Priya Bhavani Shankar) is no place: `NOT_PLACE` in `research_free/allnews.py`. |
| Event in another district | A report that opens with a place elsewhere and names our district only as somebody's home is not our news, unless its headline names a place of ours (29 Dec, `poster/districtguard.py` `dateline_elsewhere`; Madurai / Ranipet / Kallakurichi: `poster/pcnews.py` in trichy360). |
| Same news twice | 30 Dec: `freshness.same_step` - a case in the news every day (one murder, one accident) has no rare words left, so the newer headline is compared with the headline and script of the earlier story (2 days). Nothing new in it = a duplicate, at writing (`collect.is_dup`) and at posting (`post.ig_duplicate`). A new arrest, verdict, number, town, party or reaction stays news. |
| Two papers, one news | 30 Dec: `freshness.same_copy` - every pick round is automatic, so every news was "picked" and passed by the duplicate check. A picked news is now compared with the news already on the page (`post.picked_copy`, 36 hours) and at writing (`collect.is_dup`): headlines and scripts must both agree. A news ticked by hand and a power cut are not stopped by it. |
| Misprinted total | 30 Dec: `legal.total_misprint` (in `known_issues.ISSUES`) - a total that differs in one or two digits from the men + women given beside it is refused, and the writer uses the round figure. |
| Far towns | 30 Dec: `districtguard.FAR_TOWNS` - towns of far districts that no page's own list had. A town a page has as its own is not affected. |
| Names that exist twice, checker's own knowledge | 30 Dec: `research_free/samename.py` `DOUBLE` - Kollimalai (Nilgiris), Sivagiri (Kerala, Tenkasi), Kolathur (Chennai) and Attur (Chengalpattu) are read by the words of the article: when it names the other place, the name is no place of ours; a place line that ends with another state (`OUTSIDE`) is refused. The fact check uses only the article: `daynote.fine` drops a flag that calls the ARTICLE wrong by outside knowledge (Trichy RN-774 was stopped because the checker "knew" who governs). A news that our own check refuses, or whose caption is too long, waits alone (`NEWS_ONLY` in `poster/post.py`); it never pauses the page any more. The four rule files are the same in all 7 repos. Tests: `tests/test_double_names_30dec.py`. |
| Cinema news | 30 Dec: a cinema page of a paper is our news only when it tells that something happens IN a place of ours (`poster/districtguard.py` `CINEMA_URL`, `happens_here`; the same file in all 7 repos): Coimbatore RN-1686 was a wage deal in Chennai that named Coimbatore in passing. Test: `tests/test_cinema_news_30dec.py`. |
| Thief's home | Owner 31 Dec: the home of a thief does not make a theft our news (`poster/districtguard.py` `event_title`, `undated`, same file in all 7 repos; Madurai, Ranipet, Kallakurichi: `pcnews.relevant` in trichy360). Two arrests, at Sembatti (Dindigul) and Rajapalayam, were told because the headline named the thief's town; Dinakaran's dateline with the day in it ('நிலக்கோட்டை, டிச. 31: ...') is read as a dateline now. A person from here who died elsewhere is judged as before. Test: `tests/test_thief_home_31dec.py`. |
| Two papers, two dates | Owner 31 Dec: a second paper's report of a posted event is stopped also when its headline is worded differently (`poster/freshness.py` `same_copy`: same first word, half of the headline words, and the rare words or the same amount; `_NAME` reads 'என்பவரின் மகன் X, என்பவர்'). The double check reads the text the fact check corrected (`poster/post.py` `checked_text`), and is asked once more after a correction. A day word with its own date beside it is that date (`_DAY_PAIR`: 'இன்று (டிசம்பர் 31)' never becomes 'டிசம்பர் 30ஆம் தேதி (டிசம்பர் 31)'). Tests: `tests/test_double_and_date_31dec.py` |
| LINK comment -> private message (31 Dec) | No public article link in the caption or the first comment. Every news with a source asks for the comment LINK: caption, first comment, reel voice before the follow line, end card (`post.link_ask`, config `link_ask`). `poster/linkdm.py` answers each LINK comment with ONE private message (article link + the official site of a job / exam / scheme news), run by the 5-minute check in `post.yml`; state `poster/linkdm_state/<page>.json` (hashed comment ids only). Not offered: power cuts, sexual offences, suicides, sad or crime news about a child. YouTube and Facebook keep the link. By hand: `linkdm.yml` (check / count / answer). |
| Crime news in general (31 Dec) | In a crime, court, fraud, fight, family-quarrel or suicide news no private person is named (headline, voice, cards, caption, English line): ஒருவர் / the kind of work, and only the town. Officers, politicians, police, court and a person the police look for stay. `research_free/noname.py` finds the names (`known_issues` person_named_in_crime, when written and before posting), puts one person in simple forms right by code, the rest is rewritten by `autofix.py`; rules.md NAMES (1), checker prompt in run.py. |
| Website: missing news | 30 Dec: workflow `website-backfill` with `missing` on (default) sends only the posted stories the site does not have (`poster/website.py` `only_missing`), without the ones today's rules refuse, free models only. Used once for the posters of 28 and 29 Dec. Test: `tests/test_website_missing_30dec.py`. |
| Opening headline length | hl1 up to 40 and hl2 up to 28 letters are asked for. A longer one stays whole (up to 64 / 44, the reel wraps it) and loses only words that describe, never who, whom or where (29 Dec, `validate.fit_headline`). |
| How to apply | Owner 29 Dec: a job, training, scheme, admission or exam news tells the portal, last date, office, documents, official number and e-mail that the article gives - nothing is guessed. `research_free/viral.py` adds the address and number to the caption and the website block; the voice says the portal by its Tamil name |
| New pictures | NVIDIA FLUX.2 klein takes at most 800 characters of prompt (`imagegen.short_prompt`). One timeout, a too long prompt or the content filter never put it away for the run (owner 29 Dec) |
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
| 2026-12-31 | `f295a7d` | Crime news is told in general: no private person's name, only role and town; tests follow the new rule |
| 2026-12-31 | `9c1ce12` | stories shared / Instagram pause |
| 2026-12-31 | `219a8d0` | stories shared / Instagram pause |
| 2026-12-31 | `219b517` | link messages |
| 2026-12-31 | `95bcb3b` | stories shared / Instagram pause |
| 2026-12-31 | `035178d` | A LINK comment gets the full news link as a private message; the reel's voice, end card, caption and first comment say so |
| 2026-12-31 | `65b6a2d` | facebook RN-1613 |
| 2026-12-31 | `e06b063` | posted RN-1613 |
| 2026-12-31 | `c020e0c` | stories shared / Instagram pause |
| 2026-12-31 | `9ab8405` | powercut: notices written |
| 2026-12-31 | `a57529f` | stories shared / Instagram pause |
| 2026-12-31 | `47af79c` | link messages |
| 2026-12-31 | `6d0d377` | autofix: corrected held news |
| 2026-12-31 | `671ca59` | stories shared / Instagram pause |
| 2026-12-31 | `1a0fa9f` | A LINK comment can be answered with one private message (by hand: check, count, answer) |
| 2026-12-31 | `9b8e7b6` | stories shared / Instagram pause |
| 2026-12-31 | `875298d` | Check whether a page may answer a LINK comment with a message (nothing is sent) |
| 2026-12-31 | `4c88052` | posted RN-1614 |
| 2026-12-31 | `191cb0e` | A second paper's report is stopped, a day word keeps its own date, a scheme's age stays, a leader is no town |
| 2026-12-31 | `1a85a22` | stories shared / Instagram pause |
| 2026-12-31 | `1559359` | stories shared / Instagram pause |
| 2026-12-31 | `c3bd3cd` | stories shared / Instagram pause |
| 2026-12-31 | `76bae80` | powercut: notices written |
| 2026-12-31 | `d8174e3` | powercut: notices written |
| 2026-12-31 | `0d3ce2e` | stories shared / Instagram pause |
| 2026-12-31 | `3cdad34` | stories shared / Instagram pause |
| 2026-12-31 | `bc78e29` | stories shared / Instagram pause |
| 2026-12-31 | `0a98277` | stories shared / Instagram pause |
| 2026-12-31 | `c2004f5` | autofix: corrected held news |
| 2026-12-31 | `5279068` | stories shared / Instagram pause |
<!-- recent-changes:end -->
