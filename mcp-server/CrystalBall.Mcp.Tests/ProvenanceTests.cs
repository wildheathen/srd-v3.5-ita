using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punti 1, 2, 3 e 10: lingua vera del testo, libro e pagina coerenti, pagina italiana solo se esplicita.</summary>
public class ProvenanceTests
{
    private const string Sources = """
        {"SRD":{"name_en":"System Reference Document v3.5","name_it":"System Reference Document v3.5"},
         "PH":{"name_en":"Player's Handbook","name_it":"Manuale del Giocatore 3.5"},
         "CAd":{"name_en":"Complete Adventurer","name_it":"Perfetto Avventuriero"},
         "SC":{"name_en":"Sunless Citadel","name_it":"La Cittadella senza Sole"},
         "SpC":{"name_en":"Spell Compendium","name_it":"Compendio degli Incantesimi"}}
        """;

    private const string EnText = "<p>The creature is a revolting fish and it attacks with the tentacles of the body.</p><h3>Combat</h3><p>The aboleth can enslave one of the creatures within range.</p>";
    private const string ItText = "<p>La creatura è un pesce ripugnante e attacca con i tentacoli del suo corpo.</p><h3>Combattimento</h3><p>Il mostro può schiavizzare una delle creature che sono nel raggio.</p>";
    private const string TitlesOnly = "<p>The creature is a revolting fish and it attacks with the tentacles of the body.</p><h3>Combattimento</h3><p>The aboleth can enslave one of the creatures within range.</p>";
    private const string Mixed = "<p>La creatura è un pesce ripugnante e attacca con i tentacoli del suo corpo, che sono nella parte alta.</p><p>Il mostro non può essere visto dalla riva del lago.</p><p>The aboleth can enslave one of the creatures within range.</p>";

    private static string Read(string cat, string en, string? it, string lingua = "it", string? machine = null)
    {
        using var d = new TempData().Write("sources.json", Sources).Write(cat + ".json", "[" + en + "]");
        if (it is not null) d.Write($"i18n/it/{cat}.json", "[" + it + "]");
        if (machine is not null) d.Write($"i18n/it-machine/{cat}.json", "[" + machine + "]");
        var s = d.Store();
        return DndTools.LeggiVoce(s, cat, s.ByCategory[cat][0].Slug, lingua);
    }

    private static string En(string extra = "", string text = EnText) => $$"""{"slug":"v","name":"Aboleth","desc_html":"{{text}}"{{extra}}}""";
    private static string It(string text, string extra = "") => $$"""{"slug":"v","name":"Aboleth It","desc_html":"{{text}}"{{extra}}}""";

    // ---------- punto 1: lingua ----------

    [Fact]
    public void Solo_titoli_tradotti_il_testo_e_inglese_parzialmente_tradotto()
    {
        var r = Read("monsters", En(""","source":"SRD" """), It(TitlesOnly, ""","translation_source":"manual","reviewed":false"""));
        Assert.Contains("Lingua: en", r);
        Assert.Contains("parzialmente tradotto", r);
        Assert.DoesNotContain("manuale italiano", r);
        Assert.Contains("Combattimento", r);
    }

    [Fact]
    public void Testo_italiano_con_un_blocco_inglese_e_parzialmente_tradotto()
    {
        var r = Read("monsters", En(), It(Mixed));
        Assert.Contains("Lingua: it", r);
        Assert.Contains("parzialmente tradotto", r);
    }

    [Fact]
    public void Testo_tutto_italiano_e_tradotto()
    {
        var r = Read("monsters", En(), It(ItText));
        Assert.Contains("Lingua: it", r);
        Assert.DoesNotContain("parzialmente", r);
    }

    [Fact]
    public void Language_en_dichiarato_prevale()
    {
        var r = Read("monsters", En(), It(TitlesOnly, ""","language":"en" """));
        Assert.Contains("Lingua: en", r);
    }

    [Fact]
    public void Language_it_dichiarato_su_testo_inglese_non_basta()
    {
        var r = Read("monsters", En(), It(TitlesOnly, ""","language":"it","text_origin":"official_it" """));
        Assert.Contains("Lingua: en", r);
        Assert.DoesNotContain("ufficiale italiano", r);
    }

