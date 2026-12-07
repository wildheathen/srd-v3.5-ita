#!/usr/bin/env python3
"""Pagina del manuale in cui comincia la definizione di ogni incantesimo, presa dal testo dei manuali letti.

Legge:   data/text-en/<libro>/pNNN.json   (inglese: PDF digitale o OCR)
         data/ocr/<libro>/pNNN.json       (italiano: OCR)
         data/spells.json, data/i18n/it/spells.json, data/sources.json, data/book_name_map.json
         data/glossary_manuali.csv e data/glossary_official.csv (nomi italiani stampati, se ci sono)
Scrive:  data/spells.json              page_printed_en e page_pdf_en (pagina di book_id)
         data/i18n/it/spells.json      book_id_it, page_printed_it e page_pdf_it
         docs/pagine-incantesimi.md    numeri per manuale, conflitti, dubbi, non trovati

I blocchi di definizione (titolo + scuola + "Level:/Livello:") si trovano con la logica di
build_glossary_manuali.py (extract_spells). La pagina è quella del titolo del blocco.

Numero di pagina. Il numero stampato è quello del file pagina (page_printed) o, per l'OCR, quello del piè di
pagina letto da chandra. Si usa solo se è coerente con il resto del libro: stesso scarto (stampato - indice del
PDF) della maggioranza delle pagine; un numero letto male finisce nel rapporto. Senza numero stampato si scrive
solo page_pdf_en / page_pdf_it: l'indice (da 0) del file pNNN.json, non la pagina stampata.
page_pdf_* c'è solo dove la pagina è stata trovata nel testo: è la prova che la pagina viene dal manuale letto
(le pagine italiane senza page_pdf_it vengono da 5clone.com).

Abbinamento, solo se sicuro:
  - inglese: il blocco sta nel testo del libro book_id della voce (il libro da cui viene il testo; la pagina
    inglese è sempre di book_id) e il suo titolo è il nome della voce (anche "Greater X" = "X, Greater", e i
    nomi dei maghi in forma SRD);
  - italiano: il blocco sta nell'OCR di uno dei libri della voce (book_id_it, book_id, source, il libro della
    citazione inglese, in quest'ordine: vale il primo dove il titolo c'è) e il titolo è il nome italiano
    dell'overlay o quello stampato secondo data/glossary_manuali.csv o data/glossary_official.csv;
  - la scuola del blocco è quella della voce;
  - il titolo sta su una pagina sola e nessun'altra voce porta allo stesso blocco.
Altrimenti non si scrive niente e la voce va nel rapporto.

Pagine già presenti:
  - inglese (page_printed_en, scritta da fix_books.py con la prova del titolo): se è diversa non si tocca,
    si segnala il conflitto;
  - italiana (page_printed_it, da 5clone.com, non verificata): vince quella trovata, il valore vecchio va nel
    rapporto. La citazione dell'overlay (reference, "pag. N" di Crowdin) non si tocca: l'app mostra la pagina
    esplicita quando il libro è lo stesso.

Uso: python scripts/build_pagine_incantesimi.py [--check]   (--check: conta senza scrivere)
Si rilancia dopo ogni nuovo import di pagine e dopo fix_books.py. Idempotente.
"""
import argparse
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_glossary_manuali as g  # noqa: E402
import provenance as prov  # noqa: E402
from migrate_provenance import load, save  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPORT = Path("docs") / "pagine-incantesimi.md"
REPLACED = Path("docs") / "pagine-incantesimi-sostituite.csv"  # storico delle pagine sostituite: i dati non le hanno più
REPLACED_FIELDS = ["slug", "nome", "lingua", "prima", "trovata"]
INVERTED = re.compile(r"^(.+?), (Greater|Lesser|Mass|Superior|Improved|Swift|Epic)$")


def text_books(root, lang):
    folder = root / "data" / ("text-en" if lang == "en" else "ocr")
    if not folder.exists():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir() and not p.name.startswith("_") and any(p.glob("p*.json")))


