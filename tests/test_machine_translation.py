"""Traduzione automatica EN->IT (issue #32, tappa 4): misure, selezione, controlli, non-sovrascrittura."""
import csv
import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "colab")]

import crowdin_sync  # noqa: E402
import mt_apply  # noqa: E402
import mt_checks as mc  # noqa: E402
import mt_units as mu  # noqa: E402
import translate_batch as tb  # noqa: E402


def translate(text, *pairs):
    """Protegge le misure, simula il traduttore sostituendo parole, rimette le misure."""
    prot, items = mu.protect(text)
    for a, b in pairs:
        prot = prot.replace(a, b)
    out, problems = mu.restore(prot, items)
    assert not problems
    return out


# ── Misure ───────────────────────────────────────────────────────────────

class TestUnits:
    def test_issue_case_medium(self):
        assert translate("100 ft. + 10 ft./level", ("/level", "/livello")) == "30 m + 3 m/livello"

    def test_issue_case_close(self):
        assert translate("25 ft. + 5 ft. per 2 levels", ("per 2 levels", "per 2 livelli")) == "7,5 m + 1,5 m per 2 livelli"
        assert translate("Close (25 ft. + 5 ft./2 levels)", ("Close", "Vicino"), ("levels", "livelli")) \
            == "Vicino (7,5 m + 1,5 m/2 livelli)"

    @pytest.mark.parametrize("en, it", [
        ("60 feet", "18 metri"), ("60 ft.", "18 m"), ("1,000 feet", "300 metri"), ("10,000 feet", "3.000 metri"),
        ("1 foot", "30 cm"), ("3 feet", "90 cm"), ("ten feet", "3 metri"), ("2-1/2 feet", "75 cm"), ("5 1/2 feet", "1,65 metri"),
        ("5 to 10 feet", "1,5 metri to 3 metri"), ("10-by-10 feet", "3 metri-by-3 metri"),
        ("5 ft./5 ft.", "1,5 m/1,5 m"), ("1d4x10 feet", "1d4x3 metri"), ("+10 feet", "+3 metri"),
        ("60 &nbsp;feet", "18 metri"), ("60\n   feet", "18 metri"), ("0 ft.", "0 m"),
    ])
    def test_feet(self, en, it):
        assert translate(en) == it

    def test_adjective_form(self):
        assert mu.protect("a 20-foot-radius burst")[0] == "a [[M1]]-radius burst"

    def test_sentence_period_is_kept(self):
        assert translate("It moves 30 ft. Then it stops.") == "It moves 9 m. Then it stops."
        assert translate("The creature can see up to 60 ft.") == "The creature can see up to 18 m."
        assert translate("<td>30 ft.</td>") == "<td>9 m</td>"

    @pytest.mark.parametrize("text", ["2d6 feet", "stands on one foot", "back to your feet", '<td colspan="5">feet</td>'])
    def test_not_a_measure(self, text):
        assert mu.protect(text) == (text, [])

    def test_unrecognised_dice_feet_is_reported(self):
        assert mu.leftover("a 2d6 feet fall")

    @pytest.mark.parametrize("text, unit, shown", [
        ("5 pounds", "libbra", "2,5 kg"), ("10 lb.", "libbra", "5 kg"), ("3 miles", "miglio", "4,5 km"),
        ("1 mile", "miglio", "1,5 km"), ("2 inches", "pollice", "5 cm"), ("10 cubic feet", "piede cubo", "270 dm3"),
        ("5 square feet", "piede quadrato", "0,45 metri quadrati"),
    ])
    def test_other_units_are_converted(self, text, unit, shown):
        """Regole verificate sull'SRD italiano (dal 2026-12-07; prove in tests/test_mt_unita_regole.py)."""
        prot, items = mu.protect(text)
        assert mu.restore(prot, items)[0] == shown
        assert mu.unverified(items) == []

    def test_only_fahrenheit_is_still_unverified(self):
        assert [u for u, r in mu.UNITA.items() if r["fattore"] is None] == ["grado Fahrenheit"]
        assert mu.UNITA["piede"]["fattore"] == 0.3

    def test_placeholder_problems(self):
        prot, items = mu.protect("5 feet and then 10 feet away")
        kinds = lambda t: sorted(p["tipo"] for p in mu.restore(t, items)[1])
        assert kinds(prot) == []
        assert kinds("[[M1]]") == ["misura_mancante"]
        assert kinds("[[M1]] [[M2]] [[M2]]") == ["misura_ripetuta"]
        assert kinds("[[M1]] [[M2]] [[M9]]") == ["segnaposto_inventato"]


