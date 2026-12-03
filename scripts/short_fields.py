"""Valori brevi dei campi in italiano con regole fisse, senza modello (issue #39). Solo libreria standard.

Gittata, durata, tiro salvezza, tipo dei mostri...: i valori si ripetono moltissimo, quindi si traducono
con un dizionario e poche regole (misure, raggi, gruppi nominali), con le forme dell'SRD italiano
(sources/pdf-ita/10-incantesimi). Le misure seguono scripts/colab/mt_units.py (1 piede = 0,3 m).

Regola di sicurezza: un valore si traduce tutto o niente. Se dopo le regole resta anche una sola parola
inglese, translate() rende None e il valore resta inglese (finisce nell'elenco dei non coperti).
"""

import csv
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "colab"))
from mt_units import convert as _unit_convert, fmt_it, parse_number  # noqa: E402

# ── Misure ─────────────────────────────────────────────────────────────────────

NUM = r"\d{1,3}(?:,\d{3})+(?!\d)|\d+-\d/\d(?!\d)|\d/\d(?!\d)|\d+(?:\.\d+)?"
FT = r"(?:ft\b\.?|feet\b|foot\b)"
_WORDS_N = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
            "nine": 9, "ten": 10, "twelve": 12, "twenty": 20}
_IT_N = {1: "uno", 2: "due", 3: "tre", 4: "quattro", 5: "cinque", 6: "sei", 7: "sette", 8: "otto", 9: "nove",
         10: "dieci", 12: "dodici", 20: "venti"}
NUMW = r"(?:" + "|".join(_WORDS_N) + r")"


def number(s):
    s = s.strip().lower()
    if s in _WORDS_N:
        return _WORDS_N[s]
    return parse_number(s)


def feet(s):
    """'25' -> '7,5 m', '2-1/2' -> '75 cm' (come il manuale e mt_units.py)."""
    v = number(s)
    return None if v is None else _unit_convert(v, "piede", spelled=False)[0]


def miles(s):
    """1 miglio = 1,5 km: è la regola dell'SRD italiano (2 miglia -> 3 km, 5 miglia -> 7,5 km, un miglio -> 1,5 km
    nelle gittate degli incantesimi). mt_units.py non la usa ancora per i testi lunghi."""
    v = number(s)
    return None if v is None else f"{fmt_it(v * 1.5)} km"


def num_it(s):
    """Numero scritto come in italiano: cifre restano cifre, 'two' -> 'due'."""
    s = s.strip()
    if s.lower() in _WORDS_N:
        return _IT_N[_WORDS_N[s.lower()]]
    v = parse_number(s)
    if v is None:
        return None
    return fmt_it(v) if "/" not in s else s


# ── Motore ─────────────────────────────────────────────────────────────────────

_SLOT = re.compile(r"\x00(\d+)\x01")


class Translator:
    """Regole strutturali (regex -> funzione) applicate in ordine, poi un dizionario di frasi in una sola passata.

    Ciò che è tradotto finisce in un segnaposto e non viene più toccato. Alla fine, se fuori dai segnaposto
    resta una lettera (a parte i dadi come 1d6), la traduzione fallisce.
    """

    def __init__(self, rules, words, neutral=r"(?<!\w)(?:\d*d\d+|x\d)", content=()):
        """content: regole il cui risultato è un gruppo nominale. Non può seguire subito un'altra parola tradotta che
        non sia un connettivo: "20-ft.-square structure" diventerebbe "un quadrato con lato di 6 m struttura"."""
        self.content = set(content)
        self.rules = [(re.compile(p, re.I), f) for p, f in rules]
        keys = sorted(words, key=len, reverse=True)
        self.words = {k.lower(): v for k, v in words.items()}
        self.word_re = re.compile(r"(?<![\w'])(" + "|".join(re.escape(k) for k in keys) + r")(?![\w'])", re.I)
        self.neutral = re.compile(neutral, re.I)

    def __call__(self, text):
        src = clean(text)
        if not src:
            return None
        slots, groups = [], set()

        def hold(s, group=False):
            if group:
                groups.add(len(slots))
            slots.append(s)
            return f"\x00{len(slots) - 1}\x01"

        def apply(f):
            def repl(m):
                out = f(m)
                return m.group(0) if out is None else hold(out, f in self.content and not _PREP.match(out))
            return repl

        t = src
        for rx, f in self.rules:
            t = rx.sub(apply(f), t)
        t = self.word_re.sub(lambda m: hold(case_like(m.group(0), self.words[m.group(0).lower()])), t)
        rest = self.neutral.sub(" ", _SLOT.sub(" ", t))
        if re.search(r"[A-Za-z]", rest):
            return None
        if self._salad(t, slots, groups):
            return None
        while _SLOT.search(t):
            t = _SLOT.sub(lambda m: slots[int(m.group(1))], t)
        return tidy(t, src)

    @staticmethod
    def _salad(t, slots, groups):
        """Vero se un gruppo nominale segue, senza connettivo, un altro pezzo tradotto."""
        for m in re.finditer(r"\x00(\d+)\x01(?=[ -]+\x00(\d+)\x01)", t):
            if int(m.group(2)) in groups and not _CONNECT.search(slots[int(m.group(1))]):
                return True
        return False


# un pezzo che comincia così non è un gruppo nominale: può seguire qualsiasi parola
_PREP = re.compile(r"(?:entro|di|centrata|che|fino|ovunque)(?!\w)", re.I)
# dopo queste parole può cominciare un gruppo nominale
_CONNECT = re.compile(r"(?:^|[ '])(?:o|e|poi|più|fino a|entro|di|su|a|con|in un|almeno|ogni|meno|è|massimo|max)$", re.I)


def clean(text):
    if text is None:
        return ""
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(text)))
    t = t.replace("–", "-").replace("—", "-").replace("’", "'").replace(" ", " ")
    # caratteri rovinati nella fonte: "Â–" è un trattino, "Ã—" è il segno per; ">" o '">' è un pezzo di tag HTML
    t = re.sub(r"Â(?=-)", "", t).replace("Ã-", "x")
    t = re.sub(r'^"?>', "", t)
    return " ".join(t.split()).strip()


def case_like(src, it):
    """Maiuscola se l'inglese l'aveva (all'inizio di una parola); i termini propri restano come sono."""
    if it[:1].isupper() or not src[:1].isupper():
        return it
    return it[:1].upper() + it[1:]


def tidy(t, src):
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s+([,;:)\]])", r"\1", t)
    t = re.sub(r"([(\[])\s+", r"\1", t)
    t = re.sub(r",\s+(o|e)\s+", r" \1 ", t)  # "coppia, o branco": in italiano niente virgola prima di o/e
    t = t.strip()
    if src[:1].isupper() and t[:1].islower():
        t = t[:1].upper() + t[1:]
    return t


def _w(words):
    """Dizionario {'a|b': x} -> {'a': x, 'b': x}."""
    out = {}
    for k, v in words.items():
        for kk in k.split("|"):
            out[kk] = v
    return out


# ── Gruppi nominali: "Willing living creature touched" -> "Creatura vivente consenziente toccata" ─────────

