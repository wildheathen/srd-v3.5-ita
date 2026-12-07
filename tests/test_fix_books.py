"""Regole di scripts/fix_books.py su dati di prova: il libro cambia solo con una prova nel testo."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import fix_books as fb  # noqa: E402
import provenance as prov  # noqa: E402

TEXT = ('You create a wall of shimmering force that blocks every missile and weapon aimed at you or at the allies '
        'standing next to you until the start of your next turn.')
# lo stesso incantesimo riscritto nella ristampa: somiglia, ma meno
REVISED = ('You create a wall of shimmering force that blocks every missile and weapon aimed at you or at the allies '
           'standing near you, and it lasts for one round per caster level instead.')
# riscritto del tutto (Spell Compendium per molti incantesimi di Oriental Adventures)
REWRITTEN = ('You create a wall of shimmering force. It blocks every missile aimed at your allies for one round per '
             'level, and attacks against them take a penalty.')
OTHER = ('The target grows a pair of feathered wings and can fly with good maneuverability for one minute per level '
         'unless it is wearing heavy armor or carrying a heavy load.')
SOURCES = {'SpC': {'name_en': 'Spell Compendium', 'name_it': 'Compendio degli Incantesimi'},
           'CAd': {'name_en': 'Complete Adventurer', 'name_it': 'Perfetto Avventuriero'},
           'MH': {'name_en': 'Miniatures Handbook', 'name_it': 'Manuale delle Miniature'},
           'PlH': {'name_en': 'Planar Handbook', 'name_it': 'Manuale dei Piani'},
           'OA': {'name_en': 'Oriental Adventures', 'name_it': 'Avventure Orientali'},
           'BE': {'name_en': 'Book of Exalted Deeds', 'name_it': 'Libro delle Imprese Eroiche'},
           'PH': {'name_en': "Player's Handbook", 'name_it': 'Manuale del Giocatore 3.5'},
           'SRD': {'name_en': 'System Reference Document v3.5', 'name_it': 'System Reference Document v3.5'},
           'RW': {'name_en': 'Races of the Wild', 'name_it': 'Razze Selvagge'}}
CATALOG = prov.BookCatalog(SOURCES, {"Player's Handbook v.3.5": 'PH'})


def page(number, text, *heads):
    return number, {fb.letters(h) for h in heads}, prov.grams(text)


def spell(**k):
    return {'name': 'Wall of Glass', 'slug': 'w', 'desc_html': f'<p>{TEXT}</p>', 'source': 'CAd', 'book_id': 'SpC',
            'manual_name': 'Spell Compendium', 'reference': 'p. 7', 'page_printed_en': 7, **k}


def run(entries, full, overlay=()):
    return fb.fix_spells(entries, list(overlay), full, SOURCES, CATALOG)


FULL = {'CAd': [page(141, OTHER), page(142, TEXT, 'WALL OF GLASS')], 'SpC': [page(6, OTHER), page(7, OTHER)]}


def test_text_found_in_the_source_book_moves_book_and_page():
    e = spell()
    assert run([e], FULL)
    assert (e['book_id'], e['page_printed_en']) == ('CAd', 142)
    assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 7'), 'la citazione non si tocca'
    assert not run([e], FULL), 'il secondo giro non cambia niente'


def test_without_the_title_there_is_no_page():
    e = spell()
    run([e], {**FULL, 'CAd': [page(141, OTHER), page(142, TEXT)]})
    assert e['book_id'] == 'CAd' and 'page_printed_en' not in e


def test_same_text_in_both_books_changes_nothing():
    e = spell()
    assert not run([e], {**FULL, 'SpC': [page(6, OTHER), page(7, TEXT)]})
    assert (e['book_id'], e['page_printed_en']) == ('SpC', 7)


def test_source_book_never_read_or_without_the_text_changes_nothing():
    for full in ({'SpC': FULL['SpC']}, {**FULL, 'CAd': [page(141, OTHER), page(142, OTHER, 'WALL OF GLASS')]}):
        e = spell()
        assert not run([e], full) and e['book_id'] == 'SpC'


def test_reprint_page_moves_the_book_only_with_the_text():
    full = {'SpC': [page(6, OTHER), page(7, TEXT, 'WALL OF GLASS')]}
    e = spell(source='PlH', book_id='PlH', manual_name='Planar Handbook')
    it = {'slug': 'w', 'manual_name': 'Planar Handbook'}
    assert run([e], full, [it])
    assert (e['book_id'], e['manual_name'], it['manual_name']) == ('SpC', 'Spell Compendium', 'Spell Compendium')
    e = spell(source='PlH', book_id='PlH', manual_name='Planar Handbook', reference='p. 8', page_printed_en=8)
    assert not run([e], full)


# ── Punto 4: vince il libro a cui il testo somiglia di più ───────────────

MH_AND_SPC = {'MH': [page(33, OTHER), page(34, TEXT, 'Wall of Glass')],
              'SpC': [page(30, OTHER), page(31, REVISED, 'WALL OF GLASS')]}


def test_the_most_similar_book_wins_over_the_book_at_the_cited_page():
    """Blast of Flame: testo identico nel Miniatures Handbook (p. 34), riscritto nello Spell Compendium (p. 31)."""
    e = spell(source='CAr', book_id='MH', manual_name='Miniatures Handbook', reference='p. 31', page_printed_en=31)
    run([e], MH_AND_SPC)
    assert (e['book_id'], e['page_printed_en']) == ('MH', 34), 'il testo è quello del Miniatures Handbook'
    assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 31'), 'p. 31 è dello Spell Compendium'
    # i dati di oggi: book_id già spostato sullo Spell Compendium
    e = spell(source='CAr', book_id='SpC', manual_name='Spell Compendium', reference='p. 31', page_printed_en=31)
    run([e], MH_AND_SPC)
    assert (e['book_id'], e['page_printed_en'], e['manual_name']) == ('MH', 34, 'Spell Compendium')


def test_title_of_the_spell_without_its_text_is_another_entry():
    """Improved Enlarge ha il testo di Enlarge Person: il libro non si sposta dove il titolo non c'è."""
    full = {'SS': [page(67, OTHER, 'Wall of Glass')], 'PH': [page(200, TEXT)]}
    e = spell(source='SS', book_id='SS', manual_name='Savage Species', reference='', page_printed_en=None)
    assert not run([e], full) and e['book_id'] == 'SS'


