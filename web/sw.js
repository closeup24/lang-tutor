"use strict";
/* Установка на телефон и открытие без сети: страница — сперва из сети, тяжёлое из vendor/ — из запаса. Ответы сервера (api/) не храним: там личное. */
const NAME = "tutor-1";
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(NAME).then(c => c.addAll(["./", "style.css", "core.js", "models.js", "talk.js", "words.js", "progress.js", "inside.js", "me.js", "icon.svg"]))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(z => Promise.all(z.filter(k => k !== NAME).map(k => caches.delete(k)))).then(() => clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url); if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.includes("/api/")) return;
  const keep = r => { if (r.ok) { const copy = r.clone(); caches.open(NAME).then(c => c.put(e.request, copy)); } return r; };
  e.respondWith(u.pathname.includes("/vendor/") ? caches.match(e.request).then(r => r || fetch(e.request).then(keep)) : fetch(e.request).then(keep).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