# nome inglese -> (singolare, plurale, genere, l'inglese è plurale)
_NOUNS = {}
for _sg, _pl, _it_sg, _it_pl, _g in [
    ("creature", "creatures", "creatura", "creature", "f"),
    ("object", "objects", "oggetto", "oggetti", "m"),
    ("humanoid", "humanoids", "umanoide", "umanoidi", "m"),
    ("animal", "animals", "animale", "animali", "m"),
    ("weapon", "weapons", "arma", "armi", "f"),
    ("corpse", "corpses", "cadavere", "cadaveri", "m"),
    ("ally", "allies", "alleato", "alleati", "m"),
    ("enemy", "enemies", "nemico", "nemici", "m"),
    ("person", "people", "persona", "persone", "f"),
    ("plant", "plants", "vegetale", "vegetali", "m"),
    ("undead", "undead", "non morto", "non morti", "m"),
    ("construct", "constructs", "costrutto", "costrutti", "m"),
    ("outsider", "outsiders", "esterno", "esterni", "m"),
    ("elemental", "elementals", "elementale", "elementali", "m"),
    ("dragon", "dragons", "drago", "draghi", "m"),
    ("vermin", "vermin", "parassita", "parassiti", "m"),
    ("giant", "giants", "gigante", "giganti", "m"),
    ("ooze", "oozes", "melma", "melme", "f"),
    ("aberration", "aberrations", "aberrazione", "aberrazioni", "f"),
    ("magical beast", "magical beasts", "bestia magica", "bestie magiche", "f"),
    ("fey", "fey", "folletto", "folletti", "m"),
    ("subject", "subjects", "soggetto", "soggetti", "m"),
    ("target", "targets", "bersaglio", "bersagli", "m"),
    ("door", "doors", "porta", "porte", "f"),
    ("item", "items", "oggetto", "oggetti", "m"),
    ("magic item", "magic items", "oggetto magico", "oggetti magici", "m"),
    ("arrow", "arrows", "freccia", "frecce", "f"),
    ("projectile", "projectiles", "proiettile", "proiettili", "m"),
    ("ammunition", "ammunition", "munizione", "munizioni", "f"),
    ("shield", "shields", "scudo", "scudi", "m"),
    ("suit of armor", "suits of armor", "armatura", "armature", "f"),
    ("armor", "armors", "armatura", "armature", "f"),
    ("location", "locations", "locazione", "locazioni", "f"),
    ("point", "points", "punto", "punti", "m"),
    ("ray", "rays", "raggio", "raggi", "m"),
    ("spirit", "spirits", "spirito", "spiriti", "m"),
    ("summoned creature", "summoned creatures", "creatura evocata", "creature evocate", "f"),
    ("magical sensor", "magical sensors", "sensore magico", "sensori magici", "m"),
    ("sensor", "sensors", "sensore", "sensori", "m"),
    ("tree", "trees", "albero", "alberi", "m"),
    ("stone", "stones", "pietra", "pietre", "f"),
    ("gem", "gems", "gemma", "gemme", "f"),
    ("rope", "ropes", "corda", "corde", "f"),
    ("hand", "hands", "mano", "mani", "f"),
    ("wall", "walls", "muro", "muri", "m"),
    ("swarm", "swarms", "sciame", "sciami", "m"),
    ("familiar", "familiars", "famiglio", "famigli", "m"),
    ("animal companion", "animal companions", "compagno animale", "compagni animali", "m"),
    ("companion", "companions", "compagno", "compagni", "m"),
    ("mount", "mounts", "cavalcatura", "cavalcature", "f"),
    ("container", "containers", "contenitore", "contenitori", "m"),
    ("ghost", "ghosts", "fantasma", "fantasmi", "m"),
    ("body", "bodies", "corpo", "corpi", "m"),
    ("character", "characters", "personaggio", "personaggi", "m"),
    ("spellcaster", "spellcasters", "incantatore", "incantatori", "m"),
    ("structure", "structures", "struttura", "strutture", "f"),
    ("vehicle", "vehicles", "veicolo", "veicoli", "m"),
    ("ship", "ships", "nave", "navi", "f"),
    ("wand", "wands", "bacchetta", "bacchette", "f"),
    ("potion", "potions", "pozione", "pozioni", "f"),
    ("scroll", "scrolls", "pergamena", "pergamene", "f"),
    ("book", "books", "libro", "libri", "m"),
    ("melee weapon", "melee weapons", "arma da mischia", "armi da mischia", "f"),
    ("ranged weapon", "ranged weapons", "arma a distanza", "armi a distanza", "f"),
    ("natural weapon", "natural weapons", "arma naturale", "armi naturali", "f"),
    ("bow", "bows", "arco", "archi", "m"),
    ("orb", "orbs", "globo", "globi", "m"),
    ("portal", "portals", "portale", "portali", "m"),
    ("holy symbol", "holy symbols", "simbolo sacro", "simboli sacri", "m"),
    ("unholy symbol", "unholy symbols", "simbolo sacrilego", "simboli sacrileghi", "m"),
    ("symbol", "symbols", "simbolo", "simboli", "m"),
    ("spell-like ability", "spell-like abilities", "capacità magica", "capacità magiche", "f"),
    ("spell", "spells", "incantesimo", "incantesimi", "m"),
    ("sword", "swords", "spada", "spade", "f"),
    ("rune", "runes", "runa", "rune", "f"),
    ("chest", "chests", "forziere", "forzieri", "m"),
    ("statue", "statues", "statua", "statue", "f"),
    ("illusion", "illusions", "illusione", "illusioni", "f"),
    ("glyph", "glyphs", "glifo", "glifi", "m"),
    ("trap", "traps", "trappola", "trappole", "f"),
    ("whip", "whips", "frusta", "fruste", "f"),
    ("cloud", "clouds", "nube", "nubi", "f"),
    ("barrier", "barriers", "barriera", "barriere", "f"),
    ("area", "areas", "area", "aree", "f"),
    ("ghoul", "ghouls", "ghoul", "ghoul", "m"),
    ("zombie", "zombies", "zombi", "zombi", "m"),
    ("skeleton", "skeletons", "scheletro", "scheletri", "m"),
]:
    _NOUNS[_sg] = (_it_sg, _it_pl, _g, False)
    _NOUNS[_pl] = (_it_sg, _it_pl, _g, True)

# aggettivo inglese -> (m. sing., f. sing., m. plur., f. plur.); maiuscolo = taglia (come nel manuale)
_ADJ = {}
for _en, _forms in {
    "living": ("vivente", "vivente", "viventi", "viventi"),
    "willing": ("consenziente", "consenziente", "consenzienti", "consenzienti"),
    "dead": ("morto", "morta", "morti", "morte"),
    "unconscious": ("privo di sensi", "priva di sensi", "privi di sensi", "prive di sensi"),
    "corporeal": ("corporeo", "corporea", "corporei", "corporee"),
    "incorporeal": ("incorporeo", "incorporea", "incorporei", "incorporee"),
    "humanoid": ("umanoide", "umanoide", "umanoidi", "umanoidi"),
    "evil": ("malvagio", "malvagia", "malvagi", "malvagie"),
    "good": ("buono", "buona", "buoni", "buone"),
    "chaotic": ("caotico", "caotica", "caotici", "caotiche"),
    "lawful": ("legale", "legale", "legali", "legali"),
    "summoned": ("evocato", "evocata", "evocati", "evocate"),
    "called": ("richiamato", "richiamata", "richiamati", "richiamate"),
    "nonmagical": ("non magico", "non magica", "non magici", "non magiche"),
    "magic": ("magico", "magica", "magici", "magiche"),
    "magical": ("magico", "magica", "magici", "magiche"),
    "unattended": ("incustodito", "incustodita", "incustoditi", "incustodite"),
    "adjacent": ("adiacente", "adiacente", "adiacenti", "adiacenti"),
    "allied": ("alleato", "alleata", "alleati", "alleate"),
    "hostile": ("ostile", "ostile", "ostili", "ostili"),
    "helpless": ("indifeso", "indifesa", "indifesi", "indifese"),
    "intelligent": ("intelligente", "intelligente", "intelligenti", "intelligenti"),
    "sentient": ("senziente", "senziente", "senzienti", "senzienti"),
    "mindless": ("senza mente", "senza mente", "senza mente", "senza mente"),
    "natural": ("naturale", "naturale", "naturali", "naturali"),
    "wooden": ("di legno", "di legno", "di legno", "di legno"),
    "metal": ("di metallo", "di metallo", "di metallo", "di metallo"),
    "small": ("Piccolo", "Piccola", "Piccoli", "Piccole"),
    "tiny": ("Minuscolo", "Minuscola", "Minuscoli", "Minuscole"),
    "diminutive": ("Minuto", "Minuta", "Minuti", "Minute"),
    "fine": ("Piccolissimo", "Piccolissima", "Piccolissimi", "Piccolissime"),
    "medium": ("Medio", "Media", "Medi", "Medie"),
    "large": ("Grande", "Grande", "Grandi", "Grandi"),
    "huge": ("Enorme", "Enorme", "Enormi", "Enormi"),
    "gargantuan": ("Mastodontico", "Mastodontica", "Mastodontici", "Mastodontiche"),
    "colossal": ("Colossale", "Colossale", "Colossali", "Colossali"),
    "other": ("altro", "altra", "altri", "altre"),
    "additional": ("aggiuntivo", "aggiuntiva", "aggiuntivi", "aggiuntive"),
    "single": ("singolo", "singola", "singoli", "singole"),
    "visible": ("visibile", "visibile", "visibili", "visibili"),
    "invisible": ("invisibile", "invisibile", "invisibili", "invisibili"),
    "ethereal": ("etereo", "eterea", "eterei", "eteree"),
    "fallen": ("caduto", "caduta", "caduti", "cadute"),
    "frightened": ("spaventato", "spaventata", "spaventati", "spaventate"),
    "petrified": ("pietrificato", "pietrificata", "pietrificati", "pietrificate"),
    "poisoned": ("avvelenato", "avvelenata", "avvelenati", "avvelenate"),
    "diseased": ("malato", "malata", "malati", "malate"),
    "possessed": ("posseduto", "posseduta", "posseduti", "possedute"),
    "worn": ("indossato", "indossata", "indossati", "indossate"),
    "held": ("impugnato", "impugnata", "impugnati", "impugnate"),
    "nonliving": ("non vivente", "non vivente", "non viventi", "non viventi"),
    "touched": ("toccato", "toccata", "toccati", "toccate"),
    "straight": ("dritto", "dritta", "dritti", "dritte"),
    "masterwork": ("perfetto", "perfetta", "perfetti", "perfette"),
    "ranged": ("a distanza", "a distanza", "a distanza", "a distanza"),
    "invisible": ("invisibile", "invisibile", "invisibili", "invisibili"),
    "sighted": ("dotato di vista", "dotata di vista", "dotati di vista", "dotate di vista"),
    "flying": ("volante", "volante", "volanti", "volanti"),
    "conjured": ("evocato", "evocata", "evocati", "evocate"),
    "undead": ("non morto", "non morta", "non morti", "non morte"),
    "plant": ("vegetale", "vegetale", "vegetali", "vegetali"),
    "stone": ("di pietra", "di pietra", "di pietra", "di pietra"),
    "special": ("speciale", "speciale", "speciali", "speciali"),
    "enemy": ("nemico", "nemica", "nemici", "nemiche"),
    "extraplanar": ("extraplanare", "extraplanare", "extraplanari", "extraplanari"),
    "nongood": ("non buono", "non buona", "non buoni", "non buone"),
    "nonevil": ("non malvagio", "non malvagia", "non malvagi", "non malvagie"),
}.items():
    _ADJ[_en] = _forms
