"""Link diretti alle voci (#36): lettura e scrittura dell'hash, con il codice vero di frontend/app.js."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'

# Esegue il blocco «Routing» di app.js (tra i due commenti-segnaposto) e applica parseHash/buildHash ai casi.
NODE = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[2],'utf8');
const a=src.indexOf('// ── Routing'),b=src.indexOf('// ── fine routing');
if(a<0||b<0)throw new Error('blocco routing mancante');
const ctx=vm.createContext({});
vm.runInContext(src.slice(a,b)+';this.api={parseHash,buildHash,ROUTE_SECTIONS};',ctx);
const cases=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
console.log(JSON.stringify(cases.map(([f,x,y])=>f==='parse'?ctx.api.parseHash(x):ctx.api.buildHash(x,y))));
console.log(JSON.stringify(ctx.api.ROUTE_SECTIONS));
"""


def run(tmp_path, *cases):
    js = tmp_path / 'r.js'
    js.write_text(NODE, encoding='utf-8')
    data = tmp_path / 'c.json'
    data.write_text(json.dumps(cases), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(data)],
                         capture_output=True, encoding='utf-8', check=True).stdout.splitlines()
    return json.loads(out[0]), json.loads(out[1])


needs_node = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')


@needs_node
def test_parse_hash_reads_section_and_slug(tmp_path):
    got, _ = run(tmp_path,
                 ('parse', '#/mostri/troll'), ('parse', '#/incantesimi/fireball'), ('parse', '#/incantesimi'),
                 ('parse', '#/MOSTRI/troll'), ('parse', '#/equipaggiamento/lock-good'), ('parse', '#/abilita/listen'),
                 ('parse', '#/spells/fireball'), ('parse', '#/classi/'))
    assert got == [
        {'tab': 'monsters', 'slug': 'troll'}, {'tab': 'spells', 'slug': 'fireball'}, {'tab': 'spells', 'slug': None},
        {'tab': 'monsters', 'slug': 'troll'}, {'tab': 'equipment', 'slug': 'lock-good'},
        {'tab': 'skills', 'slug': 'listen'}, {'tab': 'spells', 'slug': 'fireball'}, {'tab': 'classes', 'slug': None},
    ]


@needs_node
def test_parse_hash_unknown_or_broken_falls_back(tmp_path):
    got, _ = run(tmp_path, ('parse', ''), ('parse', '#'), ('parse', '#/'), ('parse', '#/boh'),
                 ('parse', '#/boh/troll'), ('parse', '#/mostri/%E0%A4%A'), ('parse', '#main'), ('parse', None))
    default = {'tab': 'spells', 'slug': None}
    # sezione ignota: la sezione predefinita, senza voce; slug illeggibile: solo la sezione; non è un percorso: null
    assert got == [default, default, default, default, default, {'tab': 'monsters', 'slug': None}, None, default]


@needs_node
def test_build_hash_and_back(tmp_path):
    got, sections = run(tmp_path, ('build', 'monsters', 'troll'), ('build', 'spells', None), ('build', 'skills', 'listen'),
                        ('build', 'spells', "xyz's spell/é"), ('build', 'boh', 'x'))
    assert got == ['#/mostri/troll', '#/incantesimi', '#/abilita/listen', "#/incantesimi/xyz's%20spell%2F%C3%A9", '']
    # ogni sezione ha un indirizzo ASCII diverso, e ogni scheda dell'app ha il suo
    assert len(set(sections.values())) == len(sections) and all(re.fullmatch(r'[a-z]+', v) for v in sections.values())
    tabs = set(re.findall(r'data-tab="([\w-]+)"', (ROOT / 'index.html').read_text(encoding='utf-8')))
    assert tabs == set(sections)


@needs_node
def test_every_entry_round_trips(tmp_path):
    """Per ogni voce vera di ogni sezione: buildHash poi parseHash restituisce sezione e slug."""
    pairs = []
    for tab, cat in (('spells', 'spells'), ('feats', 'feats'), ('skills', 'skills'), ('classes', 'classes'),
                     ('races', 'races'), ('equipment', 'equipment'), ('monsters', 'monsters'), ('rules', 'rules')):
        pairs += [(tab, e['slug']) for e in json.loads((DATA / f'{cat}.json').read_text(encoding='utf-8'))]
    hashes, _ = run(tmp_path, *[('build', t, s) for t, s in pairs])
    parsed, _ = run(tmp_path, *[('parse', h) for h in hashes])
    assert parsed == [{'tab': t, 'slug': s} for t, s in pairs]
    assert len(set(hashes)) == len(hashes)  # un indirizzo per voce


def test_app_keeps_history_hooks():
    """Il restyling fa chiudere il dettaglio con Indietro: lo stato cbDetail resta, ora insieme all'indirizzo."""
    js = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    assert 'forgetDetailHistory' not in js
    assert "history.pushState(state(detailDepth), '', h)" in js
    assert "addEventListener('popstate'" in js and 'applyRoute();' in js
    assert 'openEntry(route.tab, route.slug)' in js  # l'avvio usa la stessa openEntry dei rimandi (#40)
    assert "detail-copy" in js and 'copyDetailLink' in js
    for lang in ('it', 'en'):
        ui = json.loads((ROOT / f'frontend/i18n/{lang}.json').read_text(encoding='utf-8'))
        assert {'detail.copy_link', 'detail.copy_link_title', 'toast.link_copied', 'toast.link_failed'} <= set(ui)
