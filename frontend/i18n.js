/* Crystal Ball — i18n module */

const I18N_LANG_KEY = 'crystalball_lang';
const DEFAULT_LANG = 'it';
const SUPPORTED_LANGS = ['it', 'en'];

let currentLang = DEFAULT_LANG;
let uiStrings = {};
let dataOverlayCache = {};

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
  try {
    const res = await fetch(`frontend/i18n/${lang}.json`);
    if (res.ok) uiStrings = await res.json();
  } catch (err) {
    console.warn(`i18n: failed to load ${lang}.json`, err);
  }
}

function t(key, replacements) {
  let str = uiStrings[key] || key;
  if (replacements) {
    for (const [k, v] of Object.entries(replacements)) {
      str = str.replace('${' + k + '}', v);
    }
  }
  return str;
}

async function fetchOverlayMap(path) {
  try {
    const res = await fetch(path);
    if (!res.ok) return null;
    const overlay = await res.json();
    // Index by slug for fast lookup
    const map = {};
    overlay.forEach((item) => { if (item.slug) map[item.slug] = item; });
    return map;
  } catch {
    return null;
  }
}

async function loadDataOverlay(category) {
  if (currentLang === 'en') return null; // English is the base data language
  const cacheKey = `${currentLang}/${category}`;
  if (dataOverlayCache[cacheKey] !== undefined) return dataOverlayCache[cacheKey];
  const [official, machine] = await Promise.all([
    fetchOverlayMap(`data/i18n/${currentLang}/${category}.json`),
    currentLang === 'it' ? fetchOverlayMap(`data/i18n/it-machine/${category}.json`) : null,
  ]);
  dataOverlayCache[cacheKey] = mergeMachineOverlay(official, machine);
  return dataOverlayCache[cacheKey];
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