# ── Punto 5: la pagina è sempre di book_id ───────────────────────────────

def test_page_of_another_book_is_replaced_by_the_page_of_book_id():
    """Fireburst, Greater: book_id MH con p. 94, che è la pagina dello Spell Compendium."""
    full = {'MH': [page(35, OTHER), page(36, TEXT, 'Wall of Glass')],
            'SpC': [page(93, OTHER), page(94, REVISED, 'WALL OF GLASS')]}
    e = spell(source='CAr', book_id='MH', manual_name='Miniatures Handbook', reference='p. 94', page_printed_en=94)
    run([e], full)
    assert (e['book_id'], e['page_printed_en']) == ('MH', 36)
    assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 94')


def test_page_beyond_the_last_page_of_book_id_is_dropped():
    """Winged Mount: Book of Exalted Deeds p. 240, ma il libro ha meno pagine. Senza il testo la pagina non si trova."""
    full = {'BE': [page(197, OTHER), page(198, OTHER)]}
    e = spell(source='BE', book_id='BE', manual_name='Book of Exalted Deeds', reference='', page_printed_en=240)
    run([e], full)
    assert e['book_id'] == 'BE' and 'page_printed_en' not in e


def test_new_book_without_page_numbers_drops_the_old_page():
    """Bolt of Glory: testo del Complete Divine (pagine lette senza numero stampato), pagina del Draconomicon."""
    full = {'CD': [page(None, OTHER), page(None, TEXT, 'WALL OF GLASS')], 'Dr': [page(35, OTHER)]}
    e = spell(source='Dr', book_id='Dr', manual_name='Draconomicon', reference='', page_printed_en=35)
    run([e], full)
    assert e['book_id'] == 'CD' and 'page_printed_en' not in e


def test_title_on_two_pages_the_entry_starts_where_its_text_starts():
    """Abrasive (Unearthed Arcana): il titolo sta anche nella tabella della pagina prima."""
    feat_text = TEXT + ' ' + OTHER
    pages = [page(86, OTHER, 'Abrasive'), page(87, feat_text, 'ABRASIVE')]
    e = {'name': 'Abrasive', 'desc_html': feat_text}
    assert fb.best_match(fb.entry_grams(e), 'Abrasive', pages, fb.opening(e))[1] == 87
    # la voce comincia in fondo alla pagina 86 e continua sulla 87: vale 86
    pages = [page(86, OTHER + ' ' + TEXT, 'Abrasive'), page(87, OTHER + ' ' + feat_text)]
    assert fb.best_match(fb.entry_grams(e), 'Abrasive', pages, fb.opening(e))[1] == 86


