"""Valori brevi dei campi in italiano (issue #39): regole, controlli sui valori ufficiali, dati scritti, app."""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))

import short_fields as sf  # noqa: E402
import translate_short_fields as tsf  # noqa: E402
from test_data_schema import render  # noqa: E402

CATS = {'spells': sf.SPELL_FIELDS, 'monsters': sf.MONSTER_FIELDS}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def item(cat, slug):
    base, overlay = ({e['slug']: e for e in load(p)}.get(slug) for p in (DATA / f'{cat}.json', DATA / f'i18n/it/{cat}.json'))
    return cat, base, overlay


@pytest.fixture(scope='module')
def overlays():
    return {c: {e['slug']: e for e in load(DATA / f'i18n/it/{c}.json')} for c in CATS}


# ── Regole ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize('field, en, it', [
    ('casting_time', '1 standard action', '1 azione standard'),
    ('casting_time', '1 full round', '1 round completo'),
    ('range', '60 ft.', '18 m'),
    ('range', 'Close (25 ft. + 5 ft./2 levels)', 'Vicino (7,5 m + 1,5 m per ogni 2 livelli)'),
    ('range', 'Long (400 ft. + 40 ft./level)', 'Lungo (120 m + 12 m per livello)'),
    ('range', '2 miles', '3 km'),
    ('duration', 'Concentration, up to 1 min./level (D)', 'Concentrazione, fino a 1 minuto per livello (I)'),
    ('duration', 'Concentration +2 rounds', 'Concentrazione + 2 round'),
    ('saving_throw', 'None', 'Nessuno'),
    ('saving_throw', 'Will disbelief (if interacted with)', 'Volontà dubita (se si interagisce)'),
    ('spell_resistance', 'Yes (harmless)', 'Sì (innocuo)'),
    ('components', 'V, S, DF, XP', 'V, S, FD, PE'),
    ('target_area_effect', 'Cone-shaped emanation', 'Emanazione a forma di cono'),
    ('target_area_effect', 'One humanoid creature/level, no two of which can be more than 30 ft. apart',
     "Una creatura umanoide per livello, che non possono trovarsi a più di 9 m l'una dall'altra"),
    ('target_area_effect', 'Up to 2 HD/level of plant creatures', 'Fino a 2 DV per livello di creature vegetali'),
    ('target_area_effect', 'Armor or shield touched', 'Armatura o scudo toccato'),
    ('target_area_effect', 'You and one other creature/level', "Incantatore e un'altra creatura per livello"),
    ('target_area_effect', 'One vermin', 'Un parassita'),
    ('target_area_effect', '1 10-ft. cube/level', 'Un cubo con spigolo di 3 m per livello'),
    ('target_area_effect', 'Creature or creatures touched (up to one/level)', 'Creatura o creature toccate (fino a una per livello)'),
    ('target_area_effect', '60-ft. radius, centered on you', "Raggio di 18 m, centrato sull'incantatore"),
    ('target_area_effect', '10-ft.-radius spherical emanation, centered on you',
     "Emanazione sferica del raggio di 3 m, centrata sull'incantatore"),
])
def test_spell_values(field, en, it):
    assert sf.translate_spell_field(field, en) == it


@pytest.mark.parametrize('field, en', [
    ('target_area_effect', 'One color pool'),             # parola senza regola
    ('target_area_effect', '20-ft.-square structure'),    # le parole ci sono, ma in fila non fanno una frase
    ('target_area_effect', 'One spirit creature'),
    ('target_area_effect', 'You; 10-to-60-ft. line'),
    ('range', '20 ft. Area: 20-ft.-radius burst centered on you'),
    ('duration', 'Concentration (max.'),
    ('components', 'V, S, Coldfire'),
])
def test_a_value_is_translated_whole_or_not_at_all(field, en):
    assert sf.translate_spell_field(field, en) is None