# participi che in inglese seguono il nome ("creature touched")
_POST = {
    "touched": ("toccato", "toccata", "toccati", "toccate"),
    "summoned": ("evocato", "evocata", "evocati", "evocate"),
    "called": ("richiamato", "richiamata", "richiamati", "richiamate"),
    "created": ("creato", "creata", "creati", "create"),
    "within range": ("entro il raggio di azione",) * 4,
    "in range": ("entro il raggio di azione",) * 4,
}

_DETS = r"one or more|one or two|one|a|an|each|any|all|up to (?:" + NUM + "|" + NUMW + r")|" + NUM + "|" + NUMW
_NOUN_RE = (r"(?<![\w'])(?:(?P<det>" + _DETS + r")\s+)?(?P<adjs>(?:(?:" + "|".join(sorted(_ADJ, key=len, reverse=True))
            + r")\s+)*)(?P<noun>" + "|".join(sorted(map(re.escape, _NOUNS), key=len, reverse=True))
            + r")(?P<post>(?:\s+(?:" + "|".join(sorted(_POST, key=len, reverse=True)) + r"))*)(?![\w'])")


def _form(forms, g, pl):
    return forms[(2 if pl else 0) + (1 if g == "f" else 0)]


def _article(word, g):
    """'un'/'una'/'un''/'uno' davanti a una parola."""
    w = word.lower()
    if g == "f":
        return "un'" if w[:1] in "aeiouàèéìòù" else "una "
    if re.match(r"s[^aeiou]|z|gn|ps|x|y", w):
        return "uno "
    return "un "


def _plural_article(word, g):
    w = word.lower()
    if g == "f":
        return "le "
    if w[:1] in "aeiou" or re.match(r"s[^aeiou]|z|gn|ps|x|y", w):
        return "gli "
    return "i "


def noun_phrase(m):
    noun = m.group("noun").lower()
    it_sg, it_pl, g, en_pl = _NOUNS[noun]
    det = (m.group("det") or "").lower()
    plural = en_pl
    n = None
    if det and det not in ("one or more", "one or two", "one", "a", "an", "each", "any", "all"):
        n = num_it(re.sub(r"^up to\s+", "", det))
        if n is None:
            return None
        plural = n not in ("1", "uno")
    if det in ("one or more", "one or two", "all"):
        plural = True
    if det in ("one", "a", "an", "each", "any"):
        plural = False  # "one undead": in inglese singolare e plurale sono uguali
    adjs = m.group("adjs").split()
    posts = [p for p in re.findall("|".join(sorted(_POST, key=len, reverse=True)), (m.group("post") or "").lower())]
    head = it_pl if plural else it_sg
    other = [a for a in adjs if a.lower() == "other"]  # "other willing creatures" -> "altre creature consenzienti"
    adjs = [a for a in adjs if a.lower() != "other"]
    words = [_form(_ADJ["other"], g, plural) for _ in other] + [head] + [_form(_ADJ[a.lower()], g, plural) for a in reversed(adjs)] + [_form(_POST[p], g, plural) for p in posts]
    phrase = " ".join(words)
    if not det:
        return phrase
    if det in ("one", "a", "an"):
        return _article(phrase, g) + phrase if not plural else phrase
    if det == "one or more":
        return ("una o più " if g == "f" else "uno o più ") + phrase
    if det == "one or two":
        return ("una o due " if g == "f" else "uno o due ") + phrase
    if det == "each":
        return "ogni " + phrase
    if det == "any":
        return "qualsiasi " + phrase
    if det == "all":
        return ("tutte " if g == "f" else "tutti ") + _plural_article(phrase, g) + phrase
    if det.startswith("up to"):
        return f"fino a {_article(phrase, g) + phrase if n in ('1', 'uno') else n + ' ' + phrase}"
    if n in ("1", "uno"):
        return _article(phrase, g) + phrase
    return f"{n} {phrase}"


# ── Regole comuni degli incantesimi ────────────────────────────────────────────

_SHAPES = {"spherical emanation": ("emanazione sferica", "f"), "spread": ("propagazione", "f"), "burst": ("esplosione", "f"), "emanation": ("emanazione", "f"),
           "sphere": ("sfera", "f"), "hemisphere": ("semisfera", "f"), "circle": ("cerchio", "m"),
           "cylinder": ("cilindro", "m"), "radius": ("raggio", "m")}


def _radius(m):
    meas = feet(m.group("n"))
    if meas is None:
        return None
    shape, g = _SHAPES[m.group("shape").lower()]
    core = f"{shape} del raggio di {meas}" if shape != "raggio" else f"raggio di {meas}"
    if m.group("lvl") or m.group("lvl2"):
        core += " per livello"
    art = (m.group("art") or "").lower()
    if art:
        core = _article(core, g) + core
    pre = (m.group("pre") or "").lower()
    if pre in ("in", "within") and not art:  # "within 10-ft.-radius spread"
        core = _article(core, g) + core
    if pre:
        core = {"in": "entro ", "within": "entro ", "of": "di "}[pre] + core
    return core


_TIME = {"round": ("round", "round"), "minute": ("minuto", "minuti"), "min": ("minuto", "minuti"),
         "hour": ("ora", "ore"), "day": ("giorno", "giorni"), "week": ("settimana", "settimane"),
         "month": ("mese", "mesi"), "year": ("anno", "anni"), "turn": ("turno", "turni"),
         "segment": ("segmento", "segmenti")}


def _time(m):
    n = m.group("n")
    unit = m.group("u").lower().rstrip(".")
    unit = re.sub(r"s$", "", unit) if unit not in ("rounds",) else "round"
    unit = "minute" if unit in ("min", "minute", "minutes") else unit
    sg, pl = _TIME[unit]
    dice = re.fullmatch(r"\d+d\d+(?:[+-]\d+)?", n)
    if dice:
        return f"{n} {pl}"
    v = number(n)
    if v is None:
        return None
    full = " completo" if m.group("full") and v == 1 else " completi" if m.group("full") else ""
    return f"{fmt_it(v)} {sg if v == 1 else pl}{full}"


_ACTIONS = {"standard": "azione standard", "swift": "azione veloce", "immediate": "azione immediata",
            "free": "azione gratuita", "move": "azione di movimento", "full-round": "azione di round completo",
            "full round": "azione di round completo", "full": "azione di round completo", "": "azione"}


def _action(m):
    n = m.group("n")
    kind = (m.group("k") or "").lower().strip()
    it = _ACTIONS[kind]
    if not n:
        return it
    v = number(n)
    if v is None:
        return None
    if v == 1:
        return f"1 {it}"
    return f"{fmt_it(v)} {it.replace('azione', 'azioni').replace('immediata', 'immediate').replace('gratuita', 'gratuite')}"


def _per_levels(m):
    n = m.group("n")
    return f" per ogni {num_it(n) if n.lower() in _WORDS_N else n} livelli{' dell’incantatore'.replace('’', chr(39)) if m.group('c') else ''}"


APART = ""  # "l'una dall'altra" o "l'uno dall'altro": si decide alla fine, dal nome che precede


def _apart(m):
    meas = feet(m.group("n"))
    if meas is None:
        return None
    return f"che non possono trovarsi a più di {meas} {APART}"


