/* Crystal Ball — Static JSON frontend (i18n-aware) */

const DATA_BASE = 'data';

const resultsList = document.getElementById('results-list');
const detailPanel = document.getElementById('detail-panel');
const searchInput = document.getElementById('search');
const searchClear = document.getElementById('search-clear');
const filtersDiv = document.getElementById('filters');

let currentTab = 'spells';
let dataCache = {};
let debounceTimer = null;
let sourcesData = null;
let sourceBookMap = null;   // reverse map: normalised source_book → abbreviation key
let sourceSlugMap = null;   // slug of the English book name ("complete-mage") → abbreviation key (#35)
let classNames = null;      // data/class-names.json: English key → {kind, it, aliases} (#35)
let classAliases = null;    // any spelling in the data, lower case → English key

// ── Virtual scroll state ────────────────────────────────────────────────
const VS_ROW_HEIGHT = 56;  // px per result item: 52px card + 4px gap (see .result-item in style.css)
const VS_HEADER_HEIGHT = 40; // px per level group header
const VS_BUFFER = 15;      // extra rows above/below viewport
let vsFilteredData = [];    // current filtered dataset for virtual scroll
let vsDisplayMap = [];      // maps display-row-index → {type:'header',label,level,count} | {type:'item',dataIdx}
let vsRowTops = [];         // precomputed Y position for each display row
let vsTotalHeight = 0;      // total height of all rows
let vsDataToDisplay = {};   // reverse map: dataIdx → displayIdx (for scroll-to-item)
let vsCollapsedLevels = new Set(); // collapsed level groups (-1 = no level, 0-9 = spell levels)
let prepCollapsedLevels = new Set(); // collapsed level groups for prepared spells tab
let prepEditing = false;    // Prepared tab: edit controls (undo use, prepared count, remove) shown
let vsSpellFilterCls = '';  // current class/domain filter for spell level calculation
let vsLastRange = null;     // last rendered range {start, end} to avoid redundant renders

function vsComputePositions() {
  vsRowTops = [];
  let y = 0;
  for (let i = 0; i < vsDisplayMap.length; i++) {
    vsRowTops.push(y);
    y += vsDisplayMap[i].type === 'header' ? VS_HEADER_HEIGHT : VS_ROW_HEIGHT;
  }
  vsTotalHeight = y;
}

function vsRowHeight(displayIdx) {
  return vsDisplayMap[displayIdx].type === 'header' ? VS_HEADER_HEIGHT : VS_ROW_HEIGHT;
}

// Binary search: find first display row whose top <= scrollTop
function vsFindRowAtY(scrollY) {
  let lo = 0, hi = vsRowTops.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (vsRowTops[mid] <= scrollY) lo = mid; else hi = mid - 1;
  }
  return lo;
}
let vsRafPending = false;   // debounce rAF for scroll handler

// School-of-magic color map (EN + IT names). Deep colours: white text on them is >= 4.5:1 (DESIGN.md).
const SCHOOL_COLORS = {
  'abjuration': '#2456a6', 'abiurazione': '#2456a6',
  'conjuration': '#8a5a12', 'evocazione': '#8a5a12',
  'divination': '#0e6f86', 'divinazione': '#0e6f86',
  'enchantment': '#a32a62', 'ammaliamento': '#a32a62',
  'evocation': '#b8320b', 'invocazione': '#b8320b',
  'illusion': '#5a3f9e', 'illusione': '#5a3f9e',
  'necromancy': '#3f4b46', 'necromanzia': '#3f4b46',
  'transmutation': '#2a7034', 'trasmutazione': '#2a7034',
  'universal': '#5b6670', 'universale': '#5b6670',
  // Tome of Battle disciplines
  'desert wind': '#b8320b', 'devoted spirit': '#2456a6',
  'diamond mind': '#0e6f86', 'iron heart': '#4a5450',
  'setting sun': '#8a5a12', 'shadow hand': '#3f4b46',
  'stone dragon': '#6d4c2f', 'tiger claw': '#a32a62',
  'white raven': '#5b6670',
};

// Creature type → card colour (base type, English as in the data)
const MONSTER_TYPE_COLORS = {
  'aberration': '#5a3f9e', 'animal': '#8a5a12', 'construct': '#4a5450', 'dragon': '#a32a62',
  'elemental': '#b8320b', 'fey': '#2a7034', 'giant': '#6d4c2f', 'humanoid': '#2456a6',
  'magical beast': '#a32a62', 'monstrous humanoid': '#6d4c2f', 'ooze': '#2a7034',
  'outsider': '#2456a6', 'plant': '#2a7034', 'undead': '#3f4b46', 'vermin': '#8a5a12',
  'deathless': '#5b6670',
  // Italian names (the overlay may translate the type)
  'aberrazione': '#5a3f9e', 'animale': '#8a5a12', 'costrutto': '#4a5450', 'drago': '#a32a62',
  'elementale': '#b8320b', 'folletto': '#2a7034', 'gigante': '#6d4c2f', 'umanoide': '#2456a6',
  'bestia magica': '#a32a62', 'umanoide mostruoso': '#6d4c2f', 'melma': '#2a7034',
  'esterno': '#2456a6', 'vegetale': '#2a7034', 'non morto': '#3f4b46', 'parassita': '#8a5a12',
};

// Default card colour per section when there is no school or creature type
const TAB_COLORS = {
  spells: '#5b6670', prepared: '#5b6670', feats: '#2456a6', learned: '#2456a6', skills: '#2a7034',
  classes: '#6d4c2f', races: '#8a5a12', equipment: '#4a5450', monsters: '#6d4c2f', rules: '#0e6f86',
};

// Creature type without size and subtypes: "Large Giant (Fire)" -> "Giant", "Gigante Grande (Fuoco)" -> "Gigante"
function monsterBaseType(type) {
  const SIZE = /\b(?:fine|diminutive|tiny|small|medium(?:-size)?|large|huge|gargantuan|colossal|piccolissim[oa]|minuscol[oa]|minut[oa]|piccol[oa]|medi[oa]|grande|enorme|mastodontic[oa]|colossale)\b/gi;
  return String(type || '').replace(/\s*\(.*\)/, '').replace(SIZE, '').replace(/\s+/g, ' ').trim();
}

function getMonsterTypeColor(type) {
  if (!type) return '';
  return MONSTER_TYPE_COLORS[monsterBaseType(type).toLowerCase().replace(/,.*$/, '').trim()] || '';
}

// Colour of the card band / row tag for an item
function cardColor(item, tab) {
  if (tab === 'spells' || tab === 'prepared') return getSchoolColor(item.school) || TAB_COLORS.spells;
  if (tab === 'monsters') return getMonsterTypeColor(item.type) || TAB_COLORS.monsters;
  return TAB_COLORS[tab] || TAB_COLORS.spells;
}

// Three-letter school abbreviation, written out (the colour is never the only signal)
function schoolAbbr(school) {
  if (!school) return '';
  const first = school.split(/[\/(]/)[0].trim();
  return first.slice(0, 3);
}

function getSchoolColor(school) {
  if (!school) return '';
  const key = school.toLowerCase();
  // Direct match
  if (SCHOOL_COLORS[key]) return SCHOOL_COLORS[key];
  // Combined schools (e.g. "Abjuration/Evocation") — use first school's color
  if (key.includes('/')) {
    const first = key.split('/')[0].trim();
    if (SCHOOL_COLORS[first]) return SCHOOL_COLORS[first];
  }
  return '';
}

// ── Prepared spells (localStorage) ───────────────────────────────────────

const PREPARED_KEY = 'crystalball_prepared';

function loadPrepared() {
  try {
    return JSON.parse(localStorage.getItem(PREPARED_KEY)) || {};
  } catch { return {}; }
}

function savePrepared(prepared) {
  localStorage.setItem(PREPARED_KEY, JSON.stringify(prepared));
}

function addPrepared(spell) {
  const p = loadPrepared();
  if (!p[spell.slug]) {
    p[spell.slug] = { name: spell.name, slug: spell.slug, prepared: 1, used: 0 };
  } else {
    p[spell.slug].prepared++;
  }
  savePrepared(p);
  prefetchDetails('spells', [spell]);  // its text stays readable without network
}

function removePrepared(slug) {
  const p = loadPrepared();
  delete p[slug];
  savePrepared(p);
}

function updatePreparedCount(slug, field, delta) {
  const p = loadPrepared();
  if (!p[slug]) return;
  p[slug][field] = Math.max(0, (p[slug][field] || 0) + delta);
  if (field === 'used' && p[slug].used > p[slug].prepared) {
    p[slug].used = p[slug].prepared;
  }
  savePrepared(p);
}

// ── Learned feats (localStorage) ──────────────────────────────────────────

const LEARNED_KEY = 'crystalball_learned';

function loadLearned() {
  try {
    return JSON.parse(localStorage.getItem(LEARNED_KEY)) || {};
  } catch { return {}; }
}

function saveLearned(learned) {
  localStorage.setItem(LEARNED_KEY, JSON.stringify(learned));
}

function toggleLearned(feat) {
  const l = loadLearned();
  if (l[feat.slug]) {
    delete l[feat.slug];
  } else {
    l[feat.slug] = { name: feat.name, slug: feat.slug };
    prefetchDetails('feats', [feat]);
  }
  saveLearned(l);
}

function removeLearned(slug) {
  const l = loadLearned();
  delete l[slug];
  saveLearned(l);
}

// ── Data loading (static JSON + i18n overlay) ────────────────────────────

// Big sections (spells, feats, classes, monsters, rules) come in two parts, built at deploy by
// scripts/build_index.py: a light index (list and filter fields, plus _k, the piece holding the whole entry)
// and the whole entries in pieces, loaded when an entry is opened. data/index/manifest.json says which
// sections are split; without it (local copy, no build) every section loads its whole file, as before.
let splitManifestPromise = null;
const pendingData = {};     // cacheKey → promise of a load still running: one request per file
const detailPieces = {};    // url → promise of a piece of whole entries

function loadSplitManifest() {
  if (!splitManifestPromise) {
    splitManifestPromise = fetch(versioned(`${DATA_BASE}/index/manifest.json`))
      .then((res) => (res.ok ? res.json() : null))
      .catch(() => { splitManifestPromise = null; return null; });
  }
  return splitManifestPromise;
}

async function isSplit(category) {
  const m = await loadSplitManifest();
  return !!(m && m.split && m.split[category]);
}

// progress: show in the results list how much has arrived (large files)
async function fetchJson(url, { progress = false } = {}) {
  const res = await fetch(versioned(url));
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return progress ? readJsonWithProgress(res) : res.json();
}

// quiet: load without touching the results list (side panel, background lookups)
// full: whole entries of a split section (search in the description); a section that is not split is always whole
async function loadData(category, { quiet = false, full = false } = {}) {
  if (category === 'prepared' || category === 'learned') return null; // handled separately
  const lang = getCurrentLang();
  const fullKey = `${category}_${lang}_full`;
  // once the whole section is here, the list uses it too: no piece to load when an entry is opened
  if (dataCache[fullKey]) return dataCache[fullKey];
  const split = await isSplit(category);
  const cacheKey = split && full ? fullKey : `${category}_${lang}`;
  if (dataCache[cacheKey]) return dataCache[cacheKey];

  if (!quiet) resultsList.innerHTML = `<div class="loading" role="status">${t(split && full ? 'msg.loading_fulltext' : 'msg.loading')}</div>`;

  if (!pendingData[cacheKey]) {
    pendingData[cacheKey] = (async () => {
      const index = split && !full;
      const [base, overlay] = await Promise.all([
        fetchJson(index ? `${DATA_BASE}/index/${category}.json` : `${DATA_BASE}/${category}.json`, { progress: !quiet }),
        loadDataOverlay(category, index ? 'index' : 'i18n'),
      ]);
      let data = category === 'equipment' ? base.map((item) => ({ ...item, category: item._category || '' })) : base;
      if (overlay) data = applyOverlay(data, overlay);
      // a language switch while loading: do not file the data under the new language
      if (getCurrentLang() === lang) dataCache[cacheKey] = data;
      return data;
    })().finally(() => { delete pendingData[cacheKey]; });
  }
  try {
    return await pendingData[cacheKey];
  } catch (err) {
    console.error(`Failed to load ${category}:`, err);
    if (!quiet) resultsList.innerHTML = `<div class="no-results">${t(navigator.onLine === false ? 'msg.offline' : 'msg.load_error', { category })}</div>`;
    return null;
  }
}

// Reads a large JSON showing how much has arrived (megabytes, and a bar when the size is known)
async function readJsonWithProgress(res) {
  if (!res.body || !res.body.getReader) return res.json();
  // compressed (as on GitHub Pages): content-length is the compressed size, smaller than what is counted here
  const total = res.headers.get('content-encoding') ? 0 : Number(res.headers.get('content-length')) || 0;
  const reader = res.body.getReader();
  const chunks = [];
  let received = 0;
  let last = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    received += value.length;
    const now = Date.now();
    if (now - last > 120) {
      last = now;
      const box = resultsList.querySelector('.loading');
      if (box) {
        const mb = (received / 1e6).toLocaleString(getCurrentLang(), { maximumFractionDigits: 1, minimumFractionDigits: 1 });
        const pct = total && received <= total ? Math.round((received / total) * 100) : null;
        box.innerHTML = `<span>${t('msg.loading')}</span> <span class="loading-mb">${mb} MB</span>`
          + (pct !== null ? `<span class="loading-bar"><i style="width:${pct}%"></i></span>` : '');
      }
    }
  }
  return JSON.parse(await new Blob(chunks).text());
}

// The whole entry for the detail panel. An index entry (with _k) needs its piece, base and overlay;
// null when the piece cannot be loaded (no network and never opened before).
async function loadFullItem(item, tab) {
  if (!item || item._k === undefined) return item;
  const lang = getCurrentLang();
  const whole = dataCache[`${tab}_${lang}_full`];
  if (whole) return whole.find((e) => e.slug === item.slug) || null;
  const url = `${DATA_BASE}/detail/${tab}/${item._k}.json`;
  if (!detailPieces[url]) {
    detailPieces[url] = fetchJson(url).catch((err) => { delete detailPieces[url]; throw err; });
  }
  try {
    const [piece, overlay] = await Promise.all([detailPieces[url], loadDataOverlay(`${tab}/${item._k}`, 'detail')]);
    const entry = piece.find((e) => e.slug === item.slug);
    return entry ? applyOverlay([entry], overlay)[0] : null;
  } catch (err) {
    // No piece, but the whole section may be in the offline copy (a search in the description loaded it):
    // use it, without ever downloading the whole file for this
    try {
      if (window.caches && await caches.match(`${DATA_BASE}/${tab}.json`)) {
        const whole = await loadData(tab, { full: true, quiet: true });
        const found = whole && whole.find((e) => e.slug === item.slug);
        if (found) return found;
      }
    } catch {}
    console.error(`Failed to load ${url}:`, err);
    return null;
  }
}

// Prepared spells and learned feats are read at the table: keep their pieces in the offline copy too.
function prefetchDetails(tab, items) {
  const seen = new Set();
  items.forEach((it) => {
    if (it && it._k !== undefined && !seen.has(it._k)) { seen.add(it._k); loadFullItem(it, tab); }
  });
}

function clearAllDataCache() {
  dataCache = {};
}

// ── Routing: indirizzi con hash (#/mostri/troll) ─────────────────────────
// Funziona su GitHub Pages senza server. Lo slug è quello inglese: non cambia con la lingua.
const ROUTE_SECTIONS = {
  spells: 'incantesimi', prepared: 'preparati', feats: 'talenti', learned: 'appresi', skills: 'abilita',
  classes: 'classi', races: 'razze', equipment: 'equipaggiamento', monsters: 'mostri', rules: 'regole',
  'translation-status': 'traduzioni',
};
const ROUTE_DEFAULT_TAB = 'spells';
let applyingRoute = 0;      // > 0 mentre l'app segue l'indirizzo: non deve riscriverlo

// '#/mostri/troll' → { tab: 'monsters', slug: 'troll' }. Hash vuoto o sezione ignota → sezione predefinita.
// Hash che non è un percorso (es. '#main') → null: non è affare nostro.
function parseHash(hash) {
  const h = String(hash || '');
  if (h !== '' && h !== '#' && !h.startsWith('#/')) return null;
  const [name, rest] = h.replace(/^#\/?/, '').split('/');
  const key = (name || '').toLowerCase();
  const tab = Object.keys(ROUTE_SECTIONS).find((k) => ROUTE_SECTIONS[k] === key || k === key) || null;
  if (!tab) return { tab: ROUTE_DEFAULT_TAB, slug: null };
  let slug = null;
  if (rest) { try { slug = decodeURIComponent(rest); } catch (e) { slug = null; } }
  return { tab, slug: slug || null };
}

function buildHash(tab, slug) {
  const name = ROUTE_SECTIONS[tab];
  if (!name) return '';
  return '#/' + name + (slug ? '/' + encodeURIComponent(slug) : '');
}
let unwindTo = null;        // indirizzo da scrivere appena la cronologia è tornata sotto il dettaglio
function finishUnwind() {
  if (unwindTo === null) return;
  history.replaceState(null, '', unwindTo);
  unwindTo = null;
}
// ── fine routing ─────────────────────────────────────────────────────────

// ── Tab switching ────────────────────────────────────────────────────────

// Each section keeps its own state (search text, filters, collapsed levels, scroll position, open entry)
// while the user visits another one. It is also kept in sessionStorage: it survives a reload or a browser
// that drops the page in the background, but not a closed tab, so nobody finds yesterday's filters on
// opening the app (localStorage would do that).
const TAB_STATE_KEY = 'crystalball_tabstate';
let tabStates = {};
try { tabStates = JSON.parse(sessionStorage.getItem(TAB_STATE_KEY)) || {}; } catch (e) { tabStates = {}; }
let tabSwitchSeq = 0;       // a newer switch makes an older, still waiting one give up

function filterControlKey(el) {
  return el.id || (el.closest('#filter-levels') ? 'lv' + el.value : '');
}

function captureTabState() {
  const controls = {};
  filtersDiv.querySelectorAll('select, input[type=checkbox]').forEach((el) => {
    const key = filterControlKey(el);
    if (key) controls[key] = el.tagName === 'SELECT' ? el.value : el.checked;
  });
  const hasList = !!resultsList.querySelector('.vs-spacer');
  return {
    q: searchInput.value,
    controls,
    collapsed: [...vsCollapsedLevels],
    scroll: hasList ? resultsList.scrollTop : (tabStates[currentTab] || {}).scroll || 0,
    detail: detailPanel.classList.contains('hidden') ? null : (detailPanel.dataset.activeSlug || null),
  };
}

function saveTabState() {
  tabStates[currentTab] = captureTabState();
  try { sessionStorage.setItem(TAB_STATE_KEY, JSON.stringify(tabStates)); } catch (e) { /* private mode, full */ }
}

// Puts search text and filters back. A select value that no longer exists (other language) stays on "All".
// Call it after buildFilters() has resolved: the menus are filled by then.
function restoreTabState(tab) {
  const st = tabStates[tab];
  if (!st) return;
  searchInput.value = st.q || '';
  searchClear.classList.toggle('hidden', !searchInput.value);
  filtersDiv.querySelectorAll('select, input[type=checkbox]').forEach((el) => {
    const key = filterControlKey(el);
    if (!key || !(key in (st.controls || {}))) return;
    const v = st.controls[key];
    if (el.tagName === 'SELECT') {
      if ([...el.options].some((o) => o.value === v)) el.value = v;
    } else {
      el.checked = !!v;
    }
  });
  updateFilterCount();
}

// After the list is drawn: closed level groups, scroll position, open entry
function restoreTabView(tab, { detail = true } = {}) {
  const st = tabStates[tab];
  if (!st || tab !== currentTab) return;
  if (vsFilteredData.length && resultsList.querySelector('.vs-spacer')) {
    if (st.collapsed && st.collapsed.length && tab === 'spells') {
      vsCollapsedLevels = new Set(st.collapsed);
      vsRebuildDisplayMap();
    }
  }
  resultsList.scrollTop = st.scroll || 0;
  vsLastRange = null;
  if (vsDisplayMap.length && resultsList.querySelector('.vs-spacer')) vsRenderVisible();
  if (detail && st.detail) {
    const item = vsFilteredData.find((d) => d.slug === st.detail);
    if (item) {
      showDetail(item);
      const row = resultsList.querySelector(`[data-data-idx="${vsFilteredData.indexOf(item)}"]`);
      if (row) row.classList.add('selected');
    }
  }
}

// Changing section replaces the address (replaceState): no empty step in the history.
// save: remember the state of the section being left; detail: reopen the entry that was open in the new one.
async function activateTab(tab, { save = true, detail = true } = {}) {
  const btn = document.querySelector(`.tab[data-tab="${tab}"]`);
  if (!btn) return false;
  const seq = ++tabSwitchSeq;
  if (save) saveTabState();
  const prev = document.querySelector('.tab.active');
  if (prev) {
    prev.classList.remove('active');
    prev.setAttribute('aria-selected', 'false');
  }
  btn.classList.add('active');
  btn.setAttribute('aria-selected', 'true');
  currentTab = tab;
  document.body.dataset.tab = currentTab;
  searchInput.value = '';
  searchClear.classList.add('hidden');
  detailPanel.classList.add('hidden');
  detailSeq++;
  detailItem = null;
  detailTab = null;
  if (!applyingRoute) {
    const st = history.state;
    if (unwindTo !== null) {
      unwindTo = buildHash(currentTab); // still going back from the previous switch: only the address changes
    } else if (st && st.cbDetail) {
      // go back to the entry below the detail (and its links) first, then rewrite it: no old detail left to reopen
      unwindTo = buildHash(currentTab);
      history.go(-(st.depth || 1));
      setTimeout(finishUnwind, 600);
    } else {
      history.replaceState(null, '', buildHash(currentTab));
    }
  }
  setMoreOpen(false);
  syncBottomBar();
  const hideSearch = currentTab === 'prepared' || currentTab === 'learned' || currentTab === 'translation-status';
  searchInput.closest('.search-wrapper').style.display = hideSearch ? 'none' : '';
  await buildFilters();
  if (seq !== tabSwitchSeq) return true;
  restoreTabState(currentTab);
  await renderResults();
  // the reopened entry adds a history step: not before the old ones are gone
  while (unwindTo !== null) await new Promise((r) => setTimeout(r, 20));
  if (seq !== tabSwitchSeq) return true;
  restoreTabView(currentTab, { detail });
  return true;
}

document.querySelectorAll('.tab').forEach((btn) => {
  btn.addEventListener('click', () => { activateTab(btn.dataset.tab); });
});

// ── Search ───────────────────────────────────────────────────────────────

searchInput.addEventListener('input', () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(renderResults, 150);
  searchClear.classList.toggle('hidden', !searchInput.value);
});

