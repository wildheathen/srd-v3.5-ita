#!/usr/bin/env python3
"""Quanto cambia la pre-sostituzione dei nomi ufficiali sul lotto di traduzione (issue #32, tappa 4).

Legge scripts/colab/inputs/mt_batch.jsonl e mt_terms.json (da scripts/mt_prepare.py) e applica
mt_checks.presubstitute a ogni campo di testo come fa translate_batch.py, senza chiamare il modello.
Conta voci, campi e sostituzioni per regola e per tipo; segna le sostituzioni a rischio di falso positivo
e ne stampa un campione da guardare a mano.

Uso: python scripts/mt_presub_report.py [--sample 15] [--seed 1] [--json out.json]
"""
import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts" / "colab")]
import mt_checks as mc  # noqa: E402
import mt_units  # noqa: E402

INPUTS = ROOT / "scripts" / "colab" / "inputs"


def risk(sub, term):
    """Motivo per cui una sostituzione potrebbe essere sbagliata, o None."""
    if sub["regola"] == "sigla":
        return None
    single = re.fullmatch(r"\w+", sub["en"]) is not None
    if sub["regola"] == "maiuscole" and single:
        return "maiuscole_una_parola"
    if sub["regola"] == "corsivo" and len(re.findall(r"\w+", re.sub(r"<[^>]+>", " ", sub["contesto"]))) > 14 \
            and not re.search(r",", sub["contesto"]):
        return "corsivo_in_una_frase"
    if sub["regola"] == "corsivo" and term.get("tipo") not in ("spell", None):
        return "corsivo_non_incantesimo"
    if single and sub["en"].lower() in mc.AMBIGUI:
        return "parola_comune"
    return None


def plurals(html, index):
    """Nomi presenti solo al plurale ("constructs", "fireballs"): non si sostituiscono, restano al modello."""
    text = mc.strip_html(html)
    n = 0
    for m in re.finditer(r"\w+", text):
        for en in index.first.get(mc.no_accents(m.group(0)).lower(), ()):
            t = index.terms[en]
            if t.get("tipo") not in mc.TIPI_PRESOSTITUZIONE or t.get("ambiguo"):
                continue
            if re.compile(index.pattern(en).pattern[:-len(r"(?!\w)")] + r"e?s(?!\w)", re.I).match(text, m.start()):
                n += 1
                break
    return n


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=str(INPUTS))
    ap.add_argument("--sample", type=int, default=15)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--json", default="")
    ap.add_argument("--from-all", action="store_true", help="campione da tutte le sostituzioni, non solo a rischio")
    a = ap.parse_args()
    inp = Path(a.inputs)
    terms = json.loads((inp / "mt_terms.json").read_text(encoding="utf-8"))
    index = mc.TermIndex(terms)
    entries = [json.loads(x) for x in (inp / "mt_batch.jsonl").read_text(encoding="utf-8").splitlines() if x]
    voci, voci_nomi, campi, campi_con = Counter(), Counter(), 0, 0
    per_regola, per_tipo, rischi, plur = Counter(), Counter(), Counter(), 0
    rischiose, tutte = [], []
    for e in entries:
        any_sub = any_name = False
        for f, v in e["fields"].items():
            if f == "name":
                continue
            campi += 1
            prot = mt_units.protect(mc.compact(v))[0]
            _, subs = index.presubstitute(prot)
            plur += plurals(prot, index)
            if subs:
                campi_con += 1
                any_sub = True
            for s in subs:
                term = index.terms.get(s["en"], {})
                per_regola[s["regola"]] += 1
                per_tipo[term.get("tipo", "sigla") if s["regola"] != "sigla" else "sigla"] += 1
                any_name |= s["regola"] != "sigla"
                r = risk(s, term)
                item = {**s, "voce": f"{e['category']}/{e['slug']}", "campo": f, "rischio": r}
                tutte.append(item)
                if r:
                    rischi[r] += 1
                    rischiose.append(item)
        voci[e["category"]] += any_sub
        voci_nomi[e["category"]] += any_name
    print(f"voci {len(entries)}, campi di testo {campi}, campi con almeno una sostituzione {campi_con}")
    print(f"voci con almeno una sostituzione {sum(voci.values())} (solo nomi, senza sigle: {sum(voci_nomi.values())})")
    print("  per categoria:", dict(voci), "| solo nomi:", dict(voci_nomi))
    print(f"sostituzioni {sum(per_regola.values())}: per regola {dict(per_regola)}")
    print("  per tipo:", dict(per_tipo))
    print(f"a rischio di falso positivo {sum(rischi.values())}: {dict(rischi)}")
    print(f"nomi trovati solo al plurale (non sostituiti) {plur}")
    rnd = random.Random(a.seed)
    pool = tutte if a.from_all else rischiose
    sample = rnd.sample(pool, min(a.sample, len(pool)))
    print(f"\ncampione di {len(sample)} sostituzioni" + ("" if a.from_all else " a rischio") + ":")
    for i, s in enumerate(sample, 1):
        ctx = re.sub(r"\s+", " ", s["contesto"])
        print(f"{i:2}. [{s['rischio'] or '-'}, {s['regola']}] {s['voce']}.{s['campo']}: {s['testo']!r} -> {s['it']!r}\n    …{ctx}…")
    if a.json:
        Path(a.json).write_text(json.dumps({"rischiose": rischiose, "campione": sample,
                                            "tutte_per_regola": dict(per_regola)}, ensure_ascii=False, indent=1),
                                encoding="utf-8")


if __name__ == "__main__":
    main()
