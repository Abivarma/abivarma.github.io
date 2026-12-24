// The shop in the real runtime of Cloudflare, with a false GitHub and a false Razorpay.   node test/run.mjs
import { Miniflare, Response } from 'miniflare';
import { createHmac, createHash, generateKeyPairSync } from 'node:crypto';
import { readFileSync, writeFileSync, mkdtempSync, existsSync, renameSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const R = new URL('..', import.meta.url).pathname, T = mkdtempSync('/tmp/shop-');
const { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 });
const real = existsSync(R + 'box.pub'); if (real) renameSync(R + 'box.pub', R + 'box.real');       // a key only for this test
writeFileSync(R + 'box.pub', publicKey.export({ type: 'spki', format: 'pem' }));
try { execFileSync('python3', [R + 'build.py', T]) } finally { rmSync(R + 'box.pub'); if (real) renameSync(R + 'box.real', R + 'box.pub') }
let M = JSON.parse(readFileSync(T + '/shop/manifest.json')), broken = '', hits = [], pay = {}, orders = {}, sent = null;
const outboundService = async q => {
  const u = new URL(q.url); hits.push(u.pathname);
  if (u.host === 'raw.githubusercontent.com') { const f = u.pathname.split('/main/shop/')[1]; if (f === 'manifest.json') return Response.json(M); if (f === broken) return new Response('something else'); return existsSync(T + '/shop/' + f) ? new Response(readFileSync(T + '/shop/' + f)) : new Response('no', { status: 404 }) }
  if (u.host === 'api.razorpay.com') {
    if (q.headers.get('authorization') !== 'Basic ' + btoa('rzp_x:shh')) return new Response('{}', { status: 401 });
    if (u.pathname === '/v1/orders') { sent = await q.json(); const id = 'order_NEW' + Object.keys(orders).length + 'aaa'; orders[id] = { id, ...sent }; return Response.json(orders[id]) }
    const [, , kind, id] = u.pathname.split('/'), x = (kind === 'orders' ? orders : pay)[id]; return x ? Response.json(x) : new Response('{}', { status: 400 });
  }
  return new Response('OLD SITE ' + u.pathname);
};
const S = { BOX_KEY: privateKey.export({ type: 'pkcs8', format: 'der' }).toString('base64'), LINK_KEY: 'l1nk', PRICE: '399' }, KEYS = { RZP_ID: 'rzp_x', RZP_SECRET: 'shh', RZP_HOOK: 'hook' };
const make = v => new Miniflare({ modules: [{ type: 'ESModule', path: 'worker.js', contents: readFileSync(R + (process.argv[2] || 'src/worker.js'), 'utf8') }], compatibilityDate: '2026-07-30', bindings: { ...S, ...v }, kvNamespaces: ['SHOP'], kvPersist: T + '/kv', outboundService });
let mf = make({}), n = 0, bad = 0; const ok = (name, x, info = '') => { n++; if (!x) bad++; console.log((x ? 'ok   ' : 'FAIL ') + name, x ? '' : JSON.stringify(info)) };
const get = (p, o = {}) => mf.dispatchFetch('https://abivarma.com' + p, { redirect: 'manual', ...o }), sha = b => createHash('sha256').update(Buffer.from(b)).digest('hex');
const tick = async () => (await (await mf.getWorker()).scheduled({ cron: '*/5 * * * *' })).outcome;
const mine = id => `/kit/yours/${id}.` + createHmac('sha256', 'l1nk').update('kit ' + id).digest().subarray(0, 15).toString('base64url') + '/';
const post = async (p, b, h = {}) => { const r = await mf.dispatchFetch('https://abivarma.com/kit/api/' + p, { method: 'POST', headers: { origin: 'https://abivarma.com', ...h }, body: typeof b === 'string' ? b : JSON.stringify(b) }); return [r.status, await r.json().catch(() => null)] };

