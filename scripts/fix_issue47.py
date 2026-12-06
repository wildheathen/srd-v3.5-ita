#!/usr/bin/env python3
"""Problemi nei dati della issue #47: censimento e correzione ripetibile.

Guarda tutti i campi testo di data/<categoria>.json e degli overlay data/i18n/<lingua>/<categoria>.json
(spells, feats, skills, classes, races, equipment, monsters, rules) e conta quattro problemi:

1. celle di tabella con «?» al posto di un carattere perso (trattino, segno meno, apostrofo: dndtools.net
   ha sostituito con «?» i caratteri non ASCII) e righe di tabella più corte delle altre;
2. tabelle italiane delle abilità lette male dal PDF (overlay data/i18n/it/skills.json, campo `check`);
3. link alle abilità (href="/skills/<slug>/", pagine di dndtools.net che nell'app non esistono);
4. HTML non bilanciato (vedi scripts/html_balance.py).

Corregge solo dove una fonte conferma il valore:

- «?» e celle mancanti: una riga di una tabella della fonte che coincide con la riga dei dati in tutte le
  altre celle. Fonti: l'SRD inglese (sources/srd/**.html) e il testo letto dei manuali inglesi
  (data/text-en/<libro>/pNNN.md, tabelle HTML), solo il manuale della voce (`book_id`). Se le righe che
  coincidono danno valori diversi, o nessuna riga coincide, la cella resta com'è ed è un caso aperto;
- tabelle italiane delle abilità: il testo del campo viene dall'SRD italiano (sources/pdf-ita), che ha
  perso la forma della tabella; la forma viene dalla tabella del Manuale del Giocatore italiano letto
  (data/ocr/PH/pNNN.md). Si sostituisce un tratto del campo solo se contiene esattamente le stesse lettere
  e cifre della tabella del manuale (stesso multiinsieme di caratteri alfanumerici): la tabella rimette in
  ordine il testo dell'SRD, senza aggiungere né togliere niente;
- link alle abilità: diventano il link interno dell'app (#/abilita/<slug>, routing della #36, gestito
  dal clic dei rimandi della #40) se l'abilità esiste in data/skills.json, altrimenti testo semplice;
- HTML: le chiusure che il browser fa da solo diventano esplicite (scripts/html_balance.py).

I casi senza fonte certa finiscono in tests/fixtures/issue47_casi_aperti.json (con --write-open) e nel
rapporto: il test tests/test_issue47_dati.py fallisce se ne compaiono di nuovi.

Uso:
    python scripts/fix_issue47.py --check                 # conta, non scrive; esce con 1 se c'è da correggere
    python scripts/fix_issue47.py                         # corregge e scrive (idempotente)
    python scripts/fix_issue47.py --check --report docs/issue-47-censimento.md --write-open
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

from html_balance import balance  # noqa: E402

CATEGORIES = ['spells', 'feats', 'skills', 'classes', 'races', 'equipment', 'monsters', 'rules']
OPEN_PATH = ROOT / 'tests' / 'fixtures' / 'issue47_casi_aperti.json'
SKILL_ROUTE = 'abilita'  # ROUTE_SECTIONS.skills in frontend/app.js


# ── File ────────────────────────────────────────────────────────────────────

def content_files(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """(percorso relativo, categoria, lingua) per i file di dati con voci."""
    out = []
    for cat in CATEGORIES:
        if (root / 'data' / f'{cat}.json').exists():
            out.append((f'data/{cat}.json', cat, 'en'))
    i18n = root / 'data' / 'i18n'
    if i18n.exists():
        for lang_dir in sorted(p for p in i18n.iterdir() if p.is_dir() and p.name != 'crowdin'):
            for cat in CATEGORIES:
                if (lang_dir / f'{cat}.json').exists():
                    out.append((f'data/i18n/{lang_dir.name}/{cat}.json', cat, lang_dir.name))
    return out


def load(root: Path, rel: str):
    return json.loads((root / rel).read_text(encoding='utf-8'))


def save(root: Path, rel: str, data) -> None:
    path = root / rel
    raw = path.read_text(encoding='utf-8')
    text = json.dumps(data, ensure_ascii=False, indent=2) + ('\n' if raw.endswith('\n') else '')
    if text != raw:
        path.write_text(text, encoding='utf-8', newline='')


def iter_fields(entry: dict, path: str = ''):
    """(nome campo, valore) per ogni stringa della voce, anche annidata (nome con i punti)."""
    if isinstance(entry, dict):
        for k, v in entry.items():
            yield from iter_fields(v, f'{path}.{k}' if path else k)
    elif isinstance(entry, list):
        for v in entry:
            yield from iter_fields(v, path)
    elif isinstance(entry, str):
        yield path, entry


def map_fields(entry, fn, path: str = ''):
    if isinstance(entry, dict):
        return {k: map_fields(v, fn, f'{path}.{k}' if path else k) for k, v in entry.items()}
    if isinstance(entry, list):
        return [map_fields(v, fn, path) for v in entry]
    if isinstance(entry, str):
        return fn(path, entry)
    return entry


# ── Tabelle ─────────────────────────────────────────────────────────────────

INNER_TABLE_RE = re.compile(r'<table\b[^>]*>(?:(?!<table\b).)*?</table>', re.S | re.I)
ROW_RE = re.compile(r'<tr\b[^>]*>(.*?)</tr>', re.S | re.I)
CELL_RE = re.compile(r'<(td|th)\b([^>]*)>(.*?)</\1>', re.S | re.I)
TAG_RE = re.compile(r'<[^>]+>')
SUP_RE = re.compile(r'<sup\b[^>]*>.*?</sup>', re.S | re.I)
SPAN_RE = re.compile(r'\b(colspan|rowspan)\s*=\s*["\']?(\d+)', re.I)


def cell_text(raw: str) -> str:
    t = htmllib.unescape(TAG_RE.sub(' ', SUP_RE.sub(' ', raw))).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def span(attrs: str, which: str) -> int:
    for m in SPAN_RE.finditer(attrs):
        if m.group(1).lower() == which:
            return max(1, int(m.group(2)))
    return 1


def parse_tables(s: str):
    """Tabelle più interne: [{start, end, rows: [{start, end, cells: [dict]}]}] con le posizioni in s."""
    out = []
    for t in INNER_TABLE_RE.finditer(s):
        rows = []
        for r in ROW_RE.finditer(s, t.start(), t.end()):
            cells = []
            for c in CELL_RE.finditer(s, r.start(1), r.end(1)):
                cells.append({'tag': c.group(1).lower(), 'attrs': c.group(2), 'raw': c.group(3),
                              'start': c.start(3), 'end': c.end(3), 'open_start': c.start(), 'open_end': c.start(3),
                              'text': cell_text(c.group(3)), 'colspan': span(c.group(2), 'colspan'),
                              'rowspan': span(c.group(2), 'rowspan')})
            rows.append({'start': r.start(), 'end': r.end(), 'cells': cells})
        out.append({'start': t.start(), 'end': t.end(), 'rows': rows})
    return out


def row_widths(rows) -> list[int]:
    """Larghezza di ogni riga contando colspan e le celle che scendono dalle righe sopra (rowspan)."""
    carry: list[list[int]] = []  # [colspan, righe ancora coperte]
    out = []
    for r in rows:
        w = sum(c for c, _ in carry) + sum(c['colspan'] for c in r['cells'])
        out.append(w)
        carry = [[c, n - 1] for c, n in carry if n > 1]
        carry += [[c['colspan'], c['rowspan'] - 1] for c in r['cells'] if c['rowspan'] > 1]
    return out


# ── Punto 1: «?» al posto di un carattere perso ─────────────────────────────

# «?» che non è un punto interrogativo: cella fatta solo di «?», «?» prima di una cifra (segno meno),
# dentro una parola, tra due spazi (lineetta), in testa a una parola.
LOST_Q_RE = re.compile(r'^\?+$|\?(?=\d)|(?<=\w)\?(?=\w)|(?:^|(?<=\s))\?(?=\s|$)|(?:^|(?<=[\s(]))\?(?=\w)')
# un «?» perso corrisponde nella fonte a un carattere non ASCII o a una punteggiatura che l'OCR scrive in
# ASCII, oppure alle legature fi/fl dei PDF
FILL_RE = r'(ffi|ffl|fi|fl|ff|[^\x00-\x7f]|[-\'"])'


PROSE_Q_RE = re.compile(r'(?<=[A-Za-z])\?(?=[a-z])|(?<=\s)\?(?=\d)')


def lost_q(text: str) -> int:
    return len(LOST_Q_RE.findall(text))


def norm_cell(text: str) -> str:
    t = re.sub(r'\s+', ' ', text.replace('*', '').replace('†', '')).strip().casefold()
    return re.sub(r' (?=[,.;:)])|(?<=\() ', '', t)


def q_pattern(text: str):
    """Regex che legge la cella della fonte al posto della cella con «?»: ogni «?» della cella è un gruppo
    (un carattere perso, o un «?» vero che resta tale)."""
    wildcard = r'(\?|' + FILL_RE[1:]
    return re.compile(''.join(wildcard if ch == '?' else re.escape(ch) for ch in norm_cell(text)) + r'\Z')


class Sources:
    """Tabelle delle fonti inglesi: SRD (sempre) e testo letto del manuale della voce.

    Una tabella della fonte vale come conferma solo se è la stessa tabella dei dati: almeno tre righe
    (o tutte, se sono meno di tre) coincidono. Così una riga generica («2nd, +1, +0, +0, +3, —») non viene
    presa dalla tabella di un'altra classe."""

    def __init__(self, root: Path = ROOT):
        self.root = root
        self._srd = None
        self._books: dict[str, list] = {}
        self._index: dict = {}

    @staticmethod
    def _tables_of(text: str, origin: str):
        out = []
        for t in parse_tables(text):
            rows = [([c['text'] for c in r['cells']], [c['colspan'] for c in r['cells']]) for r in t['rows'] if r['cells']]
            if rows:
                out.append((origin, rows))
        return out

    def srd(self):
        if self._srd is None:
            self._srd = []
            for p in sorted((self.root / 'sources' / 'srd').rglob('*.html')):
                rel = p.relative_to(self.root).as_posix()
                self._srd += self._tables_of(p.read_text(encoding='utf-8', errors='replace'), rel)
        return self._srd

    def book(self, book_id: str | None):
        if not book_id or not re.fullmatch(r'[A-Za-z0-9]+', book_id):
            return []
        if book_id not in self._books:
            tables = []
            folder = self.root / 'data' / 'text-en' / book_id
            if folder.is_dir():
                for p in sorted(folder.glob('p*.md')):
                    text = p.read_text(encoding='utf-8')
                    if '<table' in text:
                        tables += self._tables_of(text, p.relative_to(self.root).as_posix())
            self._books[book_id] = tables
        return self._books[book_id]

    def tables_for(self, book_id):
        return self.book(book_id) + self.srd()

    def _first_index(self, book_id):
        """Prima cella normalizzata -> [(tabella, riga)]."""
        if book_id not in self._index:
            idx = defaultdict(list)
            for ti, (_, rows) in enumerate(self.tables_for(book_id)):
                for ri, (texts, _) in enumerate(rows):
                    idx[norm_cell(texts[0])].append((ti, ri))
            self._index[book_id] = idx
        return self._index[book_id]

    def same_tables(self, book_id, rows: list[list[str]]) -> list[int]:
        """Tabelle della fonte che sono la stessa tabella dei dati."""
        tables = self.tables_for(book_id)
        idx = self._first_index(book_id)
        hits = defaultdict(set)
        for i, texts in enumerate(rows):
            if len(texts) < 2:
                continue
            first = texts[0]
            if lost_q(first):
                pat = q_pattern(first)
                cands = [c for k, v in idx.items() if pat.match(k) for c in v]
            else:
                cands = idx.get(norm_cell(first), [])
            for ti, ri in cands:
                src = tables[ti][1][ri][0]
                if len(src) != len(texts):
                    continue
                if any(lost_q(x) for x in texts):
                    ok = match_row(texts, src) is not None
                else:
                    ok = [norm_cell(x) for x in texts] == [norm_cell(x) for x in src]
                if ok:
                    hits[ti].add(i)
        need = min(3, sum(1 for r in rows if len(r) >= 2))
        return [ti for ti, h in hits.items() if need and len(h) >= need]

    def rows_in_same_tables(self, book_id, rows: list[list[str]]):
        """(origine, celle, colspan) delle righe delle tabelle della fonte uguali a quella dei dati."""
        tables = self.tables_for(book_id)
        return [(tables[ti][0], texts, spans) for ti in self.same_tables(book_id, rows)
                for texts, spans in tables[ti][1]]


