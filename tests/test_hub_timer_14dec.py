"""owner 14 Dec: Promo Hub (apps_script_hub/PromoHub.gs) - action=file only for a promotion's own picture, the page repos can never
set "approved", only the owner's own reply approves, ?setup=1 only for the owner and never an HtmlService page, key compared in
constant time (body or URL). Posting timer (apps_script_timer/Timer.gs) - backend_news.yml started every 30 minutes on every repo.
Runs the real .gs files in node with stand-ins for Google."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HUB = ROOT / "apps_script_hub" / "PromoHub.gs"
TIMER = ROOT / "apps_script_timer" / "Timer.gs"

HUB_HARNESS = r"""
const fs = require('fs'), vm = require('vm'), crypto = require('crypto');
const KEY = 'h'.repeat(32), OWNER = 'owner@example.com';
const props = {KEY};
let active = '', sentIds = {};
const ctx = {
  PropertiesService: {getScriptProperties: () => ({getProperty: k => (k in props ? props[k] : null), setProperty: (k, v) => { props[k] = String(v); }})},
  Utilities: {computeDigest: (a, s) => Array.from(crypto.createHash('sha256').update(String(s), 'utf8').digest()).map(b => b > 127 ? b - 256 : b),
              DigestAlgorithm: {SHA_256: 'sha256'}, Charset: {UTF_8: 'utf8'}, formatDate: () => '2026-12-14 10:00',
              base64Encode: b => Buffer.from(b).toString('base64')},
  ContentService: {MimeType: {JSON: 'json', TEXT: 'text'}, createTextOutput: t => ({t, setMimeType(m) { this.mime = m; return this; }})},
  LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}})},
  Session: {getEffectiveUser: () => ({getEmail: () => OWNER}), getActiveUser: () => ({getEmail: () => active})},
  DriveApp: {getFileById: id => ({getName: () => id + '.png', getBlob: () => ({getContentType: () => 'image/png', getBytes: () => [1, 2, 3]})})},
  GmailApp: {search: q => { const m = q.match(/rfc822msgid:(\S+)/); return m ? (sentIds[m[1]] ? [1] : []) : []; },
             getThreadById: id => threads[id] || null, sendEmail: () => {}},
  console,
};
const threads = {};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const sets = [];
let ROWS = [{row: 2, id: 'PR-1', file_ids: 'promoFile1, promoFile2', status: 'sample_needed', brand: 'B', start: '', end: '', pages: 'erode', per_day: '1'}];
ctx.rows_ = () => ROWS;
ctx.set_ = (row, f) => sets.push(f);
const J = o => JSON.parse(o.t);
const out = {};
out.file_ok = J(ctx.doGet({parameter: {key: KEY, action: 'file', id: 'promoFile2'}})).ok;
out.file_other = J(ctx.doGet({parameter: {key: KEY, action: 'file', id: 'someOtherDriveFile'}})).error;
out.file_empty = J(ctx.doGet({parameter: {key: KEY, action: 'file', id: ''}})).error;
out.wrong_key = J(ctx.doGet({parameter: {key: 'x', action: 'ping'}})).error;
out.body_key = J(ctx.doPost({parameter: {}, postData: {contents: JSON.stringify({key: KEY, action: 'update', id: 'PR-1', title: 'T', status: 'sample_needed'})}})).ok;
out.set_after_update = sets.slice();
sets.length = 0;
out.approve_refused = J(ctx.doPost({parameter: {key: KEY}, postData: {contents: JSON.stringify({action: 'update', id: 'PR-1', status: 'approved'})}}));
out.sets_after_refusal = sets.length;
// replies: a stranger's APPROVED never counts; a forged From (not in Sent) never counts; the owner's own reply does
const msg = (from, body, mid) => ({getFrom: () => from, getPlainBody: () => body, getHeader: h => (h === 'Message-ID' ? '<' + mid + '>' : '')});
sentIds['own1@mail'] = true;
threads.T1 = {getMessages: () => [msg(OWNER, 'sample', 's0'), msg('Bad <bad@example.com>', 'APPROVED', 'x1'), msg('Owner <' + OWNER + '>', 'APPROVED', 'forged1@mail')]};
ROWS = [{row: 2, id: 'PR-1', status: 'sample_sent', sample_thread: 'T1', sample_msgs: '1', brand: 'B', start: '', end: '', pages: 'erode', per_day: '1'}];
ctx.checkReplies();
out.after_strangers = sets.map(s => s.status || '');
threads.T1 = {getMessages: () => [msg(OWNER, 'sample', 's0'), msg('Owner <' + OWNER.toUpperCase() + '>', 'APPROVED', 'own1@mail')]};
ctx.checkReplies();
out.after_owner = sets.map(s => s.status || '');
// setup page
active = '';
const s1 = ctx.doGet({parameter: {setup: '1'}}); out.setup_anon = [s1.mime, s1.t];
active = 'someone@example.com';
out.setup_other = ctx.doGet({parameter: {setup: '1'}}).t;
active = OWNER;
out.setup_owner_done = ctx.doGet({parameter: {setup: '1'}}).t;
process.stdout.write(JSON.stringify(out));
"""

TIMER_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const props = {GH_TOKEN: 'ghtok'};
let calls = [];
const ctx = {
  PropertiesService: {getScriptProperties: () => ({getProperty: k => (k in props ? props[k] : null), setProperty: (k, v) => { props[k] = String(v); }, deleteProperty: k => { delete props[k]; }})},
  UrlFetchApp: {fetchAll: reqs => { calls = calls.concat(reqs); return reqs.map(r => ({getResponseCode: () => (r.method === 'post' ? 204 : 200), getContentText: () => (r.method === 'post' ? '' : '{"workflow_runs":[]}')})); }},
  LockService: {getScriptLock: () => ({tryLock: () => true, releaseLock() {}})},
  Logger: {log() {}}, MailApp: {sendEmail() {}}, Session: {getEffectiveUser: () => ({getEmail: () => 'o@example.com'})},
  console,
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const backend = () => calls.filter(r => r.method === 'post' && /backend_news\.yml\/dispatches$/.test(r.url));
const posts = () => calls.filter(r => r.method === 'post' && /post\.yml\/dispatches$/.test(r.url));
const out = {};
const t0 = Date.UTC(2026, 11, 14, 5, 0);      // 10:30 IST
ctx.tick_(new Date(t0));
out.first = {backend: backend().length, post: posts().length, body: JSON.parse(backend()[0].payload), url: backend()[0].url};
calls = [];
ctx.tick_(new Date(t0 + 5 * 60000));
out.after5 = {backend: backend().length, post: posts().length};
calls = [];
for (let m = 10; m <= 25; m += 5) ctx.tick_(new Date(t0 + m * 60000));
out.upto25 = backend().length;
calls = [];
ctx.tick_(new Date(t0 + 30 * 60000));
out.at30 = backend().length;
props.ROLE = 'backup'; calls = []; props.BACKEND_LAST = '0';
ctx.tick_(new Date(t0 + 90 * 60000));
out.backup = backend().length;
delete props.ROLE; props.TIMER_OFF = '1'; calls = []; props.BACKEND_LAST = '0';
ctx.tick_(new Date(t0 + 120 * 60000));
out.off = backend().length;
process.stdout.write(JSON.stringify(out));
"""


