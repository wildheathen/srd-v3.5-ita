"""Sito costruito per GitHub Pages, indice leggero e uso offline (issue #38)."""
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_index  # noqa: E402
import build_site  # noqa: E402

DATA = ROOT / 'data'


def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp('site') / 'srd-v3.5-ita'
    info = build_site.build(out, version='abc1234')
    return out, info


# ── Indice leggero e pezzi ───────────────────────────────────────────────

@pytest.mark.parametrize('cat', list(build_index.SPLIT))
def test_index_has_the_same_entries_as_the_whole_file(site, cat):
    """Stesse voci, stesso ordine, e per ogni voce i campi della lista uguali a quelli del file intero."""
    out, _ = site
    base = load(DATA / f'{cat}.json')
    index = load(out / 'data/index' / f'{cat}.json')
    assert [e['slug'] for e in index] == [e['slug'] for e in base]
    fields = build_index.COMMON + build_index.SPLIT[cat]
    for e, i in zip(base, index):
        assert {k: v for k, v in i.items() if k != '_k'} == {f: e[f] for f in fields if f in e}


@pytest.mark.parametrize('cat', list(build_index.SPLIT))
def test_overlay_index_has_the_list_fields_of_the_overlay(site, cat):
    out, _ = site
    overlay = {o['slug']: o for o in load(DATA / 'i18n/it' / f'{cat}.json')}
    index = load(out / 'data/index/it' / f'{cat}.json')
    fields = build_index.COMMON + build_index.SPLIT[cat]
    assert len({i['slug'] for i in index}) == len(index)
    for i in index:
        assert i == {f: overlay[i['slug']][f] for f in fields if f in overlay[i['slug']]}
    # nessun nome tradotto perso
    assert {s for s, o in overlay.items() if 'name' in o} == {i['slug'] for i in index if 'name' in i}


@pytest.mark.parametrize('cat', list(build_index.SPLIT))
def test_pieces_hold_every_whole_entry_once(site, cat):
    """Messi in fila, i pezzi rifanno il file intero; ogni voce sta nel pezzo che dice l'indice (_k)."""
    out, info = site
    n = info['split'][cat]['shards']
    base = load(DATA / f'{cat}.json')
    index = {i['slug']: i['_k'] for i in load(out / 'data/index' / f'{cat}.json')}
    pieces = [load(out / 'data/detail' / cat / f'{k}.json') for k in range(n)]
    assert [e for p in pieces for e in p] == base
    assert all(index[e['slug']] == k for k, p in enumerate(pieces) for e in p)
    overlay = load(DATA / 'i18n/it' / f'{cat}.json')
    ov_pieces = [load(out / 'data/detail/it' / cat / f'{k}.json') for k in range(n)]
    assert sorted((e['slug'] for p in ov_pieces for e in p)) == sorted(o['slug'] for o in overlay if o['slug'] in index)
    assert all(index[o['slug']] == k for k, p in enumerate(ov_pieces) for o in p)
    by_slug = {o['slug']: o for o in overlay}
    assert all(o == by_slug[o['slug']] for p in ov_pieces for o in p)
    assert max(len(json.dumps(p, ensure_ascii=False, separators=(',', ':')).encode()) for p in pieces) < 400_000 \
        or cat == 'rules'  # una pagina di regole da sola può superare la misura di un pezzo


def test_monster_list_is_light(site):
    """Criterio della issue: la lista Mostri in italiano sotto i 2 MB (qui anche prima della compressione)."""
    out, _ = site
    size = sum((out / 'data/index' / p).stat().st_size for p in ('monsters.json', 'it/monsters.json'))
    assert size < 2_000_000


def test_shards_are_consecutive_and_bounded():
    entries = [{'slug': str(i), 'x': 'a' * 40} for i in range(10)]
    ks = build_index.shard_numbers(entries, limit=120)
    assert ks == sorted(ks) and ks[0] == 0
    assert ks == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
    assert build_index.shard_numbers([{'slug': 'big', 'x': 'a' * 500}], limit=120) == [0]


