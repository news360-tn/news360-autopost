import fs from 'fs'; import vm from 'vm'; import crypto from 'crypto';
const dir = process.argv[2] || new URL('.', import.meta.url).pathname;
// --- the store (Code.gs) in a stand-in for Google
// owner 28 Nov: 'team' can sign in but only 'siva' may add news (DASH_POSTERS); Drive holds several files now (numbers, requests, pictures)
let props = {DASH_USERS: 'siva:abc123,team:xyz789', DASH_WRITE_KEY: 'k'.repeat(40), DASH_POSTERS: 'siva'}, cache = {}, file = null;
const drive = {}; let driveN = 0;
const driveFile = id => ({getId: () => id, getBlob: () => ({getDataAsString: () => drive[id].text, getBytes: () => drive[id].bytes}),
                          setContent: t => { drive[id].text = t; }, setTrashed: v => { drive[id].trashed = v; }});
const istParts = d => { const x = new Date(d.getTime() + 330 * 60000).toISOString(); return {yyyy: x.slice(0, 4), yy: x.slice(2, 4), MM: x.slice(5, 7), dd: x.slice(8, 10), HH: x.slice(11, 13), mm: x.slice(14, 16), ss: x.slice(17, 19)}; };
const ctx = {
  PropertiesService: {getScriptProperties: () => ({getProperty: k => props[k] || null, setProperty: (k, v) => { props[k] = String(v); }})},
  LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}})},
  CacheService: {getScriptCache: () => ({get: k => cache[k] || null, put: (k, v) => { cache[k] = v; }, remove: k => { delete cache[k]; }})},
  Utilities: {computeHmacSha256Signature: (m, k) => Array.from(crypto.createHmac('sha256', k).update(m).digest()),
    base64EncodeWebSafe: x => Buffer.from(x).toString('base64url'), base64DecodeWebSafe: s => Array.from(Buffer.from(s, 'base64url')),
    newBlob: (b, type, name) => ({bytes: b, type, name, getDataAsString: () => Buffer.from(b).toString()}),
    base64Decode: s => Array.from(Buffer.from(String(s), 'base64')), base64Encode: b => Buffer.from(b).toString('base64'),
    formatDate: (d, tz, f) => { const p = istParts(d); return f.replace(/yyyy|yy|MM|dd|HH|mm|ss/g, k => p[k]); }},
  DriveApp: {getFilesByName: n => { const ids = Object.keys(drive).filter(i => drive[i].name === n && !drive[i].trashed); let k = 0; return {hasNext: () => k < ids.length, next: () => driveFile(ids[k++])}; },
             createFile: (a, t) => { const id = 'f' + (++driveN); drive[id] = typeof a === 'string' ? {name: a, text: t} : {name: a.name, bytes: a.bytes}; if (typeof a === 'string' && a.indexOf('dashboard-data') >= 0) file = t; return driveFile(id); },
             getFileById: id => { if (!drive[id] || drive[id].trashed) throw new Error('no such file'); return driveFile(id); }},
  MimeType: {PLAIN_TEXT: 'text/plain'},
  ContentService: {MimeType: {JSON: 'json'}, createTextOutput: t => ({t, setMimeType() { return this; }})},
  HtmlService: {}, Date, Math, Object, String, Number, JSON,
};
vm.createContext(ctx); vm.runInContext(fs.readFileSync(dir + '/Code.gs', 'utf8'), ctx);
// --- the website file, with fetch to the store wired to Code.gs doPost
const src = fs.readFileSync(dir + '/worker.js', 'utf8');
const mod = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
globalThis.fetch = async (url, init) => new Response(ctx.doPost({postData: {contents: init.body}}).t);
const W = mod.default, env = {DASH_URL: 'https://script.example/exec'};
const call = (path, body, method, e) => W.fetch(new Request('https://news360-backend.pages.dev' + path, {method: method || 'POST', body: body ? JSON.stringify(body) : undefined}), e || env);
const t = (n, ok) => { console.log((ok ? 'PASS ' : 'FAIL ') + n); if (!ok) process.exitCode = 1; };
// collector puts data
ctx.doPost({postData: {contents: JSON.stringify({action: 'put', key: 'k'.repeat(40), data: {posts: [{id: 1}], pages: {}, updated: 'x'}})}});
let r = await call('/', null, 'GET'); let h = await r.text(); const r2 = await call('/erode', null, 'GET'); t('district link served', r2.status === 200 && (await r2.text()).includes('News360')); t('file paths not served', (await call('/x.php', null, 'GET')).status === 404);
t('home page served', r.status === 200 && h.includes('News360') && r.headers.get('content-security-policy'));
t('page does not contain the store link', !h.includes('script.example'));
r = await call('/api/login', {user: 'siva', pass: 'abc123'}); let j = await r.json(); t('login works through the website', j.ok && j.token);
let d = await (await call('/api/data', {token: j.token})).json(); t('data arrives with the token', d.posts && d.posts.length === 1);
d = await (await call('/api/data', {token: 'bad.token'})).json(); t('bad token gets nothing', d.error === 'login' && !d.posts);
j = await (await call('/api/login', {user: 'siva', pass: 'nope'})).json(); t('wrong password refused', !j.ok);
r = await call('/api/put', {key: 'k'.repeat(40)}); t('nothing else is passed through (no write via website)', r.status === 404);
r = await call('/api/login', {user: 'siva', pass: 'abc123'}, 'POST', {}); t('missing DASH_URL explained', r.status === 500);
r = await W.fetch(new Request('https://x/api/login', {method: 'POST', body: 'x'.repeat(3000)}), env); t('oversized request refused', r.status === 413);
// ---------------------------------------------------------------- owner 28 Nov: ADD NEWS (typed in the backend, taken by the page's pipeline)
const KEY = 'k'.repeat(40), storeAsk = b => JSON.parse(ctx.doPost({postData: {contents: JSON.stringify(b)}}).t);
const siva = (await (await call('/api/login', {user: 'siva', pass: 'abc123'})).json()).token, team = (await (await call('/api/login', {user: 'team', pass: 'xyz789'})).json()).token;
const NEWS = 'ஈரோடு பெருந்துறையில் நாளை காலை 9 மணி முதல் மதியம் 2 மணி வரை மின்தடை என மின்வாரியம் அறிவித்துள்ளது. பராமரிப்புப் பணி காரணமாக இந்த மின்தடை.';
const PIC = Buffer.from('fake-jpeg-bytes-0123456789').toString('base64');
j = await (await call('/api/manual_list', {token: team})).json(); t('a view-only login sees no Add news', j.ok && j.can_post === false && j.items.length === 0);
j = await (await call('/api/manual', {token: team, page: 'erode', text: NEWS})).json(); t('a view-only login cannot add news', !j.ok && /only view/.test(j.error));
j = await (await call('/api/manual', {token: 'bad.token', page: 'erode', text: NEWS})).json(); t('no login, no news', !j.ok && j.error === 'login');
j = await (await call('/api/manual', {token: siva, page: 'erode'})).json(); t('content or a link is needed', !j.ok);
j = await (await call('/api/manual', {token: siva, page: 'chennai', text: NEWS})).json(); t('only the 7 district pages', !j.ok);
j = await (await call('/api/manual', {token: siva, page: 'erode', text: NEWS, link: 'javascript:alert(1)'})).json(); t('a link must be http(s)', !j.ok);
j = await (await call('/api/manual', {token: siva, page: 'erode', text: NEWS, kind: 'followup'})).json(); t('a follow-up names the earlier post', !j.ok);
j = await (await call('/api/manual', {token: siva, page: 'erode', text: 'short'})).json(); t('too short content refused', !j.ok);
j = await (await call('/api/manual', {token: siva, page: 'erode', text: NEWS, image: {type: 'image/gif', data: PIC}})).json(); t('only JPG / PNG / WEBP pictures', !j.ok);
j = await (await call('/api/manual', {token: siva, page: 'erode', kind: 'followup', format: 'carousel', text: NEWS, details: 'கூடுதல்', old: 'RN-661', note: 'do not name the worker',
                                      image: {type: 'image/jpeg', data: PIC}})).json();