# ── Selezione ────────────────────────────────────────────────────────────

EN_TEXT = "<p>The target is dazed and you must make a save when it is hit by the spell from this list of effects.</p>"


class TestSelection:
    def base(self, **kw):
        return {"slug": "a", "name": "Alpha Strike", "desc_html": EN_TEXT, **kw}

    def fields(self, overlay, **kw):
        sel, excl = mc.select("spells", [self.base()], overlay, **kw)
        return (sorted(sel[0]["fields"]) if sel else []), excl

    def test_missing_overlay(self):
        assert self.fields([])[0] == ["desc_html", "name"]

    def test_overlay_equal_to_english(self):
        same = "<p>\n The target is dazed and you must make a  save when it is hit by the spell from this list of effects. </p>"
        assert self.fields([{"slug": "a", "name": "Alpha Strike", "desc_html": same}])[0] == ["desc_html", "name"]

    def test_real_italian_is_never_selected(self):
        ov = [{"slug": "a", "name": "Colpo Alfa", "desc_html": "<p>Il bersaglio è frastornato.</p>"}]
        assert self.fields(ov)[0] == []

    def test_only_missing_fields(self):
        assert self.fields([{"slug": "a", "name": "Colpo Alfa", "desc_html": EN_TEXT}])[0] == ["desc_html"]

    def test_empty_english(self):
        assert mc.select("spells", [self.base(desc_html="<p> </p>", name="")], [])[0] == []

    def test_reviewed_is_excluded(self):
        f, excl = self.fields([{"slug": "a", "name": "Alpha Strike", "desc_html": EN_TEXT, "reviewed": True}])
        assert f == [] and excl == {"revisionata": ["a"]}

    def test_official_srd_text_is_excluded(self):
        f, excl = self.fields([{"slug": "a", "name": "Colpo Alfa", "desc_html": EN_TEXT}], official={"a"})
        assert f == [] and excl == {"testo_ufficiale_srd": ["a"]}

    def test_mixed_text_only_on_request(self):
        mixed = EN_TEXT.replace("The target", "<b>Bersaglio:</b> The target")
        ov = [{"slug": "a", "name": "Colpo Alfa", "desc_html": mixed}]
        f, excl = self.fields(ov)
        assert f == [] and excl == {"misto": ["a"]}
        assert self.fields(ov, include_mixed=True)[0] == ["desc_html"]

    def test_duplicate_slug_is_taken_once(self):
        sel, excl = mc.select("spells", [self.base(), self.base(name="Other")], [])
        assert len(sel) == 1 and excl == {"slug_doppio": ["a"]}

    @pytest.mark.parametrize("cat", list(mc.CAMPI))
    def test_real_data_selects_only_missing_or_english(self, cat):
        load = lambda p: json.loads((ROOT / "data" / p).read_text(encoding="utf-8"))
        ov = load(f"i18n/it/{cat}.json")
        om = {}
        for e in ov:
            om.setdefault(e["slug"], e)
        sel, _ = mc.select(cat, load(f"{cat}.json"), ov)
        for e in sel:
            for f, en in e["fields"].items():
                it = om.get(e["slug"], {}).get(f)
                assert not mc.norm(it) or mc.norm(it) == mc.norm(en), f"{cat}/{e['slug']}.{f}"


# ── Termini ──────────────────────────────────────────────────────────────

TERMS = {"Caster Level": {"it": "Livello dell'incantatore", "nome": False}, "Dazed": {"it": "Frastornato", "nome": False},
         "Good": {"it": "Buono", "nome": False}, "Fireball": {"it": "Palla di Fuoco", "nome": True},
         "Hide": {"it": "Nascondersi", "nome": True}, "Power Attack": {"it": "Attacco Poderoso", "nome": True}}


