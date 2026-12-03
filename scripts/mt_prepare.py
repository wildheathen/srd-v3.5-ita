#!/usr/bin/env python3
"""Sceglie le voci da tradurre e prepara l'ingresso per Colab (issue #32, tappa 4).

Una voce si traduce solo se l'italiano manca o è uguale all'inglese. Restano fuori le voci
revisionate da una persona e quelle con il testo ufficiale nell'SRD italiano.

Scrive: scripts/colab/inputs/mt_batch.jsonl, mt_terms.json   (ignorati da git, si rigenerano)
        docs/stima-traduzione-automatica.md                  stima del lavoro

Uso: python scripts/mt_prepare.py [--include-mixed] [--terms-only]
     --include-mixed: anche le voci il cui "italiano" è ancora in gran parte inglese
     --terms-only: riscrive solo mt_terms.json (per esempio con un glossario nuovo durante un lotto già partito)
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "colab")]
import mt_checks as mc  # noqa: E402
import mt_units  # noqa: E402

INPUTS = ROOT / "scripts" / "colab" / "inputs"
REPORT = ROOT / "docs" / "stima-traduzione-automatica.md"

# Misure della prova del 2026-12-02 (100 incantesimi, Gemma-4-31B QAT, A100 40 GB, 16 richieste in parallelo)
TOKEN_PER_CARATTERE = 40541 / 114934   # token prodotti per carattere inglese (spazi compattati)
TOKEN_AL_SECONDO = 40541 / 136
UNITA_ORA = 9.6

# Capitoli di regole che hanno il testo italiano ufficiale in sources/pdf-ita/
REGOLE_SRD_IT = {
    "regole-base-e-punteggi-abilita", "allineamento-e-descrizione", "trasporto-movimento-ed-esplorazione",
    "combattimento-i-basi", "combattimento-ii-movimento-e-azioni-speciali", "abilita-i", "abilita-ii",
    "abilita-speciali-e-condizioni",
}
# Manuali di cui si sta leggendo l'edizione italiana con l'OCR: il testo ufficiale arriverà
OCR_IN_ARRIVO = {"Complete Arcane", "Complete Adventurer", "Complete Divine", "Complete Warrior"}


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def overlay(cat):
    p = ROOT / "data" / "i18n" / "it" / f"{cat}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def official_slugs(cat):
    """Slug con il testo ufficiale nell'SRD italiano."""
    if cat == "rules":
        return REGOLE_SRD_IT
    if cat == "spells":
        import build_official_glossary as bg
        import parse_srd_spells_it as s
        base = {e["slug"]: e for e in load("data/spells.json")}
        it_map = {e["name"].strip().upper(): e["slug"] for e in overlay("spells") if e.get("name", "").strip()}
        out = set()
        for f in sorted(s.SOURCES_DIR.glob("incantesimi_*.html")):
            for sp in s.extract_spells_from_html(f):
                n = sp["name_it"].strip().upper()
                if n in bg.SPELL_SKIP:
                    continue
                slug = bg.SPELL_NAMES.get(n) or s.find_slug_for_spell(n, it_map, it_map, base)
                if slug in base:
                    out.add(slug)
        return out
    if cat == "feats":
        import parse_srd_feats_it as s
        base, ov = load("data/feats.json"), overlay("feats")
        bm, m, out = {e["slug"]: e for e in base}, s.build_it_to_slug_map(base, ov), set()
        for f in sorted(s.SOURCES_DIR.glob("talent*.html")):
            for x in s.extract_feats_from_html(f):
                slug = s.find_slug_for_feat(x, m, bm)
                if slug in bm:
                    out.add(slug)
        return out
    return set()


