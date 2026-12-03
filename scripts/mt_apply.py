#!/usr/bin/env python3
"""Applica i risultati della traduzione automatica (issue #32, tappa 4).

Scrive solo in file separati, mai in data/i18n/it/ né in data/i18n/crowdin/:
- data/i18n/it-machine/<categoria>.json   overlay con text_origin = machine_from_en
- data/crowdin-suggestions/it/<categoria>.json   suggerimenti per Crowdin, nel formato {"slug.campo": "testo"}

Prima di scrivere un campo controlla di nuovo che l'italiano manchi ancora: un testo ufficiale o
approvato arrivato nel frattempo vince sempre. Le misure si ricalcolano dai segnaposto.

Uso: python scripts/mt_apply.py [--results colab-out/out/translate_batch] [--dry-run] [--no-crowdin]
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "colab")]
import mt_checks as mc  # noqa: E402
import mt_units  # noqa: E402
from translate_batch import source_hash  # noqa: E402

# Con questi problemi il testo è inutilizzabile: il campo resta fuori dall'overlay.
BLOCCANTI = {"vuota", "troncata", "segnaposto_inventato", "nome_non_valido", "tag_blocco", "misura_mancante", "righe"}
META = ["text_origin", "translated_from", "translation_model", "translation_date"]


def read_json(p, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def write_json(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def final_field(field, en_value, index=None, name=False):
    """Valore finale di un campo e problemi, con le regole attuali e senza ritradurre.

    Le misure si ricalcolano con mt_units. Nei testi le sigle inglesi delle capacità diventano quelle italiane
    ((Su) -> (Sop), (Ex) -> (Str), (Sp) -> (Mag)) e i controlli si rifanno da capo (mc.recheck): un termine
    mancante che la correzione sistema non resta segnalato. Con index i termini obbligatori sono quelli del
    glossario di oggi; senza, quelli già segnalati.
    """
    if name:
        text, problems = mt_units.restore(field["it_ph"], field["misure"])
        keep = [p for p in field["problemi"] if p["tipo"] not in {"misura_mancante", "misura_ripetuta", "segnaposto_inventato"}]
        problems = keep + problems
    else:
        text, problems = mc.recheck(field, mc.as_text(en_value), index)
    value = text
    if isinstance(en_value, list):
        value = [x.strip() for x in text.strip().split("\n")]
        if len(value) != len(en_value):
            problems.append({"tipo": "righe", "dettaglio": f"{len(en_value)} attese, {len(value)} trovate"})
    return value, problems, mc.unit_warnings(field["misure"])


def apply_category(cat, base, official_overlay, machine, results, official=(), index=None):
    """Ritorna (nuovo overlay automatico, conteggi). Non modifica gli argomenti. index: mc.TermIndex o None."""
    bm, om = {}, {}
    for e in base:
        bm.setdefault(e["slug"], e)
    for e in official_overlay:
        om.setdefault(e["slug"], e)
    out = {e["slug"]: dict(e) for e in machine}
    n = Counter()
    for rec in results:
        slug = rec["slug"]
        b, it, prev = bm.get(slug), om.get(slug, {}), out.get(slug, {})
        if b is None:
            n["slug_sconosciuto"] += 1
            continue
        if it.get("reviewed") is True or prev.get("reviewed") is True:
            n["gia_revisionata"] += 1
            continue
        entry = {"slug": slug}
        flags = []
        for f, field in rec["campi"].items():
            if f not in mc.CAMPI[cat]:
                n["campo_non_ammesso"] += 1
            elif field["hash_sorgente"] != source_hash(mc.as_text(b.get(f))):
                n["inglese_cambiato"] += 1
            elif f != "name" and slug in official:
                n["testo_ufficiale"] += 1
            elif not mc.needs_translation(b.get(f), it.get(f)) and not mc.is_mixed(b.get(f), it.get(f)):
                n["gia_tradotto"] += 1
            else:
                value, problems, warns = final_field(field, b.get(f), index, f == "name")
                if f == "name" and mc.norm(value) == mc.norm(b.get(f)):
                    n["nome_uguale"] += 1
                elif any(p["tipo"] in BLOCCANTI for p in problems):
                    n["scartato"] += 1
                else:
                    entry[f] = value
                    flags += [f"{f}: {p['tipo']}" + (f" ({p['dettaglio']})" if p["dettaglio"] else "")
                              for p in problems + warns]
                    n["applicato"] += 1
                    n["da_rivedere"] += bool(problems)
        if len(entry) == 1:
            continue
        entry.update({k: rec[k] for k in META})
        entry["reviewed"] = False
        if flags:
            entry["review_flags"] = flags
        out[slug] = entry
    # un testo ufficiale arrivato dopo toglie quello automatico
    for slug in list(out):
        b, it = bm.get(slug), om.get(slug, {})
        for f in mc.CAMPI[cat]:
            if f in out[slug] and (b is None or not (mc.needs_translation(b.get(f), it.get(f)) or mc.is_mixed(b.get(f), it.get(f)))
                                   or (f != "name" and slug in official)):
                del out[slug][f]
                n["tolto_per_ufficiale"] += 1
        if not any(f in out[slug] for f in mc.CAMPI[cat]):
            del out[slug]
    return [out[s] for s in sorted(out)], n


def crowdin_flat(cat, machine, crowdin_en, crowdin_it):
    """Suggerimenti: solo chiavi che esistono su Crowdin e che non hanno già una traduzione vera."""
    flat = {}
    for e in machine:
        for f in mc.CAMPI[cat]:
            key = f"{e['slug']}.{f}"
            if f in e and key in crowdin_en and mc.needs_translation(crowdin_en[key], crowdin_it.get(key)):
                flat[key] = mc.as_text(e[f])
    return flat


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(ROOT / "colab-out" / "out" / "translate_batch"))
    ap.add_argument("--dry-run", action="store_true", help="mostra i numeri senza scrivere")
    ap.add_argument("--no-crowdin", action="store_true")
    a = ap.parse_args()
    from mt_prepare import load_terms, official_slugs
    index = mc.TermIndex(load_terms())
    i18n = ROOT / "data" / "i18n"
    for cat in mc.CAMPI:
        files = sorted((Path(a.results) / cat).glob("*.json"))
        mpath = i18n / "it-machine" / f"{cat}.json"
        if not files and not mpath.exists():
            continue
        results = [json.loads(p.read_text(encoding="utf-8")) for p in files]
        new, n = apply_category(cat, read_json(ROOT / "data" / f"{cat}.json"), read_json(i18n / "it" / f"{cat}.json", []),
                                read_json(mpath, []), results, official_slugs(cat), index)
        flat = {} if a.no_crowdin else crowdin_flat(cat, new, read_json(i18n / "crowdin" / "en" / f"{cat}.json", {}),
                                                    read_json(i18n / "crowdin" / "it" / f"{cat}.json", {}))
        print(f"{cat}: risultati {len(results)}, voci nell'overlay automatico {len(new)}, "
              f"suggerimenti Crowdin {len(flat)}, {dict(n)}")
        if not a.dry_run:
            write_json(mpath, new)
            if not a.no_crowdin:
                write_json(ROOT / "data" / "crowdin-suggestions" / "it" / f"{cat}.json", flat)


if __name__ == "__main__":
    main()
