"""Problemi nei dati della issue #47: tabelle con «?», tabelle italiane delle abilità, link alle abilità,
HTML sbilanciato. I casi senza fonte certa sono in tests/fixtures/issue47_casi_aperti.json: il test fallisce
se ne compaiono altri. Per correggere: python scripts/fix_issue47.py
"""
import json
import pathlib
import re
import sys
from collections import Counter

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import fix_issue47 as fx  # noqa: E402
import html_balance as hb  # noqa: E402

FILES = [rel for rel, _, _ in fx.content_files()]
OPEN = json.loads((ROOT / 'tests' / 'fixtures' / 'issue47_casi_aperti.json').read_text(encoding='utf-8'))
FIX = 'python scripts/fix_issue47.py'


def fields(rel):
    for entry in json.loads((ROOT / rel).read_text(encoding='utf-8')):
        for field, value in fx.iter_fields(entry):
            yield entry.get('slug'), field, value


# ── Dati ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('rel', FILES)
def test_html_is_balanced(rel):
    bad = [(slug, field, hb.issues(v)[:3]) for slug, field, v in fields(rel) if '<' in v and hb.issues(v)]
    assert not bad, f'{len(bad)} campi con HTML sbilanciato, per esempio {bad[:3]}: {FIX}'


@pytest.mark.parametrize('rel', FILES)
def test_no_question_mark_cells_except_known(rel):
    """Celle con «?» al posto di un carattere perso: solo quelle senza fonte certa, elencate."""
    extra = []
    for slug, field, v in fields(rel):
        if '<table' not in v:
            continue
        q, _ = fx.table_report(v)
        left = Counter(q) - open_cells(rel, slug, field)
        if left:
            extra.append((slug, field, sorted(left.elements())[:4]))
    assert not extra, f'celle con «?» non elencate come casi aperti: {extra[:5]}: {FIX}'


def open_cells(rel, slug, field):
    """Celle «?» ammesse; come per le righe, la traduzione automatica eredita i casi aperti della voce inglese."""
    known = OPEN['celle_?']
    n = Counter(known.get(f'{rel}|{slug}|{field}', []))
    if '/it-machine/' in rel:
        n |= Counter(known.get(f"data/{rel.rsplit('/', 1)[1]}|{slug}|{field}", []))
    return n


def open_rows(rel, slug, field):
    """Righe irregolari ammesse. La traduzione automatica (it-machine) eredita i casi aperti della voce inglese:
    traduce la stessa tabella, quindi ha le stesse righe senza fonte certa."""
    known = OPEN['righe_irregolari']
    n = known.get(f'{rel}|{slug}|{field}', 0)
    if '/it-machine/' in rel:
        n = max(n, known.get(f"data/{rel.rsplit('/', 1)[1]}|{slug}|{field}", 0))
    return n


@pytest.mark.parametrize('rel', FILES)
def test_no_irregular_table_rows_except_known(rel):
    """Righe più corte o più lunghe delle altre della tabella: solo quelle senza fonte certa, elencate."""
    extra = []
    for slug, field, v in fields(rel):
        if '<table' not in v:
            continue
        _, ragged = fx.table_report(v)
        if len(ragged) > open_rows(rel, slug, field):
            extra.append((slug, field, ragged[:2]))
    assert not extra, f'righe di tabella irregolari non elencate: {extra[:5]}: {FIX}'


@pytest.mark.parametrize('rel', FILES)
def test_skill_links_point_to_app_entries(rel):
    """Niente link alle pagine /skills/ di dndtools.net: o voce dell'app (#/abilita/<slug>) o testo."""
    skills = {e['slug'] for e in json.loads((ROOT / 'data' / 'skills.json').read_text(encoding='utf-8'))}
    bad = []
    for slug, field, v in fields(rel):
        if '<a' not in v:
            continue
        for m in fx.A_RE.finditer(v):
            href = fx.href_of(m.group(1)) or ''
            if fx.SKILL_HREF_RE.match(href):
                bad.append((slug, field, href))
            elif href.startswith('#/abilita/'):
                target = href.split('/')[-1]
                if target not in skills or 'data-ref-cat="skills"' not in m.group(1) \
                        or f'data-ref-slug="{target}"' not in m.group(1):
                    bad.append((slug, field, m.group()[:120]))
    assert not bad, f'{len(bad)} link alle abilità sbagliati, per esempio {bad[:3]}: {FIX}'