const BN = j.id; t('the owner adds a news', j.ok && /^BN-\d{6}-\d{6}-\d{3}$/.test(BN));
j = await (await call('/api/manual', {token: siva, page: 'erode', kind: 'followup', text: NEWS, old: 'RN-661'})).json(); t('the same news twice is refused while it waits', !j.ok && /already waiting/.test(j.error));
j = await (await call('/api/manual_list', {token: siva})).json();
t('it shows as waiting, with its format', j.can_post && j.items.length === 1 && j.items[0].status === 'waiting' && j.items[0].format === 'carousel' && j.items[0].kind === 'followup' && j.items[0].image === 1 && !('image_id' in j.items[0]) && !('note' in j.items[0]));
r = await call('/api/manual_take', {key: KEY, pages: ['erode']}); t('the website never passes the pipeline calls on', r.status === 404);
t('the pipeline calls need the key', storeAsk({action: 'manual_take', key: 'wrong', pages: ['erode']}).error === 'refused' && storeAsk({action: 'manual_done', id: BN, status: 'posted'}).error === 'refused');
t('quick check: nothing for another page', storeAsk({action: 'manual_take', key: KEY, pages: ['salem'], peek: true}).waiting === 0);
j = storeAsk({action: 'manual_take', key: KEY, pages: ['erode'], peek: true}); t('quick check: one news waits for Erode, nothing changed', j.waiting === 1 && j.open.length === 0);
j = storeAsk({action: 'manual_take', key: KEY, pages: ['salem']}); t('another page takes nothing', j.ok && j.items.length === 0);
j = storeAsk({action: 'manual_take', key: KEY, pages: ['erode']});
t('the page takes it with everything the owner gave', j.items.length === 1 && j.items[0].id === BN && j.items[0].text === NEWS && j.items[0].details === 'கூடுதல்' && j.items[0].old === 'RN-661' && j.items[0].note === 'do not name the worker' &&
  j.items[0].format === 'carousel' && j.items[0].kind === 'followup' && j.items[0].by === 'siva' && j.items[0].image.data === PIC && j.items[0].image.type === 'image/jpeg');
