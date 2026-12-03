"""Selezione delle voci, termini obbligatori e controlli della traduzione automatica (issue #32).

Solo libreria standard: lo usano sia gli script locali sia quello sulla VM.
"""
import re
import unicodedata
from collections import Counter
from html import unescape

import mt_units

# Campi da tradurre per categoria: quelli di crowdin_sync.py, senza i metadati (manuale, pagina, scuola, livello).
# "rules" non ha desc_html su Crowdin (limite di 65.535 byte): la traduzione va solo nell'overlay.
CAMPI = {
    "spells": ["name", "desc_html"],
    "feats": ["name", "desc_html"],
    "skills": ["name", "check", "action", "special", "synergy", "try_again", "restriction", "untrained", "benefit", "desc_html"],
    "classes": ["name", "table_html", "desc_html_dndtools", "desc_html"],
    "races": ["name", "traits", "desc_html"],
    "monsters": ["name", "desc_html"],
    "equipment": ["name"],
    "rules": ["name", "desc_html"],
}

# ------------------------------------------------------------------ testo


def strip_html(s):
    s = re.sub(r"<br\s*/?>|</(?:p|li|tr|td|th|h\d|div)>", "\n", s or "")
    s = unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"[ \t ]+", " ", re.sub(r"\s*\n\s*", "\n", s)).strip()


def as_text(v):
    """Le liste (traits) diventano una riga per elemento, come nel file Crowdin."""
    if isinstance(v, list):
        return "\n".join(re.sub(r"\s+", " ", str(x)).strip() for x in v)
    return v or ""


def norm(v):
    return re.sub(r"\s+", " ", strip_html(as_text(v))).strip().lower()


def no_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").replace("’", "'")


_EN = set("the and of with you your is are this that from or when must have has by on as it its an at be can if".split())


def english_ratio(v):
    """Quota di parole funzionali inglesi: ~0,30 in un testo inglese, ~0 in uno italiano."""
    words = re.findall(r"[a-zà-ù']+", norm(v))
    return sum(w in _EN for w in words) / len(words) if words else 0.0


def is_mixed(en, it, min_words=15, threshold=0.08):
    """Testo diverso dall'inglese ma ancora in gran parte inglese (per esempio solo le etichette tradotte)."""
    return norm(en) != norm(it) and len(norm(it).split()) >= min_words and english_ratio(it) >= threshold


# ------------------------------------------------------------------ selezione


def needs_translation(en, it, include_mixed=False):
    """Serve la traduzione? Sì se c'è testo inglese e l'italiano manca o è uguale all'inglese."""
    if not norm(en):
        return False
    if not norm(it) or norm(it) == norm(en):
        return True
    return include_mixed and is_mixed(en, it)


def select(category, base, overlay, official=(), include_mixed=False):
    """Voci da tradurre. Ritorna (voci, escluse): escluse = motivo -> elenco di slug."""
    ov = {}
    for e in overlay:
        ov.setdefault(e.get("slug"), e)
    out, excl, seen = [], {}, set()

    def skip(reason, slug):
        excl.setdefault(reason, []).append(slug)

    for e in base:
        slug = e.get("slug")
        if not slug:
            continue
        if slug in seen:
            skip("slug_doppio", slug)
            continue
        seen.add(slug)
        it = ov.get(slug, {})
        # una voce già revisionata da una persona non si tocca mai
        if it.get("reviewed") is True:
            skip("revisionata", slug)
            continue
        fields = {}
        for f in CAMPI[category]:
            en = e.get(f)
            if f != "name" and slug in official:
                if needs_translation(en, it.get(f)):
                    skip("testo_ufficiale_srd", slug)
                continue
            if needs_translation(en, it.get(f), include_mixed):
                fields[f] = as_text(en)
            elif norm(en) and is_mixed(en, it.get(f)):
                skip("misto", slug)
        if fields:
            out.append({"category": category, "slug": slug, "name_en": e.get("name", "").strip(),
                        "name_it": it.get("name") if norm(it.get("name")) != norm(e.get("name")) else None,
                        "source_book": e.get("source_book") or e.get("manual_name"),
                        "source": e.get("source"), "edition": e.get("edition"), "fields": fields})
    return out, {k: sorted(set(v)) for k, v in excl.items()}


# ------------------------------------------------------------------ termini

