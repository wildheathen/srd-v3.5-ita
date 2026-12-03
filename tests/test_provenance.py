"""Regole della provenienza su dati di prova: cosa scrive la migrazione e cosa si rifiuta di inventare."""
import copy
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import migrate_provenance as mig  # noqa: E402
import provenance as prov  # noqa: E402

EN_TEXT = ('<p>A ball of fire explodes with a low roar and deals damage to every creature '
           'in the area of the spell that is not behind total cover.</p>')
IT_TEXT = ("<p>Una sfera di fuoco esplode con un boato e infligge danni a ogni creatura che si trova "
           "nella zona dell'incantesimo e che non è al riparo.</p>")
SRD_IT_TEXT = ('<p>Il personaggio ottiene un bonus di +2 alle prove di abilità che riguardano la schiena '
               'e le gambe per tutta la durata della prova.</p>')
EN_LABELS = EN_TEXT.replace('<p>', '<p><b>Combattimento:</b> ')


def dump(path, obj, newline=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2) + ('\n' if newline else '')
    path.write_bytes(text.encode('utf-8'))


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


@pytest.fixture
def repo(tmp_path):
    """Repo finto, piccolo ma con la stessa struttura di quello vero."""
    d = tmp_path / 'data'
    dump(d / 'sources.json', {
        'SRD': {'name_en': 'System Reference Document v3.5', 'name_it': 'System Reference Document v3.5'},
        'PH': {'name_en': "Player's Handbook", 'name_it': 'Manuale del Giocatore 3.5'},
        'PG': {'name_en': "Player's Guide to Faerun", 'name_it': "Player's Guide to Faerun"},
        'SC': {'name_en': 'Sunless Citadel, The', 'name_it': ''},
        'SpC': {'name_en': 'Spell Compendium', 'name_it': ''},
        'CAd': {'name_en': 'Complete Adventurer', 'name_it': 'Perfetto Avventuriero'},
    })
    dump(d / 'book_name_map.json', {'Spell Compendium': 'SpC'})
    spell = {'school': 'Evocation', 'level': 'Wiz 3', 'edition': '3.5'}
    dump(d / 'spells.json', [
        dict(spell, name='Fireball', slug='fireball', desc_html=EN_TEXT, source='PH',
             manual_name="Player's Handbook v.3.5", reference='p. 231'),
        dict(spell, name='Aid, Mass', slug='aid-mass', desc_html=EN_TEXT + ' x', source='SC',
             manual_name='Spell Compendium', reference='p. 8'),
        dict(spell, name='Frenzy', slug='frenzy', desc_html=EN_TEXT + ' y', source='CAd',
             manual_name='Complete Adventurer', reference='pag. 93'),
        dict(spell, name='Lost', slug='lost', desc_html='', source='boh', manual_name='Libro Ignoto', reference=''),
    ])
    dump(d / 'i18n/it/spells.json', [
        {'slug': 'fireball', 'name': 'Palla di fuoco', 'desc_html': IT_TEXT, 'reference': 'pag. 266',
         'manual_name': 'Manuale del Giocatore 3.5', 'translation_source': 'ocr', 'reviewed': False},
        {'slug': 'aid-mass', 'name': 'Aiuto di massa', 'desc_html': EN_TEXT + ' x', 'reference': 'pag. 106',
         'manual_name': 'Perfetto Avventuriero'},
        {'slug': 'frenzy', 'name': 'Frenesia', 'desc_html': IT_TEXT, 'reference': 'pag. 93'},
        {'slug': 'lost', 'name': 'Perduto'},
    ])
    feat = {'source_book': "Player's Guide to Faerûn", 'source_page': '33', 'edition': '3.5', 'source': 'dndtools'}
    dump(d / 'feats.json', [
        dict(feat, name='Bold', slug='bold', desc_html=EN_TEXT, reference='p. 61'),
        dict(feat, name='Shy', slug='shy', desc_html=EN_TEXT, reference='p. 33'),
    ], newline=True)
    dump(d / 'i18n/it/feats.json', [
        {'slug': 'bold', 'name': 'Audace', 'desc_html': SRD_IT_TEXT, 'reference': 'pag. 106',
         'translation_source': 'manual', 'reviewed': False},
        {'slug': 'shy', 'name': 'Timido', 'desc_html': EN_LABELS, 'reference': 'p. 33',
         'translation_source': 'manual', 'reviewed': False},
    ])
    for cat in ('classes', 'monsters', 'races', 'skills', 'rules'):
        dump(d / f'{cat}.json', [])
        dump(d / f'i18n/it/{cat}.json', [])
    dump(d / 'equipment.json', [{'name': 'Dagger', 'slug': 'dagger', 'source': 'SRD', 'Cost': '2 gp'}])
    dump(d / 'i18n/it/equipment.json', [{'slug': 'dagger', 'name': 'Pugnale'}])
    dump(d / '5clone/feats_it.json', [])
    dump(d / '5clone/classes_it.json', [])
    dump(tmp_path / 'sources/contrib/5clone_spells_raw.json', [
        {'name_en': 'Fireball', 'manual_name': 'Manuale del Giocatore 3.5', 'page': '266'},
        {'name_en': 'Frenzy', 'manual_name': 'Perfetto Avventuriero', 'page': '93'},
    ])
    for sub, titles, text in (('sources/srd/spells', ['Fireball', 'Aid, Mass', 'Bold', 'Shy'], EN_TEXT),
                              ('sources/pdf-ita/05-talenti', ['AUDACE [GENERALE]'], SRD_IT_TEXT)):
        (tmp_path / sub).mkdir(parents=True)
        (tmp_path / sub / 'a.html').write_text(''.join(f'<h2>{t}</h2>{text}' for t in titles), encoding='utf-8')
    return tmp_path