_NOUN_SG = {v[0]: v[0] for v in _NOUNS.values()}
ONE = "\x03"  # "up to one/level": "una" o "uno", dal nome che precede
_IT_NOUN_GENDER = {}
for _it_sg, _it_pl, _g, _ in _NOUNS.values():
    _IT_NOUN_GENDER[_it_sg] = _IT_NOUN_GENDER[_it_pl] = _g


_NOUN_ADJ = {"umanoide", "umanoidi", "non", "vegetale", "vegetali"}
_HEADS = r"\bcreatur[ae]|\boggett[oi]|\bcostrutt[oi]"


def _last_gender(text):
    """Genere dell'ultimo nome noto nel testo italiano (maschile se non se ne trova nessuno)."""
    best, g = -1, "m"
    for noun, gg in _IT_NOUN_GENDER.items():
        for m in re.finditer(r"(?<!\w)" + re.escape(noun) + r"(?![\w'])", text, re.I):
            # "creatura umanoide": umanoide qui è un aggettivo e non decide il genere
            if noun.split()[0] in _NOUN_ADJ and re.search(r"(?:" + _HEADS + r")\s(?:\w+\s)?$", text[:m.start()], re.I):
                continue
            if m.start() > best:
                best, g = m.start(), gg
    return g


def agree(text):
    """Accordi che le regole non possono decidere da sole."""
    while APART in text:
        i = text.index(APART)
        text = text[:i] + ("l'una dall'altra" if _last_gender(text[:i]) == "f" else "l'uno dall'altro") + text[i + 1:]
    while ONE in text:
        i = text.index(ONE)
        text = text[:i] + ("una" if _last_gender(text[:i]) == "f" else "uno") + text[i + 1:]
    # "40 ft. high" dopo un'altra misura o "per livello": serve la virgola
    text = re.sub(r"(?<=[\wà]) (?=(?:altezza|larghezza|lunghezza|profondità|spessore) di)", ", ", text)
    text = re.sub(r"(?<=\b[eoa]), (?=(?:altezza|larghezza|lunghezza|profondità|spessore) di)", " ", text)
    if re.match(r"(?:un )?(?:raggio|cerchio|cilindro)\b", text, re.I) and not re.search(r"emanazion|esplosion|propagazion|sfer", text):
        text = text.replace("centrata s", "centrato s")
    # "Un oggetto o creatura" -> "Un oggetto o una creatura"
    m = re.match(r"(?i)(un[oa]?\s|un')", text)
    if m:
        nouns = "|".join(sorted((re.escape(n) for n in _IT_NOUN_GENDER), key=len, reverse=True))
        text = re.sub(r"(?<=\s)(o|e)\s+(" + nouns + r")(?![\w'])",
                      lambda x: f"{x.group(1)} {_article(x.group(2), _IT_NOUN_GENDER[x.group(2).lower()])}{x.group(2)}"
                      if x.group(2).lower() in _IT_NOUN_GENDER and x.group(2).lower() == _NOUN_SG.get(x.group(2).lower())
                      else x.group(0), text, count=1)
        # "Un incantatore, creatura o un oggetto" -> "Un incantatore, una creatura o un oggetto"
        text = re.sub(r"^([^,;()]+, )(" + nouns + r")(?= o un)",
                      lambda x: x.group(1) + _article(x.group(2), _IT_NOUN_GENDER[x.group(2).lower()]) + x.group(2)
                      if x.group(2).lower() == _NOUN_SG.get(x.group(2).lower()) else x.group(0), text)
    return text


def _cube(m):
    meas = feet(m.group("n"))
    if meas is None:
        return None
    kind = m.group("k").lower().rstrip("s")
    sg, pl, side = {"cube": ("cubo", "cubi", "con spigolo di"), "square": ("quadrato", "quadrati", "con lato di")}[kind]
    det = (m.group("det") or "").lower()
    if det.startswith("up to"):
        n = num_it(det[6:])
        return f"fino a un {sg} {side} {meas}" if n in ("1", "uno") else f"fino a {n} {pl} {side} {meas}"
    if det and det not in ("one", "a", "an"):
        n = num_it(det)
        if n in ("1", "uno"):
            return f"un {sg} {side} {meas}"
        return f"{n} {pl} {side} {meas}" if n else None
    return f"un {sg} {side} {meas}"


def _ft(m):
    return feet(m.group("n"))


def _mi(m):
    return miles(m.group("n"))


_FTX = r"\s*-?\s*f(?:ee)?t\.?\s*"
_STD_RANGES = [
    (r"(?<![\w])close\s*\(\s*25" + _FTX + r"(?:\+|plus)\s*5" + _FTX + r"(?:/|per)?\s*(?:2|two)\s*levels?\s*\)?",
     "vicino (7,5 m + 1,5 m per ogni 2 livelli)"),
    (r"(?<![\w])medium\s*\(\s*100" + _FTX + r"(?:\+|plus)\s*10" + _FTX + r"(?:/|per)?\s*level\s*\)?",
     "medio (30 m + 3 m per livello)"),
    (r"(?<![\w])long\s*\(\s*400" + _FTX + r"(?:\+|plus)\s*40" + _FTX + r"(?:/|per)?\s*level\s*\)?",
     "lungo (120 m + 12 m per livello)"),
    # il solo nome della gittata, come valore intero
    (r"^close$", "vicino"), (r"^medium$", "medio"), (r"^long$", "lungo"),
]

_FIXED = {
    "centered on a point in space": "centrata su un punto nello spazio",
    "centered on you": "centrata sull'incantatore", "centered on the caster": "centrata sull'incantatore",
    "centered around you": "centrata sull'incantatore", "emanating from you": "che si emana dall'incantatore",
    "your breath weapon": "arma a soffio dell'incantatore", "your special mount": "cavalcatura speciale dell'incantatore",
    "your hand": "mano dell'incantatore", "your weapon": "arma dell'incantatore", "your body": "corpo dell'incantatore",
    "your animal companion": "compagno animale dell'incantatore", "your familiar": "famiglio dell'incantatore",
    "your mount": "cavalcatura dell'incantatore", "your shield": "scudo dell'incantatore",
    "to the extreme of the range": "fino all'estremità del raggio di azione",
    "anywhere within range": "ovunque entro il raggio di azione",
}


def _fixed_rule(m):
    return _FIXED[m.group(0).lower()]


def _fixed():
    keys = sorted(_FIXED, key=len, reverse=True)
    return (r"(?<![\w'])(?:" + "|".join(re.escape(k) for k in keys) + r")(?![\w'])", _fixed_rule)


