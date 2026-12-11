// Keeps the last copy of the page and games, so it also opens without internet.
const CACHE = 'daily-chess-1';
const SHELL = ['./', 'pieces.js', 'manifest.webmanifest', 'icon-192.png'];
const FONTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(keys => Promise.all(keys.filter(k => k.startsWith('daily-chess-') && k !== CACHE).map(k => caches.delete(k))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url), own = url.origin === location.origin, font = FONTS.includes(url.hostname);
  if (e.request.method !== 'GET' || !(own || font)) return;
  const key = own ? url.origin + url.pathname : url.href;            // data.json?t=... is one entry
  const fresh = () => fetch(own ? url.href : e.request, own ? { cache: 'no-cache' } : undefined).then(r => {   // ask the server each time, so a new page shows at once
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then(c => c.put(key, copy)); }
    return r;
  });
  e.respondWith(font ? caches.match(key).then(r => r || fresh()) : fresh().catch(() => caches.match(key).then(r => r || Response.error())));
});
