"""Conteggi al singolare e al plurale: «1 risultato», «2 risultati»; «1 result», «2 results».

`t(key, { count })` (o `n`, `free`) sceglie la chiave `<key>_one` quando il numero è 1 e la chiave c'è.
Esegue con node la `t()` vera di frontend/i18n.js con i file veri delle stringhe.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

CASES = [
    ('msg.results_count', 'count'),
    ('msg.prepared_count', 'count'),
    ('msg.learned_count', 'count'),
    ('books.selected_n', 'n'),
    ('prep.slots_aria', 'free'),
    ('prep.free_total', 'free'),
    ('prep.level_free', 'free'),
]

EXPECTED = {
    'it': {
        'msg.results_count': ('1 risultato', '2 risultati', '0 risultati'),
        'msg.prepared_count': ('1 incantesimo', '2 incantesimi', '0 incantesimi'),
        'msg.learned_count': ('1 talento', '2 talenti', '0 talenti'),
        'books.selected_n': ('1 scelto', '2 scelti', '0 scelti'),
        'prep.slots_aria': ('1 slot libero su 3', '2 slot liberi su 3', '0 slot liberi su 3'),
        'prep.free_total': ('1 slot libero su 3', '2 slot liberi su 3', '0 slot liberi su 3'),
        'prep.level_free': ('1 libero su 3', '2 liberi su 3', '0 liberi su 3'),
    },
    'en': {
        'msg.results_count': ('1 result', '2 results', '0 results'),
        'msg.prepared_count': ('1 spell', '2 spells', '0 spells'),
        'msg.learned_count': ('1 feat', '2 feats', '0 feats'),
        'books.selected_n': ('1 chosen', '2 chosen', '0 chosen'),
        'prep.slots_aria': ('1 free slot of 3', '2 free slots of 3', '0 free slots of 3'),
        'prep.free_total': ('1 free slot of 3', '2 free slots of 3', '0 free slots of 3'),
        'prep.level_free': ('1 free of 3', '2 free of 3', '0 free of 3'),
    },
}

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,root,casesJson]=process.argv;
const read=f=>JSON.parse(fs.readFileSync(root+'/'+f,'utf8'));
const ctx=vm.createContext({console:{log(){},warn(){}},localStorage:{getItem(){return null},setItem(){}}});
vm.runInContext(fs.readFileSync(root+'/frontend/i18n.js','utf8'),ctx);
const out={};
for(const lang of ['it','en']){
  vm.runInContext('currentLang='+JSON.stringify(lang)+';uiStrings='+JSON.stringify(read('frontend/i18n/'+lang+'.json'))
    +';fallbackStrings='+JSON.stringify(read('frontend/i18n/en.json')),ctx);
  out[lang]={};
  for(const [key,v] of JSON.parse(casesJson))
    out[lang][key]=[1,2,0].map(n=>ctx.t(key,{[v]:n,total:3}));
  out[lang].other=ctx.t('books.pdf_page',{n:1});
}
console.log(JSON.stringify(out));
"""


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    js = tmp_path_factory.mktemp('plurals') / 'p.js'
    js.write_text(NODE, encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT), json.dumps(CASES)], capture_output=True, encoding='utf-8')
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


@pytest.mark.parametrize('key', [k for k, _ in CASES])
@pytest.mark.parametrize('lang', ['it', 'en'])
def test_singular_and_plural(run, lang, key):
    assert tuple(run[lang][key]) == EXPECTED[lang][key]


def test_a_number_that_is_not_a_count_keeps_its_text(run):
    """Senza chiave `_one` resta la stringa di sempre («pag. 1 del PDF»)."""
    assert run['it']['other'] == 'pag. 1 del PDF' and run['en']['other'] == 'PDF p. 1'


def test_every_singular_has_its_plural_and_the_same_placeholders():
    for lang in ('it', 'en'):
        ui = json.loads((ROOT / f'frontend/i18n/{lang}.json').read_text(encoding='utf-8'))
        for key, text in ui.items():
            if key.endswith('_one') and key[:-4] in ui and '${' in text:
                assert set(_placeholders(text)) <= set(_placeholders(ui[key[:-4]])), (lang, key)


def _placeholders(text):
    return re.findall(r'\$\{(\w+)\}', text)
