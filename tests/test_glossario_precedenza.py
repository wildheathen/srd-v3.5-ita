"""build_official_glossary.py --manuali: precedenza SRD italiano > manuale > Crowdin (proposta, spenta di default)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_official_glossary as bog  # noqa: E402


def test_precedenza_manuali_nel_glossario_ufficiale():
    """--manuali: SRD italiano > manuale > Crowdin; i rifiutati restano a Crowdin; i nomi nuovi si aggiungono."""
    out = [
        {"Term": "Blade Storm", "Term (IT)": "Tempesta di Frecce", "Description": "[Spells] Spell", "Origine": "crowdin",
         "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0},
        {"Term": "Haste", "Term (IT)": "Velocità", "Description": "[Spells] Spell", "Origine": "crowdin",
         "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0},
        {"Term": "Cleave", "Term (IT)": "Incalzare", "Description": "[Feats] Feat", "Origine": "srd_it",
         "Term (IT) Crowdin": "Fendere", "Occorrenze SRD IT": 3},
        {"Term": "Heal", "Term (IT)": "Guarire", "Description": "[Skills] Skill", "Origine": "crowdin",
         "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0},
        {"Term": "Augment Familiar", "Term (IT)": "Aumentare Famiglio", "Description": "[Spells] Spell",
         "Origine": "crowdin", "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0},
    ]
    man = {(en.lower(), tipo): {"EN": en, "IT": it, "tipo": tipo, "libro": "PH"} for en, it, tipo in [
        ("Blade Storm", "Tempesta di Lame", "incantesimo"), ("Haste", "Velocità", "incantesimo"),
        ("Cleave", "Fendente", "talento"), ("Heal", "Guarigione", "incantesimo"),
        ("Augment Familiar", "Aumentare famiglia", "incantesimo"), ("Allegro", "Allegro", "incantesimo")]}
    old = set(bog.MANUALI_RIFIUTATI)
    bog.MANUALI_RIFIUTATI.add("augment familiar")
    try:
        stats = bog.apply_manuali(out, "", man)
    finally:
        bog.MANUALI_RIFIUTATI.clear()
        bog.MANUALI_RIFIUTATI.update(old)
    by = {r["Term"]: r for r in out}
    assert by["Blade Storm"]["Term (IT)"] == "Tempesta di Lame" and by["Blade Storm"]["Origine"] == "manuale"
    assert by["Blade Storm"]["Term (IT) Crowdin"] == "Tempesta di Frecce"
    assert by["Haste"]["Origine"] == "manuale" and by["Haste"]["Term (IT)"] == "Velocità"
    assert by["Cleave"]["Term (IT)"] == "Incalzare" and by["Cleave"]["Origine"] == "srd_it"
    assert by["Heal"]["Term (IT)"] == "Guarire"  # abilità: la coppia dell'incantesimo non la tocca
    assert by["Augment Familiar"]["Term (IT)"] == "Aumentare Famiglio"
    assert by["Allegro"]["Description"].startswith("[Manuali]")
    assert stats == {"sostituito": 1, "confermato": 1, "srd_diverso": 1, "rifiutato": 1, "aggiunto": 1}


def test_manuali_senza_conflitti_lascia_crowdin_dove_i_due_differiscono():
    """--manuali --senza-conflitti: conferme e aggiunte sì, ma dove manuale e Crowdin differiscono resta Crowdin
    finché Davide non decide (docs/glossario-manuali-conflitti.md)."""
    out = [
        {"Term": "Blade Storm", "Term (IT)": "Tempesta di Frecce", "Description": "[Spells] Spell", "Origine": "crowdin",
         "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0},
        {"Term": "Haste", "Term (IT)": "Velocità", "Description": "[Spells] Spell", "Origine": "crowdin",
         "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0},
    ]
    man = {(en.lower(), tipo): {"EN": en, "IT": it, "tipo": tipo, "libro": "PH"} for en, it, tipo in [
        ("Blade Storm", "Tempesta di Lame", "incantesimo"), ("Haste", "Velocità", "incantesimo"),
        ("Allegro", "Allegro", "incantesimo")]}
    stats = bog.apply_manuali(out, "", man, senza_conflitti=True)
    by = {r["Term"]: r for r in out}
    assert by["Blade Storm"]["Term (IT)"] == "Tempesta di Frecce" and by["Blade Storm"]["Origine"] == "crowdin"
    assert by["Haste"]["Origine"] == "manuale"
    assert by["Allegro"]["Description"].startswith("[Manuali]")
    assert stats == {"conflitto_lasciato": 1, "confermato": 1, "aggiunto": 1}


def test_scelte_a_mano_vincono_e_ricordano_la_forma_precedente():
    out = [{"Term": "Phieran's Resolve", "Term (IT)": "Risolutezza di Pheran", "Description": "[Spells] Spell",
            "Origine": "manuale", "Term (IT) Crowdin": "Risolutezza di Phirean", "Occorrenze SRD IT": 0},
           {"Term": "Haste", "Term (IT)": "Velocità", "Description": "[Spells] Spell", "Origine": "crowdin",
            "Term (IT) Crowdin": "", "Occorrenze SRD IT": 0}]
    n = bog.apply_scelte(out, "", {"Phieran's Resolve": ("Risolutezza di Phieran", "refuso")})
    assert n == 1 and out[0]["Term (IT)"] == "Risolutezza di Phieran" and out[0]["Origine"] == "scelta"
    assert out[0]["Term (IT) Crowdin"] == "Risolutezza di Phirean" and out[1]["Term (IT)"] == "Velocità"


def test_le_scelte_riguardano_termini_del_glossario():
    import csv
    with open(bog.CROWDIN, encoding="utf-8-sig", newline="") as f:
        terms = {r["Term"].strip() for r in csv.DictReader(f)}
    terms |= {m["EN"] for m in bog.load_manuali().values()}  # termini aggiunti dal glossario dei manuali
    assert set(bog.SCELTE) <= terms