    [Fact]
    public void Manual_non_significa_manuale_italiano()
    {
        var r = Read("monsters", En(), It(ItText, ""","translation_source":"manual" """));
        Assert.DoesNotContain("manuale italiano", r);
        Assert.Contains("non verificata", r);
    }

    [Theory]
    [InlineData("official_it", "testo ufficiale italiano")]
    [InlineData("community", "comunità")]
    [InlineData("unknown", "non verificata")]
    public void Text_origin_prevale_su_translation_source(string origin, string expected)
    {
        var r = Read("monsters", En(), It(ItText, $$""","language":"it","text_origin":"{{origin}}","translation_source":"ocr" """));
        Assert.Contains(expected, r);
    }

    [Fact]
    public void Stato_traduzioni_distingue_tradotte_parziali_e_automatiche()
    {
        using var d = new TempData()
            .Write("monsters.json", $$"""[{"slug":"a","name":"A","desc_html":"{{EnText}}"},{"slug":"b","name":"B","desc_html":"{{EnText}}"},{"slug":"c","name":"C","desc_html":"{{EnText}}"},{"slug":"d","name":"D","desc_html":"{{EnText}}"}]""")
            .Write("i18n/it/monsters.json", $$"""[{"slug":"a","desc_html":"{{ItText}}"},{"slug":"b","desc_html":"{{TitlesOnly}}"}]""")
            .Write("i18n/it-machine/monsters.json", $$"""[{"slug":"c","desc_html":"{{ItText}}"}]""");
        var r = DndTools.StatoTraduzioni(d.Store(), "monsters");
        Assert.Contains("1/4 tradotte (25%)", r);
        Assert.Contains("1 parzialmente tradotta", r);
        Assert.Contains("1 con TRADUZIONE AUTOMATICA", r);
        Assert.Contains("1 solo in inglese", r);
    }

    [Theory]
    [InlineData("Il personaggio ottiene un bonus di +2 a tutte le prove di Saltare.", "it")]
    [InlineData("You get a +2 bonus on all Jump checks and Tumble checks.", "en")]
    [InlineData("Come per dardo incantato, ma una creatura per livello.", "it")]
    [InlineData("As fireball, but per level of the caster.", "en")]
    [InlineData("12 / +3", null)]
    public void Riconoscimento_della_lingua(string text, string? expected) => Assert.Equal(expected, LanguageDetector.Detect(text));

    // ---------- traduzione automatica ----------

    private const string MachineFields = ""","language":"it","text_origin":"machine_from_en","translated_from":"en","translation_model":"gemma","translation_date":"2026-12-02" """;

    [Fact]
    public void Overlay_automatico_etichettato_in_modo_evidente_e_senza_pagina_italiana()
    {
        var r = Read("spells", En(""","source_book":"Player's Handbook v.3.5","source_page":"231" """), It(TitlesOnly, ""","book_id_it":"PH","page_printed_it":266"""),
            machine: It(ItText, MachineFields));
        Assert.StartsWith("*** TRADUZIONE AUTOMATICA", r);
        Assert.Contains("gemma", r);
        Assert.Contains("2026-12-02", r);
        Assert.Contains("pesce ripugnante", r);
        Assert.DoesNotContain("266", r);
        Assert.Contains("p. 231", r);
    }

    [Fact]
    public void Overlay_automatico_senza_text_origin_resta_automatico() =>
        Assert.StartsWith("*** TRADUZIONE AUTOMATICA", Read("spells", En(), null, machine: It(ItText)));

    [Fact]
    public void Automatico_nell_overlay_normale_senza_pagina_italiana()
    {
        var r = Read("spells", En(), It(ItText, MachineFields + ""","reference":"pag. 12","book_id_it":"PH","page_printed_it":13"""));
        Assert.StartsWith("*** TRADUZIONE AUTOMATICA", r);
        Assert.DoesNotContain("pag. 12", r);
        Assert.DoesNotContain("pag. 13", r);
    }

    [Fact]
    public void Il_testo_italiano_vero_prevale_su_quello_automatico()
    {
        var r = Read("spells", En(), It(ItText, ""","language":"it","text_origin":"official_it" """), machine: It("<p>Il testo automatico della macchina non è questo.</p>", MachineFields));
        Assert.DoesNotContain("TRADUZIONE AUTOMATICA", r);
        Assert.Contains("pesce ripugnante", r);
    }

