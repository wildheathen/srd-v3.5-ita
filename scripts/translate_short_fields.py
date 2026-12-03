#!/usr/bin/env python3
"""Traduce i valori brevi dei campi (gittata, durata, tiro salvezza, tipo dei mostri...) negli overlay italiani.

Issue #39. Niente modello: regole fisse in scripts/short_fields.py. Per ogni valore:
1. se l'SRD italiano (sources/pdf-ita/10-incantesimi) ha quel campo sotto il titolo dell'incantesimo, e il valore
   regge i controlli (stessi numeri, stesse parole chiave, niente pezzi di descrizione), si usa quello:
   field_origin = official_it;
2. altrimenti la traduzione con le regole: field_origin = deterministic_from_en;
3. altrimenti il valore resta inglese e finisce nell'elenco dei non coperti.

I campi già presenti nell'overlay senza field_origin (scritti a mano o da Crowdin) non si toccano.
Si può rilanciare: i valori scritti da qui (quelli in field_origin) si ricalcolano ogni volta.

Uso:
  python scripts/translate_short_fields.py           # scrive overlay e rapporto
  python scripts/translate_short_fields.py --check   # solo i conteggi, non scrive niente
"""

import argparse
import csv
import glob
import html
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import short_fields as sf  # noqa: E402
from parse_srd_spells_it import IT_NAME_TO_SLUG  # noqa: E402

DATA = ROOT / "data"
REPORT = ROOT / "docs" / "campi-brevi-copertura.md"
UNCOVERED = ROOT / "docs" / "campi-brevi-non-coperti.csv"

FIELDS = {"spells": sf.SPELL_FIELDS, "monsters": sf.MONSTER_FIELDS}
TRANSLATE = {"spells": sf.translate_spell_field, "monsters": sf.translate_monster_field}
OFFICIAL, DETERMINISTIC = "official_it", "deterministic_from_en"

