#!/usr/bin/env python3
"""Costruisce il glossario ufficiale EN->IT: la terminologia dell'SRD italiano (sources/pdf-ita/)
ha la precedenza sul glossario Crowdin dove i due sono in conflitto (issue #32).

Legge:   data/glossary_crowdin.csv (mai modificato), sources/pdf-ita/, data/*.json
Scrive:  data/glossary_official.csv   glossario da usare nella traduzione automatica
         docs/glossario-conflitti.md  conflitti da far rivedere a Davide

Ogni termine preso dall'SRD viene cercato nel testo ufficiale: se non c'è, lo script si ferma.

Con --manuali (proposta, spenta finché Davide non decide i conflitti in docs/glossario-manuali-conflitti.md)
vale anche data/glossary_manuali.csv, il glossario ricavato dai manuali stampati (scripts/build_glossary_manuali.py).
Precedenza: SRD italiano, poi manuale, poi Crowdin. In pratica, per le sole coppie a confidenza "alta":
  - un termine Crowdin che il manuale conferma passa a Origine "manuale" (la traduzione non cambia);
  - un termine Crowdin che il manuale stampa diverso prende la forma del manuale (la vecchia resta in
    "Term (IT) Crowdin"), salvo i termini in MANUALI_RIFIUTATI;
  - un termine dell'SRD italiano non cambia mai: se il manuale dice altro resta nel rapporto;
  - i nomi che il glossario non ha si aggiungono con Description "[Manuali] <tipo>".

Uso: python scripts/build_official_glossary.py [--check] [--manuali]
     --check: non scrive, mostra solo i numeri; --manuali: applica anche il glossario dai manuali
"""
import argparse
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import parse_srd_feats_it as feats_it  # noqa: E402
import parse_srd_spells_it as spells_it  # noqa: E402

CROWDIN = ROOT / "data" / "glossary_crowdin.csv"
MANUALI = ROOT / "data" / "glossary_manuali.csv"
OUT_CSV = ROOT / "data" / "glossary_official.csv"
OUT_MD = ROOT / "docs" / "glossario-conflitti.md"
FIELDS = ["Term", "Term (IT)", "Description", "Part of Speech", "Origine", "Term (IT) Crowdin", "Occorrenze SRD IT"]

# Termini di gioco: la forma dell'SRD italiano sostituisce quella di Crowdin.
CONFLITTI = {
    "Range": "Raggio di azione",
    "Caster Level": "Livello dell'incantatore",
    "Spell Level": "Livello dell'incantesimo",
    "Arcane Spell Failure": "Fallimento degli incantesimi arcani",
    "Spell Failure": "Fallimento degli incantesimi",
    "Uncanny Dodge": "Schivare prodigioso",
    "Improved Uncanny Dodge": "Schivare prodigioso migliorato",
    "Cowering": "Tremante",
    "Panicked": "In preda al panico",
    "Cross-Class Skill": "Abilità di classe incrociata",
    "Trained Only": "Solo con addestramento",
    "Armor Check Penalty": "Penalità di armatura alla prova",
    "Language-Dependent": "Dipendente dal linguaggio",
    "Phantasm": "Allucinazione",
    "Tremorsense": "Percezione tellurica",
    "Animal Domain": "Dominio Animale",
    "Plant Domain": "Dominio Vegetale",
    "Knowledge (dungeoneering)": "Conoscenze (dungeon)",
    "Knowledge (religion)": "Conoscenze (religioni)",
    "Yes": "Sì",
}