def match_row(target: list[str], source: list[str], width: int | None = None):
    """Valori per i «?» della riga (lista di liste di gruppi) o None. Con `width`, la riga dei dati può
    essere più corta della fonte (righe troncate): la fonte deve avere `width` celle."""
    if width is None and len(source) != len(target):
        return None
    if width is not None and (len(source) != width or len(target) >= width):
        return None
    fills, solid = [], 0
    for i, t in enumerate(target):
        s = norm_cell(source[i])
        if lost_q(t):
            m = q_pattern(t).match(s)
            if not m:
                return None
            fills.append(list(m.groups()))
            rest = norm_cell(t).replace('?', '')
            if len(rest) >= 12:
                solid += 2
            elif re.search(r'\w', rest):
                solid += 1
        else:
            nt = norm_cell(t)
            if nt != s:
                return None
            fills.append([])
            if nt and not re.fullmatch(r'[-—–]', nt):
                solid += 2 if len(nt) >= 12 else 1
    # niente righe fatte quasi solo di «?»: servono due celle uguali, o una cella uguale lunga, o una cella
    # sola lunga (con i «?» dentro)
    if solid < 2 and not (len(target) == 1 and len(norm_cell(target[0])) >= 12):
        return None
    return fills


def fill_cell(raw: str, groups: list[str]) -> str:
    """Sostituisce in ordine i «?» del testo della cella (non dentro i tag) con i valori della fonte."""
    it = iter(groups)
    out = []
    for seg in re.split(r'(<[^>]+>)', raw):
        if seg.startswith('<') or '?' not in seg:
            out.append(seg)
            continue
        out.append(''.join(next(it, '?') if ch == '?' else ch for ch in seg))
    return ''.join(out)


