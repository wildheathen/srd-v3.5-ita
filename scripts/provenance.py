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
    "classes": ["desc_html"],
    "monsters": ["desc_html"],
    "races": ["desc_html", "traits"],
    "skills": ["desc_html", "check", "action", "try_again", "special", "synergy",
               "restriction", "untrained", "benefit"],
    "rules": ["desc_html"],
}

BASE_FIELDS = ["language", "text_origin", "book_id", "page_printed_en", "page_pdf_en"]
TEXT_FIELDS = ["language", "text_origin", "translated_from", "translation_model", "translation_date"]
OVERLAY_FIELDS = TEXT_FIELDS + ["book_id_it", "page_printed_it", "page_pdf_it"]
ALL_FIELDS = set(BASE_FIELDS) | set(OVERLAY_FIELDS)

_IT_WORDS = set("il lo la i gli le un una di del della dei delle che per con non sono è nel nella al alla "
                "da dal si questo può come ogni".split())
_EN_WORDS = set("the of and to is that with for are this as can by from you it if or an be on at not "
                "which each".split())


def plain(value):
    """Testo senza HTML, con gli spazi normalizzati."""
    if isinstance(value, list):
        value = " ".join(map(str, value))
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return " ".join(text.split())


def words(value):
    return re.findall(r"[a-zàèéìòù0-9]+", plain(value).lower())


def is_italian(text):
    """Vero se tra le parole comuni riconosciute almeno il 55% sono italiane.

    Soglia scelta sui dati: sotto ci sono testi inglesi con le sole etichette tradotte (fino a 0,51),
    sopra testi italiani che contengono una tabella inglese (da 0,56).
    """
    w = words(text)
    it, en = sum(x in _IT_WORDS for x in w), sum(x in _EN_WORDS for x in w)
    return it > 0 and it / (it + en) >= 0.55


def translated_text(overlay, base, cat):
    """Testo dell'overlay che differisce dall'inglese; None se l'overlay non ha testo."""
    fields = [f for f in MAIN_TEXT[cat] if overlay.get(f)]
    if not fields:
        return None
    return " ".join(plain(overlay[f]) for f in fields if plain(overlay[f]) != plain(base.get(f)))


def set_fallback(entry):
    """Il testo mostrato è inglese: non è una traduzione, quindi non ha un'origine propria."""
    for f in TEXT_FIELDS:
        if f != "language":  # toglierlo e rimetterlo cambierebbe l'ordine dei campi a ogni giro
            entry.pop(f, None)
    entry["language"] = "en"


def refresh_after_import(new, old, base, cat):
    """Dopo un import da Crowdin: se il testo è cambiato, l'origine dichiarata prima non vale più."""
    if cat not in MAIN_TEXT:
        return
    if old and all(plain(new.get(f)) == plain(old.get(f)) for f in MAIN_TEXT[cat]):
        return
    for f in TEXT_FIELDS:
        new.pop(f, None)
    text = translated_text(new, base, cat)
    if text is None:
        return
    if is_italian(text):
        new["language"], new["text_origin"] = "it", "unknown"
    else:
        set_fallback(new)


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


class Corpus:
    """Testi ufficiali presenti nel repo: dice quanta parte di un testo vi compare parola per parola."""

    N = 5               # sequenze di 5 parole
    MIN_GRAMS = 8       # testi più corti: troppo poco per decidere
    THRESHOLD = 0.90    # soglia per dire "è quel testo"

    def __init__(self, paths):
        self._grams = set()
        for p in paths:
            self._grams.update(self._split(p.read_text(encoding="utf-8")))

    def _split(self, text):
        w = words(text)
        return [" ".join(w[i:i + self.N]) for i in range(len(w) - self.N + 1)]

    def contains(self, text):
        grams = self._split(text)
        if len(grams) < self.MIN_GRAMS:
            return False
        return sum(g in self._grams for g in grams) / len(grams) >= self.THRESHOLD
