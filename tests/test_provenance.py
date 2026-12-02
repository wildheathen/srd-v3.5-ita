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
    for sub, text in (('sources/srd/spells', EN_TEXT), ('sources/pdf-ita/05-talenti', SRD_IT_TEXT)):
        (tmp_path / sub).mkdir(parents=True)
        (tmp_path / sub / 'a.html').write_text(text, encoding='utf-8')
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
    (repo / 'sources/pdf-ita/05-talenti/b.html').write_text(IT_TEXT, encoding='utf-8')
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


# ── Casi al confine trovati nei dati veri ────────────────────────────────

def test_book_name_with_broken_accent_is_recognised(repo):
    """Nei dati 'Faerûn' compare anche codificato due volte (u con accento letta come due caratteri)."""
    p = repo / 'data/feats.json'
    d = read(p)
    d[0]['source_book'] = "Player's Guide to FaerÃ»n"
    dump(p, d)
    mig.migrate(repo)
    assert entry(repo, 'feats.json', 'bold')['book_id'] == 'PG'


def test_text_half_english_is_not_italian():
    assert not prov.is_italian('il mago può usare la spell of wizard and the')  # 3 parole italiane, 3 inglesi
    assert prov.is_italian('il mago può lanciare un incantesimo della lista con the spell')