@pytest.mark.parametrize('field, en, it', [
    ('type', 'Large Giant', 'Gigante Grande'),
    ('type', 'Medium Outsider (Evil, Extraplanar)', 'Esterno Medio (Extraplanare, Malvagio)'),
    ('type', 'Large Magical Beast (Cold)', 'Bestia magica Grande (Freddo)'),
    ('attack', 'Claw +9 melee (1d6+6)', 'Artiglio +9 in mischia (1d6+6)'),
    ('special_qualities', 'Darkvision 90 ft., scent', 'Scurovisione 27 m, olfatto acuto'),
    ('special_qualities', 'Immunity to fire, tremorsense', 'Immunità al fuoco, percezione tellurica'),
    ('saves', 'Fort +11, Ref +4, Will +3', 'Temp +11, Rifl +4, Vol +3'),
    ('speed', '30 ft. (6 squares), fly 60 ft. (good)', '9 m (6 quadretti), volare 18 m (buona)'),
    ('alignment', 'lawful good', 'legale buono'),
    ('environment', 'Temperate and warm forests', 'Foreste temperate e calde'),
    ('feats', 'Alertness, Weapon Finesse (B)', 'Allerta, Arma Accurata (B)'),
    ('armor_class', '15 (Â–1 size, +2 Dex, +4 natural)', '15 (-1 taglia, +2 Des, +4 naturale)'),
    ('treasure', '1/10th coins; 50% goods', '1/10 monete; 50% beni'),
])
def test_monster_values(field, en, it):
    assert sf.translate_monster_field(field, en) == it


# ── Valori dell'SRD italiano ─────────────────────────────────────────────

@pytest.mark.parametrize('field, en, official, want', [
    # parole spezzate dal PDF: il testo è quello ufficiale, con gli spazi giusti
    ('target_area_effect', 'You', 'Incanta to re', 'Incantatore'),
    ('saving_throw', 'Will disbelief (if interacted with)', 'Volontà dubita (se si interagisce)',
     'Volontà dubita (se si interagisce)'),
    ('target_area_effect', 'One scroll or two pages', 'Una pergamena o due pagine', 'Una pergamena o due pagine'),
    # parola spezzata e nessuna regola per raddrizzarla
    ('target_area_effect', 'Ghostly hand', 'Mano fan ta sma', None),
    # unità mancante, misure scambiate, valore diverso, descrizione finita nel campo
    ('range', 'Close (25 ft. + 5 ft./2 levels)', 'Vicino (7,5 m + 1,5 per ogni 2 livelli)', None),
    ('target_area_effect', 'Cylinder (40-ft radius, 20 ft. high)', 'Un cilindro (raggio di 6 m, altezza di 12 m)', None),
    ('range', 'Touch', 'Vicino (7,5 m + 1,5 m per ogni 2 livelli)', None),
    ('spell_resistance', 'No', 'Sì (oggetto)', None),
    ('range', 'Touch', 'Contatto Bersaglio o', None),
    ('target_area_effect', 'One animal', 'Un animale Funziona come charme su persone', None),
])
def test_official_values_are_checked(field, en, official, want):
    assert tsf.official_value(field, en, official, sf.translate_spell_field(field, en)) == want


# ── Scrittura ────────────────────────────────────────────────────────────

def test_apply_keeps_values_written_by_others_and_drops_its_own_old_ones():
    base = [{'slug': 'a', 'range': '60 ft.', 'duration': '1 round', 'saving_throw': 'Sconosciuto xyz'}]
    overlay = [{'slug': 'a', 'duration': 'Un round, a mano', 'saving_throw': 'Vecchio',
                'field_origin': {'saving_throw': 'deterministic_from_en'}}]
    result, stats, uncovered = tsf.compute('spells', base, overlay)
    out = tsf.apply('spells', overlay, result, ['a'])
    assert out == [{'slug': 'a', 'duration': 'Un round, a mano', 'range': '18 m',
                    'field_origin': {'range': 'deterministic_from_en'}}]
    assert list(uncovered['saving_throw']) == ['Sconosciuto xyz']


@pytest.mark.parametrize('cat', CATS)
def test_data_is_up_to_date_with_the_rules(cat):
    """Dopo un cambio di regole o dati va rilanciato scripts/translate_short_fields.py."""
    base, overlay = load(DATA / f'{cat}.json'), load(DATA / f'i18n/it/{cat}.json')
    official = tsf.official_spell_fields(overlay) if cat == 'spells' else {}
    result, _, _ = tsf.compute(cat, base, overlay, official)
    want = {s: {f: v[0] for f, v in r.items()} for s, r in result.items()}
    got = {e['slug']: {f: e[f] for f in e['field_origin']} for e in overlay if 'field_origin' in e}
    assert got == want


