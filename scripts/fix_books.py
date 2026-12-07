#!/usr/bin/env python3
"""Corregge libro e pagina delle voci attribuite al manuale sbagliato.

Regola (HANDOFF.md, "Regola generale sui campi del libro"):
  - book_id è il libro da cui viene il testo: se il testo sta in più libri letti vince quello a cui somiglia
    di più; a parità resta quello che c'è;
  - page_printed_en è sempre una pagina di book_id, mai di un altro libro;
  - manual_name / source_book con reference / source_page sono la citazione che l'app mostra: una stampa vera
    della voce (anche una ristampa), coerente come coppia.
Si cambia solo con una prova nei manuali letti (data/text-en): il titolo della voce su quella pagina, il testo
quasi parola per parola. Senza prova il valore resta com'è.

Primo caso: il testo è dell'SRD ma il manuale è di un'altra versione.
dndtools.net elenca la stessa voce in più libri e il merge ha preso il primo: Barbarian risultava di Eberron
Campaign Setting, Acrobatic di Song and Silence. Use Psionic Device risultava del Player's Handbook, che non ha
né il titolo né il testo. Si corregge così:
  1. il testo sta nel Player's Handbook letto (data/text-en/PH): libro e pagina inglese;
  2. altrimenti 5clone.com dice in quale manuale italiano sta (book_id_it): solo il libro, senza pagina inglese;
  3. altrimenti il libro è l'SRD, senza pagina.
Nell'overlay il nome italiano viene da data/sources.json e la pagina da page_printed_it, se è dello stesso libro.

Secondo caso, gli incantesimi (fix_spells), in tre passi:
  a. citazione: il nome è del libro di prima stampa e la pagina di una ristampa (Animate Water, "Oriental
     Adventures p. 13", è a pagina 13 dello Spell Compendium). Se il titolo non sta a quella pagina del libro
     citato e sta a quella pagina di un solo altro libro letto, la citazione diventa quel libro. Se il libro
     citato è letto e il titolo è altrove, cambia la pagina;
  b. libro: il libro letto a cui il testo somiglia di più (Blast of Flame: Miniatures Handbook 1,00 contro
     Spell Compendium 0,84). Da un libro non letto ci si sposta solo se il testo sta nel libro di 'source'
     (la pagina di dndtools da cui è preso) o in quello della citazione;
  c. pagina: quella del titolo nel libro scelto, vicino al testo. Se il libro è cambiato e lì la pagina non si
     trova, la pagina vecchia (dell'altro libro) si toglie.

Terzo caso, le altre categorie (fix_pages): la pagina cambia se nel libro letto il titolo sta accanto al testo
su un'altra pagina (Improved Bull Rush: p. 82 era della 3.0, nel PH 3.5 è a p. 95). La citazione dello stesso
libro con la stessa pagina segue.

Quarto caso: sigle sbagliate in 'source' (SC, Ci, ShS, RotW), lasciate da cref_migrate_sources.py.

Va lanciato dopo migrate_provenance.py, che calcola text_origin e il primo book_id. Idempotente. Uso: python scripts/fix_books.py [--check]
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov  # noqa: E402
from migrate_provenance import load, page_number, save  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORE = {"PH", "DMG", "MM", "SRD", "XPH"}  # i libri da cui viene l'SRD
BOOK_FIELD = {"feats": "source_book", "classes": "source_book", "spells": "manual_name", "skills": "source_book"}
NAMES = {"PH": "Player's Handbook v.3.5", "SpC": "Spell Compendium", "DMG": "Dungeon Master's Guide v.3.5", "SRD": "System Reference Document v3.5"}
MIN_SHARE = 0.60
BETTER = 0.02  # quanto deve somigliare di più per preferire un libro a un altro
# sigla sbagliata in 'source' e nome del manuale -> sigla del catalogo
WRONG_SOURCE = {("SC", "Spell Compendium"): "SpC", ("Ci", "Complete Scoundrel"): "CS", ("ShS", "Savage Species"): "SS",
                ("RotW", "Races of the Wild"): "RW"}
# parole minuscole ammesse in un titolo stampato in Title Case ("Protection from Evil")
SMALL_WORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of", "on", "or", "the", "to", "upon",
               "vs", "with"}
# campi con il testo da confrontare con i manuali
TEXT = {"skills": prov.MAIN_TEXT["skills"]}


def entry_text(e, cat="spells"):
    return " ".join(prov.plain(e.get(f)) for f in TEXT.get(cat, ["desc_html"]))


def entry_grams(e, cat="spells"):
    return prov.grams(entry_text(e, cat))


def opening(e, cat="spells", n=6):
    """Le prime sequenze di 5 parole della voce: dicono su quale pagina comincia."""
    w = prov.words(entry_text(e, cat))
    return frozenset(" ".join(w[i:i + 5]) for i in range(min(n, len(w) - 4)))


def book_name(code, sources):
    return NAMES.get(code) or sources[code]["name_en"]


def drop_unverified(it, *fields):
    """Toglie da unverified_fields solo i campi indicati: gli altri restano da verificare."""
    left = [f for f in it.get("unverified_fields", []) if f not in fields]
    if left:
        it["unverified_fields"] = left
    else:
        it.pop("unverified_fields", None)


def read_book(root, book):
    """pagina stampata -> (titoli in maiuscolo, sequenze di 5 parole)"""
    pages = {}
    for path in sorted((root / "data/text-en" / book).glob("p*.json")):
        d = load(path)
        if str(d.get("page_printed") or "").isdigit():
            lines = {re.sub(r"\s*\[.*", "", x).strip() for x in d["text_raw"].splitlines()}
            pages[int(d["page_printed"])] = ({x for x in lines if x.isupper()}, prov.grams(d["text_raw"]))
    return pages


def find_page(name, g, pages):
    """Pagina in cui inizia la voce, se il suo testo sta nel PHB .

    Una voce lunga continua nelle pagine dopo, e il famiglio del mago è stampato prima, con lo stregone.
    """
    if not g or not pages:
        return None
    title = name.upper().replace("'", "’")
    titled = [n for n, (heads, _) in pages.items() if title in heads]
    share = {n: len(g & gr) / len(g) for n, (_, gr) in pages.items()}
    best = max(share, key=share.get)
    for n in titled:
        text = set().union(*(pages[i][1] for i in range(n - 4, n + 5) if i in pages))
        if len(g & text) / len(g) >= MIN_SHARE:
            return n
    return best if not titled and share[best] >= MIN_SHARE else None


def fix(base, overlay, cat, pages, sources, ph=None):
    """Voci con il testo dell'SRD attribuite a un altro libro. ph: il Player's Handbook letto (read_all)."""
    field, changed = BOOK_FIELD[cat], []
    by_slug = {e["slug"]: e for e in overlay}
    for e in base:
        if e.get("text_origin") != "official_en" or e.get("source") not in ("SRD", "PH"):
            continue
        g = entry_grams(e, cat)
        if e.get("book_id") in CORE:
            # PH dichiarato ma nel PH letto non ci sono né il titolo né il testo
            if e.get("book_id") != "PH" or not ph or not g or title_pages(e["name"], ph) or best_match(g, e["name"], ph)[0] >= MIN_SHARE:
                continue
        it = by_slug.get(e["slug"], {})
        before = (e.get(field), e.get("page_printed_en"))
        page = find_page(e["name"], g, pages)
        book = "PH" if page else it["book_id_it"] if it.get("book_id_it") in CORE & set(NAMES) else "SRD"
        e[field], e["book_id"] = NAMES[book], book
        if e["source"] == "PH" and book != "PH":  # la sigla diceva Player's Handbook, che non ha la voce
            e["source"] = book
        if page:
            e["page_printed_en"] = page
            if "source_page" in e:
                e["source_page"] = str(page)
            if e.get("reference"):
                e["reference"] = f"p. {page}"
        else:
            for f in ("page_printed_en", "source_page", "reference"):
                e.pop(f, None)
        if it:
            it[field] = sources[book]["name_it"]
            if e.get("reference") and it.get("book_id_it") == book and it.get("page_printed_it"):
                it["reference"] = f"pag. {it['page_printed_it']}"
            else:
                it.pop("reference", None)
            drop_unverified(it, field, "reference")
        changed.append((e["slug"], before, (NAMES[book], page)))
    return changed


def letters(title):
    return re.sub(r"[^A-Z]", "", title.upper())


def title_keys(name):
    """Il titolo come si stampa: 'Status, Greater' è anche 'Greater Status'."""
    keys = {letters(name)}
    if "," in name:
        first, rest = name.split(",", 1)
        keys.add(letters(rest + first))
    return keys - {""}


def is_title(line):
    """Riga di titolo: tutta maiuscola (Spell Compendium) o in Title Case (Player's Handbook, Miniatures Handbook)."""
    ws = re.findall(r"[A-Za-z][A-Za-z'’]*", line)
    if not ws:
        return False
    return line.isupper() or (len(line) <= 60 and ws[0][0].isupper()
                              and all(w[0].isupper() or w.lower() in SMALL_WORDS for w in ws))


def read_all(root, book):
    """Tutte le pagine lette, anche senza numero stampato: [(pagina o None, titoli, sequenze)].

    Il tipo tra parentesi non fa parte del titolo: "Improved Bull Rush [General]", "Knowledge (Int; Trained Only)".
    """
    out = []
    for path in sorted((root / "data/text-en" / book).glob("p*.json")):
        d = load(path)
        n = str(d.get("page_printed") or "")
        lines = [re.sub(r"\s*[\[(].*", "", x).strip() for x in d["text_raw"].splitlines()]
        lines = [letters(x) if is_title(x) else "" for x in lines]
        heads = set()
        for i in range(len(lines)):  # un titolo può stare su più righe: "ACCELERATED" e "MOVEMENT"
            for k in (1, 2, 3):
                if all(lines[i:i + k]):
                    heads.add("".join(lines[i:i + k]))
        out.append((int(n) if n.isdigit() else None, heads, prov.grams(d["text_raw"])))
    return out


def best_match(g, name, pages, opening=frozenset()):
    """(quota del testo, pagina, titolo trovato). La pagina solo se lì c'è anche il titolo: senza titolo in 1 caso
    su 10 è sbagliata. 'titolo trovato' distingue il titolo su una pagina senza numero dal titolo assente.

    Il titolo si cerca sulla pagina con più testo e su quella prima. Se sta su entrambe (una tabella dei talenti,
    l'intestazione di una classe) vale quella dove comincia il testo: opening sono le prime sequenze della voce,
    e almeno metà deve stare su quella pagina o sulla successiva.
    """
    if not g or not pages:
        return 0, None, False
    i = max(range(len(pages)), key=lambda k: len(g & pages[k][2]))
    around = [k for k in (i - 1, i + 1) if 0 <= k < len(pages)] or [i]
    share = max(len(g & (pages[i][2] | pages[k][2])) / len(g) for k in around)
    keys = title_keys(name)
    titled = [k for k in (i - 1, i) if k >= 0 and keys & pages[k][1]]
    if not titled:
        return share, None, False

    def start(k):  # inizio della voce su quella pagina, e su quella dopo (titolo in fondo alla pagina)
        after = pages[k + 1][2] if k + 1 < len(pages) else set()
        return len(opening & pages[k][2]), len(opening & (pages[k][2] | after))

    k = max(titled, key=start)  # a parità la prima
    if opening and start(k)[1] * 2 < len(opening):  # il titolo sta in una tabella o in un esempio, non sulla voce
        return share, None, True
    return share, pages[k][0], True


def title_pages(name, pages):
    """Pagine stampate in cui c'è il titolo (None se la pagina non ha numero)."""
    keys = title_keys(name)
    return [n for n, heads, _ in pages if keys & heads]


def fix_citation(e, it, full, sources, catalog):
    """Rende coerente la coppia (manual_name, reference). Ritorna il libro della citazione."""
    book = catalog.find(e.get("manual_name") or "")
    n = page_number(e.get("reference"), r"p\. \d+")
    if not n or (book in full and n in title_pages(e["name"], full[book])):
        return book
    others = sorted(b for b in full if b != book and n in title_pages(e["name"], full[b]))
    if len(others) == 1:
        old, book = e["manual_name"], others[0]
        e["manual_name"] = book_name(book, sources)
        if e.get("book_id") != book and e.get("page_printed_en") == n:  # era la pagina dell'altro libro
            e.pop("page_printed_en")
        if it and it.get("manual_name") == old:  # nome non tradotto: segue quello inglese
            it["manual_name"] = e["manual_name"]
            drop_unverified(it, "manual_name")
    elif book in full:
        mine = [p for p in title_pages(e["name"], full[book]) if p]
        if len(mine) == 1:
            e["reference"] = f"p. {mine[0]}"
    return book


def fix_spells(base, overlay, full, sources, catalog):
    """Citazione, libro e pagina degli incantesimi. full: sigla -> read_all."""
    changed, by_slug = [], {e["slug"]: e for e in overlay}
    for e in base:
        g = entry_grams(e)
        if len(g) < prov.Corpus.MIN_GRAMS:
            continue
        keys = ("manual_name", "reference", "book_id", "page_printed_en")
        before = tuple(e.get(k) for k in keys)
        cited = fix_citation(e, by_slug.get(e["slug"]), full, sources, catalog)

        start = opening(e)
        found = {b: best_match(g, e["name"], full[b], start) for b in sorted(full)}
        own = e.get("book_id")
        best = max(found, key=lambda b: (found[b][0], b == own, b == e.get("source"), b == cited))
        # da un libro non letto ci si sposta solo se il testo sta in un libro legato alla voce
        linked = own in full or any(found.get(b, (0,))[0] >= MIN_SHARE for b in (e.get("source"), cited) if b != own)
        # il titolo sta nel libro dichiarato ma il testo no, e nell'altro libro il titolo non c'è: il testo è di
        # un'altra voce (Improved Enlarge ha il testo di Enlarge Person), non si sposta niente
        other_text = (own in full and found[own][0] < MIN_SHARE and title_pages(e["name"], full[own])
                      and not title_pages(e["name"], full[best]))
        if (best != own and found[best][0] >= MIN_SHARE and linked and not other_text
                and found[best][0] > found.get(own, (0,))[0] + BETTER):
            e["book_id"] = best

        book = e["book_id"]
        if book in full and not (book == own and e.get("page_printed_en") in title_pages(e["name"], full[book])):
            share, page, _ = found[book]
            if not page and share >= MIN_SHARE:  # il testo c'è: vale il titolo, se sta su una pagina sola
                titled = [p for p in title_pages(e["name"], full[book]) if p]
                page = titled[0] if len(titled) == 1 else None
            if page:
                e["page_printed_en"] = page
            elif book != own or (e.get("page_printed_en") and wrong_page(e, full)):
                e.pop("page_printed_en", None)
        after = tuple(e.get(k) for k in keys)
        if after != before:
            changed.append((e["slug"], before, after))
    return changed


def wrong_page(e, full):
    """La pagina di book_id è provata sbagliata: oltre l'ultima pagina, o è quella del titolo in un altro libro."""
    n, book = e["page_printed_en"], e["book_id"]
    if e.get("page_pdf_en") is not None:  # blocco di definizione trovato su quella pagina (build_pagine_incantesimi.py)
        return False
    numbers = [p for p, _, _ in full[book] if p]
    if numbers and n > max(numbers):
        return True
    return n not in title_pages(e["name"], full[book]) and any(
        n in title_pages(e["name"], pages) for b, pages in full.items() if b != book)


def fix_pages(base, cat, full, catalog):
    """Altre categorie: pagina di book_id dove il titolo sta accanto al testo."""
    changed = []
    for e in base:
        book = e.get("book_id")
        g = entry_grams(e, cat)
        if book not in full or len(g) < prov.Corpus.MIN_GRAMS:
            continue
        share, page, _ = best_match(g, e["name"], full[book], opening(e, cat))
        old = e.get("page_printed_en")
        # se il titolo sta già sulla pagina dichiarata non c'è prova contro: una voce lunga (razza, classe) può
        # avere il testo soprattutto nelle pagine dopo, e il titolo ripetuto in un esempio o in un'intestazione
        if not page or share < MIN_SHARE or page == old or old in title_pages(e["name"], full[book]):
            continue
        e["page_printed_en"] = page
        # la citazione segue se è dello stesso libro e aveva la stessa pagina (o "0", cioè nessuna)
        if "source_page" in e and catalog.find(e.get("source_book") or "") == book and page_number(e["source_page"]) == old:
            e["source_page"] = str(page)
            if e.get("reference"):
                e["reference"] = f"p. {page}"
        changed.append((e["slug"], (book, old), (book, page)))
    return changed


def fix_source(base):
    changed = []
    for e in base:
        code = WRONG_SOURCE.get((e.get("source"), e.get("source_book") or e.get("manual_name")))
        if code:
            changed.append((e["slug"], e["source"], code))
            e["source"] = code
    return changed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="non scrive; esce con 1 se c'è da correggere")
    a = ap.parse_args(argv)
    sources, total = load(ROOT / "data/sources.json"), 0
    catalog = prov.BookCatalog(sources, load(ROOT / "data/book_name_map.json"))
    full = {p.name: read_all(ROOT, p.name) for p in (ROOT / "data/text-en").iterdir() if p.is_dir()}
    ph = read_book(ROOT, "PH")
    for cat in ("feats", "classes", "spells", "races", "skills"):
        paths = ROOT / f"data/{cat}.json", ROOT / f"data/i18n/it/{cat}.json"
        base, overlay = map(load, paths)
        changed = fix_source(base)
        if cat in BOOK_FIELD:
            changed += fix(base, overlay, cat, ph, sources, full.get("PH"))
        if cat == "spells":
            changed += fix_spells(base, overlay, full, sources, catalog)
        else:
            changed += fix_pages(base, cat, full, catalog)
        for slug, old, new in changed:
            print(f"{cat:8} {slug:28} {old} -> {new}")
        if changed and not a.check:
            save(paths[0], base)
            save(paths[1], overlay)
        total += len(changed)
    print(f"voci {'da correggere' if a.check else 'corrette'}: {total}")
    return 1 if a.check and total else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