def entry(repo, rel, slug):
    return next(e for e in read(repo / 'data' / rel) if e['slug'] == slug)


# ── Base inglese ─────────────────────────────────────────────────────────

def test_base_text_found_in_srd_is_official_en(repo):
    mig.migrate(repo)
    e = entry(repo, 'spells.json', 'fireball')
    assert (e['language'], e['text_origin']) == ('en', 'official_en')


def test_base_text_without_evidence_is_unknown(repo):
    mig.migrate(repo)
    assert entry(repo, 'spells.json', 'lost')['text_origin'] == 'unknown'


def test_english_page_and_book_come_from_the_book_name(repo):
    mig.migrate(repo)
    e = entry(repo, 'spells.json', 'fireball')
    assert (e['book_id'], e['page_printed_en']) == ('PH', 231)


def test_book_id_ignores_ambiguous_source_code(repo):
    """source='SC' in spells.json vuol dire Spell Compendium, ma in sources.json SC è Sunless Citadel."""
    mig.migrate(repo)
    assert entry(repo, 'spells.json', 'aid-mass')['book_id'] == 'SpC'


def test_italian_page_in_base_reference_is_not_an_english_page(repo):
    mig.migrate(repo)
    assert 'page_printed_en' not in entry(repo, 'spells.json', 'frenzy')


def test_source_page_wins_over_reference(repo):
    """source_page sta insieme a source_book; reference a volte viene da un altro libro."""
    mig.migrate(repo)
    e = entry(repo, 'feats.json', 'bold')
    assert (e['book_id'], e['page_printed_en']) == ('PG', 33)


def test_unknown_book_gets_no_book_id(repo):
    mig.migrate(repo)
    assert 'book_id' not in entry(repo, 'spells.json', 'lost')


def test_existing_declared_values_are_kept(repo):
    p = repo / 'data/spells.json'
    d = read(p)
    d[0]['page_printed_en'] = 999
    dump(p, d)
    mig.migrate(repo)
    assert entry(repo, 'spells.json', 'fireball')['page_printed_en'] == 999


# ── Overlay italiano ─────────────────────────────────────────────────────

