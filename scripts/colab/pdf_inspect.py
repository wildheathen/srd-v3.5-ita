"""Analizza i PDF di una cartella: testo vero, OCR già presente o solo immagini?

Per ogni PDF: pagine, programma che l'ha prodotto, caratteri di testo per pagina (mediana),
pagine con immagine a pagina intera (scansione), testo invisibile (strato OCR, render mode 3)
e un campione di testo da una pagina centrale.

Uso: python pdf_inspect.py <cartella> [--out risultati.json] [--sample-page 40]
"""
import argparse
import json
import statistics
from pathlib import Path

import pymupdf


def inspect(path, sample_page):
    doc = pymupdf.open(path)
    n = doc.page_count
    idx = sorted(set(list(range(0, n, max(1, n // 20)))[:20]))  # ~20 pagine sparse
    chars, scans, invisible = [], 0, 0
    for i in idx:
        p = doc[i]
        t = p.get_text()
        chars.append(len(t.strip()))
        area = p.rect.width * p.rect.height
        for im in p.get_image_info():
            b = pymupdf.Rect(im["bbox"])
            if b.width * b.height > 0.8 * area:
                scans += 1
                break
        # render mode 3 = testo invisibile, tipico degli strati OCR sopra una scansione
        for b in p.get_texttrace()[:200]:
            if b.get("type") == 3 or b.get("opacity", 1) == 0:
                invisible += 1
                break
    sp = min(sample_page, n - 1)
    return {
        "file": Path(path).name,
        "pagine": n,
        "producer": doc.metadata.get("producer"),
        "creator": doc.metadata.get("creator"),
        "pagine_campionate": len(idx),
        "caratteri_mediana": int(statistics.median(chars)) if chars else 0,
        "pagine_scansione": scans,
        "pagine_testo_invisibile": invisible,
        "campione_pagina": sp,
        "campione": doc[sp].get_text()[:1500],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out")
    ap.add_argument("--sample-page", type=int, default=40)
    a = ap.parse_args()
    res = []
    for f in sorted(Path(a.folder).glob("*.pdf")):
        try:
            r = inspect(f, a.sample_page)
        except Exception as e:
            r = {"file": f.name, "errore": str(e)}
        res.append(r)
        print({k: v for k, v in r.items() if k != "campione"}, flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
