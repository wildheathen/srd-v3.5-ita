"""Barra in basso sul telefono: resta attaccata al fondo anche dove il browser non conosce `dvh`.

Con `height: 100dvh` non capito dal browser, `.app` prende l'altezza del contenuto: con un filtro restano
poche voci e la barra delle sezioni sale a metà schermo. Servono un valore di riserva nel CSS e, in JS,
l'altezza reale della finestra (`fitAppHeight`).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / 'frontend' / 'style.css').read_text(encoding='utf-8')


def test_ogni_dvh_ha_un_valore_di_riserva():
    senza = []
    for m in re.finditer(r'([a-z-]+)\s*:\s*[^;{}]*\b\d+dvh[^;{}]*;', CSS):
        prop = m.group(1)
        prima = CSS[:m.start()]
        blocco = prima[prima.rfind('{') + 1:]
        if not re.search(rf'(^|[;\s]){re.escape(prop)}\s*:\s*[^;]*\b\d+vh\b', blocco):
            riga = CSS.count('\n', 0, m.start()) + 1
            senza.append(f'riga {riga}: {m.group(0)}')
    assert not senza, 'dvh senza riserva in vh: ' + '; '.join(senza)


NODE = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8');
const a=src.indexOf('function fitAppHeight(');if(a<0)throw new Error('manca fitAppHeight');
const b=src.indexOf('\n}',a)+2;
const run=(supports)=>{
  const app={style:{}};const listeners={};
  const ctx=vm.createContext({
    CSS:{supports:()=>supports},
    document:{querySelector:s=>s==='.app'?app:null},
    window:{innerHeight:612,addEventListener:(e,f)=>{listeners[e]=f},visualViewport:null},
  });
  vm.runInContext(src.slice(a,b)+';fitAppHeight();',ctx);
  const first=app.style.height;
  ctx.window.innerHeight=700; if(listeners.resize) listeners.resize();
  return {first,afterResize:app.style.height,events:Object.keys(listeners).sort()};
};
console.log(JSON.stringify({con:run(true),senza:run(false)}));
"""


@pytest.mark.skipif(not shutil.which('node'), reason='serve node')
def test_fit_app_height_solo_senza_dvh():
    out = subprocess.run(['node', '-e', NODE, str(ROOT / 'frontend' / 'app.js')],
                         capture_output=True, text=True, encoding='utf-8', check=True)
    r = json.loads(out.stdout)
    assert not r['con'].get('first') and r['con']['events'] == []  # con dvh decide il CSS
    assert r['senza']['first'] == '612px'
    assert r['senza']['afterResize'] == '700px'
    assert 'resize' in r['senza']['events']


def test_lista_e_barra_hanno_la_loro_riga_fissa():
    """Sul telefono il dettaglio nasconde intestazione e ricerca: senza righe fisse la lista finiva nella prima
    riga (alta quanto il contenuto) e, con un solo risultato, la barra in basso saliva sotto il titolo."""
    phone = CSS[CSS.index('@media (max-width: 959px)'):]
    phone = phone[:phone.index('\n}\n')]
    assert re.search(r'(^|\n)\s*main\s*\{[^}]*grid-row:\s*3', phone)
    assert re.search(r'\.bottombar\s*\{[^}]*grid-row:\s*4', phone)
