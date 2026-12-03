"""Filtri dell'app (#35): classi e domini con una chiave unica, nomi dei manuali dal catalogo, GS in ordine.

I test eseguono con node le funzioni vere di frontend/app.js (e applyOverlay di frontend/i18n.js) su dati di prova e
sui dati veri, inglesi e con l'overlay italiano.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))
import build_class_names  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,i18nPath,dataDir,inputPath]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const read=f=>JSON.parse(fs.readFileSync(dataDir+'/'+f,'utf8'));
const ctx=vm.createContext({console,localStorage:{getItem(){return null},setItem(){}}});
vm.runInContext(fs.readFileSync(i18nPath,'utf8'),ctx);
const names=['parseSpellLevels','buildClassAliases','classKey','classLabel','spellClassOptions','spellMatchesClass',
  'slugifyName','itemBookKey','crKey','crValue'];
vm.runInContext('var classNames=null,classAliases=null,sourcesData=null,sourceSlugMap=null,sourceBookMap=null;'+names.map(fn).join(';\n'),ctx);
// come loadSources di app.js
ctx.classNames=read('class-names.json');
ctx.classAliases=ctx.buildClassAliases(ctx.classNames);
ctx.sourcesData=read('sources.json');
ctx.sourceSlugMap={};
for(const [k,v] of Object.entries(ctx.sourcesData)){const s=ctx.slugifyName(v.name_en);if(s&&!(s in ctx.sourceSlugMap))ctx.sourceSlugMap[s]=k;}
const input=JSON.parse(fs.readFileSync(inputPath,'utf8'));
const all=new Set([0,1,2,3,4,5,6,7,8,9]);
const out={};
const base=read('spells.json');
const ov={};read('i18n/it/spells.json').forEach(o=>{ov[o.slug]=o});
for(const lang of ['it','en']){
  vm.runInContext('currentLang='+JSON.stringify(lang),ctx);
  const data=lang==='en'?base:ctx.applyOverlay(base,ov);
  const opts=ctx.spellClassOptions(data);
  const labels={};for(const k of [...opts.base,...opts.prestige,...opts.domain])labels[k]=ctx.classLabel(k);
  const matches={};for(const k of input.keys)matches[k]=data.filter(s=>ctx.spellMatchesClass(s,k,all)).map(s=>s.slug);
  const fixture={};for(const name of input.fixtureNames){const k=ctx.classKey(name);
    fixture[name]={key:k,slugs:input.fixture.filter(s=>ctx.spellMatchesClass(s,k,all)).map(s=>s.slug)};}
  out[lang]={opts,labels,matches,fixture,levels:data.map(s=>[s.slug,s.level||'']),
    sources:[...new Set(data.map(ctx.itemBookKey))]};
}
const crs=[...new Set(read('monsters.json').map(m=>m.challenge_rating).filter(Boolean).map(ctx.crKey))];
crs.sort((a,b)=>(ctx.crValue(a)-ctx.crValue(b))||a.localeCompare(b));
out.crs=crs;
out.crFixture=input.crFixture.map(ctx.crKey).sort((a,b)=>(ctx.crValue(a)-ctx.crValue(b))||a.localeCompare(b));
console.log(JSON.stringify(out));
"""

FIXTURE = [
    {'slug': 'cleric-en', 'level': 'Cleric 1'},
    {'slug': 'cleric-it', 'level': 'Chierico 2'},
    {'slug': 'dawn', 'level': 'Druid 0, Ranger 1'},
    {'slug': 'druid-it', 'level': 'Druido 3, Sole 3'},
    {'slug': 'wu-jen', 'level': 'Wu Jen 1 (acqua)'},
]
KEYS = ['Cleric', 'Druid', 'Wizard', 'Sorcerer', 'Bard', 'Paladin', 'Warmage', 'Sun']


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('filters')
    js, inp = tmp / 'f.js', tmp / 'in.json'
    js.write_text(NODE, encoding='utf-8')
    inp.write_text(json.dumps({'keys': KEYS, 'fixture': FIXTURE,
                               'fixtureNames': ['Cleric', 'Chierico', 'Druid', 'Druido', 'Wu Jen', 'Sun', 'Sole'],
                               'crFixture': ['2', '1/2', 'Varies', '1', '1/10', '\x97', '1/6', '10', '1/8', 'Â1/2']}),
                   encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(ROOT / 'frontend/i18n.js'),
                          str(DATA), str(inp)], capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