def test_ocr_overlay_is_never_official_it(repo):
    """Anche se il testo fosse nell'SRD italiano, 'ocr' non basta a chiamarlo ufficiale."""
    (repo / 'sources/pdf-ita/05-talenti/b.html').write_text('<h2>PALLA DI FUOCO</h2>' + IT_TEXT, encoding='utf-8')
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'fireball')
    assert (e['language'], e['text_origin']) == ('it', 'unknown')


def test_overlay_text_found_in_italian_srd_is_official_it(repo):
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/feats.json', 'bold')
    assert (e['language'], e['text_origin']) == ('it', 'official_it')


def test_overlay_equal_to_english_is_fallback(repo):
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'aid-mass')
    assert e['language'] == 'en' and 'text_origin' not in e


def test_english_text_with_only_italian_labels_is_fallback(repo):
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/feats.json', 'shy')
    assert e['language'] == 'en' and 'text_origin' not in e


def test_name_only_overlay_gets_no_language(repo):
    mig.migrate(repo)
    assert entry(repo, 'i18n/it/spells.json', 'lost') == {'slug': 'lost', 'name': 'Perduto'}


def test_italian_page_confirmed_by_5clone(repo):
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'fireball')
    assert (e['book_id_it'], e['page_printed_it']) == ('PH', 266)


def test_italian_page_is_read_from_5clone_when_base_had_it(repo):
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'frenzy')
    assert (e['book_id_it'], e['page_printed_it']) == ('CAd', 93)


def test_unconfirmed_pag_is_not_taken_as_italian_page(repo):
    """'pag. 106' senza riscontro: è la memoria di traduzione di Crowdin, non il manuale."""
    mig.migrate(repo)
    for rel, slug in (('i18n/it/spells.json', 'aid-mass'), ('i18n/it/feats.json', 'bold')):
        e = entry(repo, rel, slug)
        assert 'page_printed_it' not in e and 'book_id_it' not in e


def test_conflicting_5clone_pages_are_skipped(repo):
    p = repo / 'sources/contrib/5clone_spells_raw.json'
    dump(p, read(p) + [{'name_en': 'Fireball', 'manual_name': 'Manuale del Giocatore 3.5', 'page': '300'}])
    mig.migrate(repo)
    assert 'page_printed_it' not in entry(repo, 'i18n/it/spells.json', 'fireball')


def test_declared_machine_translation_is_kept(repo):
    p = repo / 'data/i18n/it/spells.json'
    d = read(p)
    extra = {'text_origin': 'machine_from_en', 'translated_from': 'en', 'translation_model': 'm',
             'translation_date': '2026-12-02'}
    d[0].update(extra)
    dump(p, d)
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'fireball')
    assert {k: e[k] for k in extra} == extra


# ── Comportamento generale ───────────────────────────────────────────────

def snapshot(repo):
    return {p.relative_to(repo): p.read_bytes() for p in sorted((repo / 'data').rglob('*.json'))}


def test_migration_is_idempotent(repo):
    assert mig.migrate(repo)['changed']
    first = snapshot(repo)
    assert mig.migrate(repo)['changed'] == []
    assert snapshot(repo) == first


def test_migration_is_idempotent_on_fallback_entry_with_page(repo):
    """Il caso sfuggito: voce non tradotta ma con pagina italiana. A ogni giro 'language' cambiava posto."""
    p = repo / 'sources/contrib/5clone_spells_raw.json'
    dump(p, read(p) + [{'name_en': 'Aid, Mass', 'manual_name': 'Perfetto Avventuriero', 'page': '150'}])
    mig.migrate(repo)
    assert entry(repo, 'i18n/it/spells.json', 'aid-mass')['page_printed_it'] == 150
    assert mig.migrate(repo)['changed'] == []


def test_dry_run_writes_nothing(repo):
    before = snapshot(repo)
    assert mig.migrate(repo, write=False)['changed']
    assert snapshot(repo) == before


def test_migration_only_adds_fields(repo):
    before = {p: json.loads(b) for p, b in snapshot(repo).items()}
    mig.migrate(repo)
    for p, old in before.items():
        new = read(repo / p)
        if isinstance(old, list) and old and isinstance(old[0], dict):
            new = [{k: v for k, v in e.items() if k not in prov.ALL_FIELDS} for e in new]
        assert new == old, p