def test_italian_skill_tables_except_known():
    """Overlay italiano delle abilità: se il testo inglese ha tabelle, anche l'italiano (salvo casi aperti)."""
    en = {e['slug']: e for e in json.loads((ROOT / 'data' / 'skills.json').read_text(encoding='utf-8'))}
    rel = 'data/i18n/it/skills.json'
    bad = []
    for entry in json.loads((ROOT / rel).read_text(encoding='utf-8')):
        value, en_value = entry.get('check'), en.get(entry['slug'], {}).get('check')
        if not isinstance(value, str) or not isinstance(en_value, str):
            continue
        report = fx.it_skill_table_report(value, hb.balance(en_value))
        if report and (report[1] < report[0] or report[2] or report[3]):
            if f'{rel}|{entry["slug"]}|check' not in OPEN['tabelle_it_abilita']:
                bad.append((entry['slug'], report))
    assert not bad, f'tabelle italiane delle abilità ancora lette male: {bad}: {FIX}'


def test_fix_script_has_nothing_left_to_do():
    """Lo script è idempotente e i dati sono già corretti: un nuovo giro non cambia niente."""
    _, _, changed = fx.process(ROOT, write=False)
    assert changed == [], f'{FIX} cambierebbe ancora {changed}'


# ── Bilanciamento HTML ──────────────────────────────────────────────────────

@pytest.mark.parametrize('bad, good', [
    # chiusure di troppo (razze, mostri)
    ('<ul><li>a</li></ul>\n    </div>\n\n    </div>', '<ul><li>a</li></ul>\n    \n\n    '),
    ('<em>1992 TSR</em></td>  </tr>', '<em>1992 TSR</em>  '),
    # tag mai chiusi (classi): chiusi dove li chiude il browser
    ('<p>testo\n<h4>Requisiti</h4>', '<p>testo</p>\n<h4>Requisiti</h4>'),
    ('<div class="x"><p>a</p>', '<div class="x"><p>a</p></div>'),
    ('<ul><li>a<li>b</ul>', '<ul><li>a</li><li>b</li></ul>'),
    ('<p>a<table><tr><td>1</td></tr></table></p>', '<p>a</p><table><tr><td>1</td></tr></table>'),
    # tag senza ">": il tag seguente non sparisce più
    ('<p>a</p\n<h4>Requisiti</h4>', '<p>a</p>\n<h4>Requisiti</h4>'),
    ('<table><tr><td>1</td></tr>\n\t</ta\n<h4>Azione</h4>', '<table><tr><td>1</td></tr>\n\t</table>\n<h4>Azione</h4>'),
    # celle fuori da una tabella (avanzi di complete-reference.com)
    ('<p>a</p>  </td> </tr><tr><td>  <p>b</p>', '<p>a</p>     <p>b</p>'),
    # tabella delle classi senza </table> prima del </div> del blocco
    ('<table><tr><td>1</td></tr>\n    </div>\n<h3>Class skills</h3>',
     '<table><tr><td>1</td></tr></table>\n    \n<h3>Class skills</h3>'),
    # commenti di Word: ignorati
    ('<p><!--[if gte vml 1]><v:shape> <![endif]-->a</p>', '<p><!--[if gte vml 1]><v:shape> <![endif]-->a</p>'),
])
def test_balance(bad, good):
    assert hb.balance(bad) == good
    assert hb.balance(good) == good, 'idempotente'
    assert hb.issues(good) == []


# ── Link alle abilità ───────────────────────────────────────────────────────

def test_skill_links_become_app_links_or_text():
    ev = []
    out = fx.fix_skill_links('<a href="/skills/climb/">Climb</a>, <a href=/skills/boh/>Boh</a>, '
                             '<a href="/spells/x/">x</a>', {'climb'}, ev)
    assert out == ('<a class="spell-ref" href="#/abilita/climb" data-ref-cat="skills" data-ref-slug="climb">'
                   'Climb</a>, Boh, <a href="/spells/x/">x</a>')
    assert fx.fix_skill_links(out, {'climb'}, []) == out


def test_skill_route_matches_app():
    """La sezione delle abilità nel routing di app.js (#36) è «abilita»."""
    app = (ROOT / 'frontend' / 'app.js').read_text(encoding='utf-8')
    assert re.search(r"skills:\s*'abilita'", app)
    assert fx.SKILL_ROUTE == 'abilita'