searchClear.addEventListener('click', () => {
  searchInput.value = '';
  searchClear.classList.add('hidden');
  searchInput.focus();
  renderResults();
});

// ── Language switcher ────────────────────────────────────────────────────

function initLangSwitcher() {
  const sel = document.getElementById('lang-switcher');
  if (!sel) return;
  sel.value = getCurrentLang();
  sel.addEventListener('change', async () => {
    // Remember selected item before switching language
    const prevSlug = detailPanel.classList.contains('hidden') ? null : detailPanel.dataset.activeSlug;
    const prevTab = currentTab;
    setLang(sel.value);
    clearAllDataCache();
    await loadI18n(sel.value);
    updateTabLabels();
    updateStaticLabels();
    searchInput.placeholder = t('search.placeholder');
    const ftLabel = document.getElementById('fulltext-text');
    if (ftLabel) ftLabel.textContent = t('search.fulltext');
    saveTabState();
    await buildFilters();
    restoreTabState(currentTab);   // values missing in the new language fall back to "All"
    await renderResults();
    renderSidePanel();
    // Re-select same item after language switch
    if (prevSlug && prevTab === currentTab) {
      // For prepared/learned tabs, reload the item from the source data
      let item;
      if (currentTab === 'prepared' || currentTab === 'learned') {
        const sourceTab = currentTab === 'prepared' ? 'spells' : 'feats';
        const sourceData = await loadData(sourceTab);
        item = sourceData ? sourceData.find(d => d.slug === prevSlug) : null;
        if (item) showDetail(item, sourceTab);
      } else {
        item = vsFilteredData.find(d => d.slug === prevSlug);
        // a linked entry may be hidden by a filter (e.g. 3.0): the detail stays
        if (!item) {
          const all = await loadData(currentTab);
          item = all ? all.find(d => d.slug === prevSlug) : null;
          if (item) showDetail(item);
        } else {
          showDetail(item);
          // Scroll virtual list to bring the item into view
          const dataIdx = vsFilteredData.indexOf(item);
          const displayIdx = vsDataToDisplay[dataIdx] ?? dataIdx;
          resultsList.scrollTop = vsRowTops[displayIdx] || 0;
          requestAnimationFrame(() => {
            vsRenderVisible();
            const el = resultsList.querySelector(`[data-data-idx="${dataIdx}"]`);
            if (el) {
              resultsList.querySelectorAll('.selected').forEach(s => s.classList.remove('selected'));
              el.classList.add('selected');
            }
          });
        }
      }
      if (!item) closeDetail();
    } else {
      closeDetail();
    }
  });
}

function updateTabLabels() {
  const tabMap = {
    spells: 'tab.spells',
    prepared: 'tab.prepared',
    feats: 'tab.feats',
    learned: 'tab.learned',
    skills: 'tab.skills',
    classes: 'tab.classes',
    races: 'tab.races',
    equipment: 'tab.equipment',
    monsters: 'tab.monsters',
    rules: 'tab.rules',
    'translation-status': 'tab.translation_status',
  };
  document.querySelectorAll('.tab').forEach((btn) => {
    const key = tabMap[btn.dataset.tab];
    if (key) btn.textContent = t(key);
  });
}

// ── Spell level parsing helper ───────────────────────────────────────────

// "Cleric 1, Chierico 2, Wu Jen 1 (acqua)" → [{cls, key, lvl}]; key is the same for every spelling (#35)
function parseSpellLevels(levelStr) {
  if (!levelStr) return [];
  return levelStr.split(/[,;]/).map((part) => {
    const trimmed = part.trim();
    const match = trimmed.match(/^(.+?)\s+(\d+)(?:\s*\([^)]*\))?$/);
    if (match) return { cls: match[1], key: classKey(match[1]), lvl: parseInt(match[2]) };
    return null;
  }).filter(Boolean);
}

// ── Class and domain names (data/class-names.json, #35) ─────────────────

function buildClassAliases(table) {
  const map = {};
  for (const [key, e] of Object.entries(table || {})) {
    [key, e.it, ...(e.aliases || [])].forEach((n) => { if (n) map[n.toLowerCase()] = key; });
  }
  return map;
}

// Canonical English key of a class or domain as written in the data ("Chierico" → "Cleric")
function classKey(name) {
  const n = String(name).trim();
  return (classAliases && classAliases[n.toLowerCase()]) || n;
}

// Name of a class or domain key in the current language
function classLabel(key) {
  const e = classNames && classNames[key];
  const lang = getCurrentLang();
  return (e && lang !== 'en' && e[lang]) || key;
}

// Class and domain keys used by the spells, by kind: {base, prestige, domain}, each sorted by label
function spellClassOptions(data) {
  const groups = { base: new Set(), prestige: new Set(), domain: new Set() };
  data.forEach((s) => parseSpellLevels(s.level).forEach((l) => {
    const kind = (classNames && classNames[l.key] && classNames[l.key].kind) || 'prestige';
    (groups[kind] || groups.prestige).add(l.key);
  }));
  const out = {};
  for (const [kind, set] of Object.entries(groups)) {
    out[kind] = [...set].sort((a, b) => classLabel(a).localeCompare(classLabel(b)));
  }
  return out;
}

// Does the spell have this class/domain key at one of the selected levels?
function spellMatchesClass(item, key, levels) {
  const parsed = parseSpellLevels(item.level);
  if (parsed.length === 0) return !key && levels.size === 10; // unknown level: only with no class and all levels
  if (key) return parsed.some((l) => l.key === key && levels.has(l.lvl));
  return parsed.some((l) => levels.has(l.lvl));
}

// ── Manual of a spell (#35) ──────────────────────────────────────────────

function slugifyName(name) {
  return String(name || '').toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
}

// ── Challenge rating (#35) ───────────────────────────────────────────────

// Same rating however it is written ("1/2" or the broken "Â1/2"); a lone dash, also the broken U+0097, becomes a dash
function crKey(cr) {
  const s = String(cr).trim();
  const m = s.match(/\d+\s*\/\s*\d+|\d+(?:\.\d+)?/);
  if (m) return m[0].replace(/\s+/g, '');
  return /^[\u0097\u2013\u2014-]$/.test(s) ? '\u2014' : s;
}

// Number for sorting: 1/10 < 1/8 < … < 1/2 < 1 < 2; dash and "Varies" last
function crValue(cr) {
  const k = crKey(cr);
  const f = k.match(/^(\d+)\/(\d+)$/);
  if (f) return Number(f[1]) / Number(f[2]);
  const n = Number(k);
  return k !== '' && !isNaN(n) ? n : Infinity;
}

function getSpellSortLevel(item, filterCls) {
  const levels = parseSpellLevels(item.level);
  if (levels.length === 0) return -1;  // no level → sentinel
  if (filterCls) {
    const match = levels.find(l => l.key === filterCls);
    return match ? match.lvl : Math.min(...levels.map(l => l.lvl));
  }
  return Math.min(...levels.map(l => l.lvl));
}

// ── Filters ──────────────────────────────────────────────────────────────

// Returns a promise that resolves when the menus are filled (the populate* functions are asynchronous)
function buildFilters() {
  filtersDiv.innerHTML = '';
  let ready = null;

  if (currentTab === 'spells') {
    filtersDiv.innerHTML = `
      <select id="filter-school"><option value="">${t('filter.all_schools')}</option></select>
      <select id="filter-class"><option value="">${t('filter.all_classes')}</option></select>
      <select id="filter-domain"><option value="">${t('filter.all_domains')}</option></select>
      <div class="level-checkboxes" id="filter-levels">
        <span class="level-label">${t('filter.level_label')}</span>
        ${[0,1,2,3,4,5,6,7,8,9].map((n) =>
          `<label class="level-check"><input type="checkbox" value="${n}" checked> ${n}</label>`
        ).join('')}
        <button id="levels-none" class="level-toggle" title="${t('filter.levels_none')}">${t('filter.levels_none')}</button>
        <button id="levels-all" class="level-toggle" title="${t('filter.levels_all')}">${t('filter.levels_all')}</button>
      </div>
      <label class="edition-toggle" id="edition-toggle">
        <input type="checkbox" id="filter-show-30"> ${t('filter.show_3.0')}
      </label>
      <span id="result-count"></span>
    `;
    ready = populateSpellFilters();
    filtersDiv.querySelector('#filter-show-30').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-school').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-class').addEventListener('change', () => {
      if (document.getElementById('filter-class').value) {
        document.getElementById('filter-domain').value = '';
      }
      renderResults();
    });
    filtersDiv.querySelector('#filter-domain').addEventListener('change', () => {
      if (document.getElementById('filter-domain').value) {
        document.getElementById('filter-class').value = '';
      }
      renderResults();
    });
    filtersDiv.querySelectorAll('#filter-levels input').forEach((cb) =>
      cb.addEventListener('change', renderResults)
    );
    filtersDiv.querySelector('#levels-none').addEventListener('click', () => {
      filtersDiv.querySelectorAll('#filter-levels input').forEach((cb) => { cb.checked = false; });
      renderResults();
    });
    filtersDiv.querySelector('#levels-all').addEventListener('click', () => {
      filtersDiv.querySelectorAll('#filter-levels input').forEach((cb) => { cb.checked = true; });
      renderResults();
    });
  } else if (currentTab === 'feats') {
    filtersDiv.innerHTML = `
      <select id="filter-type"><option value="">${t('filter.all_types')}</option></select>
      <label class="edition-toggle"><input type="checkbox" id="filter-show-30"> ${t('filter.show_3.0')}</label>
      <span id="result-count"></span>
    `;
    ready = populateFeatTypeFilter();
    filtersDiv.querySelector('select').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-show-30').addEventListener('change', renderResults);
  } else if (currentTab === 'equipment') {
    filtersDiv.innerHTML = `
      <select id="filter-category"><option value="">${t('filter.all_categories')}</option></select>
      <span id="result-count"></span>
    `;
    ready = populateEquipCategoryFilter();
    filtersDiv.querySelector('select').addEventListener('change', renderResults);
  } else if (currentTab === 'monsters') {
    filtersDiv.innerHTML = `
      <select id="filter-cr"><option value="">${t('filter.all_cr')}</option></select>
      <select id="filter-mtype"><option value="">${t('filter.all_types')}</option></select>
      <label class="edition-toggle"><input type="checkbox" id="filter-show-30"> ${t('filter.show_3.0')}</label>
      <span id="result-count"></span>
    `;
    ready = populateMonsterFilters();
    filtersDiv.querySelectorAll('select').forEach((s) =>
      s.addEventListener('change', renderResults)
    );
    filtersDiv.querySelector('#filter-show-30').addEventListener('change', renderResults);
  } else if (currentTab === 'skills') {
    filtersDiv.innerHTML = `
      <select id="filter-skill-category">
        <option value="">${t('filter.skills_and_tricks')}</option>
        <option value="skill">${t('filter.skills_only')}</option>
        <option value="skill_trick">${t('filter.tricks_only')}</option>
      </select>
      <select id="filter-ability"><option value="">${t('filter.all_abilities')}</option></select>
      <label class="level-check" style="margin-left:0.5rem"><input type="checkbox" id="filter-trained"> ${t('filter.trained_only')}</label>
      <label class="edition-toggle"><input type="checkbox" id="filter-show-30"> ${t('filter.show_3.0')}</label>
      <span id="result-count"></span>
    `;
    ready = populateSkillFilters();
    filtersDiv.querySelector('#filter-skill-category').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-ability').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-trained').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-show-30').addEventListener('change', renderResults);
  } else if (currentTab === 'classes') {
    filtersDiv.innerHTML = `
      <select id="filter-class-type">
        <option value="">${t('filter.all_types')}</option>
        <option value="prestige">${t('filter.prestige_only')}</option>
        <option value="base">${t('filter.base_only')}</option>
      </select>
      <label class="edition-toggle"><input type="checkbox" id="filter-show-30"> ${t('filter.show_3.0')}</label>
      <span id="result-count"></span>
    `;
    filtersDiv.querySelector('#filter-class-type').addEventListener('change', renderResults);
    filtersDiv.querySelector('#filter-show-30').addEventListener('change', renderResults);
  } else if (currentTab === 'prepared') {
    filtersDiv.innerHTML = `<span id="result-count"></span>`;
  } else if (currentTab === 'learned') {
    filtersDiv.innerHTML = `
      <button id="clear-learned" class="level-toggle danger" type="button">${t('btn.clear_learned')}</button>
      <span id="result-count"></span>
    `;
    filtersDiv.querySelector('#clear-learned').addEventListener('click', () => {
      if (confirm(t('msg.confirm_clear_learned'))) {
        saveLearned({});
        renderResults();
      }
    });
  } else if (currentTab === 'races') {
    filtersDiv.innerHTML = `
      <label class="edition-toggle"><input type="checkbox" id="filter-show-30"> ${t('filter.show_3.0')}</label>
      <span id="result-count"></span>
    `;
    filtersDiv.querySelector('#filter-show-30').addEventListener('change', renderResults);
  } else {
    filtersDiv.innerHTML = '<span id="result-count"></span>';
  }
  afterBuildFilters();
  return Promise.resolve(ready);
}

// The result count stays visible next to the "Filters" button, also when the filters are folded away
function afterBuildFilters() {
  mountBookFilter();
  const bar = document.getElementById('search-bar');
  bar.querySelectorAll(':scope > #result-count').forEach((el) => el.remove());
  const count = filtersDiv.querySelector('#result-count');
  if (count) {
    count.setAttribute('aria-live', 'polite');
    bar.insertBefore(count, filtersDiv);
  }
  filtersDiv.querySelectorAll('select').forEach((sel) => {
    if (!sel.getAttribute('aria-label') && sel.options.length) sel.setAttribute('aria-label', sel.options[0].textContent);
  });
  filtersDiv.querySelectorAll('button').forEach((b) => { if (!b.getAttribute('type')) b.setAttribute('type', 'button'); });
  // default from the settings: include the 3.0 edition
  const show30 = filtersDiv.querySelector('#filter-show-30');
  if (show30 && loadSettings().include30) show30.checked = true;
  filtersDiv.addEventListener('change', updateFilterCount);
  updateFilterCount();
  renderCampaignBar();
}

// Number of active filters, shown on the "Filters" button
function updateFilterCount() {
  let n = 0;
  filtersDiv.querySelectorAll('select').forEach((sel) => { if (sel.value) n++; });
  const levels = filtersDiv.querySelectorAll('#filter-levels input');
  if (levels.length && [...levels].some((cb) => !cb.checked)) n++;
  filtersDiv.querySelectorAll('input[type=checkbox]:not(#filter-levels input)').forEach((cb) => { if (cb.checked) n++; });
  if (bookFilterByTab[currentTab] && bookFilterByTab[currentTab].size) n++;
  const badge = document.getElementById('filters-n');
  if (badge) { badge.textContent = String(n); badge.hidden = n === 0; }
}

async function populateSpellFilters() {
  const menu = document.getElementById('filter-school');
  const data = await loadData('spells');
  if (!data || !menu || !menu.isConnected) return; // the section changed while the data were loading

  // Schools: one option per key, label in the current language ("Abjuration/Evocation" → "Abiurazione/Invocazione")
  document.getElementById('filter-school').innerHTML += spellSchoolOptions(data)
    .map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join('');

  // Classes and domains: one option per key, label in the current language (#35)
  const opts = spellClassOptions(data);
  const optionsHtml = (keys) => keys.map((k) => `<option value="${esc(k)}">${esc(classLabel(k))}</option>`).join('');
  const classSel = document.getElementById('filter-class');
  classSel.innerHTML += `<optgroup label="${esc(t('filter.group.base_classes'))}">${optionsHtml(opts.base)}</optgroup>`
    + `<optgroup label="${esc(t('filter.group.prestige_classes'))}">${optionsHtml(opts.prestige)}</optgroup>`;
  document.getElementById('filter-domain').innerHTML += optionsHtml(opts.domain);
}

async function populateFeatTypeFilter() {
  const menu = document.getElementById('filter-type');
  const data = await loadData('feats');
  if (!data || !menu || !menu.isConnected) return; // the section changed while the data were loading
  const types = [...new Set(data.map((f) => f.type).filter(Boolean))].sort();
  const sel = document.getElementById('filter-type');
  types.forEach((t) => {
    sel.innerHTML += `<option value="${esc(t)}">${esc(t)}</option>`;
  });
}

async function populateEquipCategoryFilter() {
  const menu = document.getElementById('filter-category');
  const data = await loadData('equipment');
  if (!data || !menu || !menu.isConnected) return; // the section changed while the data were loading
  const cats = [...new Set(data.map((e) => e._category || e.category).filter(Boolean))].sort();
  const sel = document.getElementById('filter-category');
  cats.forEach((c) => {
    const label = c === 'weapon' ? t('cat.weapons') : c === 'armor' ? t('cat.armors') : c === 'goods' ? t('cat.goods') : c;
    sel.innerHTML += `<option value="${esc(c)}">${esc(label)}</option>`;
  });
}

async function populateMonsterFilters() {
  const menu = document.getElementById('filter-cr');
  const data = await loadData('monsters');
  if (!data || !menu || !menu.isConnected) return; // the section changed while the data were loading

  // CRs
  // CRs as numbers: 1/10 … 1/2, 1, 2 …, then dash and "Varies" (#35)
  const crs = [...new Set(data.map((m) => m.challenge_rating).filter(Boolean).map(crKey))];
  crs.sort((a, b) => (crValue(a) - crValue(b)) || a.localeCompare(b));
  const crSel = document.getElementById('filter-cr');
  crs.forEach((cr) => {
    crSel.innerHTML += `<option value="${esc(cr)}">${t('meta.cr')} ${esc(cr)}</option>`;
  });

  // Types — extract base creature type, stripping size prefix and subtypes
  const types = new Set();
  data.forEach((m) => {
    if (m.type) {
      const base = monsterBaseType(m.type);
      if (base) types.add(base);
    }
  });
  const typeSel = document.getElementById('filter-mtype');
  [...types].sort().forEach((tp) => {
    typeSel.innerHTML += `<option value="${esc(tp)}">${esc(tp)}</option>`;
  });
}

async function populateSkillFilters() {
  const menu = document.getElementById('filter-ability');
  const data = await loadData('skills');
  if (!data || !menu || !menu.isConnected) return; // the section changed while the data were loading
  const abilities = [...new Set(data.map((s) => s.key_ability).filter(Boolean))].sort();
  const sel = document.getElementById('filter-ability');
  abilities.forEach((a) => {
    sel.innerHTML += `<option value="${esc(a)}">${esc(abilityLabel(a))}</option>`;
  });
}

// ── Filtering + rendering ────────────────────────────────────────────────

function getSelectedLevels() {
  const checks = filtersDiv.querySelectorAll('#filter-levels input:checked');
  return new Set([...checks].map((cb) => parseInt(cb.value)));
}

// ── HTML tag stripper for full-text search ───────────────────────────────
function stripHtml(html) {
  if (!html) return '';
  return html.replace(/<[^>]*>/g, ' ').replace(/&[a-z]+;/gi, ' ').replace(/\s+/g, ' ');
}

// ── Search term highlighting ─────────────────────────────────────────────
function highlightText(text, query) {
  if (!query) return esc(text);
  const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp(`(${escaped})`, 'gi');
  return esc(text).replace(re, '<mark>$1</mark>');
}

function highlightHtml(html, query) {
  if (!query || !html) return html;
  const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp(`(${escaped})`, 'gi');
  // Only highlight inside text nodes (outside of HTML tags)
  return html.replace(/>([^<]+)</g, (match, textContent) => {
    return '>' + textContent.replace(re, '<mark>$1</mark>') + '<';
  });
}

function isFullTextSearch() {
  const el = document.getElementById('search-fulltext');
  return el && el.checked;
}

