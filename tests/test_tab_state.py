"""Issue #41: ogni scheda conserva ricerca, filtri, livelli chiusi e scorrimento quando si cambia sezione.

Esegue con node le vere funzioni di frontend/app.js (captureTabState, saveTabState, restoreTabState) con un DOM
finto: i menu e le caselle sono oggetti semplici, così si controlla cosa torna al loro posto.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

NODE = r"""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[2],'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const sel=(id,opts,value='')=>({tagName:'SELECT',id,options:opts.map(v=>({value:v})),value,
  closest:()=>null});
const chk=(id,checked,value='')=>({tagName:'INPUT',id,value,checked,closest:s=>s==='#filter-levels'&&!id?{}:null});
const store={};
const mk=()=>{
  const controls=[sel('filter-class',['','Cleric','Wizard'],'Cleric'),sel('filter-school',['','Evocation'],''),
    chk('filter-show-30',true),...[0,1,2,3].map(n=>chk('',n>=1&&n<=3,String(n)))];
  const classes=new Set();
  return {controls,filtersDiv:{querySelectorAll:()=>controls},searchInput:{value:'cura'},
    searchClear:{classList:{toggle(c,on){this.hidden=on}}},
    resultsList:{scrollTop:420,querySelector:s=>s==='.vs-spacer'?{}:null},
    detailPanel:{classList:{contains:()=>false},dataset:{activeSlug:'cure-light-wounds'}},
    vsCollapsedLevels:new Set([2]),currentTab:'spells',tabStates:{},
    sessionStorage:{setItem(k,v){store[k]=v},getItem:k=>store[k]??null},updateFilterCount(){},JSON,Set};
};
const ctx=vm.createContext(mk());
vm.runInContext(['filterControlKey','captureTabState','saveTabState','restoreTabState'].map(fn).join(';\n')+
  ";const TAB_STATE_KEY='k';",ctx);
const out={};
vm.runInContext('saveTabState()',ctx);
out.saved=JSON.parse(JSON.stringify(ctx.tabStates.spells));
// l'utente va altrove: controlli e ricerca tornano ai valori predefiniti
ctx.searchInput.value='';
ctx.controls.forEach(c=>{if(c.tagName==='SELECT')c.value='';else c.checked=false});
vm.runInContext("restoreTabState('spells')",ctx);
out.q=ctx.searchInput.value;
out.cls=ctx.controls[0].value;
out.ed=ctx.controls[2].checked;
out.levels=ctx.controls.slice(3).map(c=>c.checked);
// un valore che nell'altra lingua non esiste resta su "Tutti"
ctx.controls[0].options=[{value:''},{value:'Chierico'}];ctx.controls[0].value='';
vm.runInContext("restoreTabState('spells')",ctx);
out.missing=ctx.controls[0].value;
// scheda mai visitata: non cambia nulla
ctx.searchInput.value='x';vm.runInContext("restoreTabState('feats')",ctx);
out.untouched=ctx.searchInput.value;
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_each_tab_keeps_search_filters_levels_and_scroll(tmp_path):
    js = tmp_path / 't.js'
    js.write_text(NODE, encoding='utf-8')
    out = json.loads(subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js')],
                                    capture_output=True, encoding='utf-8', check=True).stdout)
    assert out['saved'] == {
        'q': 'cura',
        'controls': {'filter-class': 'Cleric', 'filter-school': '', 'filter-show-30': True,
                     'lv0': False, 'lv1': True, 'lv2': True, 'lv3': True},
        'collapsed': [2], 'scroll': 420, 'detail': 'cure-light-wounds'}
    assert out['q'] == 'cura' and out['cls'] == 'Cleric' and out['ed'] is True
    assert out['levels'] == [False, True, True, True]
    assert out['missing'] == ''
    assert out['untouched'] == 'x'


def test_switching_tab_no_longer_clears_the_search_without_saving():
    src = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    body = src[src.index('async function activateTab('):src.index("document.querySelectorAll('.tab').forEach((btn)")]
    assert body.index('saveTabState()') < body.index("searchInput.value = ''")
    assert 'await buildFilters()' in body and 'restoreTabState(currentTab)' in body
