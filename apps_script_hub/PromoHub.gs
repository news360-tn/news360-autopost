/**
 * 360 News - PROMO HUB (one Apps Script for ALL pages; owner 20 Nov).
 *
 *  1. Promotion ads: one Google Form for every page -> a sample reel is e-mailed to the owner -> the owner replies
 *     APPROVED, or REJECTED + the changes -> a new sample until approved -> only then the ad goes on the news reels of the
 *     chosen pages, between the start and end date, at most N reels a day per page. The ad is the big bottom box during the
 *     news only; the page's own FOLLOW end card never changes.
 *  2. YouTube details: twice a day every page sends its summary here and the owner gets ONE e-mail per page with the
 *     reels to upload to that page's YouTube channel (title, description, tags, time, download link).
 *
 * ONE-TIME SETUP (the steps are in the SETUP guide):
 *   a) script.google.com > New project > paste this file > Save > run setup() > allow the permissions.
 *      The Execution log prints the FORM LINK, the EDIT FORM link, the SHEET link and the KEY.
 *   b) Deploy > New deployment > type "Web app" > Execute as: Me > Who has access: Anyone > Deploy > copy the Web app URL.
 *   c) Every page repo on GitHub > Settings > Secrets and variables > Actions > New secret:
 *        PROMO_URL = the Web app URL      PROMO_KEY = the KEY from the log
 *   d) Open the EDIT FORM link and add the upload question (Google does not let a script add it):
 *        + > File upload > title "Logo / picture" > allow only Image > 1 file > 10 MB.
 *
 * owner 16 Dec: the same form is now the PUBLIC request form for every page (link in the Instagram bios): page, email (required),
 * request type -> news tip / correction / removal / promotion / other. Every response is e-mailed to the owner (Reply goes to the
 * person). Only a promotion makes a "Promos" row; it still needs the owner's APPROVED before any ad runs. No file upload (that
 * forces a Google sign-in): pictures come as links. To switch the old form over: paste this file, Save, run setupRequestForm().
 *
 * The "Promos" sheet can also be edited by hand: Status "stopped" stops an ad at once; "approved" starts it.
 * owner 14 Dec: only the owner approves - an "APPROVED" reply counts only when the owner sent it (From = the owner, and it is in Sent),
 * and the page repos (PROMO_KEY) can never set a request to "approved".
 */

var PAGES = {
  'நாமக்கல் 360': 'namakkal', 'இராசிபுரம் 360': 'rasipuram', 'கோயம்புத்தூர் 360': 'coimbatore', 'சேலம் 360': 'salem',
  'ஈரோடு 360': 'erode', 'கரூர் 360': 'karur', 'திருப்பூர் 360': 'tirupur', 'திருச்சி 360': 'trichy'
};
var ALL = 'All pages / அனைத்து பக்கங்களும்';
var COLS = ['id', 'created', 'pages', 'brand', 'title', 'message', 'start', 'end', 'per_day', 'notes', 'file_ids', 'status',
            'owner_points', 'sample_url', 'sample_thread', 'sample_msgs', 'approved_at', 'updated'];
var Q = { pages: 'Page(s) / பக்கம்', brand: 'Sponsor / brand name (நிறுவனத்தின் பெயர்)', title: 'Ad title - shown big (max 40 letters)',
          message: 'Ad message - 2 short lines (max 80 letters)', start: 'Start date (ad starts on this day)',
          end: 'End date (last day of the ad)', per_day: 'How many news reels per day, per page', notes: 'Notes (optional)' };

// owner 16 Dec: the public request form
var HANDLES = { namakkal: 'namakkal360.official', rasipuram: 'rasipuram360.official', coimbatore: 'coimbatore360.official',
                salem: 'salem360.official', erode: 'erode360.official', karur: 'karur360.official', tirupur: 'tiruppur360.official',
                trichy: 'trichy360.official' };
var RQ = { page: 'எந்தப் பக்கம்? / Which page?', name: 'உங்கள் பெயர் / Your name',
           contact: 'மின்னஞ்சல் அல்லது தொலைபேசி எண் / Email or phone number', type: 'உங்கள் கோரிக்கை என்ன? / What is your request?',
           logo: 'லோகோ / படம் இணைப்பு / Logo or picture link' };
var RT = { news: '📰 புதிய செய்தி தர / Give us a news tip', corr: '✏️ வெளியான செய்தியில் திருத்தம் / Correction to a posted news',
           del: '🗑️ செய்தியை நீக்கக் கோரிக்கை / Request to remove a post', promo: '📢 விளம்பரம் / Promotion',
           other: '💬 வேறு ஏதேனும் / Something else' };