SPELL_RULES = [
    *[(p, (lambda it: lambda m: it)(it)) for p, it in _STD_RANGES],
    _fixed(),
    # "Fog spreads in 20-ft. radius"
    (r"(?<![\w])(?P<w>fog|cloud|mist|smoke|vapor)\s+spreads\s+in\s+(?:a\s+)?(?P<n>" + NUM + r")\s*-?\s*" + FT + r"\s*-?\s*radius",
     lambda m: {"fog": "nebbia", "cloud": "nube", "mist": "foschia", "smoke": "fumo", "vapor": "vapore"}[m.group("w").lower()]
     + f" in una propagazione del raggio di {feet(m.group('n'))}"),
    # "5-ft.-diameter sphere"
    (r"(?<![\w])(?:(?P<art>a|an|one)\s+)?(?P<n>" + NUM + r")\s*-?\s*" + FT + r"\s*-?\s*diameter\s+(?P<shape>sphere|circle|cylinder|hemisphere)",
     lambda m: (_article(_SHAPES[m.group("shape").lower()][0], _SHAPES[m.group("shape").lower()][1]) if m.group("art") else "")
     + f"{_SHAPES[m.group('shape').lower()][0]} del diametro di {feet(m.group('n'))}"),
    # "20 ft. high", "10 ft. wide", "1 inch thick" (solo piedi)
    (r"(?<![\w])(?P<n>" + NUM + r")\s*-?\s*" + FT + r"\s*(?P<k>high|tall|wide|long|deep|thick)(?![\w])",
     lambda m: {"high": "altezza", "tall": "altezza", "wide": "larghezza", "long": "lunghezza", "deep": "profondità",
                "thick": "spessore"}[m.group("k").lower()] + f" di {feet(m.group('n'))}"),
    # "20-ft. radius" senza forma
    (r"(?<![\w])(?:(?P<art>a|an)\s+)?(?P<n>" + NUM + r")\s*-?\s*" + FT + r"\s*-?\s*radius(?!\s*-?\s*(?:spread|burst|spherical emanation|emanation|sphere|hemisphere|circle|cylinder))(?![\w-])",
     lambda m: ("un " if m.group("art") else "") + f"raggio di {feet(m.group('n'))}"),
    # "with a radius of up to 5 ft./2 levels"
    (r"(?<![\w])with\s+a\s+radius\s+of(?:\s+up\s+to)?", lambda m: "con un raggio " + ("fino a" if "up" in m.group(0).lower() else "di")),
    # "no two of which can be more than 30 ft. apart"
    (r",?\s*no two of which (?:can be|may be|are|can't be) more than (?P<n>" + NUM + r")\s*" + FT + r"\s*apart", lambda m: ", " + _apart(m)
     if _apart(m) else None),
    # "20-ft.-radius spread", "a 10-ft.-radius burst", "in a 20-ft.-radius emanation"
    (r"(?<![\w])(?:(?P<pre>in|within|of)\s+)?(?:(?P<art>a|an|one)\s+)?(?P<n>" + NUM + r")\s*-?\s*" + FT
     + r"(?P<lvl>\s*/\s*level)?\s*-?\s*radius(?P<lvl2>\s*/\s*level)?\s+(?P<shape>spread|burst|spherical emanation|emanation|sphere|hemisphere|circle|cylinder)", _radius),
    # "Cone-shaped burst"
    (r"(?<![\w])cone-shaped\s+(?P<shape>spread|burst|emanation)",
     lambda m: _SHAPES[m.group("shape").lower()][0] + " a forma di cono"),
    # "10-ft. cube/level", "Up to two 10-ft. cubes", "One 20-ft. square"
    (r"(?<![\w])(?:(?P<det>one|a|an|up to (?:" + NUM + "|" + NUMW + r")|" + NUM + "|" + NUMW + r")\s+)?(?P<n>" + NUM
     + r")\s*-?\s*" + FT + r"\s*-?\s*(?P<k>cubes?|squares?)", _cube),
    # "60-ft. line", "30-ft. cone"
    (r"(?<![\w])(?P<n>" + NUM + r")\s*-?\s*" + FT + r"\s*-?\s*(?:long\s+)?(?P<k>line|cone)(?:-shaped)?",
     lambda m: f"{'linea' if m.group('k').lower() == 'line' else 'cono'} di {feet(m.group('n'))}"),
    # azioni: "1 standard action", "1 full-round action", "Standard Action"
    (r"(?<![\w])(?:(?P<n>\d+|" + NUMW + r")\s+)?(?P<k>standard|swift|immediate|free|move|full-round|full round)?\s*actions?(?![\w])",
     lambda m: _action(m) if (m.group("n") or m.group("k")) else None),
    # tempi: "1 round", "10 min.", "2 hours", "1d4 rounds", "1 full round"
    (r"(?<![\w])(?P<n>\d+d\d+(?:[+-]\d+)?|\d+|" + NUMW + r")\s+(?P<full>full[\s-])?(?P<u>rounds?|minutes?|min\.?|hours?|days?|weeks?|months?|years?|turns?)(?![\w])",
     _time),
    # "/level", "/2 levels", "per caster level", "/three levels"
    (r"\s*(?:/|\bper\s+|\bfor\s+every\s+|\bevery\s+)\s*(?P<n>\d+|" + NUMW + r")\s+(?P<c>caster\s+)?levels(?![\w])", _per_levels),
    (r"\s*(?:/|\bper\s+)\s*caster\s+levels?(?![\w])", lambda m: " per livello dell'incantatore"),
    (r"\s*(?:/|\bper\s+)\s*levels?(?![\w])", lambda m: " per livello"),
    (r"\s*/\s*round(?![\w])", lambda m: " per round"),
    (r"\s*(?:/|\bper\s+)\s*HD(?![\w])", lambda m: " per DV"),
    # misure: "60 ft.", "30 feet", "1 mile"
    (r"(?<![\w])(?P<n>" + NUM + "|" + NUMW + r")\s*-?\s*" + FT, _ft),
    (r"(?<![\w])(?P<n>" + NUM + "|" + NUMW + r")\s+miles?(?![\w])", _mi),
    # "(D)", "(S)"
    (r"\(\s*D\s*\)", lambda m: "(I)"),
    (r"\(\s*S\s*\)", lambda m: "(F)"),
    (r"(?<![\w])HD(?![\w])", lambda m: "DV"),
    (_NOUN_RE, noun_phrase),
]

SPELL_WORDS = _w({
    "see text": "vedi testo", "see below": "vedi sotto", "see description": "vedi descrizione",
    "instantaneous": "istantanea", "permanent": "permanente", "concentration": "concentrazione",
    "until discharged": "finché non viene scaricato", "until triggered": "finché non viene attivato",
    "until expended": "finché non viene consumato", "until used": "finché non viene usato",
    "until triggered or broken": "finché non viene attivato o distrutto", "or until discharged": "o finché non viene scaricato",
    "touch": "contatto", "personal": "personale", "unlimited": "illimitato", "anywhere": "ovunque",
    "you": "incantatore", "caster": "incantatore", "self": "incantatore",
    "none": "nessuno", "no": "no", "yes": "sì", "harmless": "innocuo", "object": "oggetto",
    "will": "Volontà", "fortitude": "Tempra", "reflex": "Riflessi", "fort": "Tempra", "ref": "Riflessi",
    "negates": "nega", "half": "dimezza", "partial": "parziale", "disbelief": "dubita",
    "if interacted with": "se si interagisce", "or": "o", "and": "e", "then": "poi", "plus": "più",
    "up to": "fino a", "at least": "almeno", "or longer": "o più", "or more": "o più", "varies": "variabile",
    "special": "speciale", "ray": "raggio", "cone": "cono", "line": "linea", "cylinder": "cilindro",
    "sphere": "sfera", "hemisphere": "semisfera", "spherical emanation": "emanazione sferica",
    "melee attack": "attacco in mischia", "melee touch attack": "attacco di contatto in mischia",
    "ranged touch attack": "attacco di contatto a distanza", "ranged attack": "attacco a distanza",
    "melee touch": "contatto in mischia", "ranged touch": "contatto a distanza",
    "centered on you": "centrata sull'incantatore", "centered on caster": "centrata sull'incantatore",
    "centered on a point in space": "centrata su un punto nello spazio",
    "emanating from you": "che si emana dall'incantatore", "from you": "dall'incantatore",
    "in a": "in un", "within": "entro", "of": "di", "on": "su", "to": "a", "the caster": "l'incantatore",
    "of you": "dall'incantatore", "of up to": "fino a",
    "max": "max", "maximum": "massimo", "min": "minimo", "(max": "(max", "level": "livello",
    "each": "ogni", "every": "ogni", "one": ONE, "two": "due", "three": "tre", "four": "quattro",
    "five": "cinque", "six": "sei", "ten": "dieci", "one-half": "metà", "full round": "round completo",
    "dismissible": "interrompibile", "shapeable": "forma modificabile", "magical sensor": "sensore magico",
    "range": "raggio di azione",
    "with": "con", "hp": "pf", "or less": "o meno", "or fewer": "o meno", "of": "di", "whose area is": "la cui area è",
    "with a radius of": "con un raggio di", "acid": "acido", "cold": "freddo", "electricity": "elettricità",
    "fire": "fuoco", "sonic energy": "energia sonora", "sonic": "sonoro", "force": "forza", "energy": "energia",
    "end of turn": "fine del turno", "or until completed": "o finché non viene completato",
    "whichever comes first": "a seconda dell'evento che si verifica per primo", "or until ended": "o finché non termina",
    "or until escaped": "o finché non fugge", "variable": "variabile",
})

_SPELL = Translator(SPELL_RULES, SPELL_WORDS, content=(noun_phrase, _radius, _cube, _fixed_rule))

# componenti: elenco di sigle
_COMP = {"V": "V", "S": "S", "M": "M", "F": "F", "DF": "FD", "XP": "PE", "AF": "FA", "M/DF": "M/FD", "F/DF": "F/FD",
         "M/F": "M/F", "F/M": "F/M", "M/AF": "M/FA", "AF/DF": "FA/FD", "(F)": "(F)", "(M)": "(M)",
         "Corrupt": "Corruzione", "Sacrifice": "Sacrificio", "Abstinence": "Astinenza", "Drug": "Droga",
         "Disease": "Malattia", "Location": "Luogo", "Dragonmark": "Marchio del drago",
         "V (Brd only)": "V (solo Brd)", "V (Bard only)": "V (solo Brd)",
         # componenti razziali e di allineamento (Razze di..., Libro delle Imprese Eroiche...)
         "Celestial": "Celestiale", "Fiend": "Immondo", "Undead": "Non morto", "Archon": "Arconte", "Demon": "Demone",
         "Devil": "Diavolo", "Dwarf": "Nano", "Halfling": "Halfling", "Drow": "Drow", "Evil": "Malvagio", "Good": "Buono"}


