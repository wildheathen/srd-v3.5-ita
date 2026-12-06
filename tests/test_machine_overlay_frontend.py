"""Issue #32, tappa 7: l'app mostra la traduzione automatica (data/i18n/it-machine/) dove manca quella vera.

Esegue con node la vera mergeMachineOverlay di frontend/i18n.js.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

NODE = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8');
const ctx=vm.createContext({});
vm.runInContext(src.replace(/^let /gm,'var ').replace(/^const /gm,'var '),ctx);
const official={
  'fireball':{slug:'fireball',name:'Palla di Fuoco',desc_html:'<p>Testo ufficiale</p>',language:'it'},
  'abate':{slug:'abate',name:'Abate Dracorage',desc_html:'<p>English copy</p>',language:'en'},
  'gap':{slug:'gap',name:'Gap',language:'en'},
};
const machine={
  'fireball':{slug:'fireball',name:'Sfera di fuoco',desc_html:'<p>automatico</p>',text_origin:'machine_from_en',
    translation_model:'gemma',reviewed:false},
  'abate':{slug:'abate',name:'Placare Furore Draconico',desc_html:'<p>Testo automatico</p>',text_origin:'machine_from_en',
    translation_model:'gemma',reviewed:false,review_flags:['desc_html: numeri_in_piu']},
  'gap':{slug:'gap',name:'Varco',text_origin:'machine_from_en',translation_model:'gemma',reviewed:false},
  'solo':{slug:'solo',desc_html:'<p>Solo automatico</p>',text_origin:'machine_from_en',translation_model:'gemma'},
};
const out=ctx.mergeMachineOverlay(official,machine);
console.log(JSON.stringify({out,none:ctx.mergeMachineOverlay(official,null)===official,
  empty:ctx.mergeMachineOverlay(null,{x:{slug:'x',name:'Ics',text_origin:'machine_from_en'}})}));
"""


@pytest.fixture(scope='module')
def res():
    if not shutil.which('node'):
        pytest.skip('serve node')
    out = subprocess.run(['node', '-e', NODE, str(ROOT / 'frontend' / 'i18n.js')],
                         capture_output=True, encoding='utf-8', check=True)
    return json.loads(out.stdout)


def test_testo_ufficiale_vince(res):
    f = res['out']['fireball']
    assert f['name'] == 'Palla di Fuoco' and f['desc_html'] == '<p>Testo ufficiale</p>'
    assert not f.get('_machine_fields')


def test_copia_inglese_sostituita_e_segnata(res):
    a = res['out']['abate']
    assert a['name'] == 'Placare Furore Draconico'
    assert a['desc_html'] == '<p>Testo automatico</p>'
    assert a['language'] == 'it'
    assert a['_machine_fields'] == ['name', 'desc_html']
    assert a['_machine_model'] == 'gemma'
    assert 'text_origin' not in a and 'review_flags' not in a


def test_solo_nome_non_cambia_la_lingua_del_testo(res):
    g = res['out']['gap']
    assert g['name'] == 'Varco' and g['language'] == 'en' and g['_machine_fields'] == ['name']


def test_voce_solo_automatica(res):
    s = res['out']['solo']
    assert s['desc_html'] == '<p>Solo automatico</p>' and s['language'] == 'it' and s['slug'] == 'solo'


def test_senza_overlay(res):
    assert res['none'] is True
    assert res['empty']['x']['name'] == 'Ics'