var CONTACT_RE = '^\\s*([^\\s@<>"]+@[^\\s@<>"]+\\.[^\\s@<>"]+|\\+?[0-9][0-9 -]{8,14}[0-9])\\s*$';
var LINK_HELP = 'படம் / வீடியோ / ஸ்கிரீன்ஷாட் இருந்தால்: Google Drive-ல் ஏற்றி \'Anyone with the link\' என மாற்றி இணைப்பை இங்கே ஒட்டுங்கள். ' +
  'அல்லது எங்கள் Instagram DM-க்கு அனுப்பி, இங்கே \'DM-ல் அனுப்பினேன்\' என்று எழுதுங்கள்.\n' +
  'Photo / video / screenshot: upload to Google Drive, set \'Anyone with the link\', paste the link here. Or send it to our Instagram DM and write \'sent in DM\'.';
var POST_LINK_HELP = 'Instagram-ல் அந்தப் பதிவைத் திறந்து ⋯ → \'Copy link\' அழுத்தி இங்கே ஒட்டுங்கள். / Open the post → ⋯ → Copy link → paste here.';

function props_() { return PropertiesService.getScriptProperties(); }
function owner_() { return Session.getEffectiveUser().getEmail(); }
function now_() { return Utilities.formatDate(new Date(), 'Asia/Kolkata', 'yyyy-MM-dd HH:mm'); }
function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }

// ------------------------------------------------------------------ setup (run once)
function setup() {
  var p = props_();
  if (!p.getProperty('KEY')) p.setProperty('KEY', Utilities.getUuid().replace(/-/g, ''));
  var form = p.getProperty('FORM_ID') ? FormApp.openById(p.getProperty('FORM_ID')) : createForm_();
  p.setProperty('FORM_ID', form.getId());
  var ss;
  if (p.getProperty('SHEET_ID')) {
    ss = SpreadsheetApp.openById(p.getProperty('SHEET_ID'));
  } else {
    ss = SpreadsheetApp.create('360 News - Promotions');
    form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
    p.setProperty('SHEET_ID', ss.getId());
  }
  var sh = ss.getSheetByName('Promos') || ss.insertSheet('Promos');
  if (sh.getLastRow() === 0) sh.appendRow(COLS);
  var used = ss.getSheetByName('Used') || ss.insertSheet('Used');
  if (used.getLastRow() === 0) used.appendRow(['id', 'page', 'date', 'story', 'time']);
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('onPromoSubmit').forForm(form).onFormSubmit().create();
  ScriptApp.newTrigger('checkReplies').timeBased().everyMinutes(10).create();
  Logger.log('FORM LINK (fill / share this): ' + form.getPublishedUrl());
  Logger.log('EDIT FORM (add the upload question here): ' + form.getEditUrl());
  Logger.log('SHEET (all requests and their status): ' + ss.getUrl());
  Logger.log('KEY (GitHub secret PROMO_KEY): ' + p.getProperty('KEY'));
  Logger.log('Next: Deploy > New deployment > Web app > Execute as Me > Anyone > copy the URL into GitHub secret PROMO_URL');
}

function createForm_() {
  var form = FormApp.create('360 News - Request form');
  buildRequestForm_(form);
  return form;
}

// owner 16 Dec: run once after pasting this file - turns the existing promotion form into the public request form (same form, same
// sheet, same link). Old responses stay in Responses. Prints the link for the Instagram bios.
function setupRequestForm() {
  var p = props_();
  if (!p.getProperty('FORM_ID') || !p.getProperty('SHEET_ID')) setup();
  var form = FormApp.openById(p.getProperty('FORM_ID'));
  buildRequestForm_(form);
  var has = ScriptApp.getProjectTriggers().some(function (t) { return t.getHandlerFunction() === 'onPromoSubmit'; });
  if (!has) ScriptApp.newTrigger('onPromoSubmit').forForm(form).onFormSubmit().create();
  try { form.setPublished(true); } catch (err) {}
  var link = form.getPublishedUrl(), short = link;
  try { short = form.shortenFormUrl(link); } catch (err) {}
  Logger.log('BIO LINK (put this in every Instagram bio): ' + short);
  Logger.log('FORM LINK: ' + link);
  Logger.log('EDIT FORM: ' + form.getEditUrl());
}

