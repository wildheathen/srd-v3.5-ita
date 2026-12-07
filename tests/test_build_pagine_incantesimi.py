"""scripts/build_pagine_incantesimi.py: pagina del manuale in cui comincia la definizione di ogni incantesimo."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_pagine_incantesimi as bp  # noqa: E402

FIREBALL_EN = """FIREBALL
Evocation [Fire]
Level: Sorcerer/Wizard 3
Components: V, S, M
Casting Time: 1 standard action
Range: Long (400 ft. + 40 ft./level)
Area: 20-ft.-radius spread
Duration: Instantaneous
Saving Throw: Reflex half
Spell Resistance: Yes
A fireball spell deals 1d6 points of fire damage per caster level."""

HASTE_EN = """HASTE
Transmutation
Level: Bard 3, Sorcerer/Wizard 3
Components: V, S, M
Casting Time: 1 standard action
Range: Close (25 ft. + 5 ft./2 levels)
Targets: One creature/level
Duration: 1 round/level
Saving Throw: Fortitude negates (harmless)
Spell Resistance: Yes (harmless)
The creature gains a +1 bonus on attack rolls."""

FIREBALL_IT = """## PALLA DI FUOCO
**Invocazione [Fuoco]**
**Livello:** Mago/Stregone 3
**Componenti:** V, S, M
**Tempo di lancio:** 1 azione standard
**Durata:** Istantanea
**Tiro salvezza:** Riflessi dimezza
**Resistenza agli incantesimi:** Sì
Infligge 1d6 danni da fuoco per livello dell'incantatore."""

HASTE_IT = """## VELOCITÀ
**Trasmutazione**
**Livello:** Bardo 3, Mago/Stregone 3
**Componenti:** V, S, M
**Tempo di lancio:** 1 azione standard
**Durata:** 1 round per livello
**Tiro salvezza:** Tempra nega (innocuo)
**Resistenza agli incantesimi:** Sì (innocuo)
La creatura ottiene un bonus di +1 ai tiri per colpire."""

SOURCES = {"XX": {"name_en": "Example Tome", "name_it": "Tomo d'Esempio", "abbreviation": "XX", "key": "XX"},
           "YY": {"name_en": "Other Tome", "name_it": "Altro Tomo", "abbreviation": "YY", "key": "YY"}}


def footer(n):
    return f'<div data-label="Page-Footer"><p>{n}</p></div>'


