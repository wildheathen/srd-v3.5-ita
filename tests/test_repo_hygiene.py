"""Controlli sul contenuto del repository (decisione dell'autore, issue #32):
i PDF dei manuali e le immagini delle pagine non entrano mai nel repository; i testi estratti sì."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIETATI = (".pdf", ".djvu", ".jp2", ".cbz", ".cbr", ".epub")
IMMAGINI = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff")


def tracked_files():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [l for l in out.splitlines() if l.strip()]


def test_nessun_pdf_o_libro_nel_repository():
    bad = [f for f in tracked_files() if f.lower().endswith(VIETATI)]
    assert not bad, f"File di manuali nel repository (vanno su Drive): {bad}"


def test_nessuna_immagine_di_pagina_nei_dati():
    bad = [f for f in tracked_files() if f.lower().endswith(IMMAGINI) and f.startswith(("data/", "sources/"))]
    assert not bad, f"Immagini di pagine nel repository: {bad}"


def test_nessun_file_enorme():
    big = []
    for f in tracked_files():
        p = ROOT / f
        if p.is_file() and p.stat().st_size > 50 * 1024 * 1024:
            big.append((f, p.stat().st_size))
    assert not big, f"File oltre 50 MB: {big}"


def test_pagine_lette_ben_formate():
    """Ogni pagina in data/ocr e data/text-en è JSON con i campi minimi."""
    errors = []
    for folder in ("ocr", "text-en"):
        root = ROOT / "data" / folder
        if not root.exists():
            continue
        for f in root.glob("*/p*.json"):
            if f.parent.name.startswith("_"):
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                errors.append(f"{f}: {e}")
                continue
            for k in ("book_id", "page_pdf", "language", "text_raw"):
                if k not in d:
                    errors.append(f"{f}: manca {k}")
    assert not errors, errors[:20]