function buildRequestForm_(form) {
  form.getItems().forEach(function (it) { form.deleteItem(it); });      // also removes the old File upload (it forces a sign-in)
  form.setTitle('360 News - செய்தி / திருத்தம் / நீக்கம் / விளம்பரம் | News, Correction, Removal, Promotion');
  form.setDescription(
    'வரவேற்கிறோம் / Welcome to News 360\n\n' +
    'எங்கள் Instagram செய்திப் பக்கங்களுக்கு செய்தி அனுப்ப, தவறைத் திருத்த, பதிவை நீக்கக் கோர, விளம்பரம் செய்ய இந்தப் படிவம்.\n' +
    'Use this form to send news, ask for a correction or removal, or ask about promotion.');
  form.setCollectEmail(false);      // the email is our own question, so nobody has to sign in
  form.setLimitOneResponsePerUser(false);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(true);
  form.setProgressBar(true);
  form.setAcceptingResponses(true);
  try { form.setRequireLogin(false); } catch (err) {}      // exists only for Workspace accounts
  form.setConfirmationMessage('✅ உங்கள் கோரிக்கை வெற்றிகரமாக சமர்ப்பிக்கப்பட்டது! விரைவில் நடவடிக்கை எடுப்போம்.\n' +
    'Your request was submitted successfully. We will act on it soon.');

  // the first screen: which page, then email or phone, then what they want
  form.addMultipleChoiceItem().setTitle(RQ.page).setRequired(true)
      .setChoiceValues(Object.keys(PAGES).map(function (k) { return k + ' (@' + HANDLES[PAGES[k]] + ')'; }));
  step('தொடர்பு / Contact', 'ஏதேனும் ஒன்று போதும் / Either one is enough.');
  // owner 16 Dec: email OR phone - one of them is enough (Google Forms cannot require "one of two" questions, so it is one question)
  form.addTextItem().setTitle(RQ.contact).setRequired(true)
      .setValidation(FormApp.createTextValidation()
                     .setHelpText('சரியான மின்னஞ்சல் அல்லது 10 இலக்க எண் / A valid email or a 10-digit phone number')
                     .requireTextMatchesPattern(CONTACT_RE).build());
  step('கோரிக்கை / Request', 'ஒன்றைத் தேர்ந்தெடுங்கள் / Choose one.');
  var type = form.addMultipleChoiceItem().setTitle(RQ.type).setRequired(true);

  // news tip
  first.news = step(RT.news, 'உறுதிப்படுத்திய பிறகே வெளியிடுவோம். / We publish only after checking.');
  form.addTextItem().setTitle('உங்கள் பெயர் / Your name').setHelpText('விருப்பம் / Optional');
  step(RT.news);
  form.addParagraphTextItem().setTitle('என்ன நடந்தது? / What happened?').setRequired(true);
  step(RT.news);
  form.addTextItem().setTitle('எங்கே? (ஊர் / பகுதி) / Where? (town / area)');
  step(RT.news);
  form.addTextItem().setTitle('எப்போது? (தேதி, நேரம்) / When? (date, time)');
  step(RT.news);
  form.addMultipleChoiceItem().setTitle('இந்தத் தகவல் எப்படித் தெரியும்? / How do you know this?').showOtherOption(true)
      .setChoiceValues(['நேரில் பார்த்தேன் / I saw it myself', 'அதிகாரப்பூர்வ அறிவிப்பு / Official notice', 'மற்றவர்கள் சொன்னார்கள் / Heard from others']);
  step(RT.news);
  form.addParagraphTextItem().setTitle('படம் / வீடியோ இணைப்பு / Photo or video link').setHelpText(LINK_HELP);
  step(RT.news);
  form.addMultipleChoiceItem().setTitle('உங்கள் பெயரை வெளியிடலாமா? / Can we publish your name?')
      .setChoiceValues(['வேண்டாம், ரகசியமாக வையுங்கள் / No, keep it secret', 'வெளியிடலாம் / Yes, you can']);

  // correction
  first.corr = step(RT.corr, 'உங்கள் பெயர் விருப்பம் / Your name is optional.');
  form.addTextItem().setTitle('உங்கள் பெயர் / Your name').setHelpText('விருப்பம் / Optional');
  step(RT.corr);
  form.addTextItem().setTitle('பதிவின் இணைப்பு / Post link').setRequired(true).setHelpText(POST_LINK_HELP);
  step(RT.corr);
  form.addTextItem().setTitle('பதிவின் தேதி அல்லது தலைப்பு / Post date or headline');
  step(RT.corr);
  form.addParagraphTextItem().setTitle('எது தவறு? / What is wrong?').setRequired(true);
  step(RT.corr);
  form.addParagraphTextItem().setTitle('சரியான தகவல் என்ன? / What is the correct information?').setRequired(true);
  step(RT.corr);
  form.addParagraphTextItem().setTitle('ஆதாரம் / ஸ்கிரீன்ஷாட் இணைப்பு / Proof or screenshot link').setHelpText(LINK_HELP);

  // removal: disclaimer -> read -> yes/no -> details -> final agreement
  first.del = step(RT.del, DISCLAIMER);
  form.addCheckboxItem().setTitle('☐ படித்தேன் / I have read the above').setRequired(true)
      .setChoiceValues(['படித்தேன் / I have read it']);
  step(RT.del, 'காப்புரிமை காரணமாக இந்தச் செய்தியை உங்கள் கோரிக்கைப்படி நீக்கலாமா? / Remove this news at your request on copyright grounds?');
  var delYN = form.addMultipleChoiceItem().setTitle('நீக்கலாமா? / Remove it?').setRequired(true);
  step(RT.del);
  form.addTextItem().setTitle('உங்கள் பெயர் / Your name').setHelpText('விருப்பம் / Optional');
  step(RT.del);
  form.addTextItem().setTitle('பதிவின் இணைப்பு / Post link').setRequired(true).setHelpText(POST_LINK_HELP);
  step(RT.del);
  form.addTextItem().setTitle('பதிவின் தேதி அல்லது தலைப்பு / Post date or headline');
  step(RT.del);
  form.addMultipleChoiceItem().setTitle('செய்தியுடன் உங்கள் தொடர்பு / Your relation to the news').setRequired(true).showOtherOption(true)
      .setChoiceValues(['செய்தியில் உள்ள நபர் நான் / I am the person in the news', 'குடும்ப உறுப்பினர் / Family member', 'வழக்கறிஞர் / Lawyer for the person']);
  step(RT.del);
  form.addCheckboxItem().setTitle('நீக்கக் காரணம் / Reason for removal').showOtherOption(true)
      .setChoiceValues(['காப்புரிமை / Copyright', 'தவறான தகவல் / Wrong information', 'தனியுரிமை / Privacy',
                        'குழந்தை அல்லது பாதிக்கப்பட்டவரின் அடையாளம் தெரிகிறது / A child\'s or victim\'s identity is shown',
                        'வழக்கு முடிந்தது / விடுதலை / Case closed or acquitted', 'என் படம் அனுமதியின்றி / My photo used without permission']);
  step(RT.del);
  form.addParagraphTextItem().setTitle('விவரம் / Details').setRequired(true);
  step(RT.del);
  form.addParagraphTextItem().setTitle('ஸ்கிரீன்ஷாட் / ஆவண இணைப்பு / Screenshot or document link').setHelpText(LINK_HELP);
  step(RT.del);
  form.addCheckboxItem().setTitle('☐ இந்தச் செய்தியை நீக்குவதற்கு ஒப்புகிறேன் / I agree to remove this news').setRequired(true)
      .setChoiceValues(['ஒப்புகிறேன் / I agree']);

  // promotion - the same questions (Q) the Promos pipeline reads; none is required, an incomplete one is not sampled
  first.promo = step(RT.promo, 'உரிமையாளர் மாதிரி வீடியோவை ஒப்புதல் அளித்த பிறகே விளம்பரம் வரும்; அது "Sponsored" என்று குறிக்கப்படும்.\n' +
                   'The ad runs only after the owner approves a sample, and it is marked "Sponsored".');
  form.addCheckboxItem().setTitle(Q.pages).setChoiceValues([ALL].concat(Object.keys(PAGES)))
      .setHelpText('காலியாக விட்டால் மேலே தேர்ந்தெடுத்த பக்கம். / Empty = the page chosen above.');
  step(RT.promo);
  form.addTextItem().setTitle(Q.brand);
  step(RT.promo);
  form.addTextItem().setTitle(Q.title).setValidation(FormApp.createTextValidation().requireTextLengthLessThanOrEqualTo(40).build());
  step(RT.promo);
  form.addParagraphTextItem().setTitle(Q.message).setValidation(FormApp.createParagraphTextValidation().requireTextLengthLessThanOrEqualTo(80).build());
  step(RT.promo);
  form.addDateItem().setTitle(Q.start);
  step(RT.promo);
  form.addDateItem().setTitle(Q.end);
  step(RT.promo);
  form.addMultipleChoiceItem().setTitle(Q.per_day).setChoiceValues(['All news reels', '1', '2', '3', '5']);
  step(RT.promo);
  form.addParagraphTextItem().setTitle(Q.notes);
  step(RT.promo);
  form.addParagraphTextItem().setTitle(RQ.logo).setHelpText(LINK_HELP);

  // other
  first.other = step(RT.other);
  form.addParagraphTextItem().setTitle('உங்கள் கோரிக்கை / Your message').setRequired(true);
  step(RT.other);
  form.addParagraphTextItem().setTitle('இணைப்பு / Link').setHelpText(LINK_HELP);

  // a branch ends where the next branch starts (the removal's "no" answer ends at once)
  [first.corr, first.del, first.promo, first.other].forEach(function (b) { b.setGoToPage(END); });
  delYN.setChoices([delYN.createChoice('ஆம் / Yes', NEXT), delYN.createChoice('இல்லை / No', END)]);
  type.setChoices([type.createChoice(RT.news, first.news), type.createChoice(RT.corr, first.corr), type.createChoice(RT.del, first.del),
                   type.createChoice(RT.promo, first.promo), type.createChoice(RT.other, first.other)]);
  // owner 16 Dec: every optional question says "விருப்பம் / Optional" under its title (the title itself is not changed,
  // because the sheet and the e-mail read the answers by title)
  form.getItems().forEach(function (it) {
    if (it.getType() === FormApp.ItemType.PAGE_BREAK) return;
    var help = it.getHelpText() || '';
    if (!isRequired_(it) && help.indexOf('Optional') < 0) {
      it.setHelpText(help ? 'விருப்பம் / Optional. ' + help : 'விருப்பம் / Optional');
    }
  });
}

