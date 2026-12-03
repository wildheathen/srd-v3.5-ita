using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punto 6: leggi_pagina rispetta il registro, normalizza i numeri e segnala i dubbi.</summary>
public class PageTests
{
    private static string Page(string json) => "{\"book_id\":\"CW\"," + json + "}";

    private static string Registry(string pages, string lang = "it") => "{\"book_id\":\"CW\",\"language\":\"" + lang + "\",\"pages\":[" + pages + "]}";

    private static TempData Data(string page, string? registry = null)
    {
        var d = new TempData().Write("sources.json", """{"CW":{"name_en":"Complete Warrior","name_it":"Perfetto Combattente"}}""")
            .Write("ocr/CW/p040.json", Page(page));
        if (registry is not null) d.Write("ocr-progress/CW.json", registry);
        return d;
    }

    [Fact]
    public void Il_registro_verificato_prevale_sull_ocr()
    {
        using var d = Data("""
            "page_pdf":40,"page_printed":7,"text_raw":"Orso"
            """, Registry("""{"page_pdf":40,"page_printed":41,"page_printed_verificato":true,"stato":"letta"}"""));
        var s = d.Store();
        var r = DndTools.LeggiPagina(s, "CW", "41");
        Assert.Contains("Orso", r);
        Assert.Contains("pagina stampata 41", r);
        Assert.DoesNotContain("non verificato", r);
        Assert.Contains("non trovata", DndTools.LeggiPagina(s, "CW", "7"));
    }

    [Fact]
    public void Senza_verifica_vale_l_ocr_e_si_avvisa()
    {
        using var d = Data("""
            "page_pdf":40,"page_printed":7,"text_raw":"Orso"
            """, Registry("""{"page_pdf":40,"page_printed":41,"page_printed_verificato":false,"stato":"letta"}"""));
        var r = DndTools.LeggiPagina(d.Store(), "CW", "7");
        Assert.Contains("numero di pagina non verificato", r);
        Assert.Contains("41", r); // il numero diverso del registro si dice
    }

    [Fact]
    public void Senza_numero_ocr_vale_il_registro_anche_se_non_verificato()
    {
        using var d = Data("""
            "page_pdf":40,"page_printed":null,"text_raw":"Orso"
            """, Registry("""{"page_pdf":40,"page_printed":41,"stato":"letta"}"""));
        Assert.Contains("numero di pagina non verificato", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Theory]
    [InlineData("problema", "letta")]
    [InlineData("letta", "problema")]
    public void Lo_stato_problema_si_mostra(string registry, string page)
    {
        using var d = Data($"\"page_pdf\":40,\"page_printed\":41,\"text_raw\":\"x\",\"stato\":\"{page}\"", Registry($"{{\"page_pdf\":40,\"stato\":\"{registry}\"}}"));
        var r = DndTools.LeggiPagina(d.Store(), "CW", "41");
        Assert.Contains("Stato: problema", r);
        Assert.Contains("ATTENZIONE", r);
    }

    [Fact]
    public void Lo_stato_del_registro_prevale_su_quello_della_pagina()
    {
        using var d = Data("""
            "page_pdf":40,"page_printed":41,"text_raw":"x","stato":"letta"
            """, Registry("""{"page_pdf":40,"stato":"verificata"}"""));
        Assert.Contains("Stato: verificata", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Fact]
    public void Senza_stato_si_dice_sconosciuto()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"text_raw\":\"x\"");
        Assert.Contains("Stato: sconosciuto", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Theory]
    [InlineData("\"051\"", "51")]
    [InlineData("51.0", "51")]
    [InlineData("\" 51 \"", "051")]
    [InlineData("\"xii\"", "XII")]
    [InlineData("\"XII\"", "12 romano")]
    public void Numeri_normalizzati(string printed, string asked)
    {
        using var d = Data($"\"page_pdf\":40,\"page_printed\":{printed},\"text_raw\":\"Orso\"");
        var s = d.Store();
        Assert.Contains(asked == "12 romano" ? "non trovata" : "Orso", DndTools.LeggiPagina(s, "CW", asked == "12 romano" ? "12" : asked));
    }

    [Fact]
    public void Numero_vuoto_usa_il_registro()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":\"\",\"text_raw\":\"Orso\"", Registry("""{"page_pdf":40,"page_printed":"041","page_printed_verificato":true}"""));
        Assert.Contains("Orso", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Fact]
    public void Lingua_maiuscola()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"language\":\"IT\",\"text_raw\":\"Orso\"");
        Assert.Contains("Orso", DndTools.LeggiPagina(d.Store(), "CW", "41", "IT"));
    }

    [Fact]
    public void Doppioni_segnalati_e_vince_quello_verificato()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"text_raw\":\"Primo\"", Registry("""{"page_pdf":44,"page_printed":41,"page_printed_verificato":true}"""));
        d.Write("ocr/CW/p044.json", Page("\"page_pdf\":44,\"page_printed\":41,\"text_raw\":\"Secondo\""));
        var r = DndTools.LeggiPagina(d.Store(), "CW", "41");
        Assert.Contains("Secondo", r);
        Assert.Contains("stesso numero", r);
        Assert.Contains("indice PDF 40", r);
    }

    [Fact]
    public void Edizione_e_origine_nella_risposta()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"edition\":\"3.5\",\"text_origin\":\"official_it\",\"text_raw\":\"x\"");
        var r = DndTools.LeggiPagina(d.Store(), "CW", "41");
        Assert.Contains("Edizione: 3.5", r);
        Assert.Contains("testo ufficiale italiano", r);
    }

    [Fact]
    public void Edizione_dal_catalogo_generale_e_origine_dalla_cartella()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"model\":\"chandra\",\"text_raw\":\"x\"")
            .Write("books-master.json", """[{"title_en":"Complete Warrior","abbreviation":"CW","edition":"3.5"}]""");
        var r = DndTools.LeggiPagina(d.Store(), "CW", "41");
        Assert.Contains("Edizione: 3.5", r);
        Assert.Contains("OCR", r);
    }

    [Fact]
    public void Edizione_mancante_detta_esplicitamente()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"text_raw\":\"x\"");
        Assert.Contains("Edizione: non indicata", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Fact]
    public void Pagina_tradotta_automaticamente_etichettata()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"text_origin\":\"machine_from_en\",\"text_raw\":\"x\"");
        Assert.StartsWith("*** TRADUZIONE AUTOMATICA", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Fact]
    public void Il_testo_dichiarato_italiano_ma_inglese_viene_segnalato()
    {
        using var d = Data("\"page_pdf\":40,\"page_printed\":41,\"text_raw\":\"The bear is in the forest and it attacks with the claws of the body.\"");
        Assert.Contains("il testo risulta in inglese", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Fact]
    public void Registro_di_un_altra_lingua_non_si_applica()
    {
        using var d = Data("\"page_pdf\":40,\"text_raw\":\"Orso\"", Registry("""{"page_pdf":40,"page_printed":41,"page_printed_verificato":true}""", "en"));
        Assert.Contains("non trovata", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }
}
