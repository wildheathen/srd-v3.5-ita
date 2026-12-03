"""Manuali della campagna e filtro per manuale a scelta multipla (#35).

Esegue con node le funzioni vere di frontend/app.js sui dati veri di ogni scheda, con un localStorage finto.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
CATS = ['spells', 'feats', 'skills', 'classes', 'races', 'equipment', 'monsters']

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,dataDir,inputPath]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const read=f=>JSON.parse(fs.readFileSync(dataDir+'/'+f,'utf8'));
const store={};
const localStorage={getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=String(v)},removeItem:k=>{delete store[k]}};
let changes=0;
const ctx=vm.createContext({console,localStorage,getCurrentLang:()=>'it',onCampaignChange:()=>{changes++}});
const m=src.match(/^const CAMPAIGN_KEY = .*$/m)[0];
const names=['slugifyName','itemBookKey','normBookTitle','buildBooksMasterMap','bookGroup','getCampaignBooks',
  'setCampaignBooks','filterByBooks'];
vm.runInContext(m+';var sourcesData=null,sourceSlugMap=null,sourceBookMap=null,booksMasterMap=null;'+names.map(fn).join(';\n')
  +';this.CAMPAIGN_KEY=CAMPAIGN_KEY;',ctx);
// come loadSources di app.js
ctx.sourcesData=read('sources.json');
ctx.sourceBookMap={};ctx.sourceSlugMap={};
for(const [k,v] of Object.entries(ctx.sourcesData)){const n=(v.name_en||'').toLowerCase();if(n)ctx.sourceBookMap[n]=k;
  const s=ctx.slugifyName(v.name_en);if(s&&!(s in ctx.sourceSlugMap))ctx.sourceSlugMap[s]=k;}
ctx.booksMasterMap=ctx.buildBooksMasterMap(read('books-master.json'));
const input=JSON.parse(fs.readFileSync(inputPath,'utf8'));
const out={key:ctx.CAMPAIGN_KEY,storage:[]};
// get/set
out.empty=ctx.getCampaignBooks();
out.saved=ctx.setCampaignBooks(['PH','SpC','PH','nope',3,'']);
out.storage.push(store[ctx.CAMPAIGN_KEY]);
out.read=ctx.getCampaignBooks();
out.cleared=ctx.setCampaignBooks([]);
out.storage.push(ctx.CAMPAIGN_KEY in store);
store[ctx.CAMPAIGN_KEY]='{rotto';out.broken=ctx.getCampaignBooks();
store[ctx.CAMPAIGN_KEY]='"PH"';out.notArray=ctx.getCampaignBooks();
out.changes=changes;
// chiavi e filtri sui dati veri
out.cats={};
for(const cat of input.cats){
  const data=read(cat+'.json');
  const keys=data.map(ctx.itemBookKey);
  const campaign=new Set(input.campaign);
  const inCampaign=ctx.filterByBooks(data,campaign,null);
  const both=ctx.filterByBooks(data,campaign,new Set(input.chosen));
  out.cats[cat]={n:data.length,unknown:keys.filter(k=>!k).length,
    notInCatalog:keys.filter(k=>k&&!ctx.sourcesData[k]).length,
    campaign:inCampaign.map(ctx.itemBookKey),both:both.map(ctx.itemBookKey),
    expectedCampaign:keys.filter(k=>campaign.has(k)).length,
    same:ctx.filterByBooks(data,null,new Set())===data,
    unknownSources:[...new Set(data.filter(i=>!ctx.itemBookKey(i)).map(i=>i.source||''))]};
}
out.groups=Object.fromEntries(input.groupKeys.map(k=>[k,ctx.bookGroup(k)]));
out.allGroups=[...new Set(Object.keys(ctx.sourcesData).map(ctx.bookGroup))];
console.log(JSON.stringify(out));
"""

CAMPAIGN = ['PH', 'SpC', 'CAr', 'SRD', 'MM', 'DMG']
CHOSEN = ['SpC']


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('campaign')
    js, inp = tmp / 'c.js', tmp / 'in.json'
    js.write_text(NODE, encoding='utf-8')
    inp.write_text(json.dumps({'cats': CATS, 'campaign': CAMPAIGN, 'chosen': CHOSEN,
                               'groupKeys': ['SRD', 'PH', 'CAr', 'CM', 'FRCS', 'ECS', 'ToB', 'SpC']}), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(DATA), str(inp)],
                         capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


def test_campaign_books_are_saved_in_local_storage(run):
    assert run['key'] == 'crystalball_campaign_books'
    assert run['empty'] == []
    assert run['saved'] == run['read'] == ['PH', 'SpC']  # doppioni, id fuori catalogo e non stringhe tolti
    assert json.loads(run['storage'][0]) == ['PH', 'SpC']
    assert run['cleared'] == [] and run['storage'][1] is False  # lista vuota: chiave tolta
    assert run['broken'] == [] and run['notArray'] == []
    assert run['changes'] == 2  # l'app si aggiorna a ogni salvataggio


def test_every_entry_with_a_book_gets_a_catalog_id(run):
    for cat in CATS:
        c = run['cats'][cat]
        assert c['notInCatalog'] == 0, cat
    assert run['cats']['spells']['unknown'] == 0
    assert run['cats']['classes']['unknown'] == run['cats']['races']['unknown'] == run['cats']['equipment']['unknown'] == 0
    assert run['cats']['feats']['unknown'] <= 3          # "Dragons of Ebberon": manuale scritto male
    assert run['cats']['skills']['unknown'] <= 6         # 6 abilità senza fonte
    # i mostri di complete-reference.com non hanno manuale: con la campagna attiva restano visibili, segnati «Senza manuale»
    assert run['cats']['monsters']['unknownSources'] == ['complete-reference.com']


def test_campaign_filters_every_tab(run):
    for cat in CATS:
        c = run['cats'][cat]
        assert set(c['campaign']) <= set(CAMPAIGN) | {''}, cat  # '' = manuale sconosciuto: resta visibile
        assert c['campaign'].count('') == c['unknown'], cat
        assert len(c['campaign']) == c['expectedCampaign'] + c['unknown'], cat
        assert set(c['both']) <= set(CHOSEN), cat
        assert c['same'], cat  # senza campagna e senza scelta i dati non cambiano
    for cat in ('spells', 'feats', 'classes', 'races', 'equipment', 'monsters', 'skills'):
        assert run['cats'][cat]['campaign'], f'{cat}: nessuna voce nei manuali base'
    assert run['cats']['spells']['both'] and len(run['cats']['spells']['both']) < len(run['cats']['spells']['campaign'])


def test_books_are_grouped_by_kind(run):
    assert run['groups'] == {'SRD': 'core', 'PH': 'core', 'CAr': 'complete', 'CM': 'complete', 'FRCS': 'fr',
                             'ECS': 'eberron', 'ToB': 'supplement', 'SpC': 'supplement'}
    assert {'core', 'complete', 'supplement', 'fr', 'eberron', 'adventure'} <= set(run['allGroups'])
