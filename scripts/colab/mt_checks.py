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


# Tipo del termine dalla descrizione del glossario (serve alla pre-sostituzione: negli elenchi di incantesimi
# vale solo un nome di incantesimo, non l'abilità omonima)
_TIPI_GLOSSARIO = [("[Spells]", "spell"), ("[Feats] Feat type", "altro"), ("[Feats]", "feat"), ("[Skills]", "skill"),
                   ("[Classes]", "class"), ("[Monsters] Monster stat", "altro"), ("[Monsters] Monster", "monster"),
                   ("[Monsters] Creature", "creature_type"), ("[Combat] Condition", "condition"),
                   ("[Equipment] Equipment term", "altro"), ("[Equipment] Equipment", "equipment"),
                   ("[Sourcebooks]", "book"), ("[Races]", "race")]
TIPI_CATEGORIA = {"spells": "spell", "feats": "feat", "skills": "skill", "classes": "class", "races": "race",
                  "monsters": "monster", "equipment": "equipment"}


def glossary_type(description):
    d = description or ""
    return next((t for p, t in _TIPI_GLOSSARIO if d.startswith(p)), "altro")


def build_terms(glossary_rows, named):
    """Termini EN -> IT. Il glossario ufficiale ha la precedenza; i nomi già tradotti nell'overlay lo completano.

    named: elenco di (nome EN, nome IT) o (nome EN, nome IT, tipo).
    Ritorna {EN: {"it", "nome": bool, "tipo": str}}; "ambiguo": True se lo stesso nome inglese indica anche una
    cosa di un altro tipo con un'altra traduzione (Heal: l'abilità Guarire e l'incantesimo Guarigione).
    Due traduzioni dello stesso tipo non sono ambiguità: vince la prima (il glossario ufficiale).
    """
    terms, lower = {}, {}

    def other_sense(en, it, tipo):
        t = lower.get(en.lower())
        if t and tipo != terms[t]["tipo"] and no_accents(terms[t]["it"]).lower() != no_accents(it).lower():
            terms[t]["ambiguo"] = True

    for r in glossary_rows:
        en, it = r["Term"].strip(), r["Term (IT)"].strip()
        if not en or not it or en.lower() == it.lower():
            continue
        if en.lower() in lower:
            other_sense(en, it, glossary_type(r.get("Description")))
            continue
        lower[en.lower()] = en
        nome = r.get("Description", "").startswith(
            ("[Spells]", "[Feats] Feat", "[Equipment] Equipment", "[Monsters] Monster", "[Classes] Class", "[Skills]"))
        terms[en] = {"it": it, "nome": nome, "tipo": glossary_type(r.get("Description"))}
    for item in named:
        en, it = (item[0] or "").strip(), (item[1] or "").strip()
        tipo = item[2] if len(item) > 2 else None
        if not en or not it or en.lower() == it.lower():
            continue
        if en.lower() in lower:
            if tipo:
                other_sense(en, it, tipo)
            continue
        lower[en.lower()] = en
        terms[en] = {"it": it, "nome": True, "tipo": tipo or "altro"}
    return terms


# Forme rovesciate del glossario ("Dispel Magic, Greater"): nel testo si scrivono nell'ordine naturale
_ROVESCIATO = re.compile(r"^(?P<head>.+), (?P<mod>Greater|Lesser|Mass|Improved|Major|Minor|Superior|Swift|Quickened|Communal)$")
# dopo un nome di una parola sola, una parola con la maiuscola indica un nome proprio ("Mount Othrys"); queste no
_DOPO_NOME = {"save", "saves", "check", "checks"}