def test_equipment_is_untouched(repo):
    """renderEquipment mostra a video ogni campo della voce: un campo nuovo finirebbe nell'app."""
    files = [repo / 'data/equipment.json', repo / 'data/i18n/it/equipment.json']
    before = [p.read_bytes() for p in files]
    mig.migrate(repo)
    assert [p.read_bytes() for p in files] == before


def test_final_newline_and_lf_are_preserved(repo):
    mig.migrate(repo)
    assert (repo / 'data/feats.json').read_bytes().endswith(b']\n')
    assert (repo / 'data/spells.json').read_bytes().endswith(b']')
    assert b'\r' not in (repo / 'data/spells.json').read_bytes()


def test_report_counts_text_origins(repo):
    rep = mig.migrate(repo)
    assert rep['overlay']['spells'] == {'unknown': 2, 'fallback_en': 1, 'senza_testo': 1}
    assert rep['overlay']['feats'] == {'official_it': 1, 'fallback_en': 1}
    assert rep['base']['feats'] == {'official_en': 2}


def test_cli_check_exit_code(repo):
    assert mig.main(['--root', str(repo), '--check']) == 1
    assert mig.main(['--root', str(repo)]) == 0
    assert mig.main(['--root', str(repo), '--check']) == 0


def test_missing_evidence_source_is_an_error(repo):
    """Senza le fonti la migrazione metterebbe 'unknown' ovunque: meglio fermarsi."""
    (repo / 'sources/srd/spells/a.html').unlink()
    with pytest.raises(FileNotFoundError):
        mig.migrate(repo)


# ── Cambio del testo da Crowdin ──────────────────────────────────────────

BASE = {'slug': 'a', 'desc_html': EN_TEXT}


def test_refresh_resets_provenance_when_text_changes():
    old = {'slug': 'a', 'desc_html': SRD_IT_TEXT, 'language': 'it', 'text_origin': 'official_it',
           'book_id_it': 'PH', 'page_printed_it': 10}
    new = dict(old, desc_html=IT_TEXT)
    prov.refresh_after_import(new, old, BASE, 'spells')
    assert (new['language'], new['text_origin']) == ('it', 'unknown')
    assert (new['book_id_it'], new['page_printed_it']) == ('PH', 10), 'la pagina non dipende dal testo'


def test_refresh_keeps_provenance_when_text_is_the_same():
    old = {'slug': 'a', 'desc_html': SRD_IT_TEXT, 'language': 'it', 'text_origin': 'official_it'}
    new = dict(copy.deepcopy(old), name='Nome nuovo')
    prov.refresh_after_import(new, old, BASE, 'spells')
    assert new['text_origin'] == 'official_it'


def test_refresh_turns_fallback_into_translation():
    old = {'slug': 'a', 'desc_html': EN_TEXT, 'language': 'en'}
    new = dict(old, desc_html=IT_TEXT)
    prov.refresh_after_import(new, old, BASE, 'spells')
    assert (new['language'], new['text_origin']) == ('it', 'unknown')


def test_refresh_drops_machine_label_on_changed_text():
    old = {'slug': 'a', 'desc_html': SRD_IT_TEXT, 'language': 'it', 'text_origin': 'machine_from_en',
           'translated_from': 'en', 'translation_model': 'm', 'translation_date': '2026-12-02'}
    new = dict(old, desc_html=IT_TEXT)
    prov.refresh_after_import(new, old, BASE, 'spells')
    assert new['text_origin'] == 'unknown'
    assert not {'translated_from', 'translation_model', 'translation_date'} & set(new)


def test_refresh_does_nothing_on_categories_without_provenance():
    new = {'slug': 'a', 'desc_html': IT_TEXT}
    prov.refresh_after_import(new, {}, BASE, 'equipment')
    assert new == {'slug': 'a', 'desc_html': IT_TEXT}


def skill_refresh(old, **new):
    base = {'slug': 'a', 'check': EN_TEXT, 'action': EN_TEXT + ' z'}
    e = {**old, **new}
    prov.refresh_after_import(e, old, base, 'skills')
    return e


