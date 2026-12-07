"""La lista leggera (#38) dà gli stessi risultati dei file interi: manuali, filtri, righe e rimandi (#35, #36, #39, #40).

Esegue con node le funzioni vere di frontend/app.js e applyOverlay di frontend/i18n.js, una volta sull'indice leggero
del sito costruito e una volta sui file interi.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import build_index  # noqa: E402
import build_site  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,i18nPath,dataDir,inputPath]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const read=f=>JSON.parse(fs.readFileSync(dataDir+'/'+f,'utf8'));
const span=()=>({set textContent(v){this.h=String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')},
  get innerHTML(){return this.h}});
const ctx=vm.createContext({console:{log(){},warn(){}},localStorage:{getItem(){return null},setItem(){}},document:{createElement:span}});
vm.runInContext(fs.readFileSync(i18nPath,'utf8')+';uiStrings=new Proxy({},{get:(_,k)=>k});',ctx);
const names=['parseSpellLevels','buildClassAliases','classKey','spellMatchesClass','slugifyName','itemBookKey','crKey',
  'crValue','monsterBaseType','filterByBooks','hasUnknownBook','resolveSourceAbbr','renderSourceBadge','getMeta','esc',
  'normRefName','buildRefMap','schoolAbbr','abilityLabel'];
vm.runInContext('var classNames=null,classAliases=null,sourcesData=null,sourceSlugMap=null,sourceBookMap=null,currentTab="";'
  +names.filter(n=>n!=='schoolAbbr').map(fn).join(';\n'),ctx);
// come loadSources di app.js
ctx.classNames=read('class-names.json');ctx.classAliases=ctx.buildClassAliases(ctx.classNames);
ctx.sourcesData=read('sources.json');ctx.sourceSlugMap={};ctx.sourceBookMap={};
for(const [k,v] of Object.entries(ctx.sourcesData)){const n=(v.name_en||'').toLowerCase();if(n)ctx.sourceBookMap[n]=k;
  const s=ctx.slugifyName(v.name_en);if(s&&!(s in ctx.sourceSlugMap))ctx.sourceSlugMap[s]=k;}
const input=JSON.parse(fs.readFileSync(inputPath,'utf8'));
const sets=input.campaigns.map(c=>new Set(c));
const levels=new Set([0,1,2,3,4,5,6,7,8,9]);
const out={};
for(const lang of ['it','en'])for(const cat of input.cats){
  vm.runInContext('currentLang='+JSON.stringify(lang)+';currentTab='+JSON.stringify(cat),ctx);
  const merge=(base,over)=>{if(lang==='en')return base;const m={};over.forEach(o=>{m[o.slug]=o});return ctx.applyOverlay(base,m)};
  const light=merge(read('index/'+cat+'.json'),lang==='en'?null:read('index/'+lang+'/'+cat+'.json'));
  const whole=merge(read(cat+'.json'),lang==='en'?null:read('i18n/'+lang+'/'+cat+'.json'));
  const row=e=>({slug:e.slug,name:e.name,en:e._name_en||'',book:ctx.itemBookKey(e),unknown:ctx.hasUnknownBook(e),
    badge:ctx.renderSourceBadge(e),meta:ctx.getMeta(e),edition:e.edition||'',school:e.school||'',type:e.type||'',
    baseBook:'_base_source_book' in e?e._base_source_book:null,
    mtype:cat==='monsters'&&e.type?ctx.monsterBaseType(e.type):'',
    cr:e.challenge_rating?ctx.crKey(e.challenge_rating):'',crv:e.challenge_rating?String(ctx.crValue(e.challenge_rating)):'',
    levels:cat==='spells'?JSON.stringify(ctx.parseSpellLevels(e.level)):'',
    cleric:cat==='spells'&&ctx.spellMatchesClass(e,'Cleric',levels)});
  const a=light.map(row),b=whole.map(row);
  const bad=a.filter((r,i)=>JSON.stringify(r)!==JSON.stringify(b[i])).length+Math.abs(a.length-b.length);
  const i=a.findIndex((r,i)=>JSON.stringify(r)!==JSON.stringify(b[i]));
  const pick=d=>sets.map(s=>ctx.filterByBooks(d,s,null).map(e=>e.slug));
  const pickF=d=>sets.map(s=>ctx.filterByBooks(d,null,s).map(e=>e.slug));
  const la=pick(light),wa=pick(whole);
  out[lang+'/'+cat]={n:a.length,bad,first:i<0?null:[a[i],b[i]],
    campaign:JSON.stringify(la)===JSON.stringify(wa),filter:JSON.stringify(pickF(light))===JSON.stringify(pickF(whole)),
    counts:la.map(x=>x.length),
    no30:sets.map(s=>ctx.filterByBooks(light,s,null).filter(e=>!e.edition||e.edition!=='3.0').length),
    withBase:a.filter(r=>r.baseBook!==null).length,
    refs:cat!=='spells'||JSON.stringify([...ctx.buildRefMap(light)])===JSON.stringify([...ctx.buildRefMap(whole)])};
}
console.log(JSON.stringify(out));
"""

CATS = list(build_index.SPLIT)
CAMPAIGNS = [['PH', 'MM'], ['PH', 'SpC', 'CAr', 'SRD', 'MM', 'DMG'], ['SpC'], ['CAr']]


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('light')
    site = tmp / 'site'
    build_site.build(site, version='t')
    js, inp = tmp / 'l.js', tmp / 'in.json'
    js.write_text(NODE, encoding='utf-8')
    inp.write_text(json.dumps({'cats': CATS, 'campaigns': CAMPAIGNS}), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(ROOT / 'frontend/i18n.js'),
                          str(site / 'data'), str(inp)], capture_output=True, encoding='utf-8')
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


@pytest.mark.parametrize('cat', CATS)
@pytest.mark.parametrize('lang', ['it', 'en'])
def test_light_list_gives_the_same_rows_filters_and_books(run, lang, cat):
    r = run[f'{lang}/{cat}']
    assert r['n'] > 0 and r['bad'] == 0, r['first']
    assert r['campaign'] and r['filter'] and r['refs']


def test_campaign_phb_and_mm_on_monsters(run):
    """Mostri con PH e MM come manuali della campagna: lo stesso numero dell'app con i file interi."""
    for lang in ('it', 'en'):
        assert run[f'{lang}/monsters']['no30'][0] == 1859


def test_overlay_still_keeps_the_english_book(run):
    """_base_source_book nasce da applyOverlay anche sulla lista leggera (il filtro per manuale lo usa)."""
    assert run['it/feats']['withBase'] > 0 and run['it/classes']['withBase'] > 0


def test_files_for_the_filters_are_published_and_saved():
    out_files = build_site.DATA_FILES
    assert {'class-names', 'books-master'} <= set(out_files)
    assert {'class-names', 'books-master'} <= set(build_index.VERSION_FILES)
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    assert "'data/class-names.json' + V" in sw and "'data/books-master.json' + V" in sw


def test_late_text_does_not_touch_the_history_or_reopen_a_closed_entry():
    """Testo che arriva dopo: stessa voce (l'indirizzo è già scritto); cambiare scheda o chiudere lo annulla."""
    app = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')

    def body(head):
        f = app[app.index(head):]
        return f[:f.index('\n}')]
    assert re.search(r'showDetail\(full, overrideTab, \{ fromHistory: true \}\)', body('function showDetail('))
    assert 'detailSeq++' in body('async function activateTab(') and 'detailSeq++' in body('function closeDetail(')
    assert app.count('function activateTab(') == 1
