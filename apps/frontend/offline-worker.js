/* global VERSION, FILES */
// Only immutable build files and the app shell. Never store API responses.
const cacheName = 'gauvikas-shell-' + VERSION
self.addEventListener('install', event => event.waitUntil(
  caches.open(cacheName).then(cache => cache.addAll(FILES))
))
self.addEventListener('activate', event => event.waitUntil((async () => {
  for (const key of await caches.keys()) {
    if (key.startsWith('gauvikas-shell-') && key !== cacheName) await caches.delete(key)
  }
  await self.clients.claim()
})()))
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'GET' || url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return
  const path = event.request.mode === 'navigate' ? '/index.html' : url.pathname
  if (FILES.includes(path)) event.respondWith(caches.open(cacheName).then(async cache =>
    (await cache.match(path)) || fetch(event.request)))
})
