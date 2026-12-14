const cache='parcel-demo-v8'
const shell=['./index.html','./chaylueklab-express.png','./style.css','./app.js','./print.js','./partners.js','./print.css','./carrier-label.js','./journal.js','./journal-store.js','./journal.css','./journal.html','./bills.js','./model.js','./icon.svg','./manifest.webmanifest','./192.png','./512.png','./thai.woff2','./latin.woff2']
self.addEventListener('install',event=>event.waitUntil(caches.open(cache).then(c=>c.addAll(shell))))
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('parcel-demo-') && k!==cache).map(k=>caches.delete(k))))))
self.addEventListener('fetch',event=>{
  const url=new URL(event.request.url)
  if(event.request.method!=='GET' || url.origin!==location.origin) return
  const page=url.pathname===new URL('./',location).pathname
  if(!page && !shell.some(p=>new URL(p,location).pathname===url.pathname)) return
  event.respondWith(fetch(event.request).catch(()=>caches.match(page?'./index.html':event.request,{ignoreSearch:true})))
})