def components(value):
    t = clean(value)
    if not t:
        return None
    tail = ""
    m = re.search(r"\s*[;,]?\s*\(?see text\)?\.?$", t, re.I)
    if m and m.start() > 0:
        tail, t = "; vedi testo", t[:m.start()]
    parts = [p.strip() for p in re.split(r",\s*", t)]
    out = []
    for p in parts:
        if p not in _COMP:
            return None
        out.append(_COMP[p])
    return ", ".join(out) + tail


SPELL_FIELDS = ["components", "casting_time", "range", "target_area_effect", "duration", "saving_throw",
                "spell_resistance"]


def translate_spell_field(field, value):
    if field == "components":
        return components(value)
    # "10-to-60-ft. line": intervallo che le regole non sanno scrivere; "Area:": due campi finiti in uno
    if re.search(r"\d-to-\d|\barea:|\(max\.$", clean(value), re.I):
        return None
    out = _SPELL(value)
    if not out:
        return None
    out = out.rstrip(".") if not out.endswith("max.") else out
    out = agree(out)
    if field in ("duration", "casting_time"):
        out = re.sub(r" \+(?=\d)", " + ", out)
        out = out.replace(" più ", " + ")  # "1 ora + 12 ore", come l'SRD italiano
    # nell'SRD italiano ogni valore comincia con la maiuscola
    return out[:1].upper() + out[1:]


def metric(value):
    """Il valore inglese con piedi e miglia già in metri: serve solo a confrontare i numeri con l'italiano."""
    t = clean(value)
    t = re.sub(r"(?<![\w])(?P<n>" + NUM + r")\s*-?\s*" + FT, lambda m: feet(m.group("n")) or m.group(0), t, flags=re.I)
    t = re.sub(r"(?<![\w])(?P<n>" + NUM + r")\s+miles?\b", lambda m: miles(m.group("n")) or m.group(0), t, flags=re.I)
    return t


# ── Mostri ─────────────────────────────────────────────────────────────────────

MONSTER_FIELDS = ["type", "hit_dice", "initiative", "speed", "armor_class", "base_attack_grapple", "attack",
                  "full_attack", "space_reach", "special_attacks", "special_qualities", "saves", "abilities", "skills",
                  "feats", "environment", "organization", "challenge_rating", "treasure", "alignment", "advancement",
                  "level_adjustment"]

# tipo -> (nome, genere); la taglia si accorda col tipo: "Gigante Grande", "Bestia magica Grande", "Aberrazione Media"
_TYPES = {"aberration": ("Aberrazione", "f"), "animal": ("Animale", "m"), "construct": ("Costrutto", "m"),
          "dragon": ("Drago", "m"), "elemental": ("Elementale", "m"), "fey": ("Folletto", "m"),
          "giant": ("Gigante", "m"), "humanoid": ("Umanoide", "m"), "magical beast": ("Bestia magica", "f"),
          "monstrous humanoid": ("Umanoide mostruoso", "m"), "ooze": ("Melma", "f"), "outsider": ("Esterno", "m"),
          "plant": ("Vegetale", "m"), "undead": ("Non morto", "m"), "vermin": ("Parassita", "m"),
          "template": ("Archetipo", "m"), "beast": ("Bestia", "f"), "hazard": ("Pericolo", "m"),
          "shapechanger": ("Mutaforma", "m")}
_SIZES = {"fine": "fine", "diminutive": "diminutive", "tiny": "tiny", "small": "small", "medium": "medium",
          "medium-size": "medium", "large": "large", "huge": "huge", "gargantuan": "gargantuan", "colossal": "colossal"}
_SUBTYPES = {"air": "Aria", "earth": "Terra", "fire": "Fuoco", "water": "Acqua", "cold": "Freddo", "evil": "Malvagio",
             "good": "Buono", "lawful": "Legale", "chaotic": "Caotico", "extraplanar": "Extraplanare", "native": "Nativo",
             "incorporeal": "Incorporeo", "aquatic": "Acquatico", "shapechanger": "Mutaforma", "swarm": "Sciame",
             "reptilian": "Rettile", "goblinoid": "Goblinoide", "orc": "Orco", "elf": "Elfo", "dwarf": "Nano",
             "gnome": "Gnomo", "halfling": "Halfling", "human": "Umano", "psionic": "Psionico", "angel": "Angelo",
             "archon": "Arconte", "baatezu": "Baatezu", "tanar'ri": "Tanar'ri", "eladrin": "Eladrin",
             "guardinal": "Guardinal", "giant": "Gigante", "augmented": "Potenziato",
             "augmented humanoid": "Umanoide potenziato", "augmented animal": "Animale potenziato",
             "augmented giant": "Gigante potenziato", "augmented magical beast": "Bestia magica potenziata",
             "augmented outsider": "Esterno potenziato", "augmented monstrous humanoid": "Umanoide mostruoso potenziato",
             "augmented fey": "Folletto potenziato", "augmented dragon": "Drago potenziato",
             "augmented vermin": "Parassita potenziato", "augmented aberration": "Aberrazione potenziata",
             "augmented plant": "Vegetale potenziato", "living construct": "Costrutto vivente", "gnoll": "Gnoll",
             "kobold": "Coboldo", "spirit": "Spirito", "demon": "Demone", "devil": "Diavolo", "yugoloth": "Yugoloth"}


def monster_type(value):
    t = clean(value)
    m = re.fullmatch(r"(?:(?P<size>" + "|".join(sorted(_SIZES, key=len, reverse=True)) + r")\s+)?(?P<type>"
                     + "|".join(sorted(_TYPES, key=len, reverse=True)) + r")(?:\s*\((?P<sub>[^()]*)\))?", t, re.I)
    if not m:
        return None
    name, g = _TYPES[m.group("type").lower()]
    out = name
    if m.group("size"):
        out += " " + _form(_ADJ[_SIZES[m.group("size").lower()]], g, False)
    if m.group("sub"):
        subs = [s.strip() for s in m.group("sub").split(",") if s.strip()]
        if not all(s.lower() in _SUBTYPES for s in subs):
            return None
        # nel manuale italiano i sottotipi sono in ordine alfabetico italiano ("Acqua, Extraplanare, Malvagio")
        out += " (" + ", ".join(sorted((_SUBTYPES[s.lower()] for s in subs), key=str.lower)) + ")"
    return out


_ABIL = {"str": "For", "dex": "Des", "con": "Cos", "int": "Int", "wis": "Sag", "cha": "Car"}
_SAVES = {"fort": "Temp", "ref": "Rifl", "will": "Vol"}

# attacchi naturali: (singolare, plurale)
_ATTACKS = {"claw": ("artiglio", "artigli"), "bite": ("morso", "morsi"), "slam": ("schianto", "schianti"),
            "gore": ("incornata", "incornate"), "sting": ("pungiglione", "pungiglioni"),
            "tentacle": ("tentacolo", "tentacoli"), "tail slap": ("colpo di coda", "colpi di coda"),
            "wing": ("ala", "ali"), "wing buffet": ("colpo d'ala", "colpi d'ala"),
            "hoof": ("zoccolo", "zoccoli"), "talon": ("artiglio", "artigli"),
            "touch": ("contatto", "contatti"), "incorporeal touch": ("contatto incorporeo", "contatti incorporei"),
            "tongue": ("lingua", "lingue"), "pincer": ("chela", "chele"), "butt": ("testata", "testate"),
            "kick": ("calcio", "calci"), "unarmed strike": ("colpo senz'armi", "colpi senz'armi"),
            "rake": ("artigliata", "artigliate"), "tusk": ("zanna", "zanne"), "fist": ("pugno", "pugni"),
            "head butt": ("testata", "testate"), "swarm": ("sciame", "sciami"), "spike": ("aculeo", "aculei"),
            "quill": ("aculeo", "aculei"), "rock": ("masso", "massi"), "ray": ("raggio", "raggi")}
_IRREGULAR_PLURAL = {"hoof": "hooves"}

