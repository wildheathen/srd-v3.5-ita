"""Rende in PNG le pagine campione elencate in pages.json.

Le immagini non vanno mai nel repository: la cartella di uscita deve stare fuori dal repo
(sul PC) oppure sulla VM Colab.

Uso: python render_pages.py <cartella_pdf> <cartella_uscita> [--long-edge 2400]
"""
import argparse
import json
from pathlib import Path

import fitz  # PyMuPDF

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--long-edge", type=int, default=2400, help="pixel sul lato lungo")
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for p in json.loads((HERE / "pages.json").read_text(encoding="utf-8")):
        doc = fitz.open(Path(a.pdf_dir) / p["pdf"])
        page = doc[p["page_pdf"]]
        # Lato lungo fisso in pixel: le pagine dei PDF hanno dimensioni fisiche diverse (anche molto piccole)
        zoom = a.long_edge / max(page.rect.width, page.rect.height)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        name = f"{p['book_id']}_p{p['page_pdf']:03d}.png"
        pix.save(out / name)
        print(f"{name}: {pix.width}x{pix.height}, pagine nel PDF {doc.page_count}, testo nel PDF {len(page.get_text().strip())} caratteri")


if __name__ == "__main__":
    main()