def run(harness, path):
    p = subprocess.run(["node", "-e", harness, str(path)], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise AssertionError(p.stderr[-2000:])
    return json.loads(p.stdout)


@unittest.skipUnless(shutil.which("node"), "node not installed")
class PromoHub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run(HUB_HARNESS, HUB)

    def test_file_only_for_a_promotion_picture(self):
        self.assertTrue(self.o["file_ok"])
        self.assertEqual("not a promotion file", self.o["file_other"])
        self.assertEqual("not a promotion file", self.o["file_empty"])

    def test_key(self):
        self.assertEqual("unauthorized", self.o["wrong_key"])
        self.assertTrue(self.o["body_key"])      # the key may come in the body
        self.assertEqual([{"title": "T", "status": "sample_needed"}], self.o["set_after_update"])

    def test_pipeline_cannot_approve(self):
        self.assertFalse(self.o["approve_refused"]["ok"])
        self.assertIn("not allowed", self.o["approve_refused"]["error"])
        self.assertEqual(0, self.o["sets_after_refusal"])

    def test_only_the_owners_own_reply_approves(self):
        self.assertNotIn("approved", self.o["after_strangers"])      # a stranger, and a forged From that is not in Sent
        self.assertIn("approved", self.o["after_owner"])

    def test_setup_page_only_for_the_owner_and_plain_text(self):
        self.assertEqual(["text", "Not available."], self.o["setup_anon"])
        self.assertEqual("Not available.", self.o["setup_other"])
        self.assertIn("already set up", self.o["setup_owner_done"])
        self.assertNotIn("HtmlService.create", HUB.read_text(encoding="utf-8"))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class TimerBackendNews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o = run(TIMER_HARNESS, TIMER)

    def test_backend_news_every_30_minutes_on_every_repo(self):
        self.assertEqual(7, self.o["first"]["backend"])
        self.assertEqual(7, self.o["first"]["post"])      # the posting runs are unchanged
        self.assertEqual({"ref": "main"}, self.o["first"]["body"])
        self.assertIn("/actions/workflows/backend_news.yml/dispatches", self.o["first"]["url"])
        self.assertEqual(0, self.o["after5"]["backend"])
        self.assertEqual(7, self.o["after5"]["post"])
        self.assertEqual(0, self.o["upto25"])
        self.assertEqual(7, self.o["at30"])

    def test_not_from_the_backup_or_when_off(self):
        self.assertEqual(0, self.o["backup"])
        self.assertEqual(0, self.o["off"])


if __name__ == "__main__":
    unittest.main()