class TermIndex:
    """Cerca i termini in un testo. Indice per prima parola: regge migliaia di termini.

    Le forme rovesciate del glossario si cercano solo nell'ordine naturale ("greater dispel magic"): scritte
    così nel testo sono quasi sempre due voci di un elenco ("<i>harm</i>, <i>mass bull's strength</i>").
    """

    def __init__(self, terms):
        self.terms, self.first, self._pat = dict(terms), {}, {}
        keys = []
        for en in terms:
            m = _ROVESCIATO.match(en)
            if m:
                alias = f"{m.group('mod')} {m.group('head')}"
                if alias.lower() not in {k.lower() for k in self.terms if k[:1].lower() == alias[:1].lower()}:
                    self.terms[alias] = terms[en]
                    keys.append(alias)
                continue
            keys.append(en)
        for en in keys:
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
                if chunk.lower() != e.lower() or re.match(r"\w|-\w", text[m.start() + len(e):]) \
                        or re.search(r"\w-$", text[:m.start()]):
                    continue  # parola più lunga o composta col trattino ("Wolf-Spider")
                if e.isupper() and len(e) <= 4 and chunk != e:
                    continue
                if re.fullmatch(r"\w+", e) and not e.isupper() and (e.lower() in AMBIGUI or self.terms[en]["nome"]):
                    prev = text[:m.start()].rstrip(" ")
                    mid = bool(prev) and prev[-1] not in ".!?:;\n•(" and chunk[0].isupper()
                    nxt = re.match(r"[ \t]+([A-Z]\w*)", text[m.start() + len(e):])
                    if mid and nxt and nxt.group(1).lower() not in _DOPO_NOME:
                        mid = False  # nome proprio: "Mount Othrys", "Greater Cronus"
                    if not mid and e.lower() not in italics:
                        continue
                pos = m.start() + len(e)
                if len(found) < cap:
                    found[en] = self.terms[en]["it"]
                break
        return found

    def pattern(self, en):
        """Regex del termine inglese nell'HTML grezzo: spazi, &nbsp; e apostrofi in tutte le grafie."""
        p = self._pat.get(en)
        if p is None:
            parts = []
            for t in re.findall(r"\w+|\s+|.", en):
                if t.isspace():
                    parts.append(r"(?:\s|&nbsp;|&#160;)+")
                elif t in "'’":
                    parts.append(r"(?:['’?]|&#39;|&#8217;|&rsquo;|Â)")
                else:
                    parts.append(re.escape(t))
            p = self._pat[en] = re.compile("".join(parts) + r"(?!\w)", re.I)
        return p

    def presubstitute(self, html):
        """Scrive in italiano, nel testo inglese, i nomi ufficiali che si riconoscono senza dubbi.

        Ritorna (html, sostituzioni). Vedi presubstitute() del modulo per le regole.
        """
        return presubstitute(html, self)


# ------------------------------------------------------------------ sigle delle capacità

# Sigle ufficiali dell'SRD italiano: "capacità straordinaria (Str)", "capacità soprannaturale (Sop)",
# "capacità magica (Mag)" (sources/pdf-ita, Glossario). Solo dentro le parentesi, maiuscole esatte.
SIGLE = {"Ex": "Str", "Su": "Sop", "Sp": "Mag"}
_SIGLA = r"(?:Ex|Su|Sp)"
_SIGLE_RE = re.compile(rf"\((\s*{_SIGLA}\s*(?:(?:,|/|\bor\b|\bo\b|\band\b|\be\b)\s*{_SIGLA}\s*)*)\)")


def fix_abbreviations(html):
    """(Ex) -> (Str), (Su) -> (Sop), (Sp) -> (Mag), anche "(Ex o Su)". Idempotente; tocca solo il testo, non i tag."""
    def one(m):
        inner = re.sub(rf"\b{_SIGLA}\b", lambda x: SIGLE[x.group(0)], m.group(1))
        inner = re.sub(r"\bor\b", "o", re.sub(r"\band\b", "e", inner))
        return f"({inner})"
    return "".join(p if p.startswith("<") else _SIGLE_RE.sub(one, p) for p in re.split(r"(<[^>]*>)", html))


# ------------------------------------------------------------------ pre-sostituzione dei nomi

# Tipi di termine che si scrivono già in italiano nel sorgente. Le condizioni no: sono aggettivi e in italiano
# cambiano con genere e numero ("stordito/storditi"); restano nell'elenco dei termini obbligatori del prompt.
TIPI_PRESOSTITUZIONE = {"spell", "feat", "skill", "class", "monster", "creature_type"}
# parole minuscole ammesse dentro un nome con le iniziali maiuscole ("Magic Circle against Evil")
_PICCOLE = set("of the and or to from with against in on a an for by at into upon vs".split())
# inizio di un elenco di incantesimi: "5th—", "5th Â", "At will—", "3/day—", "0 (5/day)—"
_LIVELLO = re.compile(r"(?:\b\d+(?:st|nd|rd|th)\b(?:\s*level)?|\b0\b|\bat will\b|\b\d+/day\b|\bconstant\b)"
                      r"[^—–:;.<]{0,20}?\s*(?:—|–|:|Â|&mdash;|&#8212;|&ndash;|&#8211;|-)\s*", re.I)
