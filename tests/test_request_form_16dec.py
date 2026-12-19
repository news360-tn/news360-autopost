"""owner 16 Dec: the Promo Hub's form is the public request form for every page - page, email-or-phone and request type are the only required
questions, every response is e-mailed to the owner (Reply goes to the person), only a promotion makes a Promos row (an incomplete
one is never sampled), the sponsor's email / phone never go into the Promos sheet, and there is no File upload (it forces a sign-in).
Runs the real PromoHub.gs in node with stand-ins for Google."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HUB = Path(__file__).resolve().parents[1] / "apps_script_hub" / "PromoHub.gs"

HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const mails = [], rows = [], items = [];
const chain = (o) => new Proxy(o, {get: (t, k) => (k in t ? t[k] : () => chain(t))});
function item(kind) {
  const it = {kind, title: '', required: false, choices: [], goTo: null, validation: false};
  return chain(Object.assign(it, {
    setTitle(t) { it.title = t; return this; }, setRequired(r) { it.required = r; return this; },
    setChoiceValues(v) { it.choices = v; return this; }, setValidation() { it.validation = true; return this; },
    setGoToPage(g) { it.goTo = g; return this; }, createChoice: (v, pg) => ({v, pg: pg && pg.title !== undefined ? pg.title : pg}),
    setChoices(c) { it.choices = c; return this; },
  }));
}
const form = chain({getItems: () => items.slice(), deleteItem: it => items.splice(items.indexOf(it), 1)});
['List', 'Text', 'ParagraphText', 'MultipleChoice', 'Checkbox', 'Date', 'PageBreak'].forEach(k => {
  form['add' + k + 'Item'] = () => { const i = item(k); items.push(i); return i; };
});
const ctx = {
  FormApp: {ItemType: {FILE_UPLOAD: 'FILE_UPLOAD'}, PageNavigationType: {SUBMIT: 'SUBMIT', CONTINUE: 'CONTINUE'},
            createTextValidation: () => chain({}), createParagraphTextValidation: () => chain({})},
  Session: {getEffectiveUser: () => ({getEmail: () => 'owner@example.com'})},
  Utilities: {formatDate: () => '2026-12-16 10:00'},
  GmailApp: {sendEmail: (to, s, b, o) => mails.push({to, s, b, o})},
  console,
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
ctx.sheet_ = () => ({getLastRow: () => rows.length + 1, appendRow: r => rows.push(r)});
const out = {};
ctx.buildRequestForm_(form);
out.required = items.filter(i => i.required).map(i => i.title);
out.kinds = items.map(i => i.kind);
out.sections = items.filter(i => i.kind === 'PageBreak').map(i => [i.title, i.goTo]);
out.typeChoices = items.find(i => i.title === ctx.RQ.type).choices;
out.pageChoices = items.find(i => i.title === ctx.RQ.page).choices;
out.promoQs = Object.keys(ctx.Q).map(k => ctx.Q[k]);
const submit = a => ctx.onPromoSubmit({response: {getItemResponses: () => Object.keys(a).map(t => ({
  getItem: () => ({getTitle: () => t, getType: () => 'TEXT'}), getResponse: () => a[t]}))}});
const P = ctx.RQ.page, E = ctx.RQ.contact, T = ctx.RQ.type, Q = ctx.Q;
submit({[P]: 'ஈரோடு 360 (@erode360.official)', [E]: 'a@b.in', [T]: ctx.RT.news, 'என்ன நடந்தது? / What happened?': '9876543210 called'});
submit({[P]: 'கரூர் 360 (@karur360.official)', [E]: '98765 43210', [T]: ctx.RT.del});
submit({[P]: 'சேலம் 360 (@salem360.official)', [E]: '9123456789', [T]: ctx.RT.promo, [Q.brand]: 'Shop',
        [Q.title]: 'Sale', [Q.start]: '2026-12-20', [Q.end]: '2026-12-25', [ctx.RQ.logo]: 'https://drive.google.com/x'});
submit({[P]: 'சேலம் 360 (@salem360.official)', [E]: 'g@h.in', [T]: ctx.RT.promo, [Q.brand]: 'Half'});
submit({[Q.pages]: ['ஈரோடு 360'], [Q.brand]: 'Old', [Q.title]: 'T', [Q.start]: '2026-12-20', [Q.end]: '2026-12-21'});
const re = new RegExp(ctx.CONTACT_RE);
out.re = ['a@b.in', '9876543210', '+91 98765 43210', ' x@y.co ', 'abc', '12345', 'a@b', '98765'].map(x => re.test(x));
out.mails = mails; out.rows = rows;
process.stdout.write(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "node not installed")
class RequestForm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = subprocess.run(["node", "-e", HARNESS, str(HUB)], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise AssertionError(p.stderr[-2000:])
        cls.o = json.loads(p.stdout)

    def test_only_page_email_type_required(self):
        # owner 16-17 Dec (one question per screen): the first three questions - page, email or phone, request type - are required
        # for everyone; later questions are required only inside their own branch, and no promotion question is required
        req = self.o["required"]
        self.assertTrue(any("Which page" in t for t in req[:3]))
        self.assertTrue(any("Email or phone" in t for t in req[:3]))
        self.assertTrue(any("request" in t for t in req[:3]))
        self.assertFalse(any(t in req for t in self.o["promoQs"]))

    def test_no_file_upload_and_all_pages(self):
        self.assertNotIn("FileUpload", self.o["kinds"])
        self.assertEqual(8, len(self.o["pageChoices"]))
        self.assertIn("ஈரோடு 360 (@erode360.official)", self.o["pageChoices"])

    def test_each_type_goes_to_its_section_and_ends(self):
        secs = self.o["sections"]
        starts = [c["pg"] for c in self.o["typeChoices"]]      # each type goes to the first screen of its branch
        self.assertEqual(5, len(starts))
        firsts = {}
        for t, g in secs:
            firsts.setdefault(t, g)
        self.assertTrue(all(t in firsts for t in starts))
        self.assertEqual([None, "SUBMIT", "SUBMIT", "SUBMIT", "SUBMIT"], [firsts[t] for t in starts])      # a branch ends where the next starts

    def test_every_request_emails_the_owner_with_reply_to(self):
        m = [x for x in self.o["mails"] if x["to"] == "owner@example.com"]
        self.assertEqual(5, len(m))
        thanks = [x["to"] for x in self.o["mails"] if x["to"] != "owner@example.com"]
        self.assertEqual(["a@b.in", "g@h.in"], thanks)      # owner 16 Dec: a short thank-you only to people who gave an e-mail
        self.assertEqual("a@b.in", m[0]["o"]["replyTo"])
        self.assertIn("ஈரோடு 360", m[0]["s"])
        self.assertIn("9876543210", m[0]["b"])
        self.assertTrue(m[1]["s"].startswith("[URGENT] "))
        self.assertNotIn("replyTo", m[1]["o"])      # phone only: no Reply-To, the number is at the top
        self.assertTrue(m[1]["b"].startswith("📞 Phone only - call or WhatsApp: 98765 43210"))
        self.assertFalse(m[0]["s"].startswith("[URGENT]"))

    def test_email_or_phone_accepted(self):
        self.assertEqual([True, True, True, True, False, False, False, False], self.o["re"])

    def test_only_promotions_make_rows(self):
        rows = self.o["rows"]
        self.assertEqual(3, len(rows))
        self.assertEqual(["salem", "sample_needed"], [rows[0][2], rows[0][11]])
        self.assertIn("Logo link: https://drive.google.com/x", rows[0][9])
        self.assertEqual("incomplete", rows[1][11])      # never sampled
        self.assertEqual(["erode", "sample_needed"], [rows[2][2], rows[2][11]])      # the old promotion-only form still works
        self.assertIn("sample reel", [x for x in self.o["mails"] if x["to"] == "owner@example.com"][2]["b"])

    def test_sponsor_contact_never_in_promos_sheet(self):
        flat = json.dumps(self.o["rows"], ensure_ascii=False)
        for x in ("e@f.in", "9123456789", "g@h.in"):
            self.assertNotIn(x, flat)


if __name__ == "__main__":
    unittest.main()
