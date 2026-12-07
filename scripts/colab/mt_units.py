"""Misure nella traduzione automatica: le converte il codice, non il modello (issue #32).

Prima di tradurre, ogni misura del testo inglese diventa un segnaposto [[M1]], [[M2]], ...
Dopo la traduzione il codice rimette i valori in italiano. Così il modello non fa conti.

Regole verificate sull'SRD italiano ufficiale (sources/pdf-ita; prove in tests/test_mt_unita_regole.py):
1 piede = 0,3 m; 1 libbra = 0,5 kg (sotto il mezzo chilo in grammi); 1 miglio = 1,5 km; 1 pollice = 2,5 cm;
1 gallone = 3,7 litri. Dedotte da queste: iarda (3 piedi), piede quadrato e cubo, oncia (1/16 di libbra).
Le unità con "fattore": None (oggi solo i gradi Fahrenheit) restano nell'unità di partenza e la voce è segnalata. Quando la regola sarà controllata sul manuale basta
scrivere il fattore qui e rilanciare scripts/mt_apply.py: i risultati conservano il testo con i
segnaposto, quindi non serve ritradurre.
"""
import re
from html import unescape

# fattore: None = da verificare sul manuale. da/a: nome italiano dell'unità di partenza e di arrivo
UNITA = {
    "piede": {"fattore": 0.3, "da": ("piede", "piedi"), "a": ("m", "metri")},
    "piede quadrato": {"fattore": 0.09, "da": ("piede quadrato", "piedi quadrati"), "a": ("m2", "metri quadrati")},  # dedotta
    "piede cubo": {"fattore": 27, "da": ("piede cubo", "piedi cubi"), "a": ("dm3", "dm3")},  # dedotta: 0,3^3 m3
    "miglio": {"fattore": 1.5, "da": ("miglio", "miglia"), "a": ("km", "km")},
    "libbra": {"fattore": 0.5, "da": ("libbra", "libbre"), "a": ("kg", "kg")},
    "pollice": {"fattore": 2.5, "da": ("pollice", "pollici"), "a": ("cm", "cm")},
    "iarda": {"fattore": 0.9, "da": ("iarda", "iarde"), "a": ("m", "metri")},  # dedotta: 3 piedi
    "gallone": {"fattore": 3.7, "da": ("gallone", "galloni"), "a": ("litri", "litri")},
    "oncia": {"fattore": 31.25, "da": ("oncia", "once"), "a": ("g", "grammi")},  # dedotta: 1/16 di libbra
    "grado Fahrenheit": {"fattore": None, "da": ("grado Fahrenheit", "gradi Fahrenheit"), "a": ("°C", "°C")},
}

PAROLE = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40,
          "fifty": 50, "sixty": 60, "ninety": 90}

# la "Â" è un residuo di codifica davanti agli spazi nelle schede di complete-reference.com
_SP = r"(?:\s|&nbsp;|&#160;|Â)"
_DASH = r"(?:-|‐|‑|–|&ndash;|&#8211;)"
# numero: 1,000  2.5  2-1/2  2 1/2  1/2
_FRAC = r"\d/\d(?!\d)"
_NUM = rf"(?:\d{{1,3}}(?:,\d{{3}})+(?!\d)|\d+(?:-|{_SP}+){_FRAC}|{_FRAC}|\d+(?:\.\d+)?)"
_WORD = r"(?:" + "|".join(PAROLE) + r")"
_SEP = rf"(?:{_SP}|{_DASH})*"
_FT = r"(?:feet\b|foot\b|ft\b\.?)"
_UNIT = (rf"(?:(?P<cub>(?:cubic\b|cu\b\.?){_SEP}{_FT})|(?P<sq>(?:square\b|sq\b\.?){_SEP}{_FT})|(?P<ft>{_FT})"
         r"|(?P<mi>miles?\b)|(?P<lb>pounds?\b|lbs?\b\.?)|(?P<inc>inch(?:es)?\b)|(?P<yd>yards?\b)"
         r"|(?P<gal>gallons?\b)|(?P<oz>ounces?\b|oz\b\.?)"
         rf"|(?P<fa>degrees?{_SP}+F(?:ahrenheit)?\b|(?:°|&deg;){_SP}*F\b))")
_GRP = {"cub": "piede cubo", "sq": "piede quadrato", "ft": "piede", "mi": "miglio", "lb": "libbra",
        "inc": "pollice", "yd": "iarda", "gal": "gallone", "oz": "oncia", "fa": "grado Fahrenheit"}
# prima di un numero non può esserci una lettera (il dado "2d6 feet"); la x sì ("1d4x10 feet")
_NB = r"(?<![A-WYZa-wyz\d.,])(?<!\d/)"
# catene: "5 to 10 feet", "10-by-10 feet", "80-100 feet", "2-1/2 to 5 feet"
_CONN = rf"(?:{_SEP}(?:to|or|by|x|×|&times;){_SEP}|{_SP}*{_DASH}{_SP}*(?!{_FRAC}))"
_MEAS = re.compile(rf"(?P<chain>(?:{_NB}{_NUM}{_CONN}){{0,2}})"
                   rf"(?:{_NB}(?P<num>{_NUM})|(?<![A-Za-z])(?P<word>{_WORD}))(?P<sep>{_SEP}){_UNIT}", re.I)
_TAG = re.compile(r"(<[^>]*>)")
PLACEHOLDER = re.compile(r"\[\[\s*M\s*(\d+)\s*\]\]")