_DOPO_ABILITA = re.compile(r"\s+(?:checks?|ranks?|skill)\b", re.I)
_DOPO_INCANTESIMO = re.compile(r"\s+spells?\b", re.I)
_BLOCCO_TAG = re.compile(r"</?(?:p|li|tr|td|th|h\d|div|table|ul|ol|caption|br|hr)\b", re.I)


def _lower_it(it, en):
    """Nome italiano in minuscolo, come nel testo dei manuali ("colpo infuocato"), tranne i nomi propri presi
    dall'inglese ("freccia acida di Melf") e i numeri romani ("evoca mostri IX")."""
    keep = {w.lower() for w in re.findall(r"([A-Za-z]+)['’]s\b", en)}  # "Melf's Acid Arrow": Melf è un nome proprio
    return re.sub(r"[^\W\d_]+", lambda m: m.group(0) if m.group(0).lower() in keep or (m.group(0).isupper()
                                                                                       and len(m.group(0)) > 1)
                  else m.group(0).lower(), it)


def _is_title(text):
    words = re.findall(r"[^\W\d_]+", text)
    big = [w for w in words if w.lower() not in _PICCOLE]
    return bool(big) and all(w[0].isupper() for w in big) and not text.isupper()


def _whole_item(node, s, e):
    """Il nome occupa da solo una voce di un elenco (separatori , ; : — o i bordi del corsivo)."""
    left = node[:s].rstrip()
    right = re.sub(r"^[\s*†‡]+", "", node[e:])
    left_ok = not left or left[-1] in ",;:—–" or left.endswith(("Â", "&mdash;", "&#8212;", "&ndash;", "&#8211;"))
    right_ok = not right or right[0] in ",;.:)(" or right.startswith(("&nbsp;(", " ("))
    return left_ok and right_ok


def presubstitute(html, index):
    """Scrive in italiano, nel testo inglese, i nomi ufficiali riconosciuti con sicurezza; il resto lo fa il modello.

    Un nome del glossario (incantesimo, talento, abilità, classe, mostro, tipo di creatura) si sostituisce solo se:
    - "corsivo": occupa da solo il corsivo o una voce di un elenco in corsivo ("<i>flame strike</i>",
      "<i>heal, raise dead</i>"); solo incantesimi, o nomi di più parole;
    - "elenco": è una voce di un elenco di incantesimi che inizia con "5th—", "At will—", "3/day—"; solo incantesimi;
    - "maiuscole": è scritto con le iniziali maiuscole; un nome di una parola sola solo a metà frase, se non è una
      parola comune (AMBIGUI) e non è seguito da un'altra maiuscola (nome proprio: "Mount Othrys");
      un'abilità di una parola comune solo prima di check/ranks ("Hide checks");
    - "spell": è seguito da "spell" ("a true seeing spell").
    Mai: plurali e parole attaccate (il nome deve finire lì), termini ambigui (stesso nome inglese con due
    traduzioni), sigle tutte maiuscole, termini il cui italiano ha numeri che l'inglese non ha
    ("Manuale del Giocatore 3.5"). Il nome più lungo vince ("greater dispel magic" prima di "dispel magic").
    Le sigle delle capacità tra parentesi diventano quelle italiane ("(Su)" -> "(Sop)").
    Ritorna (html, [{"en", "it", "testo", "regola"}]).
    """
    parts = re.split(r"(<[^>]*>)", html)
    out, subs, italic, tail = [], [], 0, "\n"
    for part in parts:
        if part.startswith("<"):
            out.append(part)
            m = re.match(r"<(/?)(i|em)\b", part, re.I)
            if m:
                italic = max(0, italic + (-1 if m.group(1) else 1))
            if _BLOCCO_TAG.match(part):
                tail = "\n"
            continue
        node = fix_abbreviations(part)
        subs += [{"en": x, "it": SIGLE[x], "testo": m.group(0), "regola": "sigla", "corsivo": bool(italic),
                  "contesto": part[max(0, m.start() - 60):m.end() + 40]}
                 for m in _SIGLE_RE.finditer(part) for x in re.findall(_SIGLA, m.group(1))]
        spans, pos = [], 0
        for m in re.finditer(r"(?:(?!Â)\w)+", node):  # "Â" è un residuo di codifica al posto di apostrofi e trattini
            if m.start() < pos:
                continue
            for en in index.first.get(no_accents(m.group(0)).lower(), ()):
                mm = index.pattern(en).match(node, m.start())
                if not mm:
                    continue
                pos = mm.end()  # il primo nome che combacia (il più lungo) prende il posto, anche se non si sostituisce
                rule = _presub_rule(index.terms[en], en, node, mm, italic, tail)
                if rule:
                    text = mm.group(0)
                    it = index.terms[en]["it"]
                    lower = all(w.islower() or re.fullmatch(r"[IVXL]+", w) for w in re.findall(r"[^\W\d_]+", text.replace("Â", " ")))
                    it = _lower_it(it, en) if lower else it
                    spans.append((mm.start(), mm.end(), it))
                    subs.append({"en": en, "it": it, "testo": text, "regola": rule, "corsivo": bool(italic),
                                 "contesto": node[max(0, mm.start() - 60):mm.end() + 40]})
                break
        if spans:
            buf, last = [], 0
            for s, e, it in spans:
                buf += [node[last:s], it]
                last = e
            node = "".join(buf) + node[last:]
        out.append(node)
        plain = unescape(part)
        tail = (tail + plain)[-3:] if plain.strip() else tail + plain
    return "".join(out), subs


