/* WR-01: cache the fixed first-party prototype only, never video or user data. */
const root = new URL(self.registration.scope);
const prefix = 'worldradar-wr01:' + root.href + ':';
const version = prefix + '4';
const shell = new URL('index.html', root).href;
const assets = [
  'index.html', 'style.css', 'app.mjs', 'edition.mjs',
  'playlist.json', 'manifest.webmanifest', 'radar.svg'
].map(path => new URL(path, root).href);

self.addEventListener('install', event => {
  event.waitUntil(caches.open(version).then(cache =>
    cache.addAll(assets.map(url => new Request(url, {cache:'reload'})))
  ));
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(prefix) && key !== version) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const {request} = event;
  if (request.method !== 'GET') return;
  const u = new URL(request.url);
  const isHome = request.mode === 'navigate' && u.origin === root.origin &&
    (u.pathname === root.pathname || u.pathname === new URL(shell).pathname);
  if (!isHome && !assets.includes(u.href)) return;
  // Keep a release's page, modules and frozen edition together. A new
  // deployment must change the cache version; old tabs finish on the old one.
  event.respondWith((async () => {
    const cache = await caches.open(version);
    return await cache.match(isHome ? shell : u.href) || fetch(request);
  })());
});