def coherent_printed(printed):
    """pagina pdf -> numero stampato, solo se ha lo scarto della maggioranza; le pagine con un numero diverso; lo scarto."""
    offs = Counter(p - pdf for pdf, p in printed.items() if p)
    if not offs:
        return {}, [], None
    off = offs.most_common(1)[0][0]
    good = {pdf: p for pdf, p in printed.items() if p and p - pdf == off}
    bad = sorted((pdf, p) for pdf, p in printed.items() if p and p - pdf != off)
    return good, bad, off


def school_code(school):
    m = re.match(r"\s*([A-Za-zà-ù]+)", school or "")
    return g.SCHOOLS.get(m.group(1).lower()) if m else None


def school_typo(word):
    """Scuola letta male dall'OCR ("Ammalimento", "Animaliamento") -> la scuola giusta; None se non somiglia."""
    if len(word) < 8 or word.lower() in g.SCHOOLS:
        return None
    best = max(g.SCHOOLS, key=lambda s: SequenceMatcher(None, word.lower(), s).ratio())
    return best if SequenceMatcher(None, word.lower(), best).ratio() >= 0.8 else None


def prepare(lines):
    """Righe pronte per extract_spells, solo dove serve a trovare la scuola subito sopra "Level:/Livello:":
    - il trattino di elenco dell'OCR ("- Livello: ...") si toglie;
    - la riga della scuola andata a capo nei descrittori ("Enchantment (Compulsion) [Mind-" + "Affecting]") si
      ricuce;
    - la scuola letta male dall'OCR, subito prima di "Livello:", si corregge (vale solo per trovare il blocco: la
      scuola resta un vincolo, deve essere quella della voce)."""
    out = []
    for pdf, ln in lines:
        ln = re.sub(r"^- (?=\S)", "", ln)
        prev = out[-1][1] if out else ""
        m = re.match(r"[#*\s]*([A-Za-zà-ù]+)", prev)
        if (m and m.group(1).lower() in g.SCHOOLS and prev.count("[") > prev.count("]")
                and out[-1][0] == pdf and len(prev) < 80):
            out[-1] = (pdf, prev + ("" if prev.endswith("-") else " ") + ln)
            continue
        if m and re.match(r"^(?:Level|Livello) ?:", ln):
            fix = school_typo(m.group(1))
            if fix:
                out[-1] = (out[-1][0], prev[:m.start(1)] + fix.capitalize() + prev[m.end(1):])
        out.append((pdf, ln))
    return out


def index_book(root, book, lang, en_names):
    """key(titolo) -> [(pdf, scuola, riga del titolo)] dei blocchi incantesimo del libro; e i numeri stampati coerenti."""
    lines, printed = g.load_book(book, lang, root)
    idx, alias = defaultdict(list), defaultdict(list)
    for b in g.extract_spells(prepare(lines), lang, en_names):
        name = g.display_name(b.name, lang)
        idx[g.key(name)].append((b.pdf, b.extra["school"][0], b.idx))
        if lang == "en":  # "Mordenkainen's Disjunction" = "Mage's Disjunction" dell'SRD
            for f in g.srd_forms(name):
                alias[g.key(f)].append((b.pdf, b.extra["school"][0], b.idx))
    for k, v in alias.items():
        idx.setdefault(k, v)
    good, bad, off = coherent_printed(printed)
    return idx, good, bad, off


def en_keys(e):
    out = []
    for n in filter(None, (e.get("name"), e.get("alt_name"))):
        out.append(g.key(n))
        m = INVERTED.match(n)
        if m:
            out.append(g.key(m.group(2) + " " + m.group(1)))
    return out


