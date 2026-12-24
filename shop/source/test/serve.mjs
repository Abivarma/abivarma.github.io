// node test/serve.mjs [port]  : the built pages for a look. /kit/ and /kit/yours/x/
import http from 'node:http';import fs from 'node:fs';const O='/home/claude/shop/out/shop/';
http.createServer((q,s)=>{const M=JSON.parse(fs.readFileSync(O+'manifest.json')).files,p=q.url.split('?')[0];const k=p==='/kit/'?'open/index.html':p.startsWith('/kit/yours/')?'yours.html':'open/'+p.slice(5);const f=M.find(x=>x.key===k);if(!f){s.writeHead(404);return s.end('no '+p)}s.writeHead(200,{'content-type':f.type});s.end(fs.readFileSync(O+f.src))}).listen(+process.argv[2]||8790);