def fix_tables_from_sources(s: str, book_id, sources: Sources, events: list, open_cases: list):
    """Punto 1: «?», righe troncate, intestazioni più larghe dei dati, con la conferma della fonte."""
    if '<table' not in s:
        return s
    edits = []
    for t in parse_tables(s):
        rows = [r for r in t['rows'] if r['cells']]
        if not rows:
            continue
        widths = row_widths(rows)
        data_width = Counter(widths).most_common(1)[0][0]
        all_texts = [[c['text'] for c in r['cells']] for r in rows]
        if not any(any(lost_q(x) for x in tx) or w < data_width for tx, w in zip(all_texts, widths)):
            continue
        src_rows = sources.rows_in_same_tables(book_id, all_texts)
        for r, w in zip(rows, widths):
            texts = [c['text'] for c in r['cells']]
            has_q = any(lost_q(x) for x in texts)
            short = w < data_width and all(c['rowspan'] == 1 for c in r['cells']) and len(texts) > 1
            if not (has_q or short):
                continue
            found = {}
            for origin, src, _ in src_rows:
                fills = match_row(texts, src) if not short else match_row(texts, src, width=data_width)
                if fills is not None:
                    key = (json.dumps(fills), json.dumps(src[len(texts):]) if short else '')
                    found.setdefault(key, origin)
            if len(found) != 1:
                why = 'nessuna riga della stessa tabella nella fonte' if not found else 'righe della fonte con valori diversi'
                if has_q:
                    for c in r['cells']:
                        if lost_q(c['text']):
                            open_cases.append({'tipo': 'cella con ?', 'cella': c['text'], 'riga': texts, 'motivo': why})
                if short:
                    open_cases.append({'tipo': 'riga corta', 'riga': texts, 'motivo': why})
                continue
            (fills_json, extra_json), origin = next(iter(found.items()))
            fills = json.loads(fills_json)
            for c, groups in zip(r['cells'], fills):
                if not groups:
                    continue
                if lost_q(c['text']) and all(g == '?' for g in groups):
                    open_cases.append({'tipo': 'cella con ?', 'cella': c['text'], 'riga': texts,
                                       'motivo': f'anche la fonte ha «?» ({origin})'})
                    continue
                new = fill_cell(c['raw'], groups)
                if new != c['raw']:
                    edits.append((c['start'], c['end'], new))
                    events.append(('? riempito dalla fonte', f'{c["text"]} -> {cell_text(new)} ({origin})'))
            if short:
                # riga troncata: si aggiungono in fondo le celle che la fonte ha in più
                extra = json.loads(extra_json)
                last = r['cells'][-1]
                tag = last['tag']
                add = ''.join(f'<{tag}> {htmllib.escape(x, quote=False)} </{tag}>' for x in extra)
                close_at = s.index('>', s.index(f'</{tag}', last['end'])) + 1
                edits.append((close_at, close_at, add))
                events.append(('riga completata dalla fonte', f'{texts[0]}: + {" | ".join(extra)} ({origin})'))
    if not edits:
        return s
    for a, b, text in sorted(edits, reverse=True):
        s = s[:a] + text + s[b:]
    return s


def header_colspan_fix(s: str, book_id, sources: Sources, events: list, open_cases: list):
    """Intestazioni con colspan più larghi dei dati: si prende il colspan della fonte, se con quello
    l'intestazione è larga quanto i dati."""
    if '<table' not in s:
        return s
    edits = []
    for t in parse_tables(s):
        rows = [r for r in t['rows'] if r['cells']]
        if len(rows) < 3:
            continue
        widths = row_widths(rows)
        data_width = Counter(widths).most_common(1)[0][0]
        src_rows = None
        for r, w in zip(rows, widths):
            if w <= data_width or any(c['rowspan'] > 1 for c in r['cells']):
                continue
            if src_rows is None:
                src_rows = sources.rows_in_same_tables(book_id, [[c['text'] for c in x['cells']] for x in rows])
            texts = [norm_cell(c['text']) for c in r['cells']]
            own = [c['colspan'] for c in r['cells']]
            fixes = set()
            for origin, src, spans in src_rows:
                nsrc = [norm_cell(x) for x in src]
                if nsrc == texts and sum(spans) == data_width and any(texts) and spans != own:
                    fixes.add((tuple(spans), origin))
                    continue
                # la stessa etichetta di gruppo («Spells per Day») con il colspan che rende la riga larga
                # quanto i dati
                for k, c in enumerate(r['cells']):
                    if c['colspan'] > 1 and len(texts[k]) >= 6:
                        for x, n in zip(nsrc, spans):
                            if x == texts[k] and n > 1 and w - c['colspan'] + n == data_width:
                                fixes.add((tuple(own[:k] + [n] + own[k + 1:]), origin))
            spans_set = {f[0] for f in fixes}
            fixes = {next(f for f in sorted(fixes) if f[0] == sp) for sp in spans_set}
            if len(spans_set) != 1:
                open_cases.append({'tipo': 'intestazione più larga dei dati', 'riga': [c['text'] for c in r['cells']],
                                   'larghezza': w, 'larghezza_dati': data_width,
                                   'motivo': 'nessuna intestazione della stessa tabella nella fonte' if not fixes
                                   else 'intestazioni della fonte diverse'})
                continue
            spans, origin = next(iter(fixes))
            for c, n in zip(r['cells'], spans):
                if n != c['colspan']:
                    attrs = c['attrs']
                    if SPAN_RE.search(attrs):
                        attrs = re.sub(r'\bcolspan\s*=\s*["\']?\d+["\']?', f'colspan="{n}"', attrs, flags=re.I)
                    else:
                        attrs = f'{attrs} colspan="{n}"'
                    edits.append((c['open_start'], c['open_end'], f'<{c["tag"]}{attrs}>'))
                    events.append(('colspan dell\'intestazione dalla fonte', f'{c["text"]}: {c["colspan"]} -> {n} ({origin})'))
    for a, b, text in sorted(edits, reverse=True):
        s = s[:a] + text + s[b:]
    return s


