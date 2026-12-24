#!/usr/bin/env python3
"""The draft he sees in chat: draft/index.html with three views (the page, the buyer's page, the new part of the home page)."""
import json,re,shutil,os,glob,cv2
R='/home/claude/shop/';M={f['key']:f for f in json.load(open(R+'out/shop/manifest.json'))['files']};rd=lambda k:open(R+'out/shop/'+M[k]['src'],encoding='utf8').read()
for f in glob.glob(R+'draft/a/*'):os.remove(f)
i,y=rd('open/index.html'),rd('yours.html');css=re.search(r'<style>(.*?)</style>',i,re.S)[1];extra=re.search(r'<style>(.*?)</style>',y,re.S)[1][len(css):]
body=lambda t:re.search(r'<body>(.*)</body>',t,re.S)[1]
fix=lambda t:t.replace('href="/kit/buy"','href="https://topmate.io/abivarma/2478477" target="_blank" rel="noopener"').replace('href="/"','href="https://abivarma.com/" target="_blank" rel="noopener"').replace('href="https://','target="_blank" rel="noopener" href="https://').replace('target="_blank" rel="noopener" target="_blank" rel="noopener"','target="_blank" rel="noopener"')
b2=re.sub(r'href="(guide\.pdf|notebooks\.zip)"( download="[^"]*")?','href="#buyer"',body(y))
h=f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The kit page for abivarma.com (draft)</title>
<style>{css}{extra}
.bar{{position:sticky;top:0;z-index:9;background:#16191d;color:#fff;font-size:1rem;line-height:1.35;padding:.75rem 1.5rem;display:flex;flex-wrap:wrap;gap:.6rem 1.2rem;align-items:center}}.bar button{{font:600 1rem Archivo,sans-serif;border:1px solid #fff;background:none;color:#fff;border-radius:30px;padding:.45rem 1rem;cursor:pointer}}.bar button[aria-pressed=true]{{background:#fff;color:#16191d}}.bar button:focus-visible{{outline:3px solid #ffd27a;outline-offset:2px}}.home{{padding:2.4rem 1.5rem;max-width:1180px;margin:0 auto}}.home img{{border:1px solid var(--line);border-radius:10px}}.home p{{max-width:44rem}}</style></head><body>
<div class="bar"><span>Draft, not online yet.</span><button data-v="page" aria-pressed="true">The kit page</button><button data-v="buyer" aria-pressed="false">What a buyer gets</button><button data-v="home" aria-pressed="false">New on your home page</button></div>
<div data-w="page">{fix(body(i))}</div><div data-w="buyer" hidden>{fix(b2)}</div><div data-w="home" hidden><div class="home"><h2>New on your home page</h2><p>This part comes under your films. "Kit" is also new in the menu at the top.</p><picture><source media="(max-width:640px)" srcset="a/home-m.webp"><img src="a/home.webp" alt="The new part: the cover of the kit, one sentence, and two buttons: See what is inside, and Buy it for 399 rupees"></picture></div></div>
<script>const B=[...document.querySelectorAll('.bar button')],W=[...document.querySelectorAll('[data-w]')];const go=v=>{{B.forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===v));W.forEach(w=>w.hidden=w.dataset.w!==v);scrollTo(0,0)}};B.forEach(b=>b.onclick=()=>go(b.dataset.v));document.addEventListener('click',e=>{{const a=e.target.closest('a[href="#buyer"]');if(a)e.preventDefault()}})</script></body></html>'''
for u in set(re.findall(r'/kit/a/([^"\')\s]+)',h)):
    shutil.copy(R+'out/shop/'+M['open/a/'+u]['src'],R+'draft/a/'+u)
h=h.replace('/kit/a/','a/');open(R+'draft/index.html','w',encoding='utf8').write(h)
for n,o in(('d','home'),('m','home-m')):cv2.imwrite(f'{R}draft/a/{o}.webp',cv2.imread(f'/tmp/part_{n}.png'),[cv2.IMWRITE_WEBP_QUALITY,90])
print(len(h),sorted(os.listdir(R+'draft/a')),sum(os.path.getsize(f) for f in glob.glob(R+'draft/**/*.*',recursive=True))//1024,'KB')