# Termini che mancano in Crowdin e che l'SRD italiano usa in modo costante.
AGGIUNTE = {
    "Listen": "Ascoltare", "Range Increment": "Incremento di gittata", "Attack Roll": "Tiro per colpire",
    "Skill Check": "Prova di abilità", "Ability Check": "Prova di caratteristica",
    "Spell Resistance": "Resistenza agli incantesimi", "Damage Reduction": "Riduzione del danno",
    "Darkvision": "Scurovisione", "Low-Light Vision": "Visione crepuscolare", "Blindsense": "Percezione cieca",
    "Scent": "Olfatto acuto", "Fast Healing": "Guarigione rapida", "Energy Drain": "Risucchio di energia",
    "Temporary Hit Points": "Punti ferita temporanei", "Hardness": "Durezza", "Line of Sight": "Linea di visuale",
    "Line of Effect": "Linea di effetto", "Coup de Grace": "Colpo di grazia", "Total Defense": "Difesa totale",
    "Fighting Defensively": "Combattere sulla difensiva",
    "Threatened Square": "Quadretto minacciato", "Class Feature": "Privilegio di classe",
    "Favored Class": "Classe preferita", "Total Cover": "Copertura totale", "Total Concealment": "Occultamento totale",
    "Opposed Check": "Prova contrapposta", "Dodge Bonus": "Bonus di schivare", "Deflection Bonus": "Bonus di deviazione",
    "Natural Armor Bonus": "Bonus di armatura naturale", "Armor Bonus": "Bonus di armatura",
    "Shield Bonus": "Bonus di scudo", "Luck Bonus": "Bonus di fortuna", "Circumstance Bonus": "Bonus di circostanza",
    "Competence Bonus": "Bonus di competenza", "Resistance Bonus": "Bonus di resistenza", "Size Bonus": "Bonus di taglia",
    "Improved Grab": "Afferrare migliorato", "Shadowy Illumination": "Illuminazione fioca",
}

# L'SRD usa altre forme, ma la scelta dipende dal contesto o le prove sono poche: decide Davide.
DA_DECIDERE = {
    "Good": ("Bene", "descrittore di incantesimo: l'SRD scrive [Bene]; come allineamento resta \"Buono\""),
    "Evil": ("Male", "descrittore di incantesimo: l'SRD scrive [Male]; come allineamento resta \"Malvagio\""),
    "Scrying": ("Scrutamento", "sottoscuola: l'SRD scrive (Scrutamento); \"Scrutare\" è il nome dell'incantesimo"),
    "Plant": ("Vegetale", "tipo di creatura: l'SRD scrive \"vegetale/vegetali\"; la pianta comune resta \"pianta\""),
    "Dismissible": ("Interrompere", "l'SRD scrive (I) e il verbo \"interrompere\", non \"congedabile\""),
}

# Termini inglesi (minuscolo) per cui si tiene la forma del glossario anche se il manuale stampa altro.
# Revisione dei conflitti di docs/glossario-manuali-conflitti.md del 2026-12-07 (proposta di Claude, chiesta da
# Davide; ogni riga si può cambiare): vale solo con --manuali.
MANUALI_RIFIUTATI = {
    "augment familiar",         # "Aumentare famiglia" è un refuso dell'editore: il termine è "famiglio"
    "tenser's transformation",  # voce SRD: l'SRD italiano scrive TRASFORMAZIONE DEL MAGO (toglie i nomi dei maghi)
    "ventriloquism",            # l'SRD italiano scrive Ventriloquio (7 volte); "Ventriloco" è un titolo isolato del PHB
}
# Forme scelte a mano dopo la stessa revisione: vincono su manuale e Crowdin (con --manuali).
SCELTE = {
    "Temple Raider of Olidammara": ("Predatore di Templi di Olidammara",
                                    "\"di Templi\" come il Perfetto Sacerdote; Olidammara senza accento come nei manuali (96 volte)"),
    "Phieran's Resolve": ("Risolutezza di Phieran", "il dio è Phieran (21 volte nei manuali): \"Pheran\" è un refuso"),
    "Practiced Spellcaster": ("Incantatore Provetto", "l'editore è incoerente: \"Esperto\" 3 volte, \"Provetto\" 15"),
    "Obscure Object": ("Occulta Oggetto", "così l'SRD italiano (8 volte) e il Manuale del Giocatore"),
    "Silvered Claws": ("Artigli Argentati", "forma del Libro delle Imprese Eroiche, maiuscole come il glossario"),
    "Silvered Weapon": ("Arma Argentata", "forma del Libro delle Imprese Eroiche, maiuscole come il glossario"),
    "Initiate of Pistis Sophia": ("Iniziato di Pistis Sophia", "nome proprio; il Libro delle Imprese Eroiche lo scrive così 17 volte"),
    "Tenser's Transformation": ("Trasformazione del Mago", "come l'incantesimo dell'SRD italiano (TRASFORMAZIONE DEL MAGO), che toglie i nomi dei maghi"),
    "Starmantle": ("Manto Stellare", "titolo del Libro delle Imprese Eroiche (12 volte), maiuscole come il glossario"),
}
# Tipo della coppia nel glossario dai manuali -> inizio della Description del glossario Crowdin
MANUALI_KIND = {"incantesimo": "[Spells]", "talento": "[Feats]", "abilità": "[Skills]", "caratteristica": "[",
                "classe base": "[Classes]", "classe di prestigio": "[Classes]", "privilegio di classe": "["}

