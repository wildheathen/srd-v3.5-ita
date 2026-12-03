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
        p = out / icon['src']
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
const fetch=async(url)=>{calls[url]=(calls[url]||0)+1;
  const p=path.join(siteDir,url);await new Promise(r=>setTimeout(r,5));
  if(mode==='nosplit'&&url.includes('/index/'))return{ok:false,status:404,json:async()=>{throw new Error('404')}};
  if(!fs.existsSync(p))return{ok:false,status:404,json:async()=>{throw new Error('404')}};
  return{ok:true,status:200,json:async()=>JSON.parse(fs.readFileSync(p,'utf8'))}};
const ctx=vm.createContext({console,fetch,localStorage:{getItem(){return null},setItem(){}},
  navigator:{onLine:true},window:{},resultsList:{innerHTML:''},t:k=>k,setTimeout});
vm.runInContext(fs.readFileSync(i18nPath,'utf8')+';currentLang="it";',ctx);
vm.runInContext("const DATA_BASE='data';let dataCache={};let splitManifestPromise=null;const pendingData={};const detailPieces={};"
  +['loadSplitManifest','isSplit','fetchJson','loadData','loadFullItem'].map(fn).join('\n')
  +';this.api={loadData,loadFullItem,applyOverlay};',ctx);
(async()=>{
  const api=ctx.api;
  const [a,b,c]=await Promise.all([api.loadData('monsters'),api.loadData('monsters',{quiet:true}),api.loadData('monsters')]);
  const sameObj=a===b&&b===c;
  const base=JSON.parse(fs.readFileSync(path.join(siteDir,'data/monsters.json'),'utf8'));
  const ov=JSON.parse(fs.readFileSync(path.join(siteDir,'data/i18n/it/monsters.json'),'utf8'));
  const om={};ov.forEach(o=>om[o.slug]=o);
  const whole=api.applyOverlay(base,om);
  const picks=[0,1,Math.floor(a.length/2),a.length-1].map(i=>a[i]);
  const got=await Promise.all(picks.map(it=>api.loadFullItem(it,'monsters')));
  const want=picks.map(it=>whole.find(e=>e.slug===it.slug));
  const listSame=JSON.stringify(a.map(e=>[e.slug,e.name,e._name_en||'',e.type,e.challenge_rating]))
    ===JSON.stringify(whole.map(e=>[e.slug,e.name,e._name_en||'',e.type,e.challenge_rating]));
  console.log(JSON.stringify({sameObj,n:a.length,hasK:a[0]._k!==undefined,listSame,
    detailSame:JSON.stringify(got)===JSON.stringify(want),calls}));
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
    assert calls.get('data/monsters.json') == 1 and calls.get('data/i18n/it/monsters.json') == 1
    assert not any('/detail/' in u for u in calls)