class TestTerms:
    def find(self, html):
        return set(mc.TermIndex(TERMS).find(html))

    def test_longest_and_case_insensitive(self):
        assert self.find("<p>Your caster level and power attack</p>") == {"Caster Level", "Power Attack"}

    def test_common_words_are_not_terms(self):
        assert self.find("<p>Good luck. You hide in a good place; a fireball.</p>") == set()
        index = mc.TermIndex({"Will": {"it": "Volontà", "nome": False}})
        assert index.find("<p>The spell will end. Make a Will save.</p>") == {"Will": "Volontà"}
        assert index.find("<p>The spell will end.</p>") == {}

    def test_single_word_names(self):
        assert self.find("<p>See <i>fireball</i>.</p>") == {"Fireball"}
        assert self.find("<p>Make a Hide check.</p>") == {"Hide"}

    def test_no_partial_words(self):
        assert self.find("<p>undazed dazedly</p>") == set()

    @pytest.mark.parametrize("it, text", [
        ("Livello dell'incantatore", "pari al livello dell’incantatore"), ("Frastornato", "le creature frastornate"),
        ("Volontà", "un tiro salvezza sulla volonta"), ("Attacco di Opportunità", "provoca attacchi di opportunità"),
    ])
    def test_italian_match_is_tolerant(self, it, text):
        assert mc.term_regex(it).search(mc.no_accents(text.lower()))

    def test_official_glossary_wins(self):
        rows = [{"Term": "Range", "Term (IT)": "Raggio di azione", "Description": ""}]
        terms = mc.build_terms(rows, [("Range", "Gittata"), ("Magic Thing", "Cosa Magica")])
        assert terms["Range"]["it"] == "Raggio di azione" and terms["Magic Thing"]["it"] == "Cosa Magica"


