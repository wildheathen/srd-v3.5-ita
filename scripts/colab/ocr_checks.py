"""Controlli sul testo OCR, senza dipendenze esterne: li usano ocr_batch.py (sulla VM) e import_ocr.py (sul PC)."""
import re
from collections import Counter


def repeated(md):
    """Ripetizione anomala (il modello in loop). Le tabelle si escludono: celle uguali ('+2', '—') sono normali."""
    text = re.sub(r"<table.*?</table>", " ", md, flags=re.S | re.I)
    text = re.sub(r"(?m)^\|.*\|\s*$", " ", text)  # tabelle markdown
    # righe di campo brevi ("**Raggio di azione:** Personale"): in una pagina di incantesimi si ripetono davvero
    text = re.sub(r"(?m)^\s*\*\*[^*\n]{2,40}:?\*\*:?[^\n]{0,60}$", " ", text)
    lines = Counter(l.strip() for l in text.splitlines() if len(l.strip()) > 12)
    parts = Counter(p.strip() for p in re.split(r"[,;]", text) if len(p.strip()) > 15)
    long_rep = max((c for l, c in lines.items() if len(l) > 25), default=0)
    short_rep = max(lines.values(), default=0)
    return long_rep >= 4 or short_rep >= 6 or max(parts.values(), default=0) >= 8


def guess_printed(md):
    lines = [l.strip(" #*_") for l in md.strip().splitlines() if l.strip()]
    for l in lines[-3:] + lines[:2]:
        if re.fullmatch(r"\d{1,3}", l):
            return int(l)
    return None


def flags_for(md, finish_reason=None, error=None):
    """Flag di una pagina, ricalcolati con il controllo ripetizioni attuale."""
    return [f for f, c in [("troncata", finish_reason == "length"), ("ripetizioni", repeated(md)),
                           ("vuota", not md.strip()), ("errore", error)] if c]
