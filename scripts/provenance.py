"""Regole comuni sulla provenienza dei testi (issue #32, tappa 2). Solo libreria standard.

Usato da migrate_provenance.py (valorizza i campi) e da crowdin_sync.py (li conserva o li azzera
quando Crowdin cambia il testo). I campi sono descritti in schemas/entry-*.schema.json.
"""

import html
import re
import unicodedata

SCHEMA_VERSION = "1.0.0"

# equipment è escluso apposta: non ha un testo, e renderEquipment nell'app mostra a video ogni campo.
CATEGORIES = ["spells", "feats", "classes", "monsters", "races", "skills", "rules"]

# Campi che contengono il testo della voce: da questi si decidono lingua e origine.
MAIN_TEXT = {
    "spells": ["desc_html"],
    "feats": ["desc_html"],
    "classes": ["desc_html", "table_html"],
    "monsters": ["desc_html"],
    "races": ["desc_html", "traits"],
    "skills": ["desc_html", "check", "action", "try_again", "special", "synergy",
               "restriction", "untrained", "benefit"],
    "rules": ["desc_html"],
}

# Testi lunghi che l'app non mostra ma Crowdin traduce: se cambiano è cambiato il testo, non un campo breve.
HIDDEN_TEXT = {"classes": ["desc_html_dndtools"]}


def text_fields(cat):
    """Tutti i campi di testo della categoria: quelli mostrati (MAIN_TEXT) e quelli nascosti."""
    return MAIN_TEXT.get(cat, []) + HIDDEN_TEXT.get(cat, [])


BASE_FIELDS = ["language", "text_origin", "book_id", "page_printed_en", "page_pdf_en"]
TEXT_FIELDS = ["language", "text_origin", "translated_fields", "translated_from", "translation_model", "translation_date"]
OVERLAY_FIELDS = TEXT_FIELDS + ["book_id_it", "page_printed_it", "page_pdf_it", "unverified_fields",
                              "field_origin"]
ALL_FIELDS = set(BASE_FIELDS) | set(OVERLAY_FIELDS)

# Origini dichiarate da chi scrive il testo: non si possono ricavare dai dati, quindi non si cancellano.
DECLARED = {"machine_from_en", "community"}

# mancano "con", "per", "la", "i", "non": in inglese sono Constitution, "per level", Level Adjustment...
_IT_WORDS = set("il lo gli le un una di del della dei delle che sono è nel nella al alla "
                "da dal si questo può come ogni".split())
# manca "for": in italiano è anche l'abbreviazione di Forza
_EN_WORDS = set("the of and to is that with are this as can by from you it if or an be on at not "
                "which each".split())


def plain(value):
    """Testo senza HTML, con gli spazi normalizzati."""
    if isinstance(value, list):
        value = " ".join(map(str, value))
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return " ".join(text.split())


def words(value):
    return re.findall(r"[a-zàèéìòù0-9]+", plain(value).lower())


def grams(text, n=5):
    """Sequenze di n parole del testo."""
    w = words(text)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def text_language(text):
    """'it', 'en', 'mixed' (parti nelle due lingue) oppure 'unknown' se non ci sono parole riconoscibili."""
    w = words(text)
    it, en = sum(x in _IT_WORDS for x in w), sum(x in _EN_WORDS for x in w)
    if not it + en:
        return "unknown"
    share = it / (it + en)
    return "it" if share >= 0.9 else "en" if share <= 0.1 else "mixed"


def field_language(text, english):
    """Come text_language, ma un testo italiano con pezzi uguali all'inglese (di solito una tabella) è 'mixed'."""
    lang = text_language(text)
    if lang == "it":
        same = [g for g in grams(text) & grams(english) if sum(w.isalpha() and len(w) > 2 for w in g.split()) >= 3]
        if len(same) >= 3:
            return "mixed"
    return lang


