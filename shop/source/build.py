#!/usr/bin/env python3
"""abivarma.com/kit.   python3 build.py [folder of the repository]   ->  <repo>/shop/: manifest.json and f/ (every file carries its hash in its name).
The Worker abivarma-shop looks every 5 minutes and brings what is new into its store. Paid files are locked with the public key box.pub; only the Worker can open them."""
import os,sys,re,json,hashlib,shutil,struct,base64
import cv2
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
R=os.path.dirname(os.path.abspath(__file__));REPO=sys.argv[1] if len(sys.argv)>1 else R+'/out';O=REPO+'/shop/';IMG='/home/claude/site/img/';KIT='/home/claude/kit/sale/'
TYPE={'html':'text/html; charset=utf-8','webp':'image/webp','jpg':'image/jpeg','svg':'image/svg+xml','woff2':'font/woff2','pdf':'application/pdf','zip':'application/zip'}
os.makedirs(O+'f',exist_ok=True);files=[];used={'manifest.json'}
sha=lambda b:hashlib.sha256(b).hexdigest()
def add(key,data,sealed=False,last=False):
    h=sha(data);ext=key.rsplit('.',1)[1];src=f'f/{h[:16]}.{"bin" if sealed else ext}'
    if not os.path.exists(O+src):
        if sealed:
            pub=serialization.load_pem_public_key(open(R+'/box.pub','rb').read());k,iv=AESGCM.generate_key(256),os.urandom(12)
            w=pub.encrypt(k,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None));data2=struct.pack('>H',len(w))+w+iv+AESGCM(k).encrypt(iv,data,None)
        open(O+src,'wb').write(data2 if sealed else data)
    used.add(src);files.append({k:v for k,v in dict(key=key,src=src,type=TYPE[ext],size=len(data),sha=h,sealed=sealed or None,last=last or None).items() if v is not None})
names={}
def asset(name,data):   # a public file: /kit/a/<name>.<hash>.<ext>, kept by browsers for a year
    b,e=name.rsplit('.',1);n=f'a/{b}.{sha(data)[:10]}.{e}';names[name]='/kit/'+n;add('open/'+n,data)
rd=lambda p:open(p,'rb').read()
for n in('kit-cover','lab-board','lab-plan','fail-07','fail-07-m','fail-09','fail-09-m','fail-10','fail-10-m'):
    ok,b=cv2.imencode('.webp',cv2.imread(IMG+n+'.jpg'),[cv2.IMWRITE_WEBP_QUALITY,86]);asset(n+'.webp',b.tobytes())
c=cv2.imread(IMG+'kit-cover.jpg');h,w=c.shape[:2];t=round(w*630/1200);y=(h-t)//2;ok,b=cv2.imencode('.jpg',cv2.resize(c[y:y+t],(1200,630),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,88]);asset('og.jpg',b.tobytes())
asset('icon.svg',rd('/home/claude/site/icon.svg'));asset('archivo.woff2',rd('/home/claude/site/fonts/archivo.woff2'))
paid={'guide.pdf':rd(KIT+'The AI Failure Lab - Guide.pdf'),'notebooks.zip':rd(KIT+'AI-Failure-Lab.zip')}
nice=lambda n:f'{n/1048576:.1f} MB' if n>1e6 else f'{round(n/1024)} KB'
def fill(t):
    t=t.replace('{{css}}',open(R+'/page/style.css').read().strip())
    t=re.sub(r'\{\{size:([^}]+)\}\}',lambda m:nice(len(paid[m[1]])),t);t=re.sub(r'\{\{([^}]+)\}\}',lambda m:names[m[1]],t);assert '{{' not in t;return t.encode()
if os.path.exists(R+'/box.pub'):
    for k,v in paid.items():add('paid/'+k,v,sealed=True)
else:print('no box.pub yet: the paid files are left out')
add('yours.html',fill(open(R+'/page/yours.html').read()),last=True);add('open/index.html',fill(open(R+'/page/index.html').read()),last=True)
m={'version':sha(json.dumps([(f['key'],f['sha']) for f in files]).encode())[:16],'files':files};json.dump(m,open(O+'manifest.json','w'),indent=1)
for f in os.listdir(O+'f'):
    if 'f/'+f not in used:os.remove(O+'f/'+f)
print('version',m['version'],'|',len(files),'files |',sum(f['size'] for f in files)//1024,'KB');[print(f"{f['size']:>9} {f['key']}{' (locked)' if f.get('sealed') else ''}") for f in files]