def table_report(s: str):
    """(celle con ? perso, righe più corte o più lunghe della larghezza dei dati) di un campo."""
    q, ragged = [], []
    for t in parse_tables(s):
        rows = [r for r in t['rows'] if r['cells']]
        if not rows:
            continue
        widths = row_widths(rows)
        data_width = Counter(widths).most_common(1)[0][0]
        for r, w in zip(rows, widths):
            q += [c['text'] for c in r['cells'] if lost_q(c['text'])]
            if w != data_width:
                ragged.append({'riga': [c['text'][:40] for c in r['cells']], 'larghezza': w, 'larghezza_dati': data_width})
    return q, ragged


# ── Punto 2: tabelle italiane delle abilità ─────────────────────────────────

def alnum(s: str) -> list[str]:
    return [c for c in s.casefold() if c.isalnum()]


# Errori di lettura del manuale italiano, corretti prima di usarne le tabelle: (pagina, prima, dopo, motivo).
# Valgono solo se il testo dell'SRD italiano li conferma: la tabella deve poi avere le stesse lettere e cifre
# del tratto dell'SRD che sostituisce, altrimenti non si usa.
OCR_IT_FIXES = [
    ('PH/p077', '### CD di\n\n<table><thead><tr><th>Intrattenere</th>',
     '<table><thead><tr><th>CD di Intrattenere</th>',
     'intestazione su due righe: «CD di» letto come titolo sopra la tabella (SRD: «CD di Intrattenere»)'),
    ('PH/p075', "<th colspan=\"2\">CD' di</th>", '<th colspan="2">CD<sup>1</sup> di</th>',
     'esponente 1 letto come apostrofo (SRD: «CD1 di»)'),
    ('PH/p075', "<th>Modificatore CD'</th>", '<th>Modificatore CD<sup>1</sup></th>',
     'esponente 1 letto come apostrofo (SRD: «Modificatore CD1»)'),
]


@lru_cache(maxsize=None)
def ocr_tables_it(root: Path = ROOT, book: str = 'PH', pages: tuple = (60, 92)):
    """Tabelle del manuale italiano letto: [(pagina, html, testo delle celle)].

    Una tabella spezzata dal cambio di colonna diventa due tabelle con la stessa intestazione: oltre ai
    pezzi c'è anche la tabella riunita (intestazione + righe di tutti i pezzi), messa prima dei pezzi."""
    singles = []
    folder = root / 'data' / 'ocr' / book
    for n in range(*pages):
        p = folder / f'p{n:03d}.md'
        if not p.exists():
            continue
        text = p.read_text(encoding='utf-8')
        for page, bad, good, _ in OCR_IT_FIXES:
            if page == f'{book}/p{n:03d}':
                text = text.replace(bad, good)
        for m in re.finditer(r'<table\b.*?</table>', text, re.S | re.I):
            t = parse_tables(m.group())
            if t and any(r['cells'] for r in t[0]['rows']):
                singles.append((f'{book}/p{n:03d}', t[0]))

    def raw_rows(t):
        return [r for r in t['rows'] if r['cells']]

    def html_of(rows):
        return '<table>' + ''.join('<tr>' + ''.join(
            f'<{c["tag"]}{" colspan=" + chr(34) + str(c["colspan"]) + chr(34) if c["colspan"] > 1 else ""}>'
            f'{c["raw"]}</{c["tag"]}>' for c in r['cells']) + '</tr>' for r in rows) + '</table>'

    def plain_of(rows):
        return ' '.join(htmllib.unescape(TAG_RE.sub(' ', c['raw'])) for r in rows for c in r['cells'])

    out = []
    k = 0
    while k < len(singles):
        page, t = singles[k]
        head = [c['text'] for c in raw_rows(t)[0]['cells']]
        group = [singles[k]]
        while k + len(group) < len(singles) and                 [c['text'] for c in raw_rows(singles[k + len(group)][1])[0]['cells']] == head:
            group.append(singles[k + len(group)])
        if len(group) > 1:
            rows = raw_rows(group[0][1]) + [r for _, g in group[1:] for r in raw_rows(g)[1:]]
            out.append((group[0][0] + '+' + '+'.join(pg.split('/p')[1] for pg, _ in group[1:]), html_of(rows), plain_of(rows)))
        for pg, g in group:
            out.append((pg, html_of(raw_rows(g)), plain_of(raw_rows(g))))
        k += len(group)
    return out


def _alnum_positions(s: str):
    """Caratteri alfanumerici del testo visibile di s (fuori dai tag) con la loro posizione in s."""
    chars, pos = [], []
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if ch == '<':
            j = s.find('>', i)
            i = n if j < 0 else j + 1
            continue
        if ch == '&':
            m = re.match(r'&(#\d+|#x[0-9a-fA-F]+|\w+);', s[i:])
            if m:
                dec = htmllib.unescape(m.group())
                for c in dec.casefold():
                    if c.isalnum():
                        chars.append(c)
                        pos.append(i)
                i += len(m.group())
                continue
        for c in ch.casefold():
            if c.isalnum():
                chars.append(c)
                pos.append(i)
        i += 1
    return chars, pos


def _find_windows(chars: list[str], target: Counter, length: int, blocked: list[tuple[int, int]]):
    """Inizi dei tratti di `length` caratteri con lo stesso multiinsieme di `target`, fuori da `blocked`."""
    out = []
    if length > len(chars) or length <= 0:
        return out
    have = Counter()
    wrong = len(target)  # caratteri il cui conteggio nel tratto è diverso da quello della tabella

    def move(c, d):
        nonlocal wrong
        before = have[c] == target.get(c, 0)
        have[c] += d
        after = have[c] == target.get(c, 0)
        wrong += (before and not after) - (after and not before)

    for c in chars[:length]:
        move(c, 1)
    for i in range(0, len(chars) - length + 1):
        if i:
            move(chars[i - 1], -1)
            move(chars[i + length - 1], 1)
        if not wrong and not any(a < i + length and i < b for a, b in blocked):
            out.append(i)
    return out