class TestOfficialGlossary:
    @pytest.fixture(scope="class")
    def rows(self):
        with open(ROOT / "data" / "glossary_official.csv", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    @pytest.mark.parametrize("en, it", [("Range", "Raggio di azione"), ("Caster Level", "Livello dell'incantatore"),
                                        ("Will", "Volontà"), ("Cleave", "Incalzare")])
    def test_srd_terms_win(self, rows, en, it):
        r = next(r for r in rows if r["Term"] == en)
        assert r["Term (IT)"] == it and r["Origine"] == "srd_it" and r["Term (IT) Crowdin"] != it

    def test_game_terms_are_really_in_the_srd(self, rows):
        bad = [r["Term"] for r in rows if r["Origine"] == "srd_it" and int(r["Occorrenze SRD IT"]) == 0
               and not r["Description"].startswith("[Sourcebooks]")]
        assert not bad

    def test_every_crowdin_term_is_kept(self, rows):
        with open(ROOT / "data" / "glossary_crowdin.csv", encoding="utf-8", newline="") as f:
            crowdin = {r["Term"].strip() for r in csv.DictReader(f) if r["Term"].strip() and r["Term (IT)"].strip()}
        assert crowdin <= {r["Term"] for r in rows}


# ── Controlli ────────────────────────────────────────────────────────────

class TestChecks:
    EN = "<p>The <i>target</i> takes 2d6 damage within 30 feet (DC 15).</p>"
    IT = "<p>Il <i>bersaglio</i> subisce 2d6 danni entro [[M1]] (CD 15).</p>"

    def kinds(self, it, en=None, terms=None, finish="stop"):
        en = en or self.EN
        return {p["tipo"] for p in mc.check_field(en, it, mu.protect(en)[1], terms, finish)[1]}

    def test_good_translation(self):
        final, problems = mc.check_field(self.EN, self.IT, mu.protect(self.EN)[1], {"Damage": "Danno"})
        assert problems == []
        assert final == "<p>Il <i>bersaglio</i> subisce 2d6 danni entro 9 metri (CD 15).</p>"

    def test_missing_term(self):
        assert self.kinds(self.IT, terms={"Dazed": "Frastornato"}) == {"termine_mancante"}

    def test_block_tags(self):
        assert "tag_blocco" in self.kinds(self.IT + "<p>In più</p>")

    def test_inline_tags(self):
        assert "tag_in_linea" in self.kinds(self.IT.replace("<i>", "").replace("</i>", ""))

    def test_inline_order_may_change(self):
        en = "<p><b>A</b> <i>b</i></p>"
        assert self.kinds("<p><i>b</i> <b>A</b></p>", en) == set()

    def test_attributes_must_stay(self):
        assert "tag_blocco" in self.kinds("<td>x</td>", '<td colspan="2">x</td>')

    def test_numbers(self):
        assert "numeri_mancanti" in self.kinds(self.IT.replace("2d6", "2d8"))
        assert "numeri_in_piu" in self.kinds(self.IT.replace("CD 15", "CD 15, 99"))

    def test_thousands_separator(self):
        assert mc.numbers("1,500 gp") == mc.numbers("1.500 mo")

    def test_measure_written_by_model(self):
        k = self.kinds(self.IT.replace("[[M1]]", "9 metri"))
        assert {"misura_mancante", "misura_scritta_dal_modello"} <= k

    def test_truncated_and_empty(self):
        assert "troncata" in self.kinds(self.IT, finish="length")
        assert "vuota" in self.kinds("<p></p>")

    def test_untranslated(self):
        assert "inglese_residuo" in self.kinds(EN_TEXT, EN_TEXT)

    def test_second_person(self):
        en = "<p>You must choose the creature that the spell will touch before casting.</p>"
        assert "seconda_persona" in self.kinds("<p>Devi scegliere la creatura che sarà toccata prima del lancio.</p>", en)

    def test_split_rebuilds_the_text(self):
        html = "<div><table>" + "".join(f"<tr><td>riga {i}</td><td>The value is {i}.</td></tr>" for i in range(400)) + "</table></div>"
        parts = mc.split_html(html, 2000)
        assert "".join(parts) == html and len(parts) > 5 and max(map(len, parts)) <= 2000
        assert all(p.endswith("</tr>") for p in parts[:-1])


# ── Lotto ────────────────────────────────────────────────────────────────

def entry(**fields):
    return {"category": "spells", "slug": "a", "name_en": "Alpha Strike", "source_book": "X", "fields": fields}


class TestBatch:
    EN = "<p>The target is dazed within 30 feet.</p>"
    INDEX = mc.TermIndex(TERMS)

    def test_prompt_has_placeholders_and_terms(self):
        seen = []

        def complete(system, user, n):
            seen.append(user)
            return "<p>Il bersaglio è frastornato entro [[M1]].</p>", 10, "stop"

        r = tb.translate_field(self.EN, complete, self.INDEX)
        assert "[[M1]]" in seen[0] and "30 feet" not in seen[0] and "Dazed = Frastornato" in seen[0]
        assert r["it"] == "<p>Il bersaglio è frastornato entro 9 metri.</p>" and r["problemi"] == []

    def test_structural_failure_is_retried_and_best_kept(self):
        outs = ["<p>senza misura</p>", "<p>Il bersaglio è frastornato entro [[M1]].</p>"]
        r = tb.translate_field(self.EN, lambda *a: (outs.pop(0), 1, "stop"), self.INDEX)
        assert not outs and r["problemi"] == []

    def test_failed_checks_mark_the_entry(self):
        r = tb.translate_field(self.EN, lambda *a: ("<p>Rotto</p>", 1, "stop"), self.INDEX)
        assert tb.record(entry(desc_html=self.EN), {"desc_html": r}, 1)["stato"] == "da_rivedere"

    def test_provenance_fields(self):
        r = tb.translate_field(self.EN, lambda *a: ("<p>Il bersaglio è frastornato entro [[M1]].</p>", 1, "stop"), self.INDEX)
        rec = tb.record(entry(desc_html=self.EN), {"desc_html": r}, 1)
        assert (rec["text_origin"], rec["translated_from"], rec["translation_model"], rec["stato"]) \
            == ("machine_from_en", "en", tb.MODEL, "ok")
        assert len(rec["translation_date"]) == 10

    def test_resume_skips_done_and_redoes_changed_english(self, tmp_path):
        e = entry(desc_html=self.EN)
        calls = []

        def work(en, f):
            calls.append(f)
            return tb.translate_field(en["fields"][f], lambda *a: ("<p>Il bersaglio è frastornato entro [[M1]].</p>", 1, "stop"), self.INDEX)

        run = lambda x: tb.run_pass("t", [x], lambda k: ["desc_html"], work, tmp_path, 2, False)
        run(e), run(e)
        assert calls == ["desc_html"]
        assert (tmp_path / "spells" / "a.json").exists() and not list(tmp_path.rglob("*.tmp"))
        run(entry(desc_html=self.EN + " "))
        assert len(calls) == 2

    def test_error_leaves_no_file(self, tmp_path):
        def work(en, f):
            raise RuntimeError("server spento")
        assert tb.run_pass("t", [entry(desc_html=self.EN)], lambda k: ["desc_html"], work, tmp_path, 1, False) == 1
        assert not list(tmp_path.rglob("*.json"))

    def test_bad_name_is_flagged(self):
        e = {**entry(name="Alpha Strike"), "contesto": ""}
        assert tb.translate_name(e, lambda *a: ('"Colpo Alfa"', 3, "stop"))["it"] == "Colpo Alfa"
        assert tb.translate_name(e, lambda *a: ("", 3, "stop"))["problemi"][0]["tipo"] == "nome_non_valido"


# ── Applicazione: mai sovrascrivere ──────────────────────────────────────

EN_DESC = "<p>The target is dazed within 30 feet.</p>"


def result(slug="a", desc="<p>Il bersaglio è frastornato entro [[M1]].</p>", problems=(), en=EN_DESC):
    return {"slug": slug, "text_origin": "machine_from_en", "translated_from": "en", "translation_model": "m",
            "translation_date": "2026-12-03",
            "campi": {"desc_html": {"it_ph": desc, "it": "", "misure": mu.protect(en)[1], "problemi": list(problems),
                                    "avvisi": [], "token": 1, "hash_sorgente": tb.source_hash(en)}}}


class TestApply:
    BASE = [{"slug": "a", "name": "Alpha Strike", "desc_html": EN_DESC}]

    def run(self, overlay=(), machine=(), results=None, official=(), base=None):
        return mt_apply.apply_category("spells", base or self.BASE, list(overlay), list(machine),
                                       results if results is not None else [result()], official)

    def test_applies_with_provenance(self):
        out, n = self.run()
        assert out == [{"slug": "a", "desc_html": "<p>Il bersaglio è frastornato entro 9 metri.</p>",
                        "text_origin": "machine_from_en", "translated_from": "en", "translation_model": "m",
                        "translation_date": "2026-12-03", "reviewed": False}]
        assert n["applicato"] == 1

    def test_real_italian_wins(self):
        out, n = self.run([{"slug": "a", "desc_html": "<p>Testo ufficiale.</p>"}])
        assert out == [] and n["gia_tradotto"] == 1

    def test_reviewed_entries_are_untouched(self):
        assert self.run([{"slug": "a", "desc_html": EN_DESC, "reviewed": True}])[0] == []
        mine = {"slug": "a", "desc_html": "<p>Rivisto a mano.</p>", "reviewed": True}
        assert self.run(machine=[mine])[0] == [mine]

    def test_official_text_removes_old_machine_text(self):
        old = self.run()[0]
        out, n = self.run([{"slug": "a", "desc_html": "<p>Testo ufficiale.</p>"}], old, [])
        assert out == [] and n["tolto_per_ufficiale"] == 1
        assert self.run(machine=old, results=[], official={"a"})[0] == []

    def test_changed_english_is_not_applied(self):
        out, n = self.run(base=[{"slug": "a", "name": "A", "desc_html": "<p>New text.</p>"}])
        assert out == [] and n["inglese_cambiato"] == 1

    def test_flags_are_kept(self):
        out, n = self.run(results=[result(problems=[{"tipo": "termine_mancante", "dettaglio": "X = Y"}])])
        assert out[0]["review_flags"] == ["desc_html: termine_mancante (X = Y)"] and n["da_rivedere"] == 1

    def test_unusable_text_is_left_out(self):
        assert self.run(results=[result(desc="<p>senza misura</p>")])[0] == []
        assert self.run(results=[result(problems=[{"tipo": "troncata", "dettaglio": ""}])])[0] == []

    def test_inputs_are_not_modified(self):
        overlay = [{"slug": "a", "desc_html": EN_DESC}]
        before = json.dumps([self.BASE, overlay])
        self.run(overlay)
        assert json.dumps([self.BASE, overlay]) == before

    def test_unverified_units_are_flagged_and_follow_the_rule(self, monkeypatch):
        en = "<p>It weighs 5 pounds.</p>"
        base = [{"slug": "a", "name": "A", "desc_html": en}]
        res = [result(desc="<p>Pesa [[M1]].</p>", en=en)]
        # senza regola: unità di partenza e avviso
        monkeypatch.setitem(mu.UNITA, "libbra", {**mu.UNITA["libbra"], "fattore": None})
        out, _ = self.run(base=base, results=res)
        assert out[0]["desc_html"] == "<p>Pesa 5 libbre.</p>"
        assert out[0]["review_flags"] == ["desc_html: unita_da_verificare (libbra)"]
        # quando la regola è verificata basta riapplicare, senza ritradurre
        monkeypatch.setitem(mu.UNITA, "libbra", {**mu.UNITA["libbra"], "fattore": 0.5})
        out, _ = self.run(base=base, results=res)
        assert out[0]["desc_html"] == "<p>Pesa 2,5 kg.</p>" and "review_flags" not in out[0]

    def test_list_fields_stay_lists(self):
        base = [{"slug": "r", "name": "R", "traits": ["Medium size.", "Speed\n  30 feet."]}]
        text = mc.as_text(base[0]["traits"])
        rec = result("r", "Taglia Media.\nVelocità [[M1]].", en=text)
        rec["campi"] = {"traits": rec["campi"]["desc_html"]}
        out, _ = mt_apply.apply_category("races", base, [], [], [rec])
        assert out[0]["traits"] == ["Taglia Media.", "Velocità 9 metri."]
        rec["campi"]["traits"]["it_ph"] = "Tutto su una riga [[M1]]."
        assert mt_apply.apply_category("races", base, [], [], [rec])[0] == []

    def test_main_never_touches_existing_translations(self, tmp_path, monkeypatch):
        real = json.loads((ROOT / "data" / "spells.json").read_text(encoding="utf-8"))
        overlay = json.loads((ROOT / "data" / "i18n" / "it" / "spells.json").read_text(encoding="utf-8"))
        sel, _ = mc.select("spells", real, overlay)
        e = next(x for x in sel if "desc_html" in x["fields"])
        data = tmp_path / "data"
        for rel in ["spells.json", "i18n/it/spells.json", "i18n/crowdin/en/spells.json", "i18n/crowdin/it/spells.json"]:
            (data / rel).parent.mkdir(parents=True, exist_ok=True)
            (data / rel).write_bytes((ROOT / "data" / rel).read_bytes())
        rec = result(e["slug"], "<p>Testo di prova.</p>", en="")
        rec["campi"]["desc_html"]["hash_sorgente"] = tb.source_hash(e["fields"]["desc_html"])
        out = tmp_path / "res" / "spells"
        out.mkdir(parents=True)
        (out / "x.json").write_text(json.dumps(rec), encoding="utf-8")
        digest = lambda: {p: hashlib.md5(p.read_bytes()).hexdigest() for p in data.rglob("*.json")}
        before = digest()
        monkeypatch.setattr(mt_apply, "ROOT", tmp_path)
        monkeypatch.setattr(sys, "argv", ["mt_apply.py", "--results", str(tmp_path / "res")])
        mt_apply.main()
        after = digest()
        assert {p: after[p] for p in before} == before
        new = {p.relative_to(data).as_posix() for p in after if p not in before}
        assert new == {"i18n/it-machine/spells.json", "crowdin-suggestions/it/spells.json"}


class TestCrowdin:
    MACHINE = [{"slug": "a", "name": "Colpo Alfa", "desc_html": "<p>Testo.</p>"}]
    EN = {"a.name": "Alpha Strike", "a.desc_html": EN_DESC}

    def test_format_and_missing_keys(self):
        assert mt_apply.crowdin_flat("spells", self.MACHINE, self.EN, {}) == {"a.name": "Colpo Alfa", "a.desc_html": "<p>Testo.</p>"}
        assert mt_apply.crowdin_flat("spells", self.MACHINE, {"a.name": "Alpha Strike"}, {}) == {"a.name": "Colpo Alfa"}

    def test_existing_translation_gets_no_suggestion(self):
        it = {"a.name": "Colpo Alfa Ufficiale", "a.desc_html": EN_DESC}
        assert mt_apply.crowdin_flat("spells", self.MACHINE, self.EN, it) == {"a.desc_html": "<p>Testo.</p>"}

    def _sync(self, tmp_path, monkeypatch, machine, crowdin, overlay):
        for rel, v in [("i18n/it-machine", machine), ("i18n/crowdin/it", crowdin), ("i18n/it", overlay)]:
            (tmp_path / "data" / rel).mkdir(parents=True)
            (tmp_path / "data" / rel / "spells.json").write_text(json.dumps(v), encoding="utf-8")
        monkeypatch.setattr(crowdin_sync, "ROOT", str(tmp_path))
        crowdin_sync.import_translations("it")
        return json.loads((tmp_path / "data/i18n/it/spells.json").read_text(encoding="utf-8"))

    def test_import_ignores_unreviewed_machine_text(self, tmp_path, monkeypatch):
        out = self._sync(tmp_path, monkeypatch, [{**self.MACHINE[0], "reviewed": False}],
                         {"a.name": "Colpo  Alfa", "a.desc_html": "<p>Testo corretto da una persona.</p>"},
                         [{"slug": "a", "name": "Alpha Strike", "desc_html": EN_DESC}])
        assert out == [{"slug": "a", "name": "Alpha Strike", "desc_html": "<p>Testo corretto da una persona.</p>"}]

    def test_import_accepts_reviewed_machine_text(self, tmp_path, monkeypatch):
        out = self._sync(tmp_path, monkeypatch, [{**self.MACHINE[0], "reviewed": True}], {"a.name": "Colpo Alfa"}, [])
        assert out == [{"slug": "a", "name": "Colpo Alfa"}]

    def test_suggestions_config_is_separate(self):
        main, sugg = (ROOT / "crowdin.yml").read_text(encoding="utf-8"), (ROOT / "crowdin-suggestions.yml").read_text(encoding="utf-8")
        assert "crowdin-suggestions" not in main and "/data/crowdin-suggestions/" in sugg


# ── Overlay automatico, se presente nel repository ───────────────────────

@pytest.mark.parametrize("cat", list(mc.CAMPI))
def test_machine_overlay_never_competes_with_italian(cat):
    p = ROOT / "data" / "i18n" / "it-machine" / f"{cat}.json"
    if not p.exists():
        pytest.skip("overlay automatico non ancora generato")
    load = lambda q: json.loads(q.read_text(encoding="utf-8"))
    bm, om = {}, {}
    for e in load(ROOT / "data" / f"{cat}.json"):
        bm.setdefault(e["slug"], e)
    for e in load(ROOT / "data" / "i18n" / "it" / f"{cat}.json"):
        om.setdefault(e["slug"], e)
    for e in load(p):
        assert e["text_origin"] == "machine_from_en" and e["translated_from"] == "en"
        assert e["translation_model"] and e["translation_date"]
        for f in mc.CAMPI[cat]:
            if f in e:
                en, it = bm[e["slug"]].get(f), om.get(e["slug"], {}).get(f)
                assert mc.needs_translation(en, it) or mc.is_mixed(en, it), f"{cat}/{e['slug']}.{f}"
