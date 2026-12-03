#!/usr/bin/env python3
"""Ripara i caratteri corrotti (mojibake) nei JSON di data/. Issue #34.

Da dove vengono (misurato sui dati il 2026-12-03):

1. complete-reference.com (mostri): il testo era in Windows-1252, è stato letto come latin-1,
   scritto in UTF-8 e riletto come latin-1. Un apostrofo tipografico (byte 0x92) è diventato
   "Â" + U+0092, la lineetta lunga (0x97) "Â" + U+0097. Altri testi hanno i byte 0x92/0x97
   senza la "Â" (U+0092 da solo).
2. scripts/fix_monsters.py (normalize_whitespace) ha poi sostituito U+0097 e U+0096 con "-"
   nei campi estratti dal blocco statistiche: "Con Â-" era "Con Â\\x97" (perdita di dati), e
   "1/Ã-3" era "1/Ã\\x97" (cioè "×3"). Sempre clean_cr ha tolto il "½" lasciando "Â1/2".
3. dndtools.net (talenti, classi, incantesimi): UTF-8 letto come Windows-1252, una volta sola
   ("FaerÃ»n" = "Faerûn", "5 Ã— 3" = "5 × 3"). I file salvati da dndtools_download.py sono già
   così: la corruzione sta nelle pagine del sito.

Cosa ripara:

- decodifica esatta: una coppia "Â"/"Ã" + carattere di continuazione torna il carattere UTF-8
  originale; un carattere di controllo C1 (U+0080-U+009F) torna il carattere Windows-1252.
  Il trattino morbido corrotto (Â + U+00AD, sillabazione dei PDF, invisibile) si toglie: dentro una
  parola non cambia il testo visibile; prima di uno spazio e di una minuscola unisce le due metà
  ("heal" + trattino morbido + " ing" -> "healing").
- ricostruzione per contesto, dove il byte è andato perso (vedi CONTEXT_RULES): "Ã-" -> "×";
  "Â-" prima di una cifra -> "–" (meno e intervalli), altrimenti -> "—" (nessun valore).
  Verificata sui byte rimasti nelle descrizioni dei mostri e sul testo dell'SRD: vedi CHANGELOG.
- poche correzioni a mano, elencate in MANUAL con il motivo.

Quello che non sa riparare lo elenca come ambiguo e non lo tocca.

Uso:
    python scripts/fix_mojibake.py --check      # conteggi, nessuna scrittura; esce con 1 se c'è da riparare
    python scripts/fix_mojibake.py              # ripara e scrive
    python scripts/fix_mojibake.py --examples 20

I file di data/i18n/crowdin/ non si toccano: li scrive Crowdin (vedi crowdin_sync.py, che ripara
all'import).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Le costanti sono scritte con chr() perché il sorgente resti tutto leggibile (niente caratteri
# invisibili come il trattino morbido o i controlli C1).
A_CIRC, A_TILDE = chr(0xC2), chr(0xC3)  # Â Ã: primo byte (0xC2/0xC3) di un carattere UTF-8 a due byte
LEADS = A_CIRC + A_TILDE
SOFT = chr(0xAD)  # trattino morbido
EN_DASH, EM_DASH, TIMES = chr(0x2013), chr(0x2014), chr(0xD7)
RSQUO = chr(0x2019)
# Caratteri che stanno per un byte 0x80-0xBF: latin-1 (U+0080-U+00BF) o Windows-1252 (0x80-0x9F).
_CP1252_HIGH = ''.join(bytes([b]).decode('cp1252', errors='ignore') for b in range(0x80, 0xA0))
C1_RANGE = chr(0x80) + '-' + chr(0x9F)
CONT = chr(0x80) + '-' + chr(0xBF) + re.escape(_CP1252_HIGH)

# Correzioni a mano: (testo corrotto, testo giusto, motivo). Si applicano prima del resto.
MANUAL = [
    ('they' + A_CIRC + chr(0xBF) + 're', 'they' + RSQUO + 're',
     "la fonte aveva '¿' al posto dell'apostrofo (whether they¿re airborne)"),
    ('Sel' + A_TILDE + chr(0x203A) + 'ne', 'Sel' + chr(0xFB) + 'ne',
     'la decodifica esatta dà "SelÛne"; la dea è Selûne, scritta così nelle altre voci'),
    ('host' + A_CIRC + chr(0x91) + 's', 'host' + RSQUO + 's',
     'la decodifica esatta dà "host‘s" (virgoletta aperta); è un genitivo, apostrofo'),
]

# Ricostruzioni per contesto: il byte dopo "Â"/"Ã" è stato sostituito da "-" (fix_monsters.py).
CONTEXT_RULES = [
    # (regex, sostituto, tipo)
    (re.compile(A_TILDE + '-'), TIMES, 'Ã- -> × (moltiplicatore, era Ã + 0x97)'),
    (re.compile(A_CIRC + r'-(?=\d)'), EN_DASH, 'Â- prima di cifra -> – (meno, intervallo)'),
    (re.compile(A_CIRC + '-'), EM_DASH, 'Â- isolato -> — (nessun valore)'),
    (re.compile(A_CIRC + r'(?=1/[24]\b)'), '', 'Â1/2 -> 1/2 (clean_cr aveva già tolto ½)'),
]

PAIR_RE = re.compile(f'[{LEADS}][{CONT}]')
C1_RE = re.compile(f'[{C1_RANGE}]')
SOFT_RE = re.compile(A_CIRC + SOFT + '( (?=[a-z]))?')
# Quello che il test non vuole più vedere: coppie decodificabili, "Â-"/"Ã-", controlli C1.
BAD_RE = re.compile(f'[{LEADS}][{CONT}-]|[{C1_RANGE}]')
# Basta uno di questi caratteri perché valga la pena guardare la stringa.
TRIGGER_RE = re.compile(f'[{LEADS}{C1_RANGE}]')
# Ambiguo: "Â"/"Ã" seguiti da qualcosa che non è una continuazione (né riparato sopra).
SUSPECT_RE = re.compile(f'[{LEADS}](?=[^{CONT}A-Za-z])')


def _byte(ch: str) -> int | None:
    o = ord(ch)
    if 0x80 <= o <= 0xFF:
        return o
    try:
        return ch.encode('cp1252')[0]
    except UnicodeEncodeError:
        return None


def _decode_pair(lead: str, cont: str) -> str | None:
    b = _byte(cont)
    if b is None or not 0x80 <= b <= 0xBF:
        return None
    ch = bytes([ord(lead), b]).decode('utf-8')
    if 0x80 <= ord(ch) <= 0x9F:
        return _decode_c1(ch)
    return ch


def _decode_c1(ch: str) -> str | None:
    try:
        return bytes([ord(ch)]).decode('cp1252')
    except UnicodeDecodeError:
        return None  # 0x81, 0x8D, 0x8F, 0x90, 0x9D: non definiti in Windows-1252


def repair_text(s: str, events: list | None = None) -> str:
    """Ripara una stringa. Se `events` è una lista, ci aggiunge (tipo, prima, dopo)."""
    if not isinstance(s, str) or not TRIGGER_RE.search(s):
        return s

    def log(kind, before, after):
        if events is not None:
            events.append((kind, before, after))

    for bad, good, why in MANUAL:
        if bad in s:
            for _ in range(s.count(bad)):
                log('a mano: ' + why, bad, good)
            s = s.replace(bad, good)

    for rx, rep, kind in CONTEXT_RULES:
        def sub(m, rep=rep, kind=kind):
            log(kind, m.group(), rep)
            return rep
        s = rx.sub(sub, s)

    if A_CIRC + SOFT in s:  # solo i trattini morbidi corrotti: quelli già buoni nei testi restano
        def soft(m, s=s):
            if m.group(1):  # parola spezzata a fine riga ("heal", trattino, " ing")
                log('trattino morbido + spazio (parola riunita)', m.group(), '')
            elif s[m.start() - 1:m.start()].isalpha() and s[m.end():m.end() + 1].isalpha():
                log('trattino morbido dentro una parola (tolto)', m.group(), '')
            else:
                log('trattino morbido in altra posizione (tolto, da rivedere)', m.group(), '')
            return ''
        s = SOFT_RE.sub(soft, s)

    def pair(m):
        ch = _decode_pair(m.group()[0], m.group()[1])
        if ch is None:
            log('ambiguo (non decodificabile)', m.group(), m.group())
            return m.group()
        log(f'decodifica {m.group()!a} -> {ch!a}', m.group(), ch)
        return ch
    s = PAIR_RE.sub(pair, s)

    def c1(m):
        ch = _decode_c1(m.group())
        if ch is None:
            log('ambiguo (C1 non definito)', m.group(), m.group())
            return m.group()
        log(f'decodifica C1 {m.group()!a} -> {ch!a}', m.group(), ch)
        return ch
    s = C1_RE.sub(c1, s)

    return s


def repair_obj(obj, events: list | None = None):
    """Ripara ricorsivamente stringhe in dict/list (anche le chiavi)."""
    if isinstance(obj, str):
        return repair_text(obj, events)
    if isinstance(obj, list):
        return [repair_obj(x, events) for x in obj]
    if isinstance(obj, dict):
        return {repair_text(k, events): repair_obj(v, events) for k, v in obj.items()}
    return obj


def problems(s: str) -> list[str]:
    """Sequenze corrotte ancora presenti (per il test)."""
    return [m.group() for m in BAD_RE.finditer(s)] + [m.group() for m in SUSPECT_RE.finditer(s)]


def target_files(root: Path = ROOT) -> list[Path]:
    data = root / 'data'
    files = sorted(data.glob('*.json'))
    files += sorted(p for p in (data / 'i18n').glob('*/*.json') if p.parent.name != 'crowdin')
    files += sorted((data / 'dndtools').glob('*.json'))
    return files


def _slug_at(raw: str, pos: int) -> str:
    i = raw.rfind('"slug": "', 0, pos)
    if i < 0:
        return '?'
    j = raw.find('"', i + 9)
    return raw[i + 9:j]


def process_file(path: Path, write: bool):
    raw = path.read_text(encoding='utf-8')
    events: list = []
    fixed = repair_text(raw, events)
    # controllo: riparare il testo grezzo deve dare gli stessi valori che riparare il JSON letto
    if fixed != raw:
        assert json.loads(fixed) == repair_obj(json.loads(raw)), path
    if write and fixed != raw:
        path.write_text(fixed, encoding='utf-8', newline='')
    left = problems(fixed)
    return events, left, raw, fixed


def examples(raw: str, n: int):
    """Coppie (slug, prima, dopo) intorno alle prime n riparazioni di tipo diverso."""
    out, seen = [], set()
    for m in BAD_RE.finditer(raw):
        key = m.group()
        if key in seen:
            continue
        seen.add(key)
        a, b = max(0, m.start() - 30), m.end() + 25
        before = raw[a:b]
        out.append((_slug_at(raw, m.start()), before, repair_text(before)))
        if len(out) >= n:
            break
    return out


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):  # la console di Windows non è UTF-8
        sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='solo conteggi, non scrive')
    ap.add_argument('--examples', type=int, default=0, help='esempi prima/dopo per file')
    args = ap.parse_args(argv)

    total, ambiguous, pending = Counter(), [], 0
    for path in target_files():
        events, left, raw, fixed = process_file(path, write=not args.check)
        rel = path.relative_to(ROOT).as_posix()
        if events:
            by_kind = Counter(k for k, _, _ in events if not k.startswith('ambiguo'))
            pending += sum(by_kind.values())
            total.update(by_kind)
            print(f'{rel}: {sum(by_kind.values())} riparazioni')
            for k, c in by_kind.most_common():
                print(f'    {c:6d}  {k}')
            for k, before, _ in events:
                if k.startswith('ambiguo') or 'da rivedere' in k:
                    ambiguous.append((rel, k, before))
        if left:
            for x in left:
                ambiguous.append((rel, 'ancora presente', x))
        for slug, before, after in examples(raw, args.examples):
            print(f'    [{slug}] {before!a}\n        -> {after!a}')

    print('\nTotale per tipo:')
    for k, c in total.most_common():
        print(f'  {c:6d}  {k}')
    print(f'Ambigue o da rivedere: {len(ambiguous)}')
    for rel, k, x in ambiguous[:50]:
        print(f'  {rel}: {k}: {x!a}')
    if args.check:
        print(f'\n{pending} sequenze da riparare' + ('' if pending else ' (nessuna)'))
        return 1 if pending or ambiguous else 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