async function renderResults() {
  // Special handling for prepared tab
  if (currentTab === 'prepared') {
    await renderPreparedList();
    return;
  }

  // Special handling for learned feats tab
  if (currentTab === 'learned') {
    await renderLearnedList();
    return;
  }

  // Special handling for translation status tab
  if (currentTab === 'translation-status') {
    await renderTranslationStatus();
    return;
  }

  const q = searchInput.value.trim().toLowerCase();
  const fullText = isFullTextSearch();
  // Searching the description needs the whole text: only then the whole section is loaded
  const tab = currentTab;
  const data = await loadData(tab, { full: !!(q && fullText) });
  if (!data || tab !== currentTab) return;  // another section was opened while this one was loading
  // the whole text took a while and the search changed: the newer call draws the list
  if (q !== searchInput.value.trim().toLowerCase() || fullText !== isFullTextSearch()) return;

  let filtered = data;
  if (BOOK_TABS.has(currentTab)) filtered = applyBookFilters(filtered); // campaign books and "Manuals" filter (#35)

  // Text search
  if (q) {
    if (fullText) {
      filtered = filtered.filter((item) => {
        if (item.name.toLowerCase().includes(q)) return true;
        if (item._name_en && item._name_en.toLowerCase().includes(q)) return true;
        const plain = stripHtml(item.desc_html);
        if (plain.toLowerCase().includes(q)) return true;
        // Also search short_description and description
        if (item.short_description && item.short_description.toLowerCase().includes(q)) return true;
        if (item.description && item.description.toLowerCase().includes(q)) return true;
        // Also search benefit/special for feats
        if (item.benefit && stripHtml(item.benefit).toLowerCase().includes(q)) return true;
        return false;
      });
    } else {
      filtered = filtered.filter((item) =>
        item.name.toLowerCase().includes(q) ||
        (item._name_en && item._name_en.toLowerCase().includes(q))
      );
    }
  }

  // Edition filter (shared across tabs that have the toggle)
  const show30El = document.getElementById('filter-show-30');
  if (show30El && !show30El.checked) {
    filtered = filtered.filter((item) => !item.edition || item.edition !== '3.0');
  }

  // Category-specific filters
  let spellFilterCls = '';
  if (currentTab === 'spells') {
    const school = document.getElementById('filter-school')?.value;
    const cls = document.getElementById('filter-class')?.value;
    const domain = document.getElementById('filter-domain')?.value;
    const filterCls = cls || domain; // use whichever is set (mutually exclusive)
    spellFilterCls = filterCls;
    vsSpellFilterCls = filterCls;
    const levels = getSelectedLevels();

    if (school) filtered = filtered.filter((s) => schoolFilterKey(s.school) === school);

    // Filter by class/domain + levels (keys: "Chierico" and "Cleric" are the same class, #35)
    filtered = filtered.filter((s) => spellMatchesClass(s, filterCls, levels));

    // Sort by level (lowest first within the selected class/domain)
    filtered.sort((a, b) => {
      const aLevels = parseSpellLevels(a.level);
      const bLevels = parseSpellLevels(b.level);
      const aMin = Math.min(...aLevels.map((l) => filterCls ? (l.key === filterCls ? l.lvl : 99) : l.lvl));
      const bMin = Math.min(...bLevels.map((l) => filterCls ? (l.key === filterCls ? l.lvl : 99) : l.lvl));
      if (aMin !== bMin) return aMin - bMin;
      return a.name.localeCompare(b.name);
    });
  } else if (currentTab === 'feats') {
    const type = document.getElementById('filter-type')?.value;
    if (type) filtered = filtered.filter((f) => f.type === type);
  } else if (currentTab === 'equipment') {
    const cat = document.getElementById('filter-category')?.value;
    if (cat) filtered = filtered.filter((e) => (e._category || e.category) === cat);
  } else if (currentTab === 'monsters') {
    const cr = document.getElementById('filter-cr')?.value;
    const mtype = document.getElementById('filter-mtype')?.value;
    if (cr) filtered = filtered.filter((m) => m.challenge_rating && crKey(m.challenge_rating) === cr);
    if (mtype) filtered = filtered.filter((m) => m.type && monsterBaseType(m.type) === mtype);
  } else if (currentTab === 'skills') {
    const cat = document.getElementById('filter-skill-category')?.value;
    const ability = document.getElementById('filter-ability')?.value;
    const trained = document.getElementById('filter-trained')?.checked;
    if (cat) filtered = filtered.filter((s) => s.category === cat);
    if (ability) filtered = filtered.filter((s) => s.key_ability === ability);
    if (trained) filtered = filtered.filter((s) => s.trained_only === true);
  } else if (currentTab === 'classes') {
    const classType = document.getElementById('filter-class-type')?.value;
    if (classType === 'prestige') filtered = filtered.filter((c) => c.is_prestige === 'True' || c.is_prestige === true);
    if (classType === 'base') filtered = filtered.filter((c) => c.is_prestige !== 'True' && c.is_prestige !== true);
  }

  // Sort non-spell tabs alphabetically by (translated) name
  if (currentTab !== 'spells') {
    filtered.sort((a, b) => a.name.localeCompare(b.name));
  }

  // Update count
  const countEl = document.getElementById('result-count');
  if (countEl) countEl.textContent = t('msg.results_count', { count: filtered.length });
  updateFilterCount();

  if (filtered.length === 0) {
    vsFilteredData = [];
    vsLastRange = null;
    resultsList.innerHTML = `<div class="no-results">${t('msg.no_results')}</div>`;
    return;
  }

  // Store filtered data for virtual scroll rendering
  vsFilteredData = filtered;
  vsCollapsedLevels.clear();  // reset collapsed state when filters change
  vsLastRange = null;
  resultsList._filtered = filtered;
  resultsList._searchQuery = q;

  // Build display map (interleave level headers for spells tab)
  vsDisplayMap = [];
  vsDataToDisplay = {};
  if (currentTab === 'spells') {
    // First pass: group items by level to get counts
    const levelGroups = [];
    let lastLevel = null;
    for (let i = 0; i < filtered.length; i++) {
      const lvl = getSpellSortLevel(filtered[i], spellFilterCls);
      if (lvl !== lastLevel) {
        levelGroups.push({ level: lvl, startIdx: i, count: 0 });
        lastLevel = lvl;
      }
      levelGroups[levelGroups.length - 1].count++;
    }
    // Second pass: build display map with collapse support
    let dataIdx = 0;
    for (const group of levelGroups) {
      const label = group.level === -1
        ? t('spell.no_level_header')
        : t('spell.level_header', { level: group.level });
      const collapsed = vsCollapsedLevels.has(group.level);
      vsDisplayMap.push({ type: 'header', label, level: group.level, count: group.count, collapsed });
      for (let j = 0; j < group.count; j++) {
        const i = group.startIdx + j;
        if (!collapsed) {
          vsDataToDisplay[i] = vsDisplayMap.length;
          vsDisplayMap.push({ type: 'item', dataIdx: i });
        }
      }
    }
  } else {
    for (let i = 0; i < filtered.length; i++) {
      vsDataToDisplay[i] = i;
      vsDisplayMap.push({ type: 'item', dataIdx: i });
    }
  }

  // Setup virtual scroll container
  vsComputePositions();
  resultsList.innerHTML = `<div class="vs-spacer" style="height:${vsTotalHeight}px;position:relative"></div>`;
  resultsList._vsSpacer = resultsList.querySelector('.vs-spacer');

  // Event delegation: single listener on spacer (never re-bound per render)
  resultsList._vsSpacer.addEventListener('click', vsHandleClick);

  // Remove old scroll listener, add new one
  resultsList.removeEventListener('scroll', vsOnScroll);
  resultsList.addEventListener('scroll', vsOnScroll);

  // Initial render of visible rows
  vsRenderVisible();
}

function vsOnScroll() {
  if (!vsRafPending) {
    vsRafPending = true;
    requestAnimationFrame(() => {
      vsRafPending = false;
      vsRenderVisible();
    });
  }
}

// Rebuild display map after collapse toggle (no re-filter needed)
function vsRebuildDisplayMap() {
  const filtered = vsFilteredData;
  if (!filtered.length) return;

  const q = resultsList._searchQuery || '';

  // Rebuild display map
  vsDisplayMap = [];
  vsDataToDisplay = {};
  let lastLevel = null;
  const levelGroups = [];
  for (let i = 0; i < filtered.length; i++) {
    const lvl = getSpellSortLevel(filtered[i], vsSpellFilterCls);
    if (lvl !== lastLevel) {
      levelGroups.push({ level: lvl, startIdx: i, count: 0 });
      lastLevel = lvl;
    }
    levelGroups[levelGroups.length - 1].count++;
  }
  for (const group of levelGroups) {
    const label = group.level === -1
      ? t('spell.no_level_header')
      : t('spell.level_header', { level: group.level });
    const collapsed = vsCollapsedLevels.has(group.level);
    vsDisplayMap.push({ type: 'header', label, level: group.level, count: group.count, collapsed });
    for (let j = 0; j < group.count; j++) {
      const i = group.startIdx + j;
      if (!collapsed) {
        vsDataToDisplay[i] = vsDisplayMap.length;
        vsDisplayMap.push({ type: 'item', dataIdx: i });
      }
    }
  }

  // Re-setup spacer height and re-render
  vsComputePositions();
  const spacer = resultsList._vsSpacer;
  spacer.style.height = vsTotalHeight + 'px';
  vsLastRange = null;
  vsRenderVisible();
}

function vsCreateRow(displayIdx, prepared, learned, q) {
  const entry = vsDisplayMap[displayIdx];
  const top = vsRowTops[displayIdx];
  const h = vsRowHeight(displayIdx);
  const div = document.createElement('div');
  div.dataset.index = String(displayIdx);

  // Level group header row
  if (entry.type === 'header') {
    div.className = `level-group-header${entry.collapsed ? ' collapsed' : ''}`;
    div.dataset.level = String(entry.level);
    div.setAttribute('style', `position:absolute;top:${top}px;left:0;right:0;height:${h}px;box-sizing:border-box`);
    div.innerHTML = `<button type="button" class="level-toggle-btn" aria-expanded="${entry.collapsed ? 'false' : 'true'}"><svg class="icon level-chevron" aria-hidden="true"><use href="#i-chev"/></svg><span class="level-name">${esc(entry.label)}</span><span class="level-count">${entry.count}</span></button>`;
    return div;
  }

  const item = vsFilteredData[entry.dataIdx];
  const meta = getMeta(item);
  let actionHtml = '';
  if (currentTab === 'spells') {
    const p = prepared[item.slug];
    if (p) {
      const free = Math.max(0, p.prepared - p.used);
      actionHtml = `<span class="prep-badge ${free === 0 ? 'exhausted' : ''}" title="${t('prep.free_badge_title')}">${free}/${p.prepared}</span>`
        + `<button class="prep-btn prep-btn-active" type="button" data-idx="${entry.dataIdx}" title="${t('btn.add_prep')}" aria-label="${t('btn.add_prep')}"><svg class="icon" aria-hidden="true"><use href="#i-plus"/></svg></button>`;
    } else {
      actionHtml = `<button class="prep-btn" type="button" data-idx="${entry.dataIdx}" title="${t('btn.prepare_spell')}" aria-label="${t('btn.prepare_spell')}"><svg class="icon" aria-hidden="true"><use href="#i-plus"/></svg></button>`;
    }
  } else if (currentTab === 'feats') {
    const isLearned = !!learned[item.slug];
    const label = isLearned ? t('btn.unlearn_feat') : t('btn.learn_feat');
    actionHtml = `<button class="learn-btn ${isLearned ? 'learn-btn-active' : ''}" type="button" data-idx="${entry.dataIdx}" title="${label}" aria-label="${label}" aria-pressed="${isLearned}"><svg class="icon" aria-hidden="true"><use href="#i-check"/></svg></button>`;
  }
  const isPrepared = currentTab === 'spells' && prepared[item.slug];
  const isLearned = currentTab === 'feats' && learned[item.slug];
  let tagHtml = '';
  if (currentTab === 'spells' && item.school) {
    tagHtml = `<span class="row-tag abbr" data-tip="school:${esc(item.school)}">${esc(schoolAbbr(item.school))}<span class="sr-only"> ${esc(item.school)}</span></span>`;
  } else if (currentTab === 'monsters' && item.challenge_rating) {
    // "Varies" and other words do not fit the 40px tag: "?" there, the full value is in the meta line
    const cr = String(item.challenge_rating);
    tagHtml = `<span class="row-tag abbr" data-tip="term:gs"><span class="sr-only">${t('meta.cr')} </span>${/^[\d/]{1,4}$/.test(cr) ? esc(cr) : '?'}</span>`;
  }
  const nameHtml = q ? highlightText(item.name, q) : esc(item.name);
  const sameName = item._name_en && item._name_en.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase() === item.name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const enNameHtml = item._name_en && !sameName ? `<span class="name-en" lang="en">${q ? highlightText(item._name_en, q) : esc(item._name_en)}</span>` : '';
  div.className = `result-item ${tagHtml ? 'has-tag' : ''} ${isPrepared ? 'is-prepared' : ''} ${isLearned ? 'is-learned' : ''}`.replace(/\s+/g, ' ').trim();
  div.dataset.dataIdx = entry.dataIdx;
  div.dataset.slug = item.slug || '';
  div.setAttribute('style', `position:absolute;top:${top}px;left:0;right:0;height:${VS_ROW_HEIGHT}px;box-sizing:border-box;--sc:${cardColor(item, currentTab)}`);
  div.innerHTML = `${tagHtml}<button type="button" class="result-text">
      <span class="name"><span class="name-text">${nameHtml}</span>${enNameHtml}</span>
      ${meta ? `<span class="meta">${esc(meta)}</span>` : ''}
    </button>
    <span class="row-source">${renderSourceBadge(item)}</span>
    ${actionHtml}`;
  return div;
}

function vsRenderVisible() {
  if (!vsDisplayMap.length) return;

  const scrollTop = resultsList.scrollTop;
  const viewportHeight = resultsList.clientHeight;

  let start = vsFindRowAtY(scrollTop) - VS_BUFFER;
  let end = vsFindRowAtY(scrollTop + viewportHeight) + 1 + VS_BUFFER;
  start = Math.max(0, start);
  end = Math.min(vsDisplayMap.length, end);

  // Skip if range hasn't changed
  if (vsLastRange && vsLastRange.start === start && vsLastRange.end === end) return;

  const oldStart = vsLastRange ? vsLastRange.start : -1;
  const oldEnd = vsLastRange ? vsLastRange.end : -1;
  vsLastRange = { start, end };

  const spacer = resultsList._vsSpacer;

  // Full rebuild on first render or large jumps (>50% of items changed)
  const overlap = Math.max(0, Math.min(oldEnd, end) - Math.max(oldStart, start));
  const oldCount = oldEnd - oldStart;
  const fullRebuild = oldStart < 0 || overlap < oldCount * 0.5;

  const prepared = currentTab === 'spells' ? loadPrepared() : {};
  const learned = currentTab === 'feats' ? loadLearned() : {};
  const q = resultsList._searchQuery || '';

  if (fullRebuild) {
    const frag = document.createDocumentFragment();
    for (let idx = start; idx < end; idx++) {
      frag.appendChild(vsCreateRow(idx, prepared, learned, q));
    }
    spacer.textContent = '';
    spacer.appendChild(frag);
    return;
  }

  // Incremental update: remove out-of-range nodes, add new ones
  const existing = spacer.children;
  // Remove nodes outside new range (iterate backwards to avoid index shifts)
  for (let i = existing.length - 1; i >= 0; i--) {
    const nodeIdx = parseInt(existing[i].dataset.index);
    if (nodeIdx < start || nodeIdx >= end) {
      existing[i].remove();
    }
  }

  // Build set of currently rendered indices
  const rendered = new Set();
  for (const child of spacer.children) {
    rendered.add(parseInt(child.dataset.index));
  }

  // Add missing rows
  const frag = document.createDocumentFragment();
  for (let idx = start; idx < end; idx++) {
    if (!rendered.has(idx)) {
      frag.appendChild(vsCreateRow(idx, prepared, learned, q));
    }
  }
  if (frag.childNodes.length) {
    spacer.appendChild(frag);
  }
}

// ── Event delegation for virtual scroll items ──
function vsHandleClick(e) {
  // Level group header click → toggle collapse
  const header = e.target.closest('.level-group-header');
  if (header && header.dataset.level !== undefined) {
    const level = parseInt(header.dataset.level);
    if (vsCollapsedLevels.has(level)) {
      vsCollapsedLevels.delete(level);
    } else {
      vsCollapsedLevels.add(level);
    }
    vsRebuildDisplayMap();
    const again = resultsList.querySelector(`.level-group-header[data-level="${level}"] button`);
    if (again) again.focus();
    return;
  }

  const prepBtn = e.target.closest('.prep-btn');
  if (prepBtn) {
    e.stopPropagation();
    const item = vsFilteredData[parseInt(prepBtn.dataset.idx)];
    if (item) { addPrepared(item); renderResults(); renderSidePanel(); refreshDetailActions(); }
    return;
  }
  const learnBtn = e.target.closest('.learn-btn');
  if (learnBtn) {
    e.stopPropagation();
    const item = vsFilteredData[parseInt(learnBtn.dataset.idx)];
    if (item) { toggleLearned(item); renderResults(); refreshDetailActions(); }
    return;
  }
  const row = e.target.closest('.result-item');
  if (row) {
    resultsList.querySelectorAll('.selected').forEach((s) => s.classList.remove('selected'));
    row.classList.add('selected');
    const item = vsFilteredData[parseInt(row.dataset.dataIdx)];
    if (item) showDetail(item);
  }
}

// ── Prepared spells tab ──────────────────────────────────────────────────

// ── Prepared spells: one component, two views ────────────────────────────
// The Prepared tab (phone) and the side panel (desktop) are the same component with the same actions:
// cast, slots, new day, edit (undo a use, prepared count, remove, clear all) and the undo message.
// The side panel is only the compact view of it.

// Prepared entries with name, school and level in the current language, sorted and grouped by level.
// quiet: load the spells without touching the results list (side panel).
async function preparedModel({ quiet = false } = {}) {
  const prepared = loadPrepared();
  let spells = dataCache[`spells_${getCurrentLang()}`];
  if (!spells && Object.keys(prepared).length) spells = await loadData('spells', { quiet });
  const spellMap = {};
  if (spells) spells.forEach((s) => { spellMap[s.slug] = s; });
  // Remove stale entries (renamed slugs, etc.), only when the spells really loaded
  if (spells && spells.length) {
    let cleaned = false;
    for (const key of Object.keys(prepared)) {
      const slug = prepared[key].slug || key;
      if (!spellMap[slug] || !prepared[key].prepared) { delete prepared[key]; cleaned = true; }
    }
    if (cleaned) savePrepared(prepared);
  }
  const entries = Object.values(prepared).filter((p) => p && p.prepared);
  prefetchDetails('spells', entries.map((p) => spellMap[p.slug]));  // their text stays readable without network
  entries.forEach((p) => {
    const sp = spellMap[p.slug];
    if (sp) { p.name = sp.name; p._name_en = sp._name_en || ''; p.school = sp.school || ''; p.level = sp.level || ''; }
  });
  // Sort by minimum spell level (ascending), then by name
  const minLevel = (p) => { const l = parseSpellLevels(p.level); return l.length ? Math.min(...l.map((x) => x.lvl)) : 99; };
  entries.sort((a, b) => minLevel(a) - minLevel(b) || String(a.name).localeCompare(String(b.name)));
  const groups = [];
  for (const p of entries) {
    const lvl = getSpellSortLevel(p);
    if (!groups.length || groups[groups.length - 1].level !== lvl) groups.push({ level: lvl, items: [] });
    groups[groups.length - 1].items.push(p);
  }
  const total = entries.reduce((a, p) => a + p.prepared, 0);
  const free = entries.reduce((a, p) => a + Math.max(0, p.prepared - p.used), 0);
  return { entries, groups, total, free };
}

function renderPreparedView(model, compact) {
  const { groups, total, free, entries } = model;
  let html = `<div class="prep-head">
    <p class="prep-sub">${freeLabel('prep.free_total', free, total)}</p>
    <div class="prep-actions">
      <button type="button" class="btn on-felt prep-new-day"${total ? '' : ' disabled'}><svg class="icon" aria-hidden="true"><use href="#i-dawn"/></svg>${t('prep.new_day')}</button>
      <button type="button" class="btn on-felt prep-edit-toggle" aria-pressed="${prepEditing}"${entries.length ? '' : ' disabled'}>${prepEditing ? t('prep.done') : t('prep.edit')}</button>
      ${prepEditing && entries.length ? `<button type="button" class="btn on-felt danger prep-clear">${t('btn.clear_prepared')}</button>` : ''}
    </div>
  </div>`;
  if (!entries.length) return html + `<p class="prep-empty">${t('msg.no_prepared')}</p>`;
  for (const group of groups) {
    const label = group.level === -1 ? t('spell.no_level_header') : t('spell.level_header', { level: group.level });
    const collapsed = prepCollapsedLevels.has(group.level);
    const gTotal = group.items.reduce((a, p) => a + p.prepared, 0);
    const gFree = group.items.reduce((a, p) => a + Math.max(0, p.prepared - p.used), 0);
    html += `<section class="prep-group${collapsed ? ' collapsed' : ''}">`
      + `<button type="button" class="level-group-header prep-group-header${collapsed ? ' collapsed' : ''}" data-prep-level="${group.level}" aria-expanded="${!collapsed}">`
      + `<svg class="icon level-chevron" aria-hidden="true"><use href="#i-chev"/></svg><span class="level-name">${esc(label)}</span><span class="level-count">${freeLabel('prep.level_free', gFree, gTotal)}</span></button>`;
    if (!collapsed) html += group.items.map((p) => renderPreparedItem(p, prepEditing, compact)).join('');
    html += `</section>`;
  }
  return html;
}

async function renderPreparedList() {
  const model = await preparedModel();
  const countEl = document.getElementById('result-count');
  if (countEl) countEl.textContent = t('msg.prepared_count', { count: model.entries.length });
  if (currentTab !== 'prepared') return;
  if (!model.entries.length) detailPanel.classList.add('hidden');
  resultsList.innerHTML = `<div class="prep-view">${renderPreparedView(model, false)}</div>`;
  bindPreparedView(resultsList);
}

// Everything that shows prepared spells, redrawn after a change in either view
function refreshPrepared() {
  if (currentTab === 'prepared') renderPreparedList();
  renderSidePanel();
  if (currentTab === 'spells') { vsLastRange = null; vsRenderVisible(); }
  refreshDetailActions();
}

// "1 slot libero" / "2 slot liberi": the singular has its own key
function freeLabel(key, free, total) {
  return t(free === 1 ? key + '_one' : key, { free, total });
}

