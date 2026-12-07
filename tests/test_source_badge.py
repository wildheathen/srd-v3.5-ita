"""Gettone del manuale (riga della lista e titolo del dettaglio): sigla del catalogo, mai lo slug grezzo.

Molti incantesimi di dndtools.net hanno in `source` lo slug del manuale («dragons-of-faerun») e il manuale in
`manual_name`/`book_id`: il gettone mostrava lo slug. Esegue con node le funzioni vere di frontend/app.js sui dati
veri di ogni scheda, in italiano e in inglese.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CATS = ['spells', 'feats', 'skills', 'classes', 'races', 'equipment', 'monsters']

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,i18nPath,dataDir,catsJson]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const read=f=>JSON.parse(fs.readFileSync(dataDir+'/'+f,'utf8'));
const span=()=>({set textContent(v){this.h=String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')},
  get innerHTML(){return this.h}});
const ctx=vm.createContext({console,localStorage:{getItem(){return null},setItem(){}},document:{createElement:span}});
vm.runInContext(fs.readFileSync(i18nPath,'utf8')+';uiStrings=new Proxy({},{get:(_,k)=>k});',ctx);
const names=['slugifyName','itemBookKey','hasUnknownBook','resolveSourceAbbr','renderSourceBadge','esc'];
vm.runInContext('var sourcesData=null,sourceSlugMap=null,sourceBookMap=null;'+names.map(fn).join(';\n'),ctx);
ctx.sourcesData=read('sources.json');ctx.sourceSlugMap={};ctx.sourceBookMap={};
for(const [k,v] of Object.entries(ctx.sourcesData)){const n=(v.name_en||'').toLowerCase();if(n)ctx.sourceBookMap[n]=k;
  const s=ctx.slugifyName(v.name_en);if(s&&!(s in ctx.sourceSlugMap))ctx.sourceSlugMap[s]=k;}
const out={};
for(const lang of ['it','en'])for(const cat of JSON.parse(catsJson)){
  vm.runInContext('currentLang='+JSON.stringify(lang),ctx);
  let data=read(cat+'.json');
  if(lang!=='en'&&fs.existsSync(dataDir+'/i18n/'+lang+'/'+cat+'.json')){
    const m={};read('i18n/'+lang+'/'+cat+'.json').forEach(o=>{m[o.slug]=o});data=ctx.applyOverlay(data,m);}
  out[lang+'/'+cat]=data.map(e=>{const i=ctx.resolveSourceAbbr(e);
    return [e.slug,e.source||'',i?i.key:null,i?i.label:null,ctx.renderSourceBadge(e)]});
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    js = tmp_path_factory.mktemp('badge') / 'b.js'
    js.write_text(NODE, encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(ROOT / 'frontend/i18n.js'),
                          str(ROOT / 'data'), json.dumps(CATS)], capture_output=True, encoding='utf-8')
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


SLUG = re.compile(r'^[a-z0-9]+(?:[-.][a-z0-9]+)+$')


def badge_text(html):
    m = re.search(r'class="source-badge[^"]*"[^>]*>([^<]*)<', html)
    return m.group(1) if m else ''


@pytest.mark.parametrize('cat', CATS)
@pytest.mark.parametrize('lang', ['it', 'en'])
def test_no_raw_slug_in_the_manual_badge(run, lang, cat):
    sources = json.loads((ROOT / 'data/sources.json').read_text(encoding='utf-8'))
    raw = [(slug, badge_text(html)) for slug, src, _k, _l, html in run[f'{lang}/{cat}']
           if 'source-unknown' not in html and badge_text(html) and (SLUG.match(badge_text(html)) or badge_text(html) == src and src not in sources)]
    assert not raw, f'{len(raw)} gettoni con lo slug grezzo, per esempio {raw[:5]}'


@pytest.mark.parametrize('cat', CATS)
@pytest.mark.parametrize('lang', ['it', 'en'])
def test_badge_shows_a_catalog_abbreviation_with_its_tip(run, lang, cat):
    """Ogni voce di un manuale noto ha il gettone con la sigla del catalogo nella lingua scelta, e il suggerimento
    punta alla stessa voce del catalogo (niente iniziali inventate come «PGF», niente gettone mancante)."""
    sources = json.loads((ROOT / 'data/sources.json').read_text(encoding='utf-8'))
    bad = []
    for slug, _src, key, label, html in run[f'{lang}/{cat}']:
        if 'source-unknown' in html:
            continue
        s = sources.get(key)
        want = s and (s.get('abbreviation_it') or s['abbreviation'] if lang == 'it' else s['abbreviation'])
        if not s or label != want or f'data-tip="src:{key}"' not in html:
            bad.append((slug, key, label))
    assert not bad, f'{len(bad)} gettoni senza la sigla del catalogo, per esempio {bad[:5]}'


def test_abate_dracorage_shows_the_dragons_of_faerun_abbreviation(run):
    row = {r[0]: r for r in run['it/spells']}['abate-dracorage']
    assert row[1] == 'dragons-of-faerun'
    assert (row[2], row[3]) == ('DrF', 'DF')
    assert badge_text(row[4]) == 'DF'
    row = {r[0]: r for r in run['en/spells']}['abate-dracorage']
    assert (row[2], row[3]) == ('DrF', 'DrF')
