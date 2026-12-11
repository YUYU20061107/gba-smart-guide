// PWA service worker：缓存应用壳，离线可看已生成行程（localStorage 恢复）
const CACHE = "gz-travel-v1";
const SHELL = ["/", "/static/style.css", "/static/app.js", "/static/manifest.webmanifest"];
self.addEventListener("install", e => e.waitUntil(
  caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener("fetch", e => {
  if (e.request.url.includes("/api/")) return; // API 走网络
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
});
