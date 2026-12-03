#!/usr/bin/env python3
"""Elenco delle traduzioni da correggere a mano su Crowdin: pagine "pag. N" e nomi di manuali. Non tocca Crowdin.

La memoria di traduzione di Crowdin ha usato la stessa resa in libri diversi: "p. 11" è diventato "pag. 106"
ovunque, "Oriental Adventures" è diventato "Perfetto Arcanista". L'elenco dice cosa c'è ora e, dove nel repo c'è
una prova, qual è il valore giusto.

Scrive docs/crowdin-da-correggere.csv. Uso: python scripts/crowdin_dubbi.py
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov  # noqa: E402
from migrate_provenance import load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/crowdin-da-correggere.csv"
HEADER = ["problema", "file", "chiave", "inglese", "italiano_ora", "italiano_giusto", "prova"]
WRONG_PAGE = "pagina sbagliata"
DOUBTFUL_PAGE = "pagina senza prova"
WRONG_BOOK = "manuale di un altro libro"


def page_problem(entry, base):
    """(problema, valore giusto, prova) per il campo reference, oppure None."""
    m = re.fullmatch(r"pag\. (\d+)", entry.get("reference") or "")
    if not m:
        return None
    known = entry.get("page_printed_it")
    if known:
        return None if int(m[1]) == known else (WRONG_PAGE, f"pag. {known}", f"5clone.com, {entry['book_id_it']}")
    if base.get("reference") == entry["reference"]:  # scritto già così nei dati inglesi: non viene da Crowdin
        return None
    return DOUBTFUL_PAGE, "", ""


def book_problem(entry, base, field, catalog, names):
    value = entry.get(field)
    if not value or value == base.get(field):
        return None
    book = catalog.find(value)
    if book in (None, base.get("book_id"), entry.get("book_id_it")) or not base.get("book_id"):
        return None
    right = entry.get("book_id_it") or base["book_id"]
    return WRONG_BOOK, names.get(right, {}).get("name_it") or base.get(field), f"libro della voce: {right}"


def collect(root):
    sources = load(root / "data/sources.json")
    catalog = prov.BookCatalog(sources, load(root / "data/book_name_map.json"))
    rows = []
    for cat in prov.CATEGORIES:
        base = {e["slug"]: e for e in load(root / f"data/{cat}.json")}
        field = "manual_name" if cat == "spells" else "source_book"
        for e in load(root / f"data/i18n/it/{cat}.json"):
            b = base[e["slug"]]
            for f, problem in (("reference", page_problem(e, b)), (field, book_problem(e, b, field, catalog, sources))):
                if problem:
                    rows.append([problem[0], cat, f"{e['slug']}.{f}", b.get(f) or "", e[f], *problem[1:]])
    return sorted(rows)


def main():
    rows = collect(ROOT)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(rows)
    for (problem, cat), n in sorted(Counter((r[0], r[1]) for r in rows).items()):
        print(f"{problem:28} {cat:9} {n}")
    print("righe:", len(rows), "->", OUT.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