# Parole comuni in inglese che sono anche termini di gioco. Come i nomi di una parola sola,
# valgono solo in corsivo o con la maiuscola a metà frase.
AMBIGUI = set("""will any always often usually none yes good evil fine large small medium tiny huge long close touch light force
air earth fire water cold death fear dead special normal general wild hide search spot jump climb swim ride heal perform
balance craft profession concentration knowledge disguise charge cover stable level ring rod staff shadow pattern charm
creation native personal range target effect material prepared harmless permanent plant animal listen survival forgery
appraise bluff intimidate tumble sonic acid healing calling summoning domain spontaneous divine arcane universal
environment organization treasure advancement speed special tactical heritage epic exalted darkness law chaos war sun
travel luck strength protection magic trickery destruction fighter expert warrior commoner adept aid bane blur knock web
sleep slow haste shield jump message grease command confusion daze doom dream entangle fly guidance heal hold identify
imprisonment insanity levitate light maze mending nightmare passwall permanency polymorph prayer resistance sanctuary
scare sending shatter shout silence stun sunbeam teleport virtue vision weird wish zone dodge run track alertness
endurance leadership mobility toughness military common poor pack riding pot rope sack soap torch tent oil ink lamp
ladder mirror paper bell belt boots cloak gloves hat rations bread cheese meat horse mule dog club dagger sling net""".split())


def build_terms(glossary_rows, named):
    """Termini EN -> IT. Il glossario ufficiale ha la precedenza; i nomi già tradotti nell'overlay lo completano.

    named: elenco di (nome EN, nome IT). Ritorna {EN: {"it", "nome": bool}}.
    """
    terms, lower = {}, set()
    for r in glossary_rows:
        en, it = r["Term"].strip(), r["Term (IT)"].strip()
        if not en or not it or en.lower() == it.lower() or en.lower() in lower:
            continue
        lower.add(en.lower())
        nome = r.get("Description", "").startswith(
            ("[Spells]", "[Feats] Feat", "[Equipment] Equipment", "[Monsters] Monster", "[Classes] Class", "[Skills]"))
        terms[en] = {"it": it, "nome": nome}
    for en, it in named:
        en, it = (en or "").strip(), (it or "").strip()
        if en and it and en.lower() != it.lower() and en.lower() not in lower:
            lower.add(en.lower())
            terms[en] = {"it": it, "nome": True}
    return terms


class TermIndex:
    """Cerca i termini in un testo. Indice per prima parola: regge migliaia di termini."""

    def __init__(self, terms):
        self.terms, self.first = terms, {}
        for en in terms:
            w = re.findall(r"\w+", no_accents(en).lower())
            if w:
                self.first.setdefault(w[0], []).append(en)
        for v in self.first.values():
            v.sort(key=len, reverse=True)

    def find(self, html, cap=40):
        # i testi in corsivo sono quasi sempre nomi di incantesimi: lì valgono anche i termini ambigui
        italics = {norm(x) for x in re.findall(r"<(?:i|em)>(.*?)</(?:i|em)>", html, re.S | re.I)}
        text = no_accents(strip_html(html))
        found, pos = {}, 0
        for m in re.finditer(r"\w+", text):
            if m.start() < pos:
                continue
            for en in self.first.get(m.group(0).lower(), ()):
                e = no_accents(en)
                chunk = text[m.start():m.start() + len(e)]
                if chunk.lower() != e.lower() or re.match(r"[\w]", text[m.start() + len(e):]):
                    continue
                if e.isupper() and len(e) <= 4 and chunk != e:
                    continue
                if re.fullmatch(r"\w+", e) and not e.isupper() and (e.lower() in AMBIGUI or self.terms[en]["nome"]):
                    prev = text[:m.start()].rstrip(" ")
                    mid = bool(prev) and prev[-1] not in ".!?:;\n•(" and chunk[0].isupper()
                    if not mid and e.lower() not in italics:
                        continue
                pos = m.start() + len(e)
                if len(found) < cap:
                    found[en] = self.terms[en]["it"]
                break
        return found


def term_regex(it):
    """Termine IT tollerante a plurale, genere, accenti ed elisione."""
    words = []
    for w in re.findall(r"[^\s']+'?|'", no_accents(it.lower())):
        core = w.rstrip("'")
        words.append(re.escape(core[:-1]) + r"\w*" if len(core) >= 4 and core.isalpha() else re.escape(w))
    return re.compile(r"(?<!\w)" + r"[\s']*".join(words), re.I)


# ------------------------------------------------------------------ controlli

_INLINE = {"b", "i", "em", "strong", "span", "u", "sup", "sub", "a", "small"}


def tag_signature(html):
    """(sequenza dei tag di blocco, conteggio dei tag in linea): l'ordine dei corsivi può cambiare in italiano."""
    block, inline = [], Counter()
    for m in re.finditer(r"<(/?)([a-zA-Z][\w]*)([^>]*)>", html):
        name = m.group(2).lower()
        attrs = re.sub(r"[\s/]+", " ", m.group(3)).strip() if not m.group(1) else ""
        key = m.group(1) + name + (" " + attrs if attrs else "")
        if name in _INLINE:
            inline[key] += 1
        else:
            block.append(key)
    return block, inline


