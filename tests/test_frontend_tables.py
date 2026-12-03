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


def test_every_script_of_the_page_is_published():
    page = (ROOT / 'index.html').read_text(encoding='utf-8')
    deploy = (ROOT / '.github/workflows/deploy.yml').read_text(encoding='utf-8')
    for name in ('i18n.js', 'text-index.js', 'tables.js', 'app.js'):
        assert f'src="frontend/{name}"' in page
        assert f'frontend/{name} ' in deploy
        assert name.replace('.', '\\.') + '\\"/' in deploy  # cache-busting
