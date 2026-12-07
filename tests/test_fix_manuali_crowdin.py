"""Manuale italiano dell'overlay (Crowdin) di un altro libro: scripts/fix_manuali_crowdin.py.

La memoria di traduzione di Crowdin ha usato la stessa resa in libri diversi: 556 incantesimi dello Spell Compendium
citati come «Perfetto Avventuriero, pag. 95», voci di Oriental Adventures come «Perfetto Arcanista».
"""
import csv
import importlib
import json
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tests'))

import fix_manuali_crowdin as fmc  # noqa: E402
import provenance as prov  # noqa: E402


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def books():
    return fmc.Books(ROOT)


def spell(**k):
    return {'slug': 'x', 'source': 'SpC', 'book_id': 'SpC', 'manual_name': 'Spell Compendium', 'reference': 'p. 7', **k}


# ── regola ───────────────────────────────────────────────────────────────

def test_wrong_book_with_an_italian_name_gets_the_right_italian_name(books):
    it = {'slug': 'x', 'manual_name': 'Perfetto Avventuriero', 'reference': 'pag. 95',
          'unverified_fields': ['manual_name', 'reference', 'school'], 'school': 'Evocazione'}
    p = fmc.fix_entry('spells', it, spell(), books)
    assert (p['book'], p['right']) == ('CAd', 'SpC')
    assert it == {'slug': 'x', 'manual_name': 'Compendio degli Incantesimi', 'unverified_fields': ['school'],
                  'school': 'Evocazione'}, 'la pagina del libro sbagliato si toglie, non si inventa'
    assert fmc.fix_entry('spells', it, spell(), books) is None, 'idempotente'


def test_wrong_book_without_an_italian_name_is_removed(books):
    base = {'slug': 'x', 'source': 'OA', 'book_id': 'OA', 'source_book': 'Oriental Adventures', 'reference': 'p. 9'}
    it = {'slug': 'x', 'name': 'Nome', 'source_book': 'Perfetto Arcanista', 'reference': 'pag. 106',
          'unverified_fields': ['source_book']}
    fmc.fix_entry('feats', it, base, books)
    assert it == {'slug': 'x', 'name': 'Nome'}


def test_italian_edition_of_the_entry_wins_and_keeps_its_page(books):
    """Classe di Defenders of the Faith ristampata nel Perfetto Sacerdote (book_id_it): vale quel libro."""
    base = {'slug': 'x', 'source': 'DF', 'book_id': 'DF', 'source_book': 'Defenders of the Faith', 'reference': 'p. 5'}
    it = {'slug': 'x', 'source_book': 'Libro delle Imprese Eroiche', 'reference': 'pag. 20',
          'book_id_it': 'CD', 'page_printed_it': 33}
    fmc.fix_entry('classes', it, base, books)
    assert it == {'slug': 'x', 'source_book': 'Perfetto Sacerdote', 'book_id_it': 'CD', 'page_printed_it': 33}


@pytest.mark.parametrize('it, base', [
    ({'manual_name': 'Spell Compendium', 'reference': 'pag. 95'}, spell()),  # non tradotto
    ({'manual_name': 'Compendio degli Incantesimi'}, spell()),  # giusto
    ({'manual_name': 'Perfetto Mago'}, spell(book_id='CM', source='CM', manual_name='Complete Mage')),  # nome fuori catalogo
    # citazione inglese di un altro libro (ristampa): tradotta fedelmente
    ({'manual_name': 'Manuale delle Miniature'}, spell(book_id='CAr', source='CAr', manual_name='Miniatures Handbook')),
    ({'manual_name': 'Perfetto Arcanista'}, spell(source='CAr')),  # source della voce
    ({'manual_name': 'Perfetto Arcanista', 'book_id_it': 'CAr'}, spell()),  # edizione italiana della voce
])
def test_books_of_the_entry_are_not_touched(books, it, base):
    it = {'slug': 'x', **it}
    before = dict(it)
    assert fmc.fix_entry('spells', it, base, books) is None
    assert it == before


def test_page_confirmed_on_the_ocr_is_not_touched(books):
    it = {'slug': 'x', 'manual_name': 'Perfetto Avventuriero', 'reference': 'pag. 160', 'book_id_it': 'CD',
          'page_printed_it': 160, 'page_pdf_it': 159}
    before = dict(it)
    p = fmc.fix_entry('spells', it, spell(source='CD', book_id='CD', manual_name='Complete Divine'), books)
    assert p['confirmed'] and it == before


def test_compilation_entry_with_a_book_without_ocr_is_a_doubt(books):
    """Un incantesimo dello Spell Compendium attribuito a Eroi dell'Orrore: può essere la prima pubblicazione."""
    it = {'slug': 'x', 'manual_name': "Eroi dell'Orrore", 'reference': 'pag. 135'}
    before = dict(it)
    p = fmc.fix_entry('spells', it, spell(), books)
    assert p['doubt'] and it == before
    # con un manuale che ha l'OCR la prova c'è: il titolo non c'è (altrimenti book_id_it sarebbe quel libro)
    assert not books.problem('spells', {'slug': 'x', 'manual_name': 'Perfetto Avventuriero'}, spell())['doubt']