def numbers(text):
    """Numeri e dadi, con le migliaia normalizzate. I segnaposto delle misure sono esclusi."""
    text = mt_units.PLACEHOLDER.sub(" ", unescape(re.sub(r"<[^>]+>", " ", text)))
    text = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", text).replace(",", ".")
    return Counter(x.rstrip(".").lower() for x in re.findall(r"\d+d\d+|\d+(?:\.\d+)?", text))


_TU = re.compile(r"\b(?:tu|tuo|tua|tuoi|tue|te stesso|puoi|devi|hai|sei in grado|ottieni|subisci|lanci l['a])\b", re.I)
_UNIT_IT = re.compile(r"\d[\d.,]*\s?(?:metri|metro|m|km|chilometri|kg|cm|piedi|piede|ft|feet)\b", re.I)


def check_field(en_html, it_ph, items, terms_given=None, finish="stop"):
    """Controlli su un campo tradotto. it_ph: traduzione con i segnaposto ancora dentro.

    Ritorna (testo finale, problemi). Ogni problema rende la voce "da_rivedere".
    """
    final, problems = mt_units.restore(it_ph, items)
    add = lambda t, d="": problems.append({"tipo": t, "dettaglio": d})
    if finish == "length":
        add("troncata")
    if not norm(final):
        add("vuota")
        return final, problems
    eb, ei = tag_signature(en_html)
    ib, ii = tag_signature(it_ph)
    if eb != ib:
        add("tag_blocco", f"{len(eb)} tag attesi, {len(ib)} trovati")
    if ei != ii:
        add("tag_in_linea", ", ".join(sorted(set((ei - ii) | (ii - ei)))))
    prot, _ = mt_units.protect(en_html)
    na, nb = numbers(prot), numbers(it_ph)
    if na - nb:
        add("numeri_mancanti", ", ".join(sorted((na - nb).elements())))
    if nb - na:
        add("numeri_in_piu", ", ".join(sorted((nb - na).elements())))
    plain = strip_html(it_ph)
    for m in _UNIT_IT.finditer(plain):
        if m.group(0) not in strip_html(en_html):
            add("misura_scritta_dal_modello", m.group(0))
    low = no_accents(strip_html(final))
    for en, it in (terms_given or {}).items():
        if not term_regex(it).search(low):
            add("termine_mancante", f"{en} = {it}")
    en_len, it_len = len(strip_html(en_html)), len(strip_html(final))
    if en_len >= 80 and not 0.6 <= it_len / en_len <= 1.9:
        add("lunghezza", f"rapporto {it_len / en_len:.2f}")
    if len(norm(final).split()) >= 15 and english_ratio(final) >= 0.08:
        add("inglese_residuo", f"{english_ratio(final):.2f}")
    m = _TU.search(plain)
    if m and len(plain.split()) >= 8:
        add("seconda_persona", m.group(0))
    for x in mt_units.leftover(en_html):
        add("misura_non_riconosciuta", x)
    return final, problems


def unit_warnings(items):
    return [{"tipo": "unita_da_verificare", "dettaglio": u} for u in mt_units.unverified(items)]


# ------------------------------------------------------------------ spezzatura

_BLOCK_END = re.compile(r"</(?:p|li|tr|h\d|table|ul|ol|div|td)>|<br\s*/?>", re.I)


def compact(html):
    """Spazi ripetuti ridotti a uno: in HTML non cambia nulla e si risparmiano token."""
    html = re.sub(r"[ \t\r]*\n\s*", "\n", html)
    return re.sub(r"[ \t]{2,}", " ", html).strip()


def split_html(html, limit=4000):
    """Spezza un HTML lungo dopo la chiusura di un blocco, dove l'annidamento è minore. "".join(parti) == html."""
    if len(html) <= limit:
        return [html]
    cuts, depth = [], 0
    for m in re.finditer(r"<(/?)([a-zA-Z]\w*)[^>]*?(/?)>", html):
        name = m.group(2).lower()
        if name not in ("br", "hr", "img") and not m.group(3):
            depth = max(0, depth - 1) if m.group(1) else depth + 1
        if _BLOCK_END.fullmatch(m.group(0)):
            cuts.append((m.end(), depth))
    cuts += [(m.end(), 99) for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z<])", html)]  # ripiego: fine frase
    parts, start = [], 0
    while len(html) - start > limit:
        window = [(p, d) for p, d in cuts if start + limit * 0.4 <= p <= start + limit]
        if not window:
            window = [(p, d) for p, d in cuts if start < p <= start + limit]
        if window:
            best = min(d for _, d in window)
            end = max(p for p, d in window if d == best)
        else:
            sp = html.rfind(" ", start, start + limit)
            end = sp + 1 if sp > start and html.rfind("<", start, sp) <= html.rfind(">", start, sp) else start + limit
        parts.append(html[start:end])
        start = end
    parts.append(html[start:])
    return [p for p in parts if p]
