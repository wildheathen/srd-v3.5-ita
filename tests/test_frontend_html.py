"""Testi con tag sbilanciati: closeHtml di frontend/app.js li chiude prima di metterli nella carta."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'

pytestmark = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,inPath]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const a=src.indexOf('function closeHtml(');if(a<0)throw new Error('manca closeHtml');
const code=src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1);
const ctx=vm.createContext({});
vm.runInContext(code,ctx);
console.log(JSON.stringify(JSON.parse(fs.readFileSync(inPath,'utf8')).map(h=>ctx.closeHtml(h))));
"""


def close_html(tmp_path, texts):
    js, data = tmp_path / 'c.js', tmp_path / 'c.json'
    js.write_text(NODE, encoding='utf-8')
    data.write_text(json.dumps(texts), encoding='utf-8')
    out = subprocess.run(['node', str(js), str(ROOT / 'frontend/app.js'), str(data)],
                         capture_output=True, encoding='utf-8', check=True).stdout
    return json.loads(out)


def test_balanced_text_is_unchanged(tmp_path):
    texts = ['', 'solo testo', '<p>a <b>b</b></p>', '<div class="x"><table><tr><td><div>1</div></td></tr></table></div>']
    assert close_html(tmp_path, texts) == texts


def test_extra_and_missing_tags(tmp_path):
    cases = {
        '<ul><li>a</li></ul></div>': '<ul><li>a</li></ul>',
        '<p>a</p></div></div><p>b</p>': '<p>a</p><p>b</p>',
        '<div><p>a</p>': '<div><p>a</p></div>',
        # testo tagliato a metà dell'ultimo tag
        '<p>a</': '<p>a', '<table><tr><td>1</td></tr></ta': '<table><tr><td>1</td></tr></table>',
        '<p>meno di 5: x < 5</p>': '<p>meno di 5: x < 5</p>',
        '<div><table><tr><td>1': '<div><table><tr><td>1</table></div>',
        # tabella tagliata a metà: quello che segue non ne fa parte
        '<table><tr><td>8</div><h3>t</h3><table></table>': '<table><tr><td>8</table><h3>t</h3><table></table>',
        '<table><tr></tr></ta\n </div><p>a</p>': '<table><tr></tr></table><p>a</p>',
        # dentro una tabella il browser ignora il </div> del contenitore
        '<div><table><tr></div><td>1</td></tr></table></div>': '<div><table><tr><td>1</td></tr></table></div>',
    }
    assert close_html(tmp_path, list(cases)) == list(cases.values())


@pytest.mark.parametrize('cat', ['races', 'monsters', 'classes', 'skills', 'feats', 'spells', 'rules'])
def test_no_entry_can_close_the_card(cat, tmp_path):
    """Con un </div> in più la citazione del manuale finiva fuori dalla carta (35 razze, 23 mostri)."""
    items = json.loads((DATA / f'{cat}.json').read_text(encoding='utf-8'))
    texts = [v for e in items for v in e.values() if isinstance(v, str) and '<' in v]
    for before, after in zip(texts, close_html(tmp_path, texts)):
        depth = 0
        # tag interi: il browser legge '</table </div>' come un solo </table>
        for end in (e for e, name in re.findall(r'<(/?)(\w+)[^>]*>', after) if name.lower() == 'div'):
            depth += -1 if end else 1
            assert depth >= 0, after[:200]
        assert depth == 0, after[:200]
        # cambiano solo i tag, mai il testo
        assert re.sub(r'<[^>]*(>|$)', '', before) == re.sub(r'<[^>]*(>|$)', '', after)
