/* Crystal Ball — service worker (issue #38): l'app si apre anche senza rete dopo una prima visita.
 *
 * - App (index.html, CSS, JS, testi dell'interfaccia, icone): salvata all'installazione. La pagina va prima in rete
 *   (con un'attesa massima, poi la copia salvata), così un deploy nuovo si vede subito; CSS e JS hanno ?v=<commit>.
 * - Dati (data/...): salvati man mano che l'app li chiede (sezioni aperte, voci lette), poi letti dalla copia.
 *   L'app chiede ogni file con ?v=<commit> (versioned in i18n.js); la copia è salvata senza ?v= nella cache dei
 *   dati, che porta l'impronta di tutti i file dei dati pubblicati: finché l'impronta non cambia la copia è
 *   identica al file sul server. Le richieste con &t= (Stato traduzioni) vanno sempre in rete, la copia solo
 *   senza rete.
 * - Una cache contiene solo file della sua versione: una richiesta con un ?v= diverso (pagina di un rilascio nuovo
 *   mentre è ancora attivo il service worker vecchio, o il contrario) va in rete e non si salva; la copia serve solo
 *   senza rete.
 * - I dati caricati prima che il service worker fosse attivo (prima visita) li salva su messaggio della pagina ('save').
 * - Caratteri di Google Fonts: copia salvata, aggiornata in sottofondo.
 *
 * scripts/build_site.py sostituisce le due versioni: il commit dell'app e un'impronta dei file dei dati pubblicati
 * (sezioni, overlay, indice e pezzi). Quando una cambia, il file cambia, il browser installa il nuovo service
 * worker e quello butta la cache vecchia di quel tipo: un deploy che tocca solo l'app butta tutta la cache
 * dell'app (mai file di due versioni insieme) ma non fa riscaricare dati rimasti identici byte per byte.
 * Senza build (copia locale) tutto va prima in rete.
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
const CORE = ['index.html', 'frontend/style.css' + V, 'frontend/i18n.js' + V, 'frontend/text-index.js' + V, 'frontend/tables.js' + V,
  'frontend/app.js' + V, 'frontend/i18n/it.json' + V, 'frontend/i18n/en.json' + V];
// Utili ma non indispensabili (in una copia locale senza build alcuni non ci sono)
const EXTRA = ['manifest.webmanifest' + V, 'frontend/icons/icon.svg' + V, 'frontend/icons/icon-192.png' + V, 'frontend/icons/icon-512.png' + V, 'data/sources.json' + V, 'data/class-names.json' + V, 'data/books-master.json' + V, 'data/index/manifest.json' + V];

const SCOPE = self.registration.scope;

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const app = await caches.open(APP_CACHE);
    await app.addAll(CORE.map((u) => new Request(u, { cache: 'reload' })));
    const data = await caches.open(DATA_CACHE);
    await Promise.all(EXTRA.map(async (u) => {
      const res = await fetch(new Request(u, { cache: 'reload' }));
      if (!res.ok) return;
      if (u.startsWith('data/')) await data.put(dataKey(u), res);
      else await app.put(u, res);
    }).map((p) => p.catch(() => {})));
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
      event.respondWith(url.searchParams.has('t') || DEV ? networkFirst(req, DATA_CACHE) : cacheFirst(req, DATA_CACHE));
    } else {
      event.respondWith(DEV ? networkFirst(req, APP_CACHE) : cacheFirst(req, APP_CACHE));
    }
  } else if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith(staleWhileRevalidate(req, FONT_CACHE));
  }
});

// La pagina manda gli indirizzi dei dati che ha già caricato: quelli non ancora salvati si salvano ora
self.addEventListener('message', (event) => {
  const msg = event.data;
  if (DEV || !msg || msg.type !== 'save' || !Array.isArray(msg.urls)) return;
  if (event.source) event.source.postMessage({ type: 'version', app: APP_VERSION });
  event.waitUntil(Promise.all(msg.urls.filter((u) => {
    const url = new URL(u, SCOPE);
    return url.href.startsWith(new URL('data/', SCOPE).href) && !url.searchParams.has('t');
  }).map(async (u) => {
    const key = dataKey(u);
    const cache = await caches.open(DATA_CACHE);
    if (await cache.match(key)) return;
    const res = await fetch(new Request(key + V, { cache: 'no-cache' }));
    if (res.ok) await cache.put(key, res);
  }).map((p) => p.catch(() => {}))));
});

// true: la richiesta viene da una pagina di un altro rilascio
function otherRelease(req) {
  const v = new URL(req.url).searchParams.get('v');
  return v !== null && v !== APP_VERSION;
}

// Pagine (index.html, catalogo.html): rete con un'attesa massima, poi la copia salvata.
// L'indirizzo del sito ("./") e index.html sono la stessa pagina.
async function page(req, path) {
  const cache = await caches.open(APP_CACHE);
  const key = new URL(path === '' ? 'index.html' : path, SCOPE).href;
  const network = fetch(req).then(async (res) => {
    if (res.ok) {
      // index.html di un rilascio nuovo: la salva il suo service worker, con i file che le servono
      const mine = DEV || !key.endsWith('/index.html') || (await res.clone().text()).includes(`CB_VERSION = '${APP_VERSION}'`);
      if (mine) await cache.put(key, res.clone());
    }
    return res;
  });
  const saved = await cache.match(key);
  if (!saved) return network;
  const timeout = new Promise((resolve) => setTimeout(() => resolve(saved), PAGE_TIMEOUT_MS));
  return Promise.race([network.catch(() => saved), timeout]);
}

// I dati si salvano senza ?v= e &t=: la cache dei dati ha già la sua versione (l'impronta dei file)
function dataKey(url) {
  return new URL(url, SCOPE).href.split('?')[0];
}

async function cacheFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const key = cacheName === DATA_CACHE ? dataKey(req.url) : req;
  if (otherRelease(req)) {
    try {
      return await fetch(new Request(req, { cache: 'no-cache' }));
    } catch (err) {
      const copy = await cache.match(key, { ignoreSearch: true });
      if (copy) return copy;
      throw err;
    }
  }
  const saved = await cache.match(key, { ignoreSearch: true });
  if (saved) return saved;
  // no-cache: il browser ricontrolla col server invece di dare una copia HTTP di un deploy precedente
  const res = await fetch(new Request(req, { cache: 'no-cache' }));
  if (res.ok) await cache.put(key, res.clone());
  return res;
}

async function networkFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const key = cacheName === DATA_CACHE ? dataKey(req.url) : req;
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