// the timer
ok('before the first run there is no page, and nothing breaks', (await get('/kit/')).status === 404);
broken = M.files[2].src; ok('a wrong file is refused', await tick() !== 'ok'); ok('and the page waits', (await get('/kit/')).status === 404); broken = '';
let runs = 0; while ((await get('/kit/')).status !== 200 && runs < 9) { await tick(); runs++ } ok('the page is here after a few runs', runs > 0 && runs < 6, runs);
hits = []; await tick(); ok('nothing new: only the list is read', hits.length === 1, hits);
// the page
let r = await get('/kit/?from=film-3'), t = await r.text(); ok('the page', r.headers.get('content-type').startsWith('text/html') && t.includes('Get the kit for ₹399') && !t.includes('{{'), r.status);
const all = [...t.matchAll(/(?:src|href|srcset)="(\/kit\/a\/[^"]+)"/g)].map(m => m[1]).concat([...t.matchAll(/url\((\/kit\/a\/[^)]+)\)/g)].map(m => m[1])), st = []; for (const a of all) { const x = await get(a); st.push(x.status); if (!x.headers.get('cache-control').includes('immutable')) st.push('cache') } ok(all.length + ' pictures and letters are all there, for a year', all.length > 10 && st.every(x => x === 200), st);
r = await get('/kit?from=a'); ok('/kit goes to /kit/', r.status === 301 && r.headers.get('location') === '/kit/?from=a'); r = await get('/kit/buy?from=a'); ok('the button leads to Topmate', r.status === 302 && r.headers.get('location').startsWith('https://topmate.io/abivarma/2478477'), r.headers.get('location'));
r = await get('/kit/', { method: 'HEAD' }); ok('HEAD tells the length', r.status === 200 && +r.headers.get('content-length') === Buffer.byteLength(t), r.headers.get('content-length')); const e = r.headers.get('etag'); ok('not changed: 304', (await get('/kit/', { headers: { 'if-none-match': e } })).status === 304);
for (const p of ['/kit/nothing', '/kit/a/x.webp', '/kit/paid/guide.pdf', '/kit/yours.html', '/kit/state', '/kit/%2e%2e/paid/guide.pdf', '/kit/a/../../paid/guide.pdf']) { const x = await get(p); ok('no such page: ' + p, x.status === 404 || (await x.text()).startsWith('OLD SITE'), x.status) }
ok('only reading', (await get('/kit/', { method: 'POST', body: 'x' })).status === 405); ok('/kittens belongs to the old site', (await (await get('/kittens')).text()).startsWith('OLD SITE'));
// the buyer
const L = mine('topmate-1'); r = await get(L); t = await r.text(); ok('a buyer sees his page', r.status === 200 && t.includes('Your kit is here') && r.headers.get('cache-control').includes('no-store') && r.headers.get('x-robots-tag').includes('noindex') && r.headers.get('referrer-policy') === 'no-referrer', r.status);
r = await get(L + 'guide.pdf'); ok('the guide, byte for byte', sha(await r.arrayBuffer()) === sha(readFileSync('/home/claude/kit/sale/The AI Failure Lab - Guide.pdf')) && r.headers.get('content-type') === 'application/pdf' && +r.headers.get('content-length') === 2925734, r.status);
r = await get(L + 'notebooks.zip'); ok('the notebooks, byte for byte', sha(await r.arrayBuffer()) === sha(readFileSync('/home/claude/kit/sale/AI-Failure-Lab.zip')) && r.headers.get('content-disposition').includes('attachment'), r.status);
ok('a link without its last sign is sent on', (await get(L.slice(0, -1))).headers.get('location') === L); ok('a guessed link gives nothing', (await get('/kit/yours/topmate-1.AAAAAAAAAAAAAAAAAAAA/')).status === 404 && (await get(L.replace('topmate-1', 'topmate-2') + 'guide.pdf')).status === 404); ok('an unknown file', (await get(L + 'secret.txt')).status === 404);
ok('the till is shut without keys', (await post('order', {}))[0] === 503 && (await post('claim', {}))[0] === 503 && (await post('hook', {}))[0] === 503);
// a new version of one file
const old = M; M = { version: 'v2', files: M.files.filter(f => !f.key.includes('fail-07-m')) }; await tick(); ok('a file that left the list is gone', (await get('/kit/' + old.files.find(f => f.key.includes('fail-07-m')).key.slice(5))).status === 404); M = old; await mf.dispose();

