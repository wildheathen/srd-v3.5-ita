"""scripts/build_dashboard.py: conteggi per lingua, registri delle pagine, PDF disponibili."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_dashboard  # noqa: E402

OCR = "datalab-to/chandra-ocr-2"


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def pdf(book, lang, pagine, tipo="scansione"):
    return {"book_id": book, "language": lang, "pagine": pagine, "tipo": tipo, "file": f"{book}-{lang}-{tipo}.pdf"}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Repository finto: si prepara con catalog/register/page e si genera con build()."""
    data = tmp_path / "data"
    monkeypatch.setattr(build_dashboard, "ROOT", tmp_path)
    monkeypatch.setattr(build_dashboard, "DATA", data)

    class Repo:
        def catalog(self, *pdfs):
            write(data / "ocr-progress" / "catalogo-pdf.json", {"pdf": list(pdfs)})

        def register(self, book, lang, stati, modello=OCR):
            name = f"{book}.json" if lang == "it" else f"{book}.en.json"
            write(data / "ocr-progress" / name, {"book_id": book, "language": lang, "pages": [
                {"page_pdf": i, "stato": s, "modello": modello} for i, s in enumerate(stati)]})

        def page(self, book, lang, i, stato="letta", engine="vllm", model=OCR):
            folder = "ocr" if lang == "it" else "text-en"
            obj = {"book_id": book, "page_pdf": i, "language": lang, "engine": engine, "stato": stato}
            if model:
                obj["model"] = model
            write(data / folder / book / f"p{i:03}.json", obj)

        def raw(self, path, text):
            write(data / path, text)

        def build(self):
            build_dashboard.main()
            out = json.loads((data / "catalogo-stato.json").read_text(encoding="utf-8"))
            self.html = (tmp_path / "catalogo.html").read_text(encoding="utf-8")
            self.totali = out.get("totali")
            return {r["id"]: r for r in out["manuali"]}

    return Repo()


def test_italiano_e_inglese_dello_stesso_libro_si_contano_separati(repo):
    repo.catalog(pdf("CW", "it", 4), pdf("CW", "en", 4))
    repo.register("CW", "it", ["letta"] * 4)
    repo.register("CW", "en", ["letta"] * 2)
    rows = repo.build()
    assert list(rows) == ["CW"]
    it, en = rows["CW"]["lettura"]["it"], rows["CW"]["lettura"]["en"]
    assert (it["lette"], it["totale"]) == (4, 4)
    assert (en["lette"], en["totale"]) == (2, 4)
    # 4 + 2 supera le 4 pagine di un PDF, ma l'inglese non è finito
    assert rows["CW"]["stato"] == "lettura in corso"


def test_testo_disponibile_solo_se_ogni_pdf_e_stato_letto(repo):
    repo.catalog(pdf("AA", "it", 2), pdf("AA", "en", 2), pdf("BB", "it", 3), pdf("BB", "en", 2))
    repo.register("AA", "it", ["letta", "problema"])
    repo.register("AA", "en", ["letta", "verificata"])
    repo.register("BB", "en", ["letta", "letta"])
    rows = repo.build()
    assert rows["AA"]["stato"] == "testo disponibile"
    assert rows["BB"]["stato"] == "lettura in corso"
    assert rows["BB"]["lettura"]["it"] == {"lette": 0, "problema": 0, "totale": 3, "stati": {}, "modi": {}}


def test_pagine_con_problema_non_sono_pagine_lette(repo):
    repo.catalog(pdf("AA", "it", 4))
    repo.register("AA", "it", ["letta", "rivista_auto", "problema", "non_scansionata"])
    row = repo.build()["AA"]
    assert (row["lettura"]["it"]["lette"], row["lettura"]["it"]["problema"]) == (2, 1)
    assert row["pagine_lette"]["it"] == {"letta": 1, "rivista_auto": 1, "problema": 1}
    assert row["stato"] == "lettura in corso"
    assert "2/4 (OCR), 1 rivista auto, 1 con problema" in repo.html


def test_registro_senza_file_pagina_conta_e_solo_problemi_non_e_testo_disponibile(repo):
    repo.catalog(pdf("MAP", "it", 1))
    repo.register("MAP", "it", ["problema"])
    row = repo.build()["MAP"]
    assert row["lettura"]["it"]["problema"] == 1
    assert row["stato"] == "lettura in corso"


def test_file_pagina_senza_registro_e_registro_che_prevale(repo):
    repo.catalog(pdf("AA", "it", 3))
    repo.register("AA", "it", ["verificata"])
    repo.page("AA", "it", 0, stato="letta")
    repo.page("AA", "it", 1, stato="letta")
    it = repo.build()["AA"]["lettura"]["it"]
    assert it["stati"] == {"verificata": 1, "letta": 1}
    assert it["lette"] == 2