_SQ = {
    "darkvision": "scurovisione", "low-light vision": "visione crepuscolare", "scent": "olfatto acuto",
    "blindsight": "vista cieca", "blindsense": "percezione cieca", "tremorsense": "percezione tellurica",
    "telepathy": "telepatia", "see in darkness": "vedere nell'oscurità",
    "damage reduction": "riduzione del danno", "dr": "RD", "spell resistance": "resistenza agli incantesimi",
    "sr": "RI", "fast healing": "guarigione rapida", "regeneration": "rigenerazione",
    "turn resistance": "resistenza allo scacciare",
    "immunity to": "immunità a", "immune to": "immune a", "resistance to": "resistenza a",
    "vulnerability to": "vulnerabilità a", "fire resistance": "resistenza al fuoco",
    "cold resistance": "resistenza al freddo", "acid resistance": "resistenza all'acido",
    "electricity resistance": "resistenza all'elettricità", "sonic resistance": "resistenza al sonoro",
    "vermin traits": "tratti dei parassiti", "undead traits": "tratti dei non morti",
    "construct traits": "tratti dei costrutti", "plant traits": "tratti dei vegetali", "ooze traits": "tratti delle melme",
    "elemental traits": "tratti degli elementali", "outsider traits": "tratti degli esterni",
    "swarm traits": "tratti degli sciami", "dragon traits": "tratti dei draghi",
    "amphibious": "anfibio", "hold breath": "trattenere il respiro", "evasion": "eludere",
    "improved evasion": "eludere migliorato", "uncanny dodge": "schivare prodigioso",
    "improved uncanny dodge": "schivare prodigioso migliorato", "trackless step": "passo senza tracce",
    "woodland stride": "andatura nel bosco", "wild empathy": "empatia selvatica", "alternate form": "forma alternativa",
    "change shape": "cambiare forma", "frightful presence": "presenza terrificante",
    "spell-like abilities": "capacità magiche", "spell-like ability": "capacità magica", "spells": "incantesimi",
    "poison": "veleno", "improved grab": "afferrare migliorato", "swallow whole": "inghiottire", "trip": "sbilanciare",
    "constrict": "stritolare", "pounce": "assalto", "rake": "artigliare", "rend": "squartare", "trample": "travolgere",
    "web": "ragnatela", "breath weapon": "arma a soffio", "gaze": "sguardo", "energy drain": "risucchio di energia",
    "blood drain": "risucchio di sangue", "disease": "malattia", "paralysis": "paralisi", "sneak attack": "attacco furtivo",
    "smite evil": "punire il male", "smite good": "punire il bene", "powerful charge": "carica possente",
    "ferocity": "ferocia", "rage": "ira", "stench": "fetore", "create spawn": "creare progenie", "attach": "attaccarsi",
    "light sensitivity": "sensibilità alla luce", "light blindness": "accecamento dalla luce", "summon": "evocare",
    "ethereal jaunt": "spostamento etereo", "incorporeal traits": "tratti degli incorporei", "incorporeal": "incorporeo",
    "rebuke undead": "intimorire non morti", "turn undead": "scacciare non morti", "distraction": "distrazione",
    "fear aura": "aura di paura", "frightful moan": "gemito terrificante", "corrupting touch": "tocco corruttore",
    "manifestation": "manifestazione", "rejuvenation": "ringiovanimento", "natural invisibility": "invisibilità naturale",
    "sound imitation": "imitare suoni", "petrifying gaze": "sguardo pietrificante", "water breathing": "respirare sott'acqua",
    "freedom of movement": "libertà di movimento", "ability drain": "risucchio di caratteristica",
    "strength damage": "danni alla Forza", "dexterity damage": "danni alla Destrezza",
    "constitution damage": "danni alla Costituzione", "wisdom damage": "danni alla Saggezza",
    "charisma damage": "danni al Carisma", "intelligence damage": "danni all'Intelligenza",
    "strength drain": "risucchio di Forza", "constitution drain": "risucchio di Costituzione",
    "wisdom drain": "risucchio di Saggezza", "charisma drain": "risucchio di Carisma",
    "earth glide": "scivolare nella terra", "fire": "fuoco", "cold": "freddo", "acid": "acido",
    "electricity": "elettricità", "sonic": "sonoro", "magic": "magia", "silver": "argento", "cold iron": "ferro freddo",
    "adamantine": "adamantio", "good": "bene", "evil": "male", "lawful": "legale", "chaotic": "caotico",
    "bludgeoning": "contundente", "piercing": "perforante", "slashing": "tagliente", "epic": "epico",
    "alchemical silver": "argento alchemico", "petrification": "pietrificazione", "sleep": "sonno",
    "paralysis and sleep": "paralisi e sonno",
}
# "immunità a fuoco" -> "immunità al fuoco"
_ART_FIX = [(r"\b(immunità|resistenza|vulnerabilità|immune) a (fuoco|freddo|veleno|sonno|sonoro)\b", r"\1 al \2"),
            (r"\b(immunità|resistenza|vulnerabilità|immune) a (acido|elettricità)\b", r"\1 all'\2"),
            (r"\b(immunità|resistenza|vulnerabilità|immune) a (paralisi|malattia|pietrificazione|magia)\b", r"\1 alla \2"),
            (r"\b(immunità|resistenza|vulnerabilità|immune) a (incantesimi)\b", r"\1 agli \2")]

_CLIMATE = {"cold": ("freddo", "fredda", "freddi", "fredde"),
            "temperate": ("temperato", "temperata", "temperati", "temperate"),
            "warm": ("caldo", "calda", "caldi", "calde")}
_TERRAIN = {"mountains": ("montagne", "f", True), "forests": ("foreste", "f", True), "plains": ("pianure", "f", True),
            "hills": ("colline", "f", True), "marshes": ("paludi", "f", True), "deserts": ("deserti", "m", True),
            "desert": ("deserto", "m", False), "mountain": ("montagna", "f", False), "forest": ("foresta", "f", False),
            "plain": ("pianura", "f", False), "hill": ("collina", "f", False), "marsh": ("palude", "f", False),
            "swamp": ("palude", "f", False), "swamps": ("paludi", "f", True), "aquatic": ("ambiente acquatico", "m", False),
            "underground": ("sotterraneo", "m", False), "land": ("terreno", "m", False)}


_SINGULAR = {"montagne": "montagna", "foreste": "foresta", "pianure": "pianura", "colline": "collina",
             "paludi": "palude", "deserti": "deserto"}


def _environment(m):
    clim = (m.group("c") or "").lower()
    ter, g, pl = _TERRAIN[m.group("t").lower()]
    if not clim:
        return ter
    both = re.fullmatch(r"(cold|temperate|warm) (and|or) (cold|temperate|warm)", clim)
    if both:
        a, b = (_form(_CLIMATE[both.group(i)], g, pl) for i in (1, 3))
        return f"{ter} {a} {'e' if both.group(2) == 'and' else 'o'} {b}"
    if clim == "any" and ter == "sotterraneo":
        return "qualsiasi ambiente sotterraneo"
    if clim == "any":
        return f"qualsiasi {_SINGULAR.get(ter, ter)}"
    return f"{ter} {_form(_CLIMATE[clim], g, pl)}"


_ORG = {"solitary": "solitario", "pair": "coppia", "gang": "banda", "pack": "branco", "troop": "truppa",
        "flock": "stormo", "herd": "mandria", "colony": "colonia", "swarm": "sciame", "clutch": "covata",
        "family": "famiglia", "tribe": "tribù", "squad": "squadra", "crowd": "folla", "team": "squadra",
        "nest": "nido", "cluster": "gruppo", "group": "gruppo", "patrol": "pattuglia", "school": "banco",
        "brood": "covata", "hive": "alveare", "domesticated": "addomesticato", "plague": "piaga",
        "tangle": "groviglio", "grove": "boschetto", "patch": "chiazza", "mob": "folla", "clan": "clan",
        "den": "tana", "mated pair": "coppia", "company": "compagnia", "band": "banda", "or": "o", "and": "e",
        "plus": "più"}

# per tutti i campi dei mostri
_COMMON_RULES = [
    # "Fort +11, Ref +4, Will +3"
    (r"(?<![\w])(?P<k>Fort|Ref|Will)(?=\s*(?:[+\-]\s*\d|\d|-))", lambda m: _SAVES[m.group("k").lower()]),
    # "Str 23, Dex 14"
    (r"(?<![\w])(?P<k>Str|Dex|Con|Int|Wis|Cha)(?=\s*(?:\d|-|\+))", lambda m: _ABIL[m.group("k").lower()]),
    # "30 ft. (6 squares)"
    (r"(?<![\w])(?P<n>\d+)\s+squares?(?![\w])", lambda m: f"{m.group('n')} {'quadretto' if m.group('n') == '1' else 'quadretti'}"),
    (r"(?<![\w])(?P<n>" + NUM + r")\s*-?\s*" + FT, _ft),
    (r"(?<![\w])(?P<n>" + NUM + r")\s+miles?(?![\w])", _mi),
    (r"(?<![\w])HD(?![\w])", lambda m: "DV"), (r"(?<![\w])hp(?![\w])", lambda m: "pf"),
    (r"(?<![\w])(?P<n>\d+/\d+)(?:st|nd|rd|th)(?![\w])", lambda m: m.group("n")),
    (r"(?<![\w/])(?P<n>\d+)(?:st|nd|rd|th)(?=[\s-])", lambda m: m.group("n") + "°"),
]