// One prepared spell: name (opens the card), slots as pips (filled = free) with the count, "Cast",
// and in edit mode the controls
function renderPreparedItem(p, editing, compact) {
  const free = Math.max(0, p.prepared - p.used);
  const allUsed = free === 0;
  const color = getSchoolColor(p.school) || TAB_COLORS.spells;
  const pips = Array.from({ length: Math.min(p.prepared, 9) }, (_, i) =>
    `<i class="pip${i < free ? '' : ' used'}"></i>`).join('') + (p.prepared > 9 ? '<span class="pip-more">+</span>' : '');
  const slug = esc(p.slug);
  let html = `<div class="prepared-item ${allUsed ? 'all-used' : ''}${compact ? ' compact' : ''}" data-slug="${slug}" style="--sc:${color}">
    ${p.school ? `<span class="row-tag abbr" data-tip="school:${esc(p.school)}">${esc(schoolAbbr(p.school))}<span class="sr-only"> ${esc(p.school)}</span></span>` : '<span></span>'}
    <button type="button" class="prep-info" title="${esc(p.name)}">
      <span class="prep-name">${esc(p.name)}</span>${p._name_en && !compact ? `<span class="name-en" lang="en">${esc(p._name_en)}</span>` : ''}
    </button>
    <span class="slots" role="img" aria-label="${t('prep.slots_aria', { free, total: p.prepared })}"><span class="pips">${pips}</span><span class="slot-count" aria-hidden="true">${free}/${p.prepared}</span></span>
    ${allUsed
      ? `<span class="prep-spent">${t('prep.spent')}</span>`
      : `<button type="button" class="cast-btn use-plus" data-slug="${slug}">${t('prep.cast')}</button>`}`;
  if (editing) {
    html += `<div class="prep-controls">
        <button type="button" class="counter-btn use-minus" data-slug="${slug}" ${p.used ? '' : 'disabled'}><svg class="icon" aria-hidden="true"><use href="#i-undo"/></svg><span class="btn-label">${t('btn.undo_use')}</span></button>
        <span class="prep-adjust">
          <button type="button" class="counter-btn prep-minus" data-slug="${slug}" aria-label="${t('btn.less_prepared')}">−</button>
          <span class="prep-usage">${p.prepared} ${t(p.prepared === 1 ? 'prep.prepared_label_one' : 'prep.prepared_label')}</span>
          <button type="button" class="counter-btn prep-plus" data-slug="${slug}" aria-label="${t('btn.more_prepared')}">+</button>
        </span>
        <button type="button" class="remove-btn" data-slug="${slug}"><svg class="icon" aria-hidden="true"><use href="#i-x"/></svg><span class="btn-label">${t('btn.remove')}</span></button>
      </div>`;
  }
  html += `</div>`;
  return html;
}

// Events of one view of the component; every change redraws both views
function bindPreparedView(root) {
  // the name as shown (current language), else the one saved when the spell was prepared
  const nameOf = (slug) => {
    const shown = root.querySelector(`[data-slug="${CSS.escape(slug)}"] .prep-name`);
    if (shown) return shown.textContent;
    const p = loadPrepared()[slug];
    return p ? p.name : slug;
  };
  const on = (sel, fn) => root.querySelectorAll(sel).forEach((el) => el.addEventListener('click', () => fn(el)));
  const withUndo = (message, before) => showUndoToast(message, () => { savePrepared(before); refreshPrepared(); });

  on('.prep-info', async (el) => {
    const slug = el.closest('[data-slug]').dataset.slug;
    const spells = await loadData('spells', { quiet: true });
    const spell = spells && spells.find((s) => s.slug === slug);
    if (spell) showDetail(spell, 'spells');
  });
  on('.use-plus', (btn) => {
    const before = loadPrepared();
    updatePreparedCount(btn.dataset.slug, 'used', 1);
    refreshPrepared();
    withUndo(t('toast.cast', { name: nameOf(btn.dataset.slug) }), before);
  });
  on('.use-minus', (btn) => { updatePreparedCount(btn.dataset.slug, 'used', -1); refreshPrepared(); });
  on('.prep-plus', (btn) => { updatePreparedCount(btn.dataset.slug, 'prepared', 1); refreshPrepared(); });
  on('.prep-minus', (btn) => {
    const before = loadPrepared();
    const name = nameOf(btn.dataset.slug);
    if (before[btn.dataset.slug] && before[btn.dataset.slug].prepared <= 1) {
      removePrepared(btn.dataset.slug);
      withUndo(t('toast.removed', { name }), before);
    } else {
      updatePreparedCount(btn.dataset.slug, 'prepared', -1);
    }
    refreshPrepared();
  });
  on('.remove-btn', (btn) => {
    const before = loadPrepared();
    const name = nameOf(btn.dataset.slug);
    removePrepared(btn.dataset.slug);
    refreshPrepared();
    withUndo(t('toast.removed', { name }), before);
  });
  on('.prep-new-day', () => {
    const before = loadPrepared();
    const p = loadPrepared();
    Object.values(p).forEach((e) => { e.used = 0; });
    savePrepared(p);
    refreshPrepared();
    withUndo(t('toast.new_day'), before);
  });
  on('.prep-clear', () => {
    if (!confirm(t('msg.confirm_clear'))) return;
    const before = loadPrepared();
    savePrepared({});
    prepEditing = false;
    document.body.classList.remove('prep-editing');
    refreshPrepared();
    withUndo(t('toast.cleared'), before);
  });
  on('.prep-edit-toggle', () => {
    prepEditing = !prepEditing;
    document.body.classList.toggle('prep-editing', prepEditing);
    refreshPrepared();
  });
  on('.level-group-header[data-prep-level]', (hdr) => {
    const level = parseInt(hdr.dataset.prepLevel);
    if (prepCollapsedLevels.has(level)) prepCollapsedLevels.delete(level); else prepCollapsedLevels.add(level);
    refreshPrepared();
  });
}

// ── Learned feats tab ─────────────────────────────────────────────────────

async function renderLearnedList() {
  const learned = loadLearned();
  const entries = Object.values(learned);

  const countEl = document.getElementById('result-count');
  if (countEl) countEl.textContent = t('msg.learned_count', { count: entries.length });

  if (entries.length === 0) {
    resultsList.innerHTML = `<div class="no-results">${t('msg.no_learned')}</div>`;
    detailPanel.classList.add('hidden');
    return;
  }

  // Resolve names in current language
  const feats = await loadData('feats');
  const nameMap = {};
  const enNameMap = {};
  if (feats) feats.forEach((f) => { nameMap[f.slug] = f.name; enNameMap[f.slug] = f._name_en || ''; });
  if (feats) prefetchDetails('feats', feats.filter((f) => learned[f.slug]));
  entries.forEach((l) => { l.name = nameMap[l.slug] || l.name; l._name_en = enNameMap[l.slug] || ''; });

  // Sort by name
  entries.sort((a, b) => a.name.localeCompare(b.name));

  resultsList.innerHTML = entries.map((l) => {
    return `<div class="result-item learned-item" data-slug="${esc(l.slug)}" style="--sc:${TAB_COLORS.feats}">
      <button type="button" class="learned-name"><span class="name-text">${esc(l.name)}</span>${l._name_en ? `<span class="name-en" lang="en">${esc(l._name_en)}</span>` : ''}</button>
      <button type="button" class="remove-btn" data-slug="${esc(l.slug)}" title="${t('btn.remove')}" aria-label="${t('btn.remove')}"><svg class="icon" aria-hidden="true"><use href="#i-x"/></svg></button>
    </div>`;
  }).join('');

  // Click name to show detail
  resultsList.querySelectorAll('.learned-name').forEach((el) => {
    el.addEventListener('click', async () => {
      const slug = el.parentElement.dataset.slug;
      const feats = await loadData('feats');
      if (!feats) return;
      const feat = feats.find((f) => f.slug === slug);
      if (feat) showDetail(feat, 'feats');
    });
  });

  // Remove buttons
  resultsList.querySelectorAll('.remove-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const before = loadLearned();
      const name = (before[btn.dataset.slug] || {}).name || btn.dataset.slug;
      removeLearned(btn.dataset.slug);
      renderLearnedList();
      refreshDetailActions();
      showUndoToast(t('toast.removed', { name }), () => { saveLearned(before); renderLearnedList(); refreshDetailActions(); });
    });
  });
}

function getMeta(item) {
  switch (currentTab) {
    case 'spells':
      return [item.school, item.level].filter(Boolean).join(' · ');
    case 'feats':
      return item.type || '';
    case 'skills':
      if (item.category === 'skill_trick') return t('meta.skill_trick');
      return [item.key_ability && abilityLabel(item.key_ability), item.trained_only ? t('meta.trained') : ''].filter(Boolean).join(' ');
    case 'classes': {
      const parts = [];
      if (item.is_prestige === 'True' || item.is_prestige === true) parts.push(t('detail.class.prestige'));
      if (item.hit_die) parts.push(item.hit_die);
      return parts.join(' · ');
    }
    case 'races':
      return item.size || '';
    case 'equipment': {
      const cat = item._category || item.category || '';
      return cat === 'weapon' ? t('cat.weapon') : cat === 'armor' ? t('cat.armor') : cat === 'goods' ? t('cat.goods_short') : cat;
    }
    case 'monsters':
      return [item.type, item.challenge_rating ? `${t('meta.cr')} ${item.challenge_rating}` : ''].filter(Boolean).join(' · ');
    case 'rules':
      return '';
    default:
      return '';
  }
}

// ── Detail view ──────────────────────────────────────────────────────────

const TAB_LABEL_KEYS = {
  spells: 'tab.spells', prepared: 'tab.prepared', feats: 'tab.feats', learned: 'tab.learned',
  skills: 'tab.skills', classes: 'tab.classes', races: 'tab.races', equipment: 'tab.equipment',
  monsters: 'tab.monsters', rules: 'tab.rules', 'translation-status': 'tab.translation_status',
};
let detailItem = null;      // item shown in the detail panel
let detailTab = null;       // its section (spells, feats, ...)
let detailSeq = 0;          // bumped at every open/close: a piece arriving late does not reopen an old entry
let detailDepth = 0;        // history entries added since the detail opened (1 + one per link followed)

function showDetail(item, overrideTab, { push = false, fromHistory = false } = {}) {
  const tab = overrideTab || currentTab;
  const wasHidden = detailPanel.classList.contains('hidden');
  const seq = ++detailSeq;
  // An index entry has only the list fields: show its title at once, the rest when its piece arrives
  const partial = item._k !== undefined;
  if (partial) {
    loadFullItem(item, tab).then((full) => {
      if (seq !== detailSeq) return;
      if (full) { showDetail(full, overrideTab, { fromHistory: true }); return; }  // same entry: address already written
      const wait = detailPanel.querySelector('.detail-wait');
      if (wait) wait.innerHTML = t(navigator.onLine === false ? 'msg.detail_offline' : 'msg.detail_error');
    });
  }
  detailItem = item;
  detailTab = tab;
  detailPanel.classList.remove('hidden');
  detailPanel.dataset.activeSlug = item.slug || '';
  detailPanel.setAttribute('role', 'region');
  detailPanel.setAttribute('aria-label', item.name || '');
  // the back label names the list the user came from
  const backLabel = t(TAB_LABEL_KEYS[currentTab] || TAB_LABEL_KEYS[tab]);
  detailPanel.innerHTML = `<div class="detail-head">
      <button type="button" class="detail-back"><svg class="icon" aria-hidden="true"><use href="#i-back"/></svg><span>${esc(backLabel)}</span></button>
      <span class="detail-head-title">${esc(item.name)}</span>
      <span class="detail-actions"></span>
      <button type="button" class="btn on-felt detail-copy" title="${t('detail.copy_link_title')}">${t('detail.copy_link')}</button>
      <button type="button" class="detail-close" aria-label="${t('detail.close')}" title="${t('detail.close')}"><svg class="icon" aria-hidden="true"><use href="#i-x"/></svg></button>
    </div>
    <div class="detail-body"><article class="card" style="--sc:${cardColor(item, tab)}">${partial
      ? `${renderDetailTitle(item)}<p class="loading detail-wait" role="status">${t('msg.loading')}</p>`
      : renderDetail(item, tab)}</article><aside class="text-index-slot"></aside></div>`;
  // a text still in English says so (with lang="en" for screen readers)
  if (getCurrentLang() !== 'en' && item.language === 'en') {
    detailPanel.querySelectorAll('.desc-html').forEach((d, i) => {
      d.setAttribute('lang', 'en');
      if (i === 0) d.insertAdjacentHTML('beforebegin', `<p class="lang-note">${t('detail.english_note')}</p>`);
    });
  }
  // a text from the machine translation says so (#32): data/i18n/it-machine/, not reviewed yet
  if (getCurrentLang() === 'it' && (item._machine_fields || []).some((f) => f !== 'name')) {
    const note = `<p class="lang-note machine-note" title="${esc(item._machine_model || '')}">${t('detail.machine_note')}</p>`;
    const firstText = detailPanel.querySelector('.desc-html');
    if (firstText) firstText.insertAdjacentHTML('beforebegin', note);
    else detailPanel.querySelector('.card').insertAdjacentHTML('afterbegin', note);
  }
  splitCard(detailPanel.querySelector('.card'));
  if (typeof decorateTables === 'function') {
    decorateTables(detailPanel.querySelector('.card'), { label: t('table.label'), yes: t('common.yes'), no: t('common.no') });
  }
  markAbilityTypes(detailPanel.querySelector('.card'));
  focusableAbbrs(detailPanel.querySelector('.card'));
  refreshTextIndex();
  refreshDetailActions();
  detailPanel.querySelector('.detail-close').addEventListener('click', () => closeDetail());
  detailPanel.querySelector('.detail-back').addEventListener('click', () => closeDetail());
  detailPanel.querySelector('.detail-copy').addEventListener('click', copyDetailLink);
  detailPanel.scrollTop = 0;
  // The entry has its own address (#/mostri/troll); the phone's Back button closes the detail instead of leaving the app.
  // A link to another entry (push) always adds a history entry: Back returns to the previous one. Picking another row
  // while the detail is open replaces the current entry. Following the address (fromHistory) never writes it.
  if (!fromHistory) {
    const h = buildHash(tab, item.slug);
    const inDetail = !!(history.state && history.state.cbDetail);
    const state = (d) => ({ cbDetail: true, cat: tab, slug: item.slug, depth: d });
    if (push || (!inDetail && location.hash !== h)) {
      detailDepth = (inDetail ? history.state.depth || 1 : 0) + 1;
      history.pushState(state(detailDepth), '', h);
    } else if (inDetail) {
      history.replaceState(state(detailDepth || 1), '', h);
    }
  }
  linkDetailRefs();
  // On the phone the detail replaces the list: start at the top, focus the back button
  if (window.matchMedia('(max-width: 959px)').matches) {
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (wasHidden) detailPanel.querySelector('.detail-back').focus({ preventScroll: true });
  }
}

// Card in two parts: data (band, fields, stat block) and text (description, English rules, citation).
// On a narrow screen they stack in that order; on a wide one (CSS container query) they sit side by side.
function splitCard(card) {
  if (!card) return;
  const side = document.createElement('div');
  side.className = 'card-side';
  const main = document.createElement('div');
  main.className = 'card-main';
  const toMain = (el) => el.matches('.desc-html, .lang-note, .spell-summary, .english-text, .source-footer');
  [...card.children].forEach((el) => (toMain(el) ? main : side).appendChild(el));
  card.appendChild(side);
  if (main.children.length) card.appendChild(main);
  card.classList.toggle('card--split', !!main.querySelector('.desc-html'));
}

// Side index of the open card (frontend/text-index.js): titles of the text, current section highlighted.
// Built when the setting is on; CSS shows it only when the detail is wide enough.
let textIndex = null;
function refreshTextIndex() {
  if (textIndex) { textIndex.destroy(); textIndex = null; }
  const body = detailPanel.querySelector('.detail-body');
  if (!body) return;
  body.classList.remove('has-index');
  if (detailPanel.classList.contains('hidden') || !loadSettings().toc || typeof createTextIndex !== 'function') return;
  const card = body.querySelector('.card');
  textIndex = createTextIndex({
    content: card.querySelector('.card-main') || card,
    scrollRoot: detailPanel,
    mount: body.querySelector('.text-index-slot'),
    minEntries: 2,
    offset: 72,
    label: t('index.label'),
    top: detailItem ? detailItem.name : '',
  });
  if (textIndex) body.classList.add('has-index');
}

// Buttons in the detail head: "Prepare" for spells, "Learned" for feats
function refreshDetailActions() {
  const box = detailPanel.querySelector('.detail-actions');
  if (!box || !detailItem) return;
  if (detailTab === 'spells') {
    const p = loadPrepared()[detailItem.slug];
    const n = p ? `<span class="btn-count">${Math.max(0, p.prepared - p.used)}/${p.prepared}</span>` : '';
    box.innerHTML = `<button type="button" class="btn primary detail-prepare" title="${t('btn.add_prep')}"><svg class="icon" aria-hidden="true"><use href="#i-plus"/></svg>${t('detail.prepare')}${n}</button>`;
    box.querySelector('.detail-prepare').addEventListener('click', () => {
      addPrepared(detailItem);
      refreshPrepared();
    });
  } else if (detailTab === 'feats') {
    const on = !!loadLearned()[detailItem.slug];
    box.innerHTML = `<button type="button" class="btn ${on ? 'primary' : ''} detail-learn" aria-pressed="${on}"><svg class="icon" aria-hidden="true"><use href="#i-check"/></svg>${on ? t('btn.unlearn_feat') : t('btn.learn_feat')}</button>`;
    box.querySelector('.detail-learn').addEventListener('click', () => {
      toggleLearned(detailItem);
      refreshDetailActions();
      if (currentTab === 'feats') { vsLastRange = null; vsRenderVisible(); }
      if (currentTab === 'learned') renderLearnedList();
    });
  } else {
    box.innerHTML = '';
  }
}

function closeDetail({ viaHistory = false } = {}) {
  const wasOpen = !detailPanel.classList.contains('hidden');
  detailPanel.classList.add('hidden');
  detailSeq++;
  detailItem = null;
  detailTab = null;
  if (!viaHistory) {
    if (history.state && history.state.cbDetail) history.go(-(history.state.depth || 1));
    else if (wasOpen && parseHash(location.hash)?.slug) history.replaceState(null, '', buildHash(currentTab));
  }
  if (!wasOpen) return;
  // After closing on the phone the list is visible again: vsRenderVisible may have been a no-op while hidden.
  vsLastRange = null;
  requestAnimationFrame(() => {
    vsRenderVisible();
    const sel = resultsList.querySelector('.result-item.selected .result-text');
    if (sel) sel.focus({ preventScroll: true });
  });
}

// "Copia link": the address of the open entry, built from the page address without its hash
function copyDetailLink() {
  if (!detailItem) return;
  const url = location.href.split('#')[0] + buildHash(detailTab, detailItem.slug);
  const done = () => showUndoToast(t('toast.link_copied'));
  const failed = () => showUndoToast(t('toast.link_failed', { url }));
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(url).then(done, failed);
    return;
  }
  const ta = document.createElement('textarea');
  ta.value = url;
  ta.setAttribute('readonly', '');
  ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
  ta.remove();
  (ok ? done : failed)();
}

function renderDetail(item, tab) {
  switch (tab || currentTab) {
    case 'spells': return renderSpell(item);
    case 'feats': return renderFeat(item);
    case 'skills': return renderSkill(item);
    case 'classes': return renderClass(item);
    case 'races': return renderRace(item);
    case 'equipment': return renderEquipment(item);
    case 'monsters': return renderMonster(item);
    case 'rules': return renderRules(item);
    default: return renderDetailTitle(item);
  }
}

// The overlay translates desc_html only: the structured English fields would hide it.
function hasItalianText(item) {
  return item.language === 'it' && !!item.desc_html;
}

// The description shown is a translation, even if a table in it is still English ('mixed').
function hasTranslatedText(item) {
  return (item.language === 'it' || item.language === 'mixed') && !!item.desc_html;
}

function renderSpell(s) {
  const fields = [
    [t('detail.spell.school'), [s.school, s.subschool ? `(${s.subschool})` : '', s.descriptor ? `[${s.descriptor}]` : ''].filter(Boolean).join(' ')],
    [t('detail.spell.level'), s.level],
    [t('detail.spell.components'), s.components],
    [t('detail.spell.casting_time'), s.casting_time],
    [t('detail.spell.range'), s.range],
    [t('detail.spell.target'), s.target_area_effect],
    [t('detail.spell.duration'), s.duration],
    [t('detail.spell.saving_throw'), s.saving_throw],
    [t('detail.spell.spell_resistance'), s.spell_resistance],
  ];
  let html = renderDetailTitle(s) + renderFields(fields);
  // Show short_description as summary line (it only exists in English): not above a translated text
  if (s.short_description && !hasTranslatedText(s)) {
    html += `<div class="spell-summary"><em>${esc(s.short_description)}</em></div>`;
  }
  // Show summary if no full description
  if (!s.desc_html && s.summary_it) {
    html += `<div class="desc-html"><p><em>${esc(s.summary_it)}</em></p></div>`;
  } else {
    html += renderDesc(s.desc_html);
  }
  html += renderSourceFooter(s);
  return html;
}

function renderFeat(f) {
  const italian = hasItalianText(f);
  const type = [[t('detail.feat.type'), f.type]];
  const rules = [
    [t('detail.feat.prerequisites'), f.prerequisites],
    [t('detail.feat.benefit'), f.benefit],
    [t('detail.feat.normal'), f.normal],
    [t('detail.feat.special'), f.special],
  ];
  const fields = italian ? type : [...type, ...rules];
  if (f.required_for && f.required_for.length) {
    fields.push([t('detail.feat.required_for'), f.required_for.join(', ')]);
  }
  let html = renderDetailTitle(f) + renderFields(fields);
  // Only show desc_html if structured fields are absent (avoids duplication)
  if ((italian || !f.benefit) && f.desc_html) html += renderDesc(f.desc_html);
  // The Italian text can be shorter than the English one: keep the English rules, folded
  const englishRules = italian ? renderFields(rules) : '';
  if (englishRules) html += `<details class="english-text"><summary>${t('detail.english_text')}</summary>${englishRules}</details>`;
  html += renderSourceFooter(f);
  return html;
}

function renderSkill(s) {
  if (s.category === 'skill_trick') {
    let html = renderDetailTitle(s) + renderDesc(s.desc_html);
    html += renderSourceFooter(s);
    return html;
  }
  // Regular skill
  const fields = [
    [t('detail.skill.key_ability'), s.key_ability && abilityLabel(s.key_ability)],
    [t('detail.skill.trained_only'), s.trained_only ? t('common.yes') : t('common.no')],
    [t('detail.skill.armor_check_penalty'), s.armor_check_penalty ? t('common.yes') : t('common.no')],
  ];
  let html = renderDetailTitle(s) + renderFields(fields);
  // Skill sections
  const sections = [
    ['check', t('detail.skill.check')],
    ['action', t('detail.skill.action')],
    ['try_again', t('detail.skill.try_again')],
    ['special', t('detail.skill.special')],
    ['synergy', t('detail.skill.synergy')],
    ['restriction', t('detail.skill.restriction')],
    ['untrained', t('detail.skill.untrained')],
  ];
  for (const [key, label] of sections) {
    if (s[key]) {
      html += `<div class="desc-html"><h4>${esc(label)}</h4>${closeHtml(s[key])}</div>`;
    }
  }
  if (s.desc_html) html += renderDesc(s.desc_html);
  html += renderSourceFooter(s);
  return html;
}

