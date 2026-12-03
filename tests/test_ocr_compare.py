"""scripts/colab/ocr_compare.py: parti senza GPU (normalizzazione, punteggi, scelta delle pagine)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "colab"))
import ocr_compare as oc  # noqa: E402


def test_normalize_toglie_markup_e_ricuce_la_sillabazione():
    md = "## Fireball\n![mappa](x.png)\n**Level:** Sor/Wiz 3 <table><tr><td>judg-\nment</td></tr></table>"
    assert oc.normalize(md) == ["fireball", "level", "sor", "wiz", "3", "judgment"]


def test_word_f1_e_ordine():
    ref = oc.normalize("the quick brown fox jumps")
    assert oc.word_f1(ref, ref) == 1.0
    assert oc.word_f1(ref, []) == 0.0
    swapped = oc.normalize("jumps fox brown quick the")
    assert oc.word_f1(ref, swapped) == 1.0          # stesse parole
    assert oc.order_ratio(ref, swapped) < 0.5        # ordine sbagliato (colonne invertite)


def test_pick_pages_deterministica_e_filtrata():
    lengths = {i: (1000 if i % 2 else 10) for i in range(40)}
    a = oc.pick_pages(40, 5, 32, lengths.get)
    assert a == oc.pick_pages(40, 5, 32, lengths.get)
    assert len(a) == 5 and all(i % 2 and 4 <= i < 36 for i in a)


def test_find_markdown_in_risposte_di_forma_diversa():
    assert oc.find_markdown({"data": {"markdown": "# A"}}) == "# A"
    assert oc.find_markdown({"pages": [{"md": "uno"}, {"md": "due"}]}) == "uno\n\ndue"
    assert oc.find_markdown({"json": {"x": 1}}) is None


def test_summarize_conta_errori_e_ignora_i_vuoti():
    s = oc.summarize([{"f1": 1.0, "ordine": 0.5, "secondi": 2}, {"errore": "x", "secondi": 4}])
    assert s == {"pagine": 2, "f1_parole": 1.0, "ordine": 0.5, "secondi_medi": 3.0, "errori": 1}


def test_parse_tables_html_e_markdown():
    html = "<table><tr><th>Level</th><th>Bonus</th></tr><tr><td>1st</td><td>+1</td></tr></table>"
    md = "testo\n| Level | Bonus |\n|---|---|\n| 1st | +1 |\n\nfine"
    assert oc.parse_tables(html) == [[["Level", "Bonus"], ["1st", "+1"]]]
    assert oc.parse_tables(md) == [[["Level", "Bonus"], ["1st", "+1"]]]
    assert oc.parse_tables("solo testo, nessuna tabella") == []


def test_table_scores_celle_fuse_e_testo_fuori_tabella():
    ref = [[["Level", "Bonus"], ["1st\n2nd", "+1\n+2"]]]          # righe fuse da find_tables
    good = [[["Level", "Bonus"], ["1st", "+1"], ["2nd", "+2"]]]
    s = oc.table_scores(ref, good)
    assert s == {"contenuto": 1.0, "celle": 1.0, "tabelle_lette": 1}
    s = oc.table_scores(ref, [])                                    # tabella letta come prosa
    assert s == {"contenuto": 0.0, "celle": 0.0, "tabelle_lette": 0}
    merged = [[["Level Bonus"], ["1st +1 2nd +2"]]]                 # contenuto giusto, celle sbagliate
    s = oc.table_scores(ref, merged)
    assert s["contenuto"] == 1.0 and s["celle"] == 0.0


def test_normalize_scioglie_le_legature_dei_pdf():
    assert oc.normalize("bene\ufb01t \ufb02ight") == ["benefit", "flight"]