_MONSTER_WORDS = _w({
    "fly": "volare", "swim": "nuotare", "climb": "scalare", "burrow": "scavare", "perfect": "perfetta", "good": "buona",
    "average": "media", "poor": "scarsa", "clumsy": "maldestra", "size": "taglia", "natural": "naturale",
    "touch": "contatto", "flat-footed": "colto alla sprovvista", "deflection": "deviazione", "armor": "armatura",
    "shield": "scudo", "insight": "intuizione", "profane": "profano", "sacred": "sacro", "dodge": "schivare",
    "luck": "fortuna", "enhancement": "potenziamento", "racial": "razziale", "none": "nessuno",
    "standard": "standard", "double standard": "doppio dello standard", "triple standard": "triplo dello standard",
    "half standard": "metà dello standard", "quadruple standard": "quadruplo dello standard",
    "coins": "monete", "no coins": "nessuna moneta", "goods": "beni", "no goods": "nessun bene", "items": "oggetti",
    "no items": "nessun oggetto", "double goods": "doppio dei beni", "double items": "doppio degli oggetti",
    "double coins": "doppio delle monete", "standard coins": "monete standard", "standard goods": "beni standard",
    "standard items": "oggetti standard", "half coins": "metà delle monete", "triple goods": "triplo dei beni",
    "always": "sempre", "usually": "solitamente", "often": "spesso", "neutral": "neutrale", "lawful": "legale",
    "chaotic": "caotico", "evil": "malvagio", "any": "qualsiasi", "nonevil": "non malvagio", "nongood": "non buono",
    "nonlawful": "non legale", "nonchaotic": "non caotico",
    "by character class": "per classe del personaggio", "same as the base creature": "come la creatura base",
    "same as base creature": "come la creatura base", "as base creature": "come la creatura base",
    "base creature": "creatura base", "varies": "variabile", "see text": "vedi testo", "cohort": "gregario",
    "fine": "Piccolissima", "diminutive": "Minuta", "tiny": "Minuscola", "small": "Piccola", "medium": "Media",
    "large": "Grande", "huge": "Enorme", "gargantuan": "Mastodontica", "colossal": "Colossale",
    "or": "o", "and": "e", "plus": "più", "with": "con", "level": "livello",
    "melee": "in mischia", "ranged": "a distanza", "melee touch": "di contatto in mischia",
    "ranged touch": "di contatto a distanza", "special": "speciale",
    "elemental plane of fire": "Piano Elementale del Fuoco", "elemental plane of water": "Piano Elementale dell'Acqua",
    "elemental plane of air": "Piano Elementale dell'Aria", "elemental plane of earth": "Piano Elementale della Terra",
    "astral plane": "Piano Astrale", "ethereal plane": "Piano Etereo", "plane of shadow": "Piano delle Ombre",
    "infinite layers of the abyss": "Strati Infiniti dell'Abisso", "nine hells of baator": "Nove Inferi di Baator",
    "a lawful-aligned plane": "un piano di allineamento legale", "a chaotic-aligned plane": "un piano di allineamento caotico",
    "an evil-aligned plane": "un piano di allineamento malvagio", "a good-aligned plane": "un piano di allineamento buono",
    **{f"any {en}-aligned plane": f"qualsiasi piano di allineamento {it}" for en, it in
       (("lawful", "legale"), ("chaotic", "caotico"), ("evil", "malvagio"), ("good", "buono"))},
    "fire": "fuoco", "cold": "freddo", "acid": "acido", "electricity": "elettricità", "sonic": "sonoro",
    "poison": "veleno", "disease": "malattia", "paralysis": "paralisi", "energy drain": "risucchio di energia",
    "negative level": "livello negativo", "negative levels": "livelli negativi", "nonlethal": "non letali",
    "str": "For", "dex": "Des", "con": "Cos", "int": "Int", "wis": "Sag", "cha": "Car",
    "same as the character": "come il personaggio", "in forests": "nelle foreste",
})


def _attack_names():
    out = {}
    for en, (sg, pl) in _ATTACKS.items():
        out[en] = sg
        out[_IRREGULAR_PLURAL.get(en, en + "s")] = pl
    return out


class _Monster:
    """Traduttori dei campi dei mostri, costruiti alla prima chiamata con i nomi italiani di abilità, talenti e armi."""

    def __init__(self, names):
        skills, feats, weapons = names
        attacks = {**_attack_names(), **weapons}
        common = dict(_MONSTER_WORDS)
        self.generic = Translator(_COMMON_RULES, common)
        self.attack = Translator(_COMMON_RULES, {**common, **attacks})
        self.sq = Translator(_COMMON_RULES, {**common, **_SQ})
        self.skills = Translator(_COMMON_RULES, {**common, **skills})
        self.feats = Translator(_COMMON_RULES, neutral=r"(?<!\w)(?:\d*d\d+|x\d)|[([]B[)\]]", words={**common, **attacks, **feats})
        terrain = (r"(?<![\w])(?:(?P<c>(?:cold|temperate|warm) (?:and|or) (?:cold|temperate|warm)|cold|temperate|warm|any)\s+)?(?P<t>" + "|".join(sorted(_TERRAIN, key=len, reverse=True))
                   + r")(?![\w])")
        self.env = Translator([(terrain, _environment)] + _COMMON_RULES, common)
        self.align = Translator(_COMMON_RULES, {**common, "good": "buono"})  # "buona" è la manovrabilità in volo
        self.org = Translator(_COMMON_RULES, {**common, **_ORG})

    def __call__(self, field, value):
        if field == "type":
            return monster_type(value)
        tr = {"attack": self.attack, "full_attack": self.attack, "special_attacks": self.sq,
              "special_qualities": self.sq, "skills": self.skills, "feats": self.feats, "environment": self.env,
              "organization": self.org, "alignment": self.align, "initiative": self.feats}.get(field, self.generic)
        out = tr(value)
        if not out:
            return None
        if field in ("special_attacks", "special_qualities"):
            for a, b in _ART_FIX:
                out = re.sub(a, b, out, flags=re.I)
        if field in ("attack", "full_attack"):
            # "Touch +5 melee touch" -> "Contatto +5 di contatto in mischia": l'ordine italiano è già quello
            out = re.sub(r"\bin mischia di contatto\b", "di contatto in mischia", out)
        return out


def name_maps(data_dir):
    """Nomi italiani di abilità, talenti e armi dagli overlay: {nome inglese minuscolo: nome italiano}.

    Solo i nomi davvero tradotti (diversi dall'inglese e senza parole inglesi tra parentesi): un nome rimasto
    inglese non deve sembrare tradotto."""
    import json

    def pairs(cat):
        base = json.loads((data_dir / f"{cat}.json").read_text(encoding="utf-8"))
        ov = {e["slug"]: e for e in json.loads((data_dir / "i18n" / "it" / f"{cat}.json").read_text(encoding="utf-8"))}
        for b in base:
            it = (ov.get(b["slug"], {}).get("name") or "").strip()
            if it and it.lower() != b["name"].strip().lower():
                yield b, it

    skills, feats, weapons = {}, {}, {}
    # il glossario ufficiale vince: "Weapon Focus" è "Arma Focalizzata" nell'SRD italiano, Crowdin dice altro
    gloss = {"[Feats] Feat": feats, "[Skills] Skill": skills, "[Equipment] Equipment": weapons}
    official, crowdin = [], []
    path = data_dir / "glossary_official.csv"
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                target = gloss.get(row.get("Description", ""))
                it = (row.get("Term (IT)") or "").strip()
                if target is not None and it:
                    (official if row.get("Origine") == "srd_it" else crowdin).append((target, row["Term"].strip().lower(), it))
    for b, it in pairs("skills"):
        if b.get("category") not in (None, "skill"):
            continue
        # nel blocco del mostro il nome tra parentesi è minuscolo: "Conoscenze (arcane)"
        skills[b["name"].lower()] = re.sub(r"\((\w)", lambda m: "(" + m.group(1).lower(), it)
    for b, it in pairs("feats"):
        feats[b["name"].lower()] = it
    for b, it in pairs("equipment"):
        if not b.get("Dmg (M)") or "(" in b["name"]:
            continue
        en = b["name"].lower()
        weapons[en] = it.lower()
        if "," in en:  # "Sword, short" -> "short sword"
            head, mod = [p.strip() for p in en.split(",", 1)]
            weapons[f"{mod} {head}"] = it.lower()
    for target, en, it in crowdin:
        target.setdefault(en, it.lower() if target is weapons else it)
    for target, en, it in official:
        target[en] = it.lower() if target is weapons else it
    return skills, feats, weapons


_MONSTER = None


def translate_monster_field(field, value, data_dir=None):
    global _MONSTER
    if _MONSTER is None:
        _MONSTER = _Monster(name_maps(Path(data_dir) if data_dir else Path(__file__).resolve().parent.parent / "data"))
    return _MONSTER(field, value)