function renderClass(c) {
  const fields = [
    [t('detail.class.hit_die'), c.hit_die],
    [t('detail.class.alignment'), c.alignment],
  ];
  if (c.is_prestige === 'True' || c.is_prestige === true) {
    fields.unshift([t('filter.all_types'), t('detail.class.prestige')]);
  }
  if (c.skill_points) fields.push([t('detail.class.skill_points'), c.skill_points]);
  if (c.class_skills) {
    const skills = Array.isArray(c.class_skills) ? c.class_skills.join(', ') : c.class_skills;
    fields.push([t('detail.class.class_skills'), skills]);
  }
  let html = renderDetailTitle(c) + renderFields(fields);
  if (c.table_html) {
    html += `<div class="desc-html">${closeHtml(c.table_html)}</div>`;
  }
  html += renderDesc(c.desc_html);
  html += renderSourceFooter(c);
  return html;
}

function renderRace(r) {
  const fields = [];
  if (r.size) fields.push([t('detail.race.size'), r.size]);
  if (r.speed) fields.push([t('detail.race.speed'), r.speed]);
  if (r.ability_adjustments) fields.push([t('detail.race.ability_adj'), r.ability_adjustments]);
  if (r.level_adjustment) fields.push([t('detail.race.level_adj'), r.level_adjustment]);
  let html = renderDetailTitle(r) + renderFields(fields);
  // the dndtools texts already list the traits under "Racial Traits": do not show them twice
  const plain = (h) => String(h || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  const inText = r.traits && r.traits.length && plain(r.desc_html).includes(plain(r.traits[0]).trim().slice(0, 30));
  if (r.traits && r.traits.length && !inText) {
    html += '<div class="desc-html"><ul>';
    html += r.traits.map((tr) => `<li>${closeHtml(tr)}</li>`).join('');
    html += '</ul></div>';
  }
  html += renderDesc(r.desc_html);
  html += renderSourceFooter(r);
  return html;
}

function renderEquipment(e) {
  let html = renderDetailTitle(e);
  const cat = e._category || e.category || '';
  const catLabel = cat === 'weapon' ? t('cat.weapon') : cat === 'armor' ? t('cat.armor') : cat === 'goods' ? t('cat.goods') : cat;

  const skip = new Set(['name', 'slug', '_category', 'category', 'desc_html', 'source']);
  const entries = Object.entries(e).filter(([k]) => !skip.has(k) && !k.startsWith('_'));
  // the data keys are English column names: show the Italian label when there is one
  const label = (key) => (hasText('equip.' + key) ? t('equip.' + key) : key);
  html += renderFields([[t('detail.equip.category'), catLabel], ...entries.filter(([, v]) => v).map(([k, v]) => [label(k), String(v)])]);
  return html;
}

// Monster stat block: combat numbers first and large, then attacks, abilities, the rest folded.
// Every value comes from the data as written; a field that does not parse is shown whole.
function renderMonster(m) {
  const num = (s) => { const x = String(s || '').match(/^\s*([+\-–]?\d+)/); return x ? x[1].replace('–', '−') : ''; };
  const cells = [];
  const cell = (label, value, sub, tip) => {
    if (!value) return;
    const dt = tip ? `<abbr class="abbr" data-tip="term:${tip}">${esc(label)}</abbr>` : esc(label);
    cells.push(`<div class="stat"><dt>${dt}</dt><dd>${esc(value)}</dd>${sub ? `<span class="sub">${esc(sub)}</span>` : ''}</div>`);
  };
  const used = new Set(['type']);  // the type is in the card band
  // Armour class: "16 (–1 size, +2 Dex, +5 natural), touch 11, flat-footed 14"
  const ac = num(m.armor_class);
  if (ac) { cell(t('mon.ac'), ac, String(m.armor_class).replace(/^\s*[+\-–]?\d+\s*/, ''), 'ca'); used.add('armor_class'); }
  // Hit points: "6d8+36 (63 hp)"
  const hp = String(m.hit_dice || '').match(/\((\d+)\s*(?:hp|pf)\)/i);
  if (hp) { cell(t('mon.hp'), hp[1], String(m.hit_dice).replace(/\s*\(.*$/, ''), 'pf'); used.add('hit_dice'); }
  if (m.initiative && String(m.initiative).length <= 12) { cell(t('mon.init'), m.initiative, '', 'init'); used.add('initiative'); }
  if (m.speed) {
    const sp = String(m.speed).match(/^\s*([^,(]+?)\s*(?:\(([^)]*)\))?\s*(?:,(.*))?$/);
    if (sp) { cell(t('mon.speed'), sp[1], [sp[2], sp[3]].filter(Boolean).join(' · ').trim()); used.add('speed'); }
  }
  // Saves: "Fort +11, Ref +4, Will +3" ("Temp +11, Rifl +4, Vol +3" in the Italian overlay)
  const sv = String(m.saves || '');
  const fort = sv.match(/\b(?:Fort|Temp)\s*([+\-–]?\d+)/i), ref = sv.match(/\b(?:Ref|Rifl)\s*([+\-–]?\d+)/i), will = sv.match(/\b(?:Will|Vol)\s*([+\-–]?\d+)/i);
  if (fort && ref && will) {
    cell(t('mon.fort'), fort[1].replace('–', '−'), '', 'fort'); cell(t('mon.ref'), ref[1].replace('–', '−'), '', 'ref'); cell(t('mon.will'), will[1].replace('–', '−'), '', 'will');
    used.add('saves');
  }
  // Base attack / grapple: "+4/+14"
  const bg = String(m.base_attack_grapple || '').match(/^\s*([+\-–]?\d+)\s*\/\s*([+\-–]?\d+)\s*$/);
  if (bg) { cell(t('mon.grapple'), bg[2].replace('–', '−'), `${t('mon.bab')} ${bg[1].replace('–', '−')}`, 'grapple'); used.add('base_attack_grapple'); }

  let html = renderDetailTitle(m);
  if (cells.length) html += `<dl class="stats combat">${cells.join('')}</dl>`;

  const attacks = [
    [t('detail.monster.full_attack'), m.full_attack],
    [t('detail.monster.attack'), m.full_attack && m.full_attack === m.attack ? '' : m.attack],
    [t('detail.monster.special_attacks'), m.special_attacks],
    [t('detail.monster.special_qualities'), m.special_qualities],
    [t('detail.monster.space_reach'), m.space_reach],
  ].filter(([, v]) => v);
  ['full_attack', 'attack', 'special_attacks', 'special_qualities', 'space_reach'].forEach((k) => used.add(k));
  if (attacks.length) {
    html += `<div class="attacks">${attacks.map(([l, v]) => `<p class="atk"><b>${esc(l)}</b> ${escAllowInline(String(v))}</p>`).join('')}</div>`;
  }

  // Abilities: "Str 23, Dex 14, Con 23, Int 6, Wis 9, Cha 6" (For, Des, Cos, Int, Sag, Car in the Italian overlay)
  const abKeys = [['Str|For', 'abil.str', 'str'], ['Dex|Des', 'abil.dex', 'dex'], ['Con|Cos', 'abil.con', 'con'], ['Int', 'abil.int', 'int'], ['Wis|Sag', 'abil.wis', 'wis'], ['Cha|Car', 'abil.cha', 'cha']];
  const ab = abKeys.map(([k, key, tip]) => {
    const x = String(m.abilities || '').match(new RegExp(`\\b(?:${k})\\s*([\\d—–-]+)`, 'i'));
    return x ? [t(key), x[1], tip] : null;
  });
  if (ab.every(Boolean)) {
    html += `<dl class="abil">${ab.map(([l, v, tip]) => {
      const n = parseInt(v, 10);
      const mod = isNaN(n) ? '' : (n >= 10 ? '+' : '−') + Math.abs(Math.floor((n - 10) / 2));
      return `<div><dt><abbr class="abbr" data-tip="term:${tip}">${esc(l)}</abbr></dt><dd>${esc(v)}${mod ? ` <span>${mod}</span>` : ''}</dd></div>`;
    }).join('')}</dl>`;
    used.add('abilities');
  }

  // Everything not shown above, in the original order, folded
  const rest = [
    ['type', t('detail.monster.type'), m.type],
    ['hit_dice', t('detail.monster.hit_dice'), m.hit_dice],
    ['initiative', t('detail.monster.initiative'), m.initiative],
    ['speed', t('detail.monster.speed'), m.speed],
    ['armor_class', t('detail.monster.armor_class'), m.armor_class],
    ['base_attack_grapple', t('detail.monster.base_attack'), m.base_attack_grapple],
    ['saves', t('detail.monster.saves'), m.saves],
    ['abilities', t('detail.monster.abilities'), m.abilities],
    ['skills', t('detail.monster.skills'), m.skills],
    ['feats', t('detail.monster.feats'), m.feats],
    ['environment', t('detail.monster.environment'), m.environment],
    ['organization', t('detail.monster.organization'), m.organization],
    ['challenge_rating', t('detail.monster.cr'), m.challenge_rating],
    ['treasure', t('detail.monster.treasure'), m.treasure],
    ['alignment', t('detail.monster.alignment'), m.alignment],
    ['advancement', t('detail.monster.advancement'), m.advancement],
    ['level_adjustment', t('detail.monster.level_adjustment'), m.level_adjustment],
  ];
  // fields that did not fit the combat box stay visible; the others are folded
  const visible = rest.filter(([k, , v]) => v && !used.has(k) && ['type', 'hit_dice', 'initiative', 'speed', 'armor_class', 'base_attack_grapple', 'saves', 'abilities'].includes(k));
  const folded = rest.filter(([k, , v]) => v && !used.has(k) && !visible.some(([vk]) => vk === k));
  if (visible.length) html += renderFields(visible.map(([, l, v]) => [l, v]));
  if (folded.length) {
    html += `<details class="more"><summary>${t('mon.more')}<svg class="icon" aria-hidden="true"><use href="#i-chev"/></svg></summary>${renderFields(folded.map(([, l, v]) => [l, v]))}</details>`;
  }
  html += renderDesc(m.desc_html);
  html += renderSourceFooter(m);
  return html;
}

function renderRules(r) {
  return renderDetailTitle(r) + renderDesc(r.desc_html);
}

// ── Detail title with EN subtitle ────────────────────────────────────────

// Card band: kind (school or type, written out), name, English name, source badge, and a token with
// the spell level or the challenge rating. Self-contained: the tests run it on its own.
function renderDetailTitle(item) {
  const kind = [item.school, item.subschool ? `(${item.subschool})` : '', item.descriptor ? `[${item.descriptor}]` : '']
    .filter(Boolean).join(' ') || item.type || '';
  let token = '';
  if (item.challenge_rating) {
    const long = String(item.challenge_rating).length > 3 ? ' long' : '';  // "Varies", "1/10"
    token = `<div class="token abbr" data-tip="term:gs"><span class="token-n${long}">${esc(String(item.challenge_rating))}</span><span class="token-l">${t('token.cr')}</span></div>`;
  } else if (item.school && item.level) {
    const lv = [...new Set((String(item.level).match(/\d+/g) || []).map(Number))].sort((a, b) => a - b);
    if (lv.length) {
      const n = lv.length === 1 ? String(lv[0]) : `${lv[0]}–${lv[lv.length - 1]}`;
      token = `<div class="token abbr" data-tip="term:lvl"><span class="token-n">${n}</span><span class="token-l">${t('token.level')}</span></div>`;
    }
  }
  let html = `<header class="band${token ? ' has-token' : ''}">`;
  if (kind) html += `<p class="band-kind">${esc(kind)}</p>`;
  html += `<h2>${esc(item.name)}${renderSourceBadge(item)}</h2>`;
  const fold = (x) => String(x || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  if (item._name_en && fold(item._name_en) !== fold(item.name)) {
    html += `<div class="detail-name-en" lang="en">${esc(item._name_en)}</div>`;
  }
  html += token + '</header>';
  return html;
}

// ── Source badge ─────────────────────────────────────────────────────────

function resolveSourceAbbr(item) {
  // Returns { key, label }: the catalog abbreviation (data/sources.json) of the entry's manual, found like the
  // manual filter does (source key, slug of the English name "dragons-of-faerun", source_book, book_id).
  const key = itemBookKey(item);
  if (key) {
    const src = sourcesData[key];
    return { key, label: src['abbreviation_' + getCurrentLang()] || src.abbreviation || key };
  }
  // Not in the catalog: a readable name, never a raw slug nor invented initials
  const name = ('_base_source_book' in item ? item._base_source_book : item.source_book) || item.manual_name
    || (item.source && item.source !== 'dndtools' ? item.source : '');
  if (!name) return null;
  return { key: name, label: /^[a-z0-9]+(-[a-z0-9]+)+$/.test(name) ? name.replace(/-/g, ' ').replace(/^./, (c) => c.toUpperCase()) : name };
}

// True when the data do not say which manual the entry comes from
function hasUnknownBook(item) {
  return !!sourcesData && !itemBookKey(item);
}

function renderSourceBadge(item) {
  const unknown = hasUnknownBook(item);
  const info = resolveSourceAbbr(item);
  if (!info && !unknown) return '';
  let html = unknown
    ? `<span class="source-badge source-unknown" title="${esc(t('books.unknown_hint'))}">${esc(t('books.unknown'))}</span>`
    : `<span class="source-badge abbr" data-tip="src:${esc(info.key)}">${esc(info.label)}</span>`;
  if (item.edition) {
    const editions = item.edition.split(',').map(e => e.trim());
    for (const ed of editions) {
      html += `<span class="edition-badge edition-${ed === '3.0' ? '30' : '35'} abbr" data-tip="term:${ed === '3.0' ? 'ed30' : 'ed35'}">${esc(ed)}</span>`;
    }
  }
  return html;
}

// Same book? A citation name against the catalog name (name_en / name_it) of a sources.json key,
// ignoring case, the " v.3.5" / " 3.5" suffix and the subtitle after ":".
function sameBookName(name, key, field) {
  const src = key && sourcesData && sourcesData[key];
  if (!src || !name || !src[field]) return false;
  const norm = (s) => s.toLowerCase().replace(/\s+v?\.?3\.[05]$/, '').replace(/:\s.*$/, '').trim();
  return norm(name) === norm(src[field]);
}

// Page of the cited book from the explicit fields (scripts/build_pagine_incantesimi.py, fix_books.py):
// page_printed_en / page_pdf_en belong to book_id, page_printed_it / page_pdf_it to book_id_it, and count only
// when that book is the one shown. The printed number wins over the citation's page (`cited`); page_pdf_* (the
// 0-based PDF index, the page was found but its number was not readable) is used only when there is no citation page.
function explicitPage(item, lang, bookName, cited) {
  const it = lang === 'IT';
  if (!sameBookName(bookName, it ? item.book_id_it : item.book_id, it ? 'name_it' : 'name_en')) return cited || '';
  const printed = it ? item.page_printed_it : item.page_printed_en;
  if (printed) return `${it ? 'pag.' : 'p.'} ${printed}`;
  const pdf = it ? item.page_pdf_it : item.page_pdf_en;
  return cited || (Number.isInteger(pdf) ? t('books.pdf_page', { n: pdf + 1 }) : '');
}

function renderSourceFooter(item) {
  // Collect per-language references
  // EN ref: _base_manual_name (preserved by overlay) or source_book or manual_name (when no overlay)
  const lang = getCurrentLang();
  const refs = [];

  // _base_manual_name / _base_source_book semantics (set by applyOverlay):
  //   undefined → overlay did NOT provide the book → the item's value is from base data (EN)
  //   "" (empty) → overlay DID provide the book, base had none → the item's value is IT
  //   "Book Name" → overlay REPLACED the book → _base_ is EN, the item's value is IT
  // Spells cite the book in manual_name, the other categories in source_book.
  const hasOverlayManual = '_base_manual_name' in item;
  // an untranslated source_book (same as the English one) is not an Italian citation: the catalog names it below
  const hasOverlaySourceBook = '_base_source_book' in item && item._base_source_book !== item.source_book;
  const hasOverlayRef = '_base_reference' in item;

  // EN reference: prefer preserved base value, fallback to source_book, then manual_name if no overlay
  const enSourceBook = hasOverlaySourceBook ? item._base_source_book : item.source_book;
  const enBook = (hasOverlayManual ? item._base_manual_name : '') || enSourceBook || (!hasOverlayManual ? item.manual_name : '') || '';
  const enPage = explicitPage(item, 'EN', enBook,
    (hasOverlayRef ? item._base_reference : '') || (item.source_page ? `p. ${item.source_page}` : '') || (!hasOverlayRef ? item.reference : '') || '');
  if (enBook) refs.push({ lang: 'EN', book: enBook, page: enPage });

  // IT reference: only when overlay provided the book (_base_ key exists)
  if (lang !== 'en' && (hasOverlayManual || hasOverlaySourceBook)) {
    const itBook = (hasOverlayManual ? item.manual_name : item.source_book) || '';
    const itPage = explicitPage(item, 'IT', itBook, hasOverlayRef ? (item.reference || '') : '');
    if (itBook) refs.push({ lang: 'IT', book: itBook, page: itPage });
  }

  // If no overlay was applied (no _base), translate book name via sources.json
  if (refs.length === 1 && refs[0].lang === 'EN' && lang !== 'en') {
    let itName = '';
    // First try reverse lookup by source_book name (most specific, e.g. "Monster Manual v.3.5" → MM)
    if (enBook && sourceBookMap) {
      const norm = enBook.toLowerCase();
      let key = sourceBookMap[norm];
      if (!key) {
        const stripped = norm.replace(/\s+v\.?3\.[05]$/,'').replace(/:\s.*$/,'').trim();
        key = sourceBookMap[stripped];
      }
      if (key && sourcesData && sourcesData[key]) {
        itName = sourcesData[key].name_it || '';
      }
    }
    // Fallback to source abbreviation key (e.g. "SRD" → sources["SRD"].name_it)
    if (!itName) {
      const info = resolveSourceAbbr(item);
      if (info && sourcesData && sourcesData[info.key]) {
        itName = sourcesData[info.key].name_it || '';
      }
    }
    if (itName && itName !== enBook) {
      refs.push({ lang: 'IT', book: itName, page: explicitPage(item, 'IT', itName) });
    }
  }

  if (refs.length === 0) {
    return hasUnknownBook(item)
      ? `<div class="source-footer"><div class="source-footer-line">${esc(t('books.unknown'))}: ${esc(t('books.unknown_hint'))}</div></div>`
      : '';
  }

  let html = '<div class="source-footer">';
  for (const ref of refs) {
    const parts = [ref.book];
    if (ref.page) parts.push(ref.page);
    html += `<div class="source-footer-line"><span class="source-footer-lang">${ref.lang}</span> ${esc(parts.join(', '))}</div>`;
  }
  if (item.source_url) {
    html += `<div class="source-footer-site"><a href="${esc(item.source_url)}" target="_blank" rel="noopener noreferrer">dndtools.net ↗</a></div>`;
  } else if (item.source_site) {
    html += `<div class="source-footer-site">(${esc(item.source_site)})</div>`;
  }
  html += '</div>';
  return html;
}

async function loadSources() {
  try {
    const res = await fetch(versioned(`${DATA_BASE}/sources.json`));
    if (res.ok) {
      sourcesData = await res.json();
      // Build reverse map: normalised source_book name → abbreviation key
      sourceBookMap = {};
      for (const [key, val] of Object.entries(sourcesData)) {
        const n = (val.name_en || '').toLowerCase();
        if (n) sourceBookMap[n] = key;
      }
      sourceSlugMap = {};
      for (const [key, val] of Object.entries(sourcesData)) {
        const sl = slugifyName(val.name_en);
        if (sl && !(sl in sourceSlugMap)) sourceSlugMap[sl] = key;
      }
    }
  } catch {}
  try {
    const res = await fetch(versioned(`${DATA_BASE}/books-master.json`));
    if (res.ok) booksMasterMap = buildBooksMasterMap(await res.json());
  } catch {}
  try {
    const res = await fetch(versioned(`${DATA_BASE}/class-names.json`));
    if (res.ok) {
      classNames = await res.json();
      classAliases = buildClassAliases(classNames);
    }
  } catch {}
}

// ── Translation status dashboard ────────────────────────────────────────

async function renderTranslationStatus(selectedLang) {
  detailPanel.classList.add('hidden');
  resultsList.innerHTML = `<div class="loading">${t('msg.loading')}</div>`;

  try {
    // Fetch index to discover available languages (cache-bust)
    const indexRes = await fetch(versioned(`${DATA_BASE}/translation-status-index.json`, { fresh: true }));
    let langs = [];
    if (indexRes.ok) {
      const index = await indexRes.json();
      langs = index.languages || [];
    }

    // Determine which language to show
    const lang = selectedLang || (langs.includes(getCurrentLang()) ? getCurrentLang() : langs[0]) || 'it';

    // Fetch per-language status (cache-bust)
    const statusUrl = langs.length > 0
      ? `${DATA_BASE}/translation-status-${lang}.json`
      : `${DATA_BASE}/translation-status.json`;
    const res = await fetch(versioned(statusUrl, { fresh: true }));
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    renderStatusDashboard(data, langs, lang);
  } catch (err) {
    resultsList.innerHTML = `<div class="no-results">${t('status.unavailable')}</div>`;
  }
}

function renderStatusDashboard(data, langs, activeLang) {
  const s = data.summary;
  const overallPct = s.overall_percent.toFixed(1);
  const barClass = s.overall_percent >= 100 ? 'complete' : '';

  let html = `<div class="status-dashboard">`;

  // Language selector (if multiple languages available)
  if (langs && langs.length > 1) {
    html += `<div class="status-lang-selector">`;
    langs.forEach((lng) => {
      const label = hasText(`lang.${lng}`) ? t(`lang.${lng}`) : lng.toUpperCase();
      const active = lng === activeLang ? ' active' : '';
      html += `<button class="status-lang-btn${active}" data-status-lang="${lng}">${esc(label)}</button>`;
    });
    html += `</div>`;
  } else if (langs && langs.length === 1) {
    const label = hasText(`lang.${langs[0]}`) ? t(`lang.${langs[0]}`) : langs[0].toUpperCase();
    html += `<div class="status-lang-label">${esc(label)}</div>`;
  }

  html += `<div class="status-overall">`;
  html += `<h3>${t('status.overall')}</h3>`;
  html += `<div class="status-pct">${overallPct}%</div>`;
  html += `<div class="status-bar-outer"><div class="status-bar-fill ${barClass}" style="width:${overallPct}%"></div></div>`;
  html += `<div style="margin-top:0.3rem;color:var(--text-dim);font-size:0.85rem">${s.translated_fields} / ${s.total_fields} ${t('status.field').toLowerCase()}</div>`;
  html += `</div>`;

  const cats = data.categories;
  for (const [catName, cat] of Object.entries(cats)) {
    const fields = cat.fields;
    const fieldKeys = Object.keys(fields);
    const catTranslated = fieldKeys.reduce((acc, k) => acc + fields[k].translated, 0);
    const catTotal = fieldKeys.reduce((acc, k) => acc + fields[k].total, 0);
    const catPct = catTotal > 0 ? ((catTranslated / catTotal) * 100).toFixed(1) : '0.0';

    html += `<div class="status-category" data-cat="${esc(catName)}">`;
    html += `<div class="status-cat-header" role="button" tabindex="0" aria-expanded="false" data-toggle="parent">`;
    html += `<span>${esc(catName.toUpperCase())} — ${cat.total} ${t('status.entries')}</span>`;
    html += `<span class="cat-pct">${catPct}%</span>`;
    html += `</div>`;
    html += `<div class="status-cat-body">`;

    for (const [fieldName, f] of Object.entries(fields)) {
      const pct = f.percent.toFixed(1);
      const fillClass = f.percent >= 100 ? 'complete' : '';
      const hasIssues = f.issues && f.issues.length > 0;
      const fieldId = `status-${catName}-${fieldName}`.replace(/[^a-z0-9-]/g, '-');
      html += `<div class="status-field-row${hasIssues ? ' has-issues' : ''}"${hasIssues ? ` role="button" tabindex="0" aria-expanded="false" aria-controls="${fieldId}" data-toggle="${fieldId}"` : ''}>`;
      html += `<span class="field-name">${esc(fieldName)}</span>`;
      html += `<div class="field-bar"><div class="field-bar-fill ${fillClass}" style="width:${pct}%"></div></div>`;
      html += `<span class="field-stats">${f.translated}/${f.total} (${pct}%)</span>`;

      // Quality badges
      const badges = [];
      if (f.identical_to_en > 0) badges.push(`<span class="badge badge-identical">${f.identical_to_en} identici EN</span>`);
      if (f.ocr_issues > 0) badges.push(`<span class="badge badge-ocr">${f.ocr_issues} OCR</span>`);
      if (f.english_residue > 0) badges.push(`<span class="badge badge-english">${f.english_residue} inglese</span>`);
      if (badges.length > 0) html += `<span class="field-badges">${badges.join('')}</span>`;

      html += `</div>`;

      // Expandable issues list
      if (hasIssues) {
        html += `<div class="field-issues-list" id="${fieldId}">`;
        for (const issue of f.issues) {
          const itVal = issue.value || '';
          const enVal = issue.en_value || '';
          const detail = issue.details || issue.words || '';
          const typeLabel = { missing: 'mancante', identical: 'identico EN', ocr: 'OCR', english: 'inglese', length_anomaly: 'lunghezza' }[issue.type] || issue.type;
          html += `<div class="issue-item">`;
          html += `<span class="issue-slug">${esc(issue.slug)}</span>`;
          html += `<span class="issue-type issue-${issue.type}">${typeLabel}</span>`;
          html += `<span class="issue-values">`;
          if (enVal) html += `<span class="issue-en"><b>EN:</b> ${esc(enVal.substring(0, 100))}</span>`;
          if (itVal && itVal !== enVal) html += `<span class="issue-it"><b>IT:</b> ${esc(itVal.substring(0, 100))}</span>`;
          html += `</span>`;
          if (detail) {
            const detailLabel = issue.type === 'english' ? 'residuo' : issue.type === 'ocr' ? 'problema' : '';
            html += `<span class="issue-detail">${detailLabel ? `<b>${detailLabel}:</b> ` : ''}${esc(String(detail).substring(0, 80))}</span>`;
          }
          html += `</div>`;
        }
        html += `</div>`;
      }
    }

    // ── Per-source breakdown ──
    if (cat.by_source) {
      const srcEntries = Object.entries(cat.by_source).sort((a, b) => b[1].total - a[1].total);
      html += `<div class="status-by-source">`;
      const bySourceLabel = (() => { const v = t('status.by_source'); return v && !v.includes('.') ? v : 'Per manuale'; })();
      html += `<h4 class="source-breakdown-title" role="button" tabindex="0" aria-expanded="false" data-toggle="next">${bySourceLabel} <span class="toggle-arrow" aria-hidden="true">▸</span></h4>`;
      html += `<div class="source-breakdown-body">`;
      for (const [srcName, srcData] of srcEntries) {
        const sPct = srcData.percent;
        const sFillClass = sPct >= 100 ? 'complete' : '';
        const srcId = `src-${catName}-${srcName}`.replace(/[^a-z0-9-]/gi, '-');
        const hasEntries = srcData.entries && srcData.entries.length > 0;
        const nDesc = hasEntries ? srcData.entries.filter(e => e.desc).length : 0;
        const nNoDesc = hasEntries ? srcData.entries.length - nDesc : 0;
        html += `<div class="source-row${hasEntries ? ' clickable' : ''}"${hasEntries ? ` role="button" tabindex="0" aria-expanded="false" aria-controls="${srcId}" data-toggle="${srcId}"` : ''}>`;
        html += `<span class="source-name">${esc(srcName)}</span>`;
        html += `<span class="source-count">${srcData.total}</span>`;
        html += `<div class="field-bar"><div class="field-bar-fill ${sFillClass}" style="width:${sPct}%"></div></div>`;
        html += `<span class="field-stats">${srcData.translated_fields}/${srcData.total_fields} (${sPct}%)`;
        if (hasEntries) html += ` <span class="source-desc-badge" title="desc_html">📖 ${nDesc}/${srcData.total}</span>`;
        html += `</span>`;
        html += `</div>`;
        // Expandable spell list
        if (hasEntries) {
          html += `<div class="source-spell-list" id="${srcId}">`;
          for (const entry of srcData.entries) {
            const name = entry.it || entry.en;
            const descClass = entry.desc ? 'has-desc' : 'no-desc';
            html += `<div class="source-spell-entry ${descClass}">`;
            html += `<span class="desc-dot" title="${entry.desc ? 'desc_html ✓' : 'desc_html ✗'}"></span>`;
            html += `<span class="spell-entry-name">${esc(name)}</span>`;
            if (entry.it && entry.en) html += `<span class="spell-entry-en">${esc(entry.en)}</span>`;
            html += `</div>`;
          }
          html += `</div>`;
        }
      }
      html += `</div></div>`;
    }

    // ── Translation quality section ──
    if (cat.translation_quality && cat.translation_quality.total > 0) {
      const tq = cat.translation_quality;
      const sourceLabels = { manual: 'Manuale', auto: 'Automatica', ocr: 'OCR', pdf: 'PDF SRD', untagged: 'Non classificata' };
      html += `<div class="status-quality">`;
      html += `<h4 class="quality-title">${t('status.quality_title') || 'Qualità traduzioni'}</h4>`;
      html += `<div class="quality-stats">`;
      html += `<span class="quality-reviewed">${tq.reviewed}/${tq.total} ${t('status.reviewed') || 'verificate'}</span>`;
      html += `</div>`;
      html += `<div class="quality-sources">`;
      for (const [srcType, srcData] of Object.entries(tq.by_source_type)) {
        const label = sourceLabels[srcType] || srcType;
        const revBadge = srcData.reviewed > 0 ? ` <span class="badge badge-reviewed">${srcData.reviewed} ✓</span>` : '';
        html += `<div class="quality-source-row">`;
        html += `<span class="quality-source-label">${esc(label)}</span>`;
        html += `<span class="quality-source-count">${srcData.count}${revBadge}</span>`;
        html += `</div>`;
      }
      html += `</div></div>`;
    }

    // ── CSV export button ──
    html += `<div class="status-export">`;
    html += `<button class="export-csv-btn" data-cat="${esc(catName)}" title="Esporta CSV mancanti">`;
    html += `📥 CSV`;
    html += `</button>`;
    html += `</div>`;

    html += `</div></div>`;
  }

  if (data.generated_at) {
    html += `<div class="status-generated">${t('status.generated')}: ${data.generated_at}</div>`;
  }

  html += `</div>`;
  resultsList.innerHTML = html;

  // Auto-open categories with <100%
  resultsList.querySelectorAll('.status-category').forEach((el) => {
    const pctText = el.querySelector('.cat-pct').textContent;
    if (parseFloat(pctText) < 100) {
      el.classList.add('open');
      el.querySelector('.status-cat-header').setAttribute('aria-expanded', 'true');
    }
  });

  // Open/close with click, Enter or Space (controls with role="button" and data-toggle)
  const dash = resultsList.querySelector('.status-dashboard');
  const toggle = (ctl) => {
    const v = ctl.dataset.toggle;
    const target = v === 'parent' ? ctl.parentElement : v === 'next' ? ctl.nextElementSibling : document.getElementById(v);
    if (!target) return;
    const open = target.classList.toggle('open');
    ctl.setAttribute('aria-expanded', open ? 'true' : 'false');
  };
  dash.addEventListener('click', (e) => {
    const ctl = e.target.closest('[data-toggle]');
    if (ctl && !e.target.closest('.export-csv-btn')) toggle(ctl);
  });
  dash.addEventListener('keydown', (e) => {
    const ctl = e.target.closest('[data-toggle]');
    if (ctl && e.target === ctl && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); toggle(ctl); }
  });

  // Language selector buttons
  resultsList.querySelectorAll('.status-lang-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      renderTranslationStatus(btn.dataset.statusLang);
    });
  });

  // CSV export buttons
  resultsList.querySelectorAll('.export-csv-btn').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      exportStatusCSV(btn.dataset.cat, data);
    });
  });
}