def test_testo_digitale_e_ocr(repo):
    repo.catalog(pdf("AA", "en", 2, "testo_digitale"), pdf("BB", "en", 2))
    repo.register("AA", "en", ["letta"], modello="pymupdf 2.2")
    repo.page("AA", "en", 1, engine="pymupdf 2.2", model=None)
    repo.register("BB", "en", ["letta", "letta"])
    rows = repo.build()
    assert rows["AA"]["lettura"]["en"]["modi"] == {"testo digitale": 2}
    assert rows["BB"]["lettura"]["en"]["modi"] == {"OCR": 2}
    assert "2/2 (testo digitale)" in repo.html and "2/2 (OCR)" in repo.html


@pytest.mark.parametrize("ordine", [1, -1])
def test_due_pdf_nella_stessa_lingua(repo, ordine):
    repo.catalog(*[pdf("MIC", "en", 5, "testo_digitale"), pdf("MIC", "en", 3, "scansione_con_ocr")][::ordine])
    repo.register("MIC", "en", ["letta"] * 4, modello="pymupdf 2.2")
    row = repo.build()["MIC"]
    assert sorted(p["pagine"] for p in row["pdf"]["en"]) == [3, 5]
    assert row["lettura"]["en"]["totale"] == 5  # il totale è del PDF da cui si è letto
    assert row["stato"] == "lettura in corso"
    assert "testo digitale, 5 pag." in repo.html and "scansione con ocr, 3 pag." in repo.html


def test_totali_per_lingua(repo):
    repo.catalog(pdf("AA", "it", 2), pdf("AA", "en", 3))
    repo.register("AA", "it", ["letta", "problema"])
    repo.register("AA", "en", ["letta"] * 3, modello="pymupdf 2.2")
    repo.build()
    assert repo.totali["it"] == {"manuali": 1, "lette": 1, "problema": 1, "modi": {"OCR": 2}}
    assert repo.totali["en"] == {"manuali": 1, "lette": 3, "problema": 0, "modi": {"testo digitale": 3}}


def test_file_scritti_a_meta_non_fermano_la_generazione(repo):
    repo.catalog(pdf("AA", "it", 2))
    repo.raw("ocr-progress/AA.json", '{"book_id": "AA", "pages": [')
    repo.page("AA", "it", 0)
    repo.raw("ocr/AA/p001.json", "{")
    row = repo.build()["AA"]
    assert row["pagine_lette"]["it"] == {"letta": 1, "illeggibile": 1}
    assert row["stato"] == "lettura in corso"


def test_libro_letto_ma_assente_dai_cataloghi_non_sparisce(repo):
    repo.catalog()
    repo.register("ZZ", "en", ["letta"])
    row = repo.build()["ZZ"]
    assert row["lettura"]["en"]["lette"] == 1
    assert row["lettura"]["en"]["totale"] is None


def test_catalogo_html_corrisponde_al_json_nel_repository():
    stato = json.loads((ROOT / "data" / "catalogo-stato.json").read_text(encoding="utf-8"))
    assert (ROOT / "catalogo.html").read_text(encoding="utf-8") == build_dashboard.render(stato)


SIGLE = ("SC", "SpC", "Ci", "CS", "SRD", "ECS", "CAr")


def voci_per_manuale(repo, categoria, *entries, overlay=()):
    """Genera con le sole voci date e restituisce {manuale: voci} per i manuali che ne hanno."""
    repo.catalog()
    repo.raw("sources.json", json.dumps({k: {"name_en": k} for k in SIGLE}))
    repo.raw(f"{categoria}.json", json.dumps(list(entries)))
    repo.raw(f"i18n/it/{categoria}.json", json.dumps(list(overlay)))
    return {k: r for k, r in repo.build().items() if r["voci_totali"]}


@pytest.mark.parametrize("categoria, source, book_id, atteso", [
    ("spells", "SC", "SpC", "SpC"),            # SC in sources.json è Sunless Citadel, qui vuol dire Spell Compendium
    ("skills", "Ci", "CS", "CS"),              # trucchi di abilità del Complete Scoundrel marcati CityScape
    ("feats", "complete-mage", "CS", "CS"),    # sigla assente da sources.json
    ("skills", None, "CS", "CS"),              # source mancante
    ("classes", "SRD", "ECS", "SRD"),          # testo dell'SRD con book_id di una ristampa
    ("spells", "CAr", "SpC", "CAr"),           # incantesimo ristampato: resta sul manuale di source
    ("spells", "SC", None, "SC"),              # senza book_id resta source
])
def test_book_id_solo_quando_source_non_e_affidabile(repo, categoria, source, book_id, atteso):
    voce = {"slug": "x", "name": "X", "desc_html": "text", "source": source, "book_id": book_id}
    rows = voci_per_manuale(repo, categoria, voce, overlay=[{"slug": "x", "desc_html": "testo"}])
    assert list(rows) == [atteso]
    assert (rows[atteso]["voci"], rows[atteso]["voci_tradotte"]) == ({categoria: 1}, 1)