def _presub_rule(term, en, node, mm, italic, tail):
    tipo = term.get("tipo") or ("nome" if term.get("nome") else "altro")
    if tipo not in TIPI_PRESOSTITUZIONE | {"nome"} or term.get("ambiguo"):
        return None
    if en.isupper() or len(en) < 4 or re.findall(r"\d", term["it"]) != re.findall(r"\d", en):
        return None
    text = mm.group(0)
    if re.match(r"-\w", node[mm.end():]) or re.search(r"\w-$", node[:mm.start()]):
        return None  # parola composta col trattino: "Miska the Wolf-Spider"
    if text.isupper() and len(text) > 3:
        return None  # titoli tutti maiuscoli ("FLAME STRIKE"): rari, si lasciano al modello
    single = re.fullmatch(r"\w+", en) is not None
    spell = tipo == "spell" or (tipo == "nome" and not single)
    if italic and _whole_item(node, mm.start(), mm.end()) and (spell or (not single and tipo != "creature_type")):
        return "corsivo"
    if spell and tipo != "nome" and _whole_item(node, mm.start(), mm.end()):
        before = node[:mm.start()]
        lv = list(_LIVELLO.finditer(before))
        if lv and not re.search(r"\.\s", before[lv[-1].end():]):
            return "elenco"
    if _is_title(text):
        if not single:
            return "maiuscole"
        prev = (tail + unescape(node[:mm.start()])).rstrip(" \t\xa0")
        mid = bool(prev) and prev[-1] not in ".!?:;\n•(—–"
        nxt = re.match(r"(?:\s|&nbsp;)+([A-Z]\w*)", node[mm.end():])
        # dopo un'altra maiuscola è parte di un nome più lungo ("Undulating Displacement (Su)"): solo tipi e classi
        # ("Large Outsider", "Arcane Hierophant") restano nomi da tradurre
        in_name = re.search(r"[A-Z][a-z]+(?:\s|&nbsp;)+$", node[:mm.start()]) and tipo not in ("creature_type", "class")
        if mid and not in_name and not (nxt and nxt.group(1).lower() not in _DOPO_NOME):
            if en.lower() not in AMBIGUI:
                return "maiuscole"
            if tipo == "skill" and _DOPO_ABILITA.match(node, mm.end()):
                return "maiuscole"
    if spell and tipo != "nome" and (not single or en.lower() not in AMBIGUI) and _DOPO_INCANTESIMO.match(node, mm.end()):
        return "spell"
    return None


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
# Imperativo di seconda persona a inizio frase ("Scegli una forma"): il manuale usa la terza persona.
_TU_IMP = re.compile(r"(?:^|[.:;!?]\s+|\n\s*)(?:Scegli|Aggiungi|Sottrai|Considera|Tira|Effettua|Usa|Ignora|Ottieni|Guadagni)\b")
# "Saving throw" è sempre "tiro salvezza": "salvataggio" in questi usi è sbagliato (lotto di dicembre).
_SALVATAGGIO = re.compile(r"\b(?:un|il|del|al|nel|sul|ogni|nuovo|proprio|prov[ae] di|bonus (?:base )?(?:di|al)) salvataggio\b"
                          r"|\bsalvataggi?o? (?:di|sulla|sui|su) (?:Tempra|Riflessi|Volontà)\b", re.I)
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
    # numeri che vengono dal nome ufficiale di un termine ("Player's Handbook" = "Manuale del Giocatore 3.5")
    from_terms = {x for en, it in (terms_given or {}).items() for x in numbers(it) - numbers(en)}
    extra = Counter({k: v for k, v in (nb - na).items() if k not in from_terms})
    if extra:
        add("numeri_in_piu", ", ".join(sorted(extra.elements())))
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
    m = _TU.search(plain) or _TU_IMP.search(plain)
    if m and len(plain.split()) >= 8:
        add("seconda_persona", m.group(0).strip(" .:;!?\n"))
    m = _SALVATAGGIO.search(plain)
    if m:
        add("termine_errato", f"{m.group(0)} (tiro salvezza)")
    for d in termini_comuni(en_html, final):
        add("termine_comune", d)
    for w in inglese_isolato(final):
        add("inglese_isolato", w)
    for x in mt_units.leftover(en_html):
        add("misura_non_riconosciuta", x)
    return final, problems