    [Fact]
    public void Automatico_rimasto_in_inglese_non_viene_usato()
    {
        var r = Read("spells", En(), null, machine: It(TitlesOnly, MachineFields));
        Assert.Contains("Lingua: en | Stato: testo inglese", r);
        Assert.False(r.StartsWith("***"));
        Assert.Contains("nome da TRADUZIONE AUTOMATICA", r); // il nome viene comunque da lì, e si dice
    }

    [Fact]
    public void Nome_automatico_dichiarato_e_cercabile()
    {
        using var d = new TempData().Write("spells.json", "[" + En() + "]").Write("i18n/it-machine/spells.json", "[" + It(ItText, MachineFields) + "]");
        var s = d.Store();
        var r = DndTools.Cerca(s, new LexicalIndex(s), "Aboleth It");
        Assert.Contains("Aboleth It (nome da TRADUZIONE AUTOMATICA)", r);
        Assert.Contains("nome da TRADUZIONE AUTOMATICA", DndTools.LeggiVoce(s, "spells", "v"));
    }

    // ---------- punto 2: libro e pagina dallo stesso gruppo ----------

    private const string Acrobatic = """{"slug":"acrobatic","name":"Acrobatic","desc_html":"<p>You get a bonus on the checks.</p>","source":"SRD","source_book":"Song and Silence","source_page":"38","reference":"p. 38","edition":"3.0, 3.5","source_site":"dndtools.net"}""";
    private const string AcrobaticIt = """{"slug":"acrobatic","name":"Acrobatico","source_book":"Perfetto Avventuriero","reference":"pag. 213","desc_html":"<p>Il personaggio ottiene un bonus alle prove di Saltare.</p>","translation_source":"manual"}""";

    [Theory]
    [InlineData("it")]
    [InlineData("en")]
    public void Srd_senza_pagina_anche_se_c_e_una_citazione(string lang)
    {
        var r = Read("feats", Acrobatic, AcrobaticIt, lang);
        Assert.Contains("System Reference Document v3.5 (SRD) | Pagina: non indicata", r);
        Assert.DoesNotContain("213", r);
        Assert.Contains("Song and Silence, p. 38", r); // la citazione resta, col suo libro
    }

    [Fact]
    public void Accelerated_movement_libro_e_pagina_dal_nome_del_manuale()
    {
        var r = Read("spells", """{"slug":"am","name":"AM","desc_html":"<p>You can move at the speed.</p>","source":"CAd","manual_name":"Spell Compendium","reference":"p. 7","edition":"3.5"}""", null);
        Assert.Contains("Spell Compendium (SpC) | Pagina: p. 7 (edizione inglese)", r);
        Assert.DoesNotContain("Complete Adventurer", r);
    }

    [Fact]
    public void Campi_espliciti_prevalgono()
    {
        var r = Read("feats", Acrobatic.Replace("\"slug\":\"acrobatic\"", "\"slug\":\"acrobatic\",\"language\":\"en\",\"text_origin\":\"official_en\",\"book_id\":\"CAd\",\"page_printed_en\":44"), null, "en");
        Assert.Contains("Complete Adventurer (CAd) | Pagina: p. 44 (edizione inglese)", r);
        Assert.Contains("testo ufficiale inglese", r);
        Assert.DoesNotContain("p. 38", r);
    }

    [Fact]
    public void Book_id_senza_pagina_non_prende_la_pagina_di_altri_campi()
    {
        var r = Read("spells", """{"slug":"x","name":"X","desc_html":"<p>The text of it.</p>","manual_name":"Complete Adventurer","reference":"p. 7","book_id":"PH"}""", null);
        Assert.Contains("Player's Handbook (PH) | Pagina: non indicata", r);
    }