function isRequired_(it) {
  var casts = ['asTextItem', 'asParagraphTextItem', 'asMultipleChoiceItem', 'asCheckboxItem', 'asListItem', 'asDateItem', 'asTimeItem', 'asScaleItem'];
  for (var i = 0; i < casts.length; i++) {
    try { return it[casts[i]]().isRequired(); } catch (err) {}
  }
  return false;
}

// ------------------------------------------------------------------ the sheet
function sheet_(name) { return SpreadsheetApp.openById(props_().getProperty('SHEET_ID')).getSheetByName(name || 'Promos'); }

function rows_() {
  var sh = sheet_(), last = sh.getLastRow();
  if (last < 2) return [];
  return sh.getRange(2, 1, last - 1, COLS.length).getValues().map(function (v, i) {
    var o = { row: i + 2 };
    COLS.forEach(function (c, j) { o[c] = v[j] instanceof Date ? Utilities.formatDate(v[j], 'Asia/Kolkata', 'yyyy-MM-dd') : String(v[j]); });
    return o;
  });
}

function set_(row, fields) {
  var sh = sheet_();
  fields.updated = now_();
  Object.keys(fields).forEach(function (k) {
    var c = COLS.indexOf(k);
    if (c >= 0) sh.getRange(row, c + 1).setValue(fields[k]);
  });
}

