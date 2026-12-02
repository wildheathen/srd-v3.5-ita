"""Prepara in locale i dati di ingresso per la prova su Colab (solo dati già pubblici del repo).

Uscita in scripts/colab/inputs/ (ignorata da git, si rigenera):
- translate_sample.jsonl  campione di incantesimi: testo EN + testo IT ufficiale dell'SRD italiano
- terms.json              termini EN->IT (glossario Crowdin + nomi IT già noti)
- embed_corpus.jsonl      incantesimi e talenti per la prova degli embedding
- embed_queries.json      domande di prova con la voce attesa
- overlay_check.json      confronto tra l'overlay IT "ocr" e il testo dell'SRD italiano

Uso: python scripts/colab/prepare_inputs.py [--n 100] [--seed 42]
"""
import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from html import unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import parse_srd_spells_it as srdit  # noqa: E402

OUT = HERE / "inputs"


def load(p):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def strip_html(s):
    s = re.sub(r"<br\s*/?>|</p>", "\n", s or "")
    s = re.sub(r"<[^>]+>", "", s)
    s = unescape(s)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", s)).strip()


def trigram_f(a, b):
    """F-score sui trigrammi di caratteri (minuscolo): misura semplice di somiglianza del testo."""
    a, b = a.lower(), b.lower()
    A = Counter(a[i:i + 3] for i in range(len(a) - 2))
    B = Counter(b[i:i + 3] for i in range(len(b) - 2))
    c = sum((A & B).values())
    p, r = c / max(1, sum(A.values())), c / max(1, sum(B.values()))
    return 2 * p * r / max(1e-9, p + r)


def srd_it_spells(base_map, overlay):
    it_to_slug = {e["name"].strip().upper(): e["slug"] for e in overlay if e.get("name", "").strip()}
    out = {}
    for f in sorted(srdit.SOURCES_DIR.glob("incantesimi_*.html")):
        for sp in srdit.extract_spells_from_html(f):
            slug = srdit.find_slug_for_spell(sp["name_it"], it_to_slug, it_to_slug, base_map)
            if slug and slug in base_map and sp["desc_only"]:
                out[slug] = sp
    return out


def build_terms():
    terms = {}
    with open(ROOT / "data" / "glossary_crowdin.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            en, it = r["Term"].strip(), r["Term (IT)"].strip()
            if en and it and en.lower() != it.lower():
                terms[en] = it
    for cat in ["spells", "feats", "classes", "races", "skills"]:
        it = {e["slug"]: e.get("name") for e in load(f"data/i18n/it/{cat}.json")}
        for e in load(f"data/{cat}.json"):
            n_it = (it.get(e["slug"]) or "").strip()
            if n_it and n_it.lower() != e["name"].strip().lower():
                terms.setdefault(e["name"].strip(), n_it)
    return terms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    base = load("data/spells.json")
    base_map = {e["slug"]: e for e in base}
    overlay = load("data/i18n/it/spells.json")
    ov_map = {e["slug"]: e for e in overlay}
    srd = srd_it_spells(base_map, overlay)
    print(f"SRD italiano: {len(srd)} incantesimi abbinati a uno slug inglese")

    # Coppie EN / IT ufficiale, scartando quelle con lunghezze troppo diverse (abbinamento o testo sbagliato)
    pairs, skipped = [], 0
    for slug, sp in srd.items():
        en_txt = strip_html(base_map[slug].get("desc_html"))
        it_txt = strip_html(sp["desc_only"])
        ratio = len(it_txt) / max(1, len(en_txt))
        if not (0.8 <= ratio <= 1.6) or len(en_txt) < 150:
            skipped += 1
            continue
        pairs.append({
            "slug": slug,
            "name_en": base_map[slug]["name"],
            "name_it_ref": sp["name_it"],
            "source_en": base_map[slug].get("source"),
            "en_html": base_map[slug]["desc_html"].strip(),
            "it_ref_text": it_txt,
        })
    print(f"coppie valide {len(pairs)}, scartate {skipped} (rapporto lunghezze fuori da 0,8-1,6 o testo corto)")
    random.Random(a.seed).shuffle(pairs)
    sample = sorted(pairs[: a.n], key=lambda p: p["slug"])
    with open(OUT / "translate_sample.jsonl", "w", encoding="utf-8") as f:
        for p in sample:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    terms = build_terms()
    (OUT / "terms.json").write_text(json.dumps(terms, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"termini EN->IT: {len(terms)}")

    # Controllo: il testo dell'overlay marcato "ocr" coincide con l'SRD italiano?
    sims = []
    for slug, sp in srd.items():
        ov = ov_map.get(slug, {})
        if ov.get("translation_source") == "ocr" and ov.get("desc_html"):
            r = trigram_f(strip_html(ov["desc_html"]), strip_html(sp["desc_only"]))
            sims.append({"slug": slug, "somiglianza": round(r, 3)})
    sims.sort(key=lambda x: x["somiglianza"])
    vals = [s["somiglianza"] for s in sims]
    summary = {
        "confrontati": len(vals),
        "mediana": vals[len(vals) // 2] if vals else None,
        "metrica": "F-score trigrammi di caratteri",
        "sotto_0_5": sum(v < 0.5 for v in vals),
        "sopra_0_9": sum(v > 0.9 for v in vals),
        "voci": sims,
    }
    (OUT / "overlay_check.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"overlay 'ocr' vs SRD IT: {summary['confrontati']} voci, mediana somiglianza {summary['mediana']}, "
          f"<0,5: {summary['sotto_0_5']}, >0,9: {summary['sopra_0_9']}")

    # Corpus embedding: incantesimi + talenti, nome EN, nome IT, inizio della descrizione EN
    ov_feats = {e["slug"]: e for e in load("data/i18n/it/feats.json")}
    corpus = []
    for cat, items, ov in [("spell", base, ov_map), ("feat", load("data/feats.json"), ov_feats)]:
        for e in items:
            name_it = (ov.get(e["slug"], {}).get("name") or "").strip()
            body = strip_html(e.get("desc_html") or e.get("benefit") or "")[:600]
            text = f"{e['name']}" + (f" / {name_it}" if name_it and name_it != e["name"] else "") + f". {body}"
            corpus.append({"id": e["slug"], "cat": cat, "text": text})
    with open(OUT / "embed_corpus.jsonl", "w", encoding="utf-8") as f:
        for c in corpus:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    queries = json.loads((HERE / "embed_queries.json").read_text(encoding="utf-8"))
    ids = {c["id"] for c in corpus}
    missing = [s for q in queries for s in q["expect"] if s not in ids]
    if missing:
        sys.exit(f"slug attesi assenti dal corpus: {missing}")
    (OUT / "embed_queries.json").write_text(json.dumps(queries, ensure_ascii=False), encoding="utf-8")
    print(f"corpus embedding: {len(corpus)} voci, domande: {len(queries)}")


if __name__ == "__main__":
    main()
