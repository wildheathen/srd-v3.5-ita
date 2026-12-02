using System.Text;
using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Http;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punto 14 (filtri) e punti 15-19 (errori leggibili, sigle, parole comuni, conteggi).</summary>
public class FilterTests
{
    private static string Search(string query, string? edizione = null, string? manuale = null, string? categoria = null)
    {
        using var d = new TempData()
            .Write("sources.json", """{"PH":{"name_en":"Player's Handbook","name_it":"Manuale del Giocatore 3.5"}}""")
            .Write("feats.json", """
                [{"slug":"a","name":"Gemma trentacinque","edition":"3.5","source_book":"Player's Handbook"},
                 {"slug":"b","name":"Gemma entrambe","edition":"3.0, 3.5"},
                 {"slug":"c","name":"Gemma trenta","edition":"3.0"},
                 {"slug":"d","name":"Gemma ignota"},
                 {"slug":"e","name":"Gemma srd","source":"SRD"}]
                """);
        var s = d.Store();
        return DndTools.Cerca(s, new LexicalIndex(s), query, categoria, edizione, manuale, 50);
    }

    private static string Slugs(string result) => string.Concat(result.Split('\n').Where(l => l.StartsWith("- [")).Select(l => l.Split(' ')[2][0]).Order());

    // ---------- punto 14 ----------

    [Theory]
    [InlineData(null, "abcde")]
    [InlineData("", "abcde")]
    [InlineData("  ", "abcde")]
    [InlineData("3.5", "abe")]   // l'SRD del progetto è quello della 3.5
    [InlineData("3.0", "bc")]
    [InlineData("3,5", "abe")]
    [InlineData("v3.5", "abe")]
    [InlineData("D&D 3.5e", "abe")]
    [InlineData("3.0, 3.5", "abce")]
    [InlineData("non indicata", "d")]
    public void Filtro_edizione(string? edizione, string expected) => Assert.Equal(expected, Slugs(Search("gemma", edizione)));

    [Fact]
    public void Le_voci_senza_edizione_escluse_si_contano()
    {
        Assert.Contains("1 voce senza edizione indicata esclusa dal filtro", Search("gemma", "3.5"));
        Assert.Contains("1 voce senza edizione indicata esclusa dal filtro", Search("ignota", "3.5")); // anche senza altri risultati
        Assert.DoesNotContain("senza edizione", Search("gemma"));
    }

    [Fact]
    public void Edizione_sconosciuta_da_errore() => Assert.StartsWith("Errore", Search("gemma", "5e"));

    [Theory]
    [InlineData("", "abcde")]
    [InlineData("   ", "abcde")]
    [InlineData("PH", "a")]
    public void Filtro_manuale(string manuale, string expected) => Assert.Equal(expected, Slugs(Search("gemma", manuale: manuale)));

    [Theory]
    [InlineData("incantesimo", "spells")]
    [InlineData("Incantesimi", "spells")]
    [InlineData("spell", "spells")]
    [InlineData("talento", "feats")]
    [InlineData("feat", "feats")]
    [InlineData("classe", "classes")]
    [InlineData("class", "classes")]
    [InlineData("razza", "races")]
    [InlineData("race", "races")]
    [InlineData("abilità", "skills")]
    [InlineData("skill", "skills")]
    [InlineData("mostro", "monsters")]
    [InlineData("monster", "monsters")]
    [InlineData("oggetto", "equipment")]
    [InlineData("oggetti", "equipment")]
    [InlineData("equipaggiamento", "equipment")]
    [InlineData("regola", "rules")]
    [InlineData("rule", "rules")]
    [InlineData("pozione", null)]
    public void Categorie_al_singolare(string input, string? expected) => Assert.Equal(expected, DndTools.NormalizeCategory(input));

    // ---------- bassi ----------

