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