MACHINE = {'language': 'mixed', 'text_origin': 'machine_from_en', 'translated_fields': ['check'], 'translated_from': 'en',
           'translation_model': 'm', 'translation_date': '2026-12-02'}


def test_machine_label_survives_when_crowdin_changes_another_field():
    """Se resta anche un solo campo tradotto in automatico, l'etichetta non si può perdere."""
    e = skill_refresh({'slug': 'a', 'check': IT_TEXT, **MACHINE}, action=SRD_IT_TEXT)
    assert (e['text_origin'], e['translation_model'], e['language']) == ('machine_from_en', 'm', 'it')
    e = skill_refresh({'slug': 'a', 'check': IT_TEXT, **MACHINE}, action=EN_TEXT + ' z')
    assert (e['text_origin'], e['language'], e['translated_fields']) == ('machine_from_en', 'mixed', ['check'])


def test_changed_text_is_not_reviewed_any_more():
    old = {'slug': 'a', 'desc_html': SRD_IT_TEXT, 'language': 'it', 'text_origin': 'unknown',
           'translation_source': 'ocr', 'reviewed': True}
    new = dict(old, desc_html=IT_TEXT)
    prov.refresh_after_import(new, old, BASE, 'spells')
    assert new['reviewed'] is False and 'translation_source' not in new
    same = dict(old, name='Nome')
    prov.refresh_after_import(same, old, BASE, 'spells')
    assert same['reviewed'] is True and same['translation_source'] == 'ocr'


def test_declared_entry_without_text_gets_no_language(repo):
    e = {'slug': 'lost', 'name': 'Perduto', 'text_origin': 'machine_from_en'}
    prov.set_text_provenance(e, {'slug': 'lost', 'desc_html': EN_TEXT}, 'spells')
    assert 'language' not in e


def test_page_of_one_book_is_never_put_on_another(repo):
    p = repo / 'data/feats.json'
    d = read(p)
    d[0].update(book_id='PH')
    dump(p, d)
    mig.migrate(repo)
    e = entry(repo, 'feats.json', 'bold')
    assert e['book_id'] == 'PH' and 'page_printed_en' not in e, 'la pagina 33 è di PG'


def test_english_ability_names_do_not_look_italian():
    """'Con' è anche Constitution: 10 mostri inglesi risultavano misti."""
    assert prov.text_language('Str 9, Dex 13, Con 10, poison DC 10 Con 11, Con 12 of the round') == 'en'


def test_italian_text_with_an_english_table_is_mixed():
    table = '<table><tr><td>Type of tree</td><td>oak, ash, yew, large pine, any other tree</td></tr></table>'
    base = {'desc_html': EN_TEXT + table}
    assert prov.overlay_language({'desc_html': IT_TEXT * 4 + table}, base, 'spells')[0] == 'mixed'
    assert prov.overlay_language({'desc_html': IT_TEXT * 4}, base, 'spells')[0] == 'it'


# ── Campi brevi importati da Crowdin ─────────────────────────────────────

SPELL = {'slug': 'a', 'name': 'Aid', 'school': 'Evocation', 'level': 'Cleric 3', 'manual_name': 'Complete Mage'}
SHORT = ['name', 'school', 'level', 'manual_name']


def mark(old, **new):
    e = {**old, **new}
    prov.mark_unverified(e, old, SPELL, SHORT)
    return e.get('unverified_fields')


def test_short_field_changed_by_crowdin_is_unverified():
    assert mark(dict(SPELL), school='Invocazione') == ['school']


def test_unchanged_or_still_english_fields_are_not_marked():
    assert mark(dict(SPELL)) is None
    assert mark(dict(SPELL, school='Invocazione')) is None
    assert mark(dict(SPELL, school='Invocazione'), school='Evocation') is None


def test_unverified_mark_is_kept_and_extended_by_later_imports():
    old = dict(SPELL, school='Invocazione', unverified_fields=['school'])
    assert mark(old) == ['school']
    assert mark(old, level='Chierico 3') == ['school', 'level']
    assert mark(old, school='Evocation') is None, 'tornato inglese, niente da verificare'


