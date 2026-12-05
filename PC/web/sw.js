// KLIMAT offline shell. Remote requests never use simulated offline data.
const CACHE="klimat-v69-pc-lan-ble";
const ASSETS=["index.html", "model.js?v=75", "app.js?v=68", "manifest.webmanifest", "icon180.png", "icon192.png", "icon512.png"];
const base=new URL(self.registration.scope);
const absolute=path=>new URL(path,base).href;
self.addEventListener('install',event=>event.waitUntil((async()=>{
  const c=await caches.open(CACHE);
  for(const path of ASSETS){const req=new Request(absolute(path),{cache:'reload'});const res=await fetch(req);if(!res.ok||res.redirected)throw Error('Offline asset redirects: '+path);await c.put(req,res);}
  await self.skipWaiting();
})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  await self.clients.claim();
  // Keep older caches until the new shell is fully installed.
  for(const name of await caches.keys())if((name.startsWith('klimat-v4')||name.startsWith('klimat-v6'))&&name!==CACHE)await caches.delete(name);
})()));
self.addEventListener('message',event=>{if(event.data==='KLIMAT_OFFLINE_VERSION'&&event.ports[0])event.ports[0].postMessage(CACHE)});
self.addEventListener('fetch',event=>{
  const r=event.request,u=new URL(r.url);
  if(r.method!=='GET'||u.origin!==base.origin||!u.pathname.startsWith(base.pathname))return;
  const path=u.pathname.slice(base.pathname.length);
  if(u.searchParams.get('remote')==='1'||path.startsWith('api/')||path.startsWith('admin'))return;
  if(r.mode==='navigate'&&(path===''||path==='index.html'||path==='original.html')){
    // Cache-first: no network request required, even with a query string.
    const target=path==='original.html'?'original.html':'index.html';
    event.respondWith((async()=>{const c=await caches.open(CACHE);return ((await c.match(absolute(target)))?.redirected?null:await c.match(absolute(target)))||fetch(r)})());return;
  }
  if(ASSETS.includes(path+u.search))event.respondWith((async()=>{const c=await caches.open(CACHE);return (await c.match(absolute(path+u.search)))||fetch(r)})());
});