def _word_window(starts: list[int], pos: list[int], length: int, chars: list[str], first: str, last: str):
    """Il tratto che comincia e finisce su un confine di parola (spostandolo di una lettera uguale il
    multiinsieme non cambia: "extraplanar|i." e "|i...extraplanari" sono equivalenti); a parità, quello
    che comincia e finisce con gli stessi caratteri della tabella. None se non è unico. Un tratto solo va
    bene anche dentro una parola: il PDF incolla le intestazioni al titolo («stretteSuperficie»)."""
    if len(starts) == 1:
        return starts[0]
    good = [i for i in starts
            if (i == 0 or pos[i] - pos[i - 1] > 1)
            and (i + length == len(pos) or pos[i + length] - pos[i + length - 1] > 1)]
    if len(good) > 1:
        good = [i for i in good if chars[i] == first and chars[i + length - 1] == last]
    return good[0] if len(good) == 1 else None


def _clean_table(raw: str) -> str:
    """La tabella del manuale letto, senza attributi di stile, con i tag delle celle."""
    t = parse_tables(raw)[0]
    lines = ['<table>']
    for r in t['rows']:
        if not r['cells']:
            continue
        cells = []
        for c in r['cells']:
            attrs = ''.join(f' {k}="{v}"' for k, v in (('colspan', c['colspan']), ('rowspan', c['rowspan'])) if v > 1)
            body = re.sub(r'\s+', ' ', c['raw']).strip()
            cells.append(f'<{c["tag"]}{attrs}>{body}</{c["tag"]}>')
        lines.append('  <tr>' + ''.join(cells) + '</tr>')
    lines.append('</table>')
    return '\n'.join(lines)


def fix_it_skill_tables(s: str, en_value: str, root: Path, events: list, open_cases: list):
    """Punto 2: rimette in forma di tabella il testo dell'SRD italiano che il PDF ha mescolato."""
    if not isinstance(en_value, str) or '<table' not in en_value:
        return s
    ocr = ocr_tables_it(root)
    # le tabelle già presenti nel campo (anche quelle sbagliate della vecchia lettura) non si cercano
    existing = [(m.start(), m.end()) for m in re.finditer(r'<table\b.*?</table>', s, re.S | re.I)]
    chars, pos = _alnum_positions(s)
    blocked = [(next((k for k, p in enumerate(pos) if p >= a), len(pos)),
                next((k for k, p in enumerate(pos) if p >= b), len(pos))) for a, b in existing]
    placed = []   # (inizio, fine) in s, html della tabella, pagina
    for page, raw, plain in ocr:
        target = Counter(alnum(plain))
        length = sum(target.values())
        if length < 20:
            continue
        starts = _find_windows(chars, target, length, blocked + [p[3] for p in placed])
        if not starts:
            continue
        letters = alnum(plain)
        i = _word_window(starts, pos, length, chars, letters[0], letters[-1])
        if i is None:
            open_cases.append({'tipo': 'tabella abilità', 'pagina': page,
                               'motivo': f'{len(starts)} tratti con le stesse lettere, nessuno unico sui confini di parola'})
            continue
        a, b = pos[i], pos[i + length - 1] + 1
        while b < len(s) and s[b] == ';' and s.rfind('&', a, b) > s.rfind(';', a, b):  # entità a metà
            b += 1
        placed.append((a, b, raw, (i, i + length), page))
    if not placed:
        return s
    # il tratto sostituito non deve tagliare un tag a metà; si allarga sui tag di formattazione vicini
    out = s
    applied = []
    for a, b, raw, _, page in sorted(placed, reverse=True):
        while a > 0 and out[a - 1] != '>' and out[a - 1] in ' \t':
            a -= 1
        while True:  # tag di apertura subito prima (<b>, <i>) entrano nel tratto
            m = re.search(r'<(b|i|em|strong)>\s*$', out[:a])
            if not m:
                break
            a = m.start()
        while True:
            m = re.match(r'\s*</(b|i|em|strong)>', out[b:])
            if not m:
                break
            b += m.end()
        segment = out[a:b]
        # tag di formattazione rimasti aperti o chiusi nel tratto: sono pezzi della vecchia lettura
        inner = re.sub(r'</?(b|i|em|strong|br)\s*/?>', ' ', segment)
        if '<' in inner:
            open_cases.append({'tipo': 'tabella abilità', 'pagina': page,
                               'motivo': 'il tratto da sostituire contiene altri tag', 'tratto': segment[:120]})
            continue
        before, after = out[:a], out[b:]
        table = _clean_table(raw)
        # il punto che chiudeva l'ultima riga della tabella nel testo dell'SRD resterebbe da solo
        after = re.sub(r'^(?:\s|<br\s*/?>)*[.;:,]+(?=\s|<br|</p>|$)(?:\s|<br\s*/?>)*', '', after)
        # una tabella non può stare dentro un <p>: si chiude il paragrafo prima e lo si riapre dopo
        if re.search(r'<p\b[^>]*>(?:(?!</p>).)*$', before, re.S):
            before = re.sub(r'(?:\s|<br\s*/?>)*$', '', before)
            before = re.sub(r'<p\b[^>]*>$', '', before) if re.search(r'<p\b[^>]*>$', before) else before + '</p>'
            after = re.sub(r'^(?:\s|<br\s*/?>)*', '', after)
            after = after[4:] if after.startswith('</p>') else '<p>' + after
        out = before + '\n' + table + '\n' + after
        applied.append(raw)
        events.append(('tabella dal manuale italiano letto', f'{page}'))
    # le tabelle della vecchia lettura (class="srd-table") con lo stesso testo ora sono doppioni
    placed_chars = Counter()
    for raw in applied:
        placed_chars += Counter(alnum(htmllib.unescape(TAG_RE.sub(' ', raw))))

    def drop_old(m):
        c = Counter(alnum(htmllib.unescape(TAG_RE.sub(' ', m.group()))))
        if not (c - placed_chars):
            events.append(('vecchia tabella doppia tolta', ''))
            return ''
        return m.group()
    out = re.sub(r'\n?<table class="srd-table">.*?</table>\n?', drop_old, out, flags=re.S)
    return out


def it_skill_table_report(it_value: str, en_value: str):
    """Tabelle dell'abilità in inglese e in italiano: (n EN, n IT, tabelle IT irregolari)."""
    if not isinstance(en_value, str) or '<table' not in en_value:
        return None
    n_en = len(parse_tables(en_value))
    tabs = parse_tables(it_value) if isinstance(it_value, str) else []
    irregular = sum(1 for t in tabs if len(set(row_widths([r for r in t['rows'] if r['cells']]))) > 1)
    old = it_value.count('class="srd-table"') if isinstance(it_value, str) else 0
    return n_en, len(tabs), irregular, old


# ── Punto 3: link alle abilità ──────────────────────────────────────────────

A_RE = re.compile(r'<a\b([^>]*)>(.*?)</a\s*>', re.S | re.I)
HREF_RE = re.compile(r'''\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))''', re.I)
SKILL_HREF_RE = re.compile(r'^/skills/([a-z0-9-]+)/?$')