# ── Casi al confine trovati nei dati veri ────────────────────────────────

def test_book_name_with_broken_accent_is_recognised(repo):
    """Nei dati 'Faerûn' compare anche codificato due volte (u con accento letta come due caratteri)."""
    p = repo / 'data/feats.json'
    d = read(p)
    d[0]['source_book'] = "Player's Guide to FaerÃ»n"
    dump(p, d)
    mig.migrate(repo)
    assert entry(repo, 'feats.json', 'bold')['book_id'] == 'PG'


def test_text_language():
    assert prov.text_language('il mago può usare la sua lista') == 'it'
    assert prov.text_language('the wizard can use this list') == 'en'
    assert prov.text_language('il mago può usare la spell of wizard and the') == 'mixed'
    assert prov.text_language('Bonus +2 Forza') == 'unknown', 'nessuna parola riconoscibile'


# ── Testi tradotti solo in parte ─────────────────────────────────────────

def add_skill(repo, overlay):
    dump(repo / 'data/skills.json', [{'name': 'Appraise', 'slug': 'appraise', 'source': 'PH',
                                      'check': EN_TEXT, 'desc_html': EN_TEXT + ' z'}])
    dump(repo / 'data/i18n/it/skills.json', [dict(overlay, slug='appraise', name='Valutare')])
    mig.migrate(repo)
    return entry(repo, 'i18n/it/skills.json', 'appraise')


def test_partly_translated_entry_is_mixed_not_italian(repo):
    e = add_skill(repo, {'check': IT_TEXT, 'desc_html': EN_TEXT + ' z'})
    assert (e['language'], e['text_origin'], e['translated_fields']) == ('mixed', 'mixed', ['check'])


def test_field_missing_in_overlay_is_shown_in_english_so_entry_is_mixed(repo):
    e = add_skill(repo, {'check': IT_TEXT})
    assert (e['language'], e['translated_fields']) == ('mixed', ['check'])


def test_fully_translated_entry_is_italian(repo):
    e = add_skill(repo, {'check': IT_TEXT, 'desc_html': IT_TEXT})
    assert (e['language'], e['text_origin']) == ('it', 'unknown') and 'translated_fields' not in e


def test_translated_fields_disappear_when_translation_is_completed(repo):
    add_skill(repo, {'check': IT_TEXT})
    p = repo / 'data/i18n/it/skills.json'
    d = read(p)
    d[0]['desc_html'] = IT_TEXT
    dump(p, d)
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/skills.json', 'appraise')
    assert e['language'] == 'it' and 'translated_fields' not in e


# ── Il testo ufficiale deve stare sotto il titolo giusto ─────────────────

def replace_slug(repo, rel, old, **new):
    p = repo / 'data' / rel
    dump(p, [dict(e, **new) if e['slug'] == old else e for e in read(p)])


def test_official_text_under_another_title_is_not_official(repo):
    """Caso vero: 'Colpo Terrificante' aveva il testo di 'Creare Costrutto'."""
    (repo / 'sources/pdf-ita/05-talenti/a.html').write_text('<h2>ALTRO TALENTO [GENERALE]</h2>' + SRD_IT_TEXT,
                                                            encoding='utf-8')
    mig.migrate(repo)
    assert entry(repo, 'i18n/it/feats.json', 'bold')['text_origin'] == 'unknown'


def test_most_italian_sections_with_that_title_must_agree(repo):
    """L'SRD convertito ha più sezioni 'Colpo Terrificante', una con il testo di un altro talento."""
    (repo / 'sources/pdf-ita/05-talenti/b.html').write_text('<h2>AUDACE [CREAZIONE]</h2>' + IT_TEXT, encoding='utf-8')
    mig.migrate(repo)
    assert entry(repo, 'i18n/it/feats.json', 'bold')['text_origin'] == 'unknown'


