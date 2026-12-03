"""Regole di scripts/fix_books.py su dati di prova: il libro cambia solo con una prova nel testo."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import fix_books as fb  # noqa: E402
import provenance as prov  # noqa: E402

TEXT = ('You create a wall of shimmering force that blocks every missile and weapon aimed at you or at the allies '
        'standing next to you until the start of your next turn.')
OTHER = ('The target grows a pair of feathered wings and can fly with good maneuverability for one minute per level '
         'unless it is wearing heavy armor or carrying a heavy load.')


def page(number, text, *heads):
    return number, {fb.letters(h) for h in heads}, prov.grams(text)


def spell(**k):
    return {'name': 'Wall of Glass', 'slug': 'w', 'desc_html': f'<p>{TEXT}</p>', 'source': 'CAd', 'book_id': 'SpC',
            'manual_name': 'Spell Compendium', 'reference': 'p. 7', 'page_printed_en': 7, **k}


FULL = {'CAd': [page(141, OTHER), page(142, TEXT, 'WALL OF GLASS')], 'SpC': [page(6, OTHER), page(7, OTHER)]}


def test_text_found_in_the_source_book_moves_book_and_page():
    e = spell()
    assert fb.fix_text_source([e], FULL)
    assert (e['book_id'], e['page_printed_en']) == ('CAd', 142)
    assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 7'), 'la citazione non si tocca'
    assert not fb.fix_text_source([e], FULL), 'il secondo giro non cambia niente'


def test_without_the_title_there_is_no_page():
    e = spell()
    fb.fix_text_source([e], {**FULL, 'CAd': [page(141, OTHER), page(142, TEXT)]})
    assert e['book_id'] == 'CAd' and 'page_printed_en' not in e


def test_same_text_in_both_books_changes_nothing():
    e = spell()
    assert not fb.fix_text_source([e], {**FULL, 'SpC': [page(6, OTHER), page(7, TEXT)]})
    assert (e['book_id'], e['page_printed_en']) == ('SpC', 7)


def test_source_book_never_read_or_without_the_text_changes_nothing():
    for full in ({'SpC': FULL['SpC']}, {**FULL, 'CAd': [page(141, OTHER), page(142, OTHER, 'WALL OF GLASS')]}):
        e = spell()
        assert not fb.fix_text_source([e], full) and e['book_id'] == 'SpC'


def test_reprint_page_moves_the_book_only_with_the_text():
    books = {'PH': {}, 'SpC': {7: (set(), prov.grams(TEXT))}}
    e = spell(source='PlH', book_id='PlH', manual_name='Planar Handbook')
    it = {'slug': 'w', 'manual_name': 'Planar Handbook'}
    assert fb.fix_reprints([e], [it], books)
    assert (e['book_id'], e['manual_name'], it['manual_name']) == ('SpC', 'Spell Compendium', 'Spell Compendium')
    e = spell(book_id='PlH', manual_name='Planar Handbook', page_printed_en=8)
    assert not fb.fix_reprints([e], [], books)


def test_wrong_source_code_is_fixed_only_for_that_book():
    a, b = spell(source='SC'), spell(source='SC', manual_name='Sunless Citadel, The')
    fb.fix_source([a, b])
    assert (a['source'], b['source']) == ('SpC', 'SC')