def load_glossaries(root):
    """key(nome inglese) -> [(libro o None, nome italiano)] dai glossari dei manuali e ufficiale."""
    import csv
    out = defaultdict(list)
    path = root / "data" / "glossary_manuali.csv"
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["tipo"] == "incantesimo":
                    out[g.key(r["EN"])].append((r["libro"], r["IT"]))
    for k, rows in g.load_official(root / "data" / "glossary_official.csv").items():
        for r in rows:
            if (r.get("Description") or "").startswith("[Spells]") and r.get("Term (IT)"):
                out[k].append((None, r["Term (IT)"]))
    return out


def find(idx, keys, school):
    """((pdf, riga), None) se il titolo sta su una pagina sola con la scuola giusta; (None, motivo) se dubbio;
    None se il titolo non c'è."""
    cands = {(pdf, row): sch for k in keys for pdf, sch, row in idx.get(k, [])}
    if not cands:
        return None
    same = sorted(c for c, sch in cands.items() if school is None or sch == school)
    if not same:
        return None, "scuola diversa: " + ", ".join(sorted(set(cands.values()))) + f" nel manuale, {school} nei dati"
    if len({pdf for pdf, _ in same}) > 1:
        return None, "titolo su più pagine: pdf " + ", ".join(str(pdf) for pdf, _ in same)
    return same[0], None


def page_text(book, printed, pdf, lang):
    return f"{book} {'p.' if lang == 'en' else 'pag.'} {printed}" if printed else f"{book} pdf {pdf}"