// ------------------------------------------------------------------ a new request from the form
// owner 16 Dec: every response -> one e-mail to the owner (Reply goes to the person); a promotion also makes a Promos row
function onPromoSubmit(e) {
  var a = {}, files = [], lines = [];
  e.response.getItemResponses().forEach(function (ir) {
    var t = ir.getItem().getTitle(), r = ir.getResponse();
    if (ir.getItem().getType() === FormApp.ItemType.FILE_UPLOAD) { files = files.concat(r || []); return; }
    a[t] = r;
    var v = Array.isArray(r) ? r.join(', ') : String(r == null ? '' : r);
    if (v.trim()) lines.push(t + '\n  ' + v);
  });
  var type = String(a[RQ.type] || RT.promo);      // a response from the old promotion-only form has no type
  var promo = type === RT.promo ? addPromo_(a, files) : null;
  try { notifyOwner_(a, type, promo, lines); } catch (err) { console.log('owner e-mail not sent: ' + err); }
  try { confirmRequester_(a, type); } catch (err) { console.log('requester e-mail not sent: ' + err); }
}

// owner 16 Dec: after a full submission, a short thank-you e-mail to the person (only if they gave an e-mail address).
// Phone-only people get nothing here. Wording is kept general: no details of what happens next.
var CONFIRM = {};
CONFIRM[RT.news] = ['உங்கள் செய்திக் குறிப்பு கிடைத்தது. விரைவில் பார்ப்போம்.', 'We received your news tip. We will look at it soon.'];
CONFIRM[RT.corr] = ['உங்கள் திருத்தக் கோரிக்கை கிடைத்தது. சீக்கிரம் பண்ணிடுவோம்.', 'We received your correction request. We will act on it soon.'];
CONFIRM[RT.del] = ['உங்கள் நீக்கக் கோரிக்கை கிடைத்தது. சீக்கிரம் பண்ணிடுவோம்.', 'We received your removal request. We will act on it soon.'];
CONFIRM[RT.promo] = ['உங்கள் விளம்பரக் கோரிக்கை கிடைத்தது. சீக்கிரமாக கண்டக்ட் பண்ணுவோம்.', 'We received your promotion request. We will conduct it soon.'];
CONFIRM[RT.other] = ['உங்கள் கோரிக்கை கிடைத்தது. விரைவில் பதில் அளிப்போம்.', 'We received your request. We will reply soon.'];

