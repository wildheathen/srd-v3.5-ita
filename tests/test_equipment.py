"""Equipaggiamento: ogni valore sta nella sua colonna e ogni voce è un oggetto vero, non il titolo di un gruppo."""
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))

WEIGHT = re.compile(r'^[+x]?[\d,/-]+( lb\.)?$|^—$|^$|^special$')


def load(rel):
    return json.loads((DATA / rel).read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def items():
    return {e['slug']: e for e in load('equipment.json')}


def pick(e, *fields):
    return tuple(e.get(f) for f in fields)


def test_bolts_weight_is_in_the_weight_column(items):
    """La riga dell'SRD ha una cella in meno: tutto era spostato di una colonna."""
    assert pick(items['bolts-5'], 'Critical', 'Range Increment', 'Weight', 'Type') == ('—', '—', '1 lb.', '—')


def test_net_range_is_not_a_critical(items):
    assert pick(items['net'], 'Critical', 'Range Increment', 'Weight', 'Type') == ('—', '10 ft.', '6 lb.', '—')


def test_weapon_values(items):
    e = items['dagger']
    assert pick(e, 'Group', 'Subgroup', 'Cost', 'Dmg (S)', 'Dmg (M)', 'Critical', 'Range Increment', 'Weight', 'Type') == (
        'Simple Weapons', 'Light Melee Weapons', '2 gp', '1d3', '1d4', '19–20/x2', '10 ft.', '1 lb.', 'Piercing or slashing')
    assert items['longsword']['Group'] == 'Martial Weapons', 'prima risultavano tutte armi semplici'
    assert items['whip4']['Group'] == 'Exotic Weapons'


def test_armor_has_its_statistics(items):
    """Prima le armature avevano solo il nome, sotto l'etichetta 'Speed'."""
    e = items['full-plate']
    assert pick(e, 'Group', 'Cost', 'Armor/Shield Bonus', 'Maximum Dex Bonus', 'Armor Check Penalty',
                'Arcane Spell Failure Chance', 'Speed (30 ft.)', 'Speed (20 ft.)', 'Weight') == (
        'Heavy armor', '1,500 gp', '+8', '+1', '–6', '35%', '20 ft.', '15 ft.', '50 lb.')
    assert pick(items['buckler'], 'Group', 'Armor/Shield Bonus', 'Weight') == ('Shields', '+1', '5 lb.')


def test_locked_gauntlet_weight_is_not_shifted(items):
    """Nella sua riga una cella è un <th>: il parser la saltava."""
    e = items['gauntlet-locked']
    assert pick(e, 'Cost', 'Armor Check Penalty', 'Weight') == ('8 gp', 'Special', '+5 lb.')
    assert e['Notes'] == 'Hand not free to cast spells.'


def test_goods_have_price_weight_and_group(items):
    assert pick(items['backpack-empty'], 'Group', 'Cost', 'Weight') == ('Adventuring Gear', '2 gp', '2 lb.')
    assert pick(items['spyglass'], 'Cost', 'Weight') == ('1,000 gp', '1 lb.')
    assert pick(items['spell-9th-level'], 'Group', 'Cost') == ('Spellcasting and Services', 'Caster level x 90 gp')


def test_generic_rows_have_a_name_that_says_what_they_are(items):
    got = {s: pick(items[s], 'name', 'Cost') for s in ('lock-good', 'inn-stay-good', 'meals-good', 'saddle-military',
                                                       'saddle-exotic-military', 'ale-mug', 'wine-fine-bottle')}
    assert got == {
        'lock-good': ('Lock, good', '80 gp'), 'inn-stay-good': ('Inn stay (per day), good', '2 gp'),
        'meals-good': ('Meals (per day), good', '5 sp'), 'saddle-military': ('Saddle, military', '20 gp'),
        'saddle-exotic-military': ('Saddle, exotic, military', '60 gp'), 'ale-mug': ('Ale, mug', '4 cp'),
        'wine-fine-bottle': ('Wine, fine (bottle)', '10 gp')}


def test_group_titles_are_not_items(items):
    titles = {'light-armor', 'medium-armor', 'heavy-armor', 'shields', 'extras', 'lock', 'ale', 'inn-stay-per-day',
              'meals-per-day', 'wine', 'barding', 'horse', 'saddle', 'saddle-exotic'}
    assert not titles & set(items)
    assert 'horse-heavy' in items and 'pony' in items


def test_every_item_has_data(items):
    for s, e in items.items():
        assert e.get('Cost'), (s, 'senza prezzo')
        assert e.get('Group'), (s, 'senza gruppo')
        if e['Group'] != 'Spellcasting and Services':
            assert 'Weight' in e and WEIGHT.match(e['Weight']), (s, e.get('Weight'))


def test_columns_hold_the_right_kind_of_value(items):
    for s, e in items.items():
        assert re.match(r'^([+]?[\d,]+(\.\d+)? [csgp]p.*|x\d|—|special|Caster level x \d+ gp)$', e['Cost']), (s, e['Cost'])
        if e['_category'] == 'weapon':
            assert re.match(r'^(—|\d+ ft\.|)$', e['Range Increment']), (s, e['Range Increment'])
            assert re.match(r'^(—|(19–20|18–20)?/?x\d(/x\d)?)$', e['Critical']), (s, e['Critical'])
            for f in ('Dmg (S)', 'Dmg (M)'):
                assert re.match(r'^(—|1|\d*d\d+(/\d*d\d+)?)$', e[f]), (s, f, e[f])


def test_footnote_numbers_are_not_glued_to_values(items):
    assert items['unarmed-strike']['Dmg (S)'] == '1d2', "era '1d23': 1d2 con la nota 3"
    assert items['longspear4']['name'] == 'Longspear'
    assert items['longspear4']['Notes'] == 'Reach weapon.'
    assert items['shield-tower']['Armor/Shield Bonus'] == '+4'
    assert not [e['name'] for e in items.values() if re.search(r'[a-z]\d$', e['name'])]


def test_slugs_are_unique_and_the_overlay_follows():
    base = [e['slug'] for e in load('equipment.json')]
    assert len(base) == len(set(base))
    for rel in ('i18n/it/equipment.json',):
        assert [e['slug'] for e in load(rel)] == base
    # solo il file inglese: quello italiano lo scrive Crowdin e può avere ancora le chiavi vecchie
    assert set(load('i18n/crowdin/en/equipment.json')) == {f'{s}.name' for s in base}


def test_parser_output_is_the_committed_file():
    """Il file si rigenera con: python scripts/parse_srd.py equipment"""
    pytest.importorskip('bs4')
    import parse_srd
    assert parse_srd.parse_all_equipment() == load('equipment.json')