def test_chierico_and_cleric_give_the_same_results_on_test_data(run):
    for lang in ('it', 'en'):
        f = run[lang]['fixture']
        assert f['Chierico'] == f['Cleric'] == {'key': 'Cleric', 'slugs': ['cleric-en', 'cleric-it']}
        assert f['Druido'] == f['Druid'] == {'key': 'Druid', 'slugs': ['dawn', 'druid-it']}
        assert f['Sole'] == f['Sun'] == {'key': 'Sun', 'slugs': ['druid-it']}
        assert f['Wu Jen']['slugs'] == ['wu-jen']  # prima "Wu Jen 1 (acqua)" non si leggeva


def test_one_class_option_per_class_in_the_chosen_language(run):
    it, en = run['it'], run['en']
    for lang, want in (('it', {'Cleric': 'Chierico', 'Wizard': 'Mago', 'Druid': 'Druido', 'Warmage': 'Mago Combattente'}),
                       ('en', {'Cleric': 'Cleric', 'Wizard': 'Wizard', 'Druid': 'Druid'})):
        labels = run[lang]['labels']
        for key, label in want.items():
            assert labels[key] == label
        shown = [labels[k] for kind in ('base', 'prestige', 'domain') for k in run[lang]['opts'][kind]]
        assert len(shown) == len(set(shown)), 'due voci con lo stesso nome'
    assert not {'Chierico', 'Bardo', 'Mago', 'Stregone', 'Druido', 'Paladino'} & set(it['labels'])
    assert not {'Chierico', 'Mago'} & set(en['labels'].values())


def test_filter_by_class_finds_every_spelling_in_the_real_data(run):
    """Filtrare per la chiave trova tutti gli incantesimi dove la classe è scritta in inglese, in italiano o in un'altra grafia."""
    table = json.loads((DATA / 'class-names.json').read_text(encoding='utf-8'))
    for lang in ('it', 'en'):
        for key in KEYS:
            names = {key, table[key].get('it', key), *table[key].get('aliases', [])}
            want = [slug for slug, level in run[lang]['levels'] if names & set(build_class_names.level_names(level))]
            assert run[lang]['matches'][key] == want, (lang, key)
    dawn = next(level for slug, level in run['it']['levels'] if slug == 'dawn')
    assert 'Druid' in dawn and 'dawn' in run['it']['matches']['Druid']


def test_no_domain_among_the_classes(run):
    table = json.loads((DATA / 'class-names.json').read_text(encoding='utf-8'))
    for lang in ('it', 'en'):
        opts = run[lang]['opts']
        assert opts['base'] and opts['prestige'] and opts['domain']
        assert all(table[k]['kind'] == 'domain' for k in opts['domain'])
        assert not any(table.get(k, {}).get('kind') == 'domain' for k in opts['base'] + opts['prestige'])
        assert all(k in table for k in opts['base'] + opts['prestige']), 'classe senza voce in class-names.json'
    labels = run['it']['labels']
    domains_it = {labels[k] for k in run['it']['opts']['domain']}
    assert {'Tentazione', 'Destino', 'Follia', 'Celerità', 'Tempo Atmosferico'} <= domains_it


def test_class_names_table_is_up_to_date():
    table, unresolved = build_class_names.build()
    assert unresolved == []
    assert (DATA / 'class-names.json').read_text(encoding='utf-8') == build_class_names.render(table)


def test_every_manual_option_is_a_catalog_book(run):
    catalog = json.loads((DATA / 'sources.json').read_text(encoding='utf-8'))
    for lang in ('it', 'en'):
        keys = run[lang]['sources']
        assert keys and all(k in catalog for k in keys), [k for k in keys if k not in catalog]
        assert not any(re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)+', k) for k in keys)


def test_challenge_ratings_in_numeric_order(run):
    assert run['crFixture'][:8] == ['1/10', '1/8', '1/6', '1/2', '1/2', '1', '2', '10']  # "Â1/2" vale 1/2
    assert set(run['crFixture'][8:]) == {'Varies', '—'}
    crs = run['crs']
    assert crs[:9] == ['1/10', '1/8', '1/6', '1/5', '1/4', '1/3', '1/2', '1', '2']
    assert crs.index('9') < crs.index('10') < crs.index('110')
    assert set(crs[-2:]) == {'Varies', '—'}
    assert len(crs) == len(set(crs)) and 'Â1/2' not in crs