// our own till, with keys
mf = make(KEYS); await tick(); r = await post('order', {}); const O = r[1].order; ok('an order costs 399 rupees, and no secret leaves the house', r[1].amount === 39900 && sent.amount === 39900 && sent.notes.what === 'kit' && r[1].key === 'rzp_x' && !JSON.stringify(r).includes('shh'), r);
const sig = (o, p) => createHmac('sha256', 'shh').update(o + '|' + p).digest('hex'), claim = (o, p, s = sig(o, p)) => post('claim', { order: o, payment: p, signature: s });
r = await claim(O, 'pay_1'); ok('paid: the link comes at once', r[0] === 200 && r[1].link === mine(O), r); ok('and it opens the kit', (await get(r[1].link + 'guide.pdf')).status === 200); ok('paid twice asked: the same link', (await claim(O, 'pay_1'))[1].link === r[1].link);
ok('a false proof is refused', (await claim(O, 'pay_1', sig(O, 'pay_2')))[0] === 403 && (await claim(O, 'pay_1', ''))[0] === 403);
orders.order_BOARD1 = { id: 'order_BOARD1', amount: 14900, currency: 'INR', notes: { what: 'board' } }; orders.order_CHEAP1 = { id: 'order_CHEAP1', amount: 100, currency: 'INR', notes: { what: 'kit' } }; ok('a paid order for something else is not a kit', (await claim('order_BOARD1', 'pay_1'))[0] === 403); ok('one rupee is not a kit', (await claim('order_CHEAP1', 'pay_1'))[0] === 403); ok('an order nobody knows', (await claim('order_NOBODY', 'pay_1'))[0] === 403);
pay.pay_12345678 = { status: 'captured', order_id: O, email: 'A.b@x.in', contact: '+919876543210' }; pay.pay_87654321 = { status: 'failed', order_id: O, email: 'a.b@x.in', contact: '' };
const lost = (p, w) => post('lost', { payment: p, who: w }); ok('browser closed: mail or phone bring the link back', (await lost('pay_12345678', 'a.b@x.in'))[1].link === mine(O) && (await lost('pay_12345678', '98765 43210'))[1].link === mine(O)); ok('a stranger, a short number, an unpaid try: nothing', (await lost('pay_12345678', 'c@x.in'))[0] === 404 && (await lost('pay_12345678', '3210'))[0] === 404 && (await lost('pay_87654321', 'a.b@x.in'))[0] === 404 && (await lost('pay_12345678', ''))[0] === 404 && (await lost('x', 'a'))[0] === 404);
const hook = (ev, back, key = 'hook') => { const b = JSON.stringify({ event: ev, payload: { payment: { entity: { id: 'pay_1', order_id: O, amount: 39900, amount_refunded: back } } } }); return post('hook', b, { 'x-razorpay-signature': createHmac('sha256', key).update(b).digest('hex'), origin: '' }) };
ok('a false message about a refund changes nothing', (await hook('refund.processed', 39900, 'x'))[0] === 403 && (await get(mine(O))).status === 200); await hook('payment.captured', 0); await hook('refund.processed', 100); ok('part of the money back: the link stays', (await get(mine(O))).status === 200); await hook('refund.processed', 39900); ok('all money back: the link closes', (await get(mine(O))).status === 410 && (await get(mine(O) + 'guide.pdf')).status === 410); ok('and other buyers keep theirs', (await get(L)).status === 200);
ok('another website may not use the till', (await post('order', {}, { origin: 'https://evil.example' }))[0] === 403); ok('broken words, unknown doors, giant letters', (await post('claim', '{'))[0] === 400 && (await post('constructor', {}))[0] === 404 && (await post('claim', 'x'.repeat(70000)))[0] === 413); ok('reading the till', (await get('/kit/api/order')).status === 405);
await mf.dispose(); rmSync(T, { recursive: true }); console.log(bad ? bad + ' of ' + n + ' FAILED' : 'all ' + n + ' checks are fine'); process.exit(bad ? 1 : 0);
