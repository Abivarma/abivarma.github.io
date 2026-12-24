// abivarma-shop: everything under abivarma.com/kit.
// The page and the buyers' files lie in KV. A timer brings them from GitHub (folder shop/). The paid files travel encrypted.
const SRC = 'https://raw.githubusercontent.com/Abivarma/abivarma.github.io/main/shop/';
const TOPMATE = 'https://topmate.io/abivarma/2478477';
const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const raw = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const same = (a, b) => { a = enc.encode(String(a)); b = enc.encode(String(b)); return a.byteLength === b.byteLength && crypto.subtle.timingSafeEqual(a, b) };
const hmac = async (key, text) => crypto.subtle.sign('HMAC', await crypto.subtle.importKey('raw', enc.encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']), enc.encode(text));

// ---------- a buyer's link: a name and 20 letters that only this server can work out
const sign = async (env, id) => btoa(String.fromCharCode(...new Uint8Array(await hmac(env.LINK_KEY, 'kit ' + id)).slice(0, 15))).replace(/\+/g, '-').replace(/\//g, '_');
const link = async (env, id) => `/kit/yours/${id}.${await sign(env, id)}/`;

const HEAD = { 'x-content-type-options': 'nosniff', 'strict-transport-security': 'max-age=15552000', 'content-security-policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; script-src 'self' https://static.cloudflareinsights.com; connect-src 'self' https://cloudflareinsights.com; frame-ancestors 'none'; base-uri 'none'" };
const text = (status, title, body) => new Response(`<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${title}</title><body style="margin:0;background:#12403d;color:#fff;font:500 1.15rem/1.55 system-ui,sans-serif"><main style="max-width:34rem;margin:12vh auto;padding:0 1.5rem"><h1 style="font-size:2rem;line-height:1.1">${title}</h1><p>${body}</p><p><a style="color:#ffd27a" href="/kit/">The AI Failure Lab</a></p></main>`, { status, headers: { ...HEAD, 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } });

async function file(env, ctx, key, req, headers) {
  const { value, metadata: m } = await env.SHOP.getWithMetadata(key, { type: 'stream', cacheTtl: 300 });
  if (!value) return null;
  const h = { ...HEAD, 'content-type': m.type, etag: `"${m.sha.slice(0, 16)}"`, ...headers };
  if (req.headers.get('if-none-match') === h.etag) { await value.cancel(); return new Response(null, { status: 304, headers: h }) }
  if (req.method === 'HEAD') { await value.cancel(); return new Response(null, { headers: { ...h, 'content-length': String(m.size) } }) }
  const f = new FixedLengthStream(m.size); ctx.waitUntil(value.pipeTo(f.writable).catch(() => {}));
  return new Response(f.readable, { headers: h });
}

// ---------- how many came, from where, and how many pressed the button. No address, no cookie, no name.
function count(env, what, u, req) {
  const from = (u.searchParams.get('from') || '').toLowerCase().replace(/[^a-z0-9-]/g, '').slice(0, 24);
  let host = ''; try { host = new URL(req.headers.get('referer')).hostname.replace(/^www\./, '').slice(0, 60) } catch { }
  const bot = /bot|crawl|spider|preview|facebookexternalhit|slurp|headless|curl|python|firecrawl/i.test(req.headers.get('user-agent') || 'bot') ? 'bot' : 'person';
  env.COUNT?.writeDataPoint({ indexes: ['kit'], blobs: [what, from || host || 'direct', String(req.cf?.country || ''), bot], doubles: [1] });
}

// ---------- the timer: bring what is new from GitHub, at most about 3 MB in one run
async function open(env, bytes) {                       // 2 bytes length, the wrapped key, 12 bytes, the file
  const n = bytes[0] * 256 + bytes[1], box = await crypto.subtle.importKey('pkcs8', raw(env.BOX_KEY), { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['decrypt']);
  const key = await crypto.subtle.importKey('raw', await crypto.subtle.decrypt('RSA-OAEP', box, bytes.subarray(2, 2 + n)), 'AES-GCM', false, ['decrypt']);
  return crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes.subarray(2 + n, 14 + n) }, key, bytes.subarray(14 + n));
}
async function sync(env) {
  const r = await fetch(SRC + 'manifest.json', { cf: { cacheTtlByStatus: { '200-299': 60, '300-599': 0 } } }); if (!r.ok) throw new Error('manifest ' + r.status);
  const m = await r.json(), s = await env.SHOP.get('state', 'json') || { have: {} };
  if (s.version === m.version) return 'nothing new';
  let room = 3.2e6, wait = 0, done = 0;
  for (const f of m.files) {
    if (s.have[f.key] === f.sha) continue;
    if (done && f.size > room || wait && f.last) { wait++; continue }      // the page itself comes last, when its pictures are here
    const g = await fetch(SRC + f.src); if (!g.ok) throw new Error(f.src + ' ' + g.status);
    let body = await g.arrayBuffer(); if (f.sealed) body = await open(env, new Uint8Array(body));
    else if (hex(await crypto.subtle.digest('SHA-256', body)) !== f.sha) throw new Error(f.src + ' is not the file of the list');
    if (body.byteLength !== f.size) throw new Error(f.src + ' has another size');
    await env.SHOP.put(f.key, body, { metadata: { type: f.type, size: f.size, sha: f.sha } });
    s.have[f.key] = f.sha; done++; room -= f.size;
  }
  if (!wait) { for (const k of Object.keys(s.have)) if (!m.files.some(f => f.key === k)) { await env.SHOP.delete(k); delete s.have[k] } s.version = m.version }
  await env.SHOP.put('state', JSON.stringify(s)); return `${done} new, ${wait} wait`;
}

// ---------- our own till (Razorpay). It is shut until the owner has entered his three keys.
const rzp = async (env, path, body) => { const r = await fetch('https://api.razorpay.com/v1/' + path, { method: body ? 'POST' : 'GET', signal: AbortSignal.timeout(15e3), headers: { authorization: 'Basic ' + btoa(env.RZP_ID + ':' + env.RZP_SECRET), 'content-type': 'application/json' }, body: body && JSON.stringify(body) }); if (!r.ok) { if (r.status === 404 || r.status === 400) return null; throw new Error('razorpay ' + r.status) } return r.json() };
const ours = async (env, order) => { const o = /^order_[A-Za-z0-9]{6,30}$/.test(order || '') && await rzp(env, 'orders/' + order); return !!o && o.notes?.what === 'kit' && o.currency === 'INR' && o.amount >= +env.PRICE * 100 };   // an order for something else, or for less, is not a kit
const API = {
  async order(b, env) { const o = await rzp(env, 'orders', { amount: +env.PRICE * 100, currency: 'INR', notes: { what: 'kit' } }); return [200, { order: o.id, amount: o.amount, key: env.RZP_ID }] },
  async claim(b, env) {
    if (!b.payment || !same(b.signature, hex(await hmac(env.RZP_SECRET, b.order + '|' + b.payment))) || !await ours(env, b.order)) return [403, { no: 'proof' }];
    return [200, { link: await link(env, b.order) }];
  },
  async lost(b, env) {                                   // the browser was closed too early: payment number and the mail or phone used there
    const n = s => String(s || '').toLowerCase().replace(/[^a-z0-9@.]/g, ''), who = n(b.who);
    const y = /^pay_[A-Za-z0-9]{8,30}$/.test(b.payment || '') && who && await rzp(env, 'payments/' + b.payment);
    const ok = y && y.status === 'captured' && (who === n(y.email) || (/^\d{10,}$/.test(who) && n(y.contact).endsWith(who.slice(-10)))) && await ours(env, y.order_id);
    return ok ? [200, { link: await link(env, y.order_id) }] : [404, { no: 'unknown' }];
  },
};
async function till(name, req, env) {
  const say = (s, b) => Response.json(b, { status: s, headers: { ...HEAD, 'cache-control': 'no-store' } });
  if (!env.RZP_ID || !env.RZP_SECRET) return say(503, { no: 'shut' });
  if (req.method !== 'POST') return say(405, { no: 'post' });
  if (+(req.headers.get('content-length') || 0) > 6e4) return say(413, { no: 'long' });
  const t = await req.text(); if (t.length > 6e4) return say(413, { no: 'long' });
  if (name === 'hook') {                                 // Razorpay itself tells us: money went back, so the link closes
    if (!env.RZP_HOOK || !same(req.headers.get('x-razorpay-signature') || '', hex(await hmac(env.RZP_HOOK, t)))) return say(403, { no: 'proof' });
    const e = JSON.parse(t), y = e.payload?.payment?.entity;
    if (e.event === 'refund.processed' && y?.order_id && y.amount_refunded >= y.amount) await env.SHOP.put('closed/' + y.order_id, new Date().toISOString());
    return say(200, { ok: 1 });
  }
  const from = req.headers.get('origin'); if (from && from !== 'https://abivarma.com') return say(403, { no: 'origin' });
  if (!Object.hasOwn(API, name)) return say(404, { no: 'path' });
  let b; try { b = JSON.parse(t || '{}') } catch { return say(400, { no: 'json' }) } if (!b || typeof b !== 'object') return say(400, { no: 'json' });
  try { return say(...await API[name](b, env)) } catch (e) { console.error(JSON.stringify({ at: 'till', name, error: e.message })); return say(502, { no: 'shop' }) }
}

export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url), p = u.pathname;
    if (p === '/kit') return new Response(null, { status: 301, headers: { location: '/kit/' + u.search } });
    if (!p.startsWith('/kit/')) return fetch(req);
    if (p.startsWith('/kit/api/')) return till(p.slice(9), req, env);
    if (req.method !== 'GET' && req.method !== 'HEAD') return new Response('GET only', { status: 405, headers: { allow: 'GET, HEAD' } });
    if (p === '/kit/buy' || p === '/kit/buy/') { count(env, 'buy', u, req); return new Response(null, { status: 302, headers: { ...HEAD, location: TOPMATE + '?utm_source=abivarma.com&utm_medium=kit', 'cache-control': 'no-store' } }) }

    if (p.startsWith('/kit/yours/')) {
      const [, id, sig, slash, what] = p.match(/^\/kit\/yours\/([A-Za-z0-9_-]{3,40})\.([A-Za-z0-9_-]{20})(\/?)([a-z.]{0,20})$/) || [];
      if (!id || !same(sig, await sign(env, id))) return text(404, 'This link is not complete', 'Open it again from the place where you bought the kit. If it still fails, write to me on Topmate.');
      if (!slash) return new Response(null, { status: 301, headers: { location: p + '/' } });
      if (await env.SHOP.get('closed/' + id)) return text(410, 'This link is closed', 'The payment for it went back.');
      const H = { 'cache-control': 'private, no-store', 'x-robots-tag': 'noindex, nofollow', 'referrer-policy': 'no-referrer' };
      const f = what === '' ? await file(env, ctx, 'yours.html', req, H)
        : what === 'guide.pdf' ? await file(env, ctx, 'paid/guide.pdf', req, { ...H, 'content-disposition': 'inline; filename="The AI Failure Lab - Guide.pdf"' })
          : what === 'notebooks.zip' ? await file(env, ctx, 'paid/notebooks.zip', req, { ...H, 'content-disposition': 'attachment; filename="AI-Failure-Lab.zip"' }) : null;
      if (f && f.status === 200 && req.method === 'GET') count(env, 'yours ' + (what || 'page'), u, req);
      return f || text(404, 'This file is not here', 'Go back one page and try again. If it still fails, write to me on Topmate.');
    }

    const name = p.slice(5) || 'index.html';
    if (!/^[a-z0-9][a-z0-9./-]*$/.test(name) || name.includes('..')) return text(404, 'This page does not exist', 'Perhaps the address has a typing mistake.');
    const page = name === 'index.html', f = await file(env, ctx, 'open/' + name, req, { 'cache-control': page ? 'public, max-age=300' : 'public, max-age=31536000, immutable', 'referrer-policy': 'strict-origin-when-cross-origin' });
    if (page && f && req.method === 'GET') count(env, 'view', u, req);
    return f || text(404, 'This page does not exist', 'Perhaps the address has a typing mistake.');
  },
  async scheduled(event, env) { const r = await sync(env); if (r !== 'nothing new') console.log(JSON.stringify({ at: 'sync', result: r })) },
};