# Nomi dell'SRD italiano abbinati a mano perché l'overlay usa un altro nome. Livello e scuola controllati.
# (parse_srd_spells_it.py abbina male RIFUGIO e TRASFORMAZIONE: qui sono corretti.)
SPELL_NAMES = {
    "SANTUARIO PRIVATO": "mages-private-sanctum", "TRASFORMAZIONE DEL MAGO": "transformation",
    "RIPARO SICURO": "secure-shelter", "RISATA INCONTENIBILE": "hideous-laughter",
    "SEGUGIO FEDELE": "mages-faithful-hound", "SFERA CONGELANTE": "freezing-sphere",
    "SFERA ELASTICA": "resilient-sphere", "SFERA TELECINETICA": "telekinetic-sphere",
    "TENTACOLI NERI": "black-tentacles", "TRASPORTO VEGETALE": "transport-via-plants",
}
SPELL_SKIP = {"RIFUGIO", "TRASFORMAZIONE", "OCCULTA OGGETTO"}
GENERIC = ("[Spells]", "[Sourcebooks]", "[Feats] Feat", "[Equipment] Equipment", "[Monsters] Monster", "[Classes] Class")
MINORI = {"di", "del", "dello", "della", "dell", "dei", "degli", "delle", "a", "al", "alla", "alle", "ai", "da", "dal",
          "in", "nel", "nella", "nelle", "negli", "con", "su", "sul", "sulla", "per", "e", "ed", "il", "la", "le", "lo",
          "gli", "i", "un", "una", "se", "tramite"}


def strip_html(s):
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</(?:p|h\d|td|li|tr)>", "\n", s)
    return unescape(re.sub(r"<[^>]+>", "", s))


def no_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm_quotes(s):
    return s.replace("’", "'").replace("‘", "'")


def load_corpus():
    parts = [strip_html(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "sources" / "pdf-ita").rglob("*.html"))]
    return re.sub(r"\s+", " ", norm_quotes(" ".join(parts))).lower()


def count(corpus, term):
    t = norm_quotes(term).lower()
    if t not in corpus:  # molto più veloce della regex sui termini assenti
        return 0
    return len(re.findall(r"(?<!\w)" + re.escape(t) + r"(?!\w)", corpus))


def title_it(s):
    words = re.sub(r"\s+", " ", s.strip()).lower().split(" ")
    out = []
    for i, w in enumerate(words):
        if "'" in w:
            pre, post = w.split("'", 1)
            out.append((pre if i and pre in MINORI | {"d", "l", "dall", "sull", "all", "nell"} else pre.capitalize())
                       + "'" + post.capitalize())
        elif i and w in MINORI:
            out.append(w)
        else:
            out.append(re.sub(r"\w", lambda m: m.group(0).upper(), w, count=1))
    return " ".join(out)