// ── CSV export for translation status ──────────────────────────────────

async function exportStatusCSV(catName, statusData) {
  const FIELDS_MAP = {
    spells: ['name','school','subschool','descriptor','level','components',
             'casting_time','range','target_area_effect','duration',
             'saving_throw','spell_resistance','short_description','desc_html'],
    feats: ['name','type','prerequisites','benefit','normal','special','desc_html'],
    monsters: ['name','type','alignment','environment','organization','desc_html'],
    classes: ['name','alignment','table_html','desc_html'],
    races: ['name','traits','desc_html'],
    equipment: ['name'],
    rules: ['name','desc_html'],
  };

  try {
    const [enRes, itRes] = await Promise.all([
      fetch(versioned(`${DATA_BASE}/${catName}.json`, { fresh: true })),
      fetch(versioned(`${DATA_BASE}/i18n/it/${catName}.json`, { fresh: true })),
    ]);
    if (!enRes.ok) throw new Error(`Cannot load ${catName}.json`);
    const enData = await enRes.json();
    const itData = itRes.ok ? await itRes.json() : [];

    const itMap = {};
    for (const e of itData) { if (e.slug) itMap[e.slug] = e; }

    const fields = FIELDS_MAP[catName] || ['name','desc_html'];
    const header = ['slug','name_en','name_it','source', ...fields.map(f => f + '_status')];
    const rows = [header.join(',')];

    for (const en of enData) {
      const slug = en.slug || '';
      const it = itMap[slug] || {};
      const nameEn = (en.name || '').replace(/"/g, '""');
      const nameIt = (it.name || '').replace(/"/g, '""');
      const source = (en.source || '').replace(/"/g, '""');

      const statuses = fields.map(f => {
        const enVal = en[f] || '';
        const itVal = it[f] || '';
        if (!enVal && !itVal) return 'manca';
        if (!itVal && enVal) return 'manca';
        if (itVal && enVal && itVal === enVal) return 'uguale_EN';
        if (itVal) return 'ok';
        return 'manca';
      });

      rows.push([
        `"${slug}"`,`"${nameEn}"`,`"${nameIt}"`,`"${source}"`,
        ...statuses
      ].join(','));
    }

    const csv = rows.join('\n');
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `translation-missing-${catName}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (err) {
    console.error('CSV export error:', err);
    alert('Errore export CSV: ' + err.message);
  }
}

// ── Render helpers ───────────────────────────────────────────────────────

// Short values sit side by side; long ones (benefit, special, class skills...) take the whole width
function renderFields(fields) {
  const rows = fields
    .filter(([, v]) => v)
    .map(([label, value]) => {
      const long = String(value).replace(/<[^>]+>/g, '').length > 48;
      return `<div class="field${long ? ' field--long' : ''}"><span class="field-label">${esc(label)}</span><div class="field-value">${escAllowInline(String(value))}</div></div>`;
    })
    .join('');
  return rows ? `<div class="fields-grid">${rows}</div>` : '';
}

// Some texts have one </div> too many, or never close a <div> or a <table>: put in the card as they are, they
// would close the card early (the citation ended up outside it) or swallow what follows. Only tags change, not words.
function closeHtml(html) {
  const open = [];
  // some texts were cut in the middle of their last tag ("</", "</ta"): that half tag would eat the next one
  const out = String(html || '').replace(/<(?:\/[a-z0-9]*|[a-z][a-z0-9]*)?\s*$/i, '').replace(/<(?:\/[a-z0-9]*|[a-z][a-z0-9]*)\s*(?=<)/gi, '').replace(/<(\/?)([a-z][a-z0-9]*)\b[^>]*>/gi, (tag, end, name) => {
    const n = name.toLowerCase();
    if (!/^(div|section|article|aside|main|table)$/.test(n)) return tag;
    if (!end) { open.push(n); return tag; }
    // inside a table the browser ignores the end tag of what contains the table
    const from = n === 'table' ? 0 : open.lastIndexOf('table') + 1;
    const i = open.lastIndexOf(n);
    if (i < from) {
      // an extra end tag inside a table: the table was cut there, what follows is not part of it
      return i < 0 && open.length ? open.splice(0).reverse().map((x) => `</${x}>`).join('') : '';
    }
    return open.splice(i).slice(1).reverse().map((x) => `</${x}>`).join('') + tag;
  });
  return out + open.reverse().map((x) => `</${x}>`).join('');
}

function renderDesc(html) {
  if (!html) return '';
  const q = (isFullTextSearch() && searchInput) ? searchInput.value.trim() : '';
  const text = closeHtml(html);
  const highlighted = q ? highlightHtml(text, q) : text;
  return `<div class="desc-html">${highlighted}</div>`;
}

// ── Rimandi tra incantesimi (#40) ────────────────────────────────────────
// I nomi in corsivo nelle descrizioni che coincidono esattamente con il nome di un incantesimo diventano link.

// Nome per il confronto: senza maiuscole, accenti, punteggiatura finale e spazi doppi.
function normRefName(s) {
  return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/[’‘`]/g, "'").replace(/\s+/g, ' ').replace(/^[\s.,;:!?"“”()]+|[\s.,;:!?"“”()]+$/g, '');
}

// Mappa nome normalizzato -> slug, dai nomi mostrati e da quelli inglesi (_name_en). Un nome che indica
// due incantesimi diversi è ambiguo e non entra nella mappa.
function buildRefMap(items) {
  const map = new Map();
  const ambiguous = new Set();
  const add = (name, slug) => {
    const k = normRefName(name);
    if (!k) return;
    if (map.has(k) && map.get(k) !== slug) ambiguous.add(k);
    else map.set(k, slug);
  };
  for (const it of items) { add(it.name, it.slug); if (it._name_en) add(it._name_en, it.slug); }
  ambiguous.forEach((k) => map.delete(k));
  return map;
}

const REF_ITALIC_RE = /<i>([^<>]{3,60})<\/i>/g;

// Trasforma in link i <i>nome</i> che corrispondono esattamente a un nome della mappa (mai a sé stessa).
// Restituisce l'HTML nuovo; con stats = {linked, self, unresolved} conta anche i rimandi risolti, a sé stessa e non risolti.
function linkSpellRefs(html, map, selfSlug, stats) {
  if (!html || !map) return html;
  return html.replace(REF_ITALIC_RE, (whole, name, offset, str) => {
    // già dentro un link: non annidare
    const before = str.slice(0, offset);
    if (before.lastIndexOf('<a') > before.lastIndexOf('</a>')) return whole;
    const slug = map.get(normRefName(name));
    if (slug && slug === selfSlug) { if (stats) stats.self++; return whole; }
    if (!slug) { if (stats) stats.unresolved++; return whole; }
    if (stats) stats.linked++;
    return `<a class="spell-ref" href="#/incantesimi/${esc(slug)}" data-ref-cat="spells" data-ref-slug="${esc(slug)}">${whole}</a>`;
  });
}

// Indirizzo di una voce (stesso formato della #36): #/<categoria>/<slug>
const ENTRY_HASH_CATS = ROUTE_SECTIONS;
function entryHash(category, slug) {
  return `#/${ENTRY_HASH_CATS[category] || category}/${slug}`;
}

// Apre una voce nel dettaglio, con una nuova voce di cronologia: Indietro torna a quella di prima.
async function openEntry(category, slug) {
  const data = await loadData(category, { quiet: true });
  const item = data && data.find((d) => d.slug === slug);
  if (!item) return false;
  showDetail(item, category, { push: true });
  return true;
}

let refMapCache = { lang: null, map: null };
async function getRefMap() {
  const lang = getCurrentLang();
  if (refMapCache.lang === lang && refMapCache.map) return refMapCache.map;
  const spells = await loadData('spells', { quiet: true });
  if (!spells) return null;
  refMapCache = { lang, map: buildRefMap(spells) };
  return refMapCache.map;
}

// Dopo aver mostrato la carta di un incantesimo: i rimandi nelle descrizioni diventano link.
async function linkDetailRefs() {
  const item = detailItem;
  if (!item || detailTab !== 'spells') return;
  const map = await getRefMap();
  if (!map || detailItem !== item) return; // nel frattempo si è aperta un'altra voce
  detailPanel.querySelectorAll('.desc-html').forEach((d) => {
    const linked = linkSpellRefs(d.innerHTML, map, item.slug);
    if (linked !== d.innerHTML) d.innerHTML = linked;
  });
}

function escAllowInline(str) {
  if (!str) return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/&lt;(\/?(?:i|em|b|strong))&gt;/g, '<$1>');
}

function esc(str) {
  if (!str) return '';
  const el = document.createElement('span');
  el.textContent = str;
  return el.innerHTML;
}

// ── Header toggle ────────────────────────────────────────────────────────

function initHeaderToggle() {
  const header = document.getElementById('app-header');
  const toggle = document.getElementById('header-toggle');
  if (!header || !toggle) return;

  const collapsed = localStorage.getItem('crystalball_header_collapsed') === '1';
  if (collapsed) {
    header.classList.add('collapsed');
    toggle.textContent = '▼';
  }

  toggle.addEventListener('click', () => {
    header.classList.toggle('collapsed');
    const isCollapsed = header.classList.contains('collapsed');
    toggle.textContent = isCollapsed ? '▼' : '▲';
    localStorage.setItem('crystalball_header_collapsed', isCollapsed ? '1' : '0');
    updateContentHeight();
  });
}

function updateContentHeight() {
  const mainEl = document.querySelector('main');
  if (!mainEl) return;
  const top = mainEl.getBoundingClientRect().top;
  const height = window.innerHeight - top - 16; // 16px bottom padding
  document.documentElement.style.setProperty('--content-height', `${Math.max(200, height)}px`);
}

// ── Full-text search toggle ──────────────────────────────────────────────

function initFullTextToggle() {
  const cb = document.getElementById('search-fulltext');
  const label = document.getElementById('fulltext-text');
  if (!cb) return;
  // Restore preference
  cb.checked = localStorage.getItem('crystalball_fulltext') === '1';
  if (label) label.textContent = t('search.fulltext');
  cb.addEventListener('change', () => {
    localStorage.setItem('crystalball_fulltext', cb.checked ? '1' : '0');
    if (searchInput.value.trim()) renderResults();
  });
}

// ── Labels outside the tabs (bottom bar, buttons, side panel) ─────────────

function updateStaticLabels() {
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  const set = (id, fn) => { const el = document.getElementById(id); if (el) fn(el); };
  set('filters-toggle-text', (el) => { el.textContent = t('filters.toggle'); });
  set('search-label', (el) => { el.textContent = t('search.label'); });
  set('settings-open', (el) => { el.setAttribute('aria-label', t('settings.title')); el.title = t('settings.title'); });
  set('search-clear', (el) => { el.setAttribute('aria-label', t('search.clear')); });
  set('panel-toggle-text', (el) => { el.textContent = t('tab.prepared'); });
  set('detail-empty', (el) => { el.textContent = t('detail.empty'); });
  set('side-panel', (el) => { el.setAttribute('aria-label', t('panel.label')); });
  set('tabs', (el) => { el.setAttribute('aria-label', t('nav.sections')); });
  set('bottombar', (el) => { el.setAttribute('aria-label', t('nav.sections')); });
}

// ── Phone navigation: bottom bar + "More" sheet (the full tab list) ──────

const BOTTOM_TABS = ['spells', 'prepared', 'monsters', 'rules'];

function setMoreOpen(open) {
  document.body.classList.toggle('more-open', open);
  const more = document.querySelector('#bottombar [data-go="more"]');
  if (more) more.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function syncBottomBar() {
  document.querySelectorAll('#bottombar [data-go]').forEach((b) => {
    const on = b.dataset.go === 'more' ? !BOTTOM_TABS.includes(currentTab) : b.dataset.go === currentTab;
    b.classList.toggle('on', on);
    if (on && b.dataset.go !== 'more') b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
}

function initNav() {
  document.querySelectorAll('#bottombar [data-go]').forEach((b) => {
    b.addEventListener('click', () => {
      const go = b.dataset.go;
      if (go === 'more') { setMoreOpen(!document.body.classList.contains('more-open')); return; }
      setMoreOpen(false);
      if (go === currentTab) { closeDetail(); return; }
      const tab = document.querySelector(`.tab[data-tab="${go}"]`);
      if (tab) tab.click();
    });
  });
  syncBottomBar();
}

// ── Filters: folded behind a button on the phone, open on the desktop ────

const deskMQ = window.matchMedia('(min-width: 960px)');
const wideMQ = window.matchMedia('(min-width: 1680px)');

function setFiltersOpen(open) {
  document.body.classList.toggle('filters-open', open);
  const btn = document.getElementById('filters-toggle');
  if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function initFiltersToggle() {
  const btn = document.getElementById('filters-toggle');
  if (!btn) return;
  setFiltersOpen(deskMQ.matches);
  btn.addEventListener('click', () => setFiltersOpen(!document.body.classList.contains('filters-open')));
}

// ── Undo message ─────────────────────────────────────────────────────────

let toastTimer = null;

function showUndoToast(message, undo) {
  showToast(message, undo && { label: t('toast.undo'), icon: 'i-undo', run: undo });
}

// action: { label, icon?, run } shown as a button; ms: how long the message stays
function showToast(message, action, ms = 7000) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.innerHTML = `<span>${esc(message)}</span>`
    + (action ? `<button type="button">${action.icon ? `<svg class="icon" aria-hidden="true"><use href="#${action.icon}"/></svg>` : ''}${esc(action.label)}</button>` : '');
  el.hidden = false;
  clearTimeout(toastTimer);
  if (action) {
    el.querySelector('button').addEventListener('click', () => {
      action.run();
      el.hidden = true;
    }, { once: true });
  }
  toastTimer = setTimeout(() => { el.hidden = true; }, ms);
}

// ── Offline use (service worker, sw.js) ──────────────────────────────────
// The worker keeps the app and the data already seen. When a deploy changes it, the new worker takes over
// and the page offers to reload (the open page still runs the previous version until then).
function registerServiceWorker() {
  if (!('serviceWorker' in navigator) || location.protocol === 'file:') return;
  const hadController = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    // data loaded before this worker took over (always so at the first visit): ask it to keep them for offline use
    navigator.serviceWorker.controller?.postMessage({ type: 'save',
      urls: performance.getEntriesByType('resource').map((e) => e.name).filter((u) => u.includes('/data/')) });
  });
  // the worker answers with its version: a page already of that release has nothing to reload
  navigator.serviceWorker.addEventListener('message', (event) => {
    if (hadController && event.data?.type === 'version' && event.data.app !== CB_APP_VERSION) {
      showToast(t('sw.updated'), { label: t('sw.reload'), run: () => location.reload() }, 30000);
    }
  });
  navigator.serviceWorker.register('sw.js').catch((err) => console.warn('service worker:', err));
}

// ── Side panel (desktop): pinned prepared spells + future MCP chat ───────
// From 1680px it is a third column, open unless the user hid it (crystalball_panel = '0');
// below that it opens as a drawer over the detail. Not on the phone.

const PANEL_KEY = 'crystalball_panel';
let panelTab = 'prep';

function panelPinned() {
  return wideMQ.matches && localStorage.getItem(PANEL_KEY) !== '0';
}

function setDrawer(open) {
  document.body.classList.toggle('panel-drawer-open', open && deskMQ.matches && !wideMQ.matches);
  applyPanelState();
  if (open && document.body.classList.contains('panel-drawer-open')) {
    const first = document.querySelector('#side-panel [role=tab][aria-selected=true]');
    if (first) first.focus();
  }
}

function applyPanelState() {
  const pinned = panelPinned();
  document.body.classList.toggle('panel-pinned', pinned);
  const open = pinned || document.body.classList.contains('panel-drawer-open');
  const toggle = document.getElementById('panel-toggle');
  if (toggle) toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function initSidePanel() {
  const toggle = document.getElementById('panel-toggle');
  if (toggle) {
    toggle.addEventListener('click', () => {
      if (wideMQ.matches) {
        localStorage.setItem(PANEL_KEY, panelPinned() ? '0' : '1');
        applyPanelState();
      } else {
        setDrawer(!document.body.classList.contains('panel-drawer-open'));
      }
    });
  }
  const scrim = document.getElementById('side-scrim');
  if (scrim) scrim.addEventListener('click', () => setDrawer(false));
  const onChange = () => { setDrawer(false); renderSidePanel(); preparedTabOnDesktop(); };
  wideMQ.addEventListener('change', onChange);
  deskMQ.addEventListener('change', onChange);
  applyPanelState();
}

// On the desktop the Prepared spells live in the side panel: the tab would be a copy of it.
// Arriving on the desktop while on that tab, go to the spells and open the panel.
function preparedTabOnDesktop() {
  if (!deskMQ.matches || currentTab !== 'prepared') return;
  document.querySelector('.tab[data-tab="spells"]').click();
  if (wideMQ.matches) { localStorage.setItem(PANEL_KEY, '1'); applyPanelState(); } else setDrawer(true);
}

async function renderSidePanel() {
  const el = document.getElementById('side-panel');
  if (!el) return;
  if (!deskMQ.matches) { el.innerHTML = ''; return; }
  const model = await preparedModel({ quiet: true });
  const { total, free } = model;
  const count = document.getElementById('panel-toggle-count');
  if (count) count.textContent = total ? `${free}/${total}` : '';

  let body = '';
  if (panelTab === 'prep') {
    body = `<div class="prep-view compact">${renderPreparedView(model, true)}</div>`;
  } else {
    body += `<div class="sp-chat"><h3 class="sp-chat-title">${t('panel.ask_title')}</h3><p class="sp-chat-text">${t('panel.ask_text')}</p>`
      + `<form class="chat-input" onsubmit="return false"><label class="sr-only" for="chat-q">${t('panel.ask_placeholder')}</label>`
      + `<input id="chat-q" type="text" placeholder="${t('panel.ask_placeholder')}" disabled>`
      + `<button type="submit" class="btn primary icon-only" aria-label="${t('panel.send')}" disabled><svg class="icon" aria-hidden="true"><use href="#i-send"/></svg></button></form></div>`;
  }

  el.innerHTML = `<div class="sp-head">
      <div class="sp-tabs" role="tablist">
        <button type="button" role="tab" data-sp="prep" aria-selected="${panelTab === 'prep'}"><svg class="icon" aria-hidden="true"><use href="#i-prepared"/></svg>${t('tab.prepared')}${total ? ` <span class="nav-count">${free}/${total}</span>` : ''}</button>
        <button type="button" role="tab" data-sp="chat" aria-selected="${panelTab === 'chat'}"><svg class="icon" aria-hidden="true"><use href="#i-chat"/></svg>${t('panel.ask')} <span class="soon">${t('panel.soon')}</span></button>
      </div>
      <button type="button" class="sp-close" aria-label="${t('panel.close')}" title="${t('panel.close')}"><svg class="icon" aria-hidden="true"><use href="#i-x"/></svg></button>
    </div>
    <div class="sp-body" role="tabpanel">${body}</div>`;

  el.querySelectorAll('.sp-tabs [role=tab]').forEach((b) => {
    b.addEventListener('click', () => { panelTab = b.dataset.sp; renderSidePanel(); });
  });
  el.querySelector('.sp-close').addEventListener('click', () => {
    if (wideMQ.matches) { localStorage.setItem(PANEL_KEY, '0'); applyPanelState(); } else setDrawer(false);
    const toggle = document.getElementById('panel-toggle');
    if (toggle) toggle.focus();
  });
  bindPreparedView(el.querySelector('.sp-body'));
}

// ── Hints on abbreviations (manuals, schools, rule terms) ────────────────
// Any element with class "abbr" and data-tip="kind:value" gets a hint on hover (mouse), focus (keyboard)
// or tap (touch): full Italian and English name and, for rule terms, one line of explanation.
// kinds: src (sources.json key), school (school name as in the data), term (term.* keys in i18n).
// Settings → "Suggerimenti sulle sigle" turns them off.

const SCHOOL_KEYS = {
  abiurazione: 'abj', abjuration: 'abj', evocazione: 'con', conjuration: 'con', divinazione: 'div', divination: 'div',
  ammaliamento: 'enc', enchantment: 'enc', invocazione: 'evo', evocation: 'evo', illusione: 'ill', illusion: 'ill',
  necromanzia: 'nec', necromancy: 'nec', trasmutazione: 'tra', transmutation: 'tra', universale: 'uni', universal: 'uni',
};
const TERM_SHORT = { gs: 'meta.cr', ca: 'mon.ac', pf: 'mon.hp', fort: 'mon.fort', ref: 'mon.ref', will: 'mon.will', grapple: 'mon.grapple', init: 'mon.init' };

function schoolKey(school) {
  if (!school) return '';
  return SCHOOL_KEYS[school.split(/[\/(]/)[0].trim().toLowerCase()] || '';
}

// Key of a school for the spell filter, the same in every language: "abj", "abj/evo" (mixed schools);
// a name that is not a school (Tome of Battle disciplines) stays as it is
function schoolFilterKey(school) {
  if (!school) return '';
  return school.split('/').map((p) => SCHOOL_KEYS[p.trim().toLowerCase()] || p.trim()).join('/');
}

// Label of a schoolFilterKey in the current language, with the school names of the hints
function schoolFilterLabel(key) {
  return key.split('/').map((p) => (/^[a-z]{3}$/.test(p) && hasText(`abbr.school.${p}.name`) ? t(`abbr.school.${p}.name`) : p)).join('/');
}

// Options of the school menu: [{ value: key, label }] in alphabetical order of the label
function spellSchoolOptions(data) {
  const keys = [...new Set(data.map((s) => schoolFilterKey(s.school)).filter(Boolean))];
  return keys.map((value) => ({ value, label: schoolFilterLabel(value) }))
    .sort((a, b) => a.label.localeCompare(b.label, getCurrentLang()));
}

// Key ability of a skill ("CHA") in the current language ("Car"): filter, list and detail
function abilityLabel(a) {
  const k = `abil.${String(a).toLowerCase()}`;
  return hasText(k) ? t(k) : a;
}

function tipsOn() { return loadSettings().tips; }

// Title (current language), the other language's name, and an explanation
function tipContent(spec) {
  const i = spec.indexOf(':');
  const kind = spec.slice(0, i);
  const val = spec.slice(i + 1);
  const en = getCurrentLang() === 'en';
  // the same name in the other language (from the other UI file)
  const other = (key) => { const d = en ? uiItalian : uiEnglish; return d && d[key] && d[key] !== t(key) ? d[key] : ''; };
  if (kind === 'src') {
    const src = sourcesData && sourcesData[val];
    if (!src) return { title: val, desc: /\./.test(val) ? t('tip.site') : '' };
    const abbr = en ? src.abbreviation : (src.abbreviation_it || src.abbreviation);
    const it = src.name_it || src.name_en;
    return { title: `${abbr} · ${en ? src.name_en : it}`, sub: en ? (src.name_it && src.name_it !== src.name_en ? src.name_it : '') : (src.name_en && src.name_en !== it ? src.name_en : ''), desc: t('tip.manual') };
  }
  if (kind === 'school') {
    const k = schoolKey(val);
    if (!k) return { title: val, desc: t('tip.school') };
    const name = t(`abbr.school.${k}.name`);
    return { title: name, sub: other(`abbr.school.${k}.name`), desc: t(`abbr.school.${k}.desc`) };
  }
  if (kind === 'term') {
    // t() never returns the key (#38): ask whether the text is there
    if (!hasText(`abbr.term.${val}.name`)) return null;
    const name = t(`abbr.term.${val}.name`);
    const desc = hasText(`abbr.term.${val}.desc`) ? t(`abbr.term.${val}.desc`) : '';
    return { title: name, sub: other(`abbr.term.${val}.name`), desc };
  }
  return null;
}

// The other language's names come from the other UI file, loaded once
let uiEnglish = null;
let uiItalian = null;
async function loadOtherUiStrings() {
  try {
    const [en, it] = await Promise.all(['en', 'it'].map((l) => fetch(versioned(`frontend/i18n/${l}.json`)).then((r) => (r.ok ? r.json() : {}))));
    uiEnglish = en; uiItalian = it;
  } catch {}
}

let tipFor = null;

function showTip(el) {
  const tip = document.getElementById('tip');
  if (!tip || !tipsOn()) return;
  const c = tipContent(el.dataset.tip || '');
  if (!c) return;
  const other = c.sub;
  tip.innerHTML = `<strong>${esc(c.title)}</strong>${other ? `<span class="tip-sub" lang="${getCurrentLang() === 'en' ? 'it' : 'en'}">${esc(other)}</span>` : ''}${c.desc ? `<span class="tip-desc">${esc(c.desc)}</span>` : ''}`;
  tip.hidden = false;
  if (tipFor && tipFor !== el) tipFor.removeAttribute('aria-describedby');
  tipFor = el;
  el.setAttribute('aria-describedby', 'tip');
  const r = el.getBoundingClientRect();
  const w = tip.offsetWidth;
  const h = tip.offsetHeight;
  const left = Math.max(8, Math.min(window.innerWidth - w - 8, r.left + r.width / 2 - w / 2));
  let top = r.top - h - 8;
  if (top < 8) top = r.bottom + 8;
  tip.style.left = `${left}px`;
  tip.style.top = `${top}px`;
}

function hideTip() {
  const tip = document.getElementById('tip');
  if (tip) tip.hidden = true;
  if (tipFor) tipFor.removeAttribute('aria-describedby');
  tipFor = null;
}

function initTips() {
  loadOtherUiStrings();
  document.addEventListener('pointerover', (e) => {
    if (e.pointerType !== 'mouse') return;
    const a = e.target.closest && e.target.closest('.abbr');
    if (a) showTip(a);
  });
  document.addEventListener('pointerout', (e) => {
    if (e.pointerType !== 'mouse') return;
    const a = e.target.closest && e.target.closest('.abbr');
    if (a && !(e.relatedTarget && a.contains(e.relatedTarget)) && document.activeElement !== a) hideTip();
  });
  document.addEventListener('focusin', (e) => {
    const a = e.target.closest && e.target.closest('.abbr');
    if (a) showTip(a); else if (tipFor) hideTip();
  });
  // Touch (and click): the tap shows the hint instead of opening the row behind it
  document.addEventListener('click', (e) => {
    if (!tipsOn() || e.pointerType === 'mouse') return;  // with the mouse the hint is already open on hover
    const a = e.target.closest && e.target.closest('.abbr');
    if (a) {
      e.preventDefault();
      e.stopPropagation();
      if (tipFor === a) hideTip(); else showTip(a);
    } else if (tipFor) {
      hideTip();
    }
  }, true);
  window.addEventListener('scroll', () => { if (tipFor) hideTip(); }, true);
  window.addEventListener('resize', () => { if (tipFor) hideTip(); });
}

// (Ex), (Su), (Sp) and the Italian (Str), (Sop), (Mag) in the texts of the card
function markAbilityTypes(root) {
  const re = /\((Ex|Su|Sp|Str|Sop|Mag)\)/g;
  const map = { Ex: 'ex', Str: 'ex', Su: 'su', Sop: 'su', Sp: 'sp', Mag: 'sp' };
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (re.test(n.nodeValue) && !n.parentElement.closest('.abbr') ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT),
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  for (const node of nodes) {
    const frag = document.createDocumentFragment();
    let last = 0;
    const text = node.nodeValue;
    text.replace(re, (m, k, i) => {
      frag.appendChild(document.createTextNode(text.slice(last, i)));
      const ab = document.createElement('abbr');
      ab.className = 'abbr';
      ab.tabIndex = 0;
      ab.dataset.tip = `term:${map[k]}`;
      ab.textContent = m;
      frag.appendChild(ab);
      last = i + m.length;
      return m;
    });
    frag.appendChild(document.createTextNode(text.slice(last)));
    node.parentNode.replaceChild(frag, node);
  }
}

// In the card, hint triggers are reachable from the keyboard
function focusableAbbrs(root) {
  root.querySelectorAll('.abbr:not([tabindex])').forEach((a) => { a.tabIndex = 0; });
}

// Legend in Settings: schools with colour, and the rule terms
function renderLegend() {
  const schools = ['abj', 'con', 'div', 'enc', 'evo', 'ill', 'nec', 'tra', 'uni'];
  const colorOf = { abj: '#2456a6', con: '#8a5a12', div: '#0e6f86', enc: '#a32a62', evo: '#b8320b', ill: '#5a3f9e', nec: '#3f4b46', tra: '#2a7034', uni: '#5b6670' };
  const terms = ['gs', 'ca', 'pf', 'ts', 'fort', 'ref', 'will', 'init', 'grapple', 'ex', 'su', 'sp'];
  let html = `<h3 class="legend-h">${t('legend.schools')}</h3><dl class="legend">`;
  for (const k of schools) {
    const name = t(`abbr.school.${k}.name`);
    html += `<div><dt><span class="row-tag" style="--sc:${colorOf[k]}">${esc(schoolAbbr(name))}</span> ${esc(name)}</dt><dd>${esc(t(`abbr.school.${k}.desc`))}</dd></div>`;
  }
  html += `</dl><h3 class="legend-h">${t('legend.terms')}</h3><dl class="legend">`;
  for (const k of terms) {
    html += `<div><dt>${esc(t(`abbr.term.${k}.name`))}</dt><dd>${esc(t(`abbr.term.${k}.desc`))}</dd></div>`;
  }
  return html + '</dl>';
}

// ── Settings (crystalball_settings): theme, text size, tips, index, defaults ──
// The side panel keeps its own key (crystalball_panel) and full-text search its own (crystalball_fulltext).

const SETTINGS_KEY = 'crystalball_settings';
const SETTINGS_DEFAULT = { theme: 'auto', text: 'normal', tips: true, toc: true, include30: false, motion: true };

function loadSettings() {
  try { return { ...SETTINGS_DEFAULT, ...JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') }; }
  catch { return { ...SETTINGS_DEFAULT }; }
}

function saveSettings(patch) {
  const s = { ...loadSettings(), ...patch };
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(s));
  applySettings();
  return s;
}

function applySettings() {
  const s = loadSettings();
  const root = document.documentElement;
  const forced = new URLSearchParams(location.search).get('tema');
  const theme = forced === 'light' || forced === 'dark' ? forced : s.theme;
  if (theme === 'light' || theme === 'dark') root.dataset.theme = theme; else delete root.dataset.theme;
  root.dataset.text = s.text;
  root.classList.toggle('no-tips', !s.tips);
  root.classList.toggle('no-toc', !s.toc);
  root.classList.toggle('reduce-motion', !s.motion);
  if (!s.tips && typeof hideTip === 'function') hideTip();
  if (typeof refreshTextIndex === 'function') refreshTextIndex();
}

// Campaign books: the manuals the DM allows, an array of data/sources.json ids in localStorage.
// getCampaignBooks/setCampaignBooks come with the book filters (#35); without them the key is used directly.
const CAMPAIGN_BOOKS_KEY = 'crystalball_campaign_books';

function readCampaignBooks() {
  if (typeof getCampaignBooks === 'function') return getCampaignBooks();
  let ids;
  try { ids = JSON.parse(localStorage.getItem(CAMPAIGN_BOOKS_KEY) || '[]'); } catch { ids = []; }
  return Array.isArray(ids) ? [...new Set(ids.filter((id) => typeof id === 'string' && (!sourcesData || sourcesData[id])))] : [];
}

function writeCampaignBooks(ids) {
  if (typeof setCampaignBooks === 'function') { setCampaignBooks(ids); return; }
  if (ids.length) localStorage.setItem(CAMPAIGN_BOOKS_KEY, JSON.stringify(ids));
  else localStorage.removeItem(CAMPAIGN_BOOKS_KEY);
}

function campaignBooksCount(n) {
  if (!n) return t('settings.books_all');
  return n === 1 ? t('settings.books_one') : t('settings.books_n', { n });
}

// Search ignores case and accents, and looks in both names and both abbreviations
function foldText(s) {
  return String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

// The chosen manuals come first, then the others, by name
function renderCampaignBooks() {
  const en = getCurrentLang() === 'en';
  const chosen = new Set(readCampaignBooks());
  const books = Object.entries(sourcesData || {}).map(([id, b]) => ({
    id,
    name: (en ? b.name_en : b.name_it || b.name_en) || id,
    other: en ? b.name_it : b.name_en,
    abbr: (en ? b.abbreviation : b.abbreviation_it || b.abbreviation) || id,
    search: foldText([id, b.name_en, b.name_it, b.abbreviation, b.abbreviation_it].join(' ')),
  })).sort((a, b) => chosen.has(b.id) - chosen.has(a.id) || a.name.localeCompare(b.name));
  const rows = books.map((b) => `<label class="cbook" data-search="${esc(b.search)}"><input type="checkbox" value="${esc(b.id)}" ${chosen.has(b.id) ? 'checked' : ''}>`
    + `<span class="cbook-name">${esc(b.name)}${b.other && b.other !== b.name ? `<small lang="${en ? 'it' : 'en'}">${esc(b.other)}</small>` : ''}</span>`
    + `<span class="cbook-abbr">${esc(b.abbr)}</span></label>`).join('');
  return `<details class="legend-box campaign-books"><summary><span>${t('settings.books')}</span><span class="cbook-count" aria-live="polite">${campaignBooksCount(chosen.size)}</span></summary>
    <p class="settings-note">${t('settings.books_hint')}</p>
    <div class="cbook-tools"><input type="search" class="cbook-search" placeholder="${t('settings.books_search')}" aria-label="${t('settings.books_search')}" autocomplete="off">
      <button type="button" class="btn cbook-clear" ${chosen.size ? '' : 'disabled'}>${t('settings.books_clear')}</button></div>
    <div class="cbook-list" role="group" aria-label="${t('settings.books')}">${rows}<p class="cbook-none" hidden>${t('settings.books_none')}</p></div>
  </details>`;
}

function bindCampaignBooks(dlg) {
  const box = dlg.querySelector('.campaign-books');
  if (!box) return;
  const inputs = [...box.querySelectorAll('.cbook input')];
  const clear = box.querySelector('.cbook-clear');
  const search = box.querySelector('.cbook-search');
  const save = () => {
    const ids = inputs.filter((i) => i.checked).map((i) => i.value);
    writeCampaignBooks(ids);
    box.querySelector('.cbook-count').textContent = campaignBooksCount(ids.length);
    clear.disabled = !ids.length;
  };
  inputs.forEach((i) => i.addEventListener('change', save));
  clear.addEventListener('click', () => {
    inputs.forEach((i) => { i.checked = false; });
    save();
    search.focus();
  });
  search.addEventListener('input', () => {
    const q = foldText(search.value.trim());
    let shown = 0;
    box.querySelectorAll('.cbook').forEach((l) => { l.hidden = !l.dataset.search.includes(q); if (!l.hidden) shown++; });
    box.querySelector('.cbook-none').hidden = shown > 0;
  });
  // Enter in the search would submit the form and close the settings
  search.addEventListener('keydown', (e) => { if (e.key === 'Enter') e.preventDefault(); });
}

function renderSettings() {
  const dlg = document.getElementById('settings');
  if (!dlg) return;
  const s = loadSettings();
  const radio = (name, value, label) =>
    `<label class="seg"><input type="radio" name="${name}" value="${value}" ${s[name] === value ? 'checked' : ''}><span>${label}</span></label>`;
  const toggle = (id, on, label, hint) =>
    `<label class="switch-row" for="${id}"><span class="switch-text"><span>${label}</span>${hint ? `<small>${hint}</small>` : ''}</span>`
    + `<input type="checkbox" role="switch" id="${id}" ${on ? 'checked' : ''}><span class="switch" aria-hidden="true"></span></label>`;
  const lang = getCurrentLang();
  dlg.innerHTML = `<form method="dialog" class="settings-card">
    <div class="settings-head">
      <h2 id="settings-title">${t('settings.title')}</h2>
      <button class="settings-close" value="close" aria-label="${t('settings.close')}" title="${t('settings.close')}"><svg class="icon" aria-hidden="true"><use href="#i-x"/></svg></button>
    </div>
    <div class="settings-body">
      <fieldset><legend>${t('settings.theme')}</legend><div class="segmented">
        ${radio('theme', 'auto', t('theme.auto'))}${radio('theme', 'light', t('theme.light'))}${radio('theme', 'dark', t('theme.dark'))}
      </div></fieldset>
      <fieldset><legend>${t('settings.text')}</legend><div class="segmented">
        ${radio('text', 'small', t('text.small'))}${radio('text', 'normal', t('text.normal'))}${radio('text', 'large', t('text.large'))}
      </div></fieldset>
      <fieldset><legend>${t('settings.language')}</legend><div class="segmented">
        <label class="seg"><input type="radio" name="lang" value="it" ${lang === 'it' ? 'checked' : ''}><span>Italiano</span></label>
        <label class="seg"><input type="radio" name="lang" value="en" ${lang === 'en' ? 'checked' : ''}><span>English</span></label>
      </div></fieldset>
      <fieldset class="switches"><legend>${t('settings.display')}</legend>
        ${toggle('set-tips', s.tips, t('settings.tips'), t('settings.tips_hint'))}
        ${toggle('set-toc', s.toc, t('settings.toc'), t('settings.toc_hint'))}
        ${toggle('set-panel', localStorage.getItem(PANEL_KEY) !== '0', t('settings.panel'), t('settings.panel_hint'))}
        ${toggle('set-motion', !s.motion, t('settings.motion'), '')}
      </fieldset>
      <fieldset class="switches"><legend>${t('settings.defaults')}</legend>
        ${toggle('set-include30', s.include30, t('settings.include30'), t('settings.include30_hint'))}
        ${toggle('set-fulltext', localStorage.getItem('crystalball_fulltext') === '1', t('settings.fulltext'), '')}
      </fieldset>
      ${renderCampaignBooks()}
      ${typeof renderLegend === 'function' ? `<details class="legend-box"><summary>${t('settings.legend')}</summary>${renderLegend()}</details>` : ''}
      <p class="settings-note">${t('settings.note')}</p>
      <button type="button" class="btn settings-reset">${t('settings.reset')}</button>
    </div>
  </form>`;

  bindCampaignBooks(dlg);
  dlg.querySelectorAll('input[name=theme]').forEach((r) => r.addEventListener('change', () => saveSettings({ theme: r.value })));
  dlg.querySelectorAll('input[name=text]').forEach((r) => r.addEventListener('change', () => saveSettings({ text: r.value })));
  dlg.querySelectorAll('input[name=lang]').forEach((r) => r.addEventListener('change', () => {
    const sel = document.getElementById('lang-switcher');
    sel.value = r.value;
    sel.dispatchEvent(new Event('change'));
    setTimeout(renderSettings, 400);
  }));
  dlg.querySelector('#set-tips').addEventListener('change', (e) => saveSettings({ tips: e.target.checked }));
  dlg.querySelector('#set-toc').addEventListener('change', (e) => saveSettings({ toc: e.target.checked }));
  dlg.querySelector('#set-motion').addEventListener('change', (e) => saveSettings({ motion: !e.target.checked }));
  dlg.querySelector('#set-include30').addEventListener('change', (e) => saveSettings({ include30: e.target.checked }));
  dlg.querySelector('#set-panel').addEventListener('change', (e) => {
    localStorage.setItem(PANEL_KEY, e.target.checked ? '1' : '0');
    applyPanelState();
  });
  dlg.querySelector('#set-fulltext').addEventListener('change', (e) => {
    localStorage.setItem('crystalball_fulltext', e.target.checked ? '1' : '0');
    const cb = document.getElementById('search-fulltext');
    if (cb && cb.checked !== e.target.checked) { cb.checked = e.target.checked; cb.dispatchEvent(new Event('change')); }
  });
  dlg.querySelector('.settings-reset').addEventListener('click', () => {
    localStorage.removeItem(SETTINGS_KEY);
    localStorage.removeItem(PANEL_KEY);
    applySettings();
    applyPanelState();
    renderSettings();
  });
}

function initSettings() {
  applySettings();
  const btn = document.getElementById('settings-open');
  const dlg = document.getElementById('settings');
  if (!btn || !dlg || typeof dlg.showModal !== 'function') return;
  btn.addEventListener('click', () => {
    setMoreOpen(false);
    renderSettings();
    dlg.showModal();
  });
  dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });  // click on the backdrop
  dlg.addEventListener('close', () => btn.focus());
}

// ── Back button and Esc ──────────────────────────────────────────────────

// Sections with no entries of their own: a slug in the address is ignored there
const ROUTE_LIST_ONLY = new Set(['prepared', 'learned', 'translation-status']);

async function findRouteItem(route) {
  if (!route.slug || ROUTE_LIST_ONLY.has(route.tab)) return null;
  const data = await loadData(route.tab, { quiet: true });
  return (data && data.find((d) => d.slug === route.slug)) || null;
}

// The address changed (Back/Forward, edited by hand): open the section and the entry it names.
async function applyRoute() {
  const route = parseHash(location.hash);
  if (!route) return;
  applyingRoute++;
  try {
    if (route.tab !== currentTab) {
      await activateTab(route.tab, { detail: false });
    }
    const open = !detailPanel.classList.contains('hidden');
    const item = await findRouteItem(route);
    if (!item) {
      if (open) closeDetail({ viaHistory: true });
      if (route.slug) history.replaceState(null, '', buildHash(route.tab)); // unknown entry: the section only
    } else if (!(open && detailTab === route.tab && detailPanel.dataset.activeSlug === item.slug)) {
      detailDepth = history.state && history.state.cbDetail ? history.state.depth || 1 : 0;
      showDetail(item, route.tab, { fromHistory: true });
    }
  } finally {
    applyingRoute--;
  }
}

function initHistory() {
  // popstate also fires when the hash is edited by hand
  window.addEventListener('popstate', () => {
    if (unwindTo !== null) { finishUnwind(); return; }
    applyRoute();
  });
  detailPanel.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('a.spell-ref');
    if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    openEntry(a.dataset.refCat, a.dataset.refSlug);
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (tipFor) { hideTip(); return; }
    if (document.querySelector('dialog[open]')) return; // the dialog closes itself
    if (document.body.classList.contains('more-open')) { setMoreOpen(false); return; }
    if (document.body.classList.contains('panel-drawer-open')) { setDrawer(false); return; }
    if (!detailPanel.classList.contains('hidden')) closeDetail();
  });
}

// ── Manuals: multiple-choice filter and campaign books (#35) ─────────────
//
// Campaign books: the manuals the DM allows, saved in localStorage (CAMPAIGN_KEY, array of data/sources.json ids).
// When set they filter every list tab, until switched off for the session from the bar next to the result count.

const CAMPAIGN_KEY = 'crystalball_campaign_books';
const BOOK_TABS = new Set(['spells', 'feats', 'skills', 'classes', 'races', 'equipment', 'monsters']);
const BOOK_GROUPS = ['core', 'complete', 'supplement', 'fr', 'eberron', 'setting', 'adventure', 'other'];
let booksMasterMap = null;   // data/books-master.json by abbreviation and by normalised English title
let bookFilterByTab = {};    // tab → Set of ids chosen in the "Manuals" filter (empty = all)
let campaignOff = false;     // campaign books switched off for this session

// data/sources.json id of the manual an entry comes from ('' if the data do not say)
function itemBookKey(item) {
  if (!sourcesData) return '';
  const src = item.source;
  if (src && src !== 'dndtools' && sourcesData[src]) return src;
  if (src && sourceSlugMap && sourceSlugMap[src]) return sourceSlugMap[src];
  const sb = '_base_source_book' in item ? item._base_source_book : item.source_book;
  if (sb && sourceBookMap) {
    const n = String(sb).toLowerCase();
    const k = sourceBookMap[n] || sourceBookMap[n.replace(/\s+v\.?3\.[05]$/, '').replace(/:\s.*$/, '').trim()];
    if (k) return k;
  }
  if (item.book_id && sourcesData[item.book_id]) return item.book_id;
  return '';
}

function normBookTitle(s) {
  return String(s || '').toLowerCase().replace(/\(3\.0\)|\s+v\.?3\.5$/g, '').trim();
}

function buildBooksMasterMap(list) {
  const map = {};
  (list || []).forEach((b) => {
    if (b.abbreviation) map['id:' + b.abbreviation] = b;
    map['t:' + normBookTitle(b.title_en)] = b;
  });
  return map;
}

// Group of a manual in the picker: core, complete, supplement, fr, eberron, setting, adventure, other
function bookGroup(key) {
  const info = (sourcesData && sourcesData[key]) || {};
  if (key === 'SRD') return 'core';
  if (/^complete\b/i.test(info.name_en || '')) return 'complete';
  const b = booksMasterMap && (booksMasterMap['id:' + key] || booksMasterMap['t:' + normBookTitle(info.name_en)]);
  if (!b) return 'other';
  if (b.type === 'core') return 'core';
  if (b.type === 'adventure') return 'adventure';
  if (b.setting === 'Forgotten Realms') return 'fr';
  if (b.setting === 'Eberron') return 'eberron';
  if (b.type === 'setting' || b.setting) return 'setting';
  if (b.type === 'supplement') return 'supplement';
  return 'other';
}

function bookName(key) {
  const i = sourcesData && sourcesData[key];
  if (!i) return key;
  return getCurrentLang() === 'en' ? i.name_en : (i.name_it || i.name_en);
}

function bookAbbr(key) {
  const i = sourcesData && sourcesData[key];
  if (!i) return '';
  return getCurrentLang() === 'en' ? i.abbreviation : (i.abbreviation_it || i.abbreviation);
}

// Campaign books saved by the DM (array of data/sources.json ids; [] = none)
function getCampaignBooks() {
  let ids;
  try { ids = JSON.parse(localStorage.getItem(CAMPAIGN_KEY) || '[]'); } catch { ids = []; }
  if (!Array.isArray(ids)) return [];
  return [...new Set(ids.filter((id) => typeof id === 'string' && id && (!sourcesData || sourcesData[id])))];
}

// Save the campaign books; an empty list or null removes them. Returns the saved list.
function setCampaignBooks(ids) {
  const list = [...new Set((Array.isArray(ids) ? ids : []).filter((id) => typeof id === 'string' && id
    && (!sourcesData || sourcesData[id])))];
  if (list.length) localStorage.setItem(CAMPAIGN_KEY, JSON.stringify(list));
  else localStorage.removeItem(CAMPAIGN_KEY);
  if (typeof onCampaignChange === 'function') onCampaignChange();
  return list;
}

// Entries allowed by the campaign books (if any and not switched off; entries without a known manual stay) and by the chosen manuals (if any)
function filterByBooks(data, campaign, chosen) {
  const c = campaign && campaign.size ? campaign : null;
  const f = chosen && chosen.size ? chosen : null;
  if (!c && !f) return data;
  return data.filter((item) => {
    const k = itemBookKey(item);
    // the manual of an entry without one is unknown, not forbidden: the campaign keeps it (shown as "no manual")
    return (!c || !k || c.has(k)) && (!f || f.has(k));
  });
}

function activeCampaignSet() {
  const ids = getCampaignBooks();
  return !campaignOff && ids.length ? new Set(ids) : null;
}

function applyBookFilters(data) {
  return filterByBooks(data, activeCampaignSet(), bookFilterByTab[currentTab]);
}

// "Manuals" button in the filters of every list tab, and the campaign bar next to the result count
function mountBookFilter() {
  if (!BOOK_TABS.has(currentTab)) return;
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.id = 'filter-books';
  btn.className = 'books-btn';
  btn.addEventListener('click', () => openBookPicker('filter'));
  const count = filtersDiv.querySelector('#result-count');
  filtersDiv.insertBefore(btn, count);
  updateBookFilterButton();
}

function updateBookFilterButton() {
  const btn = document.getElementById('filter-books');
  if (!btn) return;
  const sel = bookFilterByTab[currentTab];
  btn.textContent = sel && sel.size ? t('books.filter_n', { n: sel.size }) : t('books.filter_all');
  btn.classList.toggle('active', !!(sel && sel.size));
}

function renderCampaignBar() {
  const bar = document.getElementById('search-bar');
  let el = document.getElementById('campaign-bar');
  const ids = getCampaignBooks();
  if (!BOOK_TABS.has(currentTab) || !ids.length) { if (el) el.remove(); return; }
  if (!el) {
    el = document.createElement('div');
    el.id = 'campaign-bar';
    el.className = 'campaign-bar';
    el.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      if (b.dataset.act === 'edit') openBookPicker('campaign');
      if (b.dataset.act === 'toggle') { campaignOff = !campaignOff; renderCampaignBar(); renderResults(); }
    });
  }
  bar.insertBefore(el, filtersDiv);
  el.classList.toggle('off', campaignOff);
  const label = campaignOff ? t('books.campaign_off') : t('books.campaign_n', { n: ids.length });
  el.innerHTML = `<span class="campaign-label">${esc(label)}</span>`
    + `<button type="button" data-act="edit">${esc(t('books.change'))}</button>`
    + `<button type="button" data-act="toggle" aria-pressed="${!campaignOff}">${esc(campaignOff ? t('books.turn_on') : t('books.turn_off'))}</button>`;
}

