"""scripts/import_ocr.py: ricalcolo dei flag, pagine protette, registro."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "colab"))
import import_ocr  # noqa: E402
from ocr_checks import repeated  # noqa: E402

TABLE = "| Livello | Bonus |\n|---|---|\n" + "| +2 | +2 |\n" * 12
LOOP = "\n".join(["Il ladro magico usa la sua capacità per ingannare chiunque."] * 6)


def page(book, i, text, stato="problema", flags=("ripetizioni",)):
    return {"book_id": book, "page_pdf": i, "page_printed": i + 1, "language": "it", "model": "m", "engine": "vllm",
            "date": "2026-12-02", "stato": stato, "flags": list(flags), "finish_reason": "stop", "error": None,
            "text_raw": text}


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def test_tabelle_non_sono_ripetizioni_ma_i_loop_si():
    assert not repeated(TABLE)
    assert repeated(LOOP)


def test_campi_degli_incantesimi_non_sono_ripetizioni():
    spells = "\n\n".join(f"### Incantesimo {i}\n**Raggio di azione:** Personale\n**Tempo di lancio:** 1 azione standard\n"
                         f"Descrizione diversa numero {i} dell'incantesimo." for i in range(6))
    assert not repeated(spells)
    # un campo con testo lungo ripetuto è ancora un loop del modello
    assert repeated("\n".join(["**Effetto:** il bersaglio subisce danni da fuoco e viene respinto lontano dal punto di impatto."] * 6))


def test_import_ricalcola_flag_e_aggiorna_registro(tmp_path):
    src, dest, reg = tmp_path / "src", tmp_path / "dest", tmp_path / "reg" / "XX.json"
    write(src / "XX" / "p000.json", page("XX", 0, TABLE))
    write(src / "XX" / "p001.json", page("XX", 1, LOOP))
    reg.parent.mkdir()
    write(reg, {"book_id": "XX", "language": "it", "pages": [
        {"page_pdf": 0, "page_printed": 1, "page_printed_verificato": True, "stato": "letta"}]})
    s = import_ocr.import_book(src / "XX", "XX", "it", dest, reg, {"XX": {"name_it": "Libro"}}, dry=False)
    assert (s["pagine"], s["scritte"], s["problemi_prima"], s["problemi_dopo"]) == (2, 2, 2, 1)
    p0 = json.loads((dest / "XX" / "p000.json").read_text(encoding="utf-8"))
    assert (p0["stato"], p0["flags"]) == ("letta", [])
    assert (dest / "XX" / "p001.md").read_text(encoding="utf-8") == LOOP
    r = json.loads(reg.read_text(encoding="utf-8"))
    assert r["book_it"] == "Libro"
    assert [(p["page_pdf"], p["stato"]) for p in r["pages"]] == [(0, "letta"), (1, "problema")]
    assert r["pages"][0]["page_printed_verificato"] is True
    assert r["pages"][1]["note"] == "flag: ripetizioni"


def test_pagine_rivedute_non_si_sovrascrivono(tmp_path):
    src, dest, reg = tmp_path / "src", tmp_path / "dest", tmp_path / "XX.json"
    write(src / "XX" / "p000.json", page("XX", 0, "nuovo testo"))
    reviewed = page("XX", 0, "vecchio", stato="verificata", flags=())
    write(dest / "XX" / "p000.json", reviewed)
    s = import_ocr.import_book(src / "XX", "XX", "it", dest, reg, {}, dry=False)
    assert (s["scritte"], s["protette"]) == (0, 1)
    assert json.loads((dest / "XX" / "p000.json").read_text(encoding="utf-8"))["text_raw"] == "vecchio"


def test_testo_digitale_non_si_controlla_per_ripetizioni(tmp_path):
    src, dest, reg = tmp_path / "src", tmp_path / "dest", tmp_path / "XX.en.json"
    digital = {"book_id": "XX", "page_pdf": 0, "page_printed": 1, "language": "en", "engine": "pymupdf 2.2",
               "date": "2026-12-02", "text_raw": LOOP}
    write(src / "XX" / "p000.json", digital)
    write(src / "XX" / "p001.json", {**digital, "page_pdf": 1, "text_raw": "  "})
    import_ocr.import_book(src / "XX", "XX", "en", dest, reg, {}, dry=False)
    r = json.loads(reg.read_text(encoding="utf-8"))
    assert [(p["stato"], p["modello"]) for p in r["pages"]] == [("letta", "pymupdf 2.2"), ("problema", "pymupdf 2.2")]


def test_prova_non_scrive_nulla(tmp_path):
    src, dest, reg = tmp_path / "src", tmp_path / "dest", tmp_path / "XX.json"
    write(src / "XX" / "p000.json", page("XX", 0, "testo"))
    import_ocr.import_book(src / "XX", "XX", "it", dest, reg, {}, dry=True)
    assert not dest.exists() and not reg.exists()