def build(root=ROOT):
    root = Path(root)
    data = root / "data"
    spells = load(data / "spells.json")
    overlay = load(data / "i18n" / "it" / "spells.json")
    ov = {o["slug"]: o for o in overlay}
    catalog = prov.BookCatalog(load(data / "sources.json"),
                               load(data / "book_name_map.json") if (data / "book_name_map.json").exists() else {})
    en_names = g.english_names(root)
    glossary = load_glossaries(root)
    en_books, it_books = text_books(root, "en"), text_books(root, "it")
    index = {"en": {}, "it": {}}
    bad_printed, offsets = [], {}
    for lang, books in (("en", en_books), ("it", it_books)):
        for b in books:
            idx, good, bad, off = index_book(root, b, lang, en_names)
            index[lang][b] = (idx, good)
            offsets[(lang, b)] = off
            bad_printed += [(b, lang, pdf, p) for pdf, p in bad]

    # 1. abbinamenti
    found = {"en": {}, "it": {}}  # slug -> (libro, pdf, stampata)
    doubts, claims = [], defaultdict(list)
    it_target = {}  # slug -> libro italiano letto in cui si cerca (per i conteggi)
    for e in spells:
        slug, school = e["slug"], school_code(e.get("school"))
        b = e.get("book_id")
        if b in index["en"]:
            idx, good = index["en"][b]
            r = find(idx, en_keys(e), school)
            if r and r[1]:
                doubts.append({"slug": slug, "lingua": "EN", "libro": b, "motivo": r[1]})
            elif r:
                pdf, row = r[0]
                found["en"][slug] = (b, pdf, good.get(pdf))
                claims[("en", b, pdf, row)].append(slug)
        o = ov.get(slug)
        if not o:
            continue
        books = [o.get("book_id_it"), b, e.get("source"), catalog.find(e.get("manual_name") or "")]
        books = list(dict.fromkeys(x for x in books if x in index["it"]))
        if not books:
            continue
        it_target[slug] = books[0]
        names = [o.get("name")] + [it for bk, it in glossary.get(g.key(e["name"]), []) if bk is None or bk in books]
        keys = list(dict.fromkeys(g.key(n) for n in names if n))
        for c in books:
            idx, good = index["it"][c]
            r = find(idx, keys, school)
            if r is None:
                continue
            it_target[slug] = c
            if r[1]:
                doubts.append({"slug": slug, "lingua": "IT", "libro": c, "motivo": r[1]})
            else:
                pdf, row = r[0]
                found["it"][slug] = (c, pdf, good.get(pdf))
                claims[("it", c, pdf, row)].append(slug)
            break
    for (lang, b, pdf, _), slugs in claims.items():
        if len(slugs) > 1:
            for s in slugs:
                del found[lang][s]
                doubts.append({"slug": s, "lingua": lang.upper(), "libro": b,
                               "motivo": f"stesso blocco (pdf {pdf}) per più voci: " + ", ".join(sorted(slugs))})

    # 2. modifiche
    stats = defaultdict(Counter)
    conflicts, unverifiable, changes = [], [], 0

    def put(entry, field, value):
        nonlocal changes
        if entry.get(field) != value:
            entry[field] = value
            changes += 1

    for e in spells:
        slug, b = e["slug"], e.get("book_id")
        st = stats[b]
        st["voci"] += 1
        st["en_prima"] += bool(e.get("page_printed_en"))
        if b in index["en"]:
            st["en_letto"] += 1
        if slug in found["en"]:
            fb, pdf, p = found["en"][slug]
            st["en_trovate"] += 1
            old = e.get("page_printed_en")
            if p and old is None:
                put(e, "page_printed_en", p)
                put(e, "page_pdf_en", pdf)
                st["en_aggiunte"] += 1
            elif p and old == p:
                put(e, "page_pdf_en", pdf)
                st["en_confermate"] += 1
            elif p:
                conflicts.append({"slug": slug, "nome": e["name"], "lingua": "EN", "prima": f"{fb} p. {old}",
                                  "trovata": page_text(fb, p, pdf, "en"), "azione": "lasciata la pagina di prima"})
                st["en_conflitti"] += 1
            elif old is None:
                put(e, "page_pdf_en", pdf)
                st["en_solo_pdf"] += 1
            else:
                off = offsets.get(("en", fb))
                unverifiable.append({"slug": slug, "nome": e["name"], "lingua": "EN", "prima": f"{fb} p. {old}",
                                     "trovata": f"{fb} pdf {pdf}", "scarto": "" if off is None else
                                     ("sì" if old - pdf == off else f"no ({old - pdf:+d}, tipico {off:+d})")})
                st["en_non_confrontabili"] += 1
        elif b in index["en"] and not any(d["slug"] == slug and d["lingua"] == "EN" for d in doubts):
            st["en_non_trovate"] += 1
        st["en_dopo"] += bool(e.get("page_printed_en"))
        st["en_pdf_dopo"] += e.get("page_pdf_en") is not None

    for e in spells:
        slug = e["slug"]
        o = ov.get(slug)
        if not o or slug not in it_target:
            continue
        st = stats[it_target[slug]]
        st["it_voci"] += 1
        st["it_prima"] += bool(o.get("page_printed_it")) and o.get("book_id_it") == it_target[slug]
        if slug in found["it"]:
            c, pdf, p = found["it"][slug]
            st["it_trovate"] += 1
            ob, op = o.get("book_id_it"), o.get("page_printed_it")
            if p and ob == c and op == p:
                put(o, "page_pdf_it", pdf)
                st["it_confermate"] += 1
            elif p and ob not in (None, c) and ob not in index["it"]:
                # pagina di un altro manuale italiano, non letto: può essere una ristampa vera, non si può smentire
                conflicts.append({"slug": slug, "nome": o.get("name") or e["name"], "lingua": "IT",
                                  "prima": f"{ob} pag. {op}" if op else f"{ob} senza pagina",
                                  "trovata": page_text(c, p, pdf, "it"),
                                  "azione": "lasciata: è di un altro manuale, non letto"})
                st["it_altro_libro"] += 1
            elif p:
                if op is not None or ob not in (None, c):
                    conflicts.append({"slug": slug, "nome": o.get("name") or e["name"], "lingua": "IT",
                                      "prima": f"{ob} pag. {op}" if op else f"{ob} senza pagina",
                                      "trovata": page_text(c, p, pdf, "it"), "azione": "sostituita con quella trovata"})
                    st["it_sostituite"] += 1
                else:
                    st["it_aggiunte"] += 1
                put(o, "book_id_it", c)
                put(o, "page_printed_it", p)
                put(o, "page_pdf_it", pdf)
            elif op is None and ob in (None, c):
                put(o, "book_id_it", c)
                put(o, "page_pdf_it", pdf)
                st["it_solo_pdf"] += 1
            else:
                off = offsets.get(("it", c))
                unverifiable.append({"slug": slug, "nome": o.get("name") or e["name"], "lingua": "IT",
                                     "prima": f"{ob} pag. {op}" if op else f"{ob} senza pagina",
                                     "trovata": f"{c} pdf {pdf}",
                                     "scarto": "" if off is None or ob != c or not op else
                                     ("sì" if op - pdf == off else f"no ({op - pdf:+d}, tipico {off:+d})")})
                st["it_non_confrontabili"] += 1
        elif not any(d["slug"] == slug and d["lingua"] == "IT" for d in doubts):
            st["it_non_trovate"] += 1
        st["it_dopo"] += bool(o.get("page_printed_it")) and o.get("book_id_it") == it_target[slug]
        st["it_pdf_dopo"] += o.get("page_pdf_it") is not None

    # voci non trovate, per il rapporto
    doubt_slugs = {(d["slug"], d["lingua"]) for d in doubts}
    missing = defaultdict(list)
    for e in spells:
        if e.get("book_id") in index["en"] and e["slug"] not in found["en"] and (e["slug"], "EN") not in doubt_slugs:
            missing[("EN", e["book_id"])].append(e["name"])
        if e["slug"] in it_target and e["slug"] not in found["it"] and (e["slug"], "IT") not in doubt_slugs:
            missing[("IT", it_target[e["slug"]])].append(f"{e['name']} ({ov[e['slug']].get('name')})")
    # manuale italiano dichiarato dall'overlay e letto, ma la voce non è di quel libro (refusi di Crowdin)
    wrong_book = []
    for e in spells:
        o = ov.get(e["slug"]) or {}
        c = catalog.find(o.get("manual_name") or "")
        if c in index["it"] and e["slug"] not in found["it"] and o.get("book_id_it") != c and e.get("book_id") != c \
                and e.get("source") != c:
            wrong_book.append((c, e["book_id"], e["slug"], e.get("manual_name")))

    return {"spells": spells, "overlay": overlay, "stats": stats, "conflicts": conflicts, "doubts": doubts,
            "unverifiable": unverifiable, "missing": missing, "bad_printed": bad_printed, "wrong_book": wrong_book,
            "changes": changes, "en_books": en_books, "it_books": it_books}