function onCampaignChange() {
  if (typeof document === 'undefined') return;
  renderCampaignBar();
  if (BOOK_TABS.has(currentTab)) renderResults();
}

// Picker dialog. mode 'filter': manuals of this tab, Apply or save as campaign books; mode 'campaign': every manual.
async function openBookPicker(mode) {
  const data = (await loadData(currentTab, { quiet: true })) || [];
  const counts = {};
  data.forEach((item) => { const k = itemBookKey(item); if (k) counts[k] = (counts[k] || 0) + 1; });
  const campaign = activeCampaignSet();
  let keys = mode === 'campaign' ? Object.keys(sourcesData || {}) : Object.keys(counts);
  if (mode === 'filter' && campaign) keys = keys.filter((k) => campaign.has(k));
  const checked = new Set(mode === 'campaign' ? getCampaignBooks() : [...(bookFilterByTab[currentTab] || [])]);

  let dlg = document.getElementById('book-picker');
  if (!dlg) {
    dlg = document.createElement('dialog');
    dlg.id = 'book-picker';
    dlg.className = 'book-picker';
    document.body.appendChild(dlg);
  }
  const groups = {};
  keys.forEach((k) => { (groups[bookGroup(k)] = groups[bookGroup(k)] || []).push(k); });
  const list = BOOK_GROUPS.filter((g) => groups[g]).map((g) => {
    const items = groups[g].sort((a, b) => bookName(a).localeCompare(bookName(b))).map((k) => {
      const abbr = bookAbbr(k);
      const n = counts[k] || 0;
      return `<label class="book-item" data-search="${esc((bookName(k) + ' ' + abbr + ' ' + k).toLowerCase())}">`
        + `<input type="checkbox" value="${esc(k)}"${checked.has(k) ? ' checked' : ''}>`
        + `<span class="book-name">${esc(bookName(k))}</span>`
        + (abbr ? `<span class="book-abbr">${esc(abbr)}</span>` : '')
        + `<span class="book-count">${n ? n : ''}</span></label>`;
    }).join('');
    return `<fieldset class="book-group"><legend>${esc(t('books.group.' + g))}</legend>${items}</fieldset>`;
  }).join('');
  const isCampaign = mode === 'campaign';
  dlg.innerHTML = `<form method="dialog" class="book-picker-form">
    <h2>${esc(isCampaign ? t('books.campaign_title') : t('books.filter_title'))}</h2>
    <p class="book-hint">${esc(isCampaign ? t('books.campaign_hint') : (campaign ? t('books.filter_hint_campaign') : t('books.filter_hint')))}</p>
    <input type="search" class="book-search" placeholder="${esc(t('books.search'))}" aria-label="${esc(t('books.search'))}" autocomplete="off">
    <div class="book-tools">
      <button type="button" data-act="all">${esc(t('filter.levels_all'))}</button>
      <button type="button" data-act="none">${esc(t('filter.levels_none'))}</button>
      <span class="book-sel-n" aria-live="polite"></span>
    </div>
    <div class="book-list">${list || `<p class="book-hint">${esc(t('books.empty'))}</p>`}</div>
    <div class="book-actions">
      ${isCampaign
        ? `<button type="button" data-act="clear-campaign" class="danger">${esc(t('books.campaign_clear'))}</button>`
        : `<button type="button" data-act="save-campaign">${esc(t('books.save_campaign'))}</button>`}
      <button type="button" data-act="cancel">${esc(t('books.cancel'))}</button>
      <button type="button" data-act="ok" class="primary">${esc(isCampaign ? t('books.save') : t('books.apply'))}</button>
    </div>
  </form>`;

  const boxes = () => [...dlg.querySelectorAll('.book-item input')];
  const visible = () => boxes().filter((cb) => !cb.closest('.book-item').hidden);
  const chosen = () => boxes().filter((cb) => cb.checked).map((cb) => cb.value);
  const updateN = () => { dlg.querySelector('.book-sel-n').textContent = t('books.selected_n', { n: chosen().length }); };
  dlg.querySelector('.book-search').addEventListener('input', (e) => {
    const q = e.target.value.trim().toLowerCase();
    dlg.querySelectorAll('.book-item').forEach((el) => { el.hidden = !!q && !el.dataset.search.includes(q); });
    dlg.querySelectorAll('.book-group').forEach((fs) => { fs.hidden = ![...fs.querySelectorAll('.book-item')].some((el) => !el.hidden); });
  });
  dlg.querySelector('.book-list').addEventListener('change', updateN);
  dlg.querySelector('.book-picker-form').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-act]');
    if (!b) return;
    const act = b.dataset.act;
    if (act === 'all' || act === 'none') { visible().forEach((cb) => { cb.checked = act === 'all'; }); updateN(); return; }
    if (act === 'save-campaign') {
      campaignOff = false;
      setCampaignBooks(chosen());
      bookFilterByTab[currentTab] = new Set();
      updateBookFilterButton();
      updateFilterCount();
    } else if (act === 'clear-campaign') {
      setCampaignBooks([]);
    } else if (act === 'ok') {
      if (isCampaign) { campaignOff = false; setCampaignBooks(chosen()); }
      else {
        const sel = chosen();
        bookFilterByTab[currentTab] = new Set(sel.length === keys.length ? [] : sel);
        updateBookFilterButton();
        updateFilterCount();
        renderResults();
      }
    }
    dlg.close();
  });
  updateN();
  dlg.showModal();
  dlg.querySelector('.book-search').focus();
}

