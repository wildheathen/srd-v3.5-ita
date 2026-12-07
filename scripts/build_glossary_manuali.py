#!/usr/bin/env python3
"""Glossario EN->IT "ufficiale da manuale": nomi presi affiancando l'edizione inglese e quella italiana dello
stesso manuale (issue #32, HANDOFF.md "Prossimi lavori decisi con Davide", punto 2).

Legge:   data/text-en/<libro>/pNNN.json  (inglese: PDF digitale o OCR)
         data/ocr/<libro>/pNNN.json      (italiano: OCR)
         data/glossary_official.csv, data/*.json e data/i18n/it/*.json (solo per il confronto)
Scrive:  data/glossary_manuali.csv           una riga per coppia accettata, con la prova
         docs/glossario-manuali-conflitti.md  confronto con il glossario ufficiale, conflitti ed errori di OCR

Come si abbina. Le due edizioni hanno lo stesso contenuto ma in ordine diverso (l'italiano è in ordine
alfabetico italiano), quindi l'ordine non basta. Per ogni manuale si estraggono i blocchi di definizione:
  - incantesimi: titolo + scuola + "Level:/Livello:" (scuola, livelli per classe, componenti, tempo di lancio,
    durata, tiro salvezza, resistenza agli incantesimi);
  - talenti: titolo + "Benefit:/Beneficio:" (tipo tra parentesi quadre, prerequisiti, beneficio);
  - abilità: "NOME (INT)" / "NOME (INT)" con caratteristica chiave e vincoli;
  - classi: "Hit Die:/Dado Vita:" e il nome nella frase delle abilità di classe;
  - privilegi di classe: le etichette "Nome (Ex):"/"Nome (Str):" dentro due classi già abbinate, in ordine.
Di ogni blocco si prende un'impronta che non dipende dalla lingua: dadi (2d6), bonus (+2, -4), CD, pagine
citate, punteggi di caratteristica (For 13 = Str 13), livelli (12° = 12th), gradi, monete, percentuali.
Una coppia è accettata solo se i due blocchi rispettano i vincoli rigidi (stessa scuola e stessi livelli,
stesso tipo di talento, stessa caratteristica chiave), se ciascuno è il migliore per l'altro e se il secondo
candidato è staccato di un margine. Le coppie incerte si scartano. I nomi italiani con un probabile errore di
OCR (parola mai vista altrove e a una lettera da una parola frequente, parole attaccate) non entrano nel
glossario: finiscono nel rapporto.

Uso: python scripts/build_glossary_manuali.py [--check]   (--check: non scrive, mostra solo i numeri)
"""
import argparse
import csv
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_CSV = ROOT / "data" / "glossary_manuali.csv"
OUT_MD = ROOT / "docs" / "glossario-manuali-conflitti.md"
OFFICIAL = ROOT / "data" / "glossary_official.csv"
FIELDS = ["EN", "IT", "tipo", "libro", "pagina_en", "pagina_it", "metodo", "confidenza", "pdf_en", "pdf_it", "prova"]

BOOKS = {  # sigla: (titolo inglese, titolo italiano)
    "PH": ("Player's Handbook", "Manuale del Giocatore"),
    "CAr": ("Complete Arcane", "Perfetto Arcanista"),
    "CAd": ("Complete Adventurer", "Perfetto Avventuriero"),
    "CD": ("Complete Divine", "Perfetto Sacerdote"),
    "CW": ("Complete Warrior", "Perfetto Combattente"),
    "BE": ("Book of Exalted Deeds", "Libro delle Imprese Eroiche"),
}

# Soglie dell'abbinamento (misurate sui cinque manuali, vedi docs/glossario-manuali-conflitti.md).
MIN_SCORE = 0.30     # somiglianza minima dell'impronta
MIN_MARGIN = 0.10    # distacco minimo dal secondo candidato, in entrambe le direzioni
HIGH_SCORE = 0.55    # confidenza "alta" sopra questa somiglianza (e margine doppio)

# ---------------------------------------------------------------------------------------------------------
# Lettura e pulizia del testo

LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}


def clean(text):
    """Testo di una pagina: legature, virgolette, trattini, tag HTML e LaTeX dell'OCR, grassetti markdown."""
    for k, v in LIGATURES.items():
        text = re.sub(k + r" ?(?=[a-z])", v, text).replace(k, v)
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = re.sub(r"[–—−]", "-", text)
    text = re.sub(r"\\text\{([^}]*)\}", r"\1", text).replace("$", "")
    text = re.sub(r"<sup>.*?</sup>", "", text)
    text = unescape(re.sub(r"<[^>]+>", " ", text))
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"(?<![\w*])\*(?=\S)|(?<=\S)\*(?![\w*])", "", text)  # corsivo markdown
    return text.replace("\u00a0", " ")


def printed_from_raw(raw):
    """Numero di pagina stampato dall'output grezzo di chandra (Page-Footer/Page-Header con sole cifre)."""
    for m in re.finditer(r'data-label="Page-(?:Footer|Header)"[^>]*>(.*?)</div>', raw or "", re.S):
        s = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if re.fullmatch(r"\d{1,3}", s):
            return int(s)
    return None


