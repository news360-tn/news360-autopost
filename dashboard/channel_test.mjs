// owner 26 Dec: the news for the broadcast channels, with a made-up Instagram answer. The store (Code.gs) and the page's own code (Index.html).
import fs from 'fs'; import vm from 'vm';
import {make} from './view_fake.mjs';
const t = (n, ok, x) => { console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok || x === undefined ? '' : '  -> ' + JSON.stringify(x).slice(0, 300))); if (!ok) process.exitCode = 1; };
const W = make(), log = u => W.ask({action: 'login', user: u, pass: u === 'siva' ? 'abc123' : 'xyz789'}).token, siva = log('siva'), team = log('team');
const get = o => W.ask(Object.assign({action: 'channel', token: siva, page: 'salem'}, o)), sent = o => W.ask(Object.assign({action: 'channel_sent', token: siva, page: 'salem'}, o));
W.ctx.viewSync();
let v = get(); const all = v.items && v.items.map(i => i.id);
t('the page\'s own posts of the last 30 hours, newest first', v.ok && all.length > 2 && all[0] === '90000' && v.items.every(i => Date.now() - new Date(i.t) < 30 * 3600000 && i.url), v);
v = sent({ids: [all[0], all[1]]}); t('marked as sent, the time is kept', v.ok && !!v.last.salem, v);
t('sent news never come back', JSON.stringify(get().items.map(i => i.id)) === JSON.stringify(all.slice(2)));
W.ctx.viewSync(); t('also after Instagram was read again', !get().items.some(i => i.id === all[0]));
t('another page is not touched', !Object.keys(get({page: 'karur'}).last).includes('karur') && get({page: 'karur'}).ok);
sent({ids: [all[0]], undo: true}); t('undo brings back only that news', get().items[0].id === all[0] && !get().items.some(i => i.id === all[1]));
t('no login: refused', get({token: 'x.y'}).error === 'login' && sent({token: 'x', ids: ['1']}).error === 'login');
t('a view-only login: refused', !get({token: team}).ok && !sent({token: team, ids: ['1']}).ok);
t('unknown page or wrong ids: refused', !get({page: 'chennai'}).ok && !get({page: 'madurai'}).ok && !sent({ids: ['__proto__', 'a']}).ok && !sent({ids: 'x'}).ok && !sent({}).ok);
const f = Object.values(W.drive).find(x => x.name === 'news360-channel-sent.json'), keep = f.text; f.text = keep.slice(0, 20);
t('a damaged list: said, nothing offered twice, never overwritten', !get().ok && !sent({ids: [all[3]]}).ok && f.text === keep.slice(0, 20)); f.text = keep;
t('the caption of a new post comes along (to know a shop\'s video)', get().items[0].d.includes('மேலும் விவரம்'));
t('nothing was sent to Instagram', W.posts.length === 0);

// ---- the page's own code
const html = fs.readFileSync(new URL('./Index.html', import.meta.url), 'utf8'), code = html.slice(html.indexOf('/* owner 26 Dec: BROADCAST CHANNEL'), html.indexOf('/* screens */'));
const at = iso => { const now = new Date(iso + '+05:30').getTime(); class D extends Date { constructor(...a) { if (a.length) super(...a); else super(now); } static now() { return now; } }
  const c = {Date: D, document: {addEventListener() {}}, safeUrl: u => u, istDay: d => new Date(d.getTime() + 330 * 60000).toISOString().slice(0, 10)}; vm.createContext(c); vm.runInContext(code, c); return c; };
