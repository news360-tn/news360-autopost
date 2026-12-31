/**
 * News360 team dashboard - the private store + login (Google Apps Script web app).
 * owner 26 Nov: view-only dashboard for all pages (Instagram, Facebook, YouTube). Nothing here touches the posting workflows.
 *
 * Script properties (Project Settings > Script properties) - set by the owner, never in the page or in GitHub:
 *   DASH_USER + DASH_PASS   one shared login            (or)
 *   DASH_USERS              a login per person: "siva:password1,team1:password2"  (no comma or colon inside a password)
 *   DASH_WRITE_KEY          long random text; the collector (GitHub Actions) sends numbers with it
 *   DASH_POSTERS            owner 28 Nov: the usernames that may ADD NEWS ("siva,manju"); every other login stays view-only
 *   SESSION_SECRET          owner 14 Dec: long random text that signs the login tokens (only here, never in GitHub). Until it is set
 *                           the tokens are signed with DASH_WRITE_KEY as before (a warning is logged); setting it logs everyone out once.
 *   VIEW (owner 24 Dec)     IG_TOKEN_<PAGE>, FB_TOKEN_<PAGE> (e.g. IG_TOKEN_SALEM) and YT_API_KEY. They are this project's own
 *                           copies; the posting jobs keep their own. After saving them run setupView once.
 *   REPLY (owner 24 Dec)    REPLY_ON = 1, DASH_REPLIERS = usernames that may reply; for YouTube YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN_<PAGE>
 * Deploy > New deployment > Web app > Execute as: Me > Who has access: Anyone  (without a correct login the page shows nothing).
 * Files in this project: Code.gs (this file) and Index.html (the page).
 */
var DATA_FILE = 'news360-dashboard-data.json';
var MAX_FAILS = 5;
var LOCK_SECONDS = 900;
var TOKEN_HOURS = 12;

function prop_(k) { return (PropertiesService.getScriptProperties().getProperty(k) || '').trim(); }

function users_() {
  var list = {};
  prop_('DASH_USERS').split(',').forEach(function (x) {
    var i = x.indexOf(':');
    if (i > 0) list[x.slice(0, i).trim()] = x.slice(i + 1).trim();
  });
  if (prop_('DASH_USER') && prop_('DASH_PASS')) list[prop_('DASH_USER')] = prop_('DASH_PASS');
  return list;
}

