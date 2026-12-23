/* GNC – απλός service worker: πάντα φρέσκο περιεχόμενο από το δίκτυο, αποθηκευμένη αρχική σελίδα μόνο όταν δεν υπάρχει σύνδεση */
const C="gnc-v4";
self.addEventListener("install",e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(["/","/news.json"])).catch(()=>{}))});
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener("fetch",e=>{
  const r=e.request;if(r.method!=="GET"||new URL(r.url).origin!==location.origin)return;
  const fresh=r.mode==="navigate"||/\/(news|headlines)\.json/.test(r.url)||r.destination==="document";
  e.respondWith(fetch(fresh?r.url:r,fresh?{cache:"no-cache",credentials:"same-origin"}:undefined).then(res=>{if(res.ok&&(r.mode==="navigate"||r.url.includes("news.json"))){const k=r.mode==="navigate"?"/":"/news.json";const cp=res.clone();caches.open(C).then(c=>c.put(k,cp))}return res})
   .catch(()=>caches.match(r.mode==="navigate"?"/":r).then(m=>m||caches.match(r))));
});

/* ειδοποιήσεις */
self.addEventListener("push",e=>{let d={};try{d=e.data.json()}catch(x){d={title:"GNC",body:e.data?e.data.text():""}}
  e.waitUntil(self.registration.showNotification(d.title||"GNC",{body:d.body||"",icon:"/icon-192.png",badge:"/icon-192.png",tag:d.tag||"gnc",renotify:true,data:{url:d.url||"/"}}))});
self.addEventListener("notificationclick",e=>{e.notification.close();const u=(e.notification.data&&e.notification.data.url)||"/";
  e.waitUntil(clients.matchAll({type:"window",includeUncontrolled:true}).then(cs=>{for(const c of cs){if(c.url===u&&"focus" in c)return c.focus()}return clients.openWindow(u)}))});
