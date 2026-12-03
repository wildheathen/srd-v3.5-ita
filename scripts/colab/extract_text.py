"""Estrae il testo dei PDF digitali (senza OCR): un .json per pagina, stesso schema dell'OCR.

Numero di pagina stampato: dal file page_numbers.json di archive.org se c'è, altrimenti dalla prima o
dall'ultima riga della pagina quando è un numero isolato.

Uso: python extract_text.py <pdf> <cartella_uscita> --book-id SpC [--page-numbers file.json]
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path

import pymupdf


def printed_from_text(text):
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    for l in lines[:2] + lines[-2:]:
        if re.fullmatch(r"\d{1,3}", l):
            return int(l)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("out")
    ap.add_argument("--book-id", required=True)
    ap.add_argument("--page-numbers")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pn = {}
    if a.page_numbers and Path(a.page_numbers).exists():
        for p in json.loads(Path(a.page_numbers).read_text(encoding="utf-8"))["pages"]:
            if p.get("pageNumber"):
                pn[p["leafNum"]] = p["pageNumber"]
    doc = pymupdf.open(a.pdf)
    for i, page in enumerate(doc):
        text = page.get_text()  # ordine del documento: nei PDF digitali rispetta le colonne (sort=True le mescola)
        printed = pn.get(i) or printed_from_text(text)
        rec = {"book_id": a.book_id, "page_pdf": i, "page_printed": int(printed) if str(printed).isdigit() else printed,
               "language": "en", "engine": f"pymupdf {pymupdf.__version__}", "date": date.today().isoformat(),
               "text_raw": text}
        (out / f"p{i:03d}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(a.book_id, doc.page_count, "pagine")


if __name__ == "__main__":
    main()
