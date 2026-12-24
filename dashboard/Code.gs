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
    if (b.action === 'inbox_put') {
      if (!prop_('DASH_WRITE_KEY') || !same_(b.key || '', prop_('DASH_WRITE_KEY'))) return out_({ ok: false, error: 'refused' });
      return out_(inboxPut_(b));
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

/* ------------------------------------------------------------------ owner 23 Dec: INBOX - comments and messages of every page, READ ONLY
 * Each page's own job (poster/inbox.py) sends its newest comments and messages here with the write key; they are kept only in this
 * private file, never in GitHub. Nothing can be answered, hidden or deleted from the backend - the owner replies in the app.
 * Comments are public on the platforms: every login sees them. Messages are private: only the logins in DASH_POSTERS get them. */
var INBOX_FILE = 'news360-inbox.json';
var INBOX_PAGES = ['namakkal', 'rasipuram', 'coimbatore', 'erode', 'karur', 'salem', 'tirupur', 'trichy', 'madurai', 'ranipet', 'kallakurichi'];

/** the page's job (key): {page, comments:[..], messages:[..], counts:{post id:[likes, comments]}, notes:{..}} - replaces that page's part;
 *  a part that could not be read this time (null) keeps what was there */
function inboxPut_(b) {
  var page = clip_(b.page, 20).toLowerCase();
  if (INBOX_PAGES.indexOf(page) < 0) return { ok: false, error: 'unknown page' };
  return locked_(function () {
    var all = readJson_(INBOX_FILE, {}), old = all[page] || {};
    all[page] = {
      at: new Date().toISOString(),
      comments: Array.isArray(b.comments) ? b.comments.slice(0, 400) : (old.comments || []),
      messages: Array.isArray(b.messages) ? b.messages.slice(0, 60) : (old.messages || []),
      counts: b.counts || old.counts || {}, notes: b.notes || {}
    };
    writeJson_(INBOX_FILE, all);
    return { ok: true, comments: all[page].comments.length, messages: all[page].messages.length };
  });
}

/** the website: {token} -> {ok, messages_ok, pages:{page:{at, comments, messages, counts, notes}}} */
function inboxGet_(b) {
  var user = checkToken_(b.token);
  if (!user) return { ok: false, error: 'login' };
  var all = readJson_(INBOX_FILE, {}), can = canPost_(user);
  if (!can) Object.keys(all).forEach(function (p) { all[p].messages = []; });
  return { ok: true, messages_ok: can, pages: all };
}
function inboxList(token) { return inboxGet_({ token: token }); }      // the same question inside Apps Script (google.script.run)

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