def write(root, res):
    """Scrive i dati e aggiunge le pagine sostituite allo storico; restituisce lo storico completo."""
    import csv
    root = Path(root)
    save(root / "data" / "spells.json", res["spells"])
    save(root / "data" / "i18n" / "it" / "spells.json", res["overlay"])
    path = root / REPLACED
    rows = []
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    seen = {tuple(r[k] for k in REPLACED_FIELDS) for r in rows}
    for c in res["conflicts"]:
        r = {k: c[k] for k in REPLACED_FIELDS}
        if c["azione"].startswith("sostituita") and tuple(r.values()) not in seen:
            rows.append(r)
            seen.add(tuple(r.values()))
    if rows:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, REPLACED_FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(sorted(rows, key=lambda r: (r["lingua"], r["slug"], r["prima"])))
    return rows


# ---------------------------------------------------------------------------------------------------------
# Rapporto

def md(s):
    return str(s).replace("|", "\\|")


def report(res, replaced=()):
    st = res["stats"]
    read = sorted(set(res["en_books"]) | set(res["it_books"]))
    out = ["# Pagine degli incantesimi dai manuali letti", "",
           "Generato da `scripts/build_pagine_incantesimi.py` (rilancio: `python scripts/build_pagine_incantesimi.py`; "
           "`--check` conta senza scrivere). Si rilancia dopo ogni nuovo import di pagine in `data/text-en/` o "
           "`data/ocr/` e dopo `scripts/fix_books.py`.", "",
           "Come funziona: per ogni incantesimo si cerca il blocco di definizione (titolo + scuola + `Level:`/`Livello:`, "
           "la stessa logica di `scripts/build_glossary_manuali.py`) nel testo del suo manuale; la pagina è quella del "
           "titolo. Inglese: libro `book_id`, titolo uguale al nome. Italiano: uno dei libri della voce (`book_id_it`, "
           "`book_id`, `source`, libro della citazione), titolo uguale al nome italiano dell'overlay o a quello stampato "
           "secondo i glossari. Scuola uguale, una pagina sola, un blocco per voce. Il numero stampato si usa solo se ha "
           "lo stesso scarto dall'indice del PDF del resto del libro; altrimenti si scrive solo `page_pdf_en`/`page_pdf_it` "
           "(indice da 0 del file `pNNN.json`), e l'app mostra \"p. N del PDF\" con N = indice + 1.", "",
           "## Numeri per manuale", "",
           "I numeri *prima*, *aggiunte*, *confermate*, *sostituite* sono quelli dell'ultimo giro: al primo giro "
           "(2026-12-07) i numeri prima/dopo sono nel `CHANGELOG.md`; ai giri successivi, se non arrivano pagine nuove, "
           "tutto risulta già confermato. *Provate dal testo dopo* = voci con `page_pdf_*`, cioè con la pagina presa "
           "dal blocco di definizione nel manuale letto (le altre pagine vengono da `fix_books.py` per l'inglese e da "
           "5clone.com per l'italiano).", "",
           "Inglese: voci con `book_id` del manuale. *prima/dopo* = voci con `page_printed_en`; *trovate* = blocco "
           "trovato nel testo; *aggiunte* = pagina nuova; *confermate* = uguale a quella che c'era; *solo PDF* = "
           "trovata ma senza numero stampato; *conflitti* = pagina diversa da quella che c'era (lasciata). ToB: le "
           "manovre del Tome of Battle non hanno la scuola, il blocco non si riconosce (la pagina c'è già, da "
           "`fix_books.py`).", "",
           "| Manuale | Voci | Pag. EN prima | Trovate EN | Aggiunte | Confermate | Solo PDF | Conflitti | Dubbi | Non trovate | Pag. EN dopo | Provate dal testo dopo |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    ndoubt = Counter((d["libro"], d["lingua"]) for d in res["doubts"])
    tot = Counter()
    for b in res["en_books"]:
        s = st.get(b, Counter())
        row = [s["voci"], s["en_prima"], s["en_trovate"], s["en_aggiunte"], s["en_confermate"], s["en_solo_pdf"],
               s["en_conflitti"], ndoubt[(b, "EN")], s["en_non_trovate"], s["en_dopo"], s["en_pdf_dopo"]]
        tot.update(dict(enumerate(row)))
        out.append(f"| {b} | " + " | ".join(map(str, row)) + " |")
    out.append("| **Totale** | " + " | ".join(str(tot[i]) for i in range(11)) + " |")
    out += ["", "Italiano: voci il cui libro (vedi sopra) ha l'OCR italiano. *prima/dopo* = voci con `page_printed_it` "
            "di quel libro; *sostituite* = la pagina di prima (5clone.com) era diversa, dello stesso libro o di un libro "
            "letto dove il titolo non c'è: vince quella trovata; *altro manuale* = la pagina di prima è di un manuale "
            "italiano non letto (può essere una ristampa): resta; *solo PDF* = trovata, ma la pagina non ha il numero "
            "stampato leggibile; *non confrontabili* = come *solo PDF*, ma la voce aveva già un numero (resta).", "",
            "| Manuale | Voci | Pag. IT prima | Trovate IT | Aggiunte | Confermate | Sostituite | Altro manuale | Solo PDF | Non confrontabili | Dubbi | Non trovate | Pag. IT dopo | Provate dal testo dopo |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    tot = Counter()
    for b in res["it_books"]:
        s = st.get(b, Counter())
        row = [s["it_voci"], s["it_prima"], s["it_trovate"], s["it_aggiunte"], s["it_confermate"], s["it_sostituite"],
               s["it_altro_libro"], s["it_solo_pdf"], s["it_non_confrontabili"], ndoubt[(b, "IT")], s["it_non_trovate"], s["it_dopo"], s["it_pdf_dopo"]]
        tot.update(dict(enumerate(row)))
        out.append(f"| {b} | " + " | ".join(map(str, row)) + " |")
    out.append("| **Totale** | " + " | ".join(str(tot[i]) for i in range(13)) + " |")

    kept = [c for c in res["conflicts"] if not c["azione"].startswith("sostituita")]
    out += ["", f"## Conflitti lasciati ({len(kept)})", "",
            "La pagina presente non torna con quella del blocco di definizione trovato nel testo, e resta. Inglese: la "
            "pagina viene da `scripts/fix_books.py` (titolo e testo sulla pagina; a volte è la pagina dopo il titolo). "
            "Italiano: la pagina è di un altro manuale italiano, non letto (può essere una ristampa vera).", ""]
    if kept:
        out += ["| Voce | Slug | Lingua | Presente | Trovata nel testo |", "|---|---|---|---|---|"]
        out += [f"| {md(c['nome'])} | `{c['slug']}` | {c['lingua']} | {md(c['prima'])} | {md(c['trovata'])} |"
                for c in sorted(kept, key=lambda c: (c["lingua"], c["prima"].split()[0], c["nome"]))]
    out += ["", f"## Pagine italiane sostituite ({len(replaced)})", "",
            f"La pagina di prima (5clone.com, non verificata) era diversa da quella trovata nell'OCR: vince quella trovata. "
            f"Elenco cumulativo di tutti i giri in `{REPLACED.as_posix()}` (i dati non hanno più il valore di prima).", ""]
    if replaced:
        out += ["| Voce | Slug | Prima | Trovata nel testo |", "|---|---|---|---|"]
        out += [f"| {md(c['nome'])} | `{c['slug']}` | {md(c['prima'])} | {md(c['trovata'])} |"
                for c in sorted(replaced, key=lambda c: (c["prima"].split()[0], c["nome"]))]
    out += ["", f"## Non confrontabili ({len(res['unverifiable'])})", "",
            "Trovate nel testo ma su una pagina senza numero stampato, mentre la voce ha già un numero (per l'italiano "
            "da 5clone.com): si lascia com'è e non si scrive `page_pdf_*`. *Scarto tipico* dice se la pagina presente "
            "ha, rispetto all'indice del PDF trovato, lo stesso scarto delle pagine del libro con il numero letto: è "
            "un indizio, non una prova.", ""]
    if res["unverifiable"]:
        out += ["| Voce | Slug | Lingua | Pagina presente | Trovata | Scarto tipico |", "|---|---|---|---|---|---|"]
        out += [f"| {md(c['nome'])} | `{c['slug']}` | {c['lingua']} | {md(c['prima'])} | {md(c['trovata'])} | {c['scarto']} |"
                for c in sorted(res["unverifiable"], key=lambda c: (c["lingua"], c["prima"], c["nome"]))]
    out += ["", f"## Dubbi, non scritti ({len(res['doubts'])})", ""]
    if res["doubts"]:
        out += ["| Slug | Lingua | Manuale | Motivo |", "|---|---|---|---|"]
        out += [f"| `{d['slug']}` | {d['lingua']} | {d['libro']} | {md(d['motivo'])} |"
                for d in sorted(res["doubts"], key=lambda d: (d["lingua"], d["libro"], d["slug"]))]
    out += ["", f"## Numeri stampati scartati ({len(res['bad_printed'])})", "",
            "Pagine con un numero stampato che non ha lo scarto del resto del libro (lettura sbagliata del piè di "
            "pagina, copertine, indici): per queste si usa solo l'indice del PDF.", ""]
    by = defaultdict(list)
    for b, lang, pdf, p in res["bad_printed"]:
        by[(b, lang)].append(f"pdf {pdf} = {p}")
    out += [f"- {b} ({lang.upper()}): " + ", ".join(v) for (b, lang), v in sorted(by.items())]
    out += ["", f"## Manuale italiano dell'overlay non coerente con la voce ({len(res['wrong_book'])})", "",
            "Voci che l'overlay italiano (Crowdin) attribuisce a un manuale italiano letto, ma che non vengono da quel "
            "libro (né `book_id`, né `source`, né `book_id_it`) e il cui titolo lì non c'è. È l'errore noto della memoria "
            "di traduzione di Crowdin (\"Oriental Adventures\" diventato \"Perfetto Arcanista\", vedi "
            "`docs/crowdin-da-correggere.csv`). Le corregge `scripts/fix_manuali_crowdin.py` (anche all'import da "
            "Crowdin): qui restano solo quelle che il rilancio trova ancora.", ""]
    wb = Counter((c, b, m) for c, b, s, m in res["wrong_book"])
    out += [f"- overlay {c}, voce di {b} (citazione inglese *{md(m)}*): {n}" for (c, b, m), n in sorted(wb.items())]
    if not wb:
        out.pop()  # niente elenco: una riga vuota sola prima del titolo seguente
    out += ["", "## Non trovate", "",
            "Il manuale è letto ma il blocco di definizione con quel titolo non c'è (titolo letto male dall'OCR, "
            "titolo diverso nel manuale, blocco spezzato tra due pagine, voce di un'altra stampa).", ""]
    for (lang, b), names in sorted(res["missing"].items()):
        out.append(f"- **{b} {lang}** ({len(names)}): " + ", ".join(md(n) for n in sorted(names)))
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="conta senza scrivere")
    ap.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    root = Path(args.root)
    res = build(root)
    st = res["stats"]
    for b in sorted(set(res["en_books"]) | set(res["it_books"])):
        s = st.get(b, Counter())
        print(f"{b:6} voci {s['voci']:4}  EN prima {s['en_prima']:4} dopo {s['en_dopo']:4} (trovate {s['en_trovate']}, "
              f"aggiunte {s['en_aggiunte']}, solo pdf {s['en_solo_pdf']}, conflitti {s['en_conflitti']}, "
              f"non trovate {s['en_non_trovate']})"
              + (f"  IT voci {s['it_voci']} prima {s['it_prima']} dopo {s['it_dopo']} (trovate {s['it_trovate']}, "
                 f"aggiunte {s['it_aggiunte']}, sostituite {s['it_sostituite']}, solo pdf {s['it_solo_pdf']}, "
                 f"non trovate {s['it_non_trovate']})" if b in res["it_books"] else ""))
    print(f"conflitti {len(res['conflicts'])}, dubbi {len(res['doubts'])}, non confrontabili {len(res['unverifiable'])}, "
          f"campi da scrivere {res['changes']}")
    if args.check:
        return 0
    replaced = write(root, res)
    (root / REPORT).parent.mkdir(parents=True, exist_ok=True)
    (root / REPORT).write_text(report(res, replaced), encoding="utf-8")
    print(f"scritti data/spells.json, data/i18n/it/spells.json, {REPORT.as_posix()}"
          + (f", {REPLACED.as_posix()}" if replaced else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
