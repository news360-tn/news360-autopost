// owner 24 Dec: Code.gs in a stand-in for Google, with made-up Instagram / Facebook / YouTube answers. No network, no real token.
import fs from 'fs'; import vm from 'vm'; import crypto from 'crypto';
const dir = new URL('.', import.meta.url).pathname;
export const EVIL = '<img src=x onerror="window.HACKED=1"><script>window.HACKED=1</script>';
export function make(o = {}) {
  const now = o.now || Date.now(), iso = m => new Date(now - m * 60000).toISOString().replace('.000Z', '+0000').replace(/\.\d+Z$/, '+0000');
  const W = {now, props: Object.assign({DASH_USERS: 'siva:abc123,team:xyz789', DASH_WRITE_KEY: 'k'.repeat(40), DASH_POSTERS: 'siva', IG_TOKEN_SALEM: 'TOK-IG-SALEM', FB_TOKEN_SALEM: 'TOK-FB-SALEM',
    IG_TOKEN_ERODE: 'TOK-DEAD', FB_TOKEN_ERODE: 'TOK-FB-NOPERM', YT_API_KEY: 'TOK-YT'}, o.props || {}), cache: {}, drive: {}, calls: [], posts: [], logs: [], broken: {}, down: false};
  let n = 0;
  const file = id => ({getId: () => id, getBlob: () => ({getDataAsString: () => W.drive[id].text}), setContent: t => { W.drive[id].text = t; }, setTrashed() {}});
  // ---- the made-up platforms
  const NAMES = ['karthik_salem', 'priya.r', 'mani_vlogs', 'deepa1990', 'suresh.kumar', 'anbu_tn30'];
  const TXT = ['நல்ல தகவல், நன்றி!', 'இது எப்போது நடந்தது?', 'எங்கள் பகுதியில் மின்தடை எத்தனை மணிக்கு?', 'Super news 👍', 'இது தவறான செய்தி, சரி பார்க்கவும்'];
  const HEAD = ['சேலத்தில் நாளை மின்தடை: பகுதிகள் பட்டியல்', 'ஏற்காடு மலைப்பாதையில் போக்குவரத்து மாற்றம்', 'தங்கம் விலை இன்று குறைந்தது', 'மேட்டூர் அணை நீர்மட்டம் உயர்வு', 'சேலம் ரயில் நிலையத்தில் புதிய வசதி'];
  W.media = Array.from({length: 130}, (_, i) => ({id: String(90000 + i), caption: HEAD[i % 5] + '\nமேலும் விவரம்', timestamp: iso(60 + i * 300), permalink: 'https://www.instagram.com/reel/x' + i + '/', media_type: 'VIDEO', media_product_type: 'REELS', like_count: 400 - i, comments_count: i % 9 === 0 ? 3 : 0}));
  W.igc = id => [{id: id + '1', text: id === '90000' ? EVIL : TXT[id % 5], username: NAMES[id % 6], timestamp: iso(30 + (id - 90000) * 300), like_count: 2, replies: {data: [{id: id + '2', text: 'நன்றி! விவரம் caption-ல் உள்ளது.', username: 'salem360', timestamp: iso(20 + (id - 90000) * 300)}]}},
    {id: id + '3', text: TXT[(id % 5 + 2) % 5], username: NAMES[(id % 6 + 1) % 6], timestamp: iso(15 + (id - 90000) * 300), like_count: 0}];
  W.conv = Array.from({length: 45}, (_, i) => ({id: 'aWdf' + i, updated_time: iso(40 + i * 900), participants: {data: [{id: '555', username: 'salem360'}, {id: '7' + i, username: NAMES[i % 6]}]},
    messages: {data: Array.from({length: i === 0 ? 20 : 3}, (_, j) => ({id: 'm' + i + '-' + j, created_time: iso(40 + i * 900 + j * 12), from: j % 2 === (i % 3 ? 0 : 1) ? {id: '555', username: 'salem360'} : {id: '7' + i, username: NAMES[i % 6]}, message: j === 5 ? '' : TXT[(i + j) % 5]})), paging: i === 0 ? {next: 'x', cursors: {after: 'MM'}} : {}}}));
  W.fbp = Array.from({length: 60}, (_, i) => ({id: '555_' + i, message: HEAD[(i + 1) % 5], created_time: iso(80 + i * 400), permalink_url: 'https://www.facebook.com/reel/' + i, shares: {count: i % 7}, reactions: {summary: {total_count: 90 - i}}, comments: {summary: {total_count: i % 10 === 0 ? 2 : 0}}}));
  W.fbconv = [{id: 't_1', updated_time: iso(200), participants: {data: [{id: '66', name: 'Ravi S'}, {id: '555', name: 'Salem 360'}]}, messages: {data: Array.from({length: 20}, (_, j) => ({id: 'f' + j, created_time: iso(200 + j * 10), from: j % 2 ? {id: '555', name: 'Salem 360'} : {id: '66', name: 'Ravi S'}, message: 'செய்தி ' + (120 - j)})), paging: {next: 'x', cursors: {after: '20'}}}}];
  const page = (list, q, lim) => { const a = Number(q.get('after') || 0), l = Number(q.get('limit') || lim); return {data: list.slice(a, a + l), paging: a + l < list.length ? {next: 'x', cursors: {after: String(a + l)}} : {cursors: {after: 'end'}}}; };
  const err = (code, http) => ({http: http || 400, body: {error: {code, message: 'secret text TOK'}}});
  W.answer = (raw, opt) => {
    const u = new URL(raw), q = u.searchParams, host = u.host, p = u.pathname.replace(/^\/v26\.0/, '').replace(/^\/youtube\/v3/, ''), tok = q.get('access_token') || ((opt || {}).payload || {}).access_token;
    if (W.down) return {http: 503, body: {}};
    if ((opt || {}).method === 'post' && p !== '/refresh_access_token') {      // a reply: only written down here
      if (host === 'oauth2.googleapis.com') return {body: W.badYt ? {error: 'invalid_grant'} : {access_token: 'TOK-YT-LOGIN'}};
      W.posts.push({host, p, auth: opt.headers.Authorization, body: JSON.parse(opt.payload)});
      if (W.postFail) return W.postFail;
      return {body: {id: 'r' + W.posts.length}};
    }
    if (tok === 'TOK-DEAD') return err(190, 401);
    if (host === 'graph.instagram.com') {
      if (p === '/refresh_access_token') return {body: {access_token: tok}};
      if (p === '/me') return {body: {id: '551', user_id: '555', username: 'salem360', followers_count: 14230}};
      if (p === '/me/media') return {body: page(W.media, q, 25)};
      if (p === '/me/conversations') return {body: page(W.conv, q, 20)};
      if (p === '/me/insights') return {body: {data: ['views', 'reach', 'likes', 'shares'].map((name, i) => ({name, total_value: {value: Math.round(9000 / (i * i * 4 + 1) * (1 + Number(q.get('since')) / 86400 % 5 / 5))}}))}};
      if (/\/insights$/.test(p)) return {body: {data: [{name: 'views', values: [{value: 18230}]}, {name: 'reach', values: [{value: 12011}]}, {name: 'saved', values: [{value: 41}]}, {name: 'ig_reels_avg_watch_time', values: [{value: 7400}]}]}};
      if (/\/comments$/.test(p)) { const id = p.split('/')[1]; return W.broken[id] ? err(100) : {body: {data: W.igc(id)}}; }
    }
    if (host === 'graph.facebook.com') {
      const np = tok === 'TOK-FB-NOPERM';
      if (p === '/me') return {body: np ? {id: '777', name: 'Erode 360', followers_count: 800} : {id: '555', name: 'Salem 360', followers_count: 5120}};
      if (np && p !== '/me/published_posts') return err(200, 403);
      if (p === '/me/published_posts') return np ? {body: {data: []}} : {body: /insights/.test(q.get('fields')) ? {data: W.fbp.slice(0, 50).map((x, i) => ({id: x.id, insights: {data: [{name: 'post_media_view', values: [{value: 5000 - i * 40}]}]}}))} : page(W.fbp, q, 25)};
      if (p === '/me/conversations') return {body: {data: W.fbconv}};
      if (p === '/t_1/messages') { const a = Number(q.get('after')); return {body: {data: Array.from({length: a < 120 ? 50 : 0}, (_, j) => ({id: 'f' + (a + j), created_time: iso(200 + (a + j) * 10), from: {id: '66', name: 'Ravi S'}, message: 'பழைய செய்தி ' + (120 - a - j)})), paging: a + 50 < 120 ? {next: 'x', cursors: {after: String(a + 50)}} : {}}}; }
      if (p === '/me/insights') return {body: {data: [{name: 'page_media_view', values: Array.from({length: 27}, (_, i) => ({value: 2000 + i * 30, end_time: new Date(now - (26 - i) * 86400000).toISOString()}))}]}};
      if (/\/comments$/.test(p)) { const id = p.split('/')[1]; return {body: {data: [{id: id + '_c1', message: TXT[1], created_time: iso(70), from: {id: '66', name: 'Ravi S'}}, {id: id + '_c2', message: 'இன்று காலை', created_time: iso(60), from: {id: '555', name: 'Salem 360'}, parent: {id: id + '_c1'}}]}}; }
    }
    if (host === 'www.googleapis.com') {
      if (p === '/commentThreads') return {body: {items: [{id: 'yc1', snippet: {videoId: 'vid1', totalReplyCount: 0, topLevelComment: {id: 'yc1', snippet: {authorDisplayName: '@tamil', textOriginal: 'எங்கே இது?', publishedAt: iso(90), likeCount: 1, authorChannelId: {value: 'UCother'}}}}}]}};
      if (p === '/playlistItems') return {body: {items: [{contentDetails: {videoId: 'vid1'}}]}};
      if (p === '/videos') return {body: {items: [{id: 'vid1', snippet: {title: HEAD[2], publishedAt: iso(400)}, statistics: {viewCount: '1520', likeCount: '33', commentCount: '1'}}]}};
      if (p === '/channels') return {body: {items: [{snippet: {title: 'Salem 360'}, statistics: {subscriberCount: '910'}}]}};
    }
    return err(100);
  };
  const go = (url, opt) => { W.calls.push({url, opt}); const a = W.answer(url, opt); return {getResponseCode: () => a.http || 200, getContentText: () => JSON.stringify(a.body)}; };
  const ist = d => new Date(d.getTime() + 330 * 60000).toISOString();
  const ctx = {
    PropertiesService: {getScriptProperties: () => ({getProperty: k => W.props[k] || null, setProperty: (k, v) => { W.props[k] = String(v); }})},
    LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}}), getUserLock: () => ({tryLock: () => !W.locked, releaseLock() {}})},
    CacheService: {getScriptCache: () => ({get: k => W.cache[k] || null, put: (k, v) => { W.cache[k] = v; }, remove: k => { delete W.cache[k]; }})},
    Utilities: {computeHmacSha256Signature: (m, k) => Array.from(crypto.createHmac('sha256', k).update(m).digest()), base64EncodeWebSafe: x => Buffer.from(x).toString('base64url'), base64DecodeWebSafe: s => Array.from(Buffer.from(s, 'base64url')),
      newBlob: b => ({getDataAsString: () => Buffer.from(b).toString()}), formatDate: d => ist(d).slice(0, 10)},
    DriveApp: {getFilesByName: nm => { const ids = Object.keys(W.drive).filter(i => W.drive[i].name === nm); let k = 0; return {hasNext: () => k < ids.length, next: () => file(ids[k++])}; },
      createFile: (nm, t) => { const id = 'f' + (++n); W.drive[id] = {name: nm, text: t}; return file(id); }, getFileById: id => { if (!W.drive[id]) throw new Error('no'); return file(id); }},
    UrlFetchApp: {fetchAll: l => { if (W.boom) throw new Error('Address unavailable: ' + l[0].url); return l.map(x => go(x.url, x)); }, fetch: (u, x) => { if (W.boom) throw new Error('Address unavailable: ' + u); return go(u, x); }},
    ScriptApp: {getProjectTriggers: () => [], newTrigger: f => ({timeBased: () => ({everyMinutes: m => ({create: () => { W.trigger = [f, m]; }})})})},
    MimeType: {PLAIN_TEXT: 't'}, ContentService: {MimeType: {JSON: 'j'}, createTextOutput: t => ({t, setMimeType() { return this; }})}, HtmlService: {},
    console: {log: (...a) => W.logs.push(a.join(' ')), warn: (...a) => W.logs.push(a.join(' '))}, Logger: {log: a => W.logs.push(String(a))},
  };
  vm.createContext(ctx); vm.runInContext(fs.readFileSync(dir + 'Code.gs', 'utf8'), ctx);
  W.ctx = ctx; W.ask = b => JSON.parse(ctx.doPost({postData: {contents: JSON.stringify(b)}}).t);
  W.read = name => { const f = Object.values(W.drive).find(x => x.name === name); return f ? JSON.parse(f.text) : null; };
  W.put = data => W.ask({action: 'put', key: W.props.DASH_WRITE_KEY, data});
  return W;
}
