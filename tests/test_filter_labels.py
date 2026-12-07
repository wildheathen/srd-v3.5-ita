"""Voci dei menu dei filtri nella lingua scelta: scuole (anche miste, «Abjuration/Evocation») e caratteristiche.

Il valore dell'opzione è una chiave che non dipende dalla lingua (come per le classi, #35), l'etichetta è nella
lingua scelta con i nomi delle scuole già usati dall'app (`abbr.school.*.name`, `abil.*`). Esegue con node le
funzioni vere di frontend/app.js sui dati veri, inglesi e con l'overlay italiano.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
UI = {lang: json.loads((ROOT / f'frontend/i18n/{lang}.json').read_text(encoding='utf-8')) for lang in ('it', 'en')}
SCHOOLS = ['abj', 'con', 'div', 'enc', 'evo', 'ill', 'nec', 'tra', 'uni']

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,root]=process.argv;
const src=fs.readFileSync(root+'/frontend/app.js','utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const read=f=>JSON.parse(fs.readFileSync(root+'/'+f,'utf8'));
const ctx=vm.createContext({console:{log(){},warn(){}},localStorage:{getItem(){return null},setItem(){}}});
vm.runInContext(fs.readFileSync(root+'/frontend/i18n.js','utf8'),ctx);
const consts=src.match(/^const SCHOOL_KEYS = \{[\s\S]*?^\};$/m)[0];
vm.runInContext(consts+';'+['schoolKey','schoolFilterKey','schoolFilterLabel','spellSchoolOptions','abilityLabel']
  .map(fn).join(';\n'),ctx);
const out={};
for(const lang of ['it','en']){
  vm.runInContext('currentLang='+JSON.stringify(lang)+';uiStrings='+JSON.stringify(read('frontend/i18n/'+lang+'.json'))
    +';fallbackStrings='+JSON.stringify(read('frontend/i18n/en.json')),ctx);
  let spells=read('data/spells.json');
  if(lang==='it'){const m={};read('data/i18n/it/spells.json').forEach(o=>{m[o.slug]=o});spells=ctx.applyOverlay(spells,m);}
  const opts=ctx.spellSchoolOptions(spells);
  const byValue={};for(const o of opts)byValue[o.value]=spells.filter(s=>ctx.schoolFilterKey(s.school)===o.value).map(s=>s.slug);
  out[lang]={opts,byValue,
    schools:[...new Set(spells.map(s=>s.school).filter(Boolean))],
    abilities:['STR','DEX','CON','INT','WIS','CHA','???'].map(a=>[a,ctx.abilityLabel(a)])};
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    js = tmp_path_factory.mktemp('labels') / 'l.js'
    js.write_text(NODE, encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT)], capture_output=True, encoding='utf-8')
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def school_names(lang):
    return {UI[lang][f'abbr.school.{k}.name'] for k in SCHOOLS}


def test_mixed_schools_are_in_italian(run):
    labels = {o['label'] for o in run['it']['opts']}
    assert 'Abiurazione/Invocazione' in labels      # Abjuration/Evocation
    assert 'Evocazione/Invocazione' in labels       # Conjuration/Evocation
    assert 'Trasmutazione/Divinazione' in labels
    english = school_names('en')
    bad = [lab for lab in labels if any(part in english for part in lab.split('/'))]
    assert not bad, f'scuole inglesi nel menu italiano: {bad}'


def test_english_menu_stays_in_english(run):
    labels = {o['label'] for o in run['en']['opts']}
    assert {'Abjuration/Evocation', 'Conjuration/Evocation', 'Evocation'} <= labels
    italian = school_names('it')
    bad = [lab for lab in labels if any(part in italian for part in lab.split('/'))]
    assert not bad, f'scuole italiane nel menu inglese: {bad}'


@pytest.mark.parametrize('lang', ['it', 'en'])
def test_one_option_per_label_and_the_filter_finds_every_spell(run, lang):
    r = run[lang]
    labels = [o['label'] for o in r['opts']]
    assert len(labels) == len(set(labels)), 'due voci con la stessa etichetta'
    found = sorted(s for slugs in r['byValue'].values() for s in slugs)
    assert len(found) == len(set(found))
    assert all(r['byValue'][o['value']] for o in r['opts']), 'una voce del menu non trova nessun incantesimo'


def test_the_key_does_not_depend_on_the_language(run):
    it = {o['value'] for o in run['it']['opts']}
    en = {o['value'] for o in run['en']['opts']}
    for key in ('abj', 'evo', 'abj/evo', 'con/evo', 'tra/div'):
        assert key in it and key in en
    assert run['it']['byValue']['abj/evo'] == run['en']['byValue']['abj/evo'] == ['slashing-dispel']


def test_ability_labels(run):
    assert dict(run['it']['abilities']) == {'STR': 'For', 'DEX': 'Des', 'CON': 'Cos', 'INT': 'Int', 'WIS': 'Sag',
                                             'CHA': 'Car', '???': '???'}
    assert dict(run['en']['abilities']) == {'STR': 'Str', 'DEX': 'Dex', 'CON': 'Con', 'INT': 'Int', 'WIS': 'Wis',
                                             'CHA': 'Cha', '???': '???'}