def load_book(book, lang, root=ROOT):
    """Righe del manuale: lista di (pagina_pdf, riga). E mappa pagina_pdf -> pagina stampata (o None)."""
    folder = root / "data" / ("text-en" if lang == "en" else "ocr") / book
    lines, printed = [], {}
    for f in sorted(folder.glob("p*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        text = d.get("text_raw") or ""
        if not text.strip():
            continue
        pdf = d["page_pdf"]
        printed[pdf] = d.get("page_printed") or printed_from_raw(d.get("raw_output"))
        for ln in clean(text).split("\n"):
            ln = re.sub(r"\s+", " ", ln).strip()
            if ln:
                lines.append((pdf, ln))
    return lines, printed


def join(lines):
    """Righe -> testo continuo, con le parole spezzate a fine riga ricucite (PDF digitale)."""
    t = "\n".join(lines)
    t = re.sub(r"(?<=[a-zà-ù])-\n(?=[a-zà-ù])", "", t)
    return re.sub(r"\s+", " ", t)


def no_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def key(s):
    """Forma per confrontare due nomi: minuscole, senza accenti, apostrofi e spazi normalizzati."""
    s = no_accents(s.replace("’", "'")).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w' ]+", " ", s)).strip()


MINORI = {"di", "del", "dello", "della", "dell", "dei", "degli", "delle", "a", "al", "allo", "alla", "alle", "ai",
          "agli", "da", "dal", "dalla", "dai", "in", "nel", "nella", "nelle", "negli", "con", "su", "sul", "sulla",
          "per", "e", "ed", "o", "il", "la", "le", "lo", "gli", "i", "un", "una", "contro", "tra", "fra"}
MINOR_EN = {"of", "the", "a", "an", "and", "or", "to", "from", "in", "on", "with", "by", "for", "at", "into", "vs"}


def title_case(s, minor):
    out = []
    for i, w in enumerate(s.lower().split(" ")):
        if "'" in w and i == 0 or "'" in w and w.split("'")[0] not in minor | {"d", "l", "dall", "sull", "all", "nell"}:
            pre, post = w.split("'", 1)
            out.append(pre.capitalize() + "'" + (post.capitalize() if len(pre) <= 4 and pre not in {"s"} else post))
        elif "'" in w:
            pre, post = w.split("'", 1)
            out.append(pre + "'" + post.capitalize())
        elif i and w in minor:
            out.append(w)
        else:
            out.append(re.sub(r"[^\W\d_]", lambda m: m.group(0).upper(), w, count=1))
    return " ".join(out)


def display_name(raw, lang):
    """Nome come lo stampa il manuale; se è tutto maiuscolo, in Title Case (come il glossario ufficiale)."""
    s = re.sub(r"\s+", " ", raw.strip(" .:#-")).strip()
    letters = [c for c in s if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        s = title_case(s, MINORI if lang == "it" else MINOR_EN)
        if lang == "en":
            s = re.sub(r"'S\b", "'s", s)
    return s


# ---------------------------------------------------------------------------------------------------------
# Impronta del contenuto

ABIL = {"str": "STR", "dex": "DEX", "con": "CON", "int": "INT", "wis": "WIS", "cha": "CHA",
        "for": "STR", "des": "DEX", "cos": "CON", "sag": "WIS", "car": "CHA"}


NUM_EN = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine".split())}
NUM_IT = {w: str(i) for i, w in enumerate("zero uno due tre quattro cinque sei sette otto nove".split())} | {"un": "1"}


def features(text, lang):
    """Gettoni che non dipendono dalla lingua: dadi, bonus, CD, pagine, caratteristiche, livelli, gradi, monete."""
    f = Counter()
    t = text
    for a, b in re.findall(r"\b(\d+)d(\d+|%)\b", t):
        f[f"d:{a}d{b}"] += 1
    for s, n in re.findall(r"(?<![\w/+-])([+-]) ?(\d+)\b(?!\s?(?:ft|feet|piedi|m\b|metri|lb|kg|miles|km|%))", t):
        f[f"s:{s}{n}"] += 1
    for n in re.findall(r"\bpages? (\d+)\b" if lang == "en" else r"\bpagin[ae] (\d+)\b", t):
        f[f"p:{n}"] += 1
    for n in re.findall(r"\bDC (\d+)\b" if lang == "en" else r"\bCD (\d+)\b", t):
        f[f"dc:{n}"] += 1
    for n in re.findall(r"\b(\d+) ?%", t):
        f[f"%:{n}"] += 1
    abil = r"\b(Str|Dex|Con|Int|Wis|Cha) (\d+)\b" if lang == "en" else r"\b(For|Des|Cos|Int|Sag|Car) (\d+)\b"
    for a, n in re.findall(abil, t):
        f[f"ab:{ABIL[a.lower()]}{n}"] += 1
    for n in re.findall(r"\b(\d+)(?:st|nd|rd|th)\b" if lang == "en" else r"\b(\d+)°", t):
        f[f"o:{n}"] += 1
    for n in re.findall(r"\b(\d+) ranks?\b" if lang == "en" else r"\b(\d+) grad[oi]\b", t):
        f[f"r:{n}"] += 1
    money = r"\b(\d[\d,]*) gp\b" if lang == "en" else r"\b(\d[\d.]*) mo\b"
    for n in re.findall(money, t):
        f[f"gp:{re.sub(r'[,.]', '', n)}"] += 1
    save_rx = r"\b(Fortitude|Reflex|Will)\b(?= sav)" if lang == "en" else r"\b(Tempra|Riflessi|Volontà)\b"
    for sv in re.findall(save_rx, t):
        f["ts:" + {"Tempra": "Fortitude", "Riflessi": "Reflex", "Volontà": "Will"}.get(sv, sv)] += 1
    nums = NUM_EN if lang == "en" else NUM_IT
    rx = r"\b(\w+) levels? higher" if lang == "en" else r"\b(\w+) livell[oi] (?:più alt|superior)"
    for w in re.findall(rx, t):
        f[f"lv+:{nums.get(w.lower(), w)}"] += 2
    for n in re.findall(r"\b(\d[\d,]*) XP\b" if lang == "en" else r"\b(\d[\d.]*) PE\b", t):
        f[f"xp:{re.sub(r'[,.]', '', n)}"] += 1
    return f


def similarity(a, b):
    """Jaccard pesato tra due impronte."""
    keys = set(a) | set(b)
    if not keys:
        return 0.0
    return sum(min(a[k], b[k]) for k in keys) / sum(max(a[k], b[k]) for k in keys)


# ---------------------------------------------------------------------------------------------------------
# Blocchi di definizione

class Block:
    def __init__(self, kind, name, lang, pdf, idx, head="", body="", hard=None, feats=None, extra=None):
        self.kind, self.name, self.lang, self.pdf, self.idx = kind, name, lang, pdf, idx
        self.head, self.body, self.hard = head, body, hard
        self.feats = feats or Counter()
        self.extra = extra or {}

    def __repr__(self):
        return f"<{self.kind} {self.lang} {self.name!r} p{self.pdf}>"


def is_caps_heading(ln, maxlen=60):
    s = ln.lstrip("#").strip()
    letters = [c for c in s if c.isalpha()]
    return (len(letters) >= 3 and len(s) <= maxlen and all(c.isupper() for c in letters)
            and not s.endswith((".", ",", ";")) and not re.search(r"\d{2,}", s))


def block_text(lines, start, end, cap=9000):
    return join([ln for _, ln in lines[start:end]])[:cap]


# --- incantesimi

SCHOOLS = {"abjuration": "ABJ", "conjuration": "CON", "divination": "DIV", "enchantment": "ENC", "evocation": "EVO",
           "illusion": "ILL", "necromancy": "NEC", "transmutation": "TRS", "universal": "UNI",
           "abiurazione": "ABJ", "evocazione": "CON", "divinazione": "DIV", "ammaliamento": "ENC",
           "invocazione": "EVO", "illusione": "ILL", "necromanzia": "NEC", "trasmutazione": "TRS",
           "universale": "UNI"}
SUBSCHOOLS = {"creation": "creation", "creazione": "creation", "summoning": "summoning", "convocazione": "summoning",
              "calling": "calling", "richiamo": "calling", "healing": "healing", "guarigione": "healing",
              "teleportation": "teleport", "teletrasporto": "teleport", "charm": "charm", "charme": "charm",
              "compulsion": "compulsion", "compulsione": "compulsion", "figment": "figment", "finzione": "figment",
              "glamer": "glamer", "mascheramento": "glamer", "pattern": "pattern", "trama": "pattern",
              "phantasm": "phantasm", "allucinazione": "phantasm", "shadow": "shadow", "ombra": "shadow",
              "scrying": "scrying", "scrutamento": "scrying"}
CLASSES = {"brd": "BRD", "bard": "BRD", "bardo": "BRD", "clr": "CLR", "cleric": "CLR", "chr": "CLR",
           "chierico": "CLR", "drd": "DRD", "druid": "DRD", "druido": "DRD", "pal": "PAL", "paladin": "PAL",
           "paladino": "PAL", "rgr": "RGR", "ranger": "RGR", "sor/wiz": "SW", "mag/str": "SW",
           "sorcerer/wizard": "SW", "mago/stregone": "SW", "stregone/mago": "SW", "sorcerer": "SOR",
           "stregone": "SOR", "wizard": "WIZ", "mago": "WIZ", "wu jen": "WUJ", "warmage": "WMG",
           "mago combattente": "WMG", "hexblade": "HEX", "lama iettatrice": "HEX", "assassin": "ASN",
           "assassino": "ASN", "blackguard": "BKG", "guardia nera": "BKG", "adept": "ADE", "adepto": "ADE",
           "spellthief": "SPT", "ladro di incantesimi": "SPT", "shugenja": "SHU", "sha'ir": "SHA",
           "air": "d-air", "aria": "d-air", "animal": "d-ani", "animale": "d-ani", "chaos": "d-cha", "caos": "d-cha",
           "death": "d-dea", "morte": "d-dea", "destruction": "d-des", "distruzione": "d-des", "earth": "d-ear",
           "terra": "d-ear", "evil": "d-evi", "male": "d-evi", "fire": "d-fir", "fuoco": "d-fir", "good": "d-goo",
           "bene": "d-goo", "healing": "d-hea", "guarigione": "d-hea", "knowledge": "d-kno", "conoscenza": "d-kno",
           "law": "d-law", "legge": "d-law", "luck": "d-luc", "fortuna": "d-luc", "magic": "d-mag", "magia": "d-mag",
           "plant": "d-pla", "vegetale": "d-pla", "protection": "d-pro", "protezione": "d-pro",
           "strength": "d-str", "forza": "d-str", "sun": "d-sun", "sole": "d-sun", "travel": "d-tra",
           "viaggio": "d-tra", "trickery": "d-tri", "inganno": "d-tri", "war": "d-war", "guerra": "d-war",
           "water": "d-wat", "acqua": "d-wat"}
COMPONENTS = {"v": "V", "s": "S", "m": "M", "f": "F", "df": "DF", "fd": "DF", "xp": "XP", "pe": "XP",
              "m/df": "M/DF", "m/fd": "M/DF", "f/df": "F/DF", "f/fd": "F/DF", "corrupt": "COR", "corruzione": "COR"}
UNITS = [(r"standard action|azione standard", "std"), (r"full[- ]round action|azione di round completo|round completo",
         "full"), (r"swift action|azione veloce", "swift"), (r"immediate action|azione immediata", "imm"),
         (r"free action|azione gratuita", "free"), (r"move action|azione di movimento", "move"),
         (r"\brounds?\b", "rnd"), (r"\bmin(?:utes?|\.)?\b|\bminut[oi]\b", "min"), (r"\bhours?\b|\bor[ae]\b", "h"),
         (r"\bdays?\b|\bgiorn[oi]\b", "day"), (r"instantaneous|istantane[ao]", "inst"), (r"permanent|permanente", "perm"),
         (r"concentration|concentrazione", "conc"), (r"\(D\)|\(I\)", "dism")]
SAVES = [(r"fortitude|tempra", "fort"), (r"reflex|riflessi", "ref"), (r"\bwill\b|volont", "will"),
         (r"\bnone\b|nessuno", "none"), (r"negates|nega\b", "neg"), (r"\bhalf\b|dimezza", "half"),
         (r"partial|parziale", "part"), (r"harmless|innocuo", "harm"), (r"disbelief|crederci", "disb")]
SPELL_FIELDS_EN = ["Level", "Components", "Casting Time", "Range", "Target", "Targets", "Area", "Effect",
                   "Duration", "Saving Throw", "Spell Resistance"]
SPELL_FIELDS_IT = ["Livello", "Componenti", "Tempo di lancio", "Raggio di azione", "Bersaglio", "Bersagli", "Area",
                   "Effetto", "Durata", "Tiro salvezza", "Resistenza agli incantesimi"]
CANON_FIELD = dict(zip(SPELL_FIELDS_IT, SPELL_FIELDS_EN)) | {k: k for k in SPELL_FIELDS_EN}


def parse_school(ln):
    s = ln.strip().lstrip("#").strip()
    m = re.match(r"([A-Za-zà-ù]+)\b", s)
    if not m or m.group(1).lower() not in SCHOOLS:
        return None
    rest = s[m.end():]
    if rest and not re.match(r"^\s*(?:[(\[]|$|or\b|o\b|/)", rest):
        return None
    sub = re.search(r"\(([^)]+)\)", rest)
    return SCHOOLS[m.group(1).lower()], SUBSCHOOLS.get((sub.group(1).split(",")[0].strip().lower() if sub else ""), "")


def spell_fields(text, lang):
    labels = SPELL_FIELDS_EN if lang == "en" else SPELL_FIELDS_IT
    rx = re.compile(r"\b(" + "|".join(sorted(map(re.escape, labels), key=len, reverse=True)) + r") ?:", re.I)
    out, marks = {}, list(rx.finditer(text))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        lab = next(lab for lab in labels if lab.lower() == m.group(1).lower())
        out.setdefault(CANON_FIELD[lab], text[m.end():end].strip())
    if marks:
        out["_desc_start"] = marks[-1].end()
    return out


def level_entries(value):
    out = []
    for part in re.split(r",|;", value):
        m = re.match(r"\s*(.+?)\s+(\d)\b", part)
        if m:
            name = re.sub(r"\(.*?\)", "", m.group(1)).strip().lower()
            out.append((CLASSES.get(name, ""), int(m.group(2))))
    return out


def spell_head_feats(fields, lang):
    f = Counter()
    for c, n in level_entries(fields.get("Level", "")):
        f[f"L:{c}{n}"] += 3
    comp = fields.get("Components", "")
    for tok in re.split(r"[,\s]+", comp.split(";")[0]):
        if tok.lower() in COMPONENTS:
            f[f"c:{COMPONENTS[tok.lower()]}"] += 2
    for fld, tag in (("Casting Time", "ct"), ("Duration", "du")):
        v = fields.get(fld, "")
        for rx, u in UNITS:
            if re.search(rx, v, re.I):
                f[f"{tag}:{u}"] += 2
        for n in re.findall(r"\b(\d+)\b", v):
            f[f"{tag}#{n}"] += 1
    for rx, u in SAVES:
        if re.search(rx, fields.get("Saving Throw", ""), re.I):
            f[f"sv:{u}"] += 2
    sr = fields.get("Spell Resistance", "").lower()
    f["sr:" + ("yes" if re.match(r"(yes|sì|si)\b", sr) else "no" if sr.startswith("no") else "?")] += 2
    for fld in ("Target", "Targets", "Area", "Effect"):
        if fld in fields:
            f[f"tg:{fld.rstrip('s')}"] += 1
    return f


def extract_spells(lines, lang, en_names=None):
    level_rx = re.compile(r"^(?:Level|Livello) ?:")
    starts = []
    for i, (pdf, ln) in enumerate(lines):
        if not level_rx.match(ln):
            continue
        j, sch = i - 1, None
        while j >= max(0, i - 3):  # scuola (ed eventuali descrittori su un'altra riga)
            sch = parse_school(lines[j][1])
            if sch:
                break
            if not re.match(r"^\[.*\]$", lines[j][1]):
                j = -1
                break
            j -= 1
        if not sch or j < 1:
            continue
        name, k = heading_name(lines, j - 1, lang, en_names)
        if len(name) > 60 or name.endswith((".", ",", ":")) or re.search(r"\b(?:Level|Livello|Material)\b", name):
            continue
        starts.append((k, i, name, sch))
    blocks = []
    for n, (k, i, name, sch) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else min(len(lines), i + 120)
        text = block_text(lines, i, end)
        fields = spell_fields(text[:1500], lang)
        desc = text[fields.get("_desc_start", 0):]
        levels = level_entries(fields.get("Level", ""))
        if not levels:
            continue
        hard = (sch[0], tuple(sorted(n for _, n in levels)))
        feats = spell_head_feats(fields, lang) + features(desc, lang)
        if sch[1]:
            feats[f"sub:{sch[1]}"] += 2
        blocks.append(Block("incantesimo", name, lang, lines[k][0], k, text[:300], desc, hard, feats,
                            {"school": sch, "levels": levels, "level_text": fields.get("Level", "")[:80]}))
    return blocks


# --- talenti

FEAT_TYPES = {"general": "GEN", "generale": "GEN", "metamagic": "META", "metamagia": "META",
              "item creation": "ITEM", "creazione oggetto": "ITEM", "creazione oggetti": "ITEM", "tactical": "TACT",
              "tattico": "TACT", "divine": "DIV", "divino": "DIV", "wild": "WILD", "selvatico": "WILD",
              "selvaggio": "WILD", "style": "STYLE", "stile": "STYLE", "draconic": "DRAC", "draconico": "DRAC",
              "bardic music": "BARD", "musica bardica": "BARD", "fighter": "FTR", "guerriero": "FTR"}


BRACKETS = re.compile(r"\s*\[([^\]]+)\]")


WIZARD = re.compile(r"^(?:Bigby|Mordenkainen|Otiluke|Tenser|Rary|Melf|Evard|Leomund|Drawmij|Nystul|Tasha|Serten|"
                    r"Nezram|Sertens?|Snilloc|Aganazzar|Lesser|Greater)'s ", re.I)


def srd_forms(name):
    """Forme SRD di un nome del manuale: senza il nome del mago, oppure con "Mage's" al suo posto."""
    m = WIZARD.match(name)
    if not m:
        return []
    rest = name[m.end():]
    return [rest, "Mage's " + rest]


def known_en(name, en_names):
    return en_names is not None and (key(name) in en_names or any(key(f) in en_names for f in srd_forms(name)))


def title_words(s):
    words = [w for w in re.split(r"[\s-]+", s.rstrip(",")) if w]
    return bool(words) and all(w[0].isupper() or w.lower() in MINOR_EN for w in words)


def heading_name(lines, j, lang, en_names=None):
    """Nome del titolo alla riga j; nel PDF digitale inglese un titolo lungo va a capo su due o tre righe."""
    name = BRACKETS.sub("", lines[j][1]).lstrip("#").strip()
    if not name and j > 0:  # "[GENERAL]" da solo: il nome è sulla riga sopra
        j -= 1
        name = BRACKETS.sub("", lines[j][1]).lstrip("#").strip()
    if lang != "en" or j == 0:
        return name, j
    prev = [BRACKETS.sub("", lines[k][1]).strip() for k in (j - 1, j - 2) if k >= 0]
    if en_names is not None:
        for n in (2, 1):  # "OTILUKE'S GREATER" + "DISPELLING" + "SCREEN"
            if len(prev) >= n:
                joined = " ".join(list(reversed(prev[:n])) + [name])
                if known_en(joined, en_names) and all(is_caps_heading(x.rstrip(","), 45) or title_words(x)
                                                      for x in prev[:n]):
                    return joined, j - n
    comma = re.match(r"^(.+),$", prev[0])  # "EXPEDITIOUS RETREAT," + "SWIFT"
    if comma and is_caps_heading(comma.group(1), 45) and is_caps_heading(name, 20):
        return prev[0] + " " + name, j - 1
    if (en_names is not None and is_caps_heading(prev[0], 40) and is_caps_heading(name, 40)
            and key(name) not in en_names and not prev[0].startswith("#") and len(prev[0]) + len(name) <= 50
            and (len(prev) < 2 or not is_caps_heading(prev[1], 60))):
        return prev[0] + " " + name, j - 1
    return name, j


def extract_feats(lines, lang, en_names=None):
    ben_rx = re.compile(r"^(?:Benefits?|Beneficio|Benefici) ?:")
    pre_rx = re.compile(r"^(?:Prerequisites?|Prerequisiti|Prerequisito) ?:")
    starts = []
    for i, (pdf, ln) in enumerate(lines):
        if not ben_rx.match(ln):
            continue
        j = i - 1
        while j >= max(0, i - 14):
            cand = lines[j][1]
            if ben_rx.match(cand):
                break
            types = BRACKETS.findall(cand)
            bare = BRACKETS.sub("", cand).lstrip("#").strip()
            if types and (not bare or is_caps_heading(bare, 70) or (title_words(bare) and len(bare) <= 60)):
                name, k = heading_name(lines, j, lang, en_names)
                starts.append((k, i, name, types[0]))
                break
            if (cand.startswith("#") or is_caps_heading(cand, 45)) and not pre_rx.match(cand):
                name, k = heading_name(lines, j, lang, en_names)
                starts.append((k, i, name, ""))
                break
            j -= 1
    blocks, seen = [], set()
    for n, (k, i, name, typ) in enumerate(starts):
        if k in seen or not name or re.search(r"\b(?:FEATS?|TALENTI|BEHIND THE CURTAIN|DIETRO LE QUINTE)\b", name, re.I):
            continue
        seen.add(k)
        end = starts[n + 1][0] if n + 1 < len(starts) else min(len(lines), i + 60)
        for x in range(i + 1, end):
            ln = lines[x][1]
            if ln.startswith("#") or is_caps_heading(ln, 50):
                end = x
                break
        text = block_text(lines, k + 1, end, 5000)
        t = FEAT_TYPES.get(typ.lower().split(",")[0].strip(), typ.upper() or "")
        feats = features(text, lang)
        pre = re.search(r"(?:Prerequisites?|Prerequisiti|Prerequisito) ?:(.*?)(?:Benefits?|Beneficio|Benefici) ?:",
                        text)
        if pre:
            for tok, c in features(pre.group(1), lang).items():
                feats["pre" + tok] += 2 * c
            feats["has:pre"] += 1
        for lab in (r"Normal|Normale", r"Special|Speciale"):
            if re.search(r"(?:^| )(?:" + lab + r") ?:", text):
                feats["has:" + lab[:4].lower()] += 1
        blocks.append(Block("talento", name, lang, lines[k][0], k, "", text, None, feats,
                            {"type": t, "prereq": pre.group(1).strip()[:200] if pre else ""}))
    return blocks


# --- abilità (capitolo 4 del Manuale del Giocatore)

SKILL_FLAGS = [(r"trained only|solo con addestramento", "TR"),
               (r"armor check penalty|penalit. di armatura alla prova", "ACP")]


ABILITY_NAMES = {"strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"}


def extract_skills(lines, lang, en_names=None):
    rx = re.compile(r"^#*\s*([A-ZÀ-Ù][A-ZÀ-Ù' ()-]+?) ?\((STR|DEX|CON|INT|WIS|CHA|FOR|DES|COS|SAG|CAR)([;,][^)]*)?\)$")
    starts = []
    for i, (pdf, ln) in enumerate(lines):
        m = rx.match(ln)
        skip = 0
        if not m and i + 1 < len(lines):  # titolo a capo: "TUMBLE (DEX; TRAINED ONLY;" + "ARMOR CHECK PENALTY)"
            nxt = lines[i + 1][1]
            if (re.match(r"^[A-ZÀ-Ù' ]+ \((?:STR|DEX|CON|INT|WIS|CHA)[;,][^)]*$", ln)
                    or (is_caps_heading(ln, 30) and re.match(r"^\((?:STR|DEX|CON|INT|WIS|CHA)\b", nxt))):
                m, skip = rx.match(ln + " " + nxt), 1
        if m:
            flags = tuple(sorted(tag for r, tag in SKILL_FLAGS if re.search(r, m.group(3) or "", re.I)))
            starts.append((i, m.group(1).strip(), ABIL[m.group(2).lower()], flags, skip))
    blocks = []
    for n, (i, name, ab, flags, skip) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else min(len(lines), i + 80)
        text = block_text(lines, i + 1 + skip, end, 9000)
        blocks.append(Block("abilità", name, lang, lines[i][0], i, "", text, (ab, flags), features(text, lang)))
    return blocks


# --- classi e privilegi di classe

CLASS_NAME_RX = {
    "en": [re.compile(r"\b[Tt]he ([a-z][\w' -]{2,40}?)'s class skills"),
           re.compile(r"\b[Tt]o qualify to become an? ([a-z][\w' -]{2,40}?), a "),
           re.compile(r"\b[Tt]o qualify as an? ([a-z][\w' -]{2,40}?), a ")],
    "it": [re.compile(r"\bLe abilità di classe (?:dello|della|dell'|degli|delle|del|dei) ?([\w' -]{2,40}?) \(e le"),
           re.compile(r"\bPer diventare (?:uno|una|un'|un) ?([\w' -]{2,40}?), (?:un|il) personaggio")],
}
ABILITY_TAG = {"ex": "EX", "su": "SU", "sp": "SP", "str": "EX", "sop": "SU", "mag": "SP"}
FEATURE_RX = re.compile(r"^([A-ZÀ-Ù][\w' ,/-]{1,50}?) \((Ex|Su|Sp|Str|Sop|Mag)\) ?:")
ARTICLE = re.compile(r"^(?:l'|lo |la |il |gli |i |le |un |uno |una |un')", re.I)


def class_name(lines, i, lang, stop=None):
    text = join([ln for _, ln in lines[i:min(i + 70, stop or len(lines))]])
    found = [m for rx in CLASS_NAME_RX[lang] for m in [rx.search(text)] if m]
    if not found:
        return None
    return ARTICLE.sub("", min(found, key=lambda m: m.start()).group(1).strip())


def extract_classes(lines, lang, en_names=None):
    hd_rx = re.compile(r"^(?:Hit Die|Dado Vita) ?: ?d(\d+)")
    hits = [i for i, (_, ln) in enumerate(lines) if hd_rx.match(ln)]
    blocks = []
    for n, i in enumerate(hits):
        end = hits[n + 1] - 30 if n + 1 < len(hits) else min(len(lines), i + 400)
        end = max(end, i + 5)
        name = class_name(lines, i, lang, hits[n + 1] if n + 1 < len(hits) else None)
        if not name:
            continue
        text = block_text(lines, i, end, 30000)
        hd = int(hd_rx.match(lines[i][1]).group(1))
        sp = re.search(r"(?:Skill Points at Each (?:Additional )?Level|Punti abilità ad? ogni livello"
                       r"(?: addizionale| aggiuntivo)?) ?: ?(\d+)", text)
        feats = features(text, lang)
        req = re.search(r"\b(?:REQUIREMENTS|Requirements|REQUISITI|Requisiti)\b(.*?)"
                        r"(?:CLASS SKILLS|Class Skills|ABILITÀ DI CLASSE|Abilità di classe)",
                        text[:6000])
        if req:
            for tok, c in features(req.group(1)[:900], lang).items():
                if tok.startswith(("r:", "ab:")):  # gradi e caratteristiche: la tabella può finire in mezzo
                    feats["req" + tok] += 3 * c
        # righe della tabella di classe: livello, attacco base, Tempra, Riflessi, Volontà
        ordinal = r"(\d+)(?:st|nd|rd|th)" if lang == "en" else r"(\d+)°"
        rows = re.findall(ordinal + r"\s+([+-]\d+(?:/[+-]\d+)*)\s+([+-]\d+)\s+([+-]\d+)\s+([+-]\d+)\b", text[:12000])
        for row in rows[:20]:
            feats["row:" + ":".join(row)] += 3
        labels, cur = [], None
        for pdf, ln in lines[i:end]:
            fm = FEATURE_RX.match(ln)
            if fm:
                cur = [fm.group(1).strip(), ABILITY_TAG[fm.group(2).lower()], pdf, [ln[fm.end():]]]
                labels.append(cur)
            elif cur is not None and len(cur[3]) < 25:
                cur[3].append(ln)
        labels = [(a, b, c, join(d)) for a, b, c, d in labels]
        hard = (hd, int(sp.group(1)) if sp else None)
        blocks.append(Block("classe", name, lang, lines[i][0], i, "", text, hard, feats,
                            {"labels": labels, "prestige": bool(req)}))
    return blocks


EXTRACTORS = {"incantesimo": extract_spells, "talento": extract_feats, "abilità": extract_skills,
              "classe": extract_classes}
MIN_MARGIN_KIND = {"incantesimo": MIN_MARGIN, "talento": MIN_MARGIN, "abilità": MIN_MARGIN, "classe": 0.16}
MIN_SCORE_KIND = {"incantesimo": 0.45, "talento": 0.40, "abilità": 0.30, "classe": 0.40}
RARE_KINDS = {"talento", "classe"}  # impronte povere: peso per rarità e un gettone raro in comune
DISTINCT = 4  # un gettone è raro se compare in non più di 4 blocchi (EN + IT)
LEN_RATIO = (0.55, 2.6)  # lunghezza del testo italiano / inglese ammessa


# ---------------------------------------------------------------------------------------------------------
# Abbinamento

def compatible(a, b):
    if a.kind != b.kind:
        return False
    la, lb = len(a.body) or 1, len(b.body) or 1
    if a.kind in ("talento", "incantesimo") and min(la, lb) > 150 and not LEN_RATIO[0] <= lb / la <= LEN_RATIO[1]:
        return False
    if a.kind == "talento":
        ta, tb = a.extra["type"], b.extra["type"]
        return not ta or not tb or ta == tb
    if a.kind == "classe":
        return a.hard[0] == b.hard[0] and (a.hard[1] is None or b.hard[1] is None or a.hard[1] == b.hard[1])
    if a.kind == "incantesimo":
        if a.hard != b.hard:
            return False
        sa, sb = a.extra["school"][1], b.extra["school"][1]
        if sa and sb and sa != sb:
            return False
        da = dict((c, n) for c, n in a.extra["levels"] if c)
        db = dict((c, n) for c, n in b.extra["levels"] if c)
        return all(da[c] == db[c] for c in set(da) & set(db))
    return a.hard == b.hard


def match(en_blocks, it_blocks, min_score=MIN_SCORE, min_margin=MIN_MARGIN, rare=False):
    """Coppie (en, it, punteggio, margine) accettate: migliori l'uno per l'altro, con distacco dal secondo.

    La somiglianza pesa ogni gettone con la sua rarità tra i blocchi dello stesso tipo nel manuale (un "+2" c'è
    dappertutto, un "1d12" o un riferimento a un altro talento quasi mai). Una coppia deve condividere almeno un
    gettone raro (presente in non più di DISTINCT blocchi delle due edizioni insieme)."""
    df = Counter()
    for b in list(en_blocks) + list(it_blocks):
        df.update(set(b.feats))
    n = len(en_blocks) + len(it_blocks)
    w = {t: math.log((n + 1) / c) if rare else 1.0 for t, c in df.items()}

    def sim(a, b):
        keys = set(a) | set(b)
        den = sum(max(a[k], b[k]) * w[k] for k in keys)
        return sum(min(a[k], b[k]) * w[k] for k in keys) / den if den else 0.0

    scores = {}
    for i, e in enumerate(en_blocks):
        for j, t in enumerate(it_blocks):
            if compatible(e, t):
                scores[i, j] = sim(e.feats, t.feats)
    by_e, by_t = defaultdict(list), defaultdict(list)
    for (i, j), s in scores.items():
        by_e[i].append((s, j))
        by_t[j].append((s, i))
    out = []
    for i, cands in by_e.items():
        cands.sort(reverse=True)
        s, j = cands[0]
        second_e = cands[1][0] if len(cands) > 1 else 0.0
        back = sorted(by_t[j], reverse=True)
        if back[0][1] != i or (len(back) > 1 and back[1][0] == s):
            continue
        second_t = back[1][0] if len(back) > 1 else 0.0
        margin = s - max(second_e, second_t)
        shared = set(en_blocks[i].feats) & set(it_blocks[j].feats)
        if s >= min_score and margin >= min_margin and (not rare or any(df[t] <= DISTINCT for t in shared)):
            out.append((en_blocks[i], it_blocks[j], s, margin))
    return out


def match_features(ce, ci):
    """Privilegi di due classi abbinate: in ordine, solo se numero e tipo (Ex/Su/Sp) coincidono e ogni coppia ha
    un paragrafo di lunghezza e cifre compatibili."""
    le, li = ce.extra["labels"], ci.extra["labels"]
    if not le or len(le) != len(li) or [x[1] for x in le] != [x[1] for x in li]:
        return []
    seen = {}
    for (en, _, _, pe), (it, _, _, pi) in zip(le, li):
        if seen.setdefault(key(en), key(it)) != key(it):
            return []  # lo stesso privilegio inglese con due nomi italiani: l'ordine non torna
        ratio = (len(pi) + 1) / (len(pe) + 1)
        fe, fi = features(pe, "en"), features(pi, "it")
        if not 0.5 <= ratio <= 2.8 or ((fe or fi) and similarity(fe, fi) < 0.25):
            return []
    out, done = [], set()
    for (en, tag, pe, _), (it, _, pi, _) in zip(le, li):
        if key(en) not in done:
            done.add(key(en))
            out.append((en, it, tag, pe, pi))
    return out


def add_refs(blocks, dictionary):
    """Gettoni "ref:" per i nomi già abbinati citati nel testo (prerequisiti, benefici, requisiti) e "by:" per i
    blocchi già abbinati che citano questo blocco (Attacco Poderoso è nei prerequisiti di Incalzare)."""
    names = sorted((n for n in dictionary if len(n) >= 4), key=len, reverse=True)
    for b in blocks:
        b.feats = Counter({k: v for k, v in b.feats.items() if not k.startswith(("ref:", "by:"))})
    if not names:
        return
    rx = re.compile(r"(?<![\w'])(" + "|".join(re.escape(n) for n in names) + r")(?![\w'])")
    bodies = [(b, key(b.body)) for b in blocks]
    for b, body in bodies:
        for m in rx.findall(body):
            b.feats["ref:" + dictionary[m]] += 2
    for b, _ in bodies:
        own = key(display_name(b.name, b.lang))
        if len(own) < 4:
            continue
        pat = re.compile(r"(?<![\w'])" + re.escape(own) + r"(?![\w'])")
        for c, body in bodies:
            ck = key(display_name(c.name, c.lang))
            if c is not b and ck in dictionary and pat.search(body):
                b.feats["by:" + dictionary[ck]] += 2


# ---------------------------------------------------------------------------------------------------------
# Errori di OCR

def ocr_suspects(name_it, vocab):
    """Motivi per cui un nome italiano sembra un errore di OCR (lista vuota se sembra pulito)."""
    why = []
    for w in re.findall(r"[A-Za-zÀ-ÿ]+", name_it):
        if re.search(r"[a-zà-ù][A-ZÀ-Ù]", w):
            why.append(f"parole attaccate: \"{w}\"")
            continue
        lw = w.lower()
        if len(lw) < 5 or vocab.get(lw, 0) > 1:
            continue
        best = None
        for cand in edits1(lw):
            n = vocab.get(cand, 0)
            if n >= 5 and (best is None or n > best[1]):
                best = (cand, n)
        if best:
            why.append(f"\"{w}\" compare {vocab.get(lw, 0)} volte, \"{best[0]}\" {best[1]}")
    if re.search(r"(?:^|\s)[B-DF-HJ-NP-Z](?:\s|$)", name_it):
        why.append("lettera isolata")
    return why


def edits1(w):
    letters = "abcdefghijklmnopqrstuvwxyzàèéìòù"
    splits = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    return ({a + b[1:] for a, b in splits if b} | {a + c + b[1:] for a, b in splits if b for c in letters}
            | {a + c + b for a, b in splits for c in letters} | {a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1})


def build_vocab(root=ROOT):
    """Frequenza delle parole italiane: tutte le pagine OCR italiane + l'SRD italiano."""
    vocab = Counter()
    for f in (root / "data" / "ocr").glob("*/p*.json"):
        t = json.loads(f.read_text(encoding="utf-8")).get("text_raw") or ""
        vocab.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]+", clean(t)))
    for f in (root / "sources" / "pdf-ita").rglob("*.html"):
        t = unescape(re.sub(r"<[^>]+>", " ", f.read_text(encoding="utf-8")))
        vocab.update(w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]+", t))
    return vocab


def occurrences(text_key, name):
    k = key(name)
    if not k:
        return 0
    return len(re.findall(r"(?<![\w'])" + re.escape(k) + r"(?![\w'])", text_key))


# ---------------------------------------------------------------------------------------------------------
# Nomi inglesi canonici (dai dati) e glossario ufficiale

def load_json(rel, root=ROOT):
    p = root / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def english_names(root=ROOT):
    """key(nome) -> nome com'è nei dati (per non lasciare 'COBRA'S BREATH' in maiuscolo)."""
    out = {}
    for cat in ("spells", "feats", "skills", "classes"):
        for e in load_json(f"data/{cat}.json", root):
            n = (e.get("name") or "").strip()
            if n:
                out.setdefault(key(n), n)
                inv = re.match(r"^(.+?), (Greater|Lesser|Mass|Superior|Improved|Swift|Epic)$", n)
                if inv:  # "Invisibility, Superior" è stampato "SUPERIOR INVISIBILITY"
                    out.setdefault(key(inv.group(2) + " " + inv.group(1)), n)
    return out


def load_official(path=OFFICIAL):
    rows = defaultdict(list)
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rows[key(r["Term"])].append(r)
    return rows


def overlay_names(root=ROOT):
    """key(nome inglese) -> nome italiano dell'overlay (incantesimi, talenti, abilità, classi)."""
    out = {}
    for cat in ("spells", "feats", "skills", "classes"):
        base = {e["slug"]: e.get("name", "") for e in load_json(f"data/{cat}.json", root)}
        for e in load_json(f"data/i18n/it/{cat}.json", root):
            if e.get("name") and base.get(e["slug"]):
                out.setdefault(key(base[e["slug"]]), e["name"])
    return out


# ---------------------------------------------------------------------------------------------------------
# Costruzione

def page_label(printed, pdf):
    p = printed.get(pdf)
    return str(p) if p else f"pdf {pdf}"


def evidence(e, t, s, m):
    if e.kind == "incantesimo":
        return f"{e.extra['level_text']} = {t.extra['level_text']}; impronta {s:.2f}, distacco {m:.2f}"
    if e.kind == "talento":
        typ = e.extra["type"] or "-"
        return (f"tipo {typ}; prerequisiti \"{e.extra['prereq'][:60]}\" = \"{t.extra['prereq'][:60]}\"; "
                f"impronta {s:.2f}, distacco {m:.2f}")
    if e.kind == "classe":
        return f"Dado Vita d{e.hard[0]}, punti abilità {e.hard[1]}; impronta {s:.2f}, distacco {m:.2f}"
    return f"caratteristica {e.hard[0]} {'/'.join(e.hard[1])}; impronta {s:.2f}, distacco {m:.2f}"


METODO = {"incantesimo": "blocco incantesimo: scuola e livelli uguali, impronta",
          "talento": "blocco talento: tipo uguale, impronta di prerequisiti e beneficio",
          "abilità": "blocco abilità: caratteristica chiave e vincoli uguali, impronta",
          "classe": "blocco classe: Dado Vita e punti abilità uguali, impronta"}


def run_kind(kind, per_book, refs=None):
    if refs is not None:
        for eb, ib in per_book.values():
            add_refs(eb, refs["en"])
            add_refs(ib, refs["it"])
    return {book: match(eb, ib, MIN_SCORE_KIND[kind], MIN_MARGIN_KIND[kind], rare=kind in RARE_KINDS)
            for book, (eb, ib) in per_book.items()}


def build(root=ROOT, books=BOOKS, vocab=None):
    vocab = build_vocab(root) if vocab is None else vocab
    en_names = english_names(root)
    texts, printed, blocks = {}, {}, defaultdict(dict)
    for book in books:
        en_lines, en_pr = load_book(book, "en", root)
        it_lines, it_pr = load_book(book, "it", root)
        if not en_lines or not it_lines:
            continue
        texts[book] = key(join([ln for _, ln in it_lines]))
        printed[book] = (en_pr, it_pr)
        for kind, fn in EXTRACTORS.items():
            blocks[kind][book] = (fn(en_lines, "en", en_names), fn(it_lines, "it", en_names))

    # nomi ripetuti come titolo nello stesso manuale: almeno uno è sbagliato (es. "Mantello del caos" due volte)
    repeated = set()
    for kind, per_book in blocks.items():
        for book, (eb, ib) in per_book.items():
            for lang, bl in (("en", eb), ("it", ib)):
                c = Counter(key(b.name) for b in bl)
                repeated |= {(kind, book, lang, k) for k, n in c.items() if n > 1}

    # primo giro su tutto; poi talenti e classi di nuovo, con i nomi già abbinati citati nel testo
    pairs = {kind: run_kind(kind, per_book) for kind, per_book in blocks.items()}
    for _ in range(3):
        refs = {"en": {}, "it": {}}
        for kind in ("abilità", "talento", "incantesimo", "classe"):
            for book, ps in pairs[kind].items():
                for e, t, s, m in ps:
                    ek = key(display_name(e.name, "en"))
                    if kind == "incantesimo" and len(ek.split()) < 2:
                        continue  # "light", "shield", "mount": parole comuni, non citazioni
                    if s >= HIGH_SCORE and not ocr_suspects(t.name, vocab):
                        refs["en"].setdefault(ek, ek)
                        refs["it"].setdefault(key(display_name(t.name, "it")), ek)
        for kind in ("talento", "classe"):
            pairs[kind] = run_kind(kind, blocks[kind], refs)

    rows, suspects, stats = [], [], {}
    for kind, per_book in pairs.items():
        for book, ps in per_book.items():
            en_pr, it_pr = printed[book]
            eb, ib = blocks[kind][book]
            st = stats.setdefault(book, {})
            st[kind] = [len(eb), len(ib), len(ps)]
            for e, t, s, m in ps:
                conf = "alta" if s >= HIGH_SCORE and m >= 2 * MIN_MARGIN else "media"
                en = en_names.get(key(display_name(e.name, "en")), display_name(e.name, "en"))
                it = display_name(t.name, "it")
                if kind == "classe":
                    it = title_case(it, MINORI)
                    en = en_names.get(key(en), title_case(en, MINOR_EN))
                tipo = ("classe di prestigio" if e.extra["prestige"] else "classe base") if kind == "classe" else kind
                if kind == "abilità" and key(e.name) in ABILITY_NAMES:
                    tipo = "caratteristica"
                occ = occurrences(texts[book], it)
                row = {"EN": en, "IT": it, "tipo": tipo, "libro": book, "pagina_en": page_label(en_pr, e.pdf),
                       "pagina_it": page_label(it_pr, t.pdf), "metodo": METODO[kind], "confidenza": conf,
                       "pdf_en": e.pdf, "pdf_it": t.pdf,
                       "prova": evidence(e, t, s, m) + f"; nome italiano {occ} volte nel manuale"}
                why = ocr_suspects(it, vocab)
                if (kind, book, "it", key(t.name)) in repeated or (kind, book, "en", key(e.name)) in repeated:
                    why.append("titolo ripetuto due volte nello stesso manuale")
                (suspects.append(row | {"motivo": "; ".join(why)}) if why else rows.append(row))
                if kind != "classe":
                    continue
                feats = match_features(e, t)
                pv = st.setdefault("privilegio", [0, 0, 0])
                pv[0] += len(e.extra["labels"])
                pv[1] += len(t.extra["labels"])
                pv[2] += len(feats)
                for fen, fit, tag, pe, pi in feats:
                    it2 = display_name(fit, "it")
                    frow = {"EN": display_name(fen, "en"), "IT": it2, "tipo": "privilegio di classe", "libro": book,
                            "pagina_en": page_label(en_pr, pe), "pagina_it": page_label(it_pr, pi),
                            "metodo": "privilegio: stessa posizione e tipo nella classe abbinata", "confidenza": "media",
                            "pdf_en": pe, "pdf_it": pi,
                            "prova": f"classe {en} = {it}; ({tag}), stessa sequenza di privilegi con cifre compatibili"}
                    why = ocr_suspects(it2, vocab)
                    (suspects.append(frow | {"motivo": "; ".join(why)}) if why else rows.append(frow))
    # uno stesso privilegio compare in più classi dello stesso manuale: una riga sola
    uniq = {}
    for r in rows:
        uniq.setdefault((r["libro"], r["tipo"], key(r["EN"]), key(r["IT"])), r)
    rows = sorted(uniq.values(), key=lambda r: (r["libro"], r["tipo"], r["EN"].lower()))
    return {"rows": rows, "suspects": suspects, "stats": stats, "texts": texts}


OFFICIAL_KIND = {"incantesimo": "[Spells]", "talento": "[Feats]", "abilità": "[Skills]", "caratteristica": "[", "classe base": "[Classes]",
                 "classe di prestigio": "[Classes]"}
KNOWN_KINDS = ("[Spells]", "[Feats]", "[Skills]", "[Classes]")


def compare(rows, official, overlay, texts=None):
    """Confronto con il glossario ufficiale: confermati, nuovi, conflitti. E coerenza interna tra i manuali.

    Se il glossario ha più righe per lo stesso termine inglese si usano quelle della stessa categoria
    (Heal: incantesimo "Guarigione", abilità "Guarire")."""
    conf, new, confl = [], [], []
    for r in rows:
        off = official.get(key(r["EN"]))
        it_key = key(r["IT"])
        if not off:
            for f in srd_forms(r["EN"]):  # l'SRD toglie il nome del mago anche dal nome italiano
                if official.get(key(f)):
                    off = official[key(f)]
                    it_key = key(re.sub(r" (?:di|del) [A-Z]\w+$", "", r["IT"]))
                    break
        if not off:
            new.append(r)
            continue
        same = [o for o in off if o["Description"].startswith(OFFICIAL_KIND.get(r["tipo"], "\0"))]
        its = {key(o["Term (IT)"]) for o in (same or off)}
        if it_key in its or key(r["IT"]) in its:
            conf.append(r)
            continue
        if not same and all(o["Description"].startswith(KNOWN_KINDS) for o in off):
            new.append(r)  # stesso nome, altra voce (il privilegio Moment of Clarity non è l'incantesimo)
            continue
        off = same or off
        x = r | {"ufficiale": " / ".join(sorted({o["Term (IT)"] for o in off})),
                 "origine": " / ".join(sorted({o["Origine"] for o in off})),
                 "overlay": overlay.get(key(r["EN"]), "")}
        if texts:
            t = texts[r["libro"]]
            x["volte"] = (occurrences(t, r["IT"]), max(occurrences(t, o["Term (IT)"]) for o in off))
        confl.append(x)
    by_en = defaultdict(set)
    for r in rows:
        by_en[(key(r["EN"]), r["tipo"])].add((r["IT"], r["libro"]))
    internal = {k: v for k, v in by_en.items() if len({key(i) for i, _ in v}) > 1}
    return conf, new, confl, internal


def flag_by_official(d, official):
    """Sposta tra gli errori di OCR le coppie il cui nome italiano compare solo nel titolo (una volta) mentre la
    forma del glossario ufficiale compare nel testo dello stesso manuale (Robustesza / Robustezza)."""
    _, _, confl, _ = compare(d["rows"], official, {}, d["texts"])
    bad = {}
    for r in confl:
        mine, theirs = r["volte"]
        if mine <= 1 and theirs >= 1:
            bad[(r["libro"], r["tipo"], r["EN"], r["IT"])] = (
                f"il nome compare solo nel titolo; \"{r['ufficiale']}\" (glossario) compare {theirs} volte nel manuale")
    keep = []
    for r in d["rows"]:
        why = bad.get((r["libro"], r["tipo"], r["EN"], r["IT"]))
        (d["suspects"].append(r | {"motivo": why}) if why else keep.append(r))
    d["rows"] = keep


def write_csv(rows, path=OUT_CSV):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def md_escape(s):
    return str(s).replace("|", "\\|")


def write_md(d, conf, new, confl, internal, path=OUT_MD):
    rows = d["rows"]
    L = ["# Glossario dai manuali: confronto con il glossario ufficiale", "",
         "File generato da `scripts/build_glossary_manuali.py`: non modificarlo a mano.", "",
         "Le coppie EN->IT vengono dall'edizione inglese e da quella italiana dello stesso manuale "
         "(`data/text-en/` e `data/ocr/`), abbinate per contenuto; ogni riga di `data/glossary_manuali.csv` "
         "ha libro, pagine e prova. Il glossario usato dalla traduzione (`data/glossary_official.csv`) "
         "**non cambia** finché Davide non decide i conflitti qui sotto.", "",
         "Pagine: numero stampato se il manuale lo mostra, altrimenti `pdf N` = file `pNNN.json`.", "",
         "## In breve", "", "| Misura | Valore |", "|---|---|",
         f"| Coppie accettate | {len(rows)} |",
         f"| Confermate dal glossario ufficiale | {len(conf)} |",
         f"| Nuove (il termine inglese non c'è nel glossario) | {len(new)} |",
         f"| In conflitto con il glossario ufficiale | {len(confl)} |",
         f"| Stesso termine inglese tradotto diversamente in due manuali | {len(internal)} |",
         f"| Scartate per probabile errore di OCR | {len(d['suspects'])} |", "",
         "Confidenza: **alta** se l'impronta è simile almeno al 55% e staccata di almeno 0,20 dal secondo candidato; "
         "**media** le altre coppie accettate e tutti i privilegi di classe (abbinati per posizione).", "",
         "Limiti: si abbina solo ciò che ha un blocco di definizione riconoscibile in entrambe le edizioni. I talenti "
         "con impronta povera (\"+2 a due abilità\") restano spesso fuori; oggetti magici, condizioni e termini di "
         "regola non sono ancora coperti. Gli errori di OCR che danno parole vere (\"Più Veloce\" per \"Piè Veloce\") "
         "non si riconoscono da soli: se il glossario ha un'altra forma finiscono tra i conflitti.", "",
         "### Blocchi trovati e abbinati, per manuale", "",
         "Coppie prima di togliere gli errori di OCR e i doppioni; per i privilegi: etichette EN, etichette IT, coppie.", "",
         "| Manuale | Tipo | Blocchi EN | Blocchi IT | Coppie |", "|---|---|---|---|---|"]
    for book, st in d["stats"].items():
        for kind, (a, b, c) in st.items():
            L.append(f"| {BOOKS[book][0]} | {kind} | {a} | {b} | {c} |")
    by_kind = Counter(r["tipo"] for r in rows)
    L += ["", "### Coppie per tipo", "", "| Tipo | Coppie | Confermate | Nuove | Conflitti |", "|---|---|---|---|---|"]
    ck = Counter(r["tipo"] for r in conf)
    nk = Counter(r["tipo"] for r in new)
    xk = Counter(r["tipo"] for r in confl)
    for k, n in by_kind.most_common():
        L.append(f"| {k} | {n} | {ck[k]} | {nk[k]} | {xk[k]} |")
    L += ["", "## Conflitti con il glossario ufficiale", "",
          "Il manuale stampa un nome diverso da quello del glossario usato oggi. Colonna **Origine**: da dove "
          "viene la forma del glossario (`crowdin` o `srd_it`). Davide sceglie riga per riga; finché non "
          "decide, la traduzione usa il glossario ufficiale.", "",
          "Colonna **volte**: quante volte la forma del manuale e quella del glossario compaiono nel testo italiano "
          "dello stesso manuale.", "",
          "| Inglese | Manuale | Glossario | Origine | volte | Tipo | Libro | Pagina EN | Pagina IT | Prova |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(confl, key=lambda r: (r["tipo"], r["EN"].lower())):
        volte = "{} / {}".format(*r["volte"]) if r.get("volte") else ""
        L.append("| " + " | ".join(md_escape(x) for x in (
            r["EN"], f"**{r['IT']}**", r["ufficiale"], r["origine"], volte, r["tipo"], r["libro"], r["pagina_en"],
            r["pagina_it"], r["prova"])) + " |")
    L += ["", "## Stesso termine, due traduzioni in due manuali", "",
          "Ristampe tradotte in modo diverso (o un abbinamento sbagliato): vanno viste a mano.", "",
          "| Inglese | Traduzioni (manuale) |", "|---|---|"]
    for (k, tipo), v in sorted(internal.items()):
        en = next(r["EN"] for r in rows if key(r["EN"]) == k)
        L.append(f"| {md_escape(en)} ({tipo}) | " + "; ".join(f"{md_escape(i)} ({b})" for i, b in sorted(v)) + " |")
    L += ["", "## Nomi italiani scartati per probabile errore di OCR", "",
          "Non sono nel glossario. Da controllare sulla pagina italiana.", "",
          "| Inglese | Testo OCR | Motivo | Libro | Pagina EN | Pagina IT |", "|---|---|---|---|---|---|"]
    for r in sorted(d["suspects"], key=lambda r: (r["libro"], r["EN"].lower())):
        L.append("| " + " | ".join(md_escape(x) for x in (r["EN"], r["IT"], r["motivo"], r["libro"],
                                                               r["pagina_en"], r["pagina_it"])) + " |")
    L.append("")
    path.write_text("\n".join(L), encoding="utf-8", newline="\n")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    d = build()
    official = load_official()
    flag_by_official(d, official)
    conf, new, confl, internal = compare(d["rows"], official, overlay_names(), d["texts"])
    for book, st in d["stats"].items():
        print(book, {k: tuple(v) for k, v in st.items()})
    print(f"coppie {len(d['rows'])}: confermate {len(conf)}, nuove {len(new)}, conflitti {len(confl)}; "
          f"doppie tra manuali {len(internal)}; scartate per OCR {len(d['suspects'])}")
    print(dict(Counter(r["tipo"] for r in d["rows"])), dict(Counter(r["confidenza"] for r in d["rows"])))
    if a.check:
        return
    write_csv(d["rows"])
    write_md(d, conf, new, confl, internal)
    print(f"scritti {OUT_CSV.relative_to(ROOT)} e {OUT_MD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