def test_feat_page_and_its_citation_move_to_the_page_of_the_text():
    """Improved Bull Rush: p. 82 era della 3.0; nel Player's Handbook 3.5 letto il talento è a p. 95."""
    full = {'PH': [page(82, OTHER), page(95, TEXT, 'Improved Bull Rush')]}
    e = {'name': 'Improved Bull Rush', 'slug': 'ibr', 'desc_html': TEXT, 'book_id': 'PH', 'page_printed_en': 82,
         'source_book': "Player's Handbook v.3.5", 'source_page': '82', 'reference': 'p. 82'}
    assert fb.fix_pages([e], 'feats', full, CATALOG)
    assert (e['page_printed_en'], e['source_page'], e['reference']) == (95, '95', 'p. 95')
    assert not fb.fix_pages([e], 'feats', full, CATALOG)


def test_feat_page_with_its_title_is_kept():
    """Bariaur: il titolo sta sulla pagina dichiarata, il testo soprattutto dopo. Nessuna prova contro."""
    full = {'PH': [page(82, OTHER, 'Improved Bull Rush'), page(95, TEXT, 'Improved Bull Rush')]}
    e = {'name': 'Improved Bull Rush', 'slug': 'ibr', 'desc_html': TEXT, 'book_id': 'PH', 'page_printed_en': 82}
    assert not fb.fix_pages([e], 'feats', full, CATALOG)


def test_srd_skill_cited_in_a_book_without_it_goes_to_the_srd():
    """Use Psionic Device: book_id PH, ma nel Player's Handbook letto non ci sono né il titolo né il testo."""
    e = {'name': 'Use Psionic Device', 'slug': 'upd', 'check': f'<p>{TEXT}</p>', 'text_origin': 'official_en',
         'source': 'PH', 'book_id': 'PH', 'page_printed_en': 38, 'source_book': "Player's Handbook v.3.5",
         'source_page': '38'}
    it = {'slug': 'upd', 'source_book': 'Manuale del Giocatore 3.5'}
    ph = [page(38, OTHER), page(39, OTHER)]
    assert fb.fix([e], [it], 'skills', {38: (set(), prov.grams(OTHER))}, SOURCES, ph)
    assert (e['book_id'], e['source'], e['source_book']) == ('SRD', 'SRD', 'System Reference Document v3.5')
    assert not {'page_printed_en', 'source_page'} & set(e)
    assert it['source_book'] == 'System Reference Document v3.5'
    # se il titolo c'è, il libro resta
    e.update(book_id='PH', source_book="Player's Handbook v.3.5")
    assert not fb.fix([e], [it], 'skills', {}, SOURCES, [page(38, OTHER, 'Use Psionic Device')])


# ── Punto 6: manual_name e reference sono una coppia coerente ────────────

def test_citation_with_the_page_of_a_reprint_names_the_reprint():
    """Animate Water: "Oriental Adventures p. 13" ma p. 13 è dello Spell Compendium (testo riscritto)."""
    full = {'CAr': [page(96, TEXT, 'ANIMATE WATER')], 'SpC': [page(13, REVISED, 'ANIMATE WATER')]}
    base = dict(spell(name='Animate Water', source='CAr', book_id='CAr', manual_name='Oriental Adventures',
                      reference='p. 13', page_printed_en=96))
    untranslated, translated = {'slug': 'w', 'manual_name': 'Oriental Adventures', 'unverified_fields': ['manual_name', 'school']}, \
        {'slug': 'w', 'manual_name': 'Perfetto Arcanista', 'reference': 'pag. 98'}
    for it in (untranslated, translated):
        e = dict(base)
        run([e], full, [it])
        assert (e['manual_name'], e['reference']) == ('Spell Compendium', 'p. 13')
        assert (e['book_id'], e['page_printed_en']) == ('CAr', 96), 'il testo resta del Complete Arcane'
    assert untranslated['manual_name'] == 'Spell Compendium' and untranslated['unverified_fields'] == ['school']
    assert translated == {'slug': 'w', 'manual_name': 'Perfetto Arcanista', 'reference': 'pag. 98'}, \
        'la citazione italiana è di un altro libro: non si tocca'


def test_page_of_the_reprint_does_not_stay_on_an_unread_book():
    """Animate Fire: book_id Oriental Adventures (non letto) con la p. 12 dello Spell Compendium."""
    full = {'SpC': [page(12, REWRITTEN, 'WALL OF GLASS')]}
    e = spell(source='OA', book_id='OA', manual_name='Oriental Adventures', reference='p. 12', page_printed_en=12)
    run([e], full)
    assert (e['manual_name'], e['reference'], e['book_id']) == ('Spell Compendium', 'p. 12', 'OA')
    assert 'page_printed_en' not in e