const P = (id, x, when, l) => ({id: String(id), x, t: new Date(when + '+05:30').toISOString(), url: 'https://www.instagram.com/reel/R' + id + '/', l: l || 0});
const kind = at('2026-12-26T18:30').chKind;
const K = {power: ['தேவூர் பகுதியில் நாளை (டிசம்பர் 24) மின்தடை: காலை 10 மணி முதல்'], alert: ['நாமக்கல் மாவட்ட பள்ளிகளுக்கு நாளை விடுமுறை', 'சேலத்தில் கனமழை எச்சரிக்கை', 'கோவையில் ஜனவரி 4 முதல் 450 தனியார் பஸ்கள் வேலை நிறுத்தம்'],
  crime: ['குமாரபாளையம் அருகே தலைமறைவான கஞ்சா வியாபாரி கைது', 'பவானியில் பைக் மோதி வாலிபர் பலி', 'மின்தடையை கண்டித்து மறியல்: 20 பேர் கைது', 'காட்டு யானை தாக்கி வனக்காப்பாளர் படுகாயம்'], small: ['குமாரபாளையத்தில் பொது இடத்தில் மது குடித்த 6 பேர் கைது', 'குமாரபாளையத்தில் 53.5 கிலோ புகையிலை பறிமுதல்: இருவர் கைது'],
  useful: ['பரமத்தி வேலூரில் டிசம்பர் 27 இலவச கண் சிகிச்சை முகாம்', 'கைத்தறி நெசவாளர் வாரிசுகளுக்கு கல்வி உதவித்தொகை', 'சிறப்பு ஆசிரியர் தகுதித்தேர்வு: 2,226 பேர்', 'சேலம் கோட்டத்தில் 300 சிறப்புப் பேருந்துகள்', 'திருப்பூரில் விடுமுறைக்கு 90 சிறப்பு பஸ்கள்'], local: ['உடுமலை அண்ணா பூங்காவில் கேமரா பொருத்தக் கோரிக்கை', 'சர்ச்சுகள் ஜொலிப்பு: நள்ளிரவு சிறப்பு திருப்பலி', 'துப்புரவு அலுவலர் பணியிட மாற்றம்', 'மாணவர் சத்யன் கிரிக்கெட் அணிக்குத் தேர்வு'],
  daily: ['இன்றைய ராசி பலன் | 26 டிசம்பர் 2026', 'இன்றைய தங்கம், வெள்ளி விலை | 26 டிசம்பர் 2026']};
for (const k in K) K[k].forEach(x => t('kind ' + k + ': ' + x.slice(0, 40), kind(x) === k, kind(x)));
const news = [P(1, '🏛️ பூங்காவில் கேமரா கோரிக்கை', '2026-12-26T09:00', 500), P(2, '🚔 கஞ்சா வியாபாரி கைது', '2026-12-26T10:00', 5), P(3, '💼 இலவச கண் சிகிச்சை முகாம்', '2026-12-26T11:00', 9), P(4, '⚡ பரமத்தியில் நாளை (டிசம்பர் 27) மின்தடை', '2026-12-26T12:00'),
  P(5, '⚡ சேலத்தில் இன்று மின்தடை', '2026-12-26T05:00'), P(6, '🔆 இன்றைய ராசி பலன்', '2026-12-26T05:30', 90), P(7, '🚨 மது குடித்த 6 பேர் கைது', '2026-12-26T12:30', 80), P(8, '🚔 லாரி மோதி ஒருவர் பலி', '2026-12-26T13:00', 40), P(9, '', '2026-12-26T14:00')];
