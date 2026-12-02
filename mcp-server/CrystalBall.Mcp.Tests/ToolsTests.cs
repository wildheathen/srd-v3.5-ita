using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Http;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

public class ToolsTests
{
    private static readonly DataStore Store = new(Path.Combine(AppContext.BaseDirectory, "Fixtures", "data"));
    private static readonly LexicalIndex Index = new(Store);

    [Fact]
    public void Carica_voci_overlay_e_pagine()
    {
        Assert.Equal(3, Store.ByCategory["spells"].Count);
        Assert.Equal("Palla di Fuoco", Store.Get("spells", "fireball")!.NameIt);
        Assert.Equal(2, Store.Pages.Count);
    }

    [Theory]
    [InlineData("fireball")]
    [InlineData("palla di fuoco")]
    [InlineData("Palla di fuòco")]
    public void Cerca_trova_la_voce_in_italiano_e_inglese(string q)
    {
        var top = Index.Search(q).First();
        Assert.Equal("fireball", top.Entry.Slug);
    }

    [Fact]
    public void Cerca_filtra_per_edizione_e_manuale()
    {
        Assert.Contains("old-spell", DndTools.Cerca(Store, Index, "ward goblins", edizione: "3.0"));
        Assert.StartsWith("Nessun risultato", DndTools.Cerca(Store, Index, "ward goblins", edizione: "3.5"));
        Assert.Contains("fireball", DndTools.Cerca(Store, Index, "fire", manuale: "Manuale del Giocatore"));
        Assert.StartsWith("Errore", DndTools.Cerca(Store, Index, "fire", categoria: "pozioni"));
    }

    [Fact]
    public void Leggi_voce_in_italiano_riporta_provenienza_italiana()
    {
        var r = DndTools.LeggiVoce(Store, "incantesimi", "fireball");
        Assert.Contains("sfera infuocata", r);
        Assert.Contains("Lingua: it", r);
        Assert.Contains("Manuale del Giocatore 3.5", r);
        Assert.Contains("pag. 266", r);
        Assert.Contains("testo ufficiale italiano", r);
        Assert.DoesNotContain("999", r); // il campo storico non è una pagina verificata
        Assert.Contains("Riferimento inglese: Player's Handbook v.3.5 (PH), p. 231", r); // la pagina inglese non si spaccia per italiana
    }

    [Fact]
    public void Leggi_voce_con_italiano_uguale_all_inglese_dice_che_il_testo_e_inglese()
    {
        var r = DndTools.LeggiVoce(Store, "spells", "magic-missile");
        Assert.Contains("Lingua: en", r);
        Assert.Contains("traduzione italiana non disponibile", r);
        Assert.Contains("p. 251", r);
    }

    [Fact]
    public void Leggi_voce_in_inglese()
    {
        var r = DndTools.LeggiVoce(Store, "spells", "fireball", lingua: "en");
        Assert.Contains("explosion of flame", r);
        Assert.Contains("Player's Handbook", r);
        Assert.Contains("p. 231", r);
    }

    [Fact]
    public void Leggi_voce_inesistente_da_errore_leggibile()
    {
        Assert.StartsWith("Errore", DndTools.LeggiVoce(Store, "spells", "non-esiste"));
    }

    [Fact]
    public void Leggi_pagina_per_numero_stampato_e_pdf()
    {
        Assert.Contains("Forma di orso", DndTools.LeggiPagina(Store, "CW", "41"));
        Assert.Contains("Forma di orso", DndTools.LeggiPagina(Store, "cw", "40", numero: "pdf"));
        Assert.Contains("Fireball", DndTools.LeggiPagina(Store, "PH", "231", lingua: "en"));
        Assert.Contains("non trovata", DndTools.LeggiPagina(Store, "CW", "99"));
    }

    [Fact]
    public void Elenca_manuali_e_stato_traduzioni()
    {
        Assert.Contains("CW: Complete Warrior / Perfetto Combattente", DndTools.ElencaManuali(Store));
        var s = DndTools.StatoTraduzioni(Store, "spells");
        Assert.Contains("spells: 1/3 tradotte", s);
    }

    [Fact]
    public void Limite_di_richieste_per_minuto()
    {
        var g = new AccessGuard(null, 2);
        Assert.True(g.Allow("ip", 1));
        Assert.True(g.Allow("ip", 1));
        Assert.False(g.Allow("ip", 1));
        Assert.True(g.Allow("ip", 2)); // minuto nuovo
    }
}
