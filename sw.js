/* GNC – απλός service worker: πάντα φρέσκο περιεχόμενο από το δίκτυο, αποθηκευμένη αρχική σελίδα μόνο όταν δεν υπάρχει σύνδεση */
const C="gnc-v3";
self.addEventListener("install",e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(["/","/news.json"])).catch(()=>{}))});
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener("fetch",e=>{
  const r=e.request;if(r.method!=="GET"||new URL(r.url).origin!==location.origin)return;
  const fresh=r.mode==="navigate"||/\/(news|headlines)\.json/.test(r.url)||r.destination==="document";
  e.respondWith(fetch(fresh?r.url:r,fresh?{cache:"no-cache",credentials:"same-origin"}:undefined).then(res=>{if(res.ok&&(r.mode==="navigate"||r.url.includes("news.json"))){const k=r.mode==="navigate"?"/":"/news.json";const cp=res.clone();caches.open(C).then(c=>c.put(k,cp))}return res})
   .catch(()=>caches.match(r.mode==="navigate"?"/":r).then(m=>m||caches.match(r))));
});