def write_page(root, lang, book, pdf, text, printed=None, raw=None):
    folder = root / "data" / ("text-en" if lang == "en" else "ocr") / book
    folder.mkdir(parents=True, exist_ok=True)
    d = {"book_id": book, "page_pdf": pdf, "page_printed": printed, "language": lang, "text_raw": text}
    if raw is not None:
        d["raw_output"] = raw
    (folder / f"p{pdf:03d}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def spell(slug, name, school, book="XX", **kw):
    return {"slug": slug, "name": name, "school": school, "level": "Sorcerer 3, Wizard 3", "source": book,
            "manual_name": SOURCES[book]["name_en"], "reference": "", "book_id": book, "desc_html": "<p>x</p>"} | kw


def make_repo(tmp_path, spells, overlay, pages_en=(), pages_it=(), glossary=None):
    data = tmp_path / "data"
    (data / "i18n" / "it").mkdir(parents=True)
    (data / "spells.json").write_text(json.dumps(spells), encoding="utf-8")
    (data / "i18n" / "it" / "spells.json").write_text(json.dumps(overlay, ensure_ascii=False), encoding="utf-8")
    (data / "sources.json").write_text(json.dumps(SOURCES), encoding="utf-8")
    (data / "book_name_map.json").write_text("{}", encoding="utf-8")
    for p in pages_en:
        write_page(tmp_path, "en", *p)
    for p in pages_it:
        write_page(tmp_path, "it", *p)
    if glossary:
        lines = ["EN,IT,tipo,libro,pagina_en,pagina_it,metodo,confidenza,pdf_en,pdf_it,prova"]
        lines += [f"{en},{it},incantesimo,{book},,,x,alta,,," for en, it, book in glossary]
        (data / "glossary_manuali.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def load(root, rel):
    return {e["slug"]: e for e in json.loads((root / "data" / rel).read_text(encoding="utf-8"))}


# pagine inglesi: numero stampato sulla pagina (scarto +1), una pagina di riempimento per fissare lo scarto
EN_PAGES = [("XX", 10, FIREBALL_EN, 11), ("XX", 11, "testo", 12), ("XX", 12, HASTE_EN, 13), ("XX", 13, "fine", 14)]
# pagine italiane: numero stampato solo nel piè di pagina dell'OCR (scarto -1)
IT_PAGES = [("XX", 20, HASTE_IT, None, footer(19)), ("XX", 21, "testo", None, footer(20)),
            ("XX", 22, FIREBALL_IT, None, footer(21)), ("XX", 23, "fine", None, footer(22))]


def test_pagina_inglese_e_italiana_dal_testo(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation"), spell("haste", "Haste", "Transmutation")],
                     [{"slug": "fireball", "name": "Palla di Fuoco"}, {"slug": "haste", "name": "Velocità"}],
                     EN_PAGES, IT_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    en, it = load(root, "spells.json"), load(root, "i18n/it/spells.json")
    assert (en["fireball"]["page_printed_en"], en["fireball"]["page_pdf_en"]) == (11, 10)
    assert (en["haste"]["page_printed_en"], en["haste"]["page_pdf_en"]) == (13, 12)
    assert (it["fireball"]["book_id_it"], it["fireball"]["page_printed_it"], it["fireball"]["page_pdf_it"]) == ("XX", 21, 22)
    assert (it["haste"]["book_id_it"], it["haste"]["page_printed_it"], it["haste"]["page_pdf_it"]) == ("XX", 19, 20)
    assert res["stats"]["XX"]["en_aggiunte"] == 2 and res["stats"]["XX"]["it_aggiunte"] == 2


def test_check_non_scrive(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")], [{"slug": "fireball", "name": "Palla di Fuoco"}],
                     EN_PAGES, IT_PAGES)
    before = (root / "data" / "spells.json").read_bytes()
    assert bp.main(["--check", "--root", str(root)]) == 0
    assert (root / "data" / "spells.json").read_bytes() == before
    assert not (root / "docs" / "pagine-incantesimi.md").exists()


def test_senza_numero_stampato_solo_indice_pdf(tmp_path):
    pages = [("XX", 10, FIREBALL_EN, None), ("XX", 11, "testo", None)]
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")], [], pages)
    bp.write(root, bp.build(root))
    e = load(root, "spells.json")["fireball"]
    assert e["page_pdf_en"] == 10 and "page_printed_en" not in e


def test_numero_stampato_incoerente_non_si_usa(tmp_path):
    """Un piè di pagina letto male (scarto diverso da quello del resto del libro) non diventa la pagina."""
    pages = [("XX", 10, FIREBALL_EN, 99), ("XX", 11, "a", 12), ("XX", 12, "b", 13), ("XX", 13, "c", 14)]
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")], [], pages)
    res = bp.build(root)
    bp.write(root, res)
    e = load(root, "spells.json")["fireball"]
    assert e["page_pdf_en"] == 10 and "page_printed_en" not in e
    assert ("XX", "en", 10, 99) in res["bad_printed"]


def test_pagina_esistente_diversa_resta_e_va_nel_rapporto(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation", page_printed_en=40)], [], EN_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    e = load(root, "spells.json")["fireball"]
    assert e["page_printed_en"] == 40 and "page_pdf_en" not in e
    assert [(c["slug"], c["lingua"], c["prima"], c["trovata"]) for c in res["conflicts"]] == [("fireball", "EN", "XX p. 40", "XX p. 11")]


def test_pagina_esistente_uguale_confermata(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation", page_printed_en=11)], [], EN_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    assert load(root, "spells.json")["fireball"]["page_pdf_en"] == 10
    assert res["stats"]["XX"]["en_confermate"] == 1 and not res["conflicts"]


def test_pagina_italiana_non_verificata_sostituita_e_segnalata(tmp_path):
    """La pagina italiana di 5clone/Crowdin non è verificata: vince quella trovata nell'OCR, il conflitto va nel rapporto."""
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")],
                     [{"slug": "fireball", "name": "Palla di Fuoco", "book_id_it": "XX", "page_printed_it": 5,
                       "reference": "pag. 5"}], EN_PAGES, IT_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    it = load(root, "i18n/it/spells.json")["fireball"]
    assert (it["page_printed_it"], it["page_pdf_it"]) == (21, 22)
    assert it["reference"] == "pag. 5", "la citazione di Crowdin non si tocca: la mostra l'app solo se non c'è la pagina"
    assert [(c["slug"], c["lingua"], c["prima"], c["trovata"]) for c in res["conflicts"]] == [("fireball", "IT", "XX pag. 5", "XX pag. 21")]


def test_pagina_italiana_di_un_manuale_non_letto_resta(tmp_path):
    """book_id_it è un altro manuale italiano, non letto: può essere una ristampa, non si smentisce."""
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")],
                     [{"slug": "fireball", "name": "Palla di Fuoco", "book_id_it": "YY", "page_printed_it": 5}],
                     EN_PAGES, IT_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    it = load(root, "i18n/it/spells.json")["fireball"]
    assert (it["book_id_it"], it["page_printed_it"], "page_pdf_it" in it) == ("YY", 5, False)
    assert [(c["slug"], c["prima"], c["trovata"]) for c in res["conflicts"]] == [("fireball", "YY pag. 5", "XX pag. 21")]


def test_scuola_andata_a_capo_e_letta_male():
    """"Enchantment (Compulsion) [Mind-" + "Affecting]" e "Ammalimento" dell'OCR: il blocco si trova lo stesso."""
    rows = [(1, "Bless"), (1, "Enchantment (Compulsion) [Mind-"), (1, "Affecting]"), (1, "Level: Clr 1, Pal 1"),
            (2, "#### Anatema"), (2, "Ammalimento (Compulsione) [Paura, Influenza mentale]"), (2, "- Livello: Chr 1")]
    got = bp.prepare(rows)
    assert got[1] == (1, "Enchantment (Compulsion) [Mind-Affecting]")
    assert got[4] == (2, "Ammaliamento (Compulsione) [Paura, Influenza mentale]")
    assert got[5] == (2, "Livello: Chr 1")


def test_libro_diverso_non_si_abbina(tmp_path):
    """Il titolo sta nel testo di XX, ma la voce è di YY: nessuna pagina."""
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation", book="YY")], [], EN_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    assert "page_pdf_en" not in load(root, "spells.json")["fireball"]


def test_scuola_diversa_non_si_scrive(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Abjuration")], [], EN_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    assert "page_pdf_en" not in load(root, "spells.json")["fireball"]
    assert [d["slug"] for d in res["doubts"]] == ["fireball"]


def test_nome_italiano_dal_glossario_dei_manuali(tmp_path):
    """L'overlay ha un refuso di Crowdin: il nome stampato viene dal glossario dei manuali."""
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")], [{"slug": "fireball", "name": "Palla di Fucoo"}],
                     EN_PAGES, IT_PAGES, glossary=[("Fireball", "Palla di Fuoco", "XX")])
    bp.write(root, bp.build(root))
    assert load(root, "i18n/it/spells.json")["fireball"]["page_printed_it"] == 21


def test_stesso_nome_italiano_per_due_voci_non_si_scrive(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation"), spell("fire-ball", "Fire Ball", "Evocation")],
                     [{"slug": "fireball", "name": "Palla di Fuoco"}, {"slug": "fire-ball", "name": "Palla di Fuoco"}],
                     [], IT_PAGES)
    res = bp.build(root)
    bp.write(root, res)
    it = load(root, "i18n/it/spells.json")
    assert "page_pdf_it" not in it["fireball"] and "page_pdf_it" not in it["fire-ball"]
    assert {d["slug"] for d in res["doubts"]} == {"fireball", "fire-ball"}


def test_pagine_sostituite_restano_nello_storico(tmp_path):
    """Dopo la sostituzione i dati non hanno più la pagina vecchia: il rapporto la tiene anche ai giri successivi."""
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")],
                     [{"slug": "fireball", "name": "Palla di Fuoco", "book_id_it": "XX", "page_printed_it": 5}],
                     EN_PAGES, IT_PAGES)
    bp.main(["--root", str(root)])
    bp.main(["--root", str(root)])
    md = (root / "docs" / "pagine-incantesimi.md").read_text(encoding="utf-8")
    assert "| Palla di Fuoco | `fireball` | XX pag. 5 | XX pag. 21 |" in md
    log = (root / "docs" / "pagine-incantesimi-sostituite.csv").read_text(encoding="utf-8").splitlines()
    assert log == ["slug,nome,lingua,prima,trovata", "fireball,Palla di Fuoco,IT,XX pag. 5,XX pag. 21"]


def test_rapporto_scritto(tmp_path):
    root = make_repo(tmp_path, [spell("fireball", "Fireball", "Evocation")], [{"slug": "fireball", "name": "Palla di Fuoco"}],
                     EN_PAGES, IT_PAGES)
    assert bp.main(["--root", str(root)]) == 0
    md = (root / "docs" / "pagine-incantesimi.md").read_text(encoding="utf-8")
    assert "| XX |" in md and "build_pagine_incantesimi.py" in md


def test_idempotente_sui_dati_veri():
    """Sui dati del repo lo script non ha più niente da scrivere: è già stato lanciato."""
    res = bp.build(ROOT)
    assert res["changes"] == 0


def test_dati_veri_complete_arcane():
    """Gli incantesimi del Perfetto Arcanista con il testo letto hanno la pagina inglese e quella italiana."""
    en = load(ROOT, "spells.json")
    it = load(ROOT, "i18n/it/spells.json")
    car = [s for s in en.values() if s["book_id"] == "CAr"]
    assert sum(1 for s in car if s.get("page_printed_en")) >= 115
    assert sum(1 for s in car if it[s["slug"]].get("book_id_it") == "CAr" and it[s["slug"]].get("page_pdf_it") is not None) >= 100


# --- frontend: la pagina nel piè della voce

NODE = r"""
const fs=require('fs'),vm=require('vm');
const [,,appPath,inPath]=process.argv;
const src=fs.readFileSync(appPath,'utf8');
const fn=n=>{const a=src.indexOf('function '+n+'(');if(a<0)throw new Error('manca '+n);
  return src.slice(a,src.indexOf('}',src.slice(a).search(/^}/m)+a)+1)};
const inp=JSON.parse(fs.readFileSync(inPath,'utf8'));
const ctx=vm.createContext({sourcesData:inp.sources,t:(k,r)=>k+':'+JSON.stringify(r||{})});
vm.runInContext(['sameBookName','explicitPage'].map(fn).join(';\n'),ctx);
console.log(JSON.stringify(inp.cases.map(([item,lang,book,cited])=>ctx.explicitPage(item,lang,book,cited))));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node non installato")
def test_frontend_pagina_dai_campi_espliciti(tmp_path):
    cases = [
        [{"book_id": "XX", "page_printed_en": 11, "page_pdf_en": 10}, "EN", "Example Tome"],
        [{"book_id": "XX", "page_printed_en": 11}, "EN", "Example Tome v.3.5"],
        [{"book_id": "XX", "page_printed_en": 11}, "EN", "Other Tome"],  # la citazione è di un altro libro
        [{"book_id": "XX", "page_pdf_en": 10}, "EN", "Example Tome"],  # solo indice del PDF (da 0)
        [{"book_id_it": "XX", "page_printed_it": 21, "page_pdf_it": 22}, "IT", "Tomo d'Esempio"],
        [{"book_id_it": "XX", "page_pdf_it": 22}, "IT", "Tomo d'Esempio"],
        [{"book_id_it": "XX", "page_printed_it": 21}, "IT", "Altro Tomo"],
        [{}, "EN", "Example Tome"],
        [{"book_id": "XX", "page_printed_en": 11}, "EN", "Example Tome", "p. 40"],  # il numero stampato vince
        [{"book_id_it": "XX", "page_pdf_it": 22}, "IT", "Tomo d'Esempio", "pag. 23"],  # senza numero vale la citazione
        [{"book_id_it": "XX", "page_printed_it": 21}, "IT", "Altro Tomo", "pag. 5"],  # altro libro: la citazione
    ]
    js, data = tmp_path / "r.js", tmp_path / "in.json"
    js.write_text(NODE, encoding="utf-8")
    data.write_text(json.dumps({"sources": SOURCES, "cases": cases}), encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(js), str(ROOT / "frontend/app.js"), str(data)],
                                    capture_output=True, encoding="utf-8", check=True).stdout)
    assert out == ["p. 11", "p. 11", "", 'books.pdf_page:{"n":11}', "pag. 21", 'books.pdf_page:{"n":23}', "", "",
                   "p. 11", "pag. 23", "pag. 5"]


def test_frontend_usa_la_pagina_esplicita_nel_piede():
    src = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    body = src[src.index("function renderSourceFooter("):]
    body = body[:body.index("\n}\n")]
    assert "explicitPage(item, 'EN', enBook" in body and "explicitPage(item, 'IT', itBook" in body
    for lang in ("it", "en"):
        strings = json.loads((ROOT / "frontend" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        assert "${n}" in strings["books.pdf_page"]
