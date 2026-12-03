"""Porta nel repository le pagine lette su Colab (OCR o testo dei PDF digitali) e aggiorna i registri.

Legge <sorgente>/<libro>/pNNN.json (formato di scripts/colab/ocr_batch.py), ricalcola i flag con il
controllo attuale (scripts/colab/ocr_checks.py: le tabelle non contano come ripetizioni) e scrive:
  - <dest>/<libro>/pNNN.json e .md   (data/ocr per l'italiano, data/text-en per l'inglese)
  - data/ocr-progress/<libro><suffisso>.json   (registro per pagina, senza testi)
Le pagine già rivedute (stato rivista_auto/verificata o con text_reviewed) non si sovrascrivono.

Uso:
  python scripts/import_ocr.py <sorgente> --lang it                       -> data/ocr/, registro <libro>.json
  python scripts/import_ocr.py <sorgente> --lang en                       -> data/text-en/, registro <libro>.en.json
  python scripts/import_ocr.py <sorgente> --lang en --books CD,CS --dry-run
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "colab"))
from ocr_checks import flags_for  # noqa: E402

DATA = ROOT / "data"
PROTECTED = {"rivista_auto", "verificata"}


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def dump(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def is_protected(page):
    return page.get("stato") in PROTECTED or bool(page.get("text_reviewed"))


def import_book(src_dir, book, lang, dest_root, registry_path, sources, dry):
    dest = dest_root / book
    stats = {"pagine": 0, "scritte": 0, "protette": 0, "problemi_prima": 0, "problemi_dopo": 0}
    entries = []
    for f in sorted(src_dir.glob("p*.json")):
        rec = load(f)
        if rec.get("book_id") != book or f.name != f"p{rec.get('page_pdf', -1):03d}.json":
            raise SystemExit(f"{f}: book_id/page_pdf non corrispondono al percorso")
        stats["pagine"] += 1
        stats["problemi_prima"] += rec.get("stato") == "problema"
        if rec.get("model"):  # letta da un modello: si ricontrolla
            flags = flags_for(rec.get("text_raw") or "", rec.get("finish_reason"), rec.get("error"))
        else:  # testo estratto da un PDF digitale (engine pymupdf): niente loop possibili, solo pagine vuote
            flags = [] if (rec.get("text_raw") or "").strip() else ["vuota"]
        rec["flags"] = flags
        rec["stato"] = "problema" if flags else "letta"
        rec["language"] = lang
        stats["problemi_dopo"] += bool(flags)
        out = dest / f.name
        if out.exists() and is_protected(load(out)):
            stats["protette"] += 1
            continue
        entries.append(rec)
        if not dry:
            dest.mkdir(parents=True, exist_ok=True)
            dump(out, rec)
            (dest / f"p{rec['page_pdf']:03d}.md").write_text(rec.get("text_raw") or "", encoding="utf-8", newline="\n")
        stats["scritte"] += 1

    reg = load(registry_path) if registry_path.exists() else {"book_id": book, "language": lang, "pages": []}
    names = sources.get(book, {})
    if names.get("name_it") and "book_it" not in reg:
        reg["book_it"] = names["name_it"]
    if names.get("name_en") and "book_en" not in reg:
        reg["book_en"] = names["name_en"]
    by_page = {p["page_pdf"]: p for p in reg["pages"]}
    for rec in entries:
        old = by_page.get(rec["page_pdf"], {})
        if old.get("stato") in PROTECTED:
            continue
        new = {"page_pdf": rec["page_pdf"], "page_printed": rec.get("page_printed"),
               "page_printed_verificato": bool(old.get("page_printed_verificato")) and old.get("page_printed") == rec.get("page_printed"),
               "stato": rec["stato"], "modello": rec.get("model") or rec.get("engine"), "data": rec["date"]}
        if rec["flags"]:
            new["note"] = "flag: " + ", ".join(rec["flags"])
        by_page[rec["page_pdf"]] = new
    reg["pages"] = [by_page[k] for k in sorted(by_page)]
    if not dry:
        dump(registry_path, reg)
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="cartella con <libro>/pNNN.json")
    ap.add_argument("--lang", required=True, choices=["it", "en"])
    ap.add_argument("--books", default="", help="sigle separate da virgole (predefinito: tutte)")
    ap.add_argument("--dest", default="", help="predefinito: data/ocr (it) o data/text-en (en)")
    ap.add_argument("--registry-suffix", default=None, help="predefinito: '' (it) o '.en' (en)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    src = Path(a.source)
    dest_root = Path(a.dest) if a.dest else DATA / ("ocr" if a.lang == "it" else "text-en")
    suffix = a.registry_suffix if a.registry_suffix is not None else ("" if a.lang == "it" else ".en")
    sources = load(DATA / "sources.json")
    wanted = {b.strip() for b in a.books.split(",") if b.strip()}
    books = sorted(d.name for d in src.iterdir() if d.is_dir() and not d.name.startswith("_") and (not wanted or d.name in wanted))
    if not books:
        raise SystemExit(f"nessun libro in {src}")
    for book in books:
        if book not in sources:
            print(f"ATTENZIONE: {book} non è in data/sources.json")
        reg = DATA / "ocr-progress" / f"{book}{suffix}.json"
        s = import_book(src / book, book, a.lang, dest_root, reg, sources, a.dry_run)
        print(f"{book}: {s['pagine']} pagine, scritte {s['scritte']}, protette {s['protette']}, "
              f"problemi {s['problemi_prima']} -> {s['problemi_dopo']} (controllo attuale)"
              + (" [prova, nulla scritto]" if a.dry_run else ""))


if __name__ == "__main__":
    main()