def test_without_catalog_nothing_changes(tmp_path):
    it = {'slug': 'x', 'manual_name': 'Perfetto Avventuriero', 'reference': 'pag. 95'}
    assert fmc.fix_entry('spells', it, spell(), fmc.Books(tmp_path)) is None


# ── dati ─────────────────────────────────────────────────────────────────

def test_no_overlay_entry_cites_the_italian_book_of_another_book(books):
    """Restano solo le voci con la pagina italiana confermata sull'OCR (da correggere su Crowdin) e i dubbi."""
    left = []
    for cat in prov.CATEGORIES:
        base = {e['slug']: e for e in load(DATA / f'{cat}.json')}
        for e in load(DATA / f'i18n/it/{cat}.json'):
            p = books.problem(cat, e, base.get(e['slug']))
            if p and not p['confirmed'] and not p['doubt']:
                left.append((cat, e['slug'], p['value']))
    assert not left, f'{len(left)} voci, per esempio {left[:5]}: python scripts/fix_manuali_crowdin.py'


def test_check_reports_nothing_to_fix():
    assert fmc.process(ROOT, write=False)['changed'] == 0


@pytest.mark.skipif(not shutil.which('node'), reason='node non installato')
def test_app_shows_the_right_italian_book_for_spell_compendium(tmp_path):
    from test_data_schema import footer, render
    base = next(e for e in load(DATA / 'spells.json') if e['slug'] == 'acid-breath')
    it = next(e for e in load(DATA / 'i18n/it/spells.json') if e['slug'] == 'acid-breath')
    (html,) = render(tmp_path, ('spells', base, it))
    assert footer(html) == [('EN', 'Spell Compendium, p. 7'), ('IT', 'Compendio degli Incantesimi')]


# ── import da Crowdin ────────────────────────────────────────────────────

@pytest.fixture
def crowdin_copy(tmp_path):
    (tmp_path / 'data').mkdir()
    for f in DATA.glob('*.json'):
        shutil.copy(f, tmp_path / 'data')
    shutil.copytree(DATA / 'i18n', tmp_path / 'data/i18n')
    return tmp_path


def test_crowdin_still_has_the_wrong_books():
    """Il file di Crowdin ha ancora i valori sbagliati: se cambia, la protezione dell'import va ripensata."""
    flat = load(DATA / 'i18n/crowdin/it/spells.json')
    assert (flat['acid-breath.manual_name'], flat['acid-breath.reference']) == ('Perfetto Avventuriero', 'pag. 95')


def test_crowdin_import_does_not_bring_back_the_wrong_book(crowdin_copy, monkeypatch):
    p = crowdin_copy / 'data/i18n/crowdin/it/feats.json'
    flat = load(p)
    slug = next(e['slug'] for e in load(DATA / 'feats.json') if e.get('book_id') == 'OA')
    flat[f'{slug}.source_book'], flat[f'{slug}.reference'] = 'Perfetto Arcanista', 'pag. 106'
    p.write_text(json.dumps(flat, ensure_ascii=False), encoding='utf-8')
    sync = importlib.import_module('crowdin_sync')
    monkeypatch.setattr(sync, 'ROOT', str(crowdin_copy))
    sync.import_translations('it')
    got = {}
    for cat in prov.CATEGORIES:
        base = {e['slug']: e for e in load(DATA / f'{cat}.json')}
        overlay = load(crowdin_copy / f'data/i18n/it/{cat}.json')
        assert overlay == load(DATA / f'i18n/it/{cat}.json') or cat == 'feats', cat
        books = fmc.Books(crowdin_copy)
        got[cat] = [e['slug'] for e in overlay if (pr := books.problem(cat, e, base[e['slug']]))
                    and not pr['confirmed'] and not pr['doubt']]
    assert not any(got.values()), got
    e = next(x for x in load(crowdin_copy / 'data/i18n/it/feats.json') if x['slug'] == slug)
    assert e.get('source_book') != 'Perfetto Arcanista' and e.get('reference') != 'pag. 106'


# ── elenco per Crowdin ───────────────────────────────────────────────────

def test_list_for_crowdin_is_up_to_date():
    import crowdin_dubbi
    with open(ROOT / 'docs/crowdin-da-correggere.csv', encoding='utf-8', newline='') as f:
        rows = list(csv.reader(f))
    assert rows[0] == crowdin_dubbi.HEADER
    assert rows[1:] == crowdin_dubbi.collect(ROOT), 'python scripts/crowdin_dubbi.py'
    by_key = {r[2]: r for r in rows[1:]}
    assert by_key['acid-breath.manual_name'][4:6] == ['Perfetto Avventuriero', 'Compendio degli Incantesimi']
    assert by_key['acid-breath.reference'][0] == crowdin_dubbi.OTHER_BOOK_PAGE
    assert by_key['acid-breath.reference'][4:6] == ['pag. 95', '']
