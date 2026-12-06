using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>
/// Prove sui dati veri del repository (o su quelli in CB_TEST_DATA_PATH). Se i dati non si trovano i test falliscono:
/// prima passavano senza controllare niente. Per saltarli apposta (per esempio fuori dal repository) si imposta
/// CB_SKIP_REAL_DATA=1. Valgono sia prima sia dopo la migrazione dei campi di provenienza.
/// </summary>
public class RealDataTests
{
    private static readonly Lazy<(DataStore Store, LexicalIndex Index)?> Real = new(() =>
    {
        if (Skip) return null;
        var path = DataPath() ?? throw new InvalidOperationException(
            "Dati veri non trovati (data/i18n/it/monsters.json): impostare CB_TEST_DATA_PATH, o CB_SKIP_REAL_DATA=1 per saltare questi test.");
        var store = new DataStore(path);
        return (store, new LexicalIndex(store));
    });

    internal static bool Skip => Environment.GetEnvironmentVariable("CB_SKIP_REAL_DATA") == "1";

    internal static string? DataPath()
    {
        if (Environment.GetEnvironmentVariable("CB_TEST_DATA_PATH") is { Length: > 0 } p)
            return File.Exists(Path.Combine(p, "i18n", "it", "monsters.json")) ? p : null;
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d is not null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "data", "i18n", "it", "monsters.json"))) return Path.Combine(d.FullName, "data");
        return null;
    }

    private static string? Voce(string cat, string slug, string lang = "it") =>
        Real.Value is { } r ? DndTools.LeggiVoce(r.Store, cat, slug, lang) : null;

    [Fact]
    public void I_dati_veri_ci_sono()
    {
        if (Skip) return;
        Assert.True(DataPath() is not null, "dati veri non trovati: i test qui sotto non controllerebbero niente");
        Assert.True(Real.Value!.Value.Store.ByCategory["spells"].Count > 3000);
    }

    [Fact]
    public void Aboleth_e_segnato_come_traduzione_automatica()
    {
        // Dal 2026-12 l'Aboleth ha il testo di data/i18n/it-machine: italiano, ma mai spacciato per un manuale.
        if (Voce("monsters", "aboleth") is not { } r) return;
        Assert.Contains("Lingua: it | Stato: TRADUZIONE AUTOMATICA", r);
        Assert.Contains("Origine del testo: TRADUZIONE AUTOMATICA dall'inglese (non rivisto)", r);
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
        Assert.Contains("Manuale: Manuale del Giocatore 3.5 (PH) | Pagina: pag. 89", r);
        Assert.DoesNotContain("Song and Silence", r);
    }

    [Fact]
    public void Agile_non_attribuisce_all_srd_una_pagina_del_manuale_del_giocatore()
    {
        if (Voce("feats", "agile", "en") is not { } r) return;
        Assert.DoesNotContain("(SRD) | Pagina: p.", r);
        Assert.Contains("(PH)", r);
    }

    [Fact]
    public void Accelerated_movement_e_di_complete_adventurer()
    {
        if (Voce("spells", "accelerated-movement") is not { } r) return;
        Assert.Contains("Manuale: Complete Adventurer (CAd) | Pagina: p. 142 (edizione inglese)", r);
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
    public void I_campi_espliciti_dello_schema_prevalgono_in_tutte_le_voci()
    {
        if (Real.Value is not { } r) return;
        var wrong = new List<string>();
        foreach (var e in r.Store.ByCategory.Values.SelectMany(l => l))
        {
            var (en, _) = ProvenanceBuilder.EnglishRef(r.Store, e);
            if (e.En.Str("book_id") is { } id)
            {
                var page = id == "SRD" ? null : e.En.Str("page_printed_en") is { } n ? $"p. {n}" : null;
                if (en.BookId != id || en.Page != page) wrong.Add($"{e.Category}/{e.Slug}: inglese {en}");
            }

            var p = ProvenanceBuilder.Resolve(r.Store, e, "it").Prov;
            var pageIt = e.It.Str("book_id_it") is not null ? e.It.Str("page_printed_it") : null;
            var shown = p.Ref.Language == "it" ? p.Ref.Page : null;
            if (p.State != TranslationState.Machine && p.Ref.Language == "it" && shown != (pageIt is null ? null : $"pag. {pageIt}")) wrong.Add($"{e.Category}/{e.Slug}: italiano {p.Ref}");
            if (p.Ref.Language == "en" && p.State != TranslationState.Machine && pageIt is not null && p.Also?.Contains($"pag. {pageIt}") != true) wrong.Add($"{e.Category}/{e.Slug}: manca il riferimento italiano");
            if (e.It.Str("language") == "en" && p.Language == "it" && p.State != TranslationState.Machine) wrong.Add($"{e.Category}/{e.Slug}: dichiarato inglese ma mostrato italiano");
            if (p.State == TranslationState.Full && e.It.Str("text_origin") == "unknown" && !p.Origin.Contains("non verificata")) wrong.Add($"{e.Category}/{e.Slug}: origine {p.Origin}");
        }
        Assert.True(wrong.Count == 0, $"{wrong.Count} voci: {string.Join(" | ", wrong.Take(10))}");
    }

    [Fact]
    public void Abilita_senza_accento_trova_la_categoria()
    {
        if (Real.Value is not { } r) return;
        Assert.DoesNotContain("Errore", DndTools.Cerca(r.Store, r.Index, "scalare", categoria: "abilita"));
        Assert.Equal(r.Index.Search("palla di fuòco", limit: 5).Select(x => x.Entry.Slug), r.Index.Search("palla di fuoco", limit: 5).Select(x => x.Entry.Slug));
    }
}
