#!/usr/bin/env python3
"""Manuale italiano dell'overlay (Crowdin) che non è il libro della voce: correzione ripetibile.

La memoria di traduzione di Crowdin ha usato la stessa resa in libri diversi: gli incantesimi dello *Spell
Compendium* citati come «Perfetto Avventuriero, pag. 95», le voci di *Oriental Adventures* e *Tome and Blood*
come «Perfetto Arcanista». L'app mostra quel manuale e quella pagina nella riga IT della citazione.

Campo del manuale: `manual_name` negli incantesimi, `source_book` nelle altre categorie (data/i18n/it/*.json).
Il manuale dell'overlay è sbagliato se:
  - è diverso dal valore inglese (cioè è tradotto) e il catalogo (data/sources.json, data/book_name_map.json)
    lo riconosce;
  - non è nessuno dei libri della voce: `book_id`, `source` (se è una sigla del catalogo), il libro della
    citazione inglese (`manual_name`/`source_book` dei dati base, anche una ristampa) e l'edizione italiana
    `book_id_it` dell'overlay.
Correzione: il manuale diventa il nome italiano del libro giusto (`book_id_it`, poi il libro della citazione
inglese, poi `source`, poi `book_id`) se il catalogo ne ha uno diverso da quello inglese; altrimenti si toglie e
l'app mostra il nome del catalogo. La pagina italiana dell'overlay (`reference`) è del libro sbagliato e si toglie,
salvo che sia la `page_printed_it` dell'edizione italiana giusta. Non si inventa niente.
Non si toccano:
  - le voci con la pagina italiana confermata sull'OCR (`page_pdf_it`, scritta da
    scripts/build_pagine_incantesimi.py): restano nell'elenco per Crowdin;
  - i dubbi: voci di una raccolta (*Spell Compendium*) attribuite a un manuale italiano senza OCR nel repo
    (data/ocr/<sigla>): può essere la prima pubblicazione dell'incantesimo, e non si può smentire. Per i manuali
    con l'OCR la prova c'è: scripts/build_pagine_incantesimi.py cerca il titolo nel libro e, se c'è, scrive
    `book_id_it`, che è uno dei libri della voce.

I nomi italiani fuori catalogo (per esempio «Perfetto Mago» per *Complete Mage*) sono un'altra questione: non si
toccano.

L'import da Crowdin (scripts/crowdin_sync.py) applica la stessa correzione: Crowdin ha ancora i valori sbagliati.
L'elenco da correggere a mano su Crowdin lo scrive scripts/crowdin_dubbi.py (docs/crowdin-da-correggere.csv).

Uso:
    python scripts/fix_manuali_crowdin.py --check   # conta, non scrive; esce con 1 se c'è da correggere
    python scripts/fix_manuali_crowdin.py           # corregge e scrive (idempotente)
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NO_TRANSLATION = {"SC", "Ci"}  # sigle sbagliate in source (vedi HANDOFF.md, "Manuale di una voce")
COMPILATIONS = {"SpC"}  # raccolte di incantesimi usciti prima in altri manuali


def book_field(cat):
    return "manual_name" if cat == "spells" else "source_book"


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Books:
    """Catalogo dei manuali e regola del manuale italiano di una voce."""

    def __init__(self, root=ROOT):
        root = Path(root)
        src, names = root / "data/sources.json", root / "data/book_name_map.json"
        self.sources = _load(src) if src.exists() else {}
        self.catalog = prov.BookCatalog(self.sources, _load(names) if names.exists() else {})
        ocr = root / "data/ocr" if (root / "data/ocr").exists() else ROOT / "data/ocr"  # copie dei dati nei test
        self.read_it = {d.name for d in ocr.iterdir() if d.is_dir() and not d.name.startswith("_")}             if ocr.exists() else set()

    def own(self, entry, base, field):
        """Libri della voce, in ordine di preferenza per il nome italiano."""
        books = [entry.get("book_id_it"), self.catalog.find(base.get(field) or "") if base.get(field) else None]
        if base.get("source") in self.catalog.codes and base["source"] not in NO_TRANSLATION:
            books.append(base["source"])
        books.append(base.get("book_id"))
        return [b for b in dict.fromkeys(books) if b]

    def italian_name(self, code):
        s = self.sources.get(code, {})
        name = s.get("name_it")
        if not name or prov.BookCatalog._fold(name) == prov.BookCatalog._fold(s.get("name_en") or ""):
            return None
        return name

    def problem(self, cat, entry, base):
        """None se il manuale italiano dell'overlay va bene (o non si può giudicare), altrimenti un dizionario:
        field, value, book (libro citato), right (libro giusto), proposed (nome italiano o None = togliere),
        confirmed (pagina italiana confermata sull'OCR: non si tocca), doubt (motivo del dubbio: non si tocca)."""
        if not base or not self.sources:
            return None
        field = book_field(cat)
        value = entry.get(field)
        if not value or value == base.get(field):
            return None
        book = self.catalog.find(value)
        own = self.own(entry, base, field)
        if book is None or not own or book in own:
            return None
        doubt = ""
        if set(own) <= COMPILATIONS and book not in self.read_it:
            doubt = f"voce di una raccolta ({', '.join(own)}): {book} può essere la prima pubblicazione, senza OCR"
        return {"field": field, "value": value, "book": book, "right": own[0], "proposed": self.italian_name(own[0]),
                "confirmed": entry.get("page_pdf_it") is not None, "doubt": doubt}


def keeps_reference(entry, right):
    """La pagina dell'overlay resta solo se è quella stampata dell'edizione italiana giusta."""
    p = entry.get("page_printed_it")
    return bool(p) and entry.get("book_id_it") == right and entry.get("reference") == f"pag. {p}"


def fix_entry(cat, entry, base, books):
    """Corregge la voce dell'overlay sul posto. Restituisce il problema trovato (anche se non corretto) o None."""
    p = books.problem(cat, entry, base)
    if not p or p["confirmed"] or p["doubt"]:
        return p
    field = p["field"]
    dropped = {field}
    if p["proposed"]:
        entry[field] = p["proposed"]
    else:
        entry.pop(field)
    if "reference" in entry and not keeps_reference(entry, p["right"]):
        entry.pop("reference")
        dropped.add("reference")
    if "unverified_fields" in entry:
        left = [f for f in entry["unverified_fields"] if f not in dropped]
        if left:
            entry["unverified_fields"] = left
        else:
            entry.pop("unverified_fields")
    return p


def process(root=ROOT, write=False):
    """Corregge gli overlay (in memoria, o anche su disco con write=True). Restituisce i conteggi."""
    root = Path(root)
    books = Books(root)
    found, fixed, confirmed, doubts = Counter(), Counter(), [], []
    changed = 0
    for cat in prov.CATEGORIES:
        path = root / f"data/i18n/it/{cat}.json"
        if not path.exists():
            continue
        base = {e["slug"]: e for e in _load(root / f"data/{cat}.json")}
        text = path.read_text(encoding="utf-8")
        overlay = json.loads(text)
        for e in overlay:
            before = dict(e)
            p = fix_entry(cat, e, base.get(e["slug"]), books)
            if not p:
                continue
            key = (cat, p["book"], p["right"])
            found[key] += 1
            if p["confirmed"]:
                confirmed.append((cat, e["slug"], p["value"], p["right"]))
            elif p["doubt"]:
                doubts.append((cat, e["slug"], p["value"], e.get("reference") or "", p["doubt"]))
            elif e != before:
                fixed[key] += 1
                changed += 1
        if write and fixed and any(k[0] == cat for k in fixed):
            end = "\n" if text.endswith("\n") else ""
            new = json.dumps(overlay, indent=2, ensure_ascii=False) + end
            if new != text:
                with open(str(path) + ".tmp", "w", encoding="utf-8", newline="\n") as f:
                    f.write(new)
                Path(str(path) + ".tmp").replace(path)
    return {"found": found, "fixed": fixed, "confirmed": confirmed, "doubts": doubts, "changed": changed,
            "books": books}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="conta senza scrivere; esce con 1 se c'è da correggere")
    args = ap.parse_args()
    res = process(ROOT, write=not args.check)
    names = res["books"].sources
    print(f"{'categoria':9} {'manuale citato':30} {'libro della voce':34} {'voci':>5} {'corrette':>8}")
    for (cat, book, right), n in sorted(res["found"].items(), key=lambda x: (x[0][0], -x[1])):
        print(f"{cat:9} {names[book].get('name_it', book)[:30]:30} {right + ' ' + (res['books'].italian_name(right) or '(nessun nome italiano)'):34.34} "
              f"{n:>5} {res['fixed'][(cat, book, right)]:>8}")
    per_cat = Counter()
    for (cat, _, _), n in res["found"].items():
        per_cat[cat] += n
    print("per categoria:", dict(per_cat), "totale", sum(per_cat.values()))
    print(f"lasciate (pagina italiana confermata sull'OCR): {len(res['confirmed'])}")
    for c in res["confirmed"]:
        print("  ", *c)
    print(f"lasciate (dubbi): {len(res['doubts'])}")
    for c in res["doubts"]:
        print("  ", *c)
    verb = "da correggere" if args.check else "corrette"
    print(f"voci {verb}: {res['changed']}")
    if args.check and res["changed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
