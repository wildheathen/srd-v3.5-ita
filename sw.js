/* Crystal Ball — service worker (issue #38): l'app si apre anche senza rete dopo una prima visita.
 *
 * - App (index.html, CSS, JS, testi dell'interfaccia, icone): salvata all'installazione. La pagina va prima in rete
 *   (con un'attesa massima, poi la copia salvata), così un deploy nuovo si vede subito; CSS e JS hanno ?v=<commit>.
 * - Dati (data/...): salvati man mano che l'app li chiede (sezioni aperte, voci lette), poi letti dalla copia.
 *   Le richieste con ?v= (Stato traduzioni) vanno sempre in rete e usano la copia solo senza rete.
 * - Caratteri di Google Fonts: copia salvata, aggiornata in sottofondo.
 *
 * scripts/build_site.py sostituisce le due versioni: il commit dell'app e un'impronta dei dati. Quando una cambia,
 * il file cambia, il browser installa il nuovo service worker e quello butta la cache vecchia di quel tipo: un
 * deploy che tocca solo l'app non fa riscaricare i dati. Senza build (copia locale) tutto va prima in rete.
 */
const APP_VERSION = '__APP_VERSION__';
const DATA_VERSION = '__DATA_VERSION__';
const DEV = APP_VERSION.startsWith('__');
const APP_CACHE = `cb-app-${APP_VERSION}`;
const DATA_CACHE = `cb-data-${DATA_VERSION}`;
const FONT_CACHE = 'cb-fonts-1';
const PAGE_TIMEOUT_MS = 4000;

const V = DEV ? '' : `?v=${APP_VERSION}`;
// Senza questi l'app non parte: se uno manca l'installazione fallisce e resta il service worker di prima
const CORE = ['index.html', 'frontend/style.css' + V, 'frontend/i18n.js' + V, 'frontend/app.js' + V, 'frontend/i18n/it.json', 'frontend/i18n/en.json'];
// Utili ma non indispensabili (in una copia locale senza build alcuni non ci sono)
const EXTRA = ['manifest.webmanifest', 'frontend/icons/icon.svg', 'frontend/icons/icon-192.png', 'frontend/icons/icon-512.png', 'data/sources.json', 'data/index/manifest.json'];

const SCOPE = self.registration.scope;

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const app = await caches.open(APP_CACHE);
    await app.addAll(CORE.map((u) => new Request(u, { cache: 'reload' })));
    const data = await caches.open(DATA_CACHE);
    await Promise.all(EXTRA.map((u) => (u.startsWith('data/') ? data : app)
      .add(new Request(u, { cache: 'reload' })).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = new Set([APP_CACHE, DATA_CACHE, FONT_CACHE]);
    for (const name of await caches.keys()) {
      if (name.startsWith('cb-') && !keep.has(name)) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === self.location.origin) {
    if (!req.url.startsWith(SCOPE)) return;
    const path = url.pathname.slice(new URL(SCOPE).pathname.length);
    if (req.mode === 'navigate') {
      event.respondWith(page(req, path));
    } else if (path.startsWith('data/')) {
      event.respondWith(url.search || DEV ? networkFirst(req, DATA_CACHE, true) : cacheFirst(req, DATA_CACHE));
    } else {
      event.respondWith(DEV ? networkFirst(req, APP_CACHE) : cacheFirst(req, APP_CACHE));
    }
  } else if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith(staleWhileRevalidate(req, FONT_CACHE));
  }
});

// Pagine (index.html, catalogo.html): rete con un'attesa massima, poi la copia salvata.
// L'indirizzo del sito ("./") e index.html sono la stessa pagina.
async function page(req, path) {
  const cache = await caches.open(APP_CACHE);
  const key = new URL(path === '' ? 'index.html' : path, SCOPE).href;
  const network = fetch(req).then((res) => {
    if (res.ok) cache.put(key, res.clone());
    return res;
  });
  const saved = await cache.match(key);
  if (!saved) return network;
  const timeout = new Promise((resolve) => setTimeout(() => resolve(saved), PAGE_TIMEOUT_MS));
  return Promise.race([network.catch(() => saved), timeout]);
}

async function cacheFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const saved = await cache.match(req, { ignoreSearch: cacheName === APP_CACHE });
  if (saved) return saved;
  // no-cache: il browser ricontrolla col server invece di dare una copia HTTP di un deploy precedente
  const res = await fetch(new Request(req, { cache: 'no-cache' }));
  if (res.ok) await cache.put(req, res.clone());
  return res;
}

// stripSearch: salva e cerca senza ?v=..., così le richieste con l'ora non riempiono la cache
async function networkFirst(req, cacheName, stripSearch = false) {
  const cache = await caches.open(cacheName);
  const key = stripSearch ? req.url.split('?')[0] : req;
  try {
    const res = await fetch(req);
    if (res.ok) await cache.put(key, res.clone());
    return res;
  } catch (err) {
    const saved = await cache.match(key, { ignoreSearch: true });
    if (saved) return saved;
    throw err;
  }
}

async function staleWhileRevalidate(req, cacheName) {
  const cache = await caches.open(cacheName);
  const saved = await cache.match(req);
  const network = fetch(req).then((res) => {
    if (res.ok || res.type === 'opaque') cache.put(req, res.clone());
    return res;
  });
  if (saved) {
    network.catch(() => {});
    return saved;
  }
  return network;
}
