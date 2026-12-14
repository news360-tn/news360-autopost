/**
 * News360 posting timer (owner 11 Dec 2026 - GitHub safety).
 *
 * Every 5 minutes this starts ONE posting run (post.yml, input timer=1) on each of our 7 page repositories.
 * Before this, every posting run waited 2-7 minutes on a GitHub machine and then started the next one, 24 hours a day
 * (about 400 runs and 2,000+ machine minutes a day per page). With the timer a run only checks / posts and ends (~1-2 min).
 *
 * Safe by design:
 *  - a page whose last TIMER run is still queued or running is skipped this tick (never two at once, no pile-up);
 *    an old-chain run going is not a reason to skip: the timer run queues behind it and the chain then stops itself;
 *  - 00:00-05:00 IST only every 15 minutes (nothing is posted then except urgent news);
 *  - if this timer stops (token expired, trigger removed, TIMER_OFF), the next posting run GitHub itself starts (its own
 *    5-minute schedule, in practice about once an hour) sees no timer run in the last 20 minutes and restarts the old
 *    self-starting chain - so a stopped timer costs at most about an hour, and a failure e-mail is sent;
 *  - what is posted, how many and the gaps between posts are decided by the repositories exactly as before.
 *  - owner 14 Dec: every 30 minutes it also starts backend_news.yml (news typed in the News360 Backend) on each repository:
 *    GitHub's own "11,41 * * * *" schedule for it fired only about twice a day. The run only looks and ends when nothing waits.
 *
 * Setup (once):
 *  1. Project Settings -> Script properties -> add GH_TOKEN = a fine-grained GitHub token: owner news360-tn, only these
 *     7 repositories, permission "Actions: Read and write" (nothing else). The token is never logged or e-mailed.
 *  2. Run startTimer() once from the editor and allow the permissions it asks for.
 *  Stop: run stopTimer(), or add Script property TIMER_OFF = 1.
 *  BACKUP copy (a second Google account): the same file + Script property ROLE = backup, then startTimer() (see backupTick_).
 */

var OWNER = 'news360-tn';
var REPOS = ['coimbatore360-autopost', 'erode360-autopost', 'karur360-autopost', 'salem360-autopost',
             'tirupur360-autopost', 'trichy360-autopost', 'news360-autopost'];
var BACKEND_WORKFLOW = 'backend_news.yml';      // owner 14 Dec: started every BACKEND_EVERY_MIN minutes on each repository
var BACKEND_EVERY_MIN = 30;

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

