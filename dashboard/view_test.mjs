// owner 24 Dec: the page-wise view (posts, comments, messages, insights) with made-up answers
import {make, EVIL} from './view_fake.mjs';
const t = (n, ok, x) => { console.log((ok ? 'PASS ' : 'FAIL ') + n + (ok || x === undefined ? '' : '  -> ' + JSON.stringify(x).slice(0, 300))); if (!ok) process.exitCode = 1; };
const W = make(); W.put({posts: [], pages: {}, followers: {salem: {youtube: {channel: 'UCsalem', n: 910}}}, updated: 'x'});
const siva = W.ask({action: 'login', user: 'siva', pass: 'abc123'}).token, team = W.ask({action: 'login', user: 'team', pass: 'xyz789'}).token;
const view = (part, o) => W.ask(Object.assign({action: 'view', token: siva, page: 'salem', pl: 'instagram', part}, o));
W.ctx.setupView(); t('the reading starts every 15 minutes', W.trigger[0] === 'viewSync' && W.trigger[1] === 15);
const first = W.calls.length; for (let i = 0; i < 6; i++) W.ctx.viewSync();
let v = view('posts'); t('all 130 posts, also the old ones, 40 at a time', v.total === 130 && v.items.length === 40 && v.items[0].id === '90000', [v.total, v.items && v.items.length]);
t('the next rows', view('posts', {off: 120}).items.length === 10);
t('likes and comment counts', v.items[0].l === 400 && v.items[0].c === 3);
v = view('comments'); t('comments of old posts too, with the reply under them', v.total === 30 && v.items.some(c => c.r.length === 1 && c.r[0].me === 1), v.total);
t('not answered filter', view('comments', {open: true}).total === 15, view('comments', {open: true}).total);
t('search', view('comments', {q: 'no such words'}).total === 0);
v = view('chats'); t('all 45 chats', v.total === 45, v.total);
v = view('chat', {id: 'aWdf0'}); t('a chat from both sides, oldest first', v.total === 20 && v.items.some(m => m.me) && v.items.some(m => !m.me) && v.items[0].t < v.items[19].t);
t('older Instagram messages: said clearly', v.older === 'closed'); t('a short chat is complete', view('chat', {id: 'aWdf3'}).older === '');
v = view('chat', {pl: 'facebook', id: 't_1'}); t('Facebook: older messages are fetched page by page', v.total === 120 && v.older === '' && v.items.length === 60, [v.total, v.older]);
t('Facebook: the earlier part of the chat', view('chat', {pl: 'facebook', id: 't_1', off: 60}).items.length === 60);
// history grows beyond the platform's 20 messages
W.conv[0].messages.data = Array.from({length: 20}, (_, j) => ({id: 'new' + j, created_time: new Date(W.now + 60000 + j * 1000).toISOString(), from: {id: '70', username: 'karthik_salem'}, message: 'new ' + j})); W.conv[0].updated_time = new Date(W.now + 99000).toISOString();
W.ctx.viewSync(); t('messages read before stay when the platform gives only newer ones', view('chat', {id: 'aWdf0'}).total === 40);
v = view('comments', {pl: 'facebook'}); t('Facebook comment with our reply under it', v.items[0].r.length === 1 && v.items[0].r[0].me === 1 && v.items[0].u === 'Ravi S');
v = view('comments', {pl: 'youtube'}); t('YouTube comments', v.total === 1 && v.items[0].on.length > 5, v); t('YouTube videos', view('posts', {pl: 'youtube'}).items[0].v === 1520);
v = view('days'); t('page insights of 28 days', Object.keys(v.days).length === 28, Object.keys(v.days || {}).length); t('Facebook page views', Object.keys(view('days', {pl: 'facebook'}).days).length >= 27);
t('Facebook post views', view('posts', {pl: 'facebook'}).items[0].v === 5000);
v = view('post', {id: '90000'}); t('a post opens with its insights and comments', v.ins.reach === 12011 && v.items.length === 2 && v.items.some(c => c.x === EVIL));
let c0 = W.calls.length; view('post', {id: '90000'}); t('its insights are kept for a while', W.calls.length === c0);
// who may see what
t('no login, nothing', view('posts', {token: 'x.y'}).error === 'login' && W.ask({action: 'view_sync', token: 'x', page: 'salem'}).error === 'login');
v = view('chats', {token: team}); t('messages only for DASH_POSTERS', v.items.length === 0 && !v.messages_ok && view('chat', {token: team, id: 'aWdf0'}).items.length === 0); t('comments for every login', view('comments', {token: team}).total === 30);
t('unknown page, platform, part, id', [view('posts', {page: 'chennai'}), view('posts', {pl: 'x'}), view('zzz'), view('chat', {id: '__proto__'}), view('post', {id: 'constructor'})].every(x => !x.ok));
// problems stay where they belong
v = W.ask({action: 'view', token: siva, part: 'check'}); const e = v.pages.erode;
t('expired token named', e.instagram.feat.login.ok === 0 && /IG_TOKEN_ERODE/.test(e.instagram.feat.login.msg)); t('missing permission named', e.facebook.feat.messages.ok === 0 && /pages_messaging/.test(e.facebook.feat.messages.msg), e.facebook.feat);
t('missing token shown', v.pages.karur.instagram.set === 0); t('other pages are not touched', Object.values(v.pages.salem.instagram.feat).every(x => x.ok === 1), v.pages.salem.instagram.feat);
const all = JSON.stringify([v, view('posts'), W.ask({action: 'inbox', token: siva}), Object.values(W.drive).map(f => f.text), W.logs]); t('no token in answers, files or logs', !all.includes('TOK-'));
W.boom = true; W.ctx.viewSync(); W.boom = false; t('no connection: nothing lost, no address logged', view('posts').total === 130 && !W.logs.join().includes('graph.'));
W.ctx.viewSync(); t('it recovers by itself', W.ask({action: 'view', token: siva, part: 'check'}).pages.salem.instagram.feat.posts.ok === 1);
const nm = Object.values(W.drive).find(f => f.name === 'news360-view-salem-instagram-m.json'), keep = nm.text; nm.text = keep.slice(0, 500); W.conv[1].updated_time = new Date(W.now + 1e6).toISOString(); W.ctx.viewSync();
t('a damaged file is never overwritten', nm.text === keep.slice(0, 500)); nm.text = keep;
W.media[0].id = '90000'; W.props.IG_TOKEN_SALEM = 'TOK-OTHER'; const A = W.answer; W.answer = (u, o) => /instagram\.com\/me\?/.test(u) && /TOK-OTHER/.test(u) ? {body: {id: '1', user_id: '999', username: 'karur360'}} : A(u, o); W.ctx.viewSync();
v = W.ask({action: 'view', token: siva, part: 'check'}); t('a token of another page is refused, not mixed', v.pages.salem.instagram.wrong === 'karur360' && view('posts').total === 130); W.answer = A; W.props.IG_TOKEN_SALEM = 'TOK-IG-SALEM';
W.locked = true; t('two readings never run together', W.ask({action: 'view_sync', token: siva, page: 'salem'}).busy === true); W.locked = false;
t('opening a page reads it now, then waits', W.ask({action: 'view_sync', token: siva, page: 'salem'}).ok && W.ask({action: 'view_sync', token: siva, page: 'salem'}).fresh);
v = W.ask({action: 'inbox', token: siva}); t('the all-pages screens get the newest', v.pages.salem.comments.length === 37 && v.pages.salem.messages.length >= 25 && v.pages.salem.counts['90000'][0] === 400 && /IG_TOKEN_ERODE/.test(v.pages.erode.notes.instagram), [v.pages.salem.comments.length, v.pages.salem.messages.length]);
t('messages of the all-pages screen only for DASH_POSTERS', W.ask({action: 'inbox', token: team}).pages.salem.messages.length === 0);
// how many calls: 11 pages with every token, one quiet day
const Q = make({props: Object.fromEntries(['NAMAKKAL', 'RASIPURAM', 'COIMBATORE', 'ERODE', 'KARUR', 'SALEM', 'TIRUPUR', 'TRICHY', 'MADURAI', 'RANIPET', 'KALLAKURICHI'].map(p => ['IG_TOKEN_' + p, 'a']).concat(['NAMAKKAL', 'RASIPURAM', 'COIMBATORE', 'ERODE', 'KARUR', 'SALEM', 'TIRUPUR', 'TRICHY'].map(p => ['FB_TOKEN_' + p, 'b'])))});
Q.put({posts: [], pages: {}, followers: Object.fromEntries(['namakkal', 'coimbatore', 'erode', 'karur', 'salem', 'tirupur', 'trichy'].map(p => [p, {youtube: {channel: 'UC' + p}}])), updated: 'x'});
for (let i = 0; i < 12; i++) Q.ctx.viewSync(); const back = Q.calls.length; c0 = back; Q.ctx.viewSync(); const quiet = Q.calls.length - c0; console.log('first-time history of 11 pages (made-up size): ' + back + ' calls; one quiet round: ' + quiet + ' calls, 96 rounds a day = ' + quiet * 96);
t('a quiet day stays far below 20,000 calls', quiet * 96 < 6000, quiet);