@pytest.mark.parametrize('cat', CATS)
def test_field_origin_matches_the_fields(overlays, cat):
    base = {e['slug']: e for e in load(DATA / f'{cat}.json')}
    seen = set()
    for slug, e in overlays[cat].items():
        for f, origin in e.get('field_origin', {}).items():
            assert f in CATS[cat] and base[slug][f] and e[f], (slug, f)
            assert not re.search(r'[\x00-\x1f]', e[f]), (slug, f)
            seen.add(origin)
    # i mostri non hanno un testo ufficiale italiano nel repo: nessun valore può dirsi ufficiale
    assert seen == ({'official_it', 'deterministic_from_en'} if cat == 'spells' else {'deterministic_from_en'})


def test_spell_coverage_is_at_least_90_percent(overlays):
    need = done = 0
    for b in load(DATA / 'spells.json'):
        for f in sf.SPELL_FIELDS:
            if isinstance(b.get(f), str) and b[f].strip() and not tsf.neutral(b[f]):
                need += 1
                done += f in overlays['spells'].get(b['slug'], {})
    assert done / need >= 0.9


# ── App ──────────────────────────────────────────────────────────────────

node = pytest.mark.skipif(not shutil.which('node'), reason='node non installato')


@node
def test_detect_magic_card_is_italian(tmp_path):
    (html,) = render(tmp_path, item('spells', 'detect-magic'))
    for it in ('1 azione standard', '18 m', 'Emanazione a forma di cono',
               'Concentrazione, fino a 1 minuto per livello (I)', 'Nessuno'):
        assert f'<div class="field-value">{it}</div>' in html
    assert not re.search(r'standard action|60 ft|Cone-shaped|Concentration|>None<', html)


@node
def test_fireball_card_is_italian(tmp_path):
    (html,) = render(tmp_path, item('spells', 'fireball'))
    for it in ('1 azione standard', 'Lungo (120 m + 12 m per livello)', 'Riflessi dimezza', 'Sì'):
        assert f'<div class="field-value">{it}</div>' in html


@node
def test_english_card_stays_english(tmp_path):
    (html,) = render(tmp_path, item('spells', 'detect-magic')[:2] + (None,), lang='en')
    assert '1 standard action' in html and 'azione' not in html


@node
@pytest.mark.parametrize('overlay', [True, False])
def test_troll_stat_block_reads_saves_and_abilities(tmp_path, overlay):
    """Il blocco statistiche deve riconoscere "Temp/Rifl/Vol" e "For/Des/Cos" come prima "Fort/Ref/Will" e "Str/Dex/Con"."""
    _, b, o = item('monsters', 'troll')
    (html,) = render(tmp_path, ('monsters', b, o if overlay else None))
    # qui le etichette sono le chiavi di frontend/i18n: il test non carica i testi dell'interfaccia.
    # Il restyling avvolge l'etichetta nel suggerimento sulla sigla (<abbr class="abbr" data-tip=...>): si toglie qui.
    html = re.sub(r'<abbr class="abbr" data-tip="[^"]*">([^<]*)</abbr>', r'\1', html)
    assert '<dt>mon.fort</dt><dd>+11</dd>' in html and '<dt>mon.ref</dt><dd>+4</dd>' in html and '<dt>mon.will</dt><dd>+3</dd>' in html
    assert '<dt>abil.str</dt><dd>23 <span>+6</span></dd>' in html and '<dt>abil.wis</dt><dd>9 <span>−1</span></dd>' in html
    assert '<dt>mon.hp</dt><dd>63</dd>' in html


@node
def test_monster_type_filter_ignores_size_in_both_languages():
    src = (ROOT / 'frontend/app.js').read_text(encoding='utf-8')
    fn = re.search(r'^function monsterBaseType\(.*?^}', src, re.S | re.M).group(0)
    types = ['Large Giant', 'Gigante Grande (Fuoco)', 'Bestia magica', 'Medium-Size Magical Beast', 'Umanoide mostruoso Medio', None]
    out = subprocess.run(['node', '-e', f'{fn};console.log(JSON.stringify({json.dumps(types)}.map(monsterBaseType)))'],
                         capture_output=True, encoding='utf-8', check=True).stdout
    assert json.loads(out) == ['Giant', 'Gigante', 'Bestia magica', 'Magical Beast', 'Umanoide mostruoso', '']