def overlay_language(overlay, base, cat):
    """Lingua di tutto il testo che l'app mostra: i campi dell'overlay, più quelli inglesi che non copre.

    Ritorna (lingua, campi tradotti). Lingua None se l'overlay non ha testo.
    """
    if not any(plain(overlay.get(f)) for f in MAIN_TEXT[cat]):
        return None, []
    langs = {}
    for f in MAIN_TEXT[cat]:
        mine, english = plain(overlay.get(f)), plain(base.get(f))
        if mine or english:
            langs[f] = "en" if mine in ("", english) else field_language(mine, english)
    known = set(langs.values()) - {"unknown"}
    lang = "unknown" if not known else known.pop() if len(known) == 1 else "mixed"
    return lang, [f for f, x in langs.items() if x in ("it", "mixed")]


def _set_or_drop(entry, values):
    """Scrive i campi del testo. Chi c'è già resta al suo posto: spostarlo cambierebbe il file a ogni giro."""
    for f in TEXT_FIELDS:
        if f not in values:
            entry.pop(f, None)
    entry.update(values)


def set_text_provenance(entry, base, cat, is_official=lambda text: False):
    """Ricava lingua e origine del testo dell'overlay. Non tocca le origini dichiarate."""
    lang, fields = overlay_language(entry, base, cat)
    if entry.get("text_origin") in DECLARED:
        if lang and "language" not in entry:
            # la lingua si misura anche qui: un testo dichiarato tradotto ma ancora inglese resta 'en'
            entry["language"] = lang if lang in ("en", "mixed") else "it"
            if lang == "mixed":
                entry["translated_fields"] = fields
        return
    if lang is None:
        _set_or_drop(entry, {})
    elif lang == "en":
        # testo ancora inglese: non è una traduzione, quindi non ha un'origine propria
        _set_or_drop(entry, {"language": "en"})
    elif lang == "mixed":
        _set_or_drop(entry, {"language": "mixed", "text_origin": "mixed", "translated_fields": fields})
    elif lang == "it" and is_official(" ".join(plain(entry[f]) for f in fields)):
        _set_or_drop(entry, {"language": "it", "text_origin": "official_it"})
    else:
        _set_or_drop(entry, {"language": lang, "text_origin": "unknown"})


def refresh_after_import(new, old, base, cat):
    """Dopo un import da Crowdin: se il testo è cambiato, origine e revisione dichiarate prima non valgono più.

    L'etichetta della traduzione automatica resta finché la voce ha ancora un campo tradotto così.
    """
    if cat not in MAIN_TEXT:
        return
    if old and all(plain(new.get(f)) == plain(old.get(f)) for f in text_fields(cat)):
        return
    if "reviewed" in new:
        new["reviewed"] = False
    new.pop("translation_source", None)
    still_machine = old and old.get("text_origin") == "machine_from_en" and any(
        plain(new.get(f)) == plain(old.get(f)) not in ("", plain(base.get(f))) for f in text_fields(cat))
    for f in ("language", "translated_fields") if still_machine else TEXT_FIELDS:
        new.pop(f, None)
    if base:
        set_text_provenance(new, base, cat)


def mark_unverified(new, old, base, fields):
    """Campi brevi (nome, scuola, livello, manuale...) cambiati da un import da Crowdin: sono da verificare.

    I testi veri e propri non passano di qui: per loro c'è text_origin = unknown. Una voce nuova (old None)
    ha tutti i campi brevi da verificare.
    """
    if not base:
        return
    old = old or {}
    known = old.get("unverified_fields", [])
    todo = [f for f in fields if new.get(f) and new[f] != base.get(f) and (f in known or new[f] != old.get(f))]
    if todo:
        new["unverified_fields"] = todo
    else:
        new.pop("unverified_fields", None)


class BookCatalog:
    """Dal nome di un libro (inglese o italiano) alla sigla di data/sources.json."""

    def __init__(self, sources, name_map):
        self.codes = set(sources)
        self._by_name = {}
        for code, s in sources.items():
            for key in ("name_it", "name_en"):
                if s.get(key):
                    self._by_name[self._fold(s[key])] = code
        for name, code in name_map.items():
            if code in self.codes:
                self._by_name.setdefault(self._fold(name), code)

    @staticmethod
    def _fold(name):
        try:  # nomi codificati due volte: la u accentata letta come due caratteri
            name = name.encode("latin-1").decode("utf-8")
        except UnicodeError:
            pass
        n = unicodedata.normalize("NFKD", name)
        return " ".join("".join(c for c in n if not unicodedata.combining(c)).casefold().split())

    def find(self, name):
        """Nome esatto, poi senza il suffisso 3.5, poi senza sottotitolo. None se il libro non è in catalogo."""
        name = self._fold(name or "")
        for n in (name, re.sub(r" v?\.?3\.5$", "", name), name.split(":")[0].strip()):
            if n in self._by_name:
                return self._by_name[n]
        return None