function confirmRequester_(a, type) {
  var to = String(a[RQ.contact] || '').trim();
  if (!/^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$/.test(to) || !CONFIRM[type]) return;
  var c = CONFIRM[type];
  GmailApp.sendEmail(to, '360 News - கோரிக்கை கிடைத்தது / Request received', c[0] + '\n\n' + c[1] + '\n\n— 360 News');
}


function addPromo_(a, files) {
  var chosen = [].concat(a[Q.pages] || []);
  if (!chosen.length && a[RQ.page]) chosen = [String(a[RQ.page]).split(' (@')[0]];
  var pages = chosen.indexOf(ALL) >= 0 ? Object.keys(PAGES).map(function (k) { return PAGES[k]; })
                                       : chosen.map(function (k) { return PAGES[k]; }).filter(Boolean);
  var n = Math.max(0, sheet_().getLastRow() - 1) + 1;
  var per = String(a[Q.per_day] || 'All news reels');
  var notes = [a[Q.notes], a[RQ.logo] ? 'Logo link: ' + a[RQ.logo] : ''].filter(Boolean).join('\n');
  var ready = !!(pages.length && a[Q.brand] && a[Q.title] && a[Q.start] && a[Q.end]);
  var id = 'PR-' + n, status = ready ? 'sample_needed' : 'incomplete';
  // the sponsor's email / phone are never put in the Promos sheet (the page repos read it); they stay in the form responses
  sheet_().appendRow([id, now_(), pages.join(','), a[Q.brand] || '', a[Q.title] || '', a[Q.message] || '',
                      a[Q.start] || '', a[Q.end] || '', /^\d+$/.test(per) ? per : 'all', notes, files.join(','),
                      status, '', '', '', '', '', now_()]);
  return { id: id, status: status };
}

function notifyOwner_(a, type, promo, lines) {
  var page = String(a[RQ.page] || a[Q.pages] || '?').split(' (@')[0];
  var urgent = type === RT.corr || type === RT.del ? '[URGENT] ' : '';
  var subject = urgent + '[360 REQUEST] ' + page + ' - ' + type.replace(/^\S+\s+/, '') + (promo ? ' ' + promo.id : '');
  var next = type === RT.del ? 'ACTION: Check the post. If it matches, delete it (only after the requester confirmed).'
           : type === RT.corr ? 'ACTION: Check the proof link. If correct, update the post and repost it.'
           : type === RT.news ? 'ACTION: Check the tip and source. Decide whether to publish.'
           : type === RT.promo ? 'ACTION: See the promo status below.'
           : 'ACTION: Read and reply to the requester.';
  var body = next + '\n\n' + lines.join('\n\n');
  if (promo) {
    body += '\n\n---\n' + (promo.status === 'sample_needed'
      ? promo.id + ': a sample reel will be e-mailed to you. The ad runs only after you reply APPROVED.'
      : promo.id + ': details missing (pages, brand, title, start or end date), so no sample is made. Fill them in the Promos ' +
        'sheet and set Status to "sample_needed" to get a sample.');
  }
  var contact = String(a[RQ.contact] || '').trim(), opts = {};
  if (/^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$/.test(contact)) opts.replyTo = contact;      // Reply answers the person
  else if (contact) body = '📞 Phone only - call or WhatsApp: ' + contact + '\n\n' + body;
  GmailApp.sendEmail(owner_(), subject, body, opts);
}

// ------------------------------------------------------------------ the owner's reply to a sample
function checkReplies() {
  rows_().forEach(function (r) {
    if (r.status !== 'sample_sent') return;
    var th = null;
    try { th = r.sample_thread ? GmailApp.getThreadById(r.sample_thread) : null; } catch (err) { th = null; }
    if (!th) {      // the thread id was not saved (Gmail was slow): find the sample e-mail by its subject
      // owner 14 Dec: only the hub's own sent sample (in:sent from the owner), never a look-alike e-mail someone else sent
      th = GmailApp.search('in:sent from:' + owner_() + ' subject:"[360 PROMO SAMPLE] ' + r.id + ' - " newer_than:30d', 0, 1)[0];
      if (!th) return;
      set_(r.row, { sample_thread: th.getId() });
    }
    var msgs = th.getMessages(), seen = Number(r.sample_msgs || 1);
    for (var i = seen; i < msgs.length; i++) {
      if (!fromOwner_(msgs[i])) continue;      // owner 14 Dec: a reply from anyone else is never read as APPROVED / REJECTED / STOP
      var body = String(msgs[i].getPlainBody() || '').split(/\n\s*On .{0,120}wrote:|\n>/)[0].trim();
      var first = body.split('\n')[0].trim().toUpperCase();
      if (/^(APPROVED?|OK|YES)\b/.test(first)) {
        set_(r.row, { status: 'approved', approved_at: now_(), sample_msgs: msgs.length });
        GmailApp.sendEmail(owner_(), '[360 PROMO APPROVED] ' + r.id + ' - ' + r.brand,
          'Approved. The ad runs from ' + r.start + ' to ' + r.end + ' on: ' + r.pages + ' (' +
          (r.per_day === 'all' ? 'all news reels' : r.per_day + ' news reels a day per page') + ').\n' +
          'To stop it early: in the sheet, set Status of ' + r.id + ' to "stopped".');
        return;
      }
      if (/^(REJECT|REJECTED|NO|CHANGE)/.test(first)) {
        set_(r.row, { status: 'changes', owner_points: body.replace(/^\S+\s*[:\-]?\s*/, '').slice(0, 1500), sample_msgs: msgs.length });
        return;
      }
      if (/^STOP/.test(first)) { set_(r.row, { status: 'stopped', sample_msgs: msgs.length }); return; }
    }
  });
}