def load_terms():
    with open(ROOT / "data" / "glossary_official.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    named = []
    for cat in ["spells", "feats", "classes", "races", "skills"]:
        it = {e["slug"]: e.get("name") for e in overlay(cat)}
        named += [(e["name"], it.get(e["slug"]), mc.TIPI_CATEGORIA[cat]) for e in load(f"data/{cat}.json")]
    return mc.build_terms(rows, named)


def context(entry, base):
    return mc.strip_html(base.get("desc_html") or base.get("benefit") or "")[:300]


def prepare(include_mixed=False):
    batch, excl = [], {}
    for cat in mc.CAMPI:
        base = load(f"data/{cat}.json")
        bm = {}
        for e in base:
            bm.setdefault(e["slug"], e)
        sel, ex = mc.select(cat, base, overlay(cat), official_slugs(cat), include_mixed)
        for e in sel:
            e["contesto"] = context(e, bm[e["slug"]])
        batch += sel
        excl[cat] = ex
    return batch, excl


def stats(batch):
    rows = {}
    for e in batch:
        r = rows.setdefault(e["category"], {"voci": 0, "nomi": 0, "testi": 0, "campi": 0, "caratteri": 0, "pezzi": 0,
                                            "unita": {}, "ocr": 0})
        r["voci"] += 1
        r["ocr"] += e.get("source_book") in OCR_IN_ARRIVO
        r["testi"] += bool(set(e["fields"]) - {"name"})
        for f, v in e["fields"].items():
            if f == "name":
                r["nomi"] += 1
                continue
            prot, items = mt_units.protect(mc.compact(v))
            r["campi"] += 1
            r["caratteri"] += len(prot)
            r["pezzi"] += len(mc.split_html(prot))
            for u in mt_units.unverified(items):
                r["unita"][u] = r["unita"].get(u, 0) + 1
    for r in rows.values():
        r["token"] = round(r["caratteri"] * TOKEN_PER_CARATTERE)
    return rows


NOMI = {"spells": "Incantesimi", "feats": "Talenti", "skills": "Abilità", "classes": "Classi", "races": "Razze",
        "monsters": "Mostri", "equipment": "Equipaggiamento", "rules": "Regole"}


def it_num(n):
    return f"{n:,}".replace(",", ".")


def it_dec(x):
    return f"{x:.1f}".replace(".", ",")


def write_report(rows, excl, n_terms, include_mixed):
    tot = {k: sum(r[k] for r in rows.values()) for k in ["voci", "nomi", "testi", "campi", "caratteri", "pezzi", "token", "ocr"]}
    ore = tot["token"] / TOKEN_AL_SECONDO / 3600
    n_ex = lambda c, k: len(excl[c].get(k, []))
    L = ["# Stima della traduzione automatica", "",
         f"File generato da `scripts/mt_prepare.py` il {date.today().isoformat()}: non modificarlo a mano.", "",
         "## In breve", "",
         f"- Voci da tradurre: **{it_num(tot['voci'])}**, di cui {it_num(tot['testi'])} con almeno un testo.",
         f"- Testo inglese: **{it_num(tot['caratteri'])} caratteri**, divisi in {it_num(tot['pezzi'])} richieste.",
         f"- Token da produrre: **circa {it_dec(tot["token"] / 1e6)} milioni**.",
         f"- Tempo: **circa {it_dec(ore)} ore** su A100 40 GB, cioè **circa {ore * UNITA_ORA:.0f} unità** di calcolo.", "",
         "Il tempo è una stima, non una misura. Si basa sulla velocità della prova "
         f"({TOKEN_AL_SECONDO:.0f} token al secondo con 16 richieste in parallelo). Il lotto ne usa 32. "
         "Non sono contati i nomi (poche parole ciascuno), i secondi tentativi e l'avvio del modello (255 secondi nella prova). "
         "Il rapporto tra caratteri e token viene da 100 incantesimi: le tabelle possono costare di più.", "",
         "## Per categoria", "",
         "| Categoria | Voci | Nomi | Voci con testo | Caratteri | Richieste | Token (stima) | Manuale in OCR italiano |",
         "|---|---|---|---|---|---|---|---|"]
    for c, r in rows.items():
        L.append(f"| {NOMI[c]} | {it_num(r['voci'])} | {it_num(r['nomi'])} | {it_num(r['testi'])} | {it_num(r['caratteri'])} "
                 f"| {it_num(r['pezzi'])} | {it_num(r['token'])} | {it_num(r['ocr'])} |")
    L.append(f"| **Totale** | **{it_num(tot['voci'])}** | **{it_num(tot['nomi'])}** | **{it_num(tot['testi'])}** | "
             f"**{it_num(tot['caratteri'])}** | **{it_num(tot['pezzi'])}** | **{it_num(tot['token'])}** | **{it_num(tot['ocr'])}** |")
    L += ["", "L'ultima colonna conta le voci di manuali che stiamo già leggendo in italiano con l'OCR (i \"Perfetto...\"). "
          "Per queste arriverà il testo ufficiale: si possono saltare con `--skip-books`.", "",
          "## Cosa resta fuori, e perché", "",
          "| Categoria | Testo ufficiale nell'SRD italiano | Testo misto | Revisionate da una persona | Slug doppi |", "|---|---|---|---|---|"]
    for c in excl:
        L.append(f"| {NOMI[c]} | {n_ex(c, 'testo_ufficiale_srd')} | {n_ex(c, 'misto')} | {n_ex(c, 'revisionata')} | {n_ex(c, 'slug_doppio')} |")
    L += ["", "- **Testo ufficiale:** l'overlay ha ancora l'inglese, ma l'SRD italiano ha il testo. Va copiato da lì, non tradotto.",
          "- **Testo misto:** l'overlay è diverso dall'inglese ma in gran parte ancora inglese (spesso solo le etichette). "
          + ("In questa stima sono **incluse**." if include_mixed else "In questa stima sono **escluse**; si includono con `--include-mixed`."), "",
          "## Unità di misura da verificare sul manuale", "",
          "Solo i piedi vengono convertiti (1 piede = 0,3 m). Le altre unità restano come in inglese, con il nome italiano, "
          "e il campo riceve un avviso. Numero di campi che le contengono:", "", "| Unità | Campi |", "|---|---|"]
    un = {}
    for r in rows.values():
        for u, n in r["unita"].items():
            un[u] = un.get(u, 0) + n
    L += [f"| {u} | {it_num(n)} |" for u, n in sorted(un.items(), key=lambda x: -x[1])]
    L += ["", "### Che cosa fa l'SRD italiano", "",
          "Confronto a mano tra incantesimi inglesi e SRD italiano. Sono **indizi, non regole fissate**: "
          "vanno confermati sul Manuale del Giocatore stampato.", "",
          "| Unità | Esempi nell'SRD italiano | Regola che sembra usata |", "|---|---|---|",
          "| libbra | 5 -> 2,5 kg (*Consecrate*); 100 -> 50 kg (*Levitate*); 2.000 -> 1.000 kg (*Interposing Hand*) | 1 libbra = 0,5 kg |",
          "| miglio | 1 -> 1,5 km (*Alarm*); 5 -> 7,5 km (*Helping Hand*); 500 -> 750 km (*Plane Shift*) | 1 miglio = 1,5 km |",
          "| pollice | 1 -> 2,5 cm (*Message*, *Arcane Eye*); 3 -> 7,5 cm (*Repel Wood*) | 1 pollice = 2,5 cm |",
          "| piede cubo | 1 -> 27 dm3 (*Stone Shape*); 10 -> 270 dm3 (*Fabricate*) | 1 piede cubo = 27 dm3 |",
          "| piede quadrato | 5 -> 0,45 m2 (*Web*); 30 -> 2,7 m2 (*Arcane Lock*) | 1 piede quadrato = 0,09 m2 |",
          "| gallone | 1 -> 3,7 litri, ma 8 -> 30 litri e 2 -> 9 litri | non coerente: decidere |",
          "| iarda, oncia, gradi Fahrenheit | nessun esempio sufficiente | da cercare sul manuale |", "",
          "Quando una regola è confermata si scrive il fattore in `scripts/colab/mt_units.py` e si rilancia `mt_apply.py`. "
          "Non serve ritradurre.", "",
          f"Termini passati al modello: {it_num(n_terms)}.", ""]
    REPORT.write_text("\n".join(L), encoding="utf-8", newline="\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--include-mixed", action="store_true")
    ap.add_argument("--terms-only", action="store_true", help="riscrive solo mt_terms.json")
    a = ap.parse_args()
    terms = load_terms()
    INPUTS.mkdir(exist_ok=True)
    if a.terms_only:
        (INPUTS / "mt_terms.json").write_text(json.dumps(terms, ensure_ascii=False, indent=0), encoding="utf-8")
        print("termini", len(terms), "ambigui", sum(bool(t.get("ambiguo")) for t in terms.values()))
        return
    batch, excl = prepare(a.include_mixed)
    with open(INPUTS / "mt_batch.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for e in batch:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    (INPUTS / "mt_terms.json").write_text(json.dumps(terms, ensure_ascii=False, indent=0), encoding="utf-8")
    rows = stats(batch)
    write_report(rows, excl, len(terms), a.include_mixed)
    for c, r in rows.items():
        print(c, {k: v for k, v in r.items() if k != "unita"}, {k: len(v) for k, v in excl[c].items()})
    print("totale voci", len(batch), "caratteri", sum(r["caratteri"] for r in rows.values()),
          "token stimati", sum(r["token"] for r in rows.values()), "termini", len(terms))


if __name__ == "__main__":
    main()
