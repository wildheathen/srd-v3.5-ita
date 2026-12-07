"""Nomi ufficiali nella traduzione automatica (issue #32, tappa 4).

A. sigle delle capacità corrette dopo la traduzione, senza ritradurre: (Su) -> (Sop), (Ex) -> (Str), (Sp) -> (Mag);
B. pre-sostituzione dei nomi del glossario nel testo inglese prima del modello;
C. ritraduzione dei soli campi con problemi, ripresa dalle uscite esistenti.

I frammenti di testo vengono dagli esempi reali del primo lotto (firre, aerial-servant, adept,
titan-greater-cronus, arcane-hierophant).
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "colab")]

import mt_apply  # noqa: E402
import mt_checks as mc  # noqa: E402
import mt_units as mu  # noqa: E402
import translate_batch as tb  # noqa: E402


def T(it, tipo, nome=True, **kw):
    return {"it": it, "nome": nome, "tipo": tipo, **kw}


TERMS = {
    "Flame Strike": T("Colpo Infuocato", "spell"), "Break Enchantment": T("Spezzare Incantamento", "spell"),
    "Dispel Magic": T("Dissolvi Magie", "spell"), "Dispel Magic, Greater": T("Dissolvi Magie Superiore", "spell"),
    "Dispel Evil": T("Dissolvi il Male", "spell"), "True Seeing": T("Visione del Vero", "spell"),
    "Heal": T("Guarire", "skill", ambiguo=True), "Commune": T("Comunione", "spell"),
    "Harm": T("Ferire", "spell"), "Harm, Mass": T("Ferire di Massa", "spell"),
    "Restoration": T("Ristorare", "spell"), "Restoration, Greater": T("Ristorare Superiore", "spell"),
    "Bull's Strength": T("Forza del Toro", "spell"), "Bull's Strength, Mass": T("Forza del Toro di Massa", "spell"),
    "Magic Circle against Evil": T("Cerchio Magico contro il Male", "spell"),
    "Mount": T("Cavalcatura", "spell"), "Displacement": T("Distorsione", "spell"),
    "Evil": T("Malvagio", "altro", nome=False), "Plant": T("Pianta", "creature_type", nome=False),
    "Construct": T("Costrutto", "creature_type", nome=False), "Stunned": T("Stordito", "condition", nome=False),
    "Hierophant": T("Ierofante", "class"), "Hide": T("Nascondersi", "skill"),
    "Improved Initiative": T("Iniziativa Migliorata", "feat"), "Barkskin": T("Pelle Coriacea", "spell"),
    "Player's Handbook": T("Manuale del Giocatore 3.5", "book", nome=False),
    "Melf's Acid Arrow": T("Freccia Acida di Melf", "spell"), "Summon Monster IX": T("Evoca Mostri IX", "spell"),
    "Su": T("Sop", "altro", nome=False), "Ex": T("Str", "altro", nome=False), "Sp": T("Mag", "altro", nome=False),
}
INDEX = mc.TermIndex(TERMS)


def presub(html):
    return mc.presubstitute(html, INDEX)


def sub_text(html):
    return presub(html)[0]


# ── A. Sigle delle capacità ─────────────────────────────────────────────

class TestAbbreviations:
    @pytest.mark.parametrize("en, it", [
        ("<b>Soffio di Vento (Su): </b>Linea", "<b>Soffio di Vento (Sop): </b>Linea"),
        ("Forma Alternata (Su)</strong>", "Forma Alternata (Sop)</strong>"),
        ("Fiuto (Ex) e Paura (Sp)", "Fiuto (Str) e Paura (Mag)"),
        ("Ali (Ex o Su)", "Ali (Str o Sop)"), ("Ali (Ex or Su)", "Ali (Str o Sop)"), ("(Su, Sp)", "(Sop, Mag)"),
        ("(Ex/Su)", "(Str/Sop)"),
    ])
    def test_english_abbreviations_become_italian(self, en, it):
        assert mc.fix_abbreviations(en) == it

    @pytest.mark.parametrize("text", [
        "(Sop) (Str) (Mag)", "Su richiesta (su un bersaglio)", "(Exp)", "(Spada)", '<a title="(Su)">x</a>',
        "Sp e Su senza parentesi",
    ])
    def test_nothing_else_changes(self, text):
        assert mc.fix_abbreviations(text) == text

    def test_idempotent(self):
        once = mc.fix_abbreviations("Sguardo (Su) e (Ex o Sp)")
        assert mc.fix_abbreviations(once) == once

    def test_apply_fixes_without_retranslating(self):
        en = "<p><b>Gaze (Su)</b>: The firre can blind within 30 feet.</p>"
        it_ph = "<p><b>Sguardo (Su)</b>: Il firre può accecare entro [[M1]].</p>"
        field = {"it_ph": it_ph, "it": "", "misure": mu.protect(en)[1], "token": 1, "avvisi": [],
                 "hash_sorgente": tb.source_hash(en), "problemi": [{"tipo": "termine_mancante", "dettaglio": "Su = Sop"}]}
        rec = {"slug": "firre", "text_origin": "machine_from_en", "translated_from": "en", "translation_model": "m",
               "translation_date": "2026-12-03", "campi": {"desc_html": field}}
        out, n = mt_apply.apply_category("monsters", [{"slug": "firre", "name": "Firre", "desc_html": en}], [], [], [rec])
        assert out[0]["desc_html"] == "<p><b>Sguardo (Sop)</b>: Il firre può accecare entro 9 metri.</p>"
        assert "review_flags" not in out[0] and n["da_rivedere"] == 0
        # con l'indice dei termini il risultato è lo stesso
        out2, _ = mt_apply.apply_category("monsters", [{"slug": "firre", "name": "Firre", "desc_html": en}], [], [],
                                          [rec], index=INDEX)
        assert out2 == out

    def test_translate_field_fixes_model_output(self):
        r = tb.translate_field("<p>Gaze (Su): blinds.</p>", lambda *a: ("<p>Sguardo (Su): acceca.</p>", 1, "stop"), INDEX)
        assert r["it"] == "<p>Sguardo (Sop): acceca.</p>" and r["problemi"] == []


# ── B. Pre-sostituzione ─────────────────────────────────────────────────

class TestPresubstitute:
    def test_spell_list_after_level(self):
        # firre: elenco senza corsivo; heal è ambiguo (abilità Guarire / incantesimo Guarigione) e resta
        en = "<p>4th—tongues; 5th—break enchantment, dispel evil, flame strike; 6th—greater dispel magic, heal.</p>"
        assert sub_text(en) == ("<p>4th—tongues; 5th—spezzare incantamento, dissolvi il male, colpo infuocato; "
                                "6th—dissolvi magie superiore, heal.</p>")
        assert {s["regola"] for s in presub(en)[1]} == {"elenco"}

    def test_italic_list_and_single_italic(self):
        # adept: tutto l'elenco in un corsivo; titano: un corsivo per nome, con il trattino reso "Â"
        en = "<p>5th Level: <i>baleful polymorph, break enchantment, commune, heal, raise dead, true seeing.</i></p>"
        assert sub_text(en) == ("<p>5th Level: <i>baleful polymorph, spezzare incantamento, comunione, heal, "
                                "raise dead, visione del vero.</i></p>")
        en = "5th Â <i>dispel evil</i>, <i>flame strike</i>*, <i>greater restoration</i>"
        assert sub_text(en) == "5th Â <i>dissolvi il male</i>, <i>colpo infuocato</i>*, <i>ristorare superiore</i>"

    def test_longest_name_wins(self):
        assert sub_text("<i>greater dispel magic</i>") == "<i>dissolvi magie superiore</i>"
        assert sub_text("<i>dispel magic</i>") == "<i>dissolvi magie</i>"

    def test_inverted_glossary_form_is_not_matched_across_a_list(self):
        en = "<i>harm</i>, <i>mass bull's strength</i>"
        assert sub_text(en) == "<i>ferire</i>, <i>forza del toro di massa</i>"
        assert set(INDEX.find(en)) == {"Harm", "Mass Bull's Strength"}

    def test_title_case_names(self):
        assert sub_text("<p><strong>Magic Circle against Evil (Su)</strong>: A magic circle</p>") \
            == "<p><strong>Cerchio Magico contro il Male (Sop)</strong>: A magic circle</p>"
        assert sub_text("<p>It has Improved Initiative and a +4 bonus on Hide checks.</p>") \
            == "<p>It has Iniziativa Migliorata and a +4 bonus on Nascondersi checks.</p>"
        assert sub_text("<p>Large Construct</p>") == "<p>Large Costrutto</p>"
        assert sub_text("<p>An Arcane Hierophant can</p>") == "<p>An Arcane Ierofante can</p>"

    def test_followed_by_spell(self):
        assert sub_text("<p>A true seeing spell reveals both forms.</p>") == "<p>A visione del vero spell reveals both forms.</p>"

    @pytest.mark.parametrize("en", [
        "<p>Cronus dwells in Mount Othrys on the first layer.</p>",          # nome proprio
        "<p>Cronus has access to the following domains: Air, Chaos, Evil, and Plant.</p>",  # domini
        "<p>The dragon can cause fear and true seeing is hard.</p>",          # minuscolo in una frase
        "<p>Constructs are immune; barkskins.</p>",                           # plurali
        "<p>The target is stunned.</p>",                                      # condizioni: si accordano in italiano
        "<p>Undulating Displacement (Ex): the morena</p>",                    # nome di una capacità
        "<p>Two stand in for Miska the Mount-Spider and a Hide-Like.</p>",     # parole composte col trattino
        "<p>Mount. The creature</p>",                                         # inizio di frase
        "<p>see the Player's Handbook</p>",                                   # l'italiano aggiunge un numero
        "<p>You can hide in the shadows.</p>",                                # parola comune
        '<p><a title="Flame Strike">x</a> [[M1]]</p>',                        # attributi e segnaposto
    ])
    def test_no_false_positives(self, en):
        out = sub_text(en)
        assert out == mc.fix_abbreviations(en)

    def test_lowercase_follows_the_source(self):
        assert sub_text("<i>melf's acid arrow</i>, <i>summon monster IX</i>") \
            == "<i>freccia acida di Melf</i>, <i>evoca mostri IX</i>"
        assert sub_text("<i>Flame Strike</i>") == "<i>Colpo Infuocato</i>"

    def test_apostrophe_variants(self):
        for ap in ["'", "’", "&#39;", "&#8217;", "Â"]:
            assert sub_text(f"<i>bull{ap}s strength</i>") == "<i>forza del toro</i>"

    def test_old_terms_without_type_still_work(self):
        # mt_terms.json del primo lotto: senza "tipo"; valgono solo i nomi di più parole in corsivo o maiuscole
        old = mc.TermIndex({"Flame Strike": {"it": "Colpo Infuocato", "nome": True},
                            "Heal": {"it": "Guarire", "nome": True}})
        assert old.presubstitute("<i>flame strike</i>, <i>heal</i>; 5th—flame strike")[0] \
            == "<i>colpo infuocato</i>, <i>heal</i>; 5th—flame strike"

    def test_find_skips_proper_nouns_and_keeps_saves(self):
        assert "Mount" not in INDEX.find("<p>He dwells in Mount Othrys.</p>")
        will = mc.TermIndex({"Will": {"it": "Volontà", "nome": False}})
        assert will.find("<p>Make a Will Save.</p>") == {"Will": "Volontà"}


class TestPresubInTranslation:
    EN = "<p>5th—break enchantment, flame strike. A true seeing spell works within 30 feet.</p>"

    def test_model_sees_italian_names_and_checks_use_the_english(self):
        seen = []

        def complete(system, user, n):
            seen.append((system, user))
            return ("<p>5°—spezzare incantamento, colpo infuocato. Un incantesimo visione del vero funziona entro "
                    "[[M1]].</p>", 10, "stop")

        r = tb.translate_field(self.EN, complete, INDEX)
        system, user = seen[0]
        assert "5th—spezzare incantamento, colpo infuocato" in user and "visione del vero spell" in user
        assert "già scritti in italiano" in system and "(Sop)" in system
        assert r["problemi"] == [] and r["prompt_version"] == tb.PROMPT_VERSION
        assert "Flame Strike = colpo infuocato" in r["sostituiti"]

    def test_dropped_name_is_still_flagged(self):
        r = tb.translate_field(self.EN, lambda *a: (
            "<p>5°—spezzare incantesimo, colpo di fiamma. Un incantesimo visione del vero funziona entro [[M1]].</p>",
            1, "stop"), INDEX)
        assert {p["dettaglio"] for p in r["problemi"] if p["tipo"] == "termine_mancante"} \
            == {"Flame Strike = Colpo Infuocato", "Break Enchantment = Spezzare Incantamento"}

    def test_presub_can_be_disabled(self):
        seen = []
        tb.translate_field(self.EN, lambda s, u, n: (seen.append(u), ("<p>x [[M1]]</p>", 1, "stop"))[1], INDEX,
                           presub=False)
        assert "flame strike" in seen[0]

    def test_number_from_glossary_name_is_not_extra(self):
        en = "<p>See page 36 of the Player's Handbook.</p>"
        terms = INDEX.find(en)
        _, probs = mc.check_field(en, "<p>Vedi pagina 36 del Manuale del Giocatore 3.5.</p>", [], terms)
        assert probs == []
        _, probs = mc.check_field(en, "<p>Vedi pagina 36 del Manuale del Giocatore 3.5, 7.</p>", [], terms)
        assert [p["dettaglio"] for p in probs if p["tipo"] == "numeri_in_piu"] == ["7"]


class TestTermTypes:
    ROWS = [{"Term": "Heal", "Term (IT)": "Guarire", "Description": "[Skills] Skill"},
            {"Term": "Cleave", "Term (IT)": "Incalzare", "Description": "[Feats] Feat"},
            {"Term": "Construct", "Term (IT)": "Costrutto", "Description": "[Monsters] Creature type"}]

    def test_type_and_ambiguity(self):
        terms = mc.build_terms(self.ROWS, [("Heal", "Guarigione", "spell"), ("Cleave", "Fendente", "feat"),
                                           ("Fireball", "Palla di Fuoco", "spell")])
        assert terms["Heal"] == {"it": "Guarire", "nome": True, "tipo": "skill", "ambiguo": True}
        # stessa cosa, traduzione della comunità diversa: vince il glossario ufficiale, nessuna ambiguità
        assert terms["Cleave"] == {"it": "Incalzare", "nome": True, "tipo": "feat"}
        assert terms["Construct"]["tipo"] == "creature_type" and terms["Fireball"]["tipo"] == "spell"

    def test_real_glossary_has_only_real_ambiguities(self):
        import mt_prepare
        terms = mt_prepare.load_terms()
        amb = {k for k, v in terms.items() if v.get("ambiguo")}
        assert "Heal" in amb and "Cleave" not in amb and len(amb) < 10
        assert terms["Flame Strike"]["tipo"] == "spell" and terms["Su"]["it"] == "Sop"


# ── C. Ritraduzione dei soli campi con problemi ─────────────────────────

EN_OK = "<p>The target is dazed within 30 feet.</p>"
EN_BAD = "<p>5th—flame strike within 30 feet.</p>"


def entry(slug, **fields):
    return {"category": "monsters", "slug": slug, "name_en": slug, "source_book": "X", "fields": fields}


def v1_file(path, slug, en, it_ph, problems, stato):
    """File di uscita come quelli del primo lotto: prompt_version 1 solo nella voce, nessun campo nuovo."""
    rec = {"category": "monsters", "slug": slug, "name_en": slug, "source_book": "X", "stato": stato,
           "text_origin": "machine_from_en", "translated_from": "en", "translation_model": tb.MODEL,
           "translation_date": "2026-12-03", "prompt_version": 1, "secondi": 3.0,
           "campi": {"desc_html": {"it_ph": it_ph, "it": mu.restore(it_ph, mu.protect(en)[1])[0],
                                   "misure": mu.protect(en)[1], "problemi": problems, "hash_sorgente": tb.source_hash(en),
                                   "avvisi": [], "token": 5}}}
    p = path / "monsters" / f"{slug}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return p


class TestRetry:
    GOOD = "<p>5°—colpo infuocato entro [[M1]].</p>"

    def setup_files(self, tmp_path):
        v1_file(tmp_path, "ok", EN_OK, "<p>Il bersaglio è frastornato entro [[M1]].</p>", [], "ok")
        v1_file(tmp_path, "bad", EN_BAD, "<p>5°—colpo di fiamma entro [[M1]].</p>",
                [{"tipo": "termine_mancante", "dettaglio": "Flame Strike = Colpo Infuocato"}], "da_rivedere")
        v1_file(tmp_path, "sigla", "<p>Gaze (Su): blinds.</p>", "<p>Sguardo (Su): acceca.</p>",
                [{"tipo": "termine_mancante", "dettaglio": "Su = Sop"}], "da_rivedere")
        v1_file(tmp_path, "tag", EN_OK, "<p>Il bersaglio è frastornato entro [[M1]].</p><p></p>",
                [{"tipo": "tag_blocco", "dettaglio": "2 tag attesi, 4 trovati"}], "da_rivedere")
        return [entry("ok", desc_html=EN_OK), entry("bad", desc_html=EN_BAD),
                entry("sigla", desc_html="<p>Gaze (Su): blinds.</p>"), entry("tag", desc_html=EN_OK)]

    def run(self, tmp_path, entries, retry, outs=None):
        calls = []

        def work(e, f):
            calls.append(e["slug"])
            out = (outs or {}).get(e["slug"], self.GOOD)
            return tb.translate_field(e["fields"][f], lambda *a: (out, 1, "stop"), INDEX)

        tb.run_pass("t", entries, lambda e: ["desc_html"], work, tmp_path, 2, retry, INDEX)
        return sorted(calls)

    def load(self, tmp_path, slug):
        return json.loads((tmp_path / "monsters" / f"{slug}.json").read_text(encoding="utf-8"))

    def test_without_retry_nothing_is_redone(self, tmp_path):
        assert self.run(tmp_path, self.setup_files(tmp_path), False) == []

    def test_only_the_chosen_problem_is_retried(self, tmp_path):
        entries = self.setup_files(tmp_path)
        ok_before = (tmp_path / "monsters" / "ok.json").read_bytes()
        assert self.run(tmp_path, entries, {"termine_mancante"}) == ["bad"]
        rec = self.load(tmp_path, "bad")
        assert rec["stato"] == "ok" and rec["campi"]["desc_html"]["prompt_version"] == tb.PROMPT_VERSION
        assert (tmp_path / "monsters" / "ok.json").read_bytes() == ok_before   # voce ok: file identico
        # la sigla si corregge senza ritradurre: mt_apply lo fa
        assert self.load(tmp_path, "sigla")["campi"]["desc_html"].get("prompt_version") is None

    def test_all_problems(self, tmp_path):
        assert self.run(tmp_path, self.setup_files(tmp_path), True,
                        {"tag": "<p>Il bersaglio è frastornato entro [[M1]].</p>"}) == ["bad", "tag"]

    def test_resume_does_not_redo_fields_already_retried(self, tmp_path):
        entries = self.setup_files(tmp_path)
        bad = {"bad": "<p>5°—colpo di fiamma entro [[M1]].</p>"}   # il nuovo tentativo sbaglia ancora
        assert self.run(tmp_path, entries, True, bad) == ["bad", "tag"]
        assert self.run(tmp_path, entries, True, bad) == []

    def test_worse_retry_keeps_the_old_text(self, tmp_path):
        entries = self.setup_files(tmp_path)
        before = self.load(tmp_path, "bad")["campi"]["desc_html"]
        self.run(tmp_path, entries, {"termine_mancante"}, {"bad": "<p>rotto</p>"})
        after = self.load(tmp_path, "bad")["campi"]["desc_html"]
        assert after["it_ph"] == before["it_ph"] and after["prompt_version"] == 1 and after["ultimo_tentativo"] == tb.PROMPT_VERSION
        assert self.run(tmp_path, entries, {"termine_mancante"}) == []

    def test_old_fields_keep_their_prompt_version(self, tmp_path):
        en_tr = "<p>Ranged touch.</p>"
        p = v1_file(tmp_path, "bad", EN_BAD, "<p>5°—colpo di fiamma entro [[M1]].</p>",
                    [{"tipo": "termine_mancante", "dettaglio": "Flame Strike = Colpo Infuocato"}], "da_rivedere")
        rec = json.loads(p.read_text(encoding="utf-8"))
        rec["campi"]["special"] = {**rec["campi"]["desc_html"], "it_ph": "<p>Tocco a distanza.</p>", "misure": [],
                                   "problemi": [], "hash_sorgente": tb.source_hash(en_tr)}
        p.write_text(json.dumps(rec), encoding="utf-8")
        e = entry("bad", desc_html=EN_BAD, special=en_tr)
        tb.run_pass("t", [e], lambda x: ["desc_html", "special"],
                    lambda x, f: tb.translate_field(x["fields"][f], lambda *a: (self.GOOD, 1, "stop"), INDEX),
                    tmp_path, 1, True, INDEX)
        rec = self.load(tmp_path, "bad")
        assert rec["prompt_version"] == tb.PROMPT_VERSION and rec["campi"]["special"]["prompt_version"] == 1
        assert rec["campi"]["desc_html"]["prompt_version"] == tb.PROMPT_VERSION

    def test_ok_field_with_a_new_problem_today_is_not_retried(self, tmp_path):
        # il campo era ok con i controlli del primo lotto; oggi il controllo trova un termine: non si ritraduce
        v1_file(tmp_path, "ok", EN_BAD, "<p>5°—colpo di fiamma entro [[M1]].</p>", [], "ok")
        assert self.run(tmp_path, [entry("ok", desc_html=EN_BAD)], True) == []

    @pytest.mark.parametrize("text, want", [("", False), ("tutti", True),
                                            ("termine_mancante, tag_blocco", {"termine_mancante", "tag_blocco"})])
    def test_parse_retry(self, text, want):
        assert tb.parse_retry(text) == want


class TestRealExamples:
    """Gli esempi reali, se ci sono (non stanno nel repository): solo lettura."""
    DIR = pathlib.Path.home() / "AppData" / "Local" / "Temp" / "mt-esempi"

    @pytest.mark.skipif(not (DIR / "monsters" / "aerial-servant.json").exists(), reason="esempi non presenti")
    def test_aerial_servant_su_is_fixed(self):
        rec = json.loads((self.DIR / "monsters" / "aerial-servant.json").read_text(encoding="utf-8"))
        d = rec["campi"]["desc_html"]
        assert "(Su)" in d["it"]
        kinds = {p["dettaglio"] for p in mc.residual_problems(d) if p["tipo"] == "termine_mancante"}
        assert "Su = Sop" not in kinds and "Discern Location = Rivela Locazioni" in kinds
        assert "(Su)" not in mc.fix_abbreviations(d["it_ph"])


class TestFixTermini:
    """«Saving throw» deve diventare «tiro salvezza»: il modello scrive anche «tiro salve» e «salvataggio»."""

    @pytest.mark.parametrize("en,it", [
        ("un tiro salve sui Riflessi", "un tiro salvezza sui Riflessi"),
        ("due tiri salve", "due tiri salvezza"),
        ("Tiro Salve: Volontà", "Tiro Salvezza: Volontà"),
        ("La CD del salvataggio è 15", "La CD del tiro salvezza è 15"),
        ("Le CD di salvataggio", "Le CD del tiro salvezza"),
        ("un tiro salvataggio di Tempra", "un tiro salvezza di Tempra"),
        ("tiri di salvataggio", "tiri salvezza"),
    ])
    def test_corregge(self, en, it):
        assert mc.fix_terms(en) == it

    def test_non_tocca_il_resto(self):
        for t in ("un tiro salvezza", "<p title=\"tiro salve\">x</p>", "la nave di salvataggio", "salve a tutti"):
            assert mc.fix_terms(t) == t

    def test_idempotente(self):
        once = mc.fix_terms("tiro salve e CD del salvataggio")
        assert mc.fix_terms(once) == once


class TestControlliNuovi:
    """Errori visti nel lotto di dicembre e prima non segnalati."""

    def _tipi(self, it, en="<p>You choose an energy form and make a saving throw against the effect of the spell now.</p>"):
        _, probs = mc.check_field(en, it, [], {}, "stop")
        return {p["tipo"] for p in probs}

    def test_imperativo_seconda_persona(self):
        assert "seconda_persona" in self._tipi(
            "<p>Beneficio: Scegli una forma di energia. Il personaggio ottiene resistenza 5 contro quel tipo.</p>")

    def test_terza_persona_non_segnalata(self):
        assert "seconda_persona" not in self._tipi(
            "<p>Il personaggio sceglie una forma di energia e ottiene resistenza 5 contro quel tipo di energia.</p>")

    @pytest.mark.parametrize("it", [
        "<p>Un salvataggio sulla Tempra superato nega la paralisi del bersaglio per tutta la durata.</p>",
        "<p>Il bersaglio deve superare un salvataggio di Volontà oppure resta confuso per un round intero.</p>",
        "<p>Il personaggio ottiene un bonus di +2 alle prove di salvataggio contro veleni e malattie.</p>",
    ])
    def test_salvataggio_segnalato(self, it):
        assert "termine_errato" in self._tipi(it)

    def test_tiro_salvezza_non_segnalato(self):
        assert "termine_errato" not in self._tipi(
            "<p>Un tiro salvezza sulla Tempra superato nega la paralisi del bersaglio per tutta la durata.</p>")

    def test_prompt_nomina_tiro_salvezza_e_perfetto(self):
        import translate_batch as tb
        assert "tiro salvezza" in tb.SYSTEM and "perfett" in tb.SYSTEM and tb.PROMPT_VERSION >= 3 and "attacco di opportunità" in tb.SYSTEM


class TestRicontrolla:
    """--ricontrolla: anche i campi senza problemi registrati si rivalutano con i controlli di oggi."""

    def _args(self):
        en = "<p>Benefit: Choose an energy form. You gain resistance 5 against that type of energy damage.</p>"
        d = {"it_ph": "<p>Beneficio: Scegli una forma di energia. Il personaggio ottiene resistenza 5 contro quel tipo.</p>",
             "misure": [], "problemi": [], "hash_sorgente": tb.source_hash(en)}
        entry = {"fields": {"desc_html": en}}
        rec = {"prompt_version": 1, "campi": {"desc_html": d}}
        return entry, "desc_html", rec, d, {"seconda_persona"}, mc.TermIndex({})

    def test_senza_ricontrolla_il_campo_ok_resta(self):
        old = tb.RICONTROLLA
        try:
            tb.RICONTROLLA = False
            assert tb.needs_retry(*self._args()) is False
        finally:
            tb.RICONTROLLA = old

    def test_con_ricontrolla_il_campo_ok_con_errori_di_oggi_si_ritraduce(self):
        old = tb.RICONTROLLA
        try:
            tb.RICONTROLLA = True
            assert tb.needs_retry(*self._args()) is True
        finally:
            tb.RICONTROLLA = old


class TestControlliTerminiComuni:
    """Espressioni di regole cercate senza badare alle maiuscole e parole inglesi rimaste (2026-12-07)."""

    def _tipi(self, en, it):
        _, probs = mc.check_field(en, it, [], {}, "stop")
        return {p["tipo"]: p["dettaglio"] for p in probs}

    @pytest.mark.parametrize("en,it", [
        ("<p>This spell is cast upon a masterwork arrow or bolt, turning its head into blue ice.</p>",
         "<p>Questo incantesimo viene lanciato su una freccia o un dardo di superbia, trasformandone la punta in ghiaccio.</p>"),
        ("<p>A successful Fortitude save reduces the damage dealt by the acid by half each round.</p>",
         "<p>Un successfulo salvataggio della Tempra riduce il Danno inflitto dall'acido della metà ogni round.</p>"),
    ])
    def test_termine_comune_segnalato(self, en, it):
        assert "termine_comune" in self._tipi(en, it)

    def test_termine_comune_giusto_non_segnalato(self):
        en = "<p>A successful Fortitude save halves the damage, and a masterwork arrow gains nothing more.</p>"
        it = "<p>Un tiro salvezza sulla Tempra superato dimezza il danno, e una freccia perfetta non ottiene altro.</p>"
        assert "termine_comune" not in self._tipi(en, it)

    def test_inglese_isolato(self):
        en = "<p>Your foe falls, snoring softly even as she hits the ground in the cave.</p>"
        it = "<p>Il bersaglio cade, roncando softly anche mentre colpisce il terreno della caverna.</p>"
        assert self._tipi(en, it).get("inglese_isolato") == "softly"

    def test_titoli_e_corsivi_non_segnalati(self):
        en = "<p>See the Lords of Madness supplement, which describes them, for full details.</p>"
        it = "<p>Vedi il supplemento Lords of Madness, che li descrive, e <i>Ghastly Tales</i> per i dettagli.</p>"
        assert "inglese_isolato" not in self._tipi(en, it)
