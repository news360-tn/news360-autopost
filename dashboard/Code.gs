/**
 * News360 team dashboard - the private store + login (Google Apps Script web app).
 * owner 26 Nov: view-only dashboard for all pages (Instagram, Facebook, YouTube). Nothing here touches the posting workflows.
 *
 * Script properties (Project Settings > Script properties) - set by the owner, never in the page or in GitHub:
 *   DASH_USER + DASH_PASS   one shared login            (or)
 *   DASH_USERS              a login per person: "siva:password1,team1:password2"  (no comma or colon inside a password)
 *   DASH_WRITE_KEY          long random text; the collector (GitHub Actions) sends numbers with it
 *   DASH_POSTERS            owner 28 Nov: the usernames that may ADD NEWS ("siva,manju"); every other login stays view-only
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

function sign_(msg) {
  var key = prop_('DASH_WRITE_KEY') + '|dash-token';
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
  if (i < 1 || !prop_('DASH_WRITE_KEY')) return '';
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
  if (!ok || !prop_('DASH_WRITE_KEY')) {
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
    if (b.action === 'manual_add') return out_(manualAdd_(b));
    if (b.action === 'manual_list') return out_(manualList_(b));
    if (b.action === 'manual_cancel') return out_(manualCancel_(b));
    if (b.action === 'manual_take' || b.action === 'manual_done') {
      if (!prop_('DASH_WRITE_KEY') || !same_(b.key || '', prop_('DASH_WRITE_KEY'))) return out_({ ok: false, error: 'refused' });
      return out_(b.action === 'manual_take' ? manualTake_(b) : manualDone_(b));
    }
    if (b.action !== 'put' || !prop_('DASH_WRITE_KEY') || !same_(b.key || '', prop_('DASH_WRITE_KEY'))) return out_({ ok: false, error: 'refused' });
    var text = JSON.stringify(b.data);
    var f = dataFile_();
    if (f) f.setContent(text); else DriveApp.createFile(DATA_FILE, text, MimeType.PLAIN_TEXT);
    return out_({ ok: true, bytes: text.length });
  } catch (err) {
    return out_({ ok: false, error: 'bad request' });
  }
}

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
    if (!pages.some(function (p) { return pend[p]; })) return { ok: true, waiting: 0, open: [] };      // nothing for this page: no Drive read
    var all = reqRead_().filter(function (r) { return pages.indexOf(r.page) >= 0; });
    return { ok: true, waiting: all.filter(waiting_).length,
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

/* the same three questions for the page when it runs inside Apps Script (google.script.run) */
function manualList(token) { return manualList_({ token: token }); }
function manualAdd(req) { return manualAdd_(req || {}); }
function manualCancel(token, id) { return manualCancel_({ token: token, id: id }); }

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index').setTitle('News360 Dashboard')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
