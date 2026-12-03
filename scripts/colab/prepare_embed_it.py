"""Ingressi per la prova degli embedding con sole domande in italiano.

- inputs/embed_queries_it.json: copia di embed_queries_it.json (90 domande di giocatore, voci attese verificate)
- inputs/embed_corpus_it.jsonl: stesse voci di embed_corpus.jsonl, ma con il testo che il connettore mostrerà:
  nome italiano (inglese) e descrizione italiana dove l'overlay ha testo italiano o misto, altrimenti quella inglese.
Uso: python scripts/colab/prepare_embed_it.py   (dopo prepare_inputs.py)
"""
import json
import re
import sys
from html import unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = HERE / "inputs"


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", unescape(s)).strip()


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main():
    corpus = [json.loads(l) for l in (OUT / "embed_corpus.jsonl").read_text(encoding="utf-8").splitlines() if l]
    base = {("spell", e["slug"]): e for e in load("data/spells.json")}
    base.update({("feat", e["slug"]): e for e in load("data/feats.json")})
    ov = {("spell", e["slug"]): e for e in load("data/i18n/it/spells.json")}
    ov.update({("feat", e["slug"]): e for e in load("data/i18n/it/feats.json")})
    n_it = 0
    with open(OUT / "embed_corpus_it.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for c in corpus:
            key = (c["cat"], c["id"])
            b, o = base[key], ov.get(key, {})
            name_it = (o.get("name") or "").strip()
            italian = o.get("language") in ("it", "mixed")
            src = o if italian else b
            body = strip_html(src.get("desc_html") or src.get("benefit") or b.get("desc_html") or b.get("benefit") or "")[:600]
            n_it += italian
            name = f"{name_it} ({b['name']})" if name_it and name_it != b["name"] else b["name"]
            f.write(json.dumps({"id": c["id"], "cat": c["cat"], "text": f"{name}. {body}"}, ensure_ascii=False) + "\n")
    queries = json.loads((HERE / "embed_queries_it.json").read_text(encoding="utf-8"))
    ids = {c["id"] for c in corpus}
    missing = [s for q in queries for s in q["expect"] if s not in ids]
    if missing:
        sys.exit(f"slug attesi assenti dal corpus: {missing}")
    (OUT / "embed_queries_it.json").write_text(json.dumps(queries, ensure_ascii=False), encoding="utf-8")
    print(f"corpus italiano: {len(corpus)} voci, {n_it} con testo italiano; domande: {len(queries)}")


if __name__ == "__main__":
    main()