    [Fact]
    public void Argomenti_nulli_danno_errori_leggibili()
    {
        using var d = new TempData();
        var s = d.Store();
        var i = new LexicalIndex(s);
        Assert.StartsWith("Errore: indicare", DndTools.Cerca(s, i, null));
        Assert.StartsWith("Errore: indicare", DndTools.Cerca(s, i, " "));
        Assert.StartsWith("Errore: indicare", DndTools.LeggiVoce(s, null, "x"));
        Assert.StartsWith("Errore: indicare", DndTools.LeggiVoce(s, "spells", null));
        Assert.StartsWith("Errore", DndTools.LeggiVoce(s, "spells", "x", null));
        Assert.StartsWith("Errore: indicare", DndTools.LeggiPagina(s, null, "1"));
        Assert.StartsWith("Errore: indicare", DndTools.LeggiPagina(s, "CW", (string?)null));
        Assert.StartsWith("Nessuna pagina", DndTools.LeggiPagina(s, "CW", "1", null, null));
        Assert.Contains("spells", DndTools.StatoTraduzioni(s, " "));
    }

    [Theory]
    [InlineData("""{"name":"cerca","arguments":{}}""", "query")]
    [InlineData("""{"name":"leggi_voce","arguments":{"categoria":"spells"}}""", "slug")]
    [InlineData("""{"name":"cerca","arguments":{"query":"x","limite":"tanti"}}""", "argomenti")]
    [InlineData("""{"name":"cerca","arguments":{"query":null}}""", "Errore: indicare")]
    public async Task Argomenti_mancanti_o_sbagliati_spiegati_dal_server(string call, string expected)
    {
        using var d = new TempData();
        var store = d.Store();
        await using var app = HttpServer.Build(store, new LexicalIndex(store), new HttpServerOptions { Url = "http://127.0.0.1:0" });
        await app.StartAsync();
        using var client = new HttpClient();
        var r = new HttpRequestMessage(HttpMethod.Post, app.Urls.First() + "/mcp")
        {
            Content = new StringContent("{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/call\",\"params\":" + call + "}", Encoding.UTF8, "application/json"),
        };
        r.Headers.Add("Accept", "application/json, text/event-stream");
        var text = await (await client.SendAsync(r)).Content.ReadAsStringAsync();
        Assert.Contains("Errore", text);
        Assert.Contains(expected, text);
        Assert.DoesNotContain("An error occurred", text);
    }

    [Fact]
    public void Sigle_che_differiscono_solo_per_le_maiuscole()
    {
        using var d = new TempData()
            .Write("sources.json", """{"PH":{"name_en":"Player's Handbook"},"ph":{"name_en":"Altro manuale"}}""")
            .Write("spells.json", """[{"slug":"a","name":"A","source":"PH"},{"slug":"b","name":"B","source":"ph"},{"slug":"c","name":"C","book_id":"ph"}]""");
        var r = DndTools.ElencaManuali(d.Store());
        Assert.Contains("- PH: Player's Handbook / nome italiano non indicato - voci: 1", r);
        Assert.Contains("- ph: Altro manuale / nome italiano non indicato - voci: 2", r);
    }

    [Fact]
    public void Solo_parole_comuni_lo_dice_ma_trova_i_nomi_esatti()
    {
        using var d = new TempData().Write("spells.json", """[{"slug":"a","name":"Di","desc_html":"testo"},{"slug":"b","name":"Altro","desc_html":"di"}]""");
        var s = d.Store();
        var i = new LexicalIndex(s);
        Assert.Contains("parole troppo comuni", DndTools.Cerca(s, i, "the of il"));
        Assert.Contains("] a: Di", DndTools.Cerca(s, i, "di"));
    }

    [Fact]
    public void Stato_traduzioni_calcolato_una_volta()
    {
        using var d = new TempData().Write("spells.json", """[{"slug":"a","name":"A","desc_html":"x"}]""");
        var s = d.Store();
        Assert.Same(DndTools.StatoTraduzioni(s), DndTools.StatoTraduzioni(s));
        Assert.Same(DndTools.StatoTraduzioni(s, "spells"), DndTools.StatoTraduzioni(s, "incantesimi"));
    }

    [Fact]
    public void Un_solo_risultato_al_singolare() => Assert.StartsWith("1 risultato per", Search("ignota"));
}
