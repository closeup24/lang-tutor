"use strict";
/* Без сети показываем оболочку. После выпуска новой версии берём свежие файлы с сервера, а не из HTTP-кэша. */
const NAME = "tutor-3";
const ASSETS = [
  "./", "style.css", "drill.css", "pages.css", "core.js", "art.js", "models.js", "talk.js", "mouth.js", "drill.js",
  "words.js", "progress.js", "more.js", "inside.js", "me.js", "manifest.webmanifest",
  "icon.svg", "icon-192.png", "icon-512.png", "icon-mask.png",
  "vendor/golos-text-latin.woff2", "vendor/golos-text-latin-ext.woff2", "vendor/golos-text-cyrillic.woff2"
];

self.addEventListener("install", e => e.waitUntil((async () => {
  const c = await caches.open(NAME);
  await Promise.all(ASSETS.map(a => fetch(a, { cache: "reload" }).then(r => r.ok && c.put(a, r)).catch(() => {})));
  await self.skipWaiting();
})()));

self.addEventListener("activate", e => e.waitUntil(
  caches.keys()
    .then(keys => Promise.all(keys.filter(k => /^tutor-\d+$/.test(k) && k !== NAME).map(k => caches.delete(k))))
    .then(() => clients.claim())
));

self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.includes("/api/")) return;
  e.respondWith((async () => {
    const cache = await caches.open(NAME);
    if (u.pathname.includes("/vendor/")) {
      const hit = await cache.match(e.request);
      if (hit) return hit;
    }
    let r;
    try {
      r = u.pathname.includes("/vendor/")
        ? await fetch(e.request)
        : await fetch(e.request.url, { cache: "no-cache", credentials: "same-origin" });
    } catch (err) {
      const hit = await cache.match(e.request, { ignoreSearch: true })
        || (e.request.mode === "navigate" && await cache.match("./"));
      if (hit) return hit;
      throw err;
    }
    if (r.ok && r.status !== 206) e.waitUntil(cache.put(e.request, r.clone()).catch(() => {}));
    return r;
  })());
});