def test_known_srd_title_different_from_overlay_name_is_accepted(repo):
    """Cleave si chiama 'Incalzare' nell'SRD e 'Fendente' nell'overlay."""
    replace_slug(repo, 'feats.json', 'bold', slug='cleave', name='Cleave')
    replace_slug(repo, 'i18n/it/feats.json', 'bold', slug='cleave', name='Fendente')
    (repo / 'sources/pdf-ita/05-talenti/a.html').write_text('<h2>INCALZARE [GENERALE]</h2>' + SRD_IT_TEXT,
                                                            encoding='utf-8')
    mig.migrate(repo)
    assert entry(repo, 'i18n/it/feats.json', 'cleave')['text_origin'] == 'official_it'


def test_subsections_belong_to_their_title(repo):
    """Il testo di una classe continua dopo i sottotitoli <h3>."""
    (repo / 'sources/srd/spells/a.html').write_text(
        '<h2>Fireball</h2><p>x</p><h3>Detail</h3>' + EN_TEXT + '<h2>Other</h2>', encoding='utf-8')
    mig.migrate(repo)
    assert entry(repo, 'spells.json', 'fireball')['text_origin'] == 'official_en'
    assert entry(repo, 'spells.json', 'aid-mass')['text_origin'] == 'unknown'


def test_monster_variant_is_found_under_its_family_title(repo):
    """'Air Elemental, Large' sta nella sezione 'Elemental'; una parola in comune non basta se il testo è altrove."""
    (repo / 'sources/srd/spells/m.html').write_text('<h2>Elemental</h2>' + EN_TEXT, encoding='utf-8')
    m = {'type': 'x', 'source': 'SRD', 'desc_html': EN_TEXT}
    dump(repo / 'data/monsters.json', [dict(m, name='Air Elemental, Large', slug='ael'), dict(m, name='Golem', slug='gol')])
    mig.migrate(repo)
    assert entry(repo, 'monsters.json', 'ael')['text_origin'] == 'official_en'
    assert entry(repo, 'monsters.json', 'gol')['text_origin'] == 'unknown'


def test_rules_page_is_compared_with_its_own_file(repo):
    """Le pagine di regole hanno un nome italiano nei dati base: si confronta il file sorgente dichiarato."""
    r = {'source': 'SRD', 'desc_html': EN_TEXT}
    dump(repo / 'data/rules.json', [dict(r, name='Regole', slug='r1', source_file='spells/a.html'),
                                    dict(r, name='Altre', slug='r2', source_file='spells/manca.html')])
    mig.migrate(repo)
    assert entry(repo, 'rules.json', 'r1')['text_origin'] == 'official_en'
    assert entry(repo, 'rules.json', 'r2')['text_origin'] == 'unknown'


# ── Rilanciare la migrazione quando il testo cambia ──────────────────────

def test_official_origin_is_recomputed_when_text_changes(repo):
    mig.migrate(repo)
    replace_slug(repo, 'spells.json', 'fireball', desc_html=IT_TEXT)
    replace_slug(repo, 'i18n/it/feats.json', 'bold', desc_html=IT_TEXT)
    mig.migrate(repo)
    assert entry(repo, 'spells.json', 'fireball')['text_origin'] == 'unknown'
    assert entry(repo, 'i18n/it/feats.json', 'bold')['text_origin'] == 'unknown'


@pytest.mark.parametrize('origin', ['machine_from_en', 'community'])
@pytest.mark.parametrize('text', ['<p>Bonus +2</p>', IT_TEXT, EN_LABELS], ids=['breve', 'italiano', 'etichette'])
def test_declared_origin_is_never_erased(repo, origin, text):
    p = repo / 'data/i18n/it/spells.json'
    d = read(p)
    extra = {'language': 'it', 'text_origin': origin}
    if origin == 'machine_from_en':
        extra.update(translated_from='en', translation_model='m', translation_date='2026-12-02')
    d[0] = {'slug': 'fireball', 'name': 'Palla di fuoco', 'desc_html': text, **extra}
    dump(p, d)
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'fireball')
    assert {k: e.get(k) for k in extra} == extra