t('it is not given out twice', storeAsk({action: 'manual_take', key: KEY, pages: ['erode']}).items.length === 0);
j = await (await call('/api/manual_cancel', {token: siva, id: BN})).json(); t('a taken news cannot be cancelled', !j.ok);
t('saved in the Sheet: filed', storeAsk({action: 'manual_done', key: KEY, id: BN, status: 'filed', story: 'RN-900', msg: 'written - the posting job posts it'}).ok);
t('the picture is removed from the store once it is filed', Object.keys(drive).filter(i => drive[i].bytes && !drive[i].trashed).length === 0);
j = storeAsk({action: 'manual_take', key: KEY, pages: ['erode'], peek: true}); t('the filed news is followed until it is posted', j.waiting === 0 && j.open.length === 1 && j.open[0].story === 'RN-900' && j.open[0].status === 'filed');
storeAsk({action: 'manual_done', key: KEY, id: BN, status: 'held', story: 'RN-900', msg: 'held: location unknown'});
storeAsk({action: 'manual_done', key: KEY, id: BN, status: 'posted', story: 'RN-900', links: {instagram: 'https://www.instagram.com/p/abc/', facebook: 'https://www.facebook.com/1'}});
j = await (await call('/api/manual_list', {token: siva})).json();
t('posted with its links', j.items[0].status === 'posted' && j.items[0].story === 'RN-900' && j.items[0].links.instagram === 'https://www.instagram.com/p/abc/' && j.items[0].links.facebook === 'https://www.facebook.com/1');
j = await (await call('/api/manual', {token: siva, page: 'salem', link: 'https://www.dinamalar.com/news/x'})).json(); const BN2 = j.id; t('a news can be only a link', j.ok);
j = await (await call('/api/manual_cancel', {token: team, id: BN2})).json(); t('a view-only login cannot cancel', !j.ok);
j = await (await call('/api/manual_cancel', {token: siva, id: BN2})).json(); t('a waiting news can be cancelled', j.ok);
t('a cancelled news is never taken', storeAsk({action: 'manual_take', key: KEY, pages: ['salem']}).items.length === 0 && storeAsk({action: 'manual_take', key: KEY, pages: ['salem'], peek: true}).waiting === 0);
r = await W.fetch(new Request('https://x/api/manual_list', {method: 'POST', body: 'x'.repeat(3000)}), env); t('oversized list request refused', r.status === 413);
r = await W.fetch(new Request('https://x/api/manual', {method: 'POST', body: JSON.stringify({token: siva, page: 'erode', text: NEWS, image: {type: 'image/jpeg', data: 'A'.repeat(6600000)}})}), env); t('a picture that is too large is refused by the website', r.status === 413);
d = await (await call('/api/data', {token: siva})).json(); t('the numbers are untouched by the news requests', d.posts && d.posts.length === 1);
// ---------------------------------------------------------------- owner 28 Nov: NEWS CAMPAIGNS (sample first, published only after Approve)
const istToday = (() => { const p = istParts(new Date()); return `${p.yyyy}-${p.MM}-${p.dd}`; })(), far = '2099-12-31';
const CAMPAIGN = {token: siva, brand: 'Sri Lakshmi Silks', title: 'தீபாவளி சிறப்பு விற்பனை', message: 'ஈரோடு பெருந்துறை ரோடு', pages: ['erode', 'salem', 'chennai'], start: istToday, end: far,
                  mode: 'per_day', count: 3, news: 'normal', note: 'only shop name', image: {type: 'image/png', data: PIC}};