def test_data_version_changes_only_with_the_data(tmp_path):
    for f in ['spells.json', 'sources.json', 'translation-status.json']:
        (tmp_path / f).write_text('[]' if f != 'sources.json' else '{}', encoding='utf-8')
    (tmp_path / 'i18n/it').mkdir(parents=True)
    (tmp_path / 'i18n/it/spells.json').write_text('[]', encoding='utf-8')
    v1 = build_index.data_version(tmp_path)
    (tmp_path / 'translation-status.json').write_text('{"generated_at":"oggi"}', encoding='utf-8')
    assert build_index.data_version(tmp_path) == v1
    (tmp_path / 'i18n/it/spells.json').write_text('[{"slug":"x","name":"X"}]', encoding='utf-8')
    assert build_index.data_version(tmp_path) != v1


# ── Sito: cache-busting, service worker, manifest ────────────────────────

def test_cache_busting_and_service_worker_versions(site):
    out, info = site
    html = (out / 'index.html').read_text(encoding='utf-8')
    for name in ('frontend/style.css', 'frontend/i18n.js', 'frontend/app.js'):
        assert f'{name}?v=abc1234"' in html
    sw = (out / 'sw.js').read_text(encoding='utf-8')
    assert '__APP_VERSION__' not in sw and '__DATA_VERSION__' not in sw
    assert f"const APP_VERSION = 'abc1234'" in sw and f"const DATA_VERSION = '{info['data']}'" in sw
    assert load(out / 'data/index/manifest.json')['version'] == info['data']


def test_service_worker_saves_every_file_the_page_needs(site):
    """Tutti i file locali che index.html chiede (con lo stesso ?v=) sono nella lista dell'installazione, ed esistono."""
    out, _ = site
    files = build_site.precache_list((out / 'sw.js').read_text(encoding='utf-8'))
    html = (out / 'index.html').read_text(encoding='utf-8')
    asked = [u for u in re.findall(r'(?:href|src)="([^"#]+)"', html) if not u.startswith(('http', '//'))]
    assert asked and set(asked) <= set(files), set(asked) - set(files)
    for f in files:
        assert (out / f.split('?')[0]).is_file(), f
    assert 'index.html' in files


def test_manifest_and_icons(site):
    out, _ = site
    m = load(out / 'manifest.webmanifest')
    assert m['start_url'] == './' and m['scope'] == './' and m['display'] == 'standalone'
    sizes = set()
    for icon in m['icons']:
        p = out / icon['src'].split('?')[0]
        assert p.is_file(), icon['src']
        if icon['type'] == 'image/png':
            w, h = struct.unpack('>II', p.read_bytes()[16:24])
            assert f'{w}x{h}' == icon['sizes']
            sizes.add(w)
    assert {192, 512} <= sizes
    assert any(i.get('purpose') == 'maskable' for i in m['icons'])


