# News360 Backend - setup (owner, once)

Website: **https://news360-backend.pages.dev** (Cloudflare Pages). Home: / - each district has its own link: /namakkal /coimbatore /erode /karur /salem /tirupur /trichy - plus /overview /instagram /facebook /youtube /posts. Nothing here changes the posting workflows; the site only READS.

How it fits: website (Cloudflare Pages, `pages/_worker.js`) -> private store + login (Google Apps Script, `Code.gs`) <- collector
(GitHub Actions `dashboard.yml`, every hour, read-only). The Apps Script link is never shown on the website.

## 1. Store + login (Google Apps Script) - already created
1. script.google.com -> News360 Dashboard -> `Code.gs`: replace all with `dashboard/Code.gs` from GitHub -> Save.
   (Optional: also replace `Index.html` with `dashboard/Index.html`.)
2. Deploy -> Manage deployments -> pencil -> Version: **New version** -> Deploy. The Web app link stays the same.
3. Script properties (already set): `DASH_USER` + `DASH_PASS` or `DASH_USERS`, and `DASH_WRITE_KEY`.

## 2. Website (Cloudflare Pages)
1. dash.cloudflare.com -> Workers & Pages -> Create -> Pages -> **Upload assets** (Direct Upload).
2. Project name: **news360-backend** -> Create project.
3. Upload `dashboard/pages/news360-backend.zip` (download: https://github.com/news360-tn/news360-autopost/raw/main/dashboard/pages/news360-backend.zip) -> Deploy site.
4. Project -> Settings -> Variables and secrets -> Add -> Type **Secret**, name `DASH_URL`, value = the Apps Script Web app link
   (`https://script.google.com/macros/s/.../exec`, no `/u/1/`) -> Save.
5. Deployments -> Create deployment -> upload the same zip again (a secret applies from the next deployment).
6. Open https://news360-backend.pages.dev and sign in.

## 3. GitHub secrets (repository `news360-autopost`) - already added
`DASH_URL`, `DASH_WRITE_KEY`, `YT_API_KEY`. Actions -> dashboard -> Run workflow sends the first numbers.

## 4. Add news (owner 28 Nov) - type a news in the backend, the page's pipeline writes and posts it
Screen **Add news** (https://news360-backend.pages.dev/addnews): district page, format (Reel / Post = one poster / Carousel = 2 or more
slides), new news or follow-up of an earlier post, news content, extra details, news link, news picture, note with extra instructions.
A reel goes to Instagram, Facebook and YouTube; a post or carousel goes to Instagram and Facebook (YouTube takes only reels).

One-time setup (until all three are done nothing changes anywhere):
1. **Store**: script.google.com -> News360 Dashboard -> replace `Code.gs` with `dashboard/Code.gs` -> Deploy -> Manage deployments ->
   pencil -> Version: **New version** -> Deploy. Then Project Settings -> Script properties -> add `DASH_POSTERS` = the usernames
   that may add news, separated by commas (for example `siva`). Every other login stays view-only and never sees the screen.
2. **Website**: Cloudflare -> Workers & Pages -> news360-backend -> Deployments -> Create deployment -> upload the new
   `dashboard/pages/news360-backend.zip`.
3. **GitHub**: in each of the six district repositories (coimbatore360, erode360, karur360, salem360, tirupur360, trichy360 `-autopost`)
   add the secrets `DASH_URL` and `DASH_WRITE_KEY` with the same values `news360-autopost` already has
   (Settings -> Secrets and variables -> Actions -> New repository secret).

How it runs: the request waits in the store -> the page's posting job (every few minutes) sees it and starts `backend_news.yml` ->
`research_free/backend_news.py` writes the story with the usual writer chain and your instructions, uses your picture or makes an AI
picture, saves it in the page's Sheet -> the posting job posts it through every usual check. The screen shows the status:
waiting -> being written -> written -> posted (with the links), or held by a check / problem with the reason. A waiting news can be cancelled.

## 5. Campaigns (owner 28 Nov) - a sponsor's ad in the bottom space of news reels, sample first
Screen **Campaigns** (https://news360-backend.pages.dev/campaigns): sponsor name, ad title (40 characters), ad message (80), ad picture,
pages, start and end date, on every news / a number of news a day (each page) / a number of news in total, on normal / priority / all
news, notes. Same logins as Add news (`DASH_POSTERS`) and the same one-time setup as section 4 (store, website, the two secrets).

How it runs: Submit -> the repository of the campaign's FIRST page makes a sample (its latest posted news reel with the ad in its
place; `poster/promo.py samples`, `promo.yml` - started by that page's posting job, usually ready in 10-20 minutes) -> the sample
video shows on the screen -> **Approve and publish**, **Reject**, or **Retry sample** with points (the title / message are changed
as asked and a new sample is made). Only an approved campaign reaches posted reels: the ad box at the bottom during the news, and
"🤝 Sponsored: <name>" under the first line of the caption. A running campaign can be paused, resumed or stopped; the screen counts
the news it ran on. The sample video is kept about 2 days (the page's media store is cleaned) - Retry sample makes a new one.
The older Google Form promotions (Promo Hub) keep working beside it.

## Updating the website later
After a change to `dashboard/Index.html`: `python dashboard/build_worker.py`, commit, then in Cloudflare upload the new zip
(Deployments -> Create deployment).

Username / password: only in the Apps Script properties and your own note - never in chat, a page or a repository.

## 6. Everything in one place (owner 23 Dec) - Today, Comments, Messages, Followers
Screen **Today** (the first screen): views gained, top posts, new followers, comments and messages of every page, for today / yesterday /
7 days, for all pages or one page, for all platforms or one. **Views** are the views gained in that period, also by older reels.
One-time setup:
1. **Website**: upload the new `dashboard/pages/news360-backend.zip` (section 2, step 5). Views, top posts and followers work after this step.
2. **Store**: replace `Code.gs` with `dashboard/Code.gs` and deploy a **New version** (section 4, step 1). This adds YouTube views and
   subscribers per day (they start counting from that day) and the private place for comments and messages.
3. Messages are private: only the logins in `DASH_POSTERS` see them. Comments are visible to every login.

## 7. Every page, every platform (owner 24 Dec) - posts, comments, messages, insights
Open a page (for example /salem), choose Instagram, Facebook or YouTube, then **Posts**, **Comments**, **Messages** or **Insights**.
Screen **Permission check** (/check) shows for every page which feature works and which token has to be renewed.

Everything is read inside the private store (Google Apps Script) with its OWN tokens. Nothing passes through GitHub, and the tokens
the posting jobs use are not touched.

1. script.google.com -> **News360 Dashboard** (not the posting bridge) -> replace `Code.gs` with `dashboard/Code.gs` -> Save.
2. Project Settings -> Script properties -> add: `IG_TOKEN_<PAGE>` (11 pages), `FB_TOKEN_<PAGE>` (8 pages), `YT_API_KEY`.
   `<PAGE>` = NAMAKKAL, RASIPURAM, COIMBATORE, ERODE, KARUR, SALEM, TIRUPUR, TRICHY, and for Instagram also MADURAI, RANIPET,
   KALLAKURICHI. A page without its token simply stays empty; the others work.
3. In the editor choose the function **setupView** -> Run -> Review permissions -> Allow. It reads the first part and then every 15 minutes.
4. Deploy -> Manage deployments -> pencil -> **New version** -> Deploy. Then upload the new `dashboard/pages/news360-backend.zip` (section 2, step 5).
5. Open /check: everything says "Works", or names the permission or token that is missing.

Permissions to read: Instagram `instagram_business_basic`, `instagram_business_manage_comments`, `instagram_business_manage_messages`,
`instagram_business_manage_insights`. Facebook `pages_show_list`, `pages_read_engagement`, `pages_read_user_content`, `pages_messaging`,
`pages_manage_metadata`, `read_insights`.

Good to know:
- Older history arrives bit by bit in the first hours. What was read once stays in Drive (files `news360-view-...json`) - do not delete them.
- Instagram gives only the newest 20 messages of a chat. Earlier ones stay in the app; from the first reading on, everything is kept here.
- Messages are shown only to the logins in `DASH_POSTERS`.
- Limits: at most 8,000 of the 20,000 outside calls a day and about 40 of the 90 minutes of timed runs a day of the Google account.

## 8. Reply from the backend (owner 24 Dec) - off until it is switched on
Comment reply on Instagram, Facebook and YouTube, message reply on Instagram and Facebook. A reply leaves only when **Send** is pressed.
There is no automatic reply, and nothing can be hidden or deleted here.

1. Take the tokens of section 7 with these permissions as well, so they are made only once: Facebook `pages_manage_engagement`.
   Instagram needs nothing more (its comment and message permissions cover reading and replying).
2. YouTube: Script properties `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN_<PAGE>` per channel, from a login with
   `https://www.googleapis.com/auth/youtube.force-ssl`.
3. Script property `DASH_REPLIERS` = the usernames that may reply, for example `siva`.
4. When viewing works, Script property `REPLY_ON` = `1`. Delete it to switch replying off at once. No new deployment is needed.

A chat can be answered for 24 hours after the viewer's last message (platform rule); then the box closes. The same reply is never sent
twice; when the platform gives no clear answer, the screen asks you to look in the app. Every reply is noted with the login and the time
in `news360-view-sent.json` in your Drive.

## 9. Broadcast channel (owner 26 Dec) - what to send in each page's Instagram channel
Screen **Broadcast channel** (https://news360-backend.pages.dev/channel), for the 8 pages that have a channel. Instagram has no API for
broadcast channels, so nothing is sent from here: the screen makes the text, you paste it.

One-time setup: replace `Code.gs` and deploy a **New version** (section 4, step 1), then upload the new `dashboard/pages/news360-backend.zip`
(section 2, step 5). It uses the Instagram tokens of section 7 and the logins in `DASH_POSTERS`; there is no new setting.

Every day at about 6:30 AM and 6:30 PM, for each page:
1. Choose the page. The list is read from Instagram, so posts made by hand are there too. The 5 most important news are ticked.
   Morning order: power cut, important notice, useful, crime / accident, local. Evening: crime / accident before useful.
   Small arrests, rasipalan and gold rate are at the end and never ticked by themselves; a finished power cut is not shown.
   Above each title stands what it is about (`CLAB` in `Index.html`); a shop's own video is not in the list (known by its caption), send it by hand.
2. Change the ticks or the text if you want, press **Copy**, paste it in the channel, send.
3. Press **அனுப்பிட்டேன்**. Those news never come back (**Undo** if it was a mistake). News of the last 30 hours that were not sent stay on the list.

A new channel (Madurai, Ranipet, Kallakurichi): add the page to `CHAN_PAGES` in `Code.gs` and `CPAGES` in `Index.html`.
The number of channel members cannot be shown: Instagram does not give it to apps.
