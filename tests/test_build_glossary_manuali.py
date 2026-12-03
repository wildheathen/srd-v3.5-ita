"""scripts/build_glossary_manuali.py: blocchi di definizione, impronta, abbinamento, errori di OCR, confronto."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_glossary_manuali as g  # noqa: E402

EN_SPELLS = """Fireball
Evocation [Fire]
Level: Sor/Wiz 3
Components: V, S, M
Casting Time: 1 standard action
Range: Long (400 ft. + 40 ft./level)
Area: 20-ft.-radius spread
Duration: Instantaneous
Saving Throw: Reflex half
Spell Resistance: Yes
A fireball spell deals 1d6 points of fire damage per caster level (maximum 10d6).
Haste
Transmutation
Level: Brd 3, Sor/Wiz 3
Components: V, S, M
Casting Time: 1 standard action
Range: Close (25 ft. + 5 ft./2 levels)
Targets: One creature/level
Duration: 1 round/level
Saving Throw: Fortitude negates (harmless)
Spell Resistance: Yes (harmless)
The creature gains a +1 bonus on attack rolls and a +1 dodge bonus to AC."""

IT_SPELLS = """### Palla di fuoco
Invocazione [Fuoco]
**Livello:** Mag/Str 3
**Componenti:** V, S, M
**Tempo di lancio:** 1 azione standard
**Raggio di azione:** Lungo (120 m + 12 m per livello)
**Area:** Propagazione del raggio di 6 m
**Durata:** Istantanea
**Tiro salvezza:** Riflessi dimezza
**Resistenza agli incantesimi:** Sì
Infligge 1d6 danni da fuoco per livello dell'incantatore (fino a un massimo di 10d6).
### Velocità
Trasmutazione
**Livello:** Brd 3, Mag/Str 3
**Componenti:** V, S, M
**Tempo di lancio:** 1 azione standard
**Raggio di azione:** Vicino (7,5 m + 1,5 m ogni 2 livelli)
**Bersagli:** Una creatura per livello
**Durata:** 1 round per livello
**Tiro salvezza:** Tempra nega (innocuo)
**Resistenza agli incantesimi:** Sì (innocuo)
La creatura ottiene un bonus di +1 ai tiri per colpire e un bonus di schivare di +1 alla CA."""


def lines(text, page=1):
    return [(page, ln.strip()) for ln in g.clean(text).split("\n") if ln.strip()]


def test_clean_legature_trattini_markdown():
    assert g.clean("antimagic ﬁ eld") == "antimagic field"
    assert g.clean("a –4 penalty") == "a -4 penalty"
    assert g.clean("**Livello:** *palla di fuoco*") == "Livello: palla di fuoco"
    assert g.clean("Scudo su altri<sup>F</sup>:") == "Scudo su altri:"


def test_impronta_uguale_nelle_due_lingue():
    en = g.features("Prerequisites: Str 13, fighter level 4th. +2 bonus, 1d8, DC 15, see page 38, 1,000 gp", "en")
    it = g.features("Prerequisiti: For 13, guerriero di 4° livello. bonus di +2, 1d8, CD 15, vedi pagina 38, 1.000 mo",
                    "it")
    assert en == it
    assert {"ab:STR13", "o:4", "s:+2", "d:1d8", "dc:15", "p:38", "gp:1000"} <= set(en)


def test_misure_non_sono_bonus():
    assert "s:+10" not in g.features("speed +10 feet", "en")
    assert "s:+3" not in g.features("velocità +3 metri", "it")


def test_incantesimi_abbinati_anche_in_ordine_diverso():
    en = g.extract_spells(lines(EN_SPELLS), "en")
    it_text = IT_SPELLS.split("### Velocità")
    it = g.extract_spells(lines("### Velocità" + it_text[1] + "\n" + it_text[0]), "it")  # ordine alfabetico italiano
    assert [b.name for b in en] == ["Fireball", "Haste"]
    assert [b.name for b in it] == ["Velocità", "Palla di fuoco"]
    pairs = {e.name: t.name for e, t, s, m in g.match(en, it, 0.45)}
    assert pairs == {"Fireball": "Palla di fuoco", "Haste": "Velocità"}


def test_scuola_diversa_non_si_abbina():
    en = g.extract_spells(lines(EN_SPELLS), "en")
    it = g.extract_spells(lines(IT_SPELLS.replace("Invocazione [Fuoco]", "Abiurazione")), "it")
    pairs = {e.name: t.name for e, t, s, m in g.match(en, it, 0.45)}
    assert "Fireball" not in pairs


def test_coppia_ambigua_scartata():
    """Due blocchi italiani con la stessa impronta: nessuno dei due vince, la coppia si scarta."""
    e = g.Block("talento", "Iron Will", "en", 1, 0, body="x" * 200, feats=Counter({"s:+2": 1, "ts:Will": 1}),
                extra={"type": "GEN", "prereq": ""})
    a = g.Block("talento", "Volontà di ferro", "it", 1, 0, body="x" * 200, feats=Counter({"s:+2": 1, "ts:Will": 1}),
                extra={"type": "GEN", "prereq": ""})
    b = g.Block("talento", "Copia", "it", 1, 1, body="x" * 200, feats=Counter({"s:+2": 1, "ts:Will": 1}),
                extra={"type": "GEN", "prereq": ""})
    assert g.match([e], [a, b], 0.3) == []
    assert len(g.match([e], [a], 0.3)) == 1


def test_titolo_inglese_su_due_righe():
    en_names = {g.key("Mage's Magnificent Mansion"): "Mage's Magnificent Mansion"}
    ls = [(1, "lasts for the duration."), (1, "Mordenkainen's Magnificent"), (1, "Mansion")]
    assert g.heading_name(ls, 2, "en", en_names)[0] == "Mordenkainen's Magnificent Mansion"
    ls = [(1, "end of text."), (1, "EXPEDITIOUS RETREAT,"), (1, "SWIFT")]
    assert g.heading_name(ls, 2, "en", {})[0] == "EXPEDITIOUS RETREAT, SWIFT"
    ls = [(1, "end of text."), (1, "GREATER TWO-WEAPON FIGHTING"), (1, "[GENERAL]")]
    assert g.heading_name(ls, 2, "en", {})[0] == "GREATER TWO-WEAPON FIGHTING"


def test_abilita_con_titolo_a_capo():
    text = "TUMBLE (DEX; TRAINED ONLY;\nARMOR CHECK PENALTY)\nCheck: DC 15 Tumble check."
    b = g.extract_skills(lines(text), "en")
    assert [(x.name, x.hard) for x in b] == [("TUMBLE", ("DEX", ("ACP", "TR")))]


def test_errori_di_ocr():
    vocab = Counter({"occhi": 186, "infuocati": 3, "colpo": 200, "senza": 100, "armi": 300})
    assert g.ocr_suspects("Occchi Infuocati", vocab)
    assert g.ocr_suspects("Colpo SenzaArmi Migliorato", vocab)
    assert g.ocr_suspects("W contro Incantesimo Migliorato", vocab)
    assert not g.ocr_suspects("Occhi Infuocati", vocab)


def test_nomi_maghi_forme_srd():
    assert g.srd_forms("Bigby's Clenched Fist") == ["Clenched Fist", "Mage's Clenched Fist"]
    assert g.srd_forms("Fireball") == []


def test_confronto_per_categoria_e_nomi_dei_maghi():
    official = {
        g.key("Heal"): [{"Term": "Heal", "Term (IT)": "Guarire", "Description": "[Skills] Skill", "Origine": "crowdin"},
                        {"Term": "Heal", "Term (IT)": "Guarigione", "Description": "[Spells] Spell", "Origine": "crowdin"}],
        g.key("Clenched Fist"): [{"Term": "Clenched Fist", "Term (IT)": "Pugno Serrato", "Description": "[Spells] Spell",
                                  "Origine": "crowdin"}],
    }
    rows = [{"EN": "Heal", "IT": "Guarigione", "tipo": "incantesimo", "libro": "PH"},
            {"EN": "Heal", "IT": "Guarire", "tipo": "abilità", "libro": "PH"},
            {"EN": "Bigby's Clenched Fist", "IT": "Pugno serrato di Bigby", "tipo": "incantesimo", "libro": "PH"},
            {"EN": "Allegro", "IT": "Allegro", "tipo": "incantesimo", "libro": "CAd"}]
    conf, new, confl, internal = g.compare(rows, official, {})
    assert len(conf) == 3 and [r["EN"] for r in new] == ["Allegro"] and not confl and not internal


def test_ocr_rivelato_dal_glossario():
    """Il nome compare solo nel titolo e la forma del glossario sta nel testo: è un errore di OCR, non un conflitto."""
    official = {g.key("Toughness"): [{"Term": "Toughness", "Term (IT)": "Robustezza", "Description": "[Feats] Feat",
                                      "Origine": "crowdin"}]}
    row = {"EN": "Toughness", "IT": "Robustesza", "tipo": "talento", "libro": "PH"}
    d = {"rows": [row], "suspects": [], "texts": {"PH": g.key("robustesza ... robustezza e robustezza")}}
    g.flag_by_official(d, official)
    assert d["rows"] == [] and d["suspects"][0]["IT"] == "Robustesza"


def test_lettura_pagine_e_numero_stampato(tmp_path):
    folder = tmp_path / "data" / "ocr" / "XX"
    folder.mkdir(parents=True)
    raw = '<div data-label="Page-Footer"><p>154</p></div>'
    (folder / "p003.json").write_text(json.dumps({"page_pdf": 3, "text_raw": "## TITOLO\n\nTesto", "raw_output": raw}),
                                      encoding="utf-8")
    ls, printed = g.load_book("XX", "it", tmp_path)
    assert ls == [(3, "## TITOLO"), (3, "Testo")] and printed == {3: 154}
    assert g.page_label(printed, 3) == "154" and g.page_label({4: None}, 4) == "pdf 4"


def test_script_senza_caratteri_di_controllo():
    s = (ROOT / "scripts" / "build_glossary_manuali.py").read_text(encoding="utf-8")
    assert not any(ord(c) < 32 and c not in "\n\t" for c in s)


@pytest.mark.skipif(not g.OUT_CSV.exists(), reason="glossario dai manuali non generato")
def test_glossario_generato_ben_formato():
    with open(g.OUT_CSV, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == g.FIELDS
        rows = list(reader)
    assert len(rows) > 500
    seen = set()
    for r in rows:
        assert r["EN"].strip() and r["IT"].strip() and r["libro"] in g.BOOKS
        assert r["confidenza"] in {"alta", "media"} and r["metodo"] and r["prova"]
        assert (ROOT / "data" / "text-en" / r["libro"] / f"p{int(r['pdf_en']):03d}.json").exists()
        assert (ROOT / "data" / "ocr" / r["libro"] / f"p{int(r['pdf_it']):03d}.json").exists()
        k = (r["libro"], r["tipo"], g.key(r["EN"]), g.key(r["IT"]))
        assert k not in seen
        seen.add(k)
    # gli errori di OCR noti non entrano nel glossario
    its = {g.key(r["IT"]) for r in rows}
    assert not its & {g.key("Mantello del caos"), g.key("Robustesza"), g.key("Occchi Infuocati")}


def test_stesso_nome_altra_voce_non_e_conflitto():
    official = {g.key("Moment of Clarity"): [{"Term": "Moment of Clarity", "Term (IT)": "Momento di Purezza",
                                              "Description": "[Spells] Spell", "Origine": "crowdin"}]}
    rows = [{"EN": "Moment of Clarity", "IT": "Momento di chiarezza", "tipo": "privilegio di classe", "libro": "CD"}]
    conf, new, confl, internal = g.compare(rows, official, {})
    assert not confl and len(new) == 1