function same_(a, b) {            // compare without stopping at the first different character
  a = String(a); b = String(b);
  var d = a.length ^ b.length;
  for (var i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}

// owner 14 Dec: the login tokens are signed with their own secret (SESSION_SECRET); DASH_WRITE_KEY is a GitHub secret in 7 repos
var secretWarned_ = false;
function secret_() {
  var s = prop_('SESSION_SECRET');
  if (s) return s;
  if (prop_('DASH_WRITE_KEY') && !secretWarned_ && typeof console !== 'undefined') {
    secretWarned_ = true;
    console.warn('SESSION_SECRET is not set - login tokens are still signed with DASH_WRITE_KEY');
  }
  return prop_('DASH_WRITE_KEY');
}

function sign_(msg) {
  var key = secret_() + '|dash-token';
  var sig = Utilities.computeHmacSha256Signature(msg, key);
  return Utilities.base64EncodeWebSafe(sig);
}

function makeToken_(user) {
  var exp = Date.now() + TOKEN_HOURS * 3600 * 1000;
  var body = Utilities.base64EncodeWebSafe(user + '|' + exp);
  return body + '.' + sign_(body);
}

function checkToken_(token) {
  token = String(token || '');
  var i = token.indexOf('.');
  if (i < 1 || !secret_()) return '';
  var body = token.slice(0, i);
  if (!same_(token.slice(i + 1), sign_(body))) return '';
  var parts = Utilities.newBlob(Utilities.base64DecodeWebSafe(body)).getDataAsString().split('|');
  if (parts.length < 2 || Number(parts[parts.length - 1]) < Date.now()) return '';
  return parts.slice(0, -1).join('|');
}

/** called by the page: login(user, pass) -> {ok, token, user} or {ok:false, error} */
function login(user, pass) {
  var cache = CacheService.getScriptCache();
  var id = 'fail_' + String(user || '').toLowerCase().replace(/[^a-z0-9_.-]/g, '').slice(0, 40);
  var fails = Number(cache.get(id) || 0);
  if (fails >= MAX_FAILS) return { ok: false, error: 'Too many wrong tries. Try again in 15 minutes.' };
  var all = users_();
  var ok = false;
  Object.keys(all).forEach(function (u) { if (same_(u, user) && same_(all[u], pass)) ok = true; });
  if (!ok || !secret_()) {
    cache.put(id, String(fails + 1), LOCK_SECONDS);
    return { ok: false, error: 'Wrong username or password.' };
  }
  cache.remove(id);
  return { ok: true, token: makeToken_(String(user)), user: String(user) };
}

function dataFile_() {
  var it = DriveApp.getFilesByName(DATA_FILE);
  return it.hasNext() ? it.next() : null;
}

/** called by the page: getData(token) -> the collector's file as text, or '' */
function getData(token) {
  if (!checkToken_(token)) return JSON.stringify({ error: 'login' });
  var f = dataFile_();
  return f ? f.getBlob().getDataAsString() : JSON.stringify({ posts: [], pages: {}, updated: '', notes: { all: 'No data yet - the collector has not sent numbers.' } });
}

/** the collector (GitHub Actions) sends {"action":"put","key":...,"data":{...}} */
function doPost(e) {
  try {
    var b = JSON.parse(e.postData.contents);
    // owner 26 Nov: the page on its own address (Cloudflare Worker) asks the store the same two questions the Apps Script page does
    if (b.action === 'login') return out_(login(String(b.user || ''), String(b.pass || '')));
    if (b.action === 'data') return ContentService.createTextOutput(getData(b.token)).setMimeType(ContentService.MimeType.JSON);
    // owner 28 Nov: "Add news" - news typed in the backend is kept here until the page's own GitHub job takes it, writes it and posts it
    if (b.action === 'inbox') return out_(inboxGet_(b));      // owner 23 Dec: comments and messages of every page in one place (read only)
    // owner 24 Dec: every page's posts, comments, messages and insights (view = read the store, view_sync = read the platforms now)
    if (b.action === 'view') return out_(viewGet_(b));
    if (b.action === 'view_sync') return out_(viewSyncPage_(b));
    if (b.action === 'reply') return out_(replySend_(b));      // only on a click, only with REPLY_ON (see REPLY)
    if (b.action === 'channel') return out_(chanGet_(b));      // owner 26 Dec: news not yet sent to a page's Instagram broadcast channel
    if (b.action === 'channel_sent') return out_(chanSent_(b));
    if (b.action === 'manual_add') return out_(manualAdd_(b));
    if (b.action === 'manual_list') return out_(manualList_(b));
    if (b.action === 'manual_cancel') return out_(manualCancel_(b));
    // owner 28 Nov: news campaigns (a sponsor's ad on news reels: sample first, published only after the owner approves)
    if (b.action === 'camp_add') return out_(campAdd_(b));
    if (b.action === 'camp_list') return out_(campList_(b));
    if (b.action === 'camp_decide') return out_(campDecide_(b));
    if (['camp_feed', 'camp_used', 'camp_update', 'camp_sample', 'camp_file', 'camp_problem'].indexOf(b.action) >= 0) {
      if (!prop_('DASH_WRITE_KEY') || !same_(b.key || '', prop_('DASH_WRITE_KEY'))) return out_({ ok: false, error: 'refused' });
      return out_(campPipe_(b));
    }
    if (b.action === 'manual_take' || b.action === 'manual_done') {
      if (!prop_('DASH_WRITE_KEY') || !same_(b.key || '', prop_('DASH_WRITE_KEY'))) return out_({ ok: false, error: 'refused' });
      return out_(b.action === 'manual_take' ? manualTake_(b) : manualDone_(b));
    }
    if (b.action !== 'put' || !prop_('DASH_WRITE_KEY') || !same_(b.key || '', prop_('DASH_WRITE_KEY'))) return out_({ ok: false, error: 'refused' });
    try { ytDays_(b.data); } catch (e2) { }      // the YouTube day counts never stop the numbers themselves
    var text = JSON.stringify(b.data);
    var f = dataFile_();
    if (f) f.setContent(text); else DriveApp.createFile(DATA_FILE, text, MimeType.PLAIN_TEXT);
    return out_({ ok: true, bytes: text.length });
  } catch (err) {
    return out_({ ok: false, error: 'bad request' });
  }
}

/* ------------------------------------------------------------------ owner 23 Dec: YOUTUBE PER DAY
 * YouTube gives only the total views and subscribers of the moment. The last reading of each day is kept here (16 days), so the page can
 * show views and subscribers gained today / yesterday / in 7 days, like Instagram. */
var DAYS_FILE = 'news360-dashboard-days.json';
var DAYS_KEEP = 16;

function readJson_(name, empty) {
  var it = DriveApp.getFilesByName(name);
  if (!it.hasNext()) return empty;
  try { return JSON.parse(it.next().getBlob().getDataAsString()) || empty; } catch (e) { return empty; }
}
function writeJson_(name, obj) {
  var it = DriveApp.getFilesByName(name), text = JSON.stringify(obj);
  if (it.hasNext()) it.next().setContent(text); else DriveApp.createFile(name, text, MimeType.PLAIN_TEXT);
}
function dayBack_(day, n) { return new Date(new Date(day + 'T00:00:00Z').getTime() - n * 86400000).toISOString().slice(0, 10); }

/** adds g1 / gy / g7 to the YouTube posts, daily[page].youtube and followers[page].youtube.days / d7, then keeps today's reading */
function ytDays_(data) {
  if (!data || !data.today || !Array.isArray(data.posts)) return;
  var today = data.today, days = readJson_(DAYS_FILE, {}), now = { v: {}, ch: {}, subs: {} };
  data.posts.forEach(function (p) { if (p.platform === 'youtube' && typeof p.views === 'number') now.v[p.id] = p.views; });
  Object.keys(data.followers || {}).forEach(function (pg) {
    var y = data.followers[pg].youtube;
    if (!y) return;
    if (typeof y.views === 'number') now.ch[pg] = y.views;
    if (typeof y.n === 'number') now.subs[pg] = y.n;
  });
  if (!Object.keys(now.v).length && !Object.keys(now.ch).length) return;      // YouTube was not read this time
  var at = function (n) { return n < 0 ? now : days[dayBack_(today, n + 1)]; };      // the reading that closed the day before `n` days ago
  data.posts.forEach(function (p) {
    if (p.platform !== 'youtube' || typeof p.views !== 'number') return;
    var val = function (n) {
      var d = at(n);
      if (!d) return null;
      if (typeof d.v[p.id] === 'number') return d.v[p.id];
      return new Date(p.t).getTime() + 330 * 60000 >= new Date(dayBack_(today, n + 1) + 'T00:00:00Z').getTime() ? 0 : null;
    };
    var a = val(0), y = val(1), w = val(6);
    if (a !== null) p.g1 = Math.max(0, p.views - a);
    if (a !== null && y !== null) p.gy = Math.max(0, a - y);
    if (w !== null) p.g7 = Math.max(0, p.views - w);
  });
  data.daily = data.daily || {};
  Object.keys(now.ch).forEach(function (pg) {
    var views = {}, subs = {};
    for (var n = 0; n < 14; n++) {
      var a = at(n), b = at(n - 1), day = dayBack_(today, n);
      if (!a || !b) continue;
      if (n < 8 && typeof a.ch[pg] === 'number' && typeof b.ch[pg] === 'number') views[day] = Math.max(0, b.ch[pg] - a.ch[pg]);
      if (typeof a.subs[pg] === 'number' && typeof b.subs[pg] === 'number') subs[day] = b.subs[pg] - a.subs[pg];
    }
    if (Object.keys(views).length) { data.daily[pg] = data.daily[pg] || {}; data.daily[pg].youtube = views; }
    var y = data.followers[pg].youtube, w = at(6);
    y.days = subs;
    y.d7 = w && typeof w.subs[pg] === 'number' && typeof y.n === 'number' ? y.n - w.subs[pg] : null;
  });
  days[today] = now;
  Object.keys(days).sort().slice(0, -DAYS_KEEP).forEach(function (d) { delete days[d]; });
  writeJson_(DAYS_FILE, days);
}

/* ------------------------------------------------------------------ owner 24 Dec: VIEW - posts, comments, messages and insights of every page
 * Read here, inside this private project, with this project's own tokens (Script properties). Nothing passes through GitHub.
 *   IG_TOKEN_<PAGE>  Instagram-login token   FB_TOKEN_<PAGE>  never-expiring Page token   YT_API_KEY  public YouTube data
 * What was read once stays in Drive (news360-view-<page>-<platform>-c.json = posts, comments, insight days; ...-m.json = messages), so the
 * history grows beyond what the platforms give back (Instagram: details of only the 20 newest messages of a chat).
 * viewSync runs every 15 minutes (setupView starts it), at most VIEW_SECONDS long: first the newest of every page, then older history.
 * A missing token or permission is written down per page and feature (Permission check screen) and never stops another page.
 * Error texts are never logged: an address can carry a token. */
var INBOX_FILE = 'news360-inbox.json';      // the newest comments and chats of every page, for the screens that show all pages
var INBOX_PAGES = ['namakkal', 'rasipuram', 'coimbatore', 'erode', 'karur', 'salem', 'tirupur', 'trichy', 'madurai', 'ranipet', 'kallakurichi'];
var VIEW_PL = ['instagram', 'facebook', 'youtube'];
var VIEW_STATE = 'news360-view-state.json';
var VIEW_SECONDS = 25;                 // one run; a Google account has 90 minutes of timed runs a day for ALL its scripts
var VIEW_DAY_CALLS = 8000;             // of the 20,000 outside calls a day Google gives the account
var VIEW_BATCH = 12;                   // calls sent side by side
var VIEW_FRESH_MIN = 3;                // opening a page reads the platforms again only after this many minutes
var VIEW_DAYS = 28;                    // insight days read the first time
var IG_API = 'https://graph.instagram.com/', FB_API = 'https://graph.facebook.com/v26.0/', YT_API = 'https://www.googleapis.com/youtube/v3/';
var MSG_FIELDS = 'id,created_time,from,to,message';

function has_(o, k) { return Object.prototype.hasOwnProperty.call(o || {}, k); }
function vKey_(page, pl) { return page + '-' + pl; }
// owner 31 Dec: the pages Instagram suspended - their Instagram and Facebook are not asked at all (no reading, no reply, no token renewal). The same
// list as poster/pages_off.json; take a page out when Instagram has given it back, then save and deploy a new version
var PAGES_OFF = ['rasipuram', 'tirupur', 'madurai', 'ranipet', 'kallakurichi', 'news360tn'];
function pageOff_(page) { return PAGES_OFF.indexOf(String(page || '').toLowerCase()) >= 0; }
function vToken_(page, pl) { return pl === 'youtube' ? prop_('YT_API_KEY') : pageOff_(page) ? '' : prop_((pl === 'instagram' ? 'IG_TOKEN_' : 'FB_TOKEN_') + page.toUpperCase()); }
function isoT_(t) { var d = new Date(String(t || '').replace(/\+0000$/, 'Z')); return isNaN(d.getTime()) ? '' : d.toISOString(); }
function qs_(o) { return Object.keys(o).filter(function (k) { return o[k] !== undefined && o[k] !== null && o[k] !== ''; }).map(function (k) { return k + '=' + encodeURIComponent(o[k]); }).join('&'); }
function first_(s, n) { return clip_(String(s || '').split('\n')[0], n); }

/* ---- the private files. A file that exists but cannot be read is never replaced (its history would be lost). */
function vRead_(S, name, empty) {
  S.ids = S.ids || {};
  var f = null;
  if (S.ids[name]) { try { f = DriveApp.getFileById(S.ids[name]); } catch (e) { f = null; } }
  if (!f) { var it = DriveApp.getFilesByName(name); if (!it.hasNext()) return empty; f = it.next(); S.ids[name] = f.getId(); }
  return JSON.parse(f.getBlob().getDataAsString());
}
function vWrite_(S, name, obj) {
  S.ids = S.ids || {};
  var text = JSON.stringify(obj), it;
  if (!S.ids[name]) { it = DriveApp.getFilesByName(name); if (it.hasNext()) S.ids[name] = it.next().getId(); }
  if (S.ids[name]) DriveApp.getFileById(S.ids[name]).setContent(text); else S.ids[name] = DriveApp.createFile(name, text, MimeType.PLAIN_TEXT).getId();
}
function vState_() {
  var it = DriveApp.getFilesByName(VIEW_STATE);
  if (it.hasNext()) { try { return JSON.parse(it.next().getBlob().getDataAsString()); } catch (e) { } }      // only reading positions: they are built again
  return { p: {}, ids: {} };
}
function vFile_(page, pl, kind) { return 'news360-view-' + vKey_(page, pl) + '-' + kind + '.json'; }
var V_EMPTY = { c: function () { return { posts: {}, comments: {}, days: {} }; }, m: function () { return { threads: {} }; } };

/** one run's working set: state, opened files, tasks waiting */
function vBox_(S, seconds) {
  var B = { S: S, open: {}, dirty: {}, q: [], later: [], end: Date.now() + seconds * 1000, calls: 0, now: new Date().toISOString() };
  B.file = function (page, pl, kind) {
    var n = vFile_(page, pl, kind);
    if (!B.open[n]) B.open[n] = vRead_(S, n, null) || V_EMPTY[kind]();
    return B.open[n];
  };
  B.touch = function (page, pl, kind) { B.dirty[vFile_(page, pl, kind)] = [page, pl, kind]; };
  B.st = function (page, pl) {
    var k = vKey_(page, pl);
    return (S.p[k] = S.p[k] || { feat: {}, back: {} });
  };
  return B;
}

/* ---- the platforms' answers in the owner's words */
var V_PERM = {
  instagram: { login: 'instagram_business_basic', posts: 'instagram_business_basic', comments: 'instagram_business_manage_comments', messages: 'instagram_business_manage_messages', insights: 'instagram_business_manage_insights' },
  facebook: { login: 'pages_show_list', posts: 'pages_read_engagement', comments: 'pages_read_user_content', messages: 'pages_messaging, pages_manage_metadata', insights: 'read_insights' },
  youtube: { login: 'YT_API_KEY', posts: 'YT_API_KEY', comments: 'YT_API_KEY' }
};
function vWhy_(page, pl, feat, code, sub, http) {
  var name = pl === 'youtube' ? 'YT_API_KEY' : (pl === 'instagram' ? 'IG_TOKEN_' : 'FB_TOKEN_') + page.toUpperCase();
  code = Number(code) || 0;
  if (code === 190 || code === 102 || http === 401) return ['token', 'Token காலாவதி அல்லது தவறு. புதிய token எடுத்து ' + name + ' என்ற இடத்தில் save பண்ணுங்கள்.'];
  if (code === 10 || code === 3 || code === 230 || code === 298 || (code >= 200 && code < 300) || http === 403) return ['perm', 'Permission இல்லை: ' + V_PERM[pl][feat] + '. இதை சேர்த்து புதிய token எடுத்து ' + name + ' என்ற இடத்தில் save பண்ணுங்கள்.'];
  if (code === 4 || code === 17 || code === 32 || code === 613 || code === 80002 || http === 429) return ['limit', 'அதிக முறை கேட்டதால் platform தற்காலிகமாக நிறுத்தியது. தானாக மீண்டும் முயற்சிக்கும்.'];
  if (!http || http >= 500 || code === 1 || code === 2) return ['later', 'Platform பதில் தரவில்லை. தானாக மீண்டும் முயற்சிக்கும்.'];
  return ['error', 'படிக்க முடியவில்லை (error ' + (code || http) + (sub ? '/' + sub : '') + ').'];
}
function vFeat_(B, t, ok, err) {
  var f = B.st(t.page, t.pl).feat, o = f[t.feat] || {};
  if (ok) f[t.feat] = { ok: 1, at: B.now };
  else { f[t.feat] = { ok: 0, at: B.now, kind: err[0], msg: err[1], since: o.ok === 0 && o.since ? o.since : B.now }; }
}

/** runs the waiting tasks {page, pl, feat, url, done(answer), fail(kind)} until none is left or the time / the day's calls are over */
function vRun_(B) {
  var S = B.S, day = istDay_();
  if (S.day !== day) { S.day = day; S.calls = 0; }
  while ((B.q.length || B.later.length) && Date.now() < B.end && S.calls < VIEW_DAY_CALLS) {
    if (!B.q.length) B.q = B.later.splice(0, VIEW_BATCH);
    var batch = B.q.splice(0, VIEW_BATCH).filter(function (t) {
      return !(B.dead || {})[vKey_(t.page, t.pl)] && !(B.dead || {})[vKey_(t.page, t.pl) + '-' + t.feat];
    }), res;
    if (!batch.length) continue;
    S.calls += batch.length; B.calls += batch.length;
    try { res = UrlFetchApp.fetchAll(batch.map(function (t) { return { url: t.url, muteHttpExceptions: true }; })); } catch (e) { res = null; }
    batch.forEach(function (t, i) {
      var http = 0, d = null;
      try { http = res[i].getResponseCode(); d = JSON.parse(res[i].getContentText()); } catch (e2) { d = null; }
      if (d && http < 400 && !d.error) {
        try { t.done(d); vFeat_(B, t, true); } catch (e3) { vFeat_(B, t, false, ['error', 'பதிலை அல்லது சேமித்த file-ஐ படிக்க முடியவில்லை.']); }
        return;
      }
      var er = (d && d.error) || {}, code = er.code, reason = t.pl === 'youtube' && er.errors && er.errors[0] ? er.errors[0].reason : '';
      if (t.pl === 'youtube') code = 0;
      var why = reason === 'quotaExceeded' || reason === 'rateLimitExceeded' ? ['limit', 'YouTube-ன் இன்றைய அளவு முடிந்தது. நாளை தானாக தொடரும்.'] : vWhy_(t.page, t.pl, t.feat, code, er.error_subcode, http);
      if (t.fail && t.fail(why[0], code)) return;            // this answer is normal for this one item
      vFeat_(B, t, false, why);
      B.dead = B.dead || {};
      if (why[0] === 'token') B.dead[vKey_(t.page, t.pl)] = 1; else B.dead[vKey_(t.page, t.pl) + '-' + t.feat] = 1;      // not asked again in this run
    });
  }
}

/* ---- tasks: Instagram and Facebook */
function mins_(t) { return t ? (Date.now() - new Date(t).getTime()) / 60000 : 1e9; }
function vPrint_(x) { return Utilities.base64EncodeWebSafe(Utilities.computeHmacSha256Signature(JSON.stringify(x), 'print')).slice(0, 16); }

function vMeta_(B, page, pl) {
  var tok = vToken_(page, pl), st = B.st(page, pl), ig = pl === 'instagram', base = ig ? IG_API : FB_API;
  st.set = tok ? 1 : 0;
  if (!tok) { st.feat = {}; return; }
  var add = function (feat, path, q, done, later, fail) { q.access_token = tok; (later ? B.later : B.q).push({ page: page, pl: pl, feat: feat, url: base + path + '?' + qs_(q), done: done, fail: fail }); };

  var mine = function (w) { return !!w && ((w.id && (String(w.id) === String(st.uid) || String(w.id) === String(st.sid))) || (!!st.name && (w.username || w.name) === st.name)); };

  /* comments of one post, page by page; replies go under their comment */
  var readComments = function (pid, after, later) {
    var q = ig ? { fields: 'id,text,username,timestamp,like_count,replies{id,text,username,timestamp,like_count}', limit: 50 }
               : { fields: 'id,message,created_time,from,parent{id},like_count', filter: 'stream', limit: 100 };
    q.after = after;
    add('comments', pid + '/comments', q, function (d) {
      var F = B.file(page, pl, 'c'), p = F.posts[pid], list = d.data || [];
      if (!p) return;
      list.forEach(function (c) {
        var row = function (r) { return { id: String(r.id), u: clip_(ig ? r.username : (r.from || {}).name, 80), x: clip_(ig ? r.text : r.message, 2200), t: isoT_(ig ? r.timestamp : r.created_time), l: r.like_count || 0,
                                          me: (ig ? !!st.name && r.username === st.name : mine(r.from)) ? 1 : 0 }; };
        var parent = !ig && c.parent && c.parent.id ? String(c.parent.id) : '';
        if (parent) {
          var top = F.comments[parent] || (F.comments[parent] = { id: parent, p: pid, u: '', x: '', t: isoT_(c.created_time), l: 0, me: 0, r: [] });
          vMerge_(top.r, row(c));
          return;
        }
        var n = row(c), o = F.comments[n.id];
        n.p = pid; n.r = o ? o.r : [];
        ((c.replies || {}).data || []).forEach(function (r) { vMerge_(n.r, row(r)); });
        F.comments[n.id] = n;
      });
      var next = d.paging && d.paging.next && ((d.paging.cursors || {}).after);
      if (next && list.length) readComments(pid, next, true);
      else { p.cr = p.cc; p.cf = 0; }
      if (!after && !list.length && p.cc > 0 && ig) p.ce = 1; else delete p.ce;      // a count without text: hidden comments, or the permission is missing
      B.touch(page, pl, 'c');
    }, later, function (kind) {
      if (kind !== 'error') return false;
      var F = B.file(page, pl, 'c'), p = F.posts[pid];      // a deleted post: three tries, then left alone
      if (p) { p.cf = (p.cf || 0) + 1; if (p.cf >= 3) p.cr = p.cc; B.touch(page, pl, 'c'); }
      return true;
    });
  };
  var waitingPosts = function (n, later) {
    var P = B.file(page, pl, 'c').posts;
    Object.keys(P).filter(function (i) { return P[i].cc > 0 && P[i].cr !== P[i].cc; }).sort(function (a, b) { return P[a].t < P[b].t ? 1 : -1; }).slice(0, n)
      .forEach(function (i) { readComments(i, '', later); });
  };

  /* posts with likes and comment counts: newest = every run, older pages of the list = history */
  var postsQ = function (after, limit) {
    return ig ? { fields: 'id,caption,timestamp,permalink,media_type,media_product_type,like_count,comments_count', limit: limit, after: after }
              : { fields: 'id,message,created_time,permalink_url,shares,reactions.summary(true).limit(0),comments.summary(true).filter(stream).limit(0)', limit: Math.min(limit, 25), after: after };
  };
  var savePosts = function (list) {
    var F = B.file(page, pl, 'c');
    list.forEach(function (m) {
      var id = String(m.id), p = F.posts[id] || {};
      p.x = first_(ig ? m.caption : m.message, 160) || p.x || ''; p.t = isoT_(ig ? m.timestamp : m.created_time); p.url = safeLink_(ig ? m.permalink : m.permalink_url);
      p.l = ig ? m.like_count : ((m.reactions || {}).summary || {}).total_count; p.cc = (ig ? m.comments_count : ((m.comments || {}).summary || {}).total_count) || 0;
      if (ig) p.k = m.media_product_type === 'REELS' ? 'reel' : 'post'; else p.sh = (m.shares || {}).count || 0;
      if (p.l === undefined || p.l === null) p.l = null;
      if (ig && Date.now() - new Date(p.t).getTime() < 3 * 86400000) p.d = clip_(m.caption, 900); else delete p.d;      // owner 26 Dec: the Broadcast channel screen knows a shop's video by it; only for new posts
      F.posts[id] = p;
    });
    B.touch(page, pl, 'c');
  };
  var olderPosts = function (n) {
    if (st.back.posts === 'done' || st.back.posts === undefined || n < 1) return;
    add('posts', 'me/' + (ig ? 'media' : 'published_posts'), postsQ(st.back.posts, 50), function (d) {
      savePosts(d.data || []);
      var c = d.paging && d.paging.next && (d.paging.cursors || {}).after;
      st.back.posts = c && (d.data || []).length ? c : 'done';
      waitingPosts(8, true); olderPosts(n - 1);
    }, true);
  };
  var newest = function () {
    add('posts', 'me/' + (ig ? 'media' : 'published_posts'), postsQ('', 25), function (d) {
      var list = d.data || [], print = vPrint_(list.map(function (m) { return [m.id, ig ? m.comments_count : ((m.comments || {}).summary || {}).total_count]; }));
      if (print !== st.fpC || mins_(st.fullC) > 60) { savePosts(list); st.fpC = print; st.fullC = B.now; waitingPosts(15); }
      if (st.back.posts === undefined) st.back.posts = (d.paging && d.paging.next && (d.paging.cursors || {}).after) || 'done';
      if (st.back.posts !== 'done') olderPosts(3);
    });
  };

  /* messages */
  var saveThreads = function (list) {
    var F = B.file(page, pl, 'm');
    list.forEach(function (c) {
      var id = String(c.id), h = F.threads[id] || (F.threads[id] = { u: '', uid: '', t: '', m: [] }), ms = (c.messages || {}).data || [];
      var other = ((c.participants || {}).data || []).filter(function (w) { return !mine(w); })[0] || ms.map(function (m) { return m.from; }).filter(function (w) { return w && !mine(w); })[0];
      if (other) { h.u = clip_(other.username || other.name, 80); h.uid = String(other.id || h.uid); }
      vAddMsgs_(h, ms, mine);
      h.t = isoT_(c.updated_time) || (h.m.length ? h.m[h.m.length - 1].t : '');
      var pg = (c.messages || {}).paging || {};
      if (h.old === undefined && pg.next) delete st.back.deep;
      if (h.old === undefined) h.old = pg.next ? (ig ? 'closed' : (pg.cursors || {}).after || 'closed') : '';      // '' = the chat is here from its first message
    });
    B.touch(page, pl, 'm');
  };
  var deeper = function (n) {      // Facebook only: older messages of the chats, one page of 50 at a time
    if (ig || n < 1 || st.back.deep === 'done') return;
    var T = B.file(page, pl, 'm').threads, id = Object.keys(T).filter(function (i) { return T[i].old && T[i].old !== 'closed'; })[0];
    if (!id) { st.back.deep = 'done'; return; }
    add('messages', id + '/messages', { fields: MSG_FIELDS, limit: 50, after: T[id].old }, function (d) {
      vAddMsgs_(T[id], d.data || [], mine);
      T[id].old = (d.data || []).length ? (d.paging && d.paging.next && (d.paging.cursors || {}).after) || '' : 'closed';
      B.touch(page, pl, 'm'); deeper(n - 1);
    }, true, function (kind) { if (kind !== 'error' && kind !== 'perm') return false; T[id].old = 'closed'; B.touch(page, pl, 'm'); deeper(n - 1); return true; });
  };
  var chats = function (after, n) {
    add('messages', 'me/conversations', { platform: ig ? 'instagram' : 'messenger', limit: 20, after: after, fields: 'id,updated_time,participants,messages.limit(20){' + MSG_FIELDS + '}' }, function (d) {
      var list = d.data || [], next = d.paging && d.paging.next && (d.paging.cursors || {}).after, print = vPrint_(list.map(function (c) { return [c.id, c.updated_time]; }));
      if (after || print !== st.fpM) { if (list.length) saveThreads(list); if (!after) st.fpM = print; }
      if (after || st.back.chats === undefined) st.back.chats = next && list.length ? next : 'done';
      if (st.back.chats !== 'done' && n > 0) chats(st.back.chats, n - 1);
      else deeper(5);
    }, !!after);
  };

  /* insights: page numbers of each day; views of the newest Facebook posts */
  var insights = function () {
    if (mins_(st.insAt) < 180) return;
    st.insAt = B.now;
    var today = istDay_(), dayCall = function (day, later) {
      var from = Math.floor(new Date(day + 'T00:00:00+05:30').getTime() / 1000);
      add('insights', 'me/insights', { metric: 'views,reach,total_interactions,accounts_engaged,likes,comments,shares,saves,profile_links_taps', metric_type: 'total_value', period: 'day', since: from, until: from + 86399 }, function (d) {
        var o = {}; (d.data || []).forEach(function (m) { if (m.total_value && typeof m.total_value.value === 'number') o[m.name] = m.total_value.value; });
        B.file(page, pl, 'c').days[day] = o; B.touch(page, pl, 'c');
      }, later);
    };
    if (ig) {
      dayCall(today); dayCall(dayBack_(today, 1));
      for (var i = 2, n = 0; i < VIEW_DAYS && n < 8; i++) { var d0 = dayBack_(today, i); if (!has_(B.file(page, pl, 'c').days, d0)) { dayCall(d0, true); n++; } }
      if (n && !(st.feat.insights && !st.feat.insights.ok)) st.insAt = '';      // more days are still missing: again in the next run
      return;
    }
    add('insights', 'me/insights', { metric: 'page_media_view,page_total_media_view_unique,page_daily_follows_unique', period: 'day', since: dayBack_(today, VIEW_DAYS), until: today }, function (d) {
      var F = B.file(page, pl, 'c'), name = { page_media_view: 'views', page_total_media_view_unique: 'reach', page_daily_follows_unique: 'follows' };
      (d.data || []).forEach(function (m) { (m.values || []).forEach(function (v) {
        var day = dayBack_(String(v.end_time).slice(0, 10), 1); if (typeof v.value === 'number') { F.days[day] = F.days[day] || {}; F.days[day][name[m.name] || m.name] = v.value; } }); });
      B.touch(page, pl, 'c');
    });
    add('insights', 'me/published_posts', { fields: 'id,insights.metric(post_media_view,post_total_media_view_unique){name,values}', limit: 50 }, function (d) {
      var F = B.file(page, pl, 'c');
      (d.data || []).forEach(function (m) { var p = F.posts[String(m.id)]; if (p) ((m.insights || {}).data || []).forEach(function (x) { var v = ((x.values || [])[0] || {}).value; if (typeof v === 'number') p[x.name === 'post_media_view' ? 'v' : 'rc'] = v; }); });
      B.touch(page, pl, 'c');
    });
  };

  var all = function () { newest(); chats('', 3); insights(); };
  if (st.uid && st.tk === vPrint_(tok) && mins_(st.meAt) < 360) { all(); return; }
  add('login', 'me', { fields: ig ? 'id,user_id,username,followers_count,media_count' : 'id,name,followers_count' }, function (d) {
    var nm = ig ? d.username : d.name;
    var uid = String(ig ? d.user_id || d.id : d.id);
    if (st.uid && st.uid !== uid) { st.wrong = clip_(nm, 80); B.dead = B.dead || {}; B.dead[vKey_(page, pl)] = 1; return; }      // a token of another page must never mix two histories
    delete st.wrong;
    st.uid = uid; st.sid = String(d.id || ''); st.name = nm; st.fol = d.followers_count; st.meAt = B.now; st.tk = vPrint_(tok);
    all();
  });
}
function vTmp_(list, r) { if (r.me) for (var i = 0; i < list.length; i++) if (list[i].tmp && list[i].x === r.x) { list.splice(i, 1); return; } }      // the reply shown at once gives way to the platform's own row
function vMerge_(list, r) { for (var i = 0; i < list.length; i++) if (list[i].id === r.id) { list[i] = r; return; } vTmp_(list, r); list.push(r); list.sort(function (a, b) { return a.t < b.t ? -1 : 1; }); }
function vAddMsgs_(h, list, mine) {
  var have = {}; h.m.forEach(function (m) { have[m.id] = 1; });
  list.forEach(function (m) { if (has_(have, String(m.id))) return; var r = { id: String(m.id), me: mine(m.from) ? 1 : 0, x: clip_(m.message, 4000), t: isoT_(m.created_time) }; vTmp_(h.m, r); h.m.push(r); });
  h.m.sort(function (a, b) { return a.t < b.t ? -1 : 1; });
}
function safeLink_(u) { u = String(u || ''); return /^https:\/\/[^\s"'<>]+$/.test(u) ? u.slice(0, 400) : ''; }

/* ---- tasks: YouTube (public data, one key) */
function vTube_(B, page) {
  var key = prop_('YT_API_KEY'), st = B.st(page, 'youtube'), pl = 'youtube';
  st.set = key ? 1 : 0;
  if (!key) { st.feat = {}; return; }
  if (!st.uid) {
    if (B.channels === undefined) { B.channels = {}; try { var f = dataFile_(); if (f) B.channels = JSON.parse(f.getBlob().getDataAsString()).followers || {}; } catch (e) { } }
    st.uid = ((B.channels[page] || {}).youtube || {}).channel || '';
    if (!st.uid) { st.none = 1; return; }
    delete st.none;
  }
  var add = function (feat, path, q, done, later) { q.key = key; (later ? B.later : B.q).push({ page: page, pl: pl, feat: feat, url: YT_API + path + '?' + qs_(q), done: done }); };
  var row = function (c) { var s = c.snippet || {}; return { id: String(c.id), u: clip_(s.authorDisplayName, 80), x: clip_(s.textOriginal || s.textDisplay, 2200), t: isoT_(s.publishedAt), l: s.likeCount || 0, me: (s.authorChannelId || {}).value === st.uid ? 1 : 0 }; };
  var threads = function (after, n) {
    add('comments', 'commentThreads', { part: 'snippet,replies', allThreadsRelatedToChannelId: st.uid, order: 'time', maxResults: 100, textFormat: 'plainText', pageToken: after }, function (d) {
      var list = d.items || [], print = vPrint_(list.map(function (t) { return [t.id, (t.snippet || {}).totalReplyCount]; }));
      if (after || print !== st.fpC) {
        var F = B.file(page, pl, 'c');
        list.forEach(function (t) {
          var s = t.snippet || {}, c = row(s.topLevelComment || {}), o = F.comments[c.id];
          c.p = String(s.videoId || ''); c.r = o ? o.r : [];
          ((t.replies || {}).comments || []).forEach(function (r) { vMerge_(c.r, row(r)); });
          F.comments[c.id] = c;
          if ((s.totalReplyCount || 0) > c.r.length) add('comments', 'comments', { part: 'snippet', parentId: c.id, maxResults: 100, textFormat: 'plainText' }, function (e) {
            (e.items || []).forEach(function (r) { vMerge_(c.r, row(r)); }); B.touch(page, pl, 'c'); }, true);
        });
        B.touch(page, pl, 'c'); if (!after) st.fpC = print;
      }
      if (after || st.back.chats === undefined) st.back.chats = d.nextPageToken || 'done';
      if (st.back.chats !== 'done' && n > 0) threads(st.back.chats, n - 1);
    }, !!after);
  };
  var videos = function (after, n) {
    add('posts', 'playlistItems', { part: 'contentDetails', playlistId: 'UU' + st.uid.slice(2), maxResults: 50, pageToken: after }, function (d) {
      var ids = (d.items || []).map(function (i) { return (i.contentDetails || {}).videoId; }).filter(Boolean);
      if (after || st.back.posts === undefined) st.back.posts = d.nextPageToken || 'done';
      if (ids.length) add('posts', 'videos', { part: 'snippet,statistics', id: ids.join(',') }, function (e) {
        var F = B.file(page, pl, 'c'), num = function (x) { return x === undefined ? null : Number(x); };
        (e.items || []).forEach(function (v) { var s = v.statistics || {}, p = F.posts[v.id] || (F.posts[v.id] = {});
          p.x = clip_(v.snippet.title, 160); p.t = isoT_(v.snippet.publishedAt); p.url = 'https://www.youtube.com/watch?v=' + v.id; p.v = num(s.viewCount); p.l = num(s.likeCount); p.cc = num(s.commentCount) || 0; });
        B.touch(page, pl, 'c');
      }, !!after);
      if (st.back.posts !== 'done' && n > 0) videos(st.back.posts, n - 1);
    }, !!after);
  };
  threads('', 2);
  if (mins_(st.fullC) > 60) { st.fullC = B.now; videos('', 4); }
  if (mins_(st.meAt) > 360) add('login', 'channels', { part: 'snippet,statistics', id: st.uid }, function (d) {
    var c = (d.items || [])[0]; if (!c) throw new Error('no channel');
    st.name = clip_(c.snippet.title, 80); st.fol = c.statistics.hiddenSubscriberCount ? null : Number(c.statistics.subscriberCount); st.meAt = B.now;
  });
}

/* ---- one round */
function vRound_(pages, seconds) {
  var lock = LockService.getUserLock();      // its own lock: Add news and Campaigns never wait for a round
  if (!lock.tryLock(1000)) return { ok: false, busy: true };
  try {
    var S = vState_(), B = vBox_(S, seconds);
    pages = pages.slice().sort(function (a, b) { return String((S.at || {})[a] || '') < String((S.at || {})[b] || '') ? -1 : 1; });      // the page read longest ago goes first
    S.at = S.at || {};
    pages.forEach(function (pg) { if (Date.now() > B.end) return;
      VIEW_PL.forEach(function (pl) { try { if (pl === 'youtube') vTube_(B, pg); else vMeta_(B, pg, pl); } catch (e) { vFeat_(B, { page: pg, pl: pl, feat: 'posts' }, false, ['error', 'சேமித்த file-ஐ படிக்க முடியவில்லை; அது மாற்றப்படவில்லை.']); } });
    });
    vRun_(B);
    pages.forEach(function (pg) { if (!B.q.some(function (t) { return t.page === pg; })) S.at[pg] = new Date().toISOString(); });
    vSave_(B);
    return { ok: true, calls: B.calls };
  } finally { lock.releaseLock(); }
}
function vSave_(B) {
  var S = B.S, dirty = Object.keys(B.dirty), box = null;
  dirty.forEach(function (n) {
    var d = B.dirty[n], st = B.st(d[0], d[1]), F = B.open[n];
    vWrite_(S, n, F);
    if (d[2] === 'c') { st.nPosts = Object.keys(F.posts).length; var l = vComments_(F); st.nCom = l.length; st.nOpen = l.filter(vOpen_).length; }
    else { var t = Object.keys(F.threads); st.nChats = t.length; st.nWait = t.filter(function (i) { return !vAnswered_(F.threads[i]); }).length; }
    box = box || readJson_(INBOX_FILE, {});
    var pg = box[d[0]] = box[d[0]] || {}; pg.pl = pg.pl || {}; pg.at = B.now;
    var part = pg.pl[d[1]] = pg.pl[d[1]] || { comments: [], messages: [] };
    if (d[2] === 'c') part.comments = vComments_(F).slice(0, 60).map(function (c) { return { platform: d[1], page: d[0], id: c.id, post: d[1] === 'youtube' ? c.p : (F.posts[c.p] || {}).x || '', url: (F.posts[c.p] || {}).url || '', user: c.u, text: c.x.slice(0, 600), t: c.t, answered: !vOpen_(c) }; });
    else part.messages = vThreads_(F).slice(0, 25).map(function (h) { var x = F.threads[h.id].m; return { platform: d[1], page: d[0], id: h.id, user: h.u, t: h.t, answered: h.a === 1,
      url: d[1] === 'instagram' ? 'https://www.instagram.com/direct/inbox/' : 'https://business.facebook.com/latest/inbox/all', last: x.slice(-4).reverse().map(function (m) { return { me: !!m.me, text: (m.x || V_MEDIA).slice(0, 500), t: m.t }; }) }; });
    if (d[2] === 'c' && d[1] === 'instagram') { pg.counts = {}; Object.keys(F.posts).sort(function (x, y) { return F.posts[x].t < F.posts[y].t ? 1 : -1; }).slice(0, 300).forEach(function (i) { pg.counts[i] = [F.posts[i].l, F.posts[i].cc]; }); }
  });
  if (box) writeJson_(INBOX_FILE, box);
  writeJson_(VIEW_STATE, S);
}
var V_MEDIA = '(photo, video, share or sticker)';
function vComments_(F) { return Object.keys(F.comments).map(function (i) { return F.comments[i]; }).filter(function (c) { return !c.me || c.r.some(function (r) { return !r.me; }); }).sort(function (a, b) { return a.t < b.t ? 1 : -1; }); }
function vOpen_(c) { var l = c.r.length ? c.r[c.r.length - 1] : c; return !l.me; }      // the last word is a viewer's
function vAnswered_(h) { return !h.m.length || !!h.m[h.m.length - 1].me; }
function vThreads_(F) {
  return Object.keys(F.threads).map(function (i) { var h = F.threads[i], l = h.m[h.m.length - 1] || {}; return { id: i, u: h.u, t: h.t || l.t || '', a: vAnswered_(h) ? 1 : 0, x: (l.x || (l.id ? V_MEDIA : '')).slice(0, 160), me: l.me || 0, n: h.m.length }; })
    .sort(function (a, b) { return a.t < b.t ? 1 : -1; });
}

/** every 15 minutes (time trigger) */
function viewSync() {
  try { vTokens_(); } catch (e) { }
  vRound_(INBOX_PAGES, VIEW_SECONDS);
}
/** this project's own Instagram tokens live 60 days: renewed once a week */
function vTokens_() {
  var P = PropertiesService.getScriptProperties(), last = {};
  try { last = JSON.parse(prop_('VIEW_RENEWED') || '{}'); } catch (e) { }
  INBOX_PAGES.forEach(function (p) {
    var k = 'IG_TOKEN_' + p.toUpperCase(), t = prop_(k);
    if (!t || pageOff_(p) || Date.now() - (last[p] || 0) < 7 * 86400000) return;
    last[p] = Date.now() - 6 * 86400000;      // a refused renewal is tried again after a day (Instagram renews a token only when it is 24 hours old)
    try {
      var d = JSON.parse(UrlFetchApp.fetch(IG_API + 'refresh_access_token?' + qs_({ grant_type: 'ig_refresh_token', access_token: t }), { muteHttpExceptions: true }).getContentText());
      if (d.access_token) { P.setProperty(k, d.access_token); last[p] = Date.now(); }
    } catch (e) { }
    P.setProperty('VIEW_RENEWED', JSON.stringify(last));
  });
}
/** run ONCE from the editor (Run > setupView, then Allow) after the tokens are saved: starts the reading every 15 minutes */
function setupView() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'viewSync') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('viewSync').timeBased().everyMinutes(15).create();
  viewSync();
}

/* ---- the website's questions. Comments, posts and insights: every login. Messages: only the logins in DASH_POSTERS. */
function vWho_(b) {
  var user = checkToken_(b.token);
  if (!user) return { error: 'login' };
  return { user: user, can: canPost_(user) };
}
function inboxGet_(b) {
  var w = vWho_(b);
  if (w.error) return { ok: false, error: 'login' };
  var all = readJson_(INBOX_FILE, {}), S = vState_(), out = {};
  INBOX_PAGES.forEach(function (p) {
    var o = { at: '', comments: [], messages: [], counts: {}, notes: {} }, a = all[p] || {};
    o.at = a.at || ''; o.counts = a.counts || {};
    VIEW_PL.forEach(function (pl) {
      var part = (a.pl || {})[pl] || {}, f = (S.p[vKey_(p, pl)] || {}).feat || {};
      o.comments = o.comments.concat(part.comments || []);
      if (w.can) o.messages = o.messages.concat(part.messages || []);
      ['login', 'comments', 'messages'].forEach(function (k) { if (f[k] && !f[k].ok) o.notes[k === 'login' ? pl : pl + '_' + k] = f[k].msg; });
    });
    out[p] = o;
  });
  return { ok: true, messages_ok: w.can, pages: out };
}
function inboxList(token) { return inboxGet_({ token: token }); }      // the same question inside Apps Script (google.script.run)

function viewFeat_(S, page, pl) {
  var st = S.p[vKey_(page, pl)] || {}, F = st.feat || {}, o = {};
  Object.keys(V_PERM[pl]).forEach(function (k) { o[k] = F[k] ? { ok: F[k].ok, at: F[k].at, msg: F[k].msg || '', perm: V_PERM[pl][k] } : { ok: null, perm: V_PERM[pl][k] }; });
  return { set: vToken_(page, pl) ? 1 : 0, none: st.none || 0, wrong: st.wrong || '', name: st.name || '', fol: st.fol === undefined ? null : st.fol, feat: o, posts: st.nPosts || 0, comments: st.nCom || 0, open: st.nOpen || 0, chats: st.nChats || 0, wait: st.nWait || 0,
           older: st.set && !st.none && ((st.back || {}).posts !== 'done' || (st.back || {}).chats !== 'done') ? 1 : 0 };
}
/** {token, part, page, pl, id, off, open, q} -> one screen's part, 40 rows at a time */
function viewGet_(b) {
  var w = vWho_(b);
  if (w.error) return { ok: false, error: 'login' };
  var S = vState_(), part = String(b.part || '');
  if (part === 'check') {
    var all = {};
    INBOX_PAGES.forEach(function (p) { all[p] = {}; VIEW_PL.forEach(function (x) { all[p][x] = viewFeat_(S, p, x); }); });
    return { ok: true, pages: all, reply: { on: replyOn_() ? 1 : 0, can: canReply_(w.user) ? 1 : 0, yt: INBOX_PAGES.filter(function (p) { return ytLogin_(p); }) }, calls: S.day === istDay_() ? S.calls || 0 : 0, max: VIEW_DAY_CALLS };
  }
  var page = clip_(b.page, 20).toLowerCase(), pl = String(b.pl || ''), off = Math.max(0, Math.floor(Number(b.off) || 0)), N = 40, q = clip_(b.q, 80).toLowerCase(), id = clip_(b.id, 200);
  if (INBOX_PAGES.indexOf(page) < 0 || VIEW_PL.indexOf(pl) < 0) return { ok: false, error: 'unknown page' };
  var head = { ok: true, page: page, pl: pl, part: part, at: (S.at || {})[page] || '', info: viewFeat_(S, page, pl), messages_ok: w.can, reply: replyInfo_(w.user, page, pl) };
  var cut = function (list) { head.total = list.length; head.off = off; head.items = list.slice(off, off + N); return head; };
  try {
    if (part === 'chats' || part === 'chat') {
      if (!w.can) { head.items = []; head.total = 0; return head; }
      var M = vRead_(S, vFile_(page, pl, 'm'), null) || V_EMPTY.m();
      if (part === 'chats') return cut(vThreads_(M).filter(function (h) { return (!b.open || !h.a) && (!q || (h.u + ' ' + M.threads[h.id].m.map(function (m) { return m.x; }).join(' ')).toLowerCase().indexOf(q) >= 0); }));
      if (!has_(M.threads, id)) return { ok: false, error: 'Not found.' };
      var h = M.threads[id], end = Math.max(0, h.m.length - off);      // newest at the end; off = how many of the newest are already on the screen
      head.id = id; head.user = h.u; head.total = h.m.length; head.off = off; head.older = h.old ? (h.old === 'closed' ? 'closed' : 'loading') : '';
      head.until = h.uid ? replyUntil_(h) : '';
      head.items = h.m.slice(Math.max(0, end - 60), end);
      return head;
    }
    var F = vRead_(S, vFile_(page, pl, 'c'), null) || V_EMPTY.c(), pub = function (i) { var p = F.posts[i]; return { id: i, x: p.x, t: p.t, url: p.url, k: p.k, v: p.v, rc: p.rc, l: p.l, c: p.cc, sh: p.sh }; };
    if (part === 'posts') return cut(Object.keys(F.posts).filter(function (i) { return !q || (F.posts[i].x || '').toLowerCase().indexOf(q) >= 0; }).sort(function (x, y) { return F.posts[x].t < F.posts[y].t ? 1 : -1; }).map(pub));
    if (part === 'comments') return cut(vComments_(F).filter(function (c) { return (!b.open || vOpen_(c)) && (!q || (c.u + ' ' + c.x + ' ' + c.r.map(function (r) { return r.u + ' ' + r.x; }).join(' ')).toLowerCase().indexOf(q) >= 0); })
      .map(function (c) { return { id: c.id, u: c.u, x: c.x, t: c.t, l: c.l, me: c.me, r: c.r, p: c.p, on: (F.posts[c.p] || {}).x || '', url: (F.posts[c.p] || {}).url || '' }; }));
    if (part === 'post') {
      if (!has_(F.posts, id)) return { ok: false, error: 'Not found.' };
      head.post = pub(id); head.ins = pl === 'instagram' ? vPostIns_(S, page, id, F.posts[id]) : null;
      return cut(vComments_(F).filter(function (c) { return c.p === id; }));
    }
    if (part === 'days') { head.days = F.days; return head; }
  } catch (e) { return { ok: false, error: 'சேமித்த file-ஐ படிக்க முடியவில்லை.' }; }
  return { ok: false, error: 'bad request' };
}
/** the insight numbers of one Instagram post, asked when it is opened (kept 30 minutes) */
function vPostIns_(S, page, id, p) {
  var tok = vToken_(page, 'instagram'), cache = CacheService.getScriptCache(), k = 'ins_' + id, had = cache.get(k);
  if (had) return JSON.parse(had);
  if (!tok || !/^\d+$/.test(id)) return null;
  try {
    var r = UrlFetchApp.fetch(IG_API + id + '/insights?' + qs_({ metric: 'views,reach,likes,comments,saved,shares,total_interactions' + (p.k === 'reel' ? ',ig_reels_avg_watch_time' : ''), access_token: tok }), { muteHttpExceptions: true });
    var d = JSON.parse(r.getContentText()), o = {};
    if (d.error) return { error: vWhy_(page, 'instagram', 'insights', d.error.code, d.error.error_subcode, r.getResponseCode())[1] };
    (d.data || []).forEach(function (m) { var v = m.total_value ? m.total_value.value : ((m.values || [])[0] || {}).value; if (typeof v === 'number') o[m.name] = v; });
    cache.put(k, JSON.stringify(o), 1800);
    return o;
  } catch (e) { return null; }
}
/** the page was opened, or "Check now": reads this page's platforms now (at most every VIEW_FRESH_MIN minutes) */
function viewSyncPage_(b) {
  var w = vWho_(b);
  if (w.error) return { ok: false, error: 'login' };
  var page = clip_(b.page, 20).toLowerCase();
  if (INBOX_PAGES.indexOf(page) < 0) return { ok: false, error: 'unknown page' };
  var cache = CacheService.getScriptCache(), k = 'vsync_' + page;
  if (cache.get(k)) return { ok: true, fresh: true };
  cache.put(k, '1', VIEW_FRESH_MIN * 60);
  var r = vRound_([page], 20);
  if (r.busy) cache.remove(k);
  return r;
}
function viewGet(req) { return viewGet_(req || {}); }
function viewSyncPage(req) { return viewSyncPage_(req || {}); }

/* ------------------------------------------------------------------ owner 24 Dec: REPLY - only on a click in the backend, never by itself
 * Script properties: REPLY_ON = 1 switches it on (without it nothing can be sent); DASH_REPLIERS = the logins that may reply ("siva").
 *   YouTube: YT_REFRESH_TOKEN_<PAGE> with YT_CLIENT_ID_<PAGE> + YT_CLIENT_SECRET_<PAGE>, or one YT_CLIENT_ID + YT_CLIENT_SECRET for all.
 * Only a comment or chat already in the store can be answered. A chat closes 24 hours after the viewer's last message (platform rule).
 * Every try is written to news360-view-sent.json (private Drive) BEFORE it is sent; the same reply is never sent twice. */
var SENT_FILE = 'news360-view-sent.json';
var SENT_SAME_MIN = 15;                // the same text to the same comment / chat is refused for this long
var REPLY_HOURS = 24;

function replyOn_() { return /^(1|on|yes|true)$/i.test(prop_('REPLY_ON')); }
function canReply_(user) {
  var u = String(user || '').trim().toLowerCase();
  return !!u && prop_('DASH_REPLIERS').split(',').map(function (x) { return x.trim().toLowerCase(); }).indexOf(u) >= 0;
}
function ytLogin_(page) {
  var P = page.toUpperCase(), a = [prop_('YT_CLIENT_ID_' + P) || prop_('YT_CLIENT_ID'), prop_('YT_CLIENT_SECRET_' + P) || prop_('YT_CLIENT_SECRET'), prop_('YT_REFRESH_TOKEN_' + P)];
  return a[0] && a[1] && a[2] ? a : null;
}
function replyInfo_(user, page, pl) { return { on: replyOn_() ? 1 : 0, can: canReply_(user) ? 1 : 0, login: (pl === 'youtube' ? !!ytLogin_(page) : !!vToken_(page, pl)) ? 1 : 0 }; }
/** the chat's window: when it closes, or '' when the viewer never wrote */
function replyUntil_(h) {
  for (var i = h.m.length - 1; i >= 0; i--) if (!h.m[i].me) return new Date(new Date(h.m[i].t).getTime() + REPLY_HOURS * 3600000).toISOString();
  return '';
}
function bytes_(s) { return unescape(encodeURIComponent(s)).length; }

/** {token, page, pl, kind: comment | message, id, text, nonce} -> {ok} | {ok:false, error, unsure} */
function replySend_(b) {
  var user = checkToken_(b.token);
  if (!user) return { ok: false, error: 'login' };
  if (!replyOn_()) return { ok: false, error: 'Reply இன்னும் on பண்ணவில்லை (Script property REPLY_ON).' };
  if (!canReply_(user)) return { ok: false, error: 'இந்த login-க்கு reply அனுமதி இல்லை (Script property DASH_REPLIERS).' };
  var page = clip_(b.page, 20).toLowerCase(), pl = String(b.pl || ''), kind = String(b.kind || ''), id = clip_(b.id, 200), nonce = clip_(b.nonce, 40), text = String(b.text || '').replace(/\r/g, '').trim();
  if (INBOX_PAGES.indexOf(page) < 0 || VIEW_PL.indexOf(pl) < 0 || (kind !== 'comment' && kind !== 'message') || (pl === 'youtube' && kind === 'message') || !/^[A-Za-z0-9-]{8,40}$/.test(nonce)) return { ok: false, error: 'bad request' };
  if (!text) return { ok: false, error: 'Reply எழுதுங்கள்.' };
  if (kind === 'message' && pl === 'instagram' ? bytes_(text) > 1000 : text.length > 2000) return { ok: false, error: 'Reply மிக நீளம். சுருக்கி அனுப்புங்கள்.' };
  if (!replyInfo_(user, page, pl).login) return { ok: false, error: pl === 'youtube' ? 'YouTube reply-க்கு YT_REFRESH_TOKEN_' + page.toUpperCase() + ' தேவை.' : 'இந்த page-ன் token இல்லை.' };
  var S = vState_(), to = '', F;
  try { F = vRead_(S, vFile_(page, pl, kind === 'message' ? 'm' : 'c'), null); } catch (e) { return { ok: false, error: 'சேமித்த file-ஐ படிக்க முடியவில்லை. சிறிது நேரம் கழித்து முயற்சிக்கவும்.' }; }
  if (kind === 'comment') {
    if (!F || !has_(F.comments, id)) return { ok: false, error: 'Not found.' };
  } else {
    if (!F || !has_(F.threads, id) || !F.threads[id].uid) return { ok: false, error: 'Not found.' };
    var until = replyUntil_(F.threads[id]);
    if (!until || new Date(until).getTime() <= Date.now()) return { ok: false, error: '24 மணி நேரம் முடிந்தது. App-ல் reply பண்ணுங்கள்.' };
    to = F.threads[id].uid;
  }
  // written down first, then sent: a second click, another tab or a repeated request finds it here
  var mark = vPrint_([page, pl, kind, id, text]), entry = { n: nonce, h: mark, at: new Date().toISOString(), by: user, page: page, pl: pl, kind: kind, id: id, text: text, state: 'sending' };
  var held = locked_(function () {
    var list = vRead_(S, SENT_FILE, []);
    var dup = list.filter(function (x) { return x.state !== 'failed' && (x.n === nonce || (x.h === mark && mins_(x.at) < SENT_SAME_MIN)); })[0];
    if (dup) return dup;
    list.push(entry); vWrite_(S, SENT_FILE, list.slice(-2000));
    return null;
  });
  if (held) return held.state === 'sent' ? { ok: false, sent: true, error: 'இதே reply ஏற்கனவே அனுப்பப்பட்டது.' } : { ok: false, unsure: true, error: 'இதே reply அனுப்ப முயற்சி நடந்தது. App-ல் பார்த்து உறுதி செய்யுங்கள்.' };
  var r = replyCall_(page, pl, kind, id, to, text);
  try { locked_(function () {
    var list = vRead_(S, SENT_FILE, []); list.forEach(function (x) { if (x.n === nonce && x.at === entry.at) x.state = r.ok ? 'sent' : r.unsure ? 'unsure' : 'failed'; }); vWrite_(S, SENT_FILE, list);
  }); } catch (e) { }      // it stays "sending": still never sent twice
  if (r.ok) replyShow_(page, pl, kind, id, text);
  return r;
}
function replyCall_(page, pl, kind, id, to, text) {
  var res, d, tok, feat = kind === 'message' ? 'messages' : 'comments', opt = { method: 'post', muteHttpExceptions: true, contentType: 'application/json' };
  try {
    if (pl === 'youtube') {
      var y = ytLogin_(page), a;
      try { a = JSON.parse(UrlFetchApp.fetch('https://oauth2.googleapis.com/token', { method: 'post', muteHttpExceptions: true, payload: { client_id: y[0], client_secret: y[1], refresh_token: y[2], grant_type: 'refresh_token' } }).getContentText()); } catch (e) { a = {}; }
      if (!a.access_token) return { ok: false, error: 'YouTube login வேலை செய்யவில்லை. YT_REFRESH_TOKEN_' + page.toUpperCase() + ' புதிதாக எடுக்க வேண்டும்.' };
      opt.headers = { Authorization: 'Bearer ' + a.access_token }; opt.payload = JSON.stringify({ snippet: { parentId: id, textOriginal: text } });
      res = UrlFetchApp.fetch(YT_API + 'comments?part=snippet', opt);
    } else {
      tok = vToken_(page, pl); opt.headers = { Authorization: 'Bearer ' + tok };
      if (kind === 'message') { opt.payload = JSON.stringify(pl === 'instagram' ? { recipient: { id: to }, message: { text: text } } : { recipient: { id: to }, messaging_type: 'RESPONSE', message: { text: text } }); res = UrlFetchApp.fetch((pl === 'instagram' ? IG_API : FB_API) + 'me/messages', opt); }
      else { opt.payload = JSON.stringify({ message: text }); res = UrlFetchApp.fetch((pl === 'instagram' ? IG_API : FB_API) + id + (pl === 'instagram' ? '/replies' : '/comments'), opt); }
    }
  } catch (e) { return { ok: false, unsure: true, error: 'பதில் வரவில்லை. Reply போயிருக்கலாம்; app-ல் பார்த்து உறுதி செய்யுங்கள்.' }; }
  var http = res.getResponseCode();
  try { d = JSON.parse(res.getContentText()); } catch (e2) { d = null; }
  if (http < 300 && d && !d.error) return { ok: true };
  if (http >= 500 || !d) return { ok: false, unsure: true, error: 'Platform சரியாக பதில் தரவில்லை. App-ல் பார்த்து உறுதி செய்யுங்கள்.' };
  var er = d.error || {}, reason = er.errors && er.errors[0] ? er.errors[0].reason : '';
  if (pl === 'youtube') return { ok: false, error: reason === 'insufficientPermissions' || /scope/i.test(String(er.message)) ? 'YouTube permission இல்லை: youtube.force-ssl. புதிய login தேவை.' : reason === 'quotaExceeded' ? 'YouTube-ன் இன்றைய அளவு முடிந்தது.' : 'YouTube reply-ஐ ஏற்கவில்லை (' + clip_(String(reason).replace(/[^A-Za-z]/g, ''), 40) + ' ' + http + ').' };
  if (kind === 'message' && Number(er.code) === 10 && /^(2534022|2018278)$/.test(String(er.error_subcode))) return { ok: false, error: '24 மணி நேரம் முடிந்தது. App-ல் reply பண்ணுங்கள்.' };
  var w = vWhy_(page, pl, feat, er.code, er.error_subcode, http);
  return { ok: false, error: w[0] === 'perm' && pl === 'facebook' && kind === 'comment' ? w[1].replace('pages_read_user_content', 'pages_manage_engagement') : w[0] === 'later' || w[0] === 'limit' ? 'Platform இப்போது ஏற்கவில்லை. சிறிது நேரம் கழித்து மீண்டும் அனுப்புங்கள்.' : w[1].replace('படிக்க முடியவில்லை', 'Reply போகவில்லை') };
}
/** shows the reply at once; the next reading replaces this row by the platform's own */
function replyShow_(page, pl, kind, id, text) {
  var lock = LockService.getUserLock();
  if (!lock.tryLock(3000)) return;
  try {
    var B = vBox_(vState_(), 5), k = kind === 'message' ? 'm' : 'c', F = B.file(page, pl, k), t = new Date().toISOString();
    if (kind === 'message') F.threads[id].m.push({ id: 'tmp-' + t, tmp: 1, me: 1, x: text, t: t }); else F.comments[id].r.push({ id: 'tmp-' + t, tmp: 1, u: '', x: text, t: t, l: 0, me: 1 });
    B.touch(page, pl, k); vSave_(B);
  } catch (e) { } finally { lock.releaseLock(); }
}
function replySend(req) { return replySend_(req || {}); }

/* ------------------------------------------------------------------ owner 26 Dec: BROADCAST CHANNEL - the owner copies the text and sends it himself
 * Instagram has no API for broadcast channels, so nothing is ever sent from here. The posts are the page's own Instagram posts as they were
 * read for the Posts screen, so a post made by hand is among them. "I have sent it" is kept in one private Drive file; such a news is not
 * offered again. Only the logins in DASH_POSTERS. */
var CHAN_FILE = 'news360-channel-sent.json';
var CHAN_PAGES = ['namakkal', 'rasipuram', 'coimbatore', 'erode', 'karur', 'salem', 'tirupur', 'trichy'];      // add a page here (and in Index.html) when its channel is made
var CHAN_HOURS = 30;                   // a post older than this is no longer offered
var CHAN_KEEP_DAYS = 10;

function chanWho_(b) {
  var w = vWho_(b);
  if (w.error) return w;
  return w.can ? w : { error: 'This login can only view. The owner adds logins in the DASH_POSTERS setting.' };
}
function chanRead_() {                 // a damaged or unreachable file stops here: sent news must never look unsent, and the file is never overwritten
  var it = DriveApp.getFilesByName(CHAN_FILE);
  if (!it.hasNext()) return { sent: {}, last: {} };
  var o = JSON.parse(it.next().getBlob().getDataAsString());
  if (!o || !o.sent || !o.last) throw new Error('channel file');
  return o;
}
/** {token, page} -> the page's posts of the last CHAN_HOURS that were not sent, newest first, and when each page was sent last */
function chanGet_(b) {
  var w = chanWho_(b);
  if (w.error) return { ok: false, error: w.error };
  var page = clip_(b.page, 20).toLowerCase();
  if (CHAN_PAGES.indexOf(page) < 0) return { ok: false, error: 'unknown page' };
  try {
    var S = vState_(), C = chanRead_(), done = C.sent[page] || {}, P = (vRead_(S, vFile_(page, 'instagram', 'c'), null) || V_EMPTY.c()).posts, from = Date.now() - CHAN_HOURS * 3600000;
    var items = Object.keys(P).filter(function (i) { return P[i].url && new Date(P[i].t).getTime() >= from && !has_(done, i); })
      .sort(function (x, y) { return P[x].t < P[y].t ? 1 : -1; }).slice(0, 80).map(function (i) { return { id: i, x: P[i].x || '', t: P[i].t, url: P[i].url, l: P[i].l || 0, d: P[i].d || '' }; });
    return { ok: true, page: page, at: (S.at || {})[page] || '', set: vToken_(page, 'instagram') ? 1 : 0, items: items, last: C.last };
  } catch (e) { return { ok: false, error: 'The saved list could not be read. Try again in a moment.' }; }
}
/** {token, page, ids:[..], undo} -> these news are sent (or, with undo, not sent after all) */
function chanSent_(b) {
  var w = chanWho_(b);
  if (w.error) return { ok: false, error: w.error };
  var page = clip_(b.page, 20).toLowerCase(), ids = (Array.isArray(b.ids) ? b.ids : []).map(String).filter(function (i) { return /^\d{1,30}$/.test(i); }).slice(0, 80);
  if (CHAN_PAGES.indexOf(page) < 0) return { ok: false, error: 'unknown page' };
  if (!ids.length) return { ok: false, error: 'No news chosen.' };
  try {
    return locked_(function () {
      var C = chanRead_(), now = new Date().toISOString(), old = new Date(Date.now() - CHAN_KEEP_DAYS * 86400000).toISOString(), p = C.sent[page] = C.sent[page] || {};
      ids.forEach(function (i) { if (b.undo) delete p[i]; else p[i] = now; });
      Object.keys(p).forEach(function (i) { if (p[i] < old) delete p[i]; });
      var times = Object.keys(p).map(function (i) { return p[i]; }).sort();
      if (times.length) C.last[page] = times[times.length - 1]; else delete C.last[page];
      writeJson_(CHAN_FILE, C);
      return { ok: true, last: C.last };
    });
  } catch (e) { return { ok: false, error: 'Could not save. Try again.' }; }
}
function chanGet(req) { return chanGet_(req || {}); }
function chanSent(req) { return chanSent_(req || {}); }

function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

/* ------------------------------------------------------------------ owner 28 Nov: ADD NEWS (typed in the backend, posted by the pipeline)
 * Script property DASH_POSTERS = the usernames that may add news, e.g. "siva,manju" (everyone else stays view-only).
 * A request waits here ("waiting") until the page's GitHub job takes it ("taken"), writes the story and saves it in the page's Sheet
 * ("filed"); the posting job then posts it ("posted", with the links) or holds it ("held", with the reason). */
var REQ_FILE = 'news360-manual-requests.json';
var REQ_PAGES = ['namakkal', 'coimbatore', 'erode', 'karur', 'salem', 'tirupur', 'trichy'];
var REQ_KEEP = 200;                    // requests kept in the list
var REQ_DAY_MAX = 30;                  // per login per day
var REQ_IMG_MAX = 4 * 1024 * 1024;     // one picture, at most 4 MB
var REQ_RETAKE_MIN = 45;               // a request taken but never finished (the job crashed) is offered again after this
var REQ_TRIES = 3;
var REQ_OPEN_HOURS = 24;               // a posted request is followed this long for its Facebook / YouTube links

function canPost_(user) {
  var u = String(user || '').trim().toLowerCase();
  return !!u && prop_('DASH_POSTERS').split(',').map(function (x) { return x.trim().toLowerCase(); }).indexOf(u) >= 0;
}
function reqFile_() { var it = DriveApp.getFilesByName(REQ_FILE); return it.hasNext() ? it.next() : null; }
function reqRead_() {
  var f = reqFile_();
  if (!f) return [];
  try { var l = JSON.parse(f.getBlob().getDataAsString()); return Array.isArray(l) ? l : []; } catch (e) { return []; }
}
function reqWrite_(list) {
  list = list.slice(-REQ_KEEP);
  var text = JSON.stringify(list), f = reqFile_();
  if (f) f.setContent(text); else DriveApp.createFile(REQ_FILE, text, MimeType.PLAIN_TEXT);
  var pending = {};                    // page -> requests the pipeline still has to look at; the cheap answer for the 5-minute check
  list.forEach(function (r) { if (reqOpen_(r)) pending[r.page] = (pending[r.page] || 0) + 1; });
  PropertiesService.getScriptProperties().setProperty('REQ_PENDING', JSON.stringify(pending));
}
function reqOpen_(r) {
  if (r.status === 'waiting' || r.status === 'taken' || r.status === 'filed' || r.status === 'held') return true;
  var l = r.links || {};
  return r.status === 'posted' && !(l.facebook && l.youtube) && (Date.now() - new Date(r.at).getTime()) < REQ_OPEN_HOURS * 3600000;
}
function locked_(fn) {
  var lock = LockService.getScriptLock();
  lock.waitLock(25000);
  try { return fn(); } finally { lock.releaseLock(); }
}
function clip_(s, n) { return String(s === null || s === undefined ? '' : s).replace(/\r/g, '').trim().slice(0, n); }
function reqPublic_(r) {
  return { id: r.id, at: r.at, by: r.by, page: r.page, kind: r.kind, format: r.format || 'reel', head: String(r.text || r.link || '').slice(0, 90), link: r.link, old: r.old,
           image: r.image ? 1 : 0, status: r.status, msg: r.msg || '', story: r.story || '', links: r.links || {} };
}
function trashImage_(r) {
  if (!r.image_id) return;
  try { DriveApp.getFileById(r.image_id).setTrashed(true); } catch (e) { }
  r.image_id = '';
}

/** the page: {token, page, kind, format, text, details, link, old, note, image:{type, data(base64)}} -> {ok, id} */
function manualAdd_(b) {
  var user = checkToken_(b.token);
  if (!user) return { ok: false, error: 'login' };
  if (!canPost_(user)) return { ok: false, error: 'This login can only view. The owner adds logins that may post in the DASH_POSTERS setting.' };
  var page = clip_(b.page, 20).toLowerCase();
  if (REQ_PAGES.indexOf(page) < 0) return { ok: false, error: 'Choose the district page.' };
  var kind = b.kind === 'followup' ? 'followup' : 'new';
  var format = ['reel', 'post', 'carousel'].indexOf(b.format) >= 0 ? b.format : 'reel';      // reel (normal) | post (ONE poster) | carousel (2 or more slides)
  var text = clip_(b.text, 6000), details = clip_(b.details, 3000), note = clip_(b.note, 1500), link = clip_(b.link, 500), old = clip_(b.old, 500);
  if (link && !/^https?:\/\/[^\s<>"']+$/i.test(link)) return { ok: false, error: 'The news link must start with http:// or https://' };
  if (!text && !link) return { ok: false, error: 'Give the news content or a news link.' };
  if (!link && text.length < 80) return { ok: false, error: 'The news content is too short (at least 80 characters) - give the full details.' };
  if (kind === 'followup' && !old) return { ok: false, error: 'For a follow-up, give the link or the RN number of the earlier post.' };
  var bytes = null, type = '';
  if (b.image && b.image.data) {
    type = String(b.image.type || '').toLowerCase();
    if (['image/jpeg', 'image/png', 'image/webp'].indexOf(type) < 0) return { ok: false, error: 'The picture must be a JPG, PNG or WEBP file.' };
    try { bytes = Utilities.base64Decode(String(b.image.data)); } catch (e) { return { ok: false, error: 'The picture could not be read.' }; }
    if (!bytes.length || bytes.length > REQ_IMG_MAX) return { ok: false, error: 'The picture is larger than 4 MB.' };
  }
  return locked_(function () {
    var list = reqRead_(), now = new Date(), day = Utilities.formatDate(now, 'Asia/Kolkata', 'yyyy-MM-dd');
    if (list.filter(function (r) { return r.by === user && r.day === day; }).length >= REQ_DAY_MAX) return { ok: false, error: 'Daily limit reached (' + REQ_DAY_MAX + ' news per login).' };
    var same = list.filter(function (r) { return r.page === page && r.text === text && r.link === link && (r.status === 'waiting' || r.status === 'taken') ; });
    if (same.length) return { ok: false, error: 'The same news is already waiting (' + same[0].id + ').' };
    var id = 'BN-' + Utilities.formatDate(now, 'Asia/Kolkata', 'yyMMdd-HHmmss') + '-' + Math.floor(100 + Math.random() * 900);
    var imageId = bytes ? DriveApp.createFile(Utilities.newBlob(bytes, type, 'news360-manual-' + id)).getId() : '';
    list.push({ id: id, at: now.toISOString(), day: day, by: user, page: page, kind: kind, format: format, text: text, details: details, link: link, old: old, note: note,
                image: imageId ? 1 : 0, image_id: imageId, image_type: type, status: 'waiting', msg: '', story: '', links: {}, tries: 0 });
    reqWrite_(list);
    return { ok: true, id: id };
  });
}

/** the page: {token} -> {ok, can_post, pages, items: the last 30 requests, newest first} */
function manualList_(b) {
  var user = checkToken_(b.token);
  if (!user) return { ok: false, error: 'login' };
  var can = canPost_(user);
  return { ok: true, can_post: can, pages: REQ_PAGES, items: can ? reqRead_().slice(-30).reverse().map(reqPublic_) : [] };
}

/** the page: {token, id} - only a request that still waits can be cancelled */
function manualCancel_(b) {
  var user = checkToken_(b.token);
  if (!user) return { ok: false, error: 'login' };
  if (!canPost_(user)) return { ok: false, error: 'This login can only view.' };
  return locked_(function () {
    var list = reqRead_(), r = list.filter(function (x) { return x.id === String(b.id || ''); })[0];
    if (!r) return { ok: false, error: 'Not found.' };
    if (r.status !== 'waiting') return { ok: false, error: 'It was already taken by the pipeline and cannot be cancelled here.' };
    r.status = 'cancelled'; r.msg = 'cancelled by ' + user; trashImage_(r);
    reqWrite_(list);
    return { ok: true };
  });
}

/** the pipeline (key): {pages:[..], peek:true} -> {waiting: n, open:[{id, page, story, status, links}]} without changing anything;
 *  {pages:[..], max: 2} -> {items:[the waiting requests, now "taken", each with its picture as base64]} */
function manualTake_(b) {
  var pages = (b.pages || []).map(function (p) { return String(p).toLowerCase(); });
  if (b.peek) {
    var pend = {};
    try { pend = JSON.parse(prop_('REQ_PENDING') || '{}'); } catch (e) { }
    var camp = 0, cpend = {};      // campaigns whose sample this page's repository has to make (their first page)
    try { cpend = JSON.parse(prop_('CAMP_PENDING') || '{}'); } catch (e2) { }
    pages.forEach(function (p) { camp += cpend[p] || 0; });
    if (!pages.some(function (p) { return pend[p]; })) return { ok: true, waiting: 0, open: [], camp: camp };      // nothing for this page: no Drive read
    var all = reqRead_().filter(function (r) { return pages.indexOf(r.page) >= 0; });
    return { ok: true, camp: camp, waiting: all.filter(waiting_).length,
             open: all.filter(function (r) { return r.story && reqOpen_(r) && r.status !== 'waiting' && r.status !== 'taken'; })
                      .map(function (r) { return { id: r.id, page: r.page, story: r.story, status: r.status, links: r.links || {} }; }) };
  }
  return locked_(function () {
    var list = reqRead_(), out = [], max = Math.max(1, Math.min(3, Number(b.max) || 2)), changed = false;
    list.forEach(function (r) {
      if (pages.indexOf(r.page) < 0 || !waiting_(r)) return;
      if ((r.tries || 0) >= REQ_TRIES) { r.status = 'problem'; r.msg = 'could not be written after ' + REQ_TRIES + ' tries - add it again'; trashImage_(r); changed = true; return; }
      if (out.length >= max) return;
      r.status = 'taken'; r.taken_at = new Date().toISOString(); r.tries = (r.tries || 0) + 1; changed = true;
      var item = { id: r.id, at: r.at, by: r.by, page: r.page, kind: r.kind, format: r.format || 'reel', text: r.text, details: r.details, link: r.link, old: r.old, note: r.note, image: null };
      if (r.image_id) {
        try { item.image = { type: r.image_type, data: Utilities.base64Encode(DriveApp.getFileById(r.image_id).getBlob().getBytes()) }; } catch (e) { item.image = null; }
      }
      out.push(item);
    });
    if (changed) reqWrite_(list);
    return { ok: true, items: out };
  });
}
function waiting_(r) {
  return r.status === 'waiting' || (r.status === 'taken' && Date.now() - new Date(r.taken_at || r.at).getTime() > REQ_RETAKE_MIN * 60000);
}

/** the pipeline (key): {id, status: filed|posted|held|problem|waiting, story, msg, links:{instagram, facebook, youtube}} */
function manualDone_(b) {
  var ok = ['filed', 'posted', 'held', 'problem', 'waiting'];
  if (ok.indexOf(b.status) < 0) return { ok: false, error: 'bad status' };
  return locked_(function () {
    var list = reqRead_(), r = list.filter(function (x) { return x.id === String(b.id || ''); })[0];
    if (!r) return { ok: false, error: 'not found' };
    if (r.status === 'cancelled') return { ok: true, cancelled: true };
    r.status = b.status;
    if (b.story) r.story = clip_(b.story, 20);
    if (b.msg !== undefined) r.msg = clip_(b.msg, 500);
    if (b.links) { r.links = r.links || {}; ['instagram', 'facebook', 'youtube'].forEach(function (k) { if (b.links[k]) r.links[k] = clip_(b.links[k], 300); }); }
    r.updated = new Date().toISOString();
    if (b.status !== 'waiting') trashImage_(r);      // the picture is on the page's own media store now (or the request ended)
    reqWrite_(list);
    return { ok: true };
  });
}

/* ------------------------------------------------------------------ owner 28 Nov: NEWS CAMPAIGNS (a sponsor's ad in the bottom space of news reels)
 * The owner adds a campaign in the backend: sponsor, ad title and message, picture, pages, start and end date, on every news / a number
 * of news a day / a number of news in total, on normal / priority / all news, notes. The page's own job (poster/promo.py, promo.yml)
 * makes a SAMPLE reel - a real news reel of the page with the ad in its place - and sends its link here. Nothing is published until
 * the owner presses Approve: "sample_needed" -> "sample_ready" -> "approved" | "rejected"; "Retry sample" with points = "changes"
 * (the points are applied, a new sample is made); an approved campaign can be paused and resumed. Same logins as Add news (DASH_POSTERS). */
var CAMP_FILE = 'news360-campaigns.json';
var CAMP_KEEP = 150;
var CAMP_NEWS = ['mixed', 'normal', 'priority'];
var CAMP_MODES = ['all', 'per_day', 'total'];

function campFile_() { var it = DriveApp.getFilesByName(CAMP_FILE); return it.hasNext() ? it.next() : null; }
function campRead_() {
  var f = campFile_();
  if (!f) return [];
  try { var l = JSON.parse(f.getBlob().getDataAsString()); return Array.isArray(l) ? l : []; } catch (e) { return []; }
}
function campWrite_(list) {
  list = list.slice(-CAMP_KEEP);
  var text = JSON.stringify(list), f = campFile_();
  if (f) f.setContent(text); else DriveApp.createFile(CAMP_FILE, text, MimeType.PLAIN_TEXT);
  var pend = {};                       // first page -> campaigns that wait for a sample; the cheap answer for the 5-minute check
  list.forEach(function (c) { if ((c.status === 'sample_needed' || c.status === 'changes') && c.pages[0]) pend[c.pages[0]] = (pend[c.pages[0]] || 0) + 1; });
  PropertiesService.getScriptProperties().setProperty('CAMP_PENDING', JSON.stringify(pend));
}
function istDay_() { return Utilities.formatDate(new Date(), 'Asia/Kolkata', 'yyyy-MM-dd'); }
function campPublic_(c) {
  var today = istDay_(), u = c.used || {}, n = 0;
  Object.keys(u).forEach(function (k) { if (k.slice(-10) === today) n += u[k]; });
  return { id: c.id, at: c.at, by: c.by, brand: c.brand, title: c.title, message: c.message, pages: c.pages, start: c.start, end: c.end, mode: c.mode, count: c.count,
           news: c.news, note: c.note || '', image: c.image_id ? 1 : 0, status: (c.status === 'approved' && today > c.end) ? 'ended' : c.status, points: c.points || '',
           sample: c.sample || null, used_total: c.used_total || 0, used_today: n, msg: c.msg || '' };
}
function campWho_(b) {
  var user = checkToken_(b.token);
  if (!user) return { error: 'login' };
  if (!canPost_(user)) return { error: 'This login can only view. The owner adds logins that may post in the DASH_POSTERS setting.' };
  return { user: user };
}

/** the page: {token, brand, title, message, pages:[..], start, end, mode, count, news, note, image:{type, data}} -> {ok, id} */
function campAdd_(b) {
  var who = campWho_(b);
  if (who.error) return { ok: false, error: who.error };
  var brand = clip_(b.brand, 60), title = clip_(b.title, 40), message = clip_(b.message, 80), note = clip_(b.note, 1500);
  var pages = (Array.isArray(b.pages) ? b.pages : []).map(function (p) { return String(p).toLowerCase(); }).filter(function (p, i, a) { return REQ_PAGES.indexOf(p) >= 0 && a.indexOf(p) === i; });
  var start = clip_(b.start, 10), end = clip_(b.end, 10), day = /^\d{4}-\d{2}-\d{2}$/;
  var mode = CAMP_MODES.indexOf(b.mode) >= 0 ? b.mode : 'all', news = CAMP_NEWS.indexOf(b.news) >= 0 ? b.news : 'mixed', count = Math.floor(Number(b.count) || 0);
  if (!brand) return { ok: false, error: 'Give the sponsor name.' };
  if (!title) return { ok: false, error: 'Give the ad title (the big line, at most 40 characters).' };
  if (!pages.length) return { ok: false, error: 'Choose at least one page.' };
  if (!day.test(start) || !day.test(end)) return { ok: false, error: 'Give the start date and the end date.' };
  if (end < start) return { ok: false, error: 'The end date is before the start date.' };
  if (end < istDay_()) return { ok: false, error: 'The end date is already over.' };
  if (mode !== 'all' && (count < 1 || count > 1000)) return { ok: false, error: 'Give the number of news (1 to 1000).' };
  var bytes = null, type = '';
  if (b.image && b.image.data) {
    type = String(b.image.type || '').toLowerCase();
    if (['image/jpeg', 'image/png', 'image/webp'].indexOf(type) < 0) return { ok: false, error: 'The picture must be a JPG, PNG or WEBP file.' };
    try { bytes = Utilities.base64Decode(String(b.image.data)); } catch (e) { return { ok: false, error: 'The picture could not be read.' }; }
    if (!bytes.length || bytes.length > REQ_IMG_MAX) return { ok: false, error: 'The picture is larger than 4 MB.' };
  }
  return locked_(function () {
    var list = campRead_(), now = new Date();
    var id = 'CP-' + Utilities.formatDate(now, 'Asia/Kolkata', 'yyMMdd-HHmmss') + '-' + Math.floor(100 + Math.random() * 900);
    var imageId = bytes ? DriveApp.createFile(Utilities.newBlob(bytes, type, 'news360-campaign-' + id)).getId() : '';
    list.push({ id: id, at: now.toISOString(), by: who.user, brand: brand, title: title, message: message, pages: pages, start: start, end: end, mode: mode,
                count: mode === 'all' ? 0 : count, news: news, note: note, image_id: imageId, image_type: type, status: 'sample_needed', points: '', sample: null,
                used: {}, used_total: 0, msg: '' });
    campWrite_(list);
    return { ok: true, id: id };
  });
}

/** the page: {token} -> {ok, can_post, items: campaigns, newest first} */
function campList_(b) {
  var user = checkToken_(b.token);
  if (!user) return { ok: false, error: 'login' };
  var can = canPost_(user);
  return { ok: true, can_post: can, pages: REQ_PAGES, items: can ? campRead_().slice(-40).reverse().map(campPublic_) : [] };
}

/** the page: {token, id, decision: approve | reject | changes (with points) | pause | resume} */
function campDecide_(b) {
  var who = campWho_(b);
  if (who.error) return { ok: false, error: who.error };
  var want = String(b.decision || ''), points = clip_(b.points, 1500);
  return locked_(function () {
    var list = campRead_(), c = list.filter(function (x) { return x.id === String(b.id || ''); })[0];
    if (!c) return { ok: false, error: 'Not found.' };
    var s = c.status;
    if (want === 'approve') {
      if (s !== 'sample_ready') return { ok: false, error: 'Only a campaign whose sample is ready can be approved.' };
      if (c.end < istDay_()) return { ok: false, error: 'The end date is already over.' };
      c.status = 'approved'; c.approved_by = who.user; c.approved_at = new Date().toISOString();
    } else if (want === 'reject') {
      if (s === 'rejected') return { ok: true };
      c.status = 'rejected';
    } else if (want === 'changes') {
      if (s !== 'sample_ready' && s !== 'rejected') return { ok: false, error: 'A new sample can be asked for once the first sample is ready.' };
      if (!points) return { ok: false, error: 'Write the points to improve.' };
      c.status = 'changes'; c.points = points;
    } else if (want === 'pause') {
      if (s !== 'approved') return { ok: false, error: 'Only a running campaign can be paused.' };
      c.status = 'paused';
    } else if (want === 'resume') {
      if (s !== 'paused') return { ok: false, error: 'Only a paused campaign can be resumed.' };
      c.status = 'approved';
    } else return { ok: false, error: 'bad decision' };
    c.updated = new Date().toISOString(); c.msg = '';
    campWrite_(list);
    return { ok: true, status: c.status };
  });
}

/** the pipeline (key): the campaigns as poster/promo.py reads promotions - {promos:[...], used:{"id|page|day": n, "id|total": n}} */
function campFeed_() {
  var today = istDay_(), used = {}, rows = [];
  campRead_().forEach(function (c) {
    if (['approved', 'sample_needed', 'changes'].indexOf(c.status) < 0 || c.end < today) return;
    rows.push({ id: c.id, brand: c.brand, title: c.title, message: c.message, pages: c.pages.join(','), start: c.start, end: c.end,
                per_day: c.mode === 'per_day' ? String(c.count) : 'all', total: c.mode === 'total' ? String(c.count) : '', news: c.news,
                status: c.status, owner_points: c.points || '', note: c.note || '', file_ids: c.image_id ? c.id : '' });
    Object.keys(c.used || {}).forEach(function (k) { used[c.id + '|' + k] = c.used[k]; });
    used[c.id + '|total'] = c.used_total || 0;
  });
  return { ok: true, promos: rows, used: used };
}
function campOne_(list, id) { return list.filter(function (x) { return x.id === String(id || ''); })[0]; }

/** the pipeline (key): camp_used {id, page, date, story} | camp_update {id, title, message, status} | camp_sample {id, page, video_url, ...} | camp_file {id} */
function campPipe_(b) {
  if (b.action === 'camp_feed') return campFeed_();
  if (b.action === 'camp_file') {
    var c0 = campOne_(campRead_(), b.id);
    if (!c0 || !c0.image_id) return { ok: false, error: 'no picture' };
    try { return { ok: true, mime: c0.image_type, data: Utilities.base64Encode(DriveApp.getFileById(c0.image_id).getBlob().getBytes()) }; } catch (e) { return { ok: false, error: 'picture not readable' }; }
  }
  return locked_(function () {
    var list = campRead_(), c = campOne_(list, b.id);
    if (!c) return { ok: false, error: 'not found' };
    if (b.action === 'camp_used') {
      var k = clip_(b.page, 20) + '|' + clip_(b.date, 10);
      c.used = c.used || {}; c.used[k] = (c.used[k] || 0) + 1; c.used_total = (c.used_total || 0) + 1;
    } else if (b.action === 'camp_update') {
      if (b.title) c.title = clip_(b.title, 40);
      if (b.message !== undefined && b.message !== null) c.message = clip_(b.message, 80);
      if (b.status === 'sample_needed' && c.status === 'changes') c.status = 'sample_needed';
    } else if (b.action === 'camp_sample') {
      if (!/^https:\/\//.test(String(b.video_url || ''))) return { ok: false, error: 'bad link' };
      c.sample = { url: clip_(b.video_url, 500), page: clip_(b.page, 20), headline: clip_(b.headline, 200), at: new Date().toISOString(), not_applied: clip_(b.not_applied, 500) };
      if (c.status === 'sample_needed' || c.status === 'changes') c.status = 'sample_ready';
    } else if (b.action === 'camp_problem') {
      c.msg = clip_(b.msg, 400);
    } else return { ok: false, error: 'bad action' };
    c.updated = new Date().toISOString();
    campWrite_(list);
    return { ok: true };
  });
}

function campList(token) { return campList_({ token: token }); }
function campAdd(req) { return campAdd_(req || {}); }
function campDecide(req) { return campDecide_(req || {}); }

/* the same three questions for the page when it runs inside Apps Script (google.script.run) */
function manualList(token) { return manualList_({ token: token }); }
function manualAdd(req) { return manualAdd_(req || {}); }
function manualCancel(token, id) { return manualCancel_({ token: token, id: id }); }

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index').setTitle('News360 Dashboard')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
