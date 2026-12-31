// Keeps the page itself on the phone, so a saved plan, its opened lessons and review cards work with no connection.
// AI calls (/api/) always go to the network and are never cached here.
const CACHE = "sp27-v1";
const SHELL = ["/", "/static/app.js", "/static/style.css", "/static/logo.svg", "/static/sample-notes.txt"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(
  caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
const keep = (req, res) => { if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); } return res; };
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/")) return;
  const font = /^fonts\.(googleapis|gstatic)\.com$/.test(url.hostname);
  if (font) e.respondWith(caches.match(e.request).then((hit) => hit || fetch(e.request).then((r) => keep(e.request, r))));
  else if (url.origin === location.origin) e.respondWith(fetch(e.request).then((r) => keep(e.request, r)).catch(() => caches.match(e.request)));
});