// ── Altezza dell'app sui browser senza `dvh` ─────────────────────────────
// Lì `.app` resterebbe alta quanto il contenuto e la barra in basso salirebbe a metà schermo
// quando un filtro lascia poche voci; 100vh di riserva copre anche la barra del browser.
function fitAppHeight() {
  if (CSS.supports('height', '100dvh')) return;
  const app = document.querySelector('.app');
  if (!app) return;
  const fit = () => { app.style.height = `${window.innerHeight}px`; };
  fit();
  window.addEventListener('resize', fit);
  window.addEventListener('orientationchange', fit);
}

// ── Init ─────────────────────────────────────────────────────────────────

async function initApp() {
  fitAppHeight();
  await loadI18n();
  await loadSources();
  initSettings();
  initTips();
  updateTabLabels();
  updateStaticLabels();
  searchInput.placeholder = t('search.placeholder');
  initLangSwitcher();
  initHeaderToggle();
  initFullTextToggle();
  initNav();
  initFiltersToggle();
  initSidePanel();
  initHistory();
  // Opened on an address: start on that section, then on that entry (the address decides which entry is open)
  const route = parseHash(location.hash);
  if (route && route.tab !== currentTab) {
    applyingRoute++;
    try { await activateTab(route.tab, { save: false, detail: false }); } finally { applyingRoute--; }
  } else {
    await buildFilters();
    restoreTabState(currentTab);
    await renderResults();
    restoreTabView(currentTab, { detail: false });
  }
  renderSidePanel();
  preparedTabOnDesktop();  // #/preparati on the desktop: the side panel shows them
  if (route && route.slug) {
    // the section gets its own entry below the detail: Back closes the detail, a second Back leaves the app
    history.replaceState(null, '', buildHash(route.tab));
    if (!ROUTE_LIST_ONLY.has(route.tab)) await openEntry(route.tab, route.slug);
  }
  updateContentHeight();
  window.addEventListener('resize', updateContentHeight);
  registerServiceWorker();
}

window.addEventListener('pagehide', saveTabState);
initApp();
