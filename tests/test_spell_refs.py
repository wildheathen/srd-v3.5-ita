"""Rimandi tra incantesimi (#40): esegue con node le funzioni vere di frontend/app.js."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,i18nPath,mode,inPath]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const re=src.match(/^const REF_ITALIC_RE = .*$/m)[0];
const ctx=vm.createContext({console,localStorage:{getItem(){return null},setItem(){}},
  document:{createElement:()=>({set textContent(v){this.h=String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')},get innerHTML(){return this.h}})}});
vm.runInContext(fs.readFileSync(i18nPath,'utf8'),ctx);
vm.runInContext(['esc','normRefName','buildRefMap','linkSpellRefs','entryHash'].map(fn).join(';\n')+';\n'
  +re.replace('const ','var ')+';\nvar ENTRY_HASH_CATS={spells:"incantesimi"};',ctx);
const inp=JSON.parse(fs.readFileSync(inPath,'utf8'));
if(mode==='cases'){
  const map=ctx.buildRefMap(inp.items);
  console.log(JSON.stringify(inp.cases.map(([h,self])=>ctx.linkSpellRefs(h,map,self))));
}else{ // misura sui dati veri, per lingua
  const out={};
  for(const lang of ['it','en']){
    const merged=lang==='en'?inp.base:ctx.applyOverlay(inp.base,Object.fromEntries(inp.overlay.map(o=>[o.slug,o])));
    const map=ctx.buildRefMap(merged);
    const st={linked:0,self:0,unresolved:0};let spellsWithLink=0;
    for(const s of merged){const before=st.linked;ctx.linkSpellRefs(s.desc_html,map,s.slug,st);if(st.linked>before)spellsWithLink++;}
    out[lang]={names:map.size,spellsWithLink,...st};
  }
  console.log(JSON.stringify(out));
}
"""


def run(tmp_path, mode, payload):
    js, data = tmp_path / 'r.js', tmp_path / 'in.json'
    js.write_text(NODE, encoding='utf-8')
    data.write_text(json.dumps(payload), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(ROOT / 'frontend/i18n.js'), mode, str(data)],
                         capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


ITEMS = [
    {'slug': 'cure-light-wounds', 'name': 'Cura Ferite Leggere', '_name_en': 'Cure Light Wounds'},
    {'slug': 'cure-minor-wounds', 'name': 'Cura Ferite Minori'},
    {'slug': 'dispel-magic', 'name': 'Dissolvi Magie'},
    {'slug': 'detect-magic', 'name': 'Individuazione del magico'},
    {'slug': 'x1', 'name': 'Doppio'}, {'slug': 'x2', 'name': 'doppio'},
]


def link(slug):
    return (f'<a class="spell-ref" href="#/incantesimi/{slug}" data-ref-cat="spells" data-ref-slug="{slug}">')


def test_only_exact_spell_names_become_links(tmp_path):
    cases = [
        ('<p>funziona come <i>cura ferite leggere</i>.</p>', 'cure-minor-wounds'),
        ('<p><i>Cura Ferite Leggere</i> e <i>CURA FERITE LEGGERE</i></p>', 'dispel-magic'),   # maiuscole
        ('<p><i>Cure Light Wounds</i></p>', 'dispel-magic'),                                   # nome inglese
        ('<p><i>individuazione del magico.</i></p>', 'dispel-magic'),                          # punto finale
        ('<p><i>Individuazióne del magico</i></p>', 'dispel-magic'),                           # accenti
        ('<p><i>cura ferite leggere</i></p>', 'cure-light-wounds'),                            # sé stessa
        ('<p><i>cura ferite</i> e <i>incantesimo</i> e <i>ab</i></p>', 'x'),                   # non esatti
        ('<p><i>doppio</i></p>', 'x'),                                                         # ambiguo
        ('<p><a href="#"><i>dissolvi magie</i></a></p>', 'x'),                                 # già in un link
        ('<p>cura ferite leggere</p>', 'x'),                                                   # non in corsivo
    ]
    got = run(tmp_path, 'cases', {'items': ITEMS, 'cases': cases})
    assert got[0] == f'<p>funziona come {link("cure-light-wounds")}<i>cura ferite leggere</i></a>.</p>'
    assert got[1].count(link('cure-light-wounds')) == 2
    assert link('cure-light-wounds') in got[2]
    assert link('detect-magic') in got[3] and link('detect-magic') in got[4]
    for i in (5, 6, 7, 8, 9):   # restano testo com'era
        assert got[i] == cases[i][0], i


def test_real_data_cure_minor_wounds_links_to_cure_light_wounds_and_counts(tmp_path):
    base = json.loads((DATA / 'spells.json').read_text(encoding='utf-8'))
    overlay = json.loads((DATA / 'i18n/it/spells.json').read_text(encoding='utf-8'))
    got = run(tmp_path, 'real', {'base': base, 'overlay': overlay})
    print('\nrimandi (corsivi 3-60 caratteri):', json.dumps(got))
    for lang in ('it', 'en'):
        assert got[lang]['linked'] > 300 and got[lang]['spellsWithLink'] > 100, (lang, got[lang])
    # il caso della issue, nei dati veri
    case = ('<p>come <i>cura ferite leggere</i></p>', 'cure-minor-wounds')
    items = [{'slug': o['slug'], 'name': o['name']} for o in overlay]
    (html,) = run(tmp_path, 'cases', {'items': items, 'cases': [case]})
    assert 'spell-ref' in html and 'data-ref-slug="cure-light-wounds"' in html