def href_of(attrs: str):
    m = HREF_RE.search(attrs)
    return None if not m else (m.group(1) or m.group(2) or m.group(3) or '')


def link_kind(href) -> str:
    if href is None:
        return 'senza href (ancora)'
    if href.startswith('#/'):
        return 'link interno dell\'app'
    if re.match(r'https?://', href):
        return 'esterno'
    if SKILL_HREF_RE.match(href):
        return 'abilità (dndtools)'
    if href.startswith('/'):
        return 'altra pagina dndtools (/' + href.strip('/').split('/')[0] + '/)'
    return 'relativo (' + href.split('?')[0][:30] + ')'


def fix_skill_links(s: str, skills: set[str], events: list) -> str:
    if '/skills/' not in s:
        return s

    def sub(m):
        href = href_of(m.group(1))
        sm = SKILL_HREF_RE.match(href or '')
        if not sm:
            return m.group()
        slug = sm.group(1)
        if slug in skills:
            events.append(('link all\'abilità -> voce dell\'app', slug))
            return (f'<a class="spell-ref" href="#/{SKILL_ROUTE}/{slug}" data-ref-cat="skills" '
                    f'data-ref-slug="{slug}">{m.group(2)}</a>')
        events.append(('link all\'abilità inesistente -> testo', slug))
        return m.group(2)
    return A_RE.sub(sub, s)


# ── Censimento e correzione ─────────────────────────────────────────────────

_SOURCES: dict = {}


class Fixer:
    """Le correzioni di un campo, con le fonti caricate una volta sola (anche per crowdin_sync.py)."""

    def __init__(self, root: Path = ROOT, sources_root: Path | None = None):
        self.root = root
        # le fonti (sources/, data/text-en/, data/ocr/) sono materiale di sola lettura del repository
        self.src_root = sources_root or root
        self.sources = _SOURCES.get(self.src_root) or _SOURCES.setdefault(self.src_root, Sources(self.src_root))
        skills_root = root if (root / 'data/skills.json').exists() else self.src_root
        self.skills = {e['slug'] for e in load(skills_root, 'data/skills.json')}             if (skills_root / 'data/skills.json').exists() else set()
        self.base = {cat: {e['slug']: e for e in load(root, f'data/{cat}.json')} for cat in CATEGORIES
                     if (root / f'data/{cat}.json').exists()}

    def book_id(self, cat: str, slug: str):
        """Manuale della voce secondo i dati del repository delle fonti (se i dati letti non lo dicono)."""
        if self.src_root == self.root:
            return None
        if not hasattr(self, '_src_books'):
            self._src_books = {c: {e['slug']: e.get('book_id') for e in load(self.src_root, f'data/{c}.json')}
                               for c in CATEGORIES if (self.src_root / f'data/{c}.json').exists()}
        return self._src_books.get(cat, {}).get(slug)

    def fix(self, cat: str, lang: str, slug: str, field: str, value, events=None, opened=None, book_id=None):
        if not isinstance(value, str) or '<' not in value:
            return value
        events = [] if events is None else events
        opened = [] if opened is None else opened
        b = self.base.get(cat, {}).get(slug, {})
        book_id = book_id or b.get('book_id') or self.book_id(cat, slug)
        v = balance(value, events)
        v = fix_skill_links(v, self.skills, events)
        if lang != 'en' and cat == 'skills' and field == 'check':
            v = fix_it_skill_tables(v, b.get(field), self.src_root, events, opened)
            v = balance(v, events)
        v = fix_tables_from_sources(v, book_id, self.sources, events, opened)
        v = header_colspan_fix(v, book_id, self.sources, events, opened)
        return v


_REPAIRED: dict = {}


def repair_flat(cat: str, lang: str, flat: dict, root: Path = ROOT) -> dict:
    """Corregge i valori di un file piatto di Crowdin ("slug.campo": testo): Crowdin ha ancora i testi di
    prima della #47, e l'import non li deve riportare negli overlay. Le fonti si leggono una volta e i
    valori già corretti si ricordano (l'import rilegge gli stessi testi)."""
    fixer = Fixer(root, sources_root=ROOT)
    out = {}
    for key, value in flat.items():
        slug, _, field = key.partition('.')
        if not field or not isinstance(value, str) or '<' not in value:
            out[key] = value
            continue
        b = fixer.base.get(cat, {}).get(slug, {})
        k = (cat, lang, slug, field, value, b.get('book_id') or fixer.book_id(cat, slug),
             b.get(field) if cat == 'skills' else None)
        if k not in _REPAIRED:
            _REPAIRED[k] = fixer.fix(cat, lang, slug, field, value)
        out[key] = _REPAIRED[k]
    return out


def process(root: Path = ROOT, write: bool = False):
    """Applica le correzioni (in memoria, o anche su disco con write=True). Restituisce il censimento."""
    fixer = Fixer(root)
    census = []      # una riga per (file, voce, campo) con i problemi prima e dopo
    open_cases = []  # casi senza fonte certa
    changed_files = []
    for rel, cat, lang in content_files(root):
        data = load(root, rel)
        new_data = []
        for entry in data:
            slug = entry.get('slug', '?')
            b = fixer.base.get(cat, {}).get(slug, {})
            book_id = entry.get('book_id') or b.get('book_id')

            def fix(field, value, slug=slug, b=b, book_id=book_id):
                row = {'file': rel, 'cat': cat, 'lang': lang, 'slug': slug, 'field': field}
                en_value = b.get(field) if lang != 'en' and cat == 'skills' else None
                before = measure(value, en_value, balanced=False)
                events, opened = [], []
                v = fixer.fix(cat, lang, slug, field, value, events, opened, book_id)
                after = measure(v, en_value)
                if before['any'] or after['any'] or events:
                    row.update(before=before, after=after, events=events)
                    census.append(row)
                if after['it_skill_table']:
                    n_en, n_it, irregular, old = after['it_skill_detail']
                    opened.append({'tipo': 'tabella abilità', 'motivo':
                                   f'{n_it} tabelle in italiano contro {n_en} in inglese, {irregular} irregolari, '
                                   f'{old} della vecchia lettura: il testo dell’SRD non coincide con una tabella '
                                   'del manuale letto'})
                for o in opened:
                    o.update(file=rel, slug=slug, field=field)
                    open_cases.append(o)
                return v
            new_data.append(map_fields(entry, fix))
        if new_data != data:
            changed_files.append(rel)
            if write:
                save(root, rel, new_data)
    return census, dedupe(open_cases), changed_files