function problem_(what, subject) {
  Logger.log('News360 timer: ' + what);
  var p = props_(), day = new Date(Date.now() + 5.5 * 3600000).toISOString().slice(0, 10);
  if (p.getProperty('TIMER_FAIL_MAIL') === day) return;      // at most one e-mail a day
  p.setProperty('TIMER_FAIL_MAIL', day);
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), subject || '[NEWS360 TIMER] a posting run could not be started',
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
  if (p.getProperty('ROLE') === 'backup') return backupTick_(p, token, now, ist, h);
  var failed = [];
  // all 7 pages are checked in ONE parallel batch and started in a second one (about 1-2 s a tick, so this Google
  // account's daily trigger time - shared with the 7 bridge scripts - stays small)
  // Only a run started by THIS timer counts as busy. The old self-starting chain always has a run going (it waits on the
  // GitHub machine), so a timer run is started anyway: it queues behind that run (concurrency group, never two at once)
  // and the chain's next run sees the "Post (timer)" run and stops starting runs - the hand-over.
  var STATES = ['queued', 'in_progress', 'pending', 'waiting'];
  var reqs = [];
  REPOS.forEach(function (repo) {
    STATES.forEach(function (st) {
      reqs.push(req_(token, 'get', '/repos/' + OWNER + '/' + repo + '/actions/workflows/post.yml/runs?status=' + st + '&per_page=30'));
    });
  });
  var seen = fetchAll_(reqs), start = [];
  REPOS.forEach(function (repo, i) {
    var rs = seen.slice(STATES.length * i, STATES.length * (i + 1)), bad = rs.filter(function (r) { return !r.ok; });
    if (bad.length) { failed.push(repo + ': could not check (' + bad[0].code + ') ' + bad[0].text.slice(0, 200)); return; }
    var mine = 0, other = 0;
    rs.forEach(function (r) {
      (r.json.workflow_runs || []).forEach(function (w) { if (w.display_title === 'Post (timer)') mine++; else other++; });
    });
    if (mine > 0) { Logger.log(repo + ': the last timer run is still going - skipped this tick'); return; }
    if (other > 0) Logger.log(repo + ': an old-chain run is going - the timer run queues behind it (hand-over)');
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
  backendTick_(p, token, now, failed);
  if (failed.length) problem_(failed.join('\n'));
}

/**
 * owner 14 Dec: news added in the News360 Backend waited for hours because GitHub ran backend_news.yml's own 30-minute schedule
 * only about twice a day. Every BACKEND_EVERY_MIN minutes this starts it once on each repository (its concurrency group
 * "backend-news" keeps it to one at a time; with nothing waiting the run ends after its first step). Main timer only.
 */
function backendTick_(p, token, now, failed) {
  var last = Number(p.getProperty('BACKEND_LAST') || 0);
  if (now.getTime() - last < (BACKEND_EVERY_MIN - 2) * 60000) return 0;      // 2 minutes slack: a 5-minute tick never skips a round
  p.setProperty('BACKEND_LAST', String(now.getTime()));
  var res = fetchAll_(REPOS.map(function (repo) {
    return req_(token, 'post', '/repos/' + OWNER + '/' + repo + '/actions/workflows/' + BACKEND_WORKFLOW + '/dispatches', { ref: 'main' });
  }));
  var n = 0;
  REPOS.forEach(function (repo, i) {
    if (res[i].ok) n++;
    else failed.push(repo + ': backend-news not started: ' + res[i].code + ' ' + res[i].text.slice(0, 300));
  });
  Logger.log('backend-news started on ' + n + ' of ' + REPOS.length + ' repositories');
  return n;
}

/**
 * BACKUP timer (owner 11 Dec): the same file in a SECOND Google account with Script property ROLE = backup. Every 10 minutes it
 * only looks: a page whose last "Post (timer)" run is older than 15 minutes (35 at night) and has none queued / running gets one
 * posting run. While the main timer works it never starts anything. GitHub's own 5-minute schedule fired once a day on
 * 11 Dec, so without this a stopped main timer (Google quota, trigger removed, token problem) would stop posting for hours.
 */
function backupTick_(p, token, now, ist, h) {
  var limit = (h < 5 ? 35 : 15) * 60000, failed = [], start = [], LIVE = ['queued', 'in_progress', 'pending', 'waiting', 'requested'];
  var seen = fetchAll_(REPOS.map(function (repo) {
    return req_(token, 'get', '/repos/' + OWNER + '/' + repo + '/actions/workflows/post.yml/runs?event=workflow_dispatch&per_page=40');
  }));
  REPOS.forEach(function (repo, i) {
    var r = seen[i];
    if (!r.ok) { failed.push(repo + ': could not check (' + r.code + ') ' + r.text.slice(0, 200)); return; }
    var mine = (r.json.workflow_runs || []).filter(function (w) { return w.display_title === 'Post (timer)'; });
    if (mine.some(function (w) { return LIVE.indexOf(w.status) >= 0; })) return;      // a timer run is going
    var last = mine.length ? new Date(mine[0].created_at).getTime() : 0;
    if (now.getTime() - last < limit) return;      // the main timer is alive
    start.push(repo);
  });
  if (!start.length) { p.setProperty('LAST_TICK', ist.toISOString().slice(0, 16) + ' IST: backup - main timer alive'); if (failed.length) problem_(failed.join('\n')); return; }
  var res = fetchAll_(start.map(function (repo) {
    return req_(token, 'post', '/repos/' + OWNER + '/' + repo + '/actions/workflows/post.yml/dispatches',
                { ref: 'main', inputs: { dry_run: 'false', prebuild: 'false', timer: '1' } });
  }));
  var done = [];
  start.forEach(function (repo, i) {
    if (res[i].ok) { done.push(repo); Logger.log(repo + ': main timer silent - BACKUP started a posting run'); }
    else failed.push(repo + ': ' + res[i].code + ' ' + res[i].text.slice(0, 300));
  });
  p.setProperty('LAST_TICK', ist.toISOString().slice(0, 16) + ' IST: backup started ' + done.length);
  if (done.length) problem_('The MAIN posting timer was silent, so the BACKUP timer started posting runs on: ' + done.join(', ') +
    '.\nPosting goes on. Please open the main "News360 posting timer" project (Executions) and check it.', '[NEWS360 TIMER] main timer silent - the backup is posting');
  if (failed.length) problem_(failed.join('\n'));
}

function stopTimer() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'tick') ScriptApp.deleteTrigger(t); });
  Logger.log('News360 timer is off - each page goes back to its own posting chain with the next run GitHub itself starts');
}

/** Run ONCE from the editor. */
function startTimer() {
  stopTimer();
  var backup = props_().getProperty('ROLE') === 'backup';
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(backup ? 10 : 5).create();
  if (!props_().getProperty('GH_TOKEN')) Logger.log('Add Script property GH_TOKEN first (see the top of this file)');
  props_().deleteProperty('TIMER_OFF');
  tick();
  Logger.log(backup ? 'News360 BACKUP timer is on: every 10 minutes it checks the main timer and only acts when it is silent'
                    : 'News360 timer is on: a posting run on each of the 7 pages every 5 minutes (every 15 minutes 00:00-05:00 IST)');
}