    [Fact]
    public void Sigla_ambigua_filtro_ed_elenco_usano_il_libro_vero()
    {
        using var d = new TempData().Write("sources.json", Sources)
            .Write("spells.json", """[{"slug":"x","name":"Gemma","desc_html":"<p>The text.</p>","source":"SC","manual_name":"Spell Compendium","reference":"p. 9"}]""");
        var s = d.Store();
        var i = new LexicalIndex(s);
        Assert.StartsWith("Nessun risultato", DndTools.Cerca(s, i, "gemma", manuale: "Sunless"));
        Assert.Contains("Gemma", DndTools.Cerca(s, i, "gemma", manuale: "Compendio"));
        Assert.Contains("Gemma", DndTools.Cerca(s, i, "gemma", manuale: "SpC"));
        var m = DndTools.ElencaManuali(s);
        Assert.Contains("SpC: Spell Compendium / Compendio degli Incantesimi - voci: 1", m);
        Assert.Contains("SC: Sunless Citadel / La Cittadella senza Sole - voci: 0", m);
    }

    // ---------- punto 3: pagina italiana solo esplicita ----------

    [Theory]
    [InlineData("pag. 266")]
    [InlineData("p. 231")]
    public void Reference_dell_overlay_non_e_una_pagina_italiana_verificata(string reference)
    {
        var r = Read("spells", En(), It(ItText, $$""","manual_name":"Manuale del Giocatore 3.5","reference":"{{reference}}" """));
        Assert.DoesNotContain(reference, r);
        Assert.Contains("Pagina: non indicata", r);
    }

    [Fact]
    public void Pag_nei_dati_inglesi_non_e_una_pagina_inglese()
    {
        var r = Read("spells", En(""","manual_name":"Player's Handbook v.3.5","reference":"pag. 266" """), null);
        Assert.DoesNotContain("266", r);
        Assert.Contains("Player's Handbook", r);
    }

    [Fact]
    public void Pagina_italiana_esplicita_col_suo_libro()
    {
        var r = Read("spells", En(""","book_id":"SpC","page_printed_en":7"""), It(ItText, ""","language":"it","text_origin":"official_it","book_id_it":"PH","page_printed_it":266,"manual_name":"Altro" """));
        Assert.Contains("Manuale del Giocatore 3.5 (PH) | Pagina: pag. 266 (edizione italiana)", r);
        Assert.Contains("Riferimento inglese: Spell Compendium (SpC), p. 7", r);
        Assert.DoesNotContain("Altro", r);
    }

    [Fact]
    public void Testo_inglese_con_pagina_italiana_nota_la_riporta_a_parte()
    {
        var r = Read("spells", En(""","book_id":"SpC","page_printed_en":7"""), It(EnText, ""","language":"en","book_id_it":"CAd","page_printed_it":151"""));
        Assert.Contains("Lingua: en", r);
        Assert.Contains("Spell Compendium (SpC) | Pagina: p. 7 (edizione inglese)", r);
        Assert.Contains("Riferimento italiano: Perfetto Avventuriero (CAd), pag. 151", r);
    }

    [Fact]
    public void Pagina_italiana_senza_libro_non_si_mostra() =>
        Assert.DoesNotContain("266", Read("spells", En(), It(ItText, ""","page_printed_it":266""")));

    // ---------- punto 10: provenienza vuota ----------

    [Fact]
    public void Provenienza_vuota_detta_esplicitamente()
    {
        var r = Read("feats", En(""","source":"dndtools","source_book":"","source_page":"","reference":" ","edition":"" """), null);
        Assert.Contains("Manuale: non indicato | Pagina: non indicata | Edizione: non indicata", r);
        Assert.DoesNotContain("Manuale: dndtools", r);
    }

    [Fact]
    public void Cerca_dice_che_la_pagina_e_inglese_e_cosa_manca()
    {
        using var d = new TempData().Write("sources.json", Sources).Write("feats.json", """
            [{"slug":"a","name":"Alfa uno","desc_html":"x","source":"dndtools","source_book":"Player's Handbook v.3.5","source_page":"89","edition":"3.5"},
             {"slug":"b","name":"Alfa due","desc_html":"x","source":"complete-reference.com"}]
            """);
        var s = d.Store();
        var r = DndTools.Cerca(s, new LexicalIndex(s), "alfa");
        Assert.Contains("Player's Handbook v.3.5 (PH), p. 89 (edizione inglese), ed. 3.5", r);
        Assert.Contains("manuale non indicato", r);
        Assert.DoesNotContain("complete-reference.com", r);
    }
}