def accent_form(term, words_cache):
    """Forma accentata usata dall'SRD, se Crowdin ha perso gli accenti (es. 'Volonta' -> 'Volontà')."""
    out = []
    for w in re.findall(r"\w+|\W+", term):
        wl = w.lower()
        if wl.isalpha() and wl == no_accents(wl) and wl[-1:] in "aeiou":
            forms = words_cache.get(wl)
            if forms and forms.most_common(1)[0][0] != wl and forms.most_common(1)[0][1] >= 5 * max(1, forms.get(wl, 0)):
                best = forms.most_common(1)[0][0]
                w = best.capitalize() if w[0].isupper() else best
                w = best.upper() if term.isupper() and len(term) > 3 else w
        out.append(w)
    return "".join(out)


def load_json(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def spell_conflicts():
    """(EN, nome SRD) per gli incantesimi il cui titolo nell'SRD italiano è diverso dal nome dell'overlay."""
    base = {e["slug"]: e for e in load_json("data/spells.json")}
    ov = load_json("data/i18n/it/spells.json")
    it_map = {e["name"].strip().upper(): e["slug"] for e in ov if e.get("name", "").strip()}
    names = {}
    for f in sorted(spells_it.SOURCES_DIR.glob("incantesimi_*.html")):
        for sp in spells_it.extract_spells_from_html(f):
            n = sp["name_it"].strip()
            if n.upper() in SPELL_SKIP:
                continue
            slug = SPELL_NAMES.get(n.upper()) or spells_it.find_slug_for_spell(n, it_map, it_map, base)
            if slug in base:
                names.setdefault(slug, n)
    ov_name = {e["slug"]: e.get("name", "") for e in ov}
    return [(base[s]["name"].strip(), title_it(n)) for s, n in sorted(names.items())
            if norm_quotes(n).lower() != norm_quotes(ov_name.get(s, "")).lower()]


def feat_names():
    base = load_json("data/feats.json")
    ov = load_json("data/i18n/it/feats.json")
    bm = {e["slug"]: e for e in base}
    m = feats_it.build_it_to_slug_map(base, ov)
    ov_name = {e["slug"]: e.get("name", "") for e in ov}
    names = {}
    for f in ["talentielenco", "talenti_bonusguerriero", "talenti_creazioneoggetto", "talenti_metamagia", "talenti_mostri"]:
        for x in feats_it.extract_feats_from_html(feats_it.SOURCES_DIR / f"{f}.html"):
            s = feats_it.find_slug_for_feat(x, m, bm)
            if s in bm:
                names.setdefault(s, x["name_it"])
    return [(bm[s]["name"].strip(), title_it(n)) for s, n in sorted(names.items())
            if norm_quotes(n).lower() != norm_quotes(ov_name.get(s, "")).lower()]


def load_manuali(path=MANUALI):
    """Coppie a confidenza alta del glossario dai manuali, per termine inglese e tipo; scarta i termini che due
    manuali traducono in modo diverso."""
    if not path.exists():
        sys.exit(f"manca {path.relative_to(ROOT)}: lanciare prima scripts/build_glossary_manuali.py")
    by = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["confidenza"] == "alta":
                by.setdefault((norm_quotes(r["EN"]).strip().lower(), r["tipo"]), []).append(r)
    return {k: v[0] for k, v in by.items() if len({x["IT"].strip().lower() for x in v}) == 1}


def apply_manuali(out, corpus, manuali, senza_conflitti=False):
    """Precedenza SRD italiano > manuale > Crowdin sulle righe del glossario (vedi la docstring del modulo).

    senza_conflitti: dove manuale e Crowdin differiscono resta Crowdin (conflitti ancora da decidere).
    """
    stats = Counter()
    used = set()
    for row in out:
        en = norm_quotes(row["Term"]).strip().lower()
        hits = [(k, m) for k, m in manuali.items() if k[0] == en
                and row["Description"].startswith(MANUALI_KIND.get(k[1]) or "[")]
        if not hits:
            continue
        k, m = hits[0]
        used.add(k)
        same = no_accents(m["IT"].lower()) == no_accents(row["Term (IT)"].lower())
        if row["Origine"] == "srd_it":
            stats["srd_confermato" if same else "srd_diverso"] += 1
        elif same:
            row["Origine"] = "manuale"
            stats["confermato"] += 1
        elif en in MANUALI_RIFIUTATI:
            stats["rifiutato"] += 1
        elif senza_conflitti:
            stats["conflitto_lasciato"] += 1
        else:
            row["Term (IT) Crowdin"] = row["Term (IT)"]
            row["Term (IT)"] = m["IT"]
            row["Origine"] = "manuale"
            row["Occorrenze SRD IT"] = count(corpus, row["Term (IT)"])
            stats["sostituito"] += 1
    seen = {norm_quotes(r["Term"]).strip().lower() for r in out}
    for k, m in sorted(manuali.items()):
        if k in used or k[0] in seen:
            continue
        seen.add(k[0])
        out.append({"Term": m["EN"], "Term (IT)": m["IT"], "Description": f"[Manuali] {m['tipo']} ({m['libro']})",
                    "Part of Speech": "noun", "Origine": "manuale", "Term (IT) Crowdin": "",
                    "Occorrenze SRD IT": count(corpus, m["IT"])})
        stats["aggiunto"] += 1
    return stats


def apply_scelte(out, corpus, scelte=None):
    """Forme scelte a mano (SCELTE): sostituiscono quella del glossario e la ricordano in "Term (IT) Crowdin"."""
    scelte = SCELTE if scelte is None else scelte
    n = 0
    for row in out:
        if row["Term"] in scelte and row["Term (IT)"] != scelte[row["Term"]][0]:
            if not row["Term (IT) Crowdin"]:
                row["Term (IT) Crowdin"] = row["Term (IT)"]
            row["Term (IT)"] = scelte[row["Term"]][0]
            row["Origine"] = "scelta"
            row["Occorrenze SRD IT"] = count(corpus, row["Term (IT)"])
            n += 1
    return n


def build(manuali=False, senza_conflitti=False):
    with open(CROWDIN, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["Term"].strip() and r["Term (IT)"].strip()]
    corpus = load_corpus()
    corpus_na = no_accents(corpus)
    words = {}
    for w, n in Counter(re.findall(r"[a-zà-ù]+", corpus)).items():
        words.setdefault(no_accents(w), Counter())[w] += n

    out, conflicts, seen = [], [], {}
    spell_c, feat_c = dict(spell_conflicts()), dict(feat_names())
    for r in rows:
        en, it = r["Term"].strip(), r["Term (IT)"].strip()
        desc = r["Description"]
        new, kind = it, None
        if en in CONFLITTI and not desc.startswith(("[Spells]", "[Feats] Feat")):
            new, kind = CONFLITTI[en], "termine"
        elif desc.startswith("[Spells] Spell") and en in spell_c:
            new, kind = spell_c[en], "incantesimo"
        elif desc == "[Feats] Feat" and en in feat_c:
            new, kind = feat_c[en], "talento"
        else:
            acc = accent_form(it, words)  # usa solo parole accentate che compaiono davvero nell'SRD
            if acc != it:
                new, kind = acc, "accento"
        if kind and no_accents(new.lower()) == no_accents(it.lower()) and new.lower() != it.lower():
            kind = "accento"
        if kind and new.lower() == it.lower():
            new, kind = it, None
        row = {"Term": en, "Term (IT)": new, "Description": desc, "Part of Speech": r["Part of Speech"],
               "Origine": "srd_it" if kind else "crowdin", "Term (IT) Crowdin": it if kind else "",
               "Occorrenze SRD IT": count(corpus, new)}
        if kind:
            conflicts.append({"tipo": kind, "en": en, "crowdin": it, "srd": new, "n_crowdin": count(corpus, it),
                              "n_srd": row["Occorrenze SRD IT"], "desc": desc})
        out.append(row)
        seen.setdefault(en.lower(), row)

    added = []
    for en, it in AGGIUNTE.items():
        if en.lower() in seen:
            continue
        n = count(corpus, it)
        out.append({"Term": en, "Term (IT)": it, "Description": "[SRD IT] Game term", "Part of Speech": "",
                    "Origine": "srd_it", "Term (IT) Crowdin": "", "Occorrenze SRD IT": n})
        added.append((en, it, n))
    missing = [c["srd"] for c in conflicts if c["tipo"] == "termine" and not c["n_srd"]] + [a[1] for a in added if not a[2]]
    if missing:
        sys.exit(f"termini dichiarati ufficiali ma assenti dall'SRD italiano: {missing}")
    unknown = [en for en in CONFLITTI if en.lower() not in seen]
    if unknown:
        sys.exit(f"termini di CONFLITTI assenti dal glossario Crowdin: {unknown}")

    core = [r for r in out if r["Origine"] == "crowdin" and not r["Description"].startswith(GENERIC)]
    stem = lambda t: re.compile(r"(?<!\w)" + r"\s+".join(
        re.escape(w[:-1]) + r"\w{0,2}" if len(w) >= 4 else re.escape(w) for w in no_accents(t.lower()).split()) + r"(?!\w)")
    unver = [r for r in core if not stem(r["Term (IT)"]).search(corpus_na)]
    dup = {}
    for r in out:
        dup.setdefault(r["Term"].lower(), set()).add(r["Term (IT)"])
    dup = {k: sorted(v) for k, v in dup.items() if len({x.lower() for x in v}) > 1}
    decide = [(en, seen[en.lower()]["Term (IT)"], count(corpus, seen[en.lower()]["Term (IT)"]), it, count(corpus, it), why)
              for en, (it, why) in DA_DECIDERE.items() if en.lower() in seen]
    man = apply_manuali(out, corpus, load_manuali(), senza_conflitti) if manuali else None
    if manuali:
        man["scelta"] = apply_scelte(out, corpus)
    return {"rows": out, "conflicts": conflicts, "added": added, "unver": unver, "dup": dup, "decide": decide,
            "n_crowdin": len(rows), "n_core": len([r for r in out if not r["Description"].startswith(GENERIC)]),
            "manuali": man}


TITOLI = {"termine": "Termini di gioco", "talento": "Nomi dei talenti", "incantesimo": "Nomi degli incantesimi",
          "accento": "Accenti mancanti nel glossario Crowdin"}


def write_md(d):
    by = Counter(c["tipo"] for c in d["conflicts"])
    L = ["# Conflitti tra il glossario Crowdin e l'SRD italiano", "",
         "File generato da `scripts/build_official_glossary.py`: non modificarlo a mano.", "",
         "Confronto tra `data/glossary_crowdin.csv` (mai modificato) e il testo dell'SRD italiano in `sources/pdf-ita/`. "
         "Nella traduzione automatica vale la colonna **SRD italiano**. Davide può confermare o correggere ogni riga.", "",
         "Le colonne **volte** dicono quante volte la forma esatta compare nel testo dell'SRD italiano.", "",
         "## In breve", "",
         "| Gruppo | Righe | Cosa fare |", "|---|---|---|"]
    azione = {"termine": "Confermare: cambiano il testo delle traduzioni", "talento": "Confermare il nome ufficiale",
              "incantesimo": "Scegliere se tenere il nome del mago (Melf, Bigby...)", "accento": "Niente: sono errori di scrittura"}
    for k in TITOLI:
        L.append(f"| {TITOLI[k]} | {by[k]} | {azione[k]} |")
    L += [f"| **Totale conflitti** | **{len(d['conflicts'])}** | su {d['n_crowdin']} termini |",
          f"| Da decidere (non applicati) | {len(d['decide'])} | La scelta dipende dal contesto |",
          f"| Termini aggiunti dall'SRD | {len(d['added'])} | Mancavano in Crowdin |",
          f"| Termini non trovati nell'SRD | {len(d['unver'])} | Verificare sui manuali |",
          f"| Termini con due traduzioni | {len(d['dup'])} | Sceglierne una |", ""]
    for k, titolo in TITOLI.items():
        L += [f"## {titolo}", ""]
        if k == "incantesimo":
            L += ["L'SRD toglie i nomi propri dei maghi (per esempio \"di Melf\") anche dal nome inglese. "
                  "Il Manuale del Giocatore stampato li mantiene.", ""]
        L += ["| Inglese | Crowdin | volte | SRD italiano | volte |", "|---|---|---|---|---|"]
        L += [f"| {c['en']} | {c['crowdin']} | {c['n_crowdin']} | **{c['srd']}** | {c['n_srd']} |"
              for c in sorted((c for c in d["conflicts"] if c["tipo"] == k), key=lambda c: c["en"].lower())]
        L.append("")
    L += ["## Da decidere", "", "Qui il glossario ufficiale **tiene ancora** la forma di Crowdin.", "",
          "| Inglese | Crowdin | volte | SRD italiano | volte | Perché |", "|---|---|---|---|---|---|"]
    L += [f"| {e} | {c} | {nc} | {s} | {ns} | {w} |" for e, c, nc, s, ns, w in d["decide"]]
    L += ["", "## Termini aggiunti dall'SRD italiano", "", "| Inglese | SRD italiano | volte |", "|---|---|---|"]
    L += [f"| {e} | {i} | {n} |" for e, i, n in d["added"]]
    L += ["", "## Termini di gioco di Crowdin non trovati nell'SRD italiano", "",
          "Restano come sono. Spesso l'SRD italiano non tratta l'argomento (mostri, psionica, abilità 3.0).", "",
          ", ".join(f"{r['Term']} = {r['Term (IT)']}" for r in d["unver"]), "",
          "## Termini inglesi con due traduzioni nel glossario", "",
          "Per la traduzione automatica vale la prima riga del glossario.", "",
          "; ".join(f"{k}: {' / '.join(v)}" for k, v in sorted(d["dup"].items())) or "Nessuno.", "",
          "## Errori trovati per strada", "",
          "- `parse_srd_spells_it.py` abbina *Rifugio* a Mage's Private Sanctum: è l'incantesimo Refuge "
          "(nell'SRD: Chr 7, Mag/Str 9). Il nome giusto è *Santuario privato* (Mag/Str 5).",
          "- `parse_srd_spells_it.py` abbina *Trasformazione* (Animale 9, Drd 9, Mag/Str 9) a Transformation "
          "(Mag/Str 6). Il nome giusto è *Trasformazione del mago*.",
          "- Nel glossario Crowdin il termine inglese *Listen to This* è tradotto \"Ascoltare\": sembra l'abilità *Listen*.",
          "- Nell'overlay: *Resistenza dell'Orso di Mass* (manca la \"a\"), *Risata Incantenibile di Tasha* (Incontenibile).", ""]
    OUT_MD.write_text("\n".join(L), encoding="utf-8", newline="\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--manuali", action="store_true", help="applica anche data/glossary_manuali.csv (proposta)")
    ap.add_argument("--senza-conflitti", action="store_true",
                    help="con --manuali: dove manuale e Crowdin differiscono resta Crowdin")
    a = ap.parse_args()
    d = build(manuali=a.manuali, senza_conflitti=a.senza_conflitti)
    if d["manuali"] is not None:
        print("glossario dai manuali:", dict(d["manuali"]))
    print(f"termini Crowdin {d['n_crowdin']}, di gioco {d['n_core']}; conflitti {len(d['conflicts'])}",
          dict(Counter(c["tipo"] for c in d["conflicts"])),
          f"aggiunti {len(d['added'])}, da decidere {len(d['decide'])}, non trovati {len(d['unver'])}, doppi {len(d['dup'])}")
    if a.check:
        return
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(d["rows"])
    write_md(d)
    print(f"scritti {OUT_CSV.relative_to(ROOT)} ({len(d['rows'])} righe) e {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
