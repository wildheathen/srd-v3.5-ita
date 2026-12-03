#!/usr/bin/env python3
"""Corregge libro e pagina delle voci che hanno il testo dell'SRD ma il manuale di un'altra versione.

dndtools.net elenca la stessa voce in più libri e il merge ha preso il primo: Barbarian risultava di Eberron
Campaign Setting, Acrobatic di Song and Silence. Si corregge solo con una prova nel repo:
  1. il testo sta nel Player's Handbook letto (data/text-en/PH): libro e pagina inglese;
  2. altrimenti 5clone.com dice in quale manuale italiano sta (book_id_it): solo il libro, senza pagina inglese;
  3. altrimenti il libro è l'SRD, senza pagina.
Nell'overlay il nome italiano viene da data/sources.json e la pagina da page_printed_it, se è dello stesso libro.

Idempotente. Uso: python scripts/fix_srd_books.py [--check]
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov  # noqa: E402
from migrate_provenance import load, save  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORE = {"PH", "DMG", "MM", "SRD", "XPH"}  # i libri da cui viene l'SRD
BOOK_FIELD = {"feats": "source_book", "classes": "source_book", "spells": "manual_name"}
NAMES = {"PH": "Player's Handbook v.3.5", "DMG": "Dungeon Master's Guide v.3.5", "SRD": "System Reference Document v3.5"}
MIN_SHARE = 0.60


def grams(text):
    w = prov.words(text)
    return {" ".join(w[i:i + 5]) for i in range(len(w) - 4)}


def read_phb(root):
    """pagina stampata -> (titoli in maiuscolo, sequenze di 5 parole)"""
    pages = {}
    for path in sorted((root / "data/text-en/PH").glob("p*.json")):
        d = load(path)
        if d.get("page_printed"):
            lines = {re.sub(r"\s*\[.*", "", x).strip() for x in d["text_raw"].splitlines()}
            pages[int(d["page_printed"])] = ({x for x in lines if x.isupper()}, grams(d["text_raw"]))
    return pages


def find_page(entry, pages):
    """Pagina in cui inizia la voce, se il suo testo sta nel PHB .

    Una voce lunga continua nelle pagine dopo, e il famiglio del mago è stampato prima, con lo stregone.
    """
    g = grams(prov.plain(entry.get("desc_html")))
    title = entry["name"].upper().replace("'", "’")
    titled = [n for n, (heads, _) in pages.items() if title in heads]
    share = {n: len(g & gr) / len(g) for n, (_, gr) in pages.items()}
    best = max(share, key=share.get)
    for n in titled:
        text = set().union(*(pages[i][1] for i in range(n - 4, n + 5) if i in pages))
        if len(g & text) / len(g) >= MIN_SHARE:
            return n
    return best if not titled and share[best] >= MIN_SHARE else None


def fix(base, overlay, cat, pages, sources):
    field, changed = BOOK_FIELD[cat], []
    by_slug = {e["slug"]: e for e in overlay}
    for e in base:
        if e.get("text_origin") != "official_en" or e.get("source") not in ("SRD", "PH") or e.get("book_id") in CORE:
            continue
        it = by_slug.get(e["slug"], {})
        before = (e.get(field), e.get("page_printed_en"))
        page = find_page(e, pages)
        book = "PH" if page else it["book_id_it"] if it.get("book_id_it") in NAMES else "SRD"
        e[field], e["book_id"] = NAMES[book], book
        if page:
            e["page_printed_en"] = page
            if "source_page" in e:
                e["source_page"] = str(page)
            if e.get("reference"):
                e["reference"] = f"p. {page}"
        else:
            for f in ("page_printed_en", "source_page", "reference"):
                e.pop(f, None)
        if it:
            it[field] = sources[book]["name_it"]
            it.pop("unverified_fields", None)
            if e.get("reference") and it.get("book_id_it") == book:
                it["reference"] = f"pag. {it['page_printed_it']}"
            else:
                it.pop("reference", None)
        changed.append((e["slug"], before, (NAMES[book], page)))
    return changed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="non scrive; esce con 1 se c'è da correggere")
    a = ap.parse_args(argv)
    pages, sources, total = read_phb(ROOT), load(ROOT / "data/sources.json"), 0
    for cat in BOOK_FIELD:
        paths = ROOT / f"data/{cat}.json", ROOT / f"data/i18n/it/{cat}.json"
        base, overlay = map(load, paths)
        changed = fix(base, overlay, cat, pages, sources)
        for slug, old, new in changed:
            print(f"{cat:8} {slug:28} {old} -> {new}")
        if changed and not a.check:
            save(paths[0], base)
            save(paths[1], overlay)
        total += len(changed)
    print(f"voci {'da correggere' if a.check else 'corrette'}: {total}")
    return 1 if a.check and total else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
