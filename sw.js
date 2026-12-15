/* ZAZA service worker: الصور بتتخزن (بحد أقصى) وبتتحدّث في الخلفية، والصفحات والبيانات من الشبكة الأول، ولو أوفلاين بتفتح صفحة offline.html. */
const V='zaza-v6',SHELL=['./','index.html','offline.html','assets/assistant.js','assets/logo.webp','assets/logo-mark.webp','data/kb.js'],MAXI=220;
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!=V).map(x=>caches.delete(x)))).then(()=>clients.claim()))});
const trim=async c=>{const k=await c.keys();for(let i=0;i<k.length-MAXI;i++)await c.delete(k[i])};
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);
if(r.method!='GET'||u.origin!=location.origin||/admin\.html|live\.json/.test(u.pathname))return;
if(/\.(webp|png|jpg|jpeg|svg|woff2?)$/.test(u.pathname)){e.respondWith(caches.open(V).then(async c=>{const m=await c.match(r),f=fetch(r).then(n=>{if(n.ok)c.put(r,n.clone()).then(()=>trim(c));return n}).catch(()=>m);return m||f}));return}
e.respondWith(fetch(r).then(n=>{if(n.ok){const cp=n.clone();caches.open(V).then(c=>c.put(r,cp))}return n}).catch(async()=>(await caches.match(r))||(r.mode=='navigate'?caches.match('offline.html'):Response.error())))});
