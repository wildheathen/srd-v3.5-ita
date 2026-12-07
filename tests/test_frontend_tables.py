"""Tabelle dei testi: frontend/tables.js riconosce il tipo di ogni colonna e il sito lo pubblica."""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_column_kind():
    cases = [
        (['+2', '+10', '–1'], 'num'),
        (['+0', '+1', '+2'], 'num'),
        (['300 gp', '7,500 gp', '—'], 'num'),
        (['+0', '+6/+1', '+15/+10/+5'], 'seq'),
        (['1d6 rounds', '1d6x10 minutes', '1d6 days'], 'seq'),
        (['01–34', '35–62', '100', '—'], 'tok'),
        (['3', '1+1', '—', '2+1', '—'], 'tok'),
        (['1st', '2nd', '20th'], 'tok'),
        (['3', '4', '5'], 'tok'),
        (['?', '?', '2', '10'], 'num'),
        (['—', '—'], 'tok'),
        (['', ''], 'text'),
        (['Faint', 'Moderate', 'Strong'], 'text'),
        (['3rd or lower', '5th or lower'], 'text'),
        (['Turn or rebuke undead', '', ''], 'text'),
        (['30 ft., burrow 10ft.', 'Swim 10ft.'], 'text'),
    ]
    code = ('const {columnKind}=require(process.argv[1]);'
            'console.log(JSON.stringify(JSON.parse(process.argv[2]).map(columnKind)))')
    out = subprocess.run(['node', '-e', code, str(ROOT / 'frontend/tables.js'), json.dumps([c for c, _ in cases])],
                         capture_output=True, encoding='utf-8', check=True).stdout
    for (values, want), got in zip(cases, json.loads(out)):
        assert got == want, values


def test_every_script_of_the_page_is_published(tmp_path):
    """Il deploy costruisce il sito con scripts/build_site.py (#38): ogni script della pagina è copiato, ha ?v=<commit>
    ed è nella lista dei file che il service worker salva all'installazione."""
    import sys
    sys.path.insert(0, str(ROOT / 'scripts'))
    import build_site
    page = (ROOT / 'index.html').read_text(encoding='utf-8')
    deploy = (ROOT / '.github/workflows/deploy.yml').read_text(encoding='utf-8')
    assert 'python scripts/build_site.py --out _site' in deploy
    built = build_site.cache_bust(page, 'abc1234')
    core = build_site.precache_list((ROOT / 'sw.js').read_text(encoding='utf-8').replace('__APP_VERSION__', 'abc1234'))
    for name in ('i18n.js', 'text-index.js', 'tables.js', 'app.js'):
        assert f'src="frontend/{name}"' in page
        assert f'src="frontend/{name}?v=abc1234"' in built  # cache-busting
        assert f'frontend/{name}?v=abc1234' in core
    # la copia prende tutti gli script di frontend/ (la prova sul sito costruito sta in tests/test_build_site.py)
    assert "(root / 'frontend').glob('*.js')" in (ROOT / 'scripts/build_site.py').read_text(encoding='utf-8')
