const CACHE_NAME = "tradbot-ui-v1";
const ASSETS = ["/", "/ui/styles.css", "/ui/app.js", "/ui/manifest.webmanifest", "/ui/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))),
    ),
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || !["/", "/ui/styles.css", "/ui/app.js", "/ui/manifest.webmanifest", "/ui/icon.svg"].includes(url.pathname)) {
    return;
  }
  event.respondWith(caches.match(event.request).then((cached) => cached || fetch(event.request)));
});
