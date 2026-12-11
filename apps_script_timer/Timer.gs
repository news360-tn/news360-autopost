/**
 * News360 posting timer (owner 11 Dec 2026 - GitHub safety).
 *
 * Every 5 minutes this starts ONE posting run (post.yml, input timer=1) on each of our 7 page repositories.
 * Before this, every posting run waited 2-7 minutes on a GitHub machine and then started the next one, 24 hours a day
 * (about 400 runs and 2,000+ machine minutes a day per page). With the timer a run only checks / posts and ends (~1-2 min).
 *
 * Safe by design:
 *  - a page whose posting run is still queued or running is skipped this tick (never two at once, no pile-up);
 *  - 00:00-05:00 IST only every 15 minutes (nothing is posted then except urgent news);
 *  - if this timer stops (token expired, trigger removed, TIMER_OFF), the next posting run GitHub itself starts (its own
 *    5-minute schedule, in practice about once an hour) sees no timer run in the last 20 minutes and restarts the old
 *    self-starting chain - so a stopped timer costs at most about an hour, and a failure e-mail is sent;
 *  - what is posted, how many and the gaps between posts are decided by the repositories exactly as before.
 *
 * Setup (once):
 *  1. Project Settings -> Script properties -> add GH_TOKEN = a fine-grained GitHub token: owner news360-tn, only these
 *     7 repositories, permission "Actions: Read and write" (nothing else). The token is never logged or e-mailed.
 *  2. Run startTimer() once from the editor and allow the permissions it asks for.
 *  Stop: run stopTimer(), or add Script property TIMER_OFF = 1.
 */

var OWNER = 'news360-tn';
var REPOS = ['coimbatore360-autopost', 'erode360-autopost', 'karur360-autopost', 'salem360-autopost',
             'tirupur360-autopost', 'trichy360-autopost', 'news360-autopost'];

function props_() { return PropertiesService.getScriptProperties(); }

function req_(token, method, path, body) {
  var r = {
    url: 'https://api.github.com' + path, method: method, muteHttpExceptions: true,
    headers: { Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' }
  };
  if (body) { r.contentType = 'application/json'; r.payload = JSON.stringify(body); }
  return r;
}

function fetchAll_(reqs) {
  if (!reqs.length) return [];
  var out;
  try { out = UrlFetchApp.fetchAll(reqs); } catch (err) {
    return reqs.map(function () { return { ok: false, code: 0, text: String(err), json: {} }; });
  }
  return out.map(function (r) {
    var text = r.getContentText() || '', json = {};
    try { json = text ? JSON.parse(text) : {}; } catch (e) {}
    return { ok: r.getResponseCode() < 300, code: r.getResponseCode(), text: text, json: json };
  });
}

function problem_(what) {
  Logger.log('News360 timer: ' + what);
  var p = props_(), day = new Date(Date.now() + 5.5 * 3600000).toISOString().slice(0, 10);
  if (p.getProperty('TIMER_FAIL_MAIL') === day) return;      // at most one e-mail a day
  p.setProperty('TIMER_FAIL_MAIL', day);
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), '[NEWS360 TIMER] a posting run could not be started',
    what + '\n\n401 / 403 = GH_TOKEN is missing, expired or lacks "Actions: Read and write" on that repository.' +
    '\n422 = the repository\'s post.yml has no "timer" input yet (push main first).' +
    '\nNothing is lost: when the timer stops, each page\'s own posting chain starts again with the next run GitHub itself starts (usually within an hour).' +
    '\nThis e-mail comes at most once a day.');
}

/** one tick (every 5 minutes) */
function tick() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;      // the previous tick is still running
  try {
    tick_(new Date());
  } finally {
    lock.releaseLock();
  }
}

function tick_(now) {
  var p = props_();
  if (p.getProperty('TIMER_OFF') === '1') return;
  var ist = new Date(now.getTime() + 5.5 * 3600000);
  var h = ist.getUTCHours(), m = ist.getUTCMinutes();
  if (h < 5 && m % 15 >= 5) return;      // night: one tick in three
  var token = p.getProperty('GH_TOKEN');
  if (!token) return problem_('Script property GH_TOKEN is missing - nothing was started.');
  var failed = [];
  // all 7 pages are checked in ONE parallel batch and started in a second one (about 1-2 s a tick, so this Google
  // account's daily trigger time - shared with the 7 bridge scripts - stays small)
  var reqs = [];
  REPOS.forEach(function (repo) {
    ['queued', 'in_progress'].forEach(function (st) {
      reqs.push(req_(token, 'get', '/repos/' + OWNER + '/' + repo + '/actions/workflows/post.yml/runs?status=' + st + '&per_page=1'));
    });
  });
  var seen = fetchAll_(reqs), start = [];
  REPOS.forEach(function (repo, i) {
    var a = seen[2 * i], b = seen[2 * i + 1];
    if (!a.ok || !b.ok) { failed.push(repo + ': could not check (' + a.code + '/' + b.code + ') ' + (a.ok ? b : a).text.slice(0, 200)); return; }
    if (Number(a.json.total_count || 0) + Number(b.json.total_count || 0) > 0) { Logger.log(repo + ': a posting run is still going - skipped this tick'); return; }
    start.push(repo);
  });
  var res = fetchAll_(start.map(function (repo) {
    return req_(token, 'post', '/repos/' + OWNER + '/' + repo + '/actions/workflows/post.yml/dispatches',
                { ref: 'main', inputs: { dry_run: 'false', prebuild: 'false', timer: '1' } });
  }));
  var started = 0;
  start.forEach(function (repo, i) {
    if (res[i].ok) { started++; Logger.log(repo + ': posting run started'); }
    else failed.push(repo + ': ' + res[i].code + ' ' + res[i].text.slice(0, 300));
  });
  p.setProperty('LAST_TICK', ist.toISOString().slice(0, 16) + ' IST: started ' + started + ', busy ' + (REPOS.length - start.length - failed.filter(function (f) { return f.indexOf('could not check') >= 0; }).length) + ', failed ' + failed.length);
  if (failed.length) problem_(failed.join('\n'));
}

function stopTimer() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'tick') ScriptApp.deleteTrigger(t); });
  Logger.log('News360 timer is off - each page goes back to its own posting chain with the next run GitHub itself starts');
}

/** Run ONCE from the editor. */
function startTimer() {
  stopTimer();
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(5).create();
  if (!props_().getProperty('GH_TOKEN')) Logger.log('Add Script property GH_TOKEN first (see the top of this file)');
  props_().deleteProperty('TIMER_OFF');
  tick();
  Logger.log('News360 timer is on: a posting run on each of the 7 pages every 5 minutes (every 15 minutes 00:00-05:00 IST)');
}