def test_short_text_without_known_words_is_unknown(repo):
    replace_slug(repo, 'i18n/it/spells.json', 'fireball', desc_html='<p>Bonus +2 Forza</p>')
    mig.migrate(repo)
    e = entry(repo, 'i18n/it/spells.json', 'fireball')
    assert (e['language'], e['text_origin']) == ('unknown', 'unknown')


# ── Revisione del 2026-12-03 (punti 1 e 2) ───────────────────────────────

def test_declared_machine_text_still_english_is_not_marked_italian():
    """Punto 1: un testo dichiarato automatico ma uguale all'inglese è inglese, non 'it'."""
    e = {'slug': 'x', 'desc_html': EN_TEXT, 'text_origin': 'machine_from_en'}
    prov.set_text_provenance(e, {'slug': 'x', 'desc_html': EN_TEXT}, 'spells')
    assert (e['language'], e['text_origin']) == ('en', 'machine_from_en')
    e = {'slug': 'x', 'desc_html': IT_TEXT, 'text_origin': 'machine_from_en'}
    prov.set_text_provenance(e, {'slug': 'x', 'desc_html': EN_TEXT}, 'spells')
    assert e['language'] == 'it'


def test_refresh_of_declared_skill_measures_the_language():
    """Punto 1, voci con più campi: l'unico campo rimasto 'automatico' è inglese (il modello l'ha lasciato così)."""
    still_english = EN_TEXT.replace('roar', 'roar and smoke')
    e = skill_refresh({'slug': 'a', 'check': still_english, **MACHINE}, action=EN_TEXT + ' z')
    assert (e['text_origin'], e['language']) == ('machine_from_en', 'en')


def test_new_entry_from_crowdin_gets_its_short_fields_marked():
    """Punto 2a: una voce che l'overlay non aveva entra da Crowdin con i campi brevi da verificare."""
    e = dict(SPELL, school='Invocazione', level='Chierico 3')
    prov.mark_unverified(e, None, SPELL, SHORT)
    assert e['unverified_fields'] == ['school', 'level']


def test_class_table_is_text_not_a_short_field():
    """Punto 2b: table_html e desc_html_dndtools sono testi: se Crowdin li cambia la revisione non vale più."""
    base = {'slug': 'a', 'desc_html': EN_TEXT, 'table_html': '<table><tr><td>Level</td></tr></table>',
            'desc_html_dndtools': EN_TEXT}
    for field in ('table_html', 'desc_html_dndtools'):
        old = {'slug': 'a', 'desc_html': IT_TEXT, 'language': 'it', 'text_origin': 'official_it',
               'translation_source': 'pdf', 'reviewed': True}
        new = dict(old, **{field: '<table><tr><td>Livello della classe</td></tr></table>'})
        prov.refresh_after_import(new, old, base, 'classes')
        assert new['reviewed'] is False and 'translation_source' not in new, field
        assert field in prov.text_fields('classes')


def test_crowdin_import_does_not_mark_class_tables_as_short_fields(tmp_path, monkeypatch):
    """Punto 2b, con l'import vero: una tabella tradotta non finisce in unverified_fields."""
    import importlib
    sync = importlib.import_module('crowdin_sync')
    monkeypatch.setattr(sync, 'ROOT', str(tmp_path))
    d = tmp_path / 'data'
    dump(d / 'classes.json', [{'slug': 'a', 'name': 'Adept', 'desc_html': EN_TEXT, 'table_html': '<p>Level</p>'}])
    dump(d / 'i18n/it/classes.json', [{'slug': 'a', 'name': 'Adepto', 'desc_html': IT_TEXT, 'reviewed': True}])
    dump(d / 'i18n/crowdin/it/classes.json', {'a.name': 'Adepto', 'a.desc_html': IT_TEXT,
                                               'a.table_html': '<p>Livello della classe</p>'})
    sync.import_translations('it')
    (e,) = read(d / 'i18n/it/classes.json')
    assert e['table_html'] == '<p>Livello della classe</p>'
    assert 'table_html' not in e.get('unverified_fields', []) and e['reviewed'] is False
