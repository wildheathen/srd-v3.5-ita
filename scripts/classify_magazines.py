"""Classifica i numeri di Dragon e Dungeon per edizione di D&D leggendo il testo delle prime pagine.

Cerca diciture tipiche (es. "3rd Edition", "v.3.5", "d20 System", "AD&D", "THAC0", "4th Edition") con pdftotext.
Se il PDF non ha testo, l'edizione si deduce dal numero (date di passaggio note) e si segna come "dedotta".
Uscita: data/magazines-catalog.json (solo metadati, i PDF restano fuori dal repo).

Uso: python scripts/classify_magazines.py <cartella_con_i_pdf> [--pages 20]
"""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDFTOTEXT = shutil.which("pdftotext") or r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"

MARKERS = {
    "2e": [r"\bAD&D\b", r"Advanced Dungeons\s*&\s*Dragons", r"\b2nd Edition\b", r"\bSecond Edition\b", r"\bTHAC0\b"],
    "3.0": [r"\b3rd Edition\b", r"\bThird Edition\b", r"\bD&D 3E\b", r"\b3E\b"],
    "3.5": [r"\bv\.?\s?3\.5\b", r"\b3\.5 (?:edition|rules|update|revision)\b", r"\bD&D 3\.5\b"],
    "d20": [r"\bd20 System\b"],  # "d20" da solo è il dado e compare anche nella 4e
    "4e": [r"\b4th Edition\b", r"\bFourth Edition\b", r"\b4E\b", r"\bD&D 4E\b"],
}
# Primo numero di ogni edizione. Confini VERIFICATI sulle copertine il 2026-12-02:
# Dragon #273 (lug 2000) 2e con anteprime "Countdown to 3rd Edition", #274 (ago 2000) "The NEW D&D Game!";
# Dragon #359 (set 2007) ultimo cartaceo 3.5, #360 digitale 4e; Dungeon #81 (lug/ago 2000) 2e, #82 3e; Dungeon #151 digitale 4e.
# Il passaggio 3.0 -> 3.5 (Dragon ~#310, Dungeon ~#101, estate 2003) è indicativo e non cambia la scelta di tenere.
FIRST = {"Dragon": [(274, "3.0"), (310, "3.5"), (360, "4e")], "Dungeon": [(82, "3.0"), (101, "3.5"), (151, "4e")]}


def deduced(mag, num):
    ed = "2e"
    for start, e in FIRST[mag]:
        if num >= start:
            ed = e
    return ed


def classify(pdf, pages):
    r = subprocess.run([PDFTOTEXT, "-f", "1", "-l", str(pages), "-enc", "UTF-8", str(pdf), "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = r.stdout
    counts = {k: sum(len(re.findall(p, text, re.I if k != "4e" else 0)) for p in pats) for k, pats in MARKERS.items()}
    return len(text.strip()), counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--pages", type=int, default=20)
    a = ap.parse_args()
    out = []
    for pdf in sorted(Path(a.folder).rglob("*.pdf")):
        m = re.search(r"(Dragon|Dungeon).*?#\s*0*(\d+)", pdf.name)
        if not m:
            continue
        mag, num = m.group(1), int(m.group(2))
        chars, c = classify(pdf, a.pages)
        ed = deduced(mag, num)
        how = "per numero, confini verificati sulle copertine"
        third = c["3.0"] + c["3.5"] + c["d20"]
        hint = ("4e" if c["4e"] >= 2 and c["4e"] > third else "3.x" if third > c["2e"] else "2e" if c["2e"] else None) if chars >= 500 else None
        agrees = hint is None or hint == ("3.x" if ed.startswith("3") else ed)
        out.append({"rivista": mag, "numero": num, "file": pdf.name, "dimensione": pdf.stat().st_size,
                    "caratteri_testo": chars, "diciture": c, "indizio_testo": hint, "edizione": ed, "come": how,
                    "testo_coerente": agrees, "tenere": ed.startswith("3")})
        print(f"{mag} #{num}: {ed} ({how}) {c}", flush=True)
    dest = ROOT / "data" / "magazines-catalog.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    keep = [o for o in out if o["tenere"]]
    print(f"{len(out)} numeri, da tenere (3.0/3.5): {len(keep)}, testo non coerente (da guardare): "
          f"{[(o['rivista'], o['numero']) for o in out if not o['testo_coerente']]}")


if __name__ == "__main__":
    main()