def dedupe(cases):
    seen, out = set(), []
    for c in cases:
        k = json.dumps(c, sort_keys=True, ensure_ascii=False)
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def measure(value: str, en_value=None, balanced: bool = True) -> dict:
    """Problemi di un campo: conteggi per tipo. Le tabelle si leggono sull'HTML già bilanciato (una
    tabella mai chiusa altrimenti non si vede)."""
    from html_balance import issues
    ev = issues(value) if '<' in value else []
    if not balanced and ev:
        value = balance(value)
    kinds = Counter(k for k, _ in ev)
    stray = sum(v for k, v in kinds.items() if k.startswith('chiusura di troppo') or 'fuori da una tabella' in k)
    unclosed = sum(v for k, v in kinds.items() if k.startswith(('mai chiuso', 'chiuso prima', 'tabella')))
    malformed = kinds.get('tag senza ">" completato', 0)
    q, ragged = table_report(value) if '<table' in value else ([], [])
    links = Counter(link_kind(href_of(m.group(1))) for m in A_RE.finditer(value)) if '<a' in value.lower() else Counter()
    skill_links = links.get('abilità (dndtools)', 0)
    other_links = {k: v for k, v in links.items() if k.startswith(('altra pagina', 'relativo'))}
    it_tab = it_skill_table_report(value, balance(en_value)) if en_value is not None else None
    it_bad = bool(it_tab and (it_tab[1] < it_tab[0] or it_tab[2] or it_tab[3]))
    q_prose = 0
    if '?' in value:  # «?» persi fuori dalle tabelle: solo conteggio (dentro una parola o prima di una cifra)
        prose = INNER_TABLE_RE.sub(' ', value) if '<table' in value else value
        q_prose = len(PROSE_Q_RE.findall(htmllib.unescape(TAG_RE.sub(' ', prose))))
    out = {'stray': stray, 'unclosed': unclosed, 'malformed': malformed, 'q': len(q), 'ragged': len(ragged),
           'q_prose': q_prose,
           'skill_links': skill_links, 'other_links': other_links, 'it_skill_table': it_bad,
           'it_skill_detail': it_tab, 'q_cells': q, 'ragged_rows': ragged}
    out['any'] = bool(stray or unclosed or malformed or q or ragged or skill_links or other_links or it_bad
                      or q_prose)
    return out


# ── Rapporto ────────────────────────────────────────────────────────────────

def summarize(census):
    """Conteggi per (file, problema): voci e occorrenze, prima e dopo."""
    keys = [('stray', 'HTML: chiusure di troppo'), ('unclosed', 'HTML: tag mai chiusi'),
            ('malformed', 'HTML: tag senza ">"'), ('q', 'Tabelle: celle con «?»'),
            ('ragged', 'Tabelle: righe di larghezza diversa'), ('skill_links', 'Link alle abilità dndtools'),
            ('other_links', 'Altri link a pagine inesistenti'), ('it_skill_table', 'Tabelle IT abilità lette male'),
            ('q_prose', 'Fuori tabella: «?» persi nel testo (solo conteggio)')]
    out = defaultdict(lambda: {'prima_voci': set(), 'prima_n': 0, 'dopo_voci': set(), 'dopo_n': 0})
    for row in census:
        for k, label in keys:
            for when in ('before', 'after'):
                v = row[when][k]
                n = sum(v.values()) if isinstance(v, dict) else int(v)
                if n:
                    d = out[(row['file'], label)]
                    d['prima_voci' if when == 'before' else 'dopo_voci'].add(row['slug'])
                    d['prima_n' if when == 'before' else 'dopo_n'] += n
    return out


def entity_count(root: Path, rel: str) -> int:
    return len(load(root, rel))


def git_head(root: Path) -> str:
    import subprocess
    try:
        out = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=root, capture_output=True, text=True)
        return out.stdout.strip() or '?'
    except OSError:
        return '?'