def parse_number(s):
    s = re.sub(r"(?:&nbsp;|&#160;|Â|\s)+", " ", s).strip().lower()
    if s in PAROLE:
        return float(PAROLE[s])
    s = s.replace(",", "")
    m = re.fullmatch(r"(?:(\d+)[- ])?(\d)/(\d)", s)
    if m:
        return int(m.group(1) or 0) + int(m.group(2)) / int(m.group(3)) if int(m.group(3)) else None
    try:
        return float(s)
    except ValueError:
        return None


def fmt_it(v):
    """Numero in italiano: virgola decimale, punto delle migliaia."""
    s = f"{round(v, 2):,.2f}".rstrip("0").rstrip(".")
    return s.translate(str.maketrans(",.", ".,"))


def convert(value, unita, spelled=True):
    """(testo italiano, verificata). spelled: l'inglese scrive l'unità per esteso ("feet"), non "ft."."""
    u = UNITA[unita]
    if u["fattore"] is None:
        return f"{fmt_it(value)} {u['da'][0] if value <= 1 else u['da'][1]}", False
    v = value * u["fattore"]
    if unita == "piede" and 0 < v < 1:  # il manuale italiano scrive 30 cm, 60 cm, 90 cm
        return f"{fmt_it(v * 100)} cm", True
    if unita == "libbra" and 0 < v < 0.5:  # l'SRD italiano scrive 62,5 grammi, 500 grammi
        return f"{fmt_it(v * 1000)} {'grammi' if spelled else 'g'}", True
    return f"{fmt_it(v)} {u['a'][1] if spelled else u['a'][0]}", True


def _sentence_end(text, start, end):
    """Il punto di "ft." chiude anche la frase? Sì se segue una maiuscola o finisce un testo di almeno 4 parole."""
    rest = text[end:]
    if re.match(r"\s+[A-Z]", rest):
        return True
    return not rest.strip() and len(re.findall(r"[A-Za-z]{2,}", text[:start])) >= 4


def _body_foot(text, m):
    """"on one foot": è il piede del corpo, non una misura (vale per un/due piedi scritti a parole)."""
    return (m.group("word") and m.group("word").lower() in ("one", "two") and m.group("ft")
            and "-" not in m.group("sep")
            and not re.match(r"\s*(?:per|of|high|wide|long|deep|thick|away|square|tall|above|below)\b|-", text[m.end():]))


def protect(html):
    """Sostituisce le misure con segnaposto. Ritorna (testo, elenco misure). I tag HTML non si toccano."""
    items = []

    def add(src, value, unita, spelled):
        items.append({"id": len(items) + 1, "src": src.strip(), "valore": value, "unita": unita, "esteso": spelled})
        return f"[[M{len(items)}]]"

    def sub_text(text):
        def repl(m):
            unita = next(_GRP[k] for k in _GRP if m.group(k))
            num, chain, whole = m.group("num") or m.group("word"), m.group("chain") or "", m.group(0)
            nums = list(re.finditer(_NUM, chain))
            values = [parse_number(n.group(0)) for n in nums] + [parse_number(num)]
            if None in values or _body_foot(text, m):
                return whole
            unit_txt = m.group(next(k for k in _GRP if m.group(k)))
            spelled = not re.match(r"(?:ft|lbs?|oz|cu|sq)\b", unit_txt, re.I)
            tail = "." if whole.endswith(".") and _sentence_end(text, m.start(), m.end()) else ""
            out, pos = "", 0
            for n, v in zip(nums, values):
                out += chain[pos:n.start()] + add(n.group(0), v, unita, spelled)
                pos = n.end()
            return out + chain[pos:] + add(whole[len(chain):], values[-1], unita, spelled) + tail

        return _MEAS.sub(repl, text)

    out = "".join(p if p.startswith("<") else sub_text(p) for p in _TAG.split(html))
    return out, items


def restore(text, items):
    """Rimette le misure. Ritorna (testo, problemi): segnaposto mancanti, ripetuti o inventati."""
    by_id = {i["id"]: i for i in items}
    seen = {}

    def repl(m):
        n = int(m.group(1))
        seen[n] = seen.get(n, 0) + 1
        if n not in by_id:
            return m.group(0)
        it = by_id[n]
        return convert(it["valore"], it["unita"], it["esteso"])[0]

    out = PLACEHOLDER.sub(repl, text)
    problems = [{"tipo": "misura_mancante", "dettaglio": by_id[n]["src"]} for n in by_id if n not in seen]
    problems += [{"tipo": "misura_ripetuta", "dettaglio": by_id[n]["src"]} for n, c in seen.items() if n in by_id and c > 1]
    problems += [{"tipo": "segnaposto_inventato", "dettaglio": f"[[M{n}]]"} for n in seen if n not in by_id]
    return out, problems


def unverified(items):
    """Unità presenti la cui conversione va ancora verificata sul manuale."""
    return sorted({i["unita"] for i in items if UNITA[i["unita"]]["fattore"] is None})


def leftover(html):
    """Misure che il riconoscimento non prende ("2d6 feet", "30'", "2½ ft"): vanno guardate a mano."""
    text = unescape(re.sub(r"<[^>]+>", " ", protect(html)[0]))
    return re.findall(r"(?:\d*d\d+|[½¼¾]|\d/\d+)[\s-]*(?:feet|foot|ft)\b|\d+['′](?=[\s,.)x×-]|$)", text, re.I)
