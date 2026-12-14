// Offline (the device's netcheck.py, for the website): pages, scripts,
// pictures and the KG data are kept as they load, and served from here when
// there is no internet -- so tracing, the workbook and A to Z order still
// open. Network first, so a deploy is seen at once while online. Never /api/.
const CACHE = "liza-offline-v1";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// The page sends what it loaded before this worker was in charge.
self.addEventListener("message", (event) => {
  const urls = (event.data && event.data.cache || []).filter(keep);
  event.waitUntil(caches.open(CACHE).then((cache) =>
    Promise.all(urls.map((url) => cache.add(url).catch(() => {})))));
});

function keep(url) {
  const u = new URL(url, self.location.href);
  return u.origin === self.location.origin && !u.pathname.includes("/api/") && !u.pathname.endsWith(".mp4");
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || !keep(request.url)) return;
  event.respondWith(fetch(request).then((response) => {
    if (response.ok) {
      const copy = response.clone();
      caches.open(CACHE).then((cache) => cache.put(request, copy));
    }
    return response;
  }).catch(() => caches.match(request, { ignoreSearch: true })
    .then((hit) => hit || (request.mode === "navigate" ? caches.match("index.html") : Response.error()))));
});