def test_paths_are_relative_for_github_pages():
    """Il sito sta in /srd-v3.5-ita/: niente percorsi assoluti verso la radice del dominio."""
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    assert not re.search(r'(?:href|src)="/(?!/)', html)
    assert "register('sw.js')" in (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    for u in build_site.precache_list((ROOT / 'sw.js').read_text(encoding='utf-8').replace('__APP_VERSION__', 'x')):
        assert not u.startswith('/')


def test_site_has_the_other_pages_and_data(site):
    out, _ = site
    assert (out / 'catalogo.html').is_file()
    for name in build_site.DATA_FILES:
        assert (out / 'data' / f'{name}.json').is_file()
    assert (out / 'data/translation-status-index.json').is_file()
    assert (out / 'data/i18n/it/monsters.json').is_file()


def test_deploy_uses_the_build_script():
    wf = (ROOT / '.github/workflows/deploy.yml').read_text(encoding='utf-8')
    assert 'python scripts/build_site.py --out _site' in wf
    assert wf.index('Run tests') < wf.index('build_site.py')


# ── App vera (node): una richiesta per file, voce intera dal suo pezzo ───

NODE_LOAD = r"""
const fs=require('fs'),path=require('path'),vm=require('vm');
const [,,appPath,i18nPath,siteDir,mode]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const m=src.match(new RegExp('^(?:async )?function '+n+'\\(','m'));if(!m)throw new Error('manca '+n);
  const a=m.index;return src.slice(a,src.indexOf('\n}',a)+2)};
const calls={};
const unversioned=[];
const fetch=async(full)=>{const [url,q]=full.split('?');if(!/(^|&)v=test9(&|$)/.test(q||''))unversioned.push(full);calls[url]=(calls[url]||0)+1;
  const p=path.join(siteDir,url);await new Promise(r=>setTimeout(r,5));
  if(mode==='nosplit'&&url.includes('/index/'))return{ok:false,status:404,json:async()=>{throw new Error('404')}};
  if(!fs.existsSync(p))return{ok:false,status:404,json:async()=>{throw new Error('404')}};
  return{ok:true,status:200,json:async()=>JSON.parse(fs.readFileSync(p,'utf8'))}};
const ctx=vm.createContext({console,fetch,localStorage:{getItem(){return null},setItem(){}},
  navigator:{onLine:true},window:{CB_VERSION:'test9'},resultsList:{innerHTML:''},t:k=>k,setTimeout});
vm.runInContext(fs.readFileSync(i18nPath,'utf8')+';currentLang="it";',ctx);
vm.runInContext("const DATA_BASE='data';let dataCache={};let splitManifestPromise=null;const pendingData={};const detailPieces={};"
  +['loadSplitManifest','isSplit','readJsonWithProgress','fetchJson','loadData','loadFullItem'].map(fn).join('\n')
  +';this.api={loadData,loadFullItem,applyOverlay,mergeMachineOverlay};',ctx);
(async()=>{
  const api=ctx.api;
  const [a,b,c]=await Promise.all([api.loadData('monsters'),api.loadData('monsters',{quiet:true}),api.loadData('monsters')]);
  const sameObj=a===b&&b===c;
  const base=JSON.parse(fs.readFileSync(path.join(siteDir,'data/monsters.json'),'utf8'));
  const ov=JSON.parse(fs.readFileSync(path.join(siteDir,'data/i18n/it/monsters.json'),'utf8'));
  const om={};ov.forEach(o=>om[o.slug]=o);
  // in italiano l'app aggiunge la traduzione automatica (data/i18n/it-machine/, #50) dove manca quella vera
  const mp=path.join(siteDir,'data/i18n/it-machine/monsters.json');
  const mm={};if(fs.existsSync(mp))JSON.parse(fs.readFileSync(mp,'utf8')).forEach(o=>mm[o.slug]=o);
  const whole=api.applyOverlay(base,api.mergeMachineOverlay(om,mm));
  const picks=[0,1,Math.floor(a.length/2),a.length-1].map(i=>a[i]);
  const got=await Promise.all(picks.map(it=>api.loadFullItem(it,'monsters')));
  const want=picks.map(it=>whole.find(e=>e.slug===it.slug));
  const listSame=JSON.stringify(a.map(e=>[e.slug,e.name,e._name_en||'',e.type,e.challenge_rating]))
    ===JSON.stringify(whole.map(e=>[e.slug,e.name,e._name_en||'',e.type,e.challenge_rating]));
  console.log(JSON.stringify({sameObj,n:a.length,hasK:a[0]._k!==undefined,listSame,
    detailSame:JSON.stringify(got)===JSON.stringify(want),calls,unversioned}));
})().catch(e=>{console.error(e);process.exit(1)});
"""


def run_node(tmp_path, site_dir, mode='split'):
    js = tmp_path / 'load.js'
    js.write_text(NODE_LOAD, encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(ROOT / 'frontend/i18n.js'),
                          str(site_dir), mode], capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_loads_each_file_once_and_opens_entries_from_their_piece(site, tmp_path):
    out, _ = site
    r = run_node(tmp_path, out)
    assert r['sameObj'] and r['hasK'] and r['n'] == len(load(DATA / 'monsters.json'))
    assert r['listSame'], 'la lista dall\'indice deve avere nomi, tipi e GS del file intero'
    assert r['detailSame'], 'la voce aperta dal pezzo deve essere uguale a quella del file intero'
    calls = r['calls']
    assert not r['unversioned'], r['unversioned']
    assert all(n == 1 for n in calls.values()), calls
    assert 'data/monsters.json' not in calls and 'data/i18n/it/monsters.json' not in calls
    assert {'data/index/monsters.json', 'data/index/it/monsters.json'} <= set(calls)


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_without_index_loads_the_whole_files_once(site, tmp_path):
    """Copia locale senza build: niente manifest dell'indice, l'app carica i file interi come prima, una volta."""
    out, _ = site
    r = run_node(tmp_path, out, mode='nosplit')
    assert r['sameObj'] and not r['hasK'] and r['listSame'] and r['detailSame']
    calls = r['calls']
    assert not r['unversioned'], r['unversioned']
    assert calls.get('data/monsters.json') == 1 and calls.get('data/i18n/it/monsters.json') == 1
    assert not any('/detail/' in u for u in calls)


# ── Versione dell'app su ogni file chiesto; nessuna chiave grezza a video ─

def test_every_fetch_of_local_files_carries_the_app_version():
    """Bug visto sulle Pages: app.js nuovo con it.json vecchio (copia del browser di 10 minuti) mostrava le chiavi.
    Ogni fetch del frontend passa da versioned(), che aggiunge ?v=<versione dell'app>."""
    bad = []
    for f in sorted((ROOT / 'frontend').glob('*.js')):
        src = f.read_text(encoding='utf-8')
        for m in re.finditer(r'\bfetch\(', src):
            if not src.startswith('versioned(', m.end()):
                line = src.count('\n', 0, m.start()) + 1
                bad.append(f'{f.name}:{line}: {src[m.start():m.start() + 70]}')
    assert not bad, 'fetch senza versioned():\n' + '\n'.join(bad)


def test_app_version_is_written_into_the_page(site):
    out, _ = site
    src = (ROOT / 'index.html').read_text(encoding='utf-8')
    assert src.index("window.CB_VERSION = 'dev'") < src.index('frontend/i18n.js')
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert "window.CB_VERSION = 'abc1234'" in html and "CB_VERSION = 'dev'" not in html
    # stessa versione del service worker: cambia l'app, si butta tutta la cache dell'app
    assert "const APP_VERSION = 'abc1234'" in (out / 'sw.js').read_text(encoding='utf-8')


def test_data_version_covers_the_generated_files(tmp_path):
    """La cache dei dati resta tra due deploy solo se ogni file dei dati pubblicato è identico, indice compreso."""
    (tmp_path / 'data').mkdir()
    (tmp_path / 'data/spells.json').write_text('[{"slug":"a","name":"A","desc_html":"x"}]', encoding='utf-8')
    v1 = build_index.build(tmp_path / 'data', tmp_path / 'out')['version']
    assert build_index.build(tmp_path / 'data', tmp_path / 'out2')['version'] == v1
    old = build_index.COMMON
    try:
        build_index.COMMON = old + ['desc_html']   # stesso dato, indice diverso
        assert build_index.build(tmp_path / 'data', tmp_path / 'out3')['version'] != v1
    finally:
        build_index.COMMON = old


def test_every_literal_ui_key_exists_in_both_languages():
    app = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    keys = set(re.findall(r"\bt\('([a-z0-9_.]+[a-z0-9_])'", app)) | set(re.findall(r'data-i18n="([^"]+)"', html))
    assert len(keys) > 100
    for lang in ('it', 'en'):
        strings = load(ROOT / f'frontend/i18n/{lang}.json')
        missing = sorted(k for k in keys if k not in strings)
        assert not missing, f'{lang}.json: mancano {missing}'


NODE_T = r"""
const fs=require('fs'),vm=require('vm');
const [,,i18nPath]=process.argv;
const files={'frontend/i18n/it.json':{'a.solo_it':'Solo italiano','b.both':'Entrambe','c.vuota':''},
             'frontend/i18n/en.json':{'b.both':'Both','d.only_en':'Only English ${n}','c.vuota':'Empty'}};
const urls=[];
const fetch=async(u)=>{urls.push(u);const k=u.split('?')[0];
  return k in files?{ok:true,json:async()=>files[k]}:{ok:false,status:404}};
const warns=[];
const ctx=vm.createContext({console:{log(){},warn:(...a)=>warns.push(a.join(' '))},fetch,
  localStorage:{getItem(){return null},setItem(){}},window:{CB_VERSION:'v42'}});
vm.runInContext(fs.readFileSync(i18nPath,'utf8'),ctx);
(async()=>{
  await vm.runInContext('loadI18n("it")',ctx);
  const t=k=>vm.runInContext('t',ctx)(k,{n:3});
  const out={it:t('a.solo_it'),both:t('b.both'),en:t('d.only_en'),none:t('filters.toggle_missing'),
    none2:t('filters.toggle_missing'),empty:t('c.vuota'),urls,warns};
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_missing_ui_key_shows_english_or_a_readable_label(tmp_path):
    js = tmp_path / 't.js'
    js.write_text(NODE_T, encoding='utf-8')
    r = json.loads(subprocess.run(['node', str(js), str(ROOT / 'frontend/i18n.js')], capture_output=True,
                                  encoding='utf-8', check=True).stdout)
    assert r['it'] == 'Solo italiano' and r['both'] == 'Entrambe' and r['empty'] == ''
    assert r['en'] == 'Only English 3'
    assert r['none'] == r['none2'] == 'Toggle missing'
    assert sorted(r['urls']) == ['frontend/i18n/en.json?v=v42', 'frontend/i18n/it.json?v=v42']
    # un avviso per chiave mancante, non uno per chiamata
    assert len(r['warns']) == 2 and any('d.only_en' in w for w in r['warns'])
    assert any('filters.toggle_missing' in w and 'en.json' in w for w in r['warns'])


# ── Service worker vero (sw.js) con rete e cache finte ───────────────────

NODE_SW = r"""
const fs=require('fs'),vm=require('vm');
const [,,swPath]=process.argv;
const BASE='https://x.test/srd/';
const stores=new Map();
const bare=u=>u.split('?')[0];
const abs=r=>new URL(typeof r==='string'?r:r.url,BASE).href;
const open=async n=>{if(!stores.has(n))stores.set(n,new Map());const m=stores.get(n);return{
  put:async(k,v)=>{m.set(abs(k),await v.text())},
  match:async(k,o={})=>{const u=abs(k);const hit=m.has(u)?u:o.ignoreSearch?[...m.keys()].find(x=>bare(x)===bare(u)):undefined;
    return hit===undefined?undefined:new Response(m.get(hit))},
  addAll:async rs=>{for(const r of rs){const x=await net(r);if(!x.ok)throw new Error('404');m.set(abs(r),await x.text())}},
  keys:async()=>[...m.keys()]}};
let online=true,server='v1',asked=[];
const net=async r=>{const u=abs(r);asked.push(u.slice(BASE.length));if(!online)throw new TypeError('rete');
  return new Response(u===BASE||/index\.html/.test(u)?"window.CB_VERSION = '"+server+"';":server+' '+bare(u).slice(BASE.length))};
const listeners={};
const self={registration:{scope:BASE},location:{origin:'https://x.test'},skipWaiting:async()=>{},clients:{claim:async()=>{}},
  addEventListener:(n,f)=>{listeners[n]=f}};
class Req{constructor(u,o={}){this.url=abs(u);this.method='GET';this.mode=o.mode||u.mode||'cors'}}
const ctx=vm.createContext({self,caches:{open,keys:async()=>[...stores.keys()],delete:async n=>stores.delete(n)},
  fetch:net,Request:Req,Response,URL,setTimeout,console});
vm.runInContext(fs.readFileSync(swPath,'utf8').replace('__APP_VERSION__','v1').replace('__DATA_VERSION__','d1'),ctx);
const wait=async(n,e={})=>{let p;listeners[n]({...e,waitUntil:x=>{p=x}});await p};
const get=async(u,mode)=>{let p;listeners.fetch({request:new Req(u,{mode}),respondWith:x=>{p=x}});
  try{return await (await p).text()}catch(e){return 'ERRORE '+e.message}};
(async()=>{
  const o={};
  await wait('install');await wait('activate');
  o.firstVisitMissing=await (await open('cb-data-d1')).match('data/index/spells.json')===undefined;
  o.told=[];
  await wait('message',{source:{postMessage:m=>o.told.push(m)},data:{type:'save',urls:[BASE+'data/index/spells.json?v=v1',BASE+'data/translation-status-it.json?v=v1&t=5',
    'https://altro.test/data/x.json']}});
  o.saved=[...stores.get('cb-data-d1').keys()].map(u=>u.slice(BASE.length)).sort();
  asked=[];o.own=await get('frontend/app.js?v=v1');await get('data/index/spells.json?v=v1');o.askedForSaved=asked.slice();
  server='v2';   // deploy nuovo, service worker ancora vecchio
  o.newApp=await get('frontend/app.js?v=v2');
  o.newData=await get('data/index/spells.json?v=v2');
  o.page=await get('',  'navigate');
  online=false;
  o.offPage=await get('','navigate');
  o.offApp=await get('frontend/app.js?v=v1');
  o.offAppOther=await get('frontend/app.js?v=v2');
  o.offData=await get('data/index/spells.json?v=v1');
  o.offDataOther=await get('data/index/spells.json?v=v2');
  o.offNever=await get('data/index/feats.json?v=v1');
  console.log(JSON.stringify(o));
})().catch(e=>{console.error(e);process.exit(1)});
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_service_worker_never_mixes_two_releases(tmp_path):
    js = tmp_path / 'sw_test.js'
    js.write_text(NODE_SW, encoding='utf-8')
    r = json.loads(subprocess.run(['node', str(js), str(ROOT / 'sw.js')], capture_output=True, encoding='utf-8',
                                  check=True).stdout)
    # prima visita: i dati chiesti prima che il service worker fosse attivo si salvano su richiesta della pagina
    assert r['firstVisitMissing']
    assert r['saved'] == ['data/books-master.json', 'data/class-names.json', 'data/index/manifest.json',
                          'data/index/spells.json', 'data/sources.json']
    # la pagina sa così se è di un altro rilascio (avviso «Ricarica»)
    assert r['told'] == [{'type': 'version', 'app': 'v1'}]
    # stessa versione: dalla copia, senza rete
    assert r['own'] == 'v1 frontend/app.js' and r['askedForSaved'] == []
    # pagina di un rilascio nuovo con il service worker vecchio: file nuovi, mai la copia vecchia
    assert r['newApp'] == 'v2 frontend/app.js' and r['newData'] == 'v2 data/index/spells.json'
    assert "'v2'" in r['page']
    # senza rete si riapre l'ultima versione salvata intera: pagina e app dello stesso rilascio
    assert "'v1'" in r['offPage'] and r['offApp'] == 'v1 frontend/app.js'
    assert r['offAppOther'] == 'v1 frontend/app.js' and r['offDataOther'] == 'v1 data/index/spells.json'
    assert r['offData'] == 'v1 data/index/spells.json' and r['offNever'].startswith('ERRORE')


def test_every_local_file_of_the_page_carries_the_version(site):
    """Ogni href/src locale di index.html, e ogni icona del manifest, ha ?v=; sw.js no (il browser lo ricontrolla)."""
    out, _ = site
    html = (out / 'index.html').read_text(encoding='utf-8')
    local = [u for u in re.findall(r'(?:href|src)="([^"#]+)"', html) if not u.startswith(('http', '//', 'data:'))]
    assert len(local) >= 6
    assert all(u.endswith('?v=abc1234') for u in local), local
    icons = [i['src'] for i in load(out / 'manifest.webmanifest')['icons']]
    assert icons and all(u.endswith('?v=abc1234') for u in icons), icons
    files = build_site.precache_list((out / 'sw.js').read_text(encoding='utf-8'))
    assert all(f.endswith('?v=abc1234') for f in files if f != 'index.html'), files


def test_no_other_way_to_load_a_local_file():
    """versioned() copre i fetch: questi caricherebbero un file senza passare da lì."""
    for f in [*(ROOT / 'frontend').glob('*.js'), ROOT / 'index.html']:
        src = f.read_text(encoding='utf-8')
        assert not re.search(r'XMLHttpRequest|\bimport\s*\(|^import\s|new Worker|importScripts|\.src\s*=', src, re.M), f.name
        if f.suffix == '.html':
            assert not re.search(r'\bfetch\(', src), f.name


def test_page_hands_the_files_already_loaded_to_the_service_worker():
    app = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    fn = app[app.index('function registerServiceWorker'):]
    fn = fn[:fn.index('\n}')]
    assert 'event.data.app !== CB_APP_VERSION' in fn
    assert "type: 'save'" in fn and "getEntriesByType('resource')" in fn


def test_unknown_equipment_column_keeps_its_name():
    """t() non restituisce più la chiave: il nome della colonna senza etichetta non deve passare da t()."""
    app = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    assert not re.search(r'=== k \? key', app)
    assert "hasText('equip.' + key)" in app and 'hasText(`lang.' in app