j = await (await call('/api/camp_list', {token: team})).json(); t('a view-only login sees no campaigns', j.ok && j.can_post === false && j.items.length === 0);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {token: team}))).json(); t('a view-only login cannot add a campaign', !j.ok);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {brand: ''}))).json(); t('a campaign needs the sponsor name', !j.ok);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {pages: ['chennai']}))).json(); t('a campaign needs one of the 7 pages', !j.ok);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {end: '2020-01-01', start: '2019-12-01'}))).json(); t('a campaign that is already over is refused', !j.ok);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {start: far, end: istToday}))).json(); t('the end date cannot be before the start date', !j.ok);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {count: 0}))).json(); t('a news count is needed when not every news', !j.ok);
j = await (await call('/api/camp', CAMPAIGN)).json(); const CP = j.id; t('the owner adds a campaign', j.ok && /^CP-\d{6}-\d{6}-\d{3}$/.test(CP));
j = await (await call('/api/camp_list', {token: siva})).json();
t('it waits for its sample; unknown pages are dropped', j.items.length === 1 && j.items[0].status === 'sample_needed' && j.items[0].pages.join() === 'erode,salem' && j.items[0].count === 3 && j.items[0].news === 'normal' && j.items[0].image === 1 && !('image_id' in j.items[0]));
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'approve'})).json(); t('nothing can be approved before its sample is ready', !j.ok);
r = await call('/api/camp_feed', {key: KEY}); t('the website never passes the campaign pipeline calls on', r.status === 404);
t('the campaign pipeline calls need the key', storeAsk({action: 'camp_feed', key: 'wrong'}).error === 'refused' && storeAsk({action: 'camp_sample', id: CP, video_url: 'https://v/x.mp4'}).error === 'refused');
t('quick check: the first page makes the sample', storeAsk({action: 'manual_take', key: KEY, pages: ['erode'], peek: true}).camp === 1 && storeAsk({action: 'manual_take', key: KEY, pages: ['salem'], peek: true}).camp === 0);
j = storeAsk({action: 'camp_feed', key: KEY});
t('the pipeline reads it as a promotion row', j.promos.length === 1 && j.promos[0].id === CP && j.promos[0].status === 'sample_needed' && j.promos[0].pages === 'erode,salem' && j.promos[0].per_day === '3' && j.promos[0].total === '' &&
  j.promos[0].news === 'normal' && j.promos[0].brand === 'Sri Lakshmi Silks' && j.promos[0].file_ids === CP);
