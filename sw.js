var C="maktaba-v21",AC="maktaba-audio-v1";
var CDN=["https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js","https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js"];
function isAudioHost(u){return u.hostname==="cdn.mp3quran.net"||/\.workers\.dev$/.test(u.hostname)&&/^\/a\//.test(u.pathname)}
function isStatic(u){return u.hostname==="cdn.jsdelivr.net"&&/pdfjs-dist/.test(u.pathname)||u.hostname==="fonts.googleapis.com"||u.hostname==="fonts.gstatic.com"}
var SHELL=["./","manifest.webmanifest","icon-192.png","icon-512.png"],DATA=["data/d_qd.js","data/d_bio.js","data/d_proph.js","data/d_lessons.js","data/mq_cov.js"];
self.addEventListener("install",function(e){self.skipWaiting();e.waitUntil(caches.open(C).then(function(c){
 return c.addAll(SHELL).catch(function(){return c.add("./")}).then(function(){
  var p=DATA.map(function(u){return fetch(u).then(function(r){if(r.ok)return c.put(u,r)}).catch(function(){})});
  CDN.forEach(function(u){p.push(fetch(u,{mode:"cors"}).then(function(r){if(r.ok)return c.put(u,r)}).catch(function(){}))});
  return Promise.all(p)})}))});
self.addEventListener("activate",function(e){e.waitUntil(caches.keys().then(function(k){return Promise.all(k.filter(function(x){return x!==C&&x!==AC}).map(function(x){return caches.delete(x)}))}).then(function(){return self.clients.claim()}))});
function rr(m,req){var rg=req.headers.get("range");if(!rg)return m;
 return m.blob().then(function(b){var x=/bytes=(\d*)-(\d*)/.exec(rg);if(!x)return new Response(b,{status:200,headers:{"content-type":m.headers.get("content-type")||"audio/mpeg","content-length":b.size,"accept-ranges":"bytes"}});
  var s,en;if(x[1]===""){s=Math.max(0,b.size-(+x[2]));en=b.size-1}else{s=+x[1];en=x[2]===""?b.size-1:Math.min(+x[2],b.size-1)}
  if(s>=b.size)return new Response(null,{status:416,headers:{"content-range":"bytes */"+b.size}});
  return new Response(b.slice(s,en+1),{status:206,headers:{"content-type":m.headers.get("content-type")||"audio/mpeg","content-range":"bytes "+s+"-"+en+"/"+b.size,"content-length":en-s+1,"accept-ranges":"bytes"}})})}
self.addEventListener("fetch",function(e){var r=e.request;if(r.method!=="GET")return;var u=new URL(r.url);
 if(isAudioHost(u)){e.respondWith(caches.open(AC).then(function(c){return c.match(r.url)}).then(function(m){return m?rr(m,r):fetch(r)}));return}
 if(isStatic(u)){e.respondWith(caches.match(r.url).then(function(m){var f=fetch(r).then(function(res){if(res&&(res.ok||res.type==="opaque")){var cp=res.clone();caches.open(C).then(function(c){c.put(r.url,cp)})}return res});return m||f.catch(function(){return m})}));return}
 if(u.origin!==location.origin)return;
 if(/extra\.json$/.test(u.pathname)){e.respondWith(fetch(r).then(function(res){var cp=res.clone();if(res.ok)caches.open(C).then(function(c){c.put(r,cp)});return res}).catch(function(){return caches.match(r,{ignoreSearch:true})}));return}
 var nav=r.mode==="navigate";
 if(nav||/(^|\/)(index\.html|data\/[^\/]+\.js)$/.test(u.pathname)){e.respondWith(fetch(r,{cache:"no-store"}).then(function(res){if(res&&res.ok){var cp=res.clone();caches.open(C).then(function(c){c.put(nav?"./":r,cp)})}return res}).catch(function(){return caches.open(C).then(function(c){return c.match(nav?"./":r,{ignoreSearch:true})})}));return}
 e.respondWith(caches.open(C).then(function(c){return c.match(nav?"./":r,{ignoreSearch:true}).then(function(m){
  var net=fetch(r).then(function(res){if(res&&res.ok)c.put(nav?"./":r,res.clone());return res});
  if(m){e.waitUntil(net.catch(function(){}));return m}
  return net.catch(function(){return c.match("./")})})}))});
