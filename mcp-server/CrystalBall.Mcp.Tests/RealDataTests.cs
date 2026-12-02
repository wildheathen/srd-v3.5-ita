using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>
/// Prove sui dati veri del repository (o su quelli in CB_TEST_DATA_PATH). Facoltative: senza la cartella non controllano niente.
/// Valgono sia prima sia dopo la migrazione dei campi di provenienza.
/// </summary>
public class RealDataTests
{
    private static readonly Lazy<(DataStore Store, LexicalIndex Index)?> Real = new(() =>
    {
        if (DataPath() is not { } path) return null;
        var store = new DataStore(path);
        return (store, new LexicalIndex(store));
    });

    private static string? DataPath()
    {
        if (Environment.GetEnvironmentVariable("CB_TEST_DATA_PATH") is { Length: > 0 } p) return p;
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d is not null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "data", "i18n", "it", "monsters.json"))) return Path.Combine(d.FullName, "data");
        return null;
    }

    private static string? Voce(string cat, string slug, string lang = "it") =>
        Real.Value is { } r ? DndTools.LeggiVoce(r.Store, cat, slug, lang) : null;

    [Fact]
    public void Aboleth_non_e_in_italiano()
    {
        if (Voce("monsters", "aboleth") is not { } r) return;
        Assert.Contains("Lingua: en | Stato: parzialmente tradotto", r);
        Assert.DoesNotContain("manuale italiano", r);
        Assert.Contains("(SRD) | Pagina: non indicata", r);
    }

    [Fact]
    public void Nessun_mostro_e_nessuna_classe_risulta_tradotto_per_intero_se_il_testo_e_inglese()
    {
        if (Real.Value is not { } r) return;
        foreach (var e in r.Store.ByCategory["monsters"].Concat(r.Store.ByCategory["classes"]))
        {
            var (text, p) = ProvenanceBuilder.Resolve(r.Store, e, "it");
            if (p.Language == "it") Assert.Equal("it", LanguageDetector.Detect(text));
        }
    }

    [Fact]
    public void Acrobatic_non_mostra_la_pagina_213()
    {
        if (Voce("feats", "acrobatic") is not { } r) return;
        Assert.DoesNotContain("213", r);
        Assert.Contains("Song and Silence", r);
    }

    [Fact]
    public void Agile_non_attribuisce_all_srd_una_pagina_del_manuale_del_giocatore()
    {
        if (Voce("feats", "agile", "en") is not { } r) return;
        Assert.DoesNotContain("(SRD) | Pagina: p.", r);
        Assert.Contains("(PH)", r);
    }

    [Fact]
    public void Accelerated_movement_e_dello_spell_compendium()
    {
        if (Voce("spells", "accelerated-movement") is not { } r) return;
        Assert.Contains("Manuale: Spell Compendium (SpC) | Pagina: p. 7 (edizione inglese)", r);
    }

    [Fact]
    public void Nessuna_pagina_per_l_srd_e_nessuna_pagina_italiana_per_le_traduzioni_automatiche()
    {
        if (Real.Value is not { } r) return;
        foreach (var e in r.Store.ByCategory.Values.SelectMany(l => l))
        {
            var p = ProvenanceBuilder.Resolve(r.Store, e, "it").Prov;
            if (p.Ref.BookId == "SRD") Assert.Null(p.Ref.Page);
            if (p.State == TranslationState.Machine) Assert.NotEqual("it", p.Ref.Language);
        }
    }

    [Fact]
    public void Abilita_senza_accento_trova_la_categoria()
    {
        if (Real.Value is not { } r) return;
        Assert.DoesNotContain("Errore", DndTools.Cerca(r.Store, r.Index, "scalare", categoria: "abilita"));
        Assert.Equal(r.Index.Search("palla di fuòco", limit: 5).Select(x => x.Entry.Slug), r.Index.Search("palla di fuoco", limit: 5).Select(x => x.Entry.Slug));
    }
}