let c = at('2026-12-26T18:30'); c.CH.d = {items: news};
const ids = () => Array.from(c.chItems(), p => p.id).join();
t('evening: power cut, crime, useful, local, small, daily; the finished cut is gone', ids().startsWith('4,8,2,3,1,') && !ids().includes('5') && ids().endsWith('7,6'), ids());
c.chAuto(); t('ticked at first: at most 5, never small, daily or without a title', Object.keys(c.CH.on).sort().join() === '1,2,3,4,8', Object.keys(c.CH.on));
let m = c.chParts(); t('one message: title and link only, the most important first', m.length === 1 && m[0].startsWith('🌆 நாமக்கல் 360 - மாலை செய்திகள் (26 டிசம்பர்)\n\n⚡ மின்தடை\nபரமத்தியில் நாளை (டிசம்பர் 27) மின்தடை\n👉 நியூஸ் வீடியோ லிங்க்: https://www.instagram.com/reel/R4/\n\n🚑 சாலை விபத்து\n'), m[0]);
c = at('2026-12-27T06:30'); c.CH.d = {items: news}; t('morning: useful before crime, and today\'s cut is still there', ids().startsWith('4,3,8,2,1'), ids()); c.chAuto(); t('morning heading', c.chParts()[0].startsWith('🌅 நாமக்கல் 360 - காலை செய்திகள் (27 டிசம்பர்)'));
c = at('2026-12-31T20:00'); c.CH.d = {items: [P(1, 'கரூரில் ஜனவரி 1 மின்தடை', '2026-12-31T12:00'), P(2, 'கரூரில் டிசம்பர் 31 மின்தடை', '2026-12-31T08:00')]}; t('a cut over the new year', ids() === '1', ids());
c = at('2026-12-26T18:30'); c.CH.n = 10; c.CH.d = {items: Array.from({length: 14}, (_, i) => P(100 + i, 'நாமக்கல் அருகே நீளமான செய்தித் தலைப்பு ' + 'அ'.repeat(70) + i, '2026-12-26T10:' + (10 + i)))}; c.chAuto(); m = c.chParts();
t('10 news: cut between two news, nothing lost, each message short enough', m.length > 1 && m.every(x => x.length <= 950) && m.join().split('👉').length === 11 && m[0].includes(' 1/' + m.length), m.map(x => x.length));
// what exactly the news is about, never a broad "crime / accident" or "useful"
const lab = x => c.chLabel({h: c.chHead(x)});
const shown = (x, d) => { c.CH.d = {items: [{...P(1, x, '2026-12-26T12:00'), d}]}; return c.chItems().length === 1; };
Object.entries({'குமாரபாளையம் அருகே தலைமறைவான கஞ்சா வியாபாரி கைது': '🚔 கஞ்சா கைது', 'குமாரபாளையத்தில் வீட்டில் பிரிட்ஜ் தீ விபத்து: ரூ.2 லட்சம் பொருட்கள் சேதம்': '🔥 தீ விபத்து', 'எலச்சிபாளையம் அருகே பசுமாடு திருட்டு: ஒருவர் கைது': '🚔 கால்நடை திருட்டு',
  'பரமத்தி வேலூரில் டிசம்பர் 27 இலவச கண் சிகிச்சை முகாம்': '👁️ கண் சிகிச்சை முகாம்', 'காளிபாளையத்தில் டிசம்பர் 27 கால்நடை சுகாதார முகாம்': '🐄 கால்நடை முகாம்', 'நாமக்கல்: கைத்தறி நெசவாளர் வாரிசுகளுக்கு கல்வி உதவித்தொகை': '🎓 உதவித்தொகை',
  'பவானி கோவிலில் 20 உண்டியல் எண்ணிக்கை': '🛕 கோவில் செய்தி', 'பவானி அருகே ஓடும் லாரியில் தீ: தேங்காய் மட்டைகள் எரிந்தன': '🔥 தீ விபத்து', 'சேலம் குணசேகரனின் ரூ.100 ஓவியம்': '📰 நாமக்கல் செய்தி'}).forEach(([x, l]) => t('label ' + l, lab(x) === l, lab(x)));
t('a shop\'s video is not offered, the owner sends it himself', !shown('💰 பழைய பொருட்கள் வாங்குபவர் தேடுகிறீர்களா?', '💰 பழைய பொருட்கள் வாங்குபவர் தேடுகிறீர்களா?\n\n🛍️ ஸ்ரீ முருகன் டிரேடர்ஸ் – ஈரோடு\n📞 98765 43210'));
t('an automatic news with an ad on it stays, with its own kind', shown('சேலத்தில் கஞ்சா வியாபாரி கைது', 'சேலத்தில் கஞ்சா வியாபாரி கைது\n🤝 Sponsored: ABC Silks\n📞 98765 43210') && c.chItems()[0].lab === '🚔 கஞ்சா கைது');
t('a news made by hand is offered', shown('சேலத்தில் ரத்த தான முகாம்', '🩸 ரத்த தான முகாம்\n📍 இடம்: அரசு மருத்துவமனை') && shown('சேலத்தில் ரத்த தான முகாம்', undefined));
t('a news with a phone number is no shop', c.chShop('🩸 ரத்த தான முகாம்\n📍 இடம்: அரசு மருத்துவமனை\n📞 98765 43210\n\n📰 முழு விவரம்:\n…', '') === '' && c.chShop('காணவில்லை\nஅரசு மருத்துவமனை அருகே\n98765 43210', '') === '');