# ── «?» e righe dalle fonti ─────────────────────────────────────────────────

def _srd(tmp_path, html):
    (tmp_path / 'sources' / 'srd').mkdir(parents=True)
    (tmp_path / 'sources' / 'srd' / 'classi.html').write_text(html, encoding='utf-8')
    return fx.Sources(tmp_path)


def _table(rows):
    return '<table>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</table>'


def test_question_marks_filled_only_from_the_same_table(tmp_path):
    a = [['1st', '+1', '+2', 'Rage', '—'], ['2nd', '+2', '+3', 'Uncanny dodge', '–1'], ['3rd', '+3', '+3', 'Trap sense', '—']]
    b = [['1st', '+0', '+2', 'Other', '·'], ['2nd', '+2', '+3', 'Uncanny dodge', '–9']]  # altra classe
    src = _srd(tmp_path, _table(b) + _table(a))
    data = _table([['1st', '+1', '+2', 'Rage', '?'], ['2nd', '+2', '+3', 'Uncanny dodge', '?1'],
                   ['3rd', '+3', '+3', 'Trap sense', '?']])
    ev, opened = [], []
    out = fx.fix_tables_from_sources(data, None, src, ev, opened)
    assert out == _table(a)
    assert not opened
    assert fx.fix_tables_from_sources(out, None, src, [], []) == out


def test_question_marks_without_source_stay_and_are_listed(tmp_path):
    src = _srd(tmp_path, _table([['1st', '+1', '+2', 'Rage', '—'], ['2nd', '+2', '+3', 'Dodge', '—']]))
    data = _table([['1st', '+1', '+2', 'Rage', '?'], ['2nd', '+2', '+3', 'Dodge', '—'], ['3rd', '+3', '+3', 'Sense', '?']])
    opened = []
    out = fx.fix_tables_from_sources(data, None, src, [], opened)
    assert out == data, 'una tabella con meno di tre righe uguali non è la stessa tabella'
    assert [o['cella'] for o in opened] == ['?', '?']


def test_truncated_row_completed_from_source(tmp_path):
    full = [['1st', '+1', '3', '2'], ['2nd', '+2', '4', '3'], ['3rd', '+3', '5', '4'], ['20th', '+20', '10', '8']]
    src = _srd(tmp_path, _table(full))
    data = _table(full[:3] + [['20th', '+20', '10']])
    out = fx.fix_tables_from_sources(data, None, src, [], [])
    assert fx.parse_tables(out)[0]['rows'][-1]['cells'][-1]['text'] == '8'
    assert fx.fix_tables_from_sources(out, None, src, [], []) == out


# ── Tabelle italiane delle abilità ──────────────────────────────────────────

def test_italian_table_rebuilt_only_with_same_letters(tmp_path):
    (tmp_path / 'data' / 'ocr' / 'PH').mkdir(parents=True)
    (tmp_path / 'data' / 'ocr' / 'PH' / 'p070.md').write_text(
        '<table><tr><th>Azione</th><th>CD</th></tr><tr><td>Salto corto</td><td>10</td></tr>'
        '<tr><td>Salto lungo</td><td>15</td></tr></table>', encoding='utf-8')
    en = '<table><tr><td>x</td></tr></table>'
    # il PDF ha mescolato le colonne: stesse lettere e cifre, ordine diverso
    it = '<p>Come segue:<br><b>AzioneCD</b> Salto corto Salto lungo 10 15.<br>Altro testo.</p>'
    ev = []
    out = fx.fix_it_skill_tables(it, en, tmp_path, ev, [])
    assert out == ('<p>Come segue:</p>\n<table>\n  <tr><th>Azione</th><th>CD</th></tr>\n'
                   '  <tr><td>Salto corto</td><td>10</td></tr>\n  <tr><td>Salto lungo</td><td>15</td></tr>\n'
                   '</table>\n<p>Altro testo.</p>')
    assert fx.fix_it_skill_tables(out, en, tmp_path, [], []) == out
    # una cifra diversa (20 invece di 15): niente sostituzione
    other = it.replace('15', '20')
    assert fx.fix_it_skill_tables(other, en, tmp_path, [], []) == other