def test_citation_of_a_read_book_gets_the_page_of_the_title():
    """Align Fang: Spell Compendium p. 8, ma nel libro letto il titolo è a p. 9."""
    full = {'SpC': [page(8, OTHER), page(9, TEXT, 'WALL OF GLASS')]}
    e = spell(reference='p. 8', page_printed_en=8)
    run([e], full)
    assert (e['manual_name'], e['reference'], e['book_id'], e['page_printed_en']) == ('Spell Compendium', 'p. 9', 'SpC', 9)


# ── Punto 3: fix() sull'overlay ──────────────────────────────────────────

def srd_feat(**k):
    return {'name': 'Bold', 'slug': 'b', 'desc_html': TEXT, 'text_origin': 'official_en', 'source': 'SRD',
            'book_id': 'ECS', 'source_book': 'Eberron Campaign Setting', 'source_page': '33', 'reference': 'p. 33', **k}


def test_fix_removes_only_the_corrected_fields_from_unverified():
    it = {'slug': 'b', 'name': 'Audace', 'source_book': 'Ambientazione Eberron', 'reference': 'pag. 30',
          'book_id_it': 'PH', 'page_printed_it': 24, 'unverified_fields': ['name', 'source_book', 'reference']}
    fb.fix([srd_feat()], [it], 'feats', {24: (set(), prov.grams(TEXT))}, SOURCES)
    assert it['unverified_fields'] == ['name'], 'il nome non è stato verificato'
    assert (it['source_book'], it['reference']) == ('Manuale del Giocatore 3.5', 'pag. 24')


def test_fix_without_italian_page_does_not_crash():
    """Lo schema permette book_id_it senza page_printed_it."""
    it = {'slug': 'b', 'source_book': 'Ambientazione Eberron', 'reference': 'pag. 30', 'book_id_it': 'PH'}
    e = srd_feat()
    fb.fix([e], [it], 'feats', {24: (set(), prov.grams(TEXT))}, SOURCES)
    assert e['book_id'] == 'PH' and 'reference' not in it


# ── Punto 7: casi limite ─────────────────────────────────────────────────

def test_best_match_on_a_book_of_one_page():
    assert fb.best_match(prov.grams(TEXT), 'Wall of Glass', [page(5, TEXT, 'Wall of Glass')])[:2] == (1.0, 5)


def test_titles_in_title_case_are_read(tmp_path):
    """Player's Handbook e Miniatures Handbook stampano i titoli in Title Case, con il tipo tra parentesi."""
    d = tmp_path / 'data/text-en/PH'
    d.mkdir(parents=True)
    lines = ['231', 'Fire Storm', 'Evocation [Fire]', 'Level: Clr 8, Drd 7, Fire 7', TEXT,
             'Improved Bull Rush [General]', 'Knowledge (Int; Trained Only)', 'Protection from Evil']
    (d / 'p231.json').write_text(json.dumps({'page_printed': 231, 'text_raw': '\n'.join(lines)}), encoding='utf-8')
    (pages,) = [fb.read_all(tmp_path, 'PH')]
    for name in ('Fire Storm', 'Improved Bull Rush', 'Knowledge', 'Protection from Evil'):
        assert fb.title_pages(name, pages) == [231], name
    assert fb.title_pages('Status, Greater', [page(100, OTHER, 'Greater Status')]) == [100], 'nome a rovescio'


@pytest.mark.parametrize('source,book,code', [('SC', 'Spell Compendium', 'SpC'), ('Ci', 'Complete Scoundrel', 'CS'),
                                              ('ShS', 'Savage Species', 'SS'), ('RotW', 'Races of the Wild', 'RW')])
def test_wrong_source_code_is_fixed_only_for_that_book(source, book, code):
    a = {'slug': 'a', 'source': source, 'source_book': book}
    b = {'slug': 'b', 'source': source, 'source_book': 'Sunless Citadel, The'}
    fb.fix_source([a, b])
    assert (a['source'], b['source']) == (code, source)


def test_pagina_del_blocco_di_definizione_non_si_toglie():
    """Il libro letto con OCR non ha il numero stampato nei file pagina (lo ha nel piè di pagina): la pagina trovata da
    build_pagine_incantesimi.py (page_pdf_en) non si toglie perché un altro libro ha il titolo allo stesso numero."""
    full = {'CD': [(None, {'SACREDHAVEN'}, set())], 'SpC': [(178, {'SACREDHAVEN'}, set())]}
    e = {'name': 'Sacred Haven', 'book_id': 'CD', 'page_printed_en': 178}
    assert fb.wrong_page(e, full)
    assert not fb.wrong_page(e | {'page_pdf_en': 177}, full)
