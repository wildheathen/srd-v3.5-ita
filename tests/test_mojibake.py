"""Caratteri corrotti (mojibake) nei dati: issue #34.

Gli esempi sono scritti con chr() per non avere caratteri invisibili nel sorgente.
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import fix_mojibake as fm  # noqa: E402

A, AT = chr(0xC2), chr(0xC3)        # Â Ã
EN, EM, TIMES = chr(0x2013), chr(0x2014), chr(0xD7)
RSQUO, DEG, UCIRC = chr(0x2019), chr(0xB0), chr(0xFB)


@pytest.mark.parametrize('path', fm.target_files(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_no_corrupted_sequences_in_data(path):
    """Fallisce se ricompaiono "Â"/"Ã" + continuazione, "Â-"/"Ã-" o controlli C1 (U+0080-U+009F)."""
    text = path.read_text(encoding='utf-8')
    found = fm.problems(text)
    assert not found, f'{len(found)} sequenze corrotte, per esempio {found[:5]!a}: python scripts/fix_mojibake.py'


@pytest.mark.parametrize('bad, good', [
    # gli esempi della issue
    ('Str 12, Dex 14, Con ' + A + '-, Int 13', 'Str 12, Dex 14, Con ' + EM + ', Int 13'),
    ('obeys the aboleth' + A + chr(0x92) + 's telepathic commands', 'obeys the aboleth' + RSQUO + 's telepathic commands'),
    ('grimoires across Faer' + AT + chr(0xBB) + 'n', 'grimoires across Faer' + UCIRC + 'n'),
    ('between 0' + A + chr(0xB0) + ' F and 90' + A + chr(0xB0) + ' F', 'between 0' + DEG + ' F and 90' + DEG + ' F'),
    ('equal to 5 ' + AT + chr(0x2014) + ' the spell', 'equal to 5 ' + TIMES + ' the spell'),
    # byte persi, ricostruiti dal contesto
    ('Solitary or crew (2' + A + '-10)', 'Solitary or crew (2' + EN + '10)'),
    ('16 (' + A + '-1 size, +4 natural)', '16 (' + EN + '1 size, +4 natural)'),
    ('Bite +7 melee (1d6+1/' + AT + '-3)', 'Bite +7 melee (1d6+1/' + TIMES + '3)'),
    ('+4/' + A + '-', '+4/' + EM),
    (A + '1/2', '1/2'),
    # un solo livello (Windows-1252 letto come latin-1)
    ('the ranger' + chr(0x92) + 's favored', 'the ranger' + RSQUO + 's favored'),
    # trattino morbido corrotto
    ('Intelli' + A + chr(0xAD) + 'gence', 'Intelligence'),
    ('toward heal' + A + chr(0xAD) + ' ing', 'toward healing'),
])
def test_repair_text(bad, good):
    assert fm.repair_text(bad) == good
    assert fm.repair_text(good) == good, 'idempotente'


def test_repair_leaves_good_text_alone():
    good = 'Selûne, Faerûn, protégé, 5 × 3, 0° F, Con —, 2–10, l’arco, Ragnarök, trattino' + chr(0xAD) + 'morbido'
    assert fm.repair_text(good) == good


def test_repair_reports_what_it_does():
    events = []
    fm.repair_text('Con ' + A + '-, Dex 2' + A + '-4', events)
    assert [k for k, _, _ in events] == ['Â- prima di cifra -> – (meno, intervallo)', 'Â- isolato -> — (nessun valore)']


def test_fix_monsters_no_longer_loses_dashes():
    """fix_monsters.py sostituiva U+0097 e U+0096 con "-": da lì vengono "Con Â-" e "Ã-3"."""
    import fix_monsters
    assert fix_monsters.normalize_whitespace('Con ' + A + chr(0x97) + ',  Int 3') == 'Con ' + EM + ', Int 3'
    assert fix_monsters.normalize_whitespace('(1d6+1/' + AT + chr(0x97) + '3)') == '(1d6+1/' + TIMES + '3)'
    assert fix_monsters.clean_cr(A + chr(0xBD)) == '1/2'


def test_crowdin_import_repairs_mojibake(tmp_path, monkeypatch):
    """I file di Crowdin hanno ancora i testi corrotti: l'import non deve riportarli nell'overlay."""
    import crowdin_sync
    (tmp_path / 'data/i18n/crowdin/it').mkdir(parents=True)
    (tmp_path / 'data/i18n/it').mkdir(parents=True)
    base = [{'slug': 'aboleth-grand', 'name': 'Aboleth, Grand',
             'desc_html': 'the aboleth' + RSQUO + 's commands'}]
    (tmp_path / 'data/monsters.json').write_text(json.dumps(base, ensure_ascii=False), encoding='utf-8')
    flat = {'aboleth-grand.name': 'Aboleth Grande',
            'aboleth-grand.desc_html': 'the aboleth' + A + chr(0x92) + 's commands'}
    (tmp_path / 'data/i18n/crowdin/it/monsters.json').write_text(json.dumps(flat, ensure_ascii=False), encoding='utf-8')
    monkeypatch.setattr(crowdin_sync, 'ROOT', str(tmp_path))
    crowdin_sync.import_translations('it')
    got = json.loads((tmp_path / 'data/i18n/it/monsters.json').read_text(encoding='utf-8'))
    assert got[0]['desc_html'] == 'the aboleth' + RSQUO + 's commands'
    assert not fm.problems(json.dumps(got, ensure_ascii=False))


def test_check_mode_reports_zero():
    assert fm.main(['--check']) == 0