# etichette dei campi nell'SRD italiano
_IT_LABELS = {"Componenti": "components", "Tempo di lancio": "casting_time", "Raggio di azione": "range",
              "Bersaglio": "target_area_effect", "Bersagli": "target_area_effect", "Area": "target_area_effect",
              "Effetto": "target_area_effect", "Durata": "duration", "Tiro salvezza": "saving_throw",
              "Resistenza agli incantesimi": "spell_resistance"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def name_key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[’'`]", "'", s)
    return " ".join(re.sub(r"[^A-Z0-9' ]", " ", s).split())


# ── Valori dell'SRD italiano ────────────────────────────────────────────────────

def official_blocks(root=ROOT):
    """[(titolo, {etichetta: [valori]})] dagli HTML dell'SRD italiano."""
    out = []
    for fp in sorted(glob.glob(str(root / "sources" / "pdf-ita" / "10-incantesimi" / "*.html"))):
        text = Path(fp).read_text(encoding="utf-8")
        for block in re.findall(r'<div class="spell-block">(.*?)</div>', text, re.S):
            h = re.search(r"<h3>(.*?)</h3>", block)
            if not h:
                continue
            fields = defaultdict(list)
            for m in re.finditer(r'<p class="field"><b>(.*?)</b>(.*?)</p>', block, re.S):
                label = re.sub(r"<[^>]+>", "", m.group(1)).strip().rstrip(":").strip()
                fields[label].append(sf.clean(m.group(2)))
            out.append((html.unescape(h.group(1)).strip(), fields))
    return out


def official_spell_fields(overlay, root=ROOT):
    """{slug: {campo: valore italiano}}. Solo titoli che portano a un solo incantesimo, e campi con un solo valore."""
    by_name = defaultdict(set)
    for e in overlay:
        if e.get("name"):
            by_name[name_key(e["name"])].add(e["slug"])
    out = {}
    for title, fields in official_blocks(root):
        slugs = {IT_NAME_TO_SLUG[title.upper()]} if title.upper() in IT_NAME_TO_SLUG else by_name.get(name_key(title), set())
        if len(slugs) != 1:
            continue
        values = defaultdict(list)
        for label, vals in fields.items():
            if label in _IT_LABELS:
                values[_IT_LABELS[label]] += vals
        out[next(iter(slugs))] = {f: v[0] for f, v in values.items() if len(v) == 1}
    return out


# parole che devono esserci (o mancare) insieme nel valore inglese e in quello italiano
_MARKERS = [
    (r"see text", r"vedi testo"), (r"harmless", r"innocu"), (r"\bobject", r"oggett"), (r"\(D\)", r"\(I\)"),
    (r"\byes\b", r"\bsì\b"), (r"\bno\b", r"\bno\b"), (r"\bnone\b", r"\bnessun"), (r"\bwill\b", r"volont"),
    (r"\bfort", r"tempra"), (r"\bref", r"riflessi"), (r"negates", r"\bnega"), (r"\bhalf\b", r"dimezza"),
    (r"partial", r"parziale"), (r"disbelief", r"dubita"), (r"\bround", r"\bround"), (r"\bmin", r"minut"),
    (r"\bhour", r"\bor[ae]\b"), (r"\bday", r"giorn"), (r"level", r"livell"), (r"touch", r"contatt|toccat"),
    (r"personal", r"personale"), (r"instantaneous", r"istantane"), (r"permanent", r"permanent"),
    (r"concentration", r"concentrazione"), (r"standard", r"standard"), (r"swift", r"veloce"),
    (r"immediate", r"immediat"), (r"\bfull", r"complet"), (r"\bclose\b", r"vicino"), (r"\bmedium\b", r"\bmedi[oa]\b"),
    (r"\blong\b", r"lung"), (r"\bor\b", r"\bo\b|\bod\b|oppure"), (r"\band\b|\bplus\b|\+", r"\be\b|\bed\b|\+|più"),
]
_LEAK = re.compile(r"Funziona come|Come [a-zà-ù]|Componente materiale|Focus:|Costo in PE|"
                   r"(?:^|\s)(?:Bersaglio|Bersagli|Area|Effetto|Durata|Livello)(?:\s|,|/|$)|^\W")


def numbers(text):
    """Numeri del testo (1 escluso: "One creature" diventa "Una creatura", senza cifre)."""
    vals = []
    for n in re.findall(r"\d+(?:[.,]\d+)?", text):
        v = float(n.replace(".", "").replace(",", ".")) if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", n) else float(n.replace(",", "."))
        if v != 1:
            vals.append(v)
    return Counter(vals)


def tidy_official(value):
    v = sf.clean(value)
    v = re.sub(r"\s*\+\s*", " + ", v)
    v = re.sub(r"(\d+d\d+) \+ (\d)", r"\1+\2", v)  # "1d4 + 1 round" -> "1d4+1 round"
    v = re.sub(r";\s*\((vedi testo)\)$", r"; \1", v)
    v = re.sub(r",(?=\S)", ", ", v) if re.fullmatch(r"[A-Z/, ()]+", v) else v  # "V, S,M" -> "V, S, M"
    v = re.sub(r"\s+([,;)])", r"\1", v).strip(" ;.")
    return v[:1].upper() + v[1:]


def squash(text):
    return re.sub(r"\s", "", text)


# parole corte italiane ammesse: ogni altra parola di 1-3 lettere è il pezzo di una parola spezzata dal PDF
_SHORT_WORDS = set("""a ad al ai da di del dei e ed è i il in gli la le lo l un una uno d o od per più su sul tra fra con che non
    no sì se si ne ha suo sua pf dv pe ri rd m km cm kg x fd v s f due tre sei ora ore dal dai nel nei sui dio cui chi poi max
    """.split())


def broken_words(text):
    """Vero se nel testo ci sono pezzi di parole spezzate dall'estrazione dal PDF ("Incanta to re", "fan ta sma")."""
    t = re.sub(r"\d+d\d+", " ", text.lower())
    return any(len(w) <= 3 and w not in _SHORT_WORDS for w in re.findall(r"[a-zàèéìòù]+", t))


def units(text):
    """Misure nell'ordine in cui compaiono. Nell'SRD italiano a volte manca un'unità ("7,5 m + 1,5 per ogni 2 livelli")
    o raggio e altezza sono scambiati."""
    return re.findall(r"\d+(?:,\d+)? (?:km|cm|m)\b", text)


# valori ufficiali sbagliati nell'estrazione che i controlli non possono riconoscere
_WRONG = {"Vicino (7,5 m + 1,5 m per ogni 2 livelli) per 30 m (vedi testo)"}


def official_value(field, en, official, det):
    """Il valore ufficiale da usare, oppure None. Se è uguale alla regola a parte gli spazi (parole spezzate dal PDF)
    si scrive con gli spazi giusti."""
    off = tidy_official(official)
    if det and squash(off) == squash(det):
        return det
    return off if official_ok(field, en, off, det) else None


def official_ok(field, en, official, det):
    """Il valore ufficiale si usa solo se corrisponde all'inglese: stessi numeri, stesse parole chiave, niente testo
    della descrizione finito nel campo (succede nell'estrazione dal PDF)."""
    if not official or official in _WRONG or _LEAK.search(official) or broken_words(official):
        return False
    if len(official) > 2.5 * len(sf.clean(en)) + 25:
        return False
    if field == "components":
        return det is not None and det.replace(" ", "") == official.replace(" ", "")
    ref = det if det else sf.metric(en)
    if ref is None or numbers(ref) != numbers(official) or units(ref) != units(official):
        return False
    en_l, it_l = sf.clean(en).lower(), re.sub(r"\bo più\b", " ", official.lower())  # "una o più" non è una somma
    return all(bool(re.search(a, en_l)) == bool(re.search(b, it_l)) for a, b in _MARKERS)


# ── Calcolo ─────────────────────────────────────────────────────────────────────

def neutral(value):
    """Valore senza parole da tradurre: "+2", "1/2", "—"."""
    t = sf.clean(value)
    return not re.search(r"[A-Za-z]{2,}", re.sub(r"\d+d\d+", "", t))


def compute(cat, base, overlay, official=None):
    """Ritorna (nuovi valori {slug: {campo: (valore, origine)}}, statistiche)."""
    fields, tr = FIELDS[cat], TRANSLATE[cat]
    ov = {e["slug"]: e for e in overlay}
    official = official or {}
    result, stats = {}, defaultdict(Counter)
    uncovered = defaultdict(Counter)
    cache = {}
    for b in base:
        slug = b["slug"]
        o = ov.get(slug, {})
        mine = set((o.get("field_origin") or {}))
        for f in fields:
            en = b.get(f)
            if not isinstance(en, str) or not en.strip():
                continue
            st = stats[f]
            st["valori"] += 1
            if neutral(en):
                st["neutri"] += 1
                continue
            if f in o and f not in mine:
                st["già_tradotti"] += 1
                continue
            key = (f, en)
            if key not in cache:
                cache[key] = tr(f, en)
            det = cache[key]
            off = official.get(slug, {}).get(f)
            if off is not None:
                off = official_value(f, en, off, det)
                st["ufficiali_trovati"] += 1
                if off:
                    result.setdefault(slug, {})[f] = (off, OFFICIAL)
                    st[OFFICIAL] += 1
                    if det and det != off:
                        st["ufficiali_diversi_dalla_regola"] += 1
                    continue
                st["ufficiali_scartati"] += 1
            if det:
                result.setdefault(slug, {})[f] = (det, DETERMINISTIC)
                st[DETERMINISTIC] += 1
            else:
                st["non_coperti"] += 1
                uncovered[f][sf.clean(en)] += 1
    return result, stats, uncovered


def apply(cat, overlay, result, base_slugs):
    """Scrive i valori nell'overlay. I campi scritti da qui stanno in field_origin; gli altri non si toccano."""
    fields = FIELDS[cat]
    by_slug = {e["slug"]: e for e in overlay}
    for e in overlay:
        for f in list((e.get("field_origin") or {})):
            e.pop(f, None)
        e.pop("field_origin", None)
    for slug in base_slugs:
        new = result.get(slug)
        if not new:
            continue
        e = by_slug.get(slug)
        if e is None:
            e = {"slug": slug}
            overlay.append(e)
            by_slug[slug] = e
        for f in fields:
            if f in new:
                e[f] = new[f][0]
        e["field_origin"] = {f: new[f][1] for f in fields if f in new}
    return overlay


def coverage_table(cat, stats):
    rows = []
    for f in FIELDS[cat]:
        st = stats.get(f, Counter())
        need = st["valori"] - st["neutri"]
        done = st[OFFICIAL] + st[DETERMINISTIC] + st["già_tradotti"]
        rows.append((f, st["valori"], st["neutri"], need, st["già_tradotti"], st[OFFICIAL], st[DETERMINISTIC],
                     st["non_coperti"], done / need if need else 1.0))
    return rows


def write_report(all_stats, all_uncovered, before, empty):
    lines = ["# Valori brevi dei campi in italiano: copertura (issue #39)", "",
             "Generato da `scripts/translate_short_fields.py`. Regole in `scripts/short_fields.py`.", "",
             "- **ufficiali**: valore preso dall'SRD italiano (`sources/pdf-ita`) sotto il titolo dell'incantesimo, "
             "dopo i controlli (stessi numeri e stesse parole chiave del valore inglese); `field_origin` = `official_it`.",
             "- **regole**: traduzione con le regole fisse, non ufficiale; `field_origin` = `deterministic_from_en`.",
             "- **neutri**: valori senza parole da tradurre (\"+2\", \"1/2\", \"—\"): non contano nella copertura.",
             "- **prima**: valori già tradotti nell'overlay prima di questo script (campi senza `field_origin`).", ""]
    for cat, stats in all_stats.items():
        tot = Counter()
        lines += [f"## {cat}", "", "| campo | valori | neutri | da tradurre | prima | ufficiali | regole | non coperti | copertura prima | copertura dopo |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for f, n, neu, need, already, off, det, miss, cov in coverage_table(cat, stats):
            b = before[cat].get(f, 0)
            lines.append(f"| `{f}` | {n} | {neu} | {need} | {b} | {off} | {det} | {miss} | "
                         f"{(b / need if need else 1):.1%} | {cov:.1%} |")
            tot.update({"n": n, "neu": neu, "need": need, "b": b, "off": off, "det": det, "miss": miss,
                        "done": off + det + already})
        lines.append(f"| **totale** | {tot['n']} | {tot['neu']} | {tot['need']} | {tot['b']} | {tot['off']} | {tot['det']} | "
                     f"{tot['miss']} | {(tot['b'] / tot['need'] if tot['need'] else 1):.1%} | "
                     f"{(tot['done'] / tot['need'] if tot['need'] else 1):.1%} |")
        extra = [f"`{f}`: {stats[f]['ufficiali_trovati']} trovati nell'SRD italiano, {stats[f]['ufficiali_scartati']} scartati dai controlli, "
                 f"{stats[f]['ufficiali_diversi_dalla_regola']} usati anche se diversi dalla regola"
                 for f in FIELDS[cat] if stats[f]["ufficiali_trovati"]]
        if extra:
            lines += ["", "Valori ufficiali:", ""] + [f"- {x}" for x in extra]
        lines += ["", "Valori non coperti più frequenti:", ""]
        for f in FIELDS[cat]:
            top = all_uncovered[cat][f].most_common(8)
            if top:
                lines.append(f"- `{f}` ({len(all_uncovered[cat][f])} valori diversi): "
                             + "; ".join(f"«{v[:70]}» ×{n}" for v, n in top))
        lines.append("")
    if empty:
        lines += ["## Incantesimi senza nessun valore", "",
                  f"A {len(empty)} incantesimi mancano i valori anche in inglese (`data/spells.json`): non c'è niente da "
                  "tradurre. Di solito il testo rimanda a un altro incantesimo («funziona come..., eccetto che»).", "",
                  ", ".join(f"`{s}`" for s in empty), ""]
    lines += [f"Elenco completo dei valori non coperti: `{UNCOVERED.relative_to(ROOT).as_posix()}`.", ""]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    with open(UNCOVERED, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["categoria", "campo", "occorrenze", "valore"])
        for cat, by_field in all_uncovered.items():
            for f in FIELDS[cat]:
                for v, n in sorted(by_field[f].items(), key=lambda x: (-x[1], x[0])):
                    w.writerow([cat, f, n, v])


def translated_before(cat, overlay):
    """Valori brevi tradotti da altri (campi presenti senza field_origin)."""
    c = Counter()
    for e in overlay:
        mine = set(e.get("field_origin") or {})
        for f in FIELDS[cat]:
            if f in e and f not in mine:
                c[f] += 1
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="solo i conteggi, non scrive niente")
    args = ap.parse_args()
    all_stats, all_uncovered, before, empty = {}, {}, {}, []
    for cat in FIELDS:
        base = load(DATA / f"{cat}.json")
        path = DATA / "i18n" / "it" / f"{cat}.json"
        overlay = load(path)
        before[cat] = translated_before(cat, overlay)
        if cat == "spells":
            empty = [b["slug"] for b in base if not any(b.get(f) for f in FIELDS[cat])]
        official = official_spell_fields(overlay) if cat == "spells" else {}
        result, stats, uncovered = compute(cat, base, overlay, official)
        all_stats[cat], all_uncovered[cat] = stats, uncovered
        for f, n, neu, need, already, off, det, miss, cov in coverage_table(cat, stats):
            print(f"{cat:9} {f:20} {off + det + already:5}/{need:<5} {cov:6.1%}  (ufficiali {off}, regole {det}, non coperti {miss})")
        if not args.check:
            save(path, apply(cat, overlay, result, [b["slug"] for b in base]))
    if not args.check:
        write_report(all_stats, all_uncovered, before, empty)
        print(f"Rapporto: {REPORT.relative_to(ROOT)}; non coperti: {UNCOVERED.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
