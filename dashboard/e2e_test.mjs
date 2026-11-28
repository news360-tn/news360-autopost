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
