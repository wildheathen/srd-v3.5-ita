#!/usr/bin/env python3
"""Elenco delle traduzioni da correggere a mano su Crowdin: pagine "pag. N" e nomi di manuali. Non tocca Crowdin.

La memoria di traduzione di Crowdin ha usato la stessa resa in libri diversi: "p. 11" è diventato "pag. 106"
ovunque, "Oriental Adventures" è diventato "Perfetto Arcanista". L'elenco dice cosa c'è ora su Crowdin
(data/i18n/crowdin/it) e, dove nel repo c'è una prova, qual è il valore giusto. Il manuale di un altro libro si
riconosce con la regola di scripts/fix_manuali_crowdin.py, che lo corregge già nell'overlay e all'import; la pagina
citata con quel manuale ("pagina di un altro libro") va tolta. Stesso script per i livelli degli incantesimi con una
classe o un dominio di un'altra voce ("Chierico 8, Furia 7"). Valore giusto vuoto = togliere la traduzione.

Scrive docs/crowdin-da-correggere.csv. Uso: python scripts/crowdin_dubbi.py
"""

import csv
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov  # noqa: E402
from fix_manuali_crowdin import Books, book_field  # noqa: E402
from migrate_provenance import load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/crowdin-da-correggere.csv"
HEADER = ["problema", "file", "chiave", "inglese", "italiano_ora", "italiano_giusto", "prova"]
WRONG_PAGE = "pagina sbagliata"
DOUBTFUL_PAGE = "pagina senza prova"
WRONG_BOOK = "manuale di un altro libro"
OTHER_BOOK_PAGE = "pagina di un altro libro"
WRONG_LEVEL = "livello con una classe di un'altra voce"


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


def book_problem(entry, base, cat, books):
    """(problema, valore giusto, prova) per il manuale italiano di un altro libro, con la regola di
    fix_manuali_crowdin.py (che corregge l'overlay e l'import, non Crowdin). I dubbi non entrano."""
    p = books.problem(cat, entry, base)
    if not p or p["doubt"]:
        return None
    why = f"libro della voce: {p['right']}"
    if p["confirmed"]:
        why += f", pagina italiana confermata sull'OCR ({entry.get('book_id_it')} pag. {entry.get('page_printed_it')})"
    if not p["proposed"]:
        why += "; nessun nome italiano nel catalogo: togliere la traduzione"
    return WRONG_BOOK, p["proposed"] or base.get(p["field"]) or "", why


def other_book_page(entry, base, right):
    """La pagina citata con il manuale di un altro libro è di quel libro: si toglie (o diventa quella stampata
    dell'edizione italiana giusta, se c'è)."""
    ref = entry.get("reference")
    if not ref or ref == base.get("reference"):  # non tradotta
        return None
    p = entry.get("page_printed_it")
    if p and entry.get("book_id_it") == right:
        return None if ref == f"pag. {p}" else (OTHER_BOOK_PAGE, f"pag. {p}", f"pagina italiana di {right}")
    return OTHER_BOOK_PAGE, "", "pagina del manuale sbagliato: togliere la traduzione"


def crowdin_values(root, cat):
    """{slug: {campo: valore}} come sono su Crowdin (data/i18n/crowdin/it), None se il file non c'è."""
    path = root / f"data/i18n/crowdin/it/{cat}.json"
    if not path.exists():
        return None
    out = {}
    for key, value in load(path).items():
        slug, _, field = key.partition(".")
        out.setdefault(slug, {})[field] = value
    return out


def collect(root):
    """Righe dell'elenco. I valori sono quelli di Crowdin (l'overlay ha già le correzioni di
    fix_manuali_crowdin.py), i dati della voce (book_id_it, page_printed_it...) quelli dell'overlay."""
    root = Path(root)
    books = Books(root)
    rows = []
    for cat in prov.CATEGORIES:
        base = {e["slug"]: e for e in load(root / f"data/{cat}.json")}
        field = book_field(cat)
        crowdin = crowdin_values(root, cat)
        for e in load(root / f"data/i18n/it/{cat}.json"):
            b = base[e["slug"]]
            if crowdin is not None:
                e = {k: v for k, v in e.items() if k not in (field, "reference", "level")} | crowdin.get(e["slug"], {})
            wrong = book_problem(e, b, cat, books)
            problems = [(field, wrong)]
            if wrong:
                problems.append(("reference", other_book_page(e, b, books.problem(cat, e, b)["right"])))
            else:
                problems.append(("reference", page_problem(e, b)))
            if cat == "spells":
                lp = books.level_problem(e, b)
                if lp:
                    why = "non dato da 5clone.com né dal livello inglese: " + ", ".join(lp["extra"])
                    if not lp["proposed"]:
                        why += "; manca una classe del livello inglese: togliere la traduzione"
                    problems.append(("level", (WRONG_LEVEL, lp["proposed"] or "", why)))
            for f, problem in problems:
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
