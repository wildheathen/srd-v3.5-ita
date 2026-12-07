/* Crystal Ball — i18n module */

const I18N_LANG_KEY = 'crystalball_lang';
const DEFAULT_LANG = 'it';
const SUPPORTED_LANGS = ['it', 'en'];

let currentLang = DEFAULT_LANG;
let uiStrings = {};
let fallbackStrings = {};   // en.json: shown when the current language lacks a key
let dataOverlayCache = {};
const warnedKeys = new Set();

// Version of the app: the commit, written into index.html by scripts/build_site.py ('dev' in a local copy).
// Every request for a file of the app or of the data carries it: GitHub Pages lets the browser keep a copy
// for 10 minutes, and a new app.js with an old it.json showed raw keys on the buttons.
const CB_APP_VERSION = (typeof window !== 'undefined' && window.CB_VERSION) || 'dev';

// fresh: also the time, for files that must always come from the network (translation status)
function versioned(url, { fresh = false } = {}) {
  return `${url}${url.includes('?') ? '&' : '?'}v=${encodeURIComponent(CB_APP_VERSION)}${fresh ? `&t=${Date.now()}` : ''}`;
}

function getSavedLang() {
  try {
    const saved = localStorage.getItem(I18N_LANG_KEY);
    if (saved && SUPPORTED_LANGS.includes(saved)) return saved;
  } catch {}
  return DEFAULT_LANG;
}

function getCurrentLang() { return currentLang; }

async function loadI18n(lang) {
  lang = lang || getSavedLang();
  currentLang = lang;
  try {
    localStorage.setItem(I18N_LANG_KEY, lang);
  } catch {}
  const get = (l) => fetch(versioned(`frontend/i18n/${l}.json`))
    .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
    .catch((err) => { console.warn(`i18n: failed to load ${l}.json`, err); return null; });
  const [strings, english] = await Promise.all([get(lang), lang === 'en' ? null : get('en')]);
  if (strings) uiStrings = strings;
  fallbackStrings = english || (lang === 'en' ? uiStrings : fallbackStrings);
}

// "filters.toggle" -> "Toggle": a key never reaches the user as it is
function readableKey(key) {
  const last = String(key).split('.').pop().replace(/[_-]+/g, ' ').trim();
  return last.charAt(0).toUpperCase() + last.slice(1);
}

// true when the key has a text (for labels that have another value to show without one)
function hasText(key) {
  return typeof uiStrings[key] === 'string' || typeof fallbackStrings[key] === 'string';
}

// Missing key: the English text, else a readable label; a warning in the console, once per key.
// Counts: with { count } (or { n }, { free }) equal to 1 the singular "<key>_one" is used when it exists
// ("1 risultato", "2 risultati").
function t(key, replacements) {
  if (replacements) {
    const n = replacements.count ?? replacements.n ?? replacements.free;
    if (Number(n) === 1 && hasText(key + '_one')) key += '_one';
  }
  let str = uiStrings[key];
  if (typeof str !== 'string') {
    str = fallbackStrings[key];
    if (!warnedKeys.has(key)) {
      warnedKeys.add(key);
      console.warn(`i18n: "${key}" missing in ${currentLang}.json${typeof str === 'string' ? '' : ' and en.json'}`);
    }
    if (typeof str !== 'string') str = readableKey(key);
  }
  if (replacements) {
    for (const [k, v] of Object.entries(replacements)) {
      str = str.replace('${' + k + '}', v);
    }
  }
  return str;
}

// Overlay file as a map by slug; null when the file is not there. Rejects without network.
async function fetchOverlayMap(path) {
  const res = await fetch(versioned(path));
  if (!res.ok) return null;
  const overlay = await res.json();
  // Index by slug for fast lookup
  const map = {};
  overlay.forEach((item) => { if (item.slug) map[item.slug] = item; });
  return map;
}

// folder: 'i18n' (whole overlay), 'index' (list fields only) or 'detail' (category = '<section>/<piece>'), see
// scripts/build_index.py. The promise is kept, so calls made while the file is still arriving share one request.
// In Italian the machine translation (it-machine, same folders) fills what the real translation lacks.
function loadDataOverlay(category, folder = 'i18n') {
  if (currentLang === 'en') return Promise.resolve(null); // English is the base data language
  const lang = currentLang;
  const cacheKey = `${folder}/${lang}/${category}`;
  if (dataOverlayCache[cacheKey] !== undefined) return dataOverlayCache[cacheKey];
  let failed = false;
  const get = (l) => fetchOverlayMap(`data/${folder}/${l}/${category}.json`).catch(() => { failed = true; return null; });
  const promise = Promise.all([get(lang), lang === 'it' ? get('it-machine') : null])
    .then(([official, machine]) => {
      // no network: try again next time instead of remembering "no translation"
      if (failed && dataOverlayCache[cacheKey] === promise) delete dataOverlayCache[cacheKey];
      return mergeMachineOverlay(official, machine);
    });
  dataOverlayCache[cacheKey] = promise;
  return promise;
}

// Machine translation (#32, tappa 7): data/i18n/it-machine/ only fills what the real translation lacks.
// scripts/mt_apply.py already leaves out the fields with an official text; here an entry whose overlay is
// in Italian still wins field by field. The fields taken are listed in _machine_fields (label in the detail).
const MACHINE_META = new Set(['slug', 'text_origin', 'translated_from', 'translation_model', 'translation_date',
  'reviewed', 'review_flags']);

function mergeMachineOverlay(official, machine) {
  if (!machine) return official;
  const map = { ...(official || {}) };
  for (const [slug, m] of Object.entries(machine)) {
    const base = map[slug] || { slug };
    const merged = { ...base };
    const took = [];
    for (const [f, v] of Object.entries(m)) {
      if (MACHINE_META.has(f) || v == null || v === '') continue;
      const cur = base[f];
      const missing = cur == null || cur === '' || (Array.isArray(cur) && !cur.length);
      if (missing || base.language !== 'it') { merged[f] = v; took.push(f); }
    }
    if (!took.length) continue;
    merged._machine_fields = took;
    merged._machine_model = m.translation_model || '';
    if (took.some((f) => f !== 'name')) merged.language = 'it';
    map[slug] = merged;
  }
  return map;
}

// Fields whose original EN value must be preserved when overlay replaces them
// (manual_name for spells, source_book for the other categories: the book of the English citation)
const _PRESERVE_BASE_FIELDS = ['manual_name', 'source_book', 'reference'];

function applyOverlay(data, overlayMap) {
  if (!overlayMap) return data;
  return data.map((item) => {
    const trans = overlayMap[item.slug];
    if (!trans) return item;
    // Preserve original EN values that will be overwritten by overlay
    const merged = { ...item };
    for (const f of _PRESERVE_BASE_FIELDS) {
      if (trans[f]) {
        merged['_base_' + f] = item[f] || '';  // EN original (empty string if base had nothing)
      }
    }
    Object.assign(merged, trans);
    merged.slug = item.slug;
    // Preserve original EN name for cross-reference display
    if (trans.name && trans.name !== item.name) {
      merged._name_en = item.name;
    }
    return merged;
  });
}

function clearDataOverlayCache() {
  dataOverlayCache = {};
}

function setLang(lang) {
  if (!SUPPORTED_LANGS.includes(lang)) return;
  currentLang = lang;
  try { localStorage.setItem(I18N_LANG_KEY, lang); } catch {}
  clearDataOverlayCache();
}