def title_key(title):
    """Parole di un titolo, senza il tipo tra quadre: 'CREARE COSTRUTTO [CREAZIONE]' -> {creare, costrutto}."""
    return frozenset(words(re.sub(r"\[.*?\]", "", plain(title)).replace("\u2019", "'")))


def short_title_key(title):
    """Come title_key, ma senza le parentesi: 'ASCOLTARE (SAG)' -> {ascoltare}."""
    return title_key(re.sub(r"\(.*?\)", "", plain(title)))


class Corpus:
    """Testi ufficiali presenti nel repo, divisi per titolo.

    Un testo è ufficiale se compare quasi parola per parola sotto il titolo della voce: trovarlo altrove
    non basta, perché potrebbe essere il testo di un'altra voce (è successo con 'Colpo Terrificante').
    """

    N = 5               # sequenze di 5 parole
    MIN_GRAMS = 8       # testi più corti: troppo poco per decidere
    THRESHOLD = 0.90    # soglia per dire "è quel testo"
    SIMILAR = 0.50      # soglia per dire "è un'altra versione dello stesso testo"

    def __init__(self, folder):
        paths = sorted(p for p in folder.rglob("*") if p.suffix in (".html", ".htm"))
        if not paths:
            raise FileNotFoundError(f"nessun testo in {folder}: senza le fonti non si può stabilire l'origine")
        self._folder = folder
        self._all, self._full, self._short = set(), {}, {}
        for p in paths:
            self._add(p.read_text(encoding="utf-8"))

    def _add(self, text):
        heads = [(m.start(), int(m[1]), m[2]) for m in re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>", text, re.S)]
        self._all |= grams(text, self.N)
        for i, (start, level, title) in enumerate(heads):
            # la sezione finisce al prossimo titolo dello stesso livello o superiore
            end = next((s for s, lv, _ in heads[i + 1:] if lv <= level), len(text))
            section = grams(text[start:end], self.N)
            if len(section) >= self.MIN_GRAMS:
                self._full.setdefault(title_key(title), []).append(section)
                self._short.setdefault(short_title_key(title), []).append(section)

    def _inside(self, found, section, threshold=THRESHOLD):
        return len(found & section) / len(found) >= threshold

    def _candidate(self, text):
        """Sequenze del testo, o None se è troppo corto o non compare nelle fonti."""
        found = grams(text, self.N)
        return found if len(found) >= self.MIN_GRAMS and self._inside(found, self._all) else None

    def has_entry(self, text, titles, majority=False, family=False):
        """Vero se il testo sta sotto uno dei titoli.

        majority: più della metà delle sezioni con quel titolo deve averne un testo simile. Serve per le fonti
        convertite dal PDF: 'Colpo Terrificante' vi compare tre volte, una con il testo di un altro talento.
        family: vale anche un titolo fatto solo di parole del nome ('Elemental' per 'Air Elemental, Large').
        """
        found = self._candidate(text)
        if found is None:
            return False
        for t in titles:
            sections = self._full.get(title_key(t), []) + self._short.get(short_title_key(t), [])
            similar = sum(self._inside(found, s, self.SIMILAR) for s in sections)
            if any(self._inside(found, s) for s in sections) and (not majority or similar * 2 > len(sections)):
                return True
        if family:
            names = [title_key(t) for t in titles]
            return any(self._inside(found, s) for key, sections in self._full.items()
                       if key and any(key < n for n in names) for s in sections)
        return False

    def has_file_text(self, text, name):
        """Vero se il testo sta nel file indicato."""
        found, path = self._candidate(text), self._folder / name
        return found is not None and path.is_file() and self._inside(found, grams(path.read_text(encoding="utf-8"), self.N))