def write_report(path: Path, census, open_cases, root: Path = ROOT):
    s = summarize(census)
    files = [rel for rel, _, _ in content_files(root)]
    lines = ['# Issue #47: censimento dei problemi nei dati', '',
             'Generato da `python scripts/fix_issue47.py --check --report docs/issue-47-censimento.md`.',
             f'I numeri «prima» sono misurati sui dati del commit `{git_head(root)}`; «dopo» è il risultato dello',
             'script (simulato in memoria con `--check`, uguale a quello scritto senza `--check`).', '',
             'Si contano le **voci** (una voce con più problemi conta una volta per tipo) e le **occorrenze**.',
             'File guardati (numero di voci): ' + ', '.join(f'`{f}` ({entity_count(root, f)})' for f in files) + '.',
             'Le tabelle si contano sull\'HTML già bilanciato: una tabella mai chiusa altrimenti non si legge.', '',
             '## Come si misura e come si corregge', '',
             '- **HTML**: `scripts/html_balance.py` legge ogni campo come il browser (regole HTML5 semplificate).',
             '  «Chiusure di troppo» comprende anche `<tr>`/`<td>` fuori da una tabella; «tag mai chiusi» comprende',
             '  i tag chiusi solo implicitamente (un `<p>` interrotto da un `<h4>`). La correzione scrive le',
             '  chiusure dove il browser le fa già, quindi la pagina si vede come prima; cambiano la resa solo i tag',
             '  senza «>» (il tag che inghiottivano ricompare) e le tabelle delle classi chiuse al `</div>` del blocco.',
             '- **Celle con «?»**: «?» da solo, prima di una cifra, dentro una parola o in testa a una parola',
             '  (dndtools.net ha scritto «?» al posto dei caratteri non ASCII). Il valore si prende da una riga della',
             '  stessa tabella nella fonte (SRD inglese in `sources/srd/`, testo letto del manuale della voce in',
             '  `data/text-en/<libro>/`): la tabella della fonte deve avere almeno tre righe uguali a quella dei',
             '  dati, e la riga deve essere uguale in tutte le altre celle.',
             '- **Righe di larghezza diversa**: righe più corte o più lunghe della larghezza più comune della tabella.',
             '  Si correggono solo la riga troncata e il colspan dell\'intestazione confermati dalla stessa tabella',
             '  della fonte; le altre (note a piè di tabella, intestazioni con una colonna in più) restano aperte.',
             '- **Tabelle italiane delle abilità**: campo `check` dell\'overlay italiano con meno tabelle',
             '  dell\'inglese, o con tabelle irregolari, o con le vecchie tabelle `srd-table` della lettura del PDF.',
             '  Il testo dell\'SRD italiano (già nel campo, da `sources/pdf-ita/`) viene rimesso in forma di tabella',
             '  con la forma della tabella del Manuale del Giocatore italiano letto (`data/ocr/PH/`), solo se il',
             '  tratto sostituito ha esattamente le stesse lettere e cifre della tabella.',
             '- **Link alle abilità**: `href="/skills/<slug>/"` di dndtools.net diventa `#/abilita/<slug>`',
             '  (routing della #36, clic gestito come i rimandi della #40) se l\'abilità esiste in `data/skills.json`;',
             '  altrimenti resta il testo. Gli altri link a pagine inesistenti sono solo contati.',
             '- **«?» fuori dalle tabelle**: solo contati («?» dentro una parola o prima di una cifra): non fanno',
             '  parte del punto 1 della issue e non c\'è una fonte riga per riga.', '']
    labels = []
    for (_, label) in s:
        if label not in labels:
            labels.append(label)
    for label in labels:
        lines += [f'## {label}', '', '| File | Voci prima | Occorrenze prima | Voci dopo | Occorrenze dopo |',
                  '|---|---:|---:|---:|---:|']
        for f in files:
            d = s.get((f, label))
            if d:
                lines.append(f'| `{f}` | {len(d["prima_voci"])} | {d["prima_n"]} | {len(d["dopo_voci"])} | {d["dopo_n"]} |')
        lines.append('')
    # dettaglio degli eventi
    ev = Counter()
    for row in census:
        for k, _ in row['events']:
            ev[(row['file'], k)] += 1
    lines += ['## Correzioni fatte dallo script', '', '| File | Correzione | Occorrenze |', '|---|---|---:|']
    for (f, k), n in sorted(ev.items()):
        lines.append(f'| `{f}` | {k} | {n} |')
    lines.append('')
    detail = Counter((row['file'], row['slug'], row['field'], k, d) for row in census for k, d in row['events']
                     if k.startswith(('? riempito', 'riga completata', 'colspan', 'tabella dal manuale')))
    if detail:
        lines += ['### Valori presi dalle fonti', '',
                  'Una riga per valore diverso; «×N» quando lo stesso valore è stato scritto più volte nello stesso campo.', '',
                  '| File | Voce | Campo | Correzione | Valore e fonte |', '|---|---|---|---|---|']
        for (f, slug, field, k, d), n in sorted(detail.items()):
            times = f' ×{n}' if n > 1 else ''
            lines.append(f'| `{f}` | {slug} | {field} | {k} | {d.replace("|", "/")}{times} |')
        lines.append('')
    if OCR_IT_FIXES:
        lines += ['### Letture del manuale italiano corrette prima dell\'uso', '', '| Pagina | Prima | Dopo | Motivo |',
                  '|---|---|---|---|']
        for page, bad, good, why in OCR_IT_FIXES:
            lines.append(f'| {page} | `{bad.replace(chr(10), " ")}` | `{good}` | {why} |')
        lines.append('')
    imgs = Counter()
    for rel in files:
        raw = (root / rel).read_text(encoding='utf-8')
        imgs[rel] = len(re.findall(r'<img\b[^>]*\bsrc=\\?["\']?/static/', raw))
    if any(imgs.values()):
        lines += ['## Altre osservazioni (non corrette)', '',
                  'Immagini con percorso di dndtools.net (`/static/...`), che nell\'app non esistono (le icone sì/no',
                  'delle tabelle «Class skills»):', '']
        lines += [f'- `{rel}`: {n}' for rel, n in imgs.items() if n]
        lines.append('')
    lines += ['## Casi aperti (nessuna fonte certa: non corretti)', '',
              f'Elenco completo in `{OPEN_PATH.relative_to(root).as_posix()}`.', '']
    by_type = defaultdict(list)
    for c in open_cases:
        by_type[c['tipo']].append(c)
    for tipo, cases in by_type.items():
        lines += [f'### {tipo} ({len(cases)})', '', '| File | Voce | Campo | Dettaglio | Motivo |', '|---|---|---|---|---|']
        for c in cases:
            det = c.get('cella') or c.get('pagina') or ' / '.join(str(x)[:25] for x in c.get('riga', [])[:6])
            lines.append(f'| `{c["file"]}` | {c["slug"]} | {c["field"]} | {str(det).replace("|", "/")} | {c["motivo"]} |')
        lines.append('')
    path.write_text('\n'.join(lines), encoding='utf-8', newline='\n')


def open_list(census, open_cases):
    """Casi aperti dopo la correzione, nella forma letta da tests/test_issue47_dati.py.

    Chiave "file|voce|campo". `celle_?`: testo delle celle con «?» rimaste; `righe_irregolari`: numero di
    righe di larghezza diversa dalle altre; `tabelle_it_abilita`: campi dell'overlay italiano ancora con
    tabelle mancanti o irregolari; `dettaglio`: il motivo di ogni caso."""
    q, ragged, it_bad = {}, {}, []
    for row in census:
        key = f'{row["file"]}|{row["slug"]}|{row["field"]}'
        a = row['after']
        if a['q_cells']:
            q[key] = sorted(a['q_cells'])
        if a['ragged_rows']:
            ragged[key] = len(a['ragged_rows'])
        if a['it_skill_table']:
            it_bad.append(key)
    detail = defaultdict(list)
    for c in open_cases:
        key = f'{c["file"]}|{c["slug"]}|{c["field"]}'
        detail[key].append({k: v for k, v in c.items() if k not in ('file', 'slug', 'field')})
    return {'celle_?': dict(sorted(q.items())), 'righe_irregolari': dict(sorted(ragged.items())),
            'tabelle_it_abilita': sorted(it_bad), 'dettaglio': dict(sorted(detail.items()))}


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='solo censimento, non scrive i dati')
    ap.add_argument('--report', type=Path, help='scrive il rapporto Markdown')
    ap.add_argument('--write-open', action='store_true', help=f'scrive {OPEN_PATH.relative_to(ROOT)}')
    args = ap.parse_args(argv)

    census, open_cases, changed = process(ROOT, write=not args.check)
    s = summarize(census)
    for (f, label), d in sorted(s.items()):
        print(f'{f:32s} {label:40s} voci {len(d["prima_voci"]):5d} -> {len(d["dopo_voci"]):5d}'
              f'   occorrenze {d["prima_n"]:6d} -> {d["dopo_n"]:6d}')
    print(f'casi aperti: {len(open_cases)}')
    if args.report:
        write_report(args.report if args.report.is_absolute() else ROOT / args.report, census, open_cases)
        print(f'rapporto: {args.report}')
    if args.write_open:
        OPEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        OPEN_PATH.write_text(json.dumps(open_list(census, open_cases), ensure_ascii=False, indent=2) + '\n',
                             encoding='utf-8', newline='\n')
        print(f'casi aperti scritti in {OPEN_PATH.relative_to(ROOT).as_posix()}')
    if args.check:
        print('file da correggere: ' + (', '.join(changed) if changed else 'nessuno'))
        return 1 if changed else 0
    print('file scritti: ' + (', '.join(changed) if changed else 'nessuno'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