// owner 14 Dec: true only for a message the owner sent from this account: From is the owner's address AND the message is in Sent
// (a forged From header never lands in Sent)
function fromOwner_(msg) {
  var from = String(msg.getFrom() || ''), m = from.match(/<([^>]+)>/);
  var addr = (m ? m[1] : from).trim().toLowerCase();
  if (!addr || addr !== String(owner_()).toLowerCase()) return false;
  var mid = '';
  try { mid = String(msg.getHeader('Message-ID') || '').replace(/^\s*<|>\s*$/g, ''); } catch (err) { mid = ''; }
  if (!mid) return false;
  try { return GmailApp.search('in:sent rfc822msgid:' + mid, 0, 1).length > 0; } catch (err) { return false; }
}

// ------------------------------------------------------------------ setup from the phone (no editor needed)
// Open  <Web app URL>?setup=1  once, signed in as the owner, and allow the permissions: setup() runs and the page shows the links
// and the KEY. It shows the KEY only that first time; after that the KEY is in Project Settings > Script properties.
// owner 14 Dec: only the owner's own signed-in session may run it (anyone else gets a short text), and the answer is plain text,
// never an HtmlService page (an HtmlService page lets a visitor call setup / checkReplies ... through google.script.run as the owner).
function text_(t) { return ContentService.createTextOutput(t).setMimeType(ContentService.MimeType.TEXT); }
function setupPage_() {
  var me = '';
  try { me = String(Session.getActiveUser().getEmail() || '').toLowerCase(); } catch (err) { me = ''; }
  if (!me || me !== String(owner_()).toLowerCase()) return text_('Not available.');
  var first = !props_().getProperty('KEY');
  if (!first) return text_('360 Promo Hub is already set up.\nThe KEY is in the Apps Script project: Project Settings > Script properties.');
  setup();
  var p = props_(), form = FormApp.openById(p.getProperty('FORM_ID')), ss = SpreadsheetApp.openById(p.getProperty('SHEET_ID'));
  return text_('360 Promo Hub - set up\n\n' +
      'FORM LINK (fill / share):\n' + form.getPublishedUrl() + '\n\n' +
      'EDIT FORM (add the File upload question):\n' + form.getEditUrl() + '\n\n' +
      'SHEET (requests and status):\n' + ss.getUrl() + '\n\n' +
      'KEY - copy it into GitHub secret PROMO_KEY in all 7 repos (shown only this once):\n' + p.getProperty('KEY') + '\n');
}

// ------------------------------------------------------------------ the page repos (GitHub) talk to the hub
// owner 14 Dec: constant-time compare (SHA-256 of both, every byte looked at); the key may also come in the JSON body of a POST
// ({"key": ...}) so it stays out of URLs; the old ?key= still works for the current page repos
function keyEq_(given, key) {
  given = String(given || ''); key = String(key || '');
  if (!given || !key) return false;
  var a = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, given, Utilities.Charset.UTF_8);
  var b = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, key, Utilities.Charset.UTF_8);
  var diff = 0;
  for (var i = 0; i < a.length; i++) diff |= (a[i] ^ b[i]);
  return diff === 0;
}
function authorized_(e) {
  var key = props_().getProperty('KEY');
  if (!key || !e) return false;
  if (e.parameter && keyEq_(e.parameter.key, key)) return true;
  if (e.postData && e.postData.contents) {
    try { return keyEq_(JSON.parse(e.postData.contents).key, key); } catch (err) { return false; }
  }
  return false;
}
// owner 14 Dec: action=file gives only a picture that a promotion request uploaded (its id is in the file_ids column), never any
// other Drive file of the owner
function promoFileIds_() {
  var ids = {};
  rows_().forEach(function (r) { String(r.file_ids || '').split(',').forEach(function (x) { x = x.trim(); if (x) ids[x] = true; }); });
  return ids;
}