def stored_terms(field):
    """Termini segnalati come mancanti in un campo già tradotto: {EN: IT}."""
    return dict(p["dettaglio"].split(" = ", 1) for p in field.get("problemi") or []
                if p["tipo"] == "termine_mancante" and " = " in p["dettaglio"])


def residual_problems(field):
    """Problemi di un campo già tradotto che restano dopo le correzioni senza ritraduzione (le sigle)."""
    probs = field.get("problemi") or []
    if not any(p["tipo"] == "termine_mancante" for p in probs):
        return probs
    low = no_accents(strip_html(fix_abbreviations(field.get("it") or "")))
    terms = stored_terms(field)
    return [p for p in probs if p["tipo"] != "termine_mancante" or " = " not in p["dettaglio"]
            or not term_regex(terms[p["dettaglio"].split(" = ", 1)[0]]).search(low)]


# «Saving throw» = «tiro salvezza» (SRD italiano). Il modello scrive anche «tiro salve», «CD del salvataggio»,
# «tiro di salvataggio»: correzioni sicure, solo nel testo e non nei tag. Gli altri «salvataggio» restano da rivedere.
_TERMINI = [
    (re.compile(r"\b([Tt])(iro|iri) ([Ss])alve\b(?!zza)"), lambda m: f"{m.group(1)}{m.group(2)} {m.group(3)}alvezza"),
    (re.compile(r"\b([Tt])(iro|iri) (?:di )?salvataggio\b"), lambda m: f"{m.group(1)}{m.group(2)} salvezza"),
    (re.compile(r"\bCD (?:del|di) salvataggio\b"), lambda m: "CD del tiro salvezza"),
]


def fix_terms(html):
    """Corregge i nomi sbagliati del tiro salvezza (vedi _TERMINI). Idempotente; tocca solo il testo, non i tag."""
    def one(part):
        for rx, rep in _TERMINI:
            part = rx.sub(rep, part)
        return part
    return "".join(p if p.startswith("<") else one(p) for p in re.split(r"(<[^>]*>)", html))


