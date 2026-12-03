#!/usr/bin/env python3
"""Valorizza i campi di provenienza nei dati (issue #32, tappa 2). Idempotente: si può rilanciare.

Aggiunge solo campi nuovi e non tocca quelli esistenti. Lingua e origine si ricalcolano a ogni giro,
tranne le origini dichiarate (machine_from_en, community). Libri e pagine già presenti restano. Dove
non c'è una prova nel repo il campo manca o vale 'unknown'.

Prove usate:
  - testo inglese ufficiale: ritrovato parola per parola in sources/srd, sotto il titolo della voce
  - testo italiano ufficiale: lo stesso in sources/pdf-ita (mai se translation_source = 'ocr')
  - pagina inglese: source_page, altrimenti reference "p. N"
  - pagina italiana: 5clone.com, solo se tutte le righe con quel nome inglese danno lo stesso libro
    e la stessa pagina. Il "pag. N" degli overlay non basta: in molti casi viene dalla memoria di
    traduzione di Crowdin, che sostituisce "p. 11" con lo stesso "pag. 106" in libri diversi.

Uso:
  python scripts/migrate_provenance.py            # applica
  python scripts/migrate_provenance.py --check    # non scrive; esce con 1 se c'è da migrare
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov  # noqa: E402
from parse_srd_feats_it import IT_NAME_TO_SLUG  # noqa: E402

# titoli dell'SRD italiano diversi dal nome nell'overlay (Cleave: "Incalzare" contro "Fendente")
SRD_TITLES = {}
for _title, _slug in IT_NAME_TO_SLUG.items():
    SRD_TITLES.setdefault(_slug, []).append(_title)

# file di 5clone per categoria, con i nomi delle colonne di libro e pagina
FIVECLONE = {
    "spells": ("sources/contrib/5clone_spells_raw.json", "manual_name", "page"),
    "feats": ("data/5clone/feats_it.json", "source_book_it", "source_page_it"),
    "classes": ("data/5clone/classes_it.json", "source_book_it", "source_page_it"),
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def page_number(value, pattern=r"\d+"):
    m = re.fullmatch(pattern, str(value or "").strip())
    n = int(re.search(r"\d+", m.group()).group()) if m else 0
    return n or None


def name_key(name):
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower())


def italian_pages(root, cat, catalog):
    """nome inglese -> (libro, pagina) italiani, solo dove 5clone dà una risposta sola."""
    if cat not in FIVECLONE:
        return {}
    rel, book_key, page_key = FIVECLONE[cat]
    found = {}
    for row in load(root / rel):
        citation = (catalog.find(row.get(book_key)), page_number(row.get(page_key)))
        found.setdefault(name_key(row.get("name_en")), set()).add(citation)
    return {k: c for k, cs in found.items() if len(cs) == 1 for c in cs if all(c)}


def migrate_base(entry, cat, catalog, srd):
    entry.setdefault("language", "en")
    if entry.get("text_origin") not in prov.DECLARED:
        text = " ".join(plain for f in prov.MAIN_TEXT[cat] if (plain := prov.plain(entry.get(f))))
        if cat == "rules":  # il nome è in italiano: si confronta con il file da cui viene la pagina
            official = srd.has_file_text(text, entry.get("source_file") or "")
        else:
            official = srd.has_entry(text, [entry.get("name")], family=cat == "monsters")
        entry["text_origin"] = "official_en" if official else "unknown"

    # Il libro si ricava dal nome: le sigle in 'source' sono ambigue ("SC" è Spell Compendium negli
    # incantesimi, Sunless Citadel nel catalogo). 'source' vale solo se il nome manca.
    name = entry.get("source_book") or entry.get("manual_name")
    book = catalog.find(name) if name else (entry.get("source") if entry.get("source") in catalog.codes else None)
    if book:
        entry.setdefault("book_id", book)
        page = page_number(entry.get("source_page")) or page_number(entry.get("reference"), r"p\. \d+")
        if page and entry["book_id"] == book:  # mai la pagina di un libro sul libro dichiarato
            entry.setdefault("page_printed_en", page)


def migrate_overlay(entry, base, cat, srd_it, pages):
    titles = [entry.get("name")] + (SRD_TITLES.get(entry["slug"], []) if cat == "feats" else [])
    ocr = entry.get("translation_source") == "ocr"
    prov.set_text_provenance(entry, base, cat, lambda text: not ocr and srd_it.has_entry(text, titles, majority=True))

    citation = pages.get(name_key(base.get("name")))
    if citation and "page_printed_it" not in entry and entry.get("book_id_it", citation[0]) == citation[0]:
        entry["book_id_it"], entry["page_printed_it"] = citation


def save(path, data):
    newline = "\n" if path.read_bytes().endswith(b"\n") else ""
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + newline).encode("utf-8"))


def migrate(root, write=True):
    """Migra data/ sotto root. Restituisce i file cambiati e i conteggi per categoria."""
    root = Path(root)
    data = root / "data"
    catalog = prov.BookCatalog(load(data / "sources.json"), load(data / "book_name_map.json"))
    srd, srd_it = prov.Corpus(root / "sources/srd"), prov.Corpus(root / "sources/pdf-ita")
    report = {"changed": [], "base": {}, "overlay": {}, "pages": {}}

    for cat in prov.CATEGORIES:
        base_path, overlay_path = data / f"{cat}.json", data / "i18n/it" / f"{cat}.json"
        base, overlay = load(base_path), load(overlay_path)
        before = json.dumps(base), json.dumps(overlay)
        names = Counter(name_key(e.get("name")) for e in base)
        pages = {k: v for k, v in italian_pages(root, cat, catalog).items() if names[k] == 1}

        for e in base:
            migrate_base(e, cat, catalog, srd)
        by_slug = {e["slug"]: e for e in base}
        for e in overlay:
            migrate_overlay(e, by_slug.get(e["slug"], {}), cat, srd_it, pages)

        for path, entries, old in ((base_path, base, before[0]), (overlay_path, overlay, before[1])):
            if json.dumps(entries) != old:
                report["changed"].append(path.relative_to(root).as_posix())
                if write:
                    save(path, entries)

        report["base"][cat] = dict(Counter(e["text_origin"] for e in base))
        report["overlay"][cat] = dict(Counter(
            e.get("text_origin") or ("fallback_en" if e.get("language") == "en" else "senza_testo") for e in overlay))
        report["pages"][cat] = {
            "voci": len(base),
            "libro_en": sum("book_id" in e for e in base),
            "pagina_en": sum("page_printed_en" in e for e in base),
            "pagina_it": sum("page_printed_it" in e for e in overlay),
        }
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=Path(__file__).resolve().parent.parent, type=Path)
    ap.add_argument("--check", action="store_true", help="non scrive; esce con 1 se c'è da migrare")
    a = ap.parse_args(argv)
    rep = migrate(a.root, write=not a.check)
    for part in ("base", "overlay", "pages"):
        for cat, counts in rep[part].items():
            print(f"{part:8} {cat:9} {counts}")
    print(("Da migrare: " if a.check else "File cambiati: ") + (", ".join(rep["changed"]) or "nessuno"))
    return 1 if a.check and rep["changed"] else 0


if __name__ == "__main__":
    sys.exit(main())