function doGet(e) {
  if (e && e.parameter && e.parameter.setup === '1') return setupPage_();
  if (!authorized_(e)) return json_({ ok: false, error: 'unauthorized' });
  try {
    var a = e.parameter.action;
    if (a === 'promos') return json_({ ok: true, promos: rows_(), used: used_() });
    if (a === 'file') {
      var fid = String(e.parameter.id || '').trim();
      if (!fid || !promoFileIds_()[fid]) return json_({ ok: false, error: 'not a promotion file' });
      var f = DriveApp.getFileById(fid), b = f.getBlob();
      return json_({ ok: true, name: f.getName(), mime: b.getContentType(), data: Utilities.base64Encode(b.getBytes()) });
    }
    if (a === 'ping') return json_({ ok: true, time: now_() });
    return json_({ ok: false, error: 'unknown action ' + a });
  } catch (err) {
    return json_({ ok: false, error: String(err) });
  }
}

function used_() {
  var sh = sheet_('Used'), last = sh.getLastRow(), out = {};
  if (last < 2) return out;
  var from = Math.max(2, last - 3000);
  sh.getRange(from, 1, last - from + 1, 3).getValues().forEach(function (v) {
    var d = v[2] instanceof Date ? Utilities.formatDate(v[2], 'Asia/Kolkata', 'yyyy-MM-dd') : String(v[2]);
    var k = v[0] + '|' + v[1] + '|' + d;
    out[k] = (out[k] || 0) + 1;
  });
  return out;
}

var PIPELINE_STATUS = ['sample_needed', 'changes', 'stopped'];

function doPost(e) {
  if (!authorized_(e)) return json_({ ok: false, error: 'unauthorized' });
  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    var b = JSON.parse(e.postData.contents || '{}');
    delete b.key;      // owner 14 Dec: the key (when sent in the body) is never passed on
    var r = b.id ? rows_().filter(function (x) { return x.id === b.id; })[0] : null;
    if (b.action === 'used') {
      sheet_('Used').appendRow([b.id, b.page, b.date, b.story || '', now_()]);
      return json_({ ok: true });
    }
    if (b.action === 'update' && r) {
      // owner 14 Dec: the page repos only move a request back to a new sample (or stop it); "approved" is the owner's alone
      // (APPROVED reply from the owner, or the owner editing the sheet)
      if (b.status !== undefined && PIPELINE_STATUS.indexOf(String(b.status)) < 0) return json_({ ok: false, error: 'status not allowed: ' + b.status });
      var f = {};
      ['title', 'message', 'status'].forEach(function (k) { if (b[k] !== undefined) f[k] = b[k]; });
      set_(r.row, f);
      return json_({ ok: true });
    }
    if (b.action === 'sample' && r) {
      var subject = '[360 PROMO SAMPLE] ' + r.id + ' - ' + r.brand;
      var text = 'Sample reel with your ad (' + b.page_label + ', news: ' + (b.headline || '') + '):\n' + b.video_url + '\n\n' +
        'Ad title: ' + (b.title || r.title) + '\nAd message: ' + (b.message || r.message) + '\nPages: ' + r.pages +
        '\nDates: ' + r.start + ' to ' + r.end + '\nReels a day per page: ' + r.per_day + '\n' +
        (b.not_applied ? '\nThese points could not be applied automatically: ' + b.not_applied + '\n' : '') +
        '\nREPLY to this e-mail with:\n  APPROVED  - the ad starts on the start date\n' +
        '  REJECTED  followed by your changes (e.g. "REJECTED change the title to ...")\n  STOP  - cancel this request\n';
      GmailApp.sendEmail(owner_(), subject, text);
      Utilities.sleep(3000);
      var th = GmailApp.search('subject:"' + subject + '" newer_than:1d', 0, 1)[0];
      set_(r.row, { status: 'sample_sent', sample_url: b.video_url, sample_thread: th ? th.getId() : '',
                    sample_msgs: th ? th.getMessageCount() : 1 });
      return json_({ ok: true });
    }
    if (b.action === 'digest') {
      var opts = b.html ? { htmlBody: b.html } : {};
      if (b.attachment && b.attachment.data) {      // owner 22 Nov: the reel for a manual post
        opts.attachments = [Utilities.newBlob(Utilities.base64Decode(b.attachment.data), b.attachment.type || 'video/mp4', b.attachment.name || 'reel.mp4')];
      }
      GmailApp.sendEmail(owner_(), b.subject, b.text || '', opts);
      return json_({ ok: true });
    }
    return json_({ ok: false, error: 'unknown action or id' });
  } catch (err) {
    return json_({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}