j = storeAsk({action: 'camp_file', key: KEY, id: CP}); t('the pipeline reads the ad picture', j.ok && j.data === PIC && j.mime === 'image/png');
t('a sample link must be https', !storeAsk({action: 'camp_sample', key: KEY, id: CP, video_url: 'javascript:alert(1)'}).ok);
t('the sample arrives', storeAsk({action: 'camp_sample', key: KEY, id: CP, page: 'erode', video_url: 'https://media.example/s1.mp4', headline: 'ஒரு செய்தி'}).ok);
j = await (await call('/api/camp_list', {token: siva})).json(); t('the owner sees the sample and decides', j.items[0].status === 'sample_ready' && j.items[0].sample.url === 'https://media.example/s1.mp4' && j.items[0].sample.page === 'erode');
t('a sample that is ready is not offered to the news reels', storeAsk({action: 'camp_feed', key: KEY}).promos.length === 0 && storeAsk({action: 'manual_take', key: KEY, pages: ['erode'], peek: true}).camp === 0);
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'changes'})).json(); t('a retry needs the points', !j.ok);
j = await (await call('/api/camp_decide', {token: team, id: CP, decision: 'approve'})).json(); t('a view-only login cannot approve', !j.ok);
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'changes', points: 'shorter title'})).json(); t('retry sample with points', j.ok && j.status === 'changes');
j = storeAsk({action: 'camp_feed', key: KEY}); t('the points reach the pipeline', j.promos[0].status === 'changes' && j.promos[0].owner_points === 'shorter title');
storeAsk({action: 'camp_update', key: KEY, id: CP, title: 'தீபாவளி விற்பனை', message: 'ஈரோடு', status: 'sample_needed'});
storeAsk({action: 'camp_sample', key: KEY, id: CP, page: 'erode', video_url: 'https://media.example/s2.mp4', headline: 'x', not_applied: 'colour change'});
j = await (await call('/api/camp_list', {token: siva})).json(); t('the new sample replaces the old one', j.items[0].status === 'sample_ready' && j.items[0].title === 'தீபாவளி விற்பனை' && j.items[0].sample.url === 'https://media.example/s2.mp4' && j.items[0].sample.not_applied === 'colour change');
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'approve'})).json(); t('approved by the owner', j.ok && j.status === 'approved');
j = storeAsk({action: 'camp_feed', key: KEY}); t('only now it is offered to the news reels', j.promos.length === 1 && j.promos[0].status === 'approved');
storeAsk({action: 'camp_used', key: KEY, id: CP, page: 'erode', date: istToday, story: 'RN-1'}); storeAsk({action: 'camp_used', key: KEY, id: CP, page: 'erode', date: istToday, story: 'RN-2'}); storeAsk({action: 'camp_used', key: KEY, id: CP, page: 'salem', date: istToday, story: 'RN-9'});
j = storeAsk({action: 'camp_feed', key: KEY}); t('uses are counted per page and day, and in total', j.used[CP + '|erode|' + istToday] === 2 && j.used[CP + '|salem|' + istToday] === 1 && j.used[CP + '|total'] === 3);
j = await (await call('/api/camp_list', {token: siva})).json(); t('the backend shows how often it ran', j.items[0].used_total === 3 && j.items[0].used_today === 3);
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'pause'})).json(); t('a running campaign can be paused', j.ok && storeAsk({action: 'camp_feed', key: KEY}).promos.length === 0);
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'resume'})).json(); t('and resumed', j.ok && storeAsk({action: 'camp_feed', key: KEY}).promos.length === 1);
j = await (await call('/api/camp_decide', {token: siva, id: CP, decision: 'reject'})).json(); t('and stopped for good', j.ok && storeAsk({action: 'camp_feed', key: KEY}).promos.length === 0);
j = await (await call('/api/camp', Object.assign({}, CAMPAIGN, {mode: 'total', count: 50, news: 'priority', pages: ['trichy'], image: null}))).json();
j = storeAsk({action: 'camp_feed', key: KEY}); t('a total-count campaign for priority news', j.promos.length === 1 && j.promos[0].total === '50' && j.promos[0].per_day === 'all' && j.promos[0].news === 'priority' && j.promos[0].file_ids === '');
r = await call('/', null, 'GET'); t('sample videos may play in the page (and nothing else is loosened)', /media-src https:;/.test(r.headers.get('content-security-policy')) && /default-src 'self'/.test(r.headers.get('content-security-policy')));
// owner 14 Dec: login tokens signed with SESSION_SECRET (not DASH_WRITE_KEY, a GitHub secret)
const oldTok = ctx.login('siva', 'abc123').token;
t('without SESSION_SECRET the old token signing still works', !!ctx.checkToken_(oldTok));
props.SESSION_SECRET = 's'.repeat(48);
t('a token signed with DASH_WRITE_KEY stops working once SESSION_SECRET is set', ctx.checkToken_(oldTok) === '');
const forged = (() => { const body = Buffer.from('siva|' + (Date.now() + 3600e3)).toString('base64url'); return body + '.' + crypto.createHmac('sha256', 'k'.repeat(40) + '|dash-token').update(body).digest('base64url'); })();
t('the collector key cannot make a login token', ctx.checkToken_(forged) === '');
const newTok = ctx.login('siva', 'abc123').token; t('a new login works with SESSION_SECRET', ctx.checkToken_(newTok) === 'siva');
for (const k of Object.keys(cache)) delete cache[k];
for (let i = 0; i < 40; i++) ctx.login('guess' + i, 'x');
t('wrong logins on other names never lock the owner out', ctx.login('siva', 'abc123').ok);
h = fs.readFileSync(dir + '/Index.html', 'utf8');
const safeUrlSrc = h.match(/function safeUrl\(u\)[^\n]*/)[0];
const safeUrl = vm.runInNewContext('(' + safeUrlSrc.replace(/\s*\/\/ owner.*$/, '') + ')');
t('page links: only https', safeUrl('https://www.instagram.com/p/x') && !safeUrl('javascript:alert(1)') && !safeUrl('JAVASCRIPT:alert(1)') && !safeUrl('data:text/html,x') && !safeUrl('http://x.com') && !safeUrl(' javascript:x'));
t('no page link is written without the https check', !/href="' \+ esc\((x|p)\.url\)/.test(h));

// ---------------------------------------------------------------- owner 23 Dec: comments and messages (read only) + YouTube per day
const own2 = storeAsk({action: 'login', user: 'siva', pass: 'abc123'}).token, team2 = storeAsk({action: 'login', user: 'team', pass: 'xyz789'}).token;      // fresh logins: the secret changed above
const CM = {platform: 'instagram', page: 'erode', id: 'c1', text: 'x', t: '2026-12-23T05:00:00Z'}, MS = {platform: 'instagram', page: 'erode', id: 'm1', last: []};
t('comments and messages come only from the store itself, never from outside', storeAsk({action: 'inbox_put', key: KEY, page: 'erode', comments: [CM]}).error === 'refused');
ctx.DriveApp.createFile('news360-inbox.json', JSON.stringify({erode: {at: 'x', pl: {instagram: {comments: [CM], messages: [MS]}}}}), 't');
j = await (await call('/api/view', {token: own2, part: 'posts', page: 'erode', pl: 'instagram'})).json(); t('the page view answers through the website', j.ok && j.total === 0 && j.info.set === 0);
j = await (await call('/api/view', {token: 'bad.token', part: 'check'})).json(); t('no login, no page view', j.error === 'login' && !j.pages);
j = await (await call('/api/inbox', {token: own2})).json(); t('the owner sees comments and messages', j.ok && j.messages_ok && j.pages.erode.comments.length === 1 && j.pages.erode.messages.length === 1);
j = await (await call('/api/inbox', {token: team2})).json(); t('messages only for the DASH_POSTERS logins', j.ok && !j.messages_ok && j.pages.erode.comments.length === 1 && j.pages.erode.messages.length === 0);
j = await (await call('/api/inbox', {token: 'bad.token'})).json(); t('no login, no inbox', j.error === 'login' && !j.pages);
r = await call('/api/inbox_put', {key: KEY, page: 'erode'}); t('the website never writes the inbox', r.status === 404);
const yt = (today, v, ch, n) => ({today, posts: [{platform: 'youtube', page: 'erode', id: 'v', t: '2026-12-20T05:00:00Z', views: v}], followers: {erode: {youtube: {n, views: ch}}}});
storeAsk({action: 'put', key: KEY, data: yt('2026-12-22', 100, 5000, 40)}); storeAsk({action: 'put', key: KEY, data: yt('2026-12-23', 160, 5300, 43)});
j = await (await call('/api/data', {token: own2})).json();
t('YouTube views and subscribers of the day', j.posts[0].g1 === 60 && j.daily.erode.youtube['2026-12-23'] === 300 && j.followers.erode.youtube.days['2026-12-23'] === 3);