# Espressioni di regole cercate senza badare alle maiuscole: (inglese, forma italiana attesa, descrizione).
# Il glossario le trova solo come nomi (maiuscola o corsivo): "a masterwork arrow" sfuggiva (lotto di dicembre).
TERMINI_COMUNI = [
    (r"\bmasterwork\b", r"\bperfett[oaie]\b", "masterwork = perfetto"),
    (r"\battacks? of opportunity\b", r"\battacch?[oi] di opportunità\b", "attack of opportunity = attacco di opportunità"),
    (r"\bhit points?\b", r"\bpunt[oi] ferita\b|\bPF\b", "hit points = punti ferita"),
    (r"\bspell resistance\b", r"\bresistenza agli incantesimi\b|\bRI\b", "spell resistance = resistenza agli incantesimi"),
    (r"\bdamage reduction\b", r"\briduzione del danno\b|\bRD\b", "damage reduction = riduzione del danno"),
    (r"\bcaster level\b", r"\blivell[oi] (?:dell'|di )incantatore\b", "caster level = livello dell'incantatore"),
    (r"\bfull[- ]round action\b", r"\bazion[ei] di round completo\b", "full-round action = azione di round completo"),
    (r"\bstandard action\b", r"\bazion[ei] standard\b", "standard action = azione standard"),
    (r"\bmove action\b", r"\bazion[ei] di movimento\b", "move action = azione di movimento"),
    (r"\bfree action\b", r"\bazion[ei] gratuit[ae]\b", "free action = azione gratuita"),
    (r"\btouch attack\b", r"\battacch?[oi] di contatto\b", "touch attack = attacco di contatto"),
    (r"\bflat[- ]footed\b", r"\bcolt[oaie] alla sprovvista\b|\bimpreparat", "flat-footed = colto alla sprovvista"),
    (r"\barmor class\b", r"\bclasse armatura\b|\bCA\b", "armor class = classe armatura"),
    (r"\bbase attack bonus\b", r"\bbonus di attacco base\b|\bbonus base (?:di|all') ?attacco\b|\bBAB\b", "base attack bonus = bonus di attacco base"),
    (r"\b(?:fortitude|reflex|will) saves?\b|\bsaving throws?\b|\bsave dc\b", r"\btir[oi] salvezza\b|\bTS\b", "saving throw = tiro salvezza"),
]
EN_ONLY = {"however","which","while","whose","although","because","without","within","whereas","whether","though","unless","neither","either"}
def _strip(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or ""))


def testo_senza_titoli(h):
    """Testo senza corsivi e link: titoli di manuali e nomi lasciati in inglese di proposito."""
    h=re.sub(r"<(i|em|a)\b[^>]*>.*?</\1>"," ",h or "",flags=re.S|re.I)
    return _strip(h)
def termini_comuni(en, it):
    """Espressioni di regole dell'inglese (anche in minuscolo) senza la forma italiana attesa nel testo."""
    en_t, it_t = _strip(en).lower(), _strip(it)
    return [d for e,i,d in TERMINI_COMUNI if re.search(e,en_t) and not re.search(i,it_t,re.I)]
def inglese_isolato(it):
    """Parole solo inglesi nel testo italiano, fuori da corsivi e link e non dentro un nome con le maiuscole."""
    toks=re.findall(r"[A-Za-zÀ-ÿ']+", testo_senza_titoli(it))
    out=set()
    for i,w in enumerate(toks):
        if not w.islower():
            continue
        prev = toks[i-1] if i else ""
        nxt = toks[i+1] if i+1 < len(toks) else ""
        if prev[:1].isupper() and nxt[:1].isupper():
            continue  # dentro un titolo: "Lords of Madness"
        if (w.endswith("ly") and len(w) >= 5) or w in EN_ONLY:
            out.add(w)
    return sorted(out)

def recheck(field, en_text, index=None):
    """Ricontrolla un campo di testo già tradotto con le regole attuali, dopo aver corretto sigle e termini.

    en_text: inglese di partenza (come in mt_batch.jsonl). Senza index i termini sono quelli già segnalati
    come mancanti. Ritorna (testo finale, problemi).
    """
    src = compact(en_text)
    terms = index.find(mt_units.protect(src)[0], cap=400) if index is not None else stored_terms(field)
    finish = "length" if any(p["tipo"] == "troncata" for p in field.get("problemi") or []) else "stop"
    return check_field(src, fix_terms(fix_abbreviations(field["it_ph"])), field["misure"], terms, finish)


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
