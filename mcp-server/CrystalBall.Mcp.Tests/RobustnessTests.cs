using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punto 4: un file anomalo non deve bloccare l'avvio.</summary>
public class RobustnessTests
{
    private const string GoodSpell = """{"name":"Fireball","slug":"fireball","desc_html":"<p>Boom</p>"}""";

    [Theory]
    [InlineData("\"41\"")]
    [InlineData("41.0")]
    [InlineData("41")]
    public void Page_pdf_accetta_stringa_e_decimale(string value)
    {
        using var d = new TempData().Write("ocr/CW/p041.json", "{\"book_id\":\"CW\",\"page_pdf\":" + value + ",\"page_printed\":42,\"text_raw\":\"Testo\"}");
        var p = Assert.Single(d.Store().Pages);
        Assert.Equal(41, p.PagePdf);
    }

    [Fact]
    public void Chiave_doppia_non_blocca_e_lascia_le_altre_voci()
    {
        using var d = new TempData().Write("spells.json", "[{\"name\":\"A\",\"name\":\"B\",\"slug\":\"ab\"}," + GoodSpell + "]");
        var s = d.Store();
        Assert.NotNull(s.Get("spells", "fireball"));
        Assert.Equal("B", s.Get("spells", "ab")!.NameEn);
        Assert.Contains(s.Warnings, w => w.Contains("spells.json") && w.Contains("name"));
    }

    [Theory]
    [InlineData("""[{"page_pdf":40,"page_printed":41,"stato":"letta"}]""")] // lista al posto dell'oggetto
    [InlineData("""{"pages":[{"page_pdf":"40","page_printed":"41"}, 7, null]}""")]
    [InlineData("""{"pages":{"page_pdf":40}}""")]
    [InlineData("""42""")]
    [InlineData("""{"pages":[""")]
    public void Registro_anomalo_non_blocca(string registry)
    {
        using var d = new TempData()
            .Write("ocr/CW/p040.json", """{"book_id":"CW","page_pdf":40,"text_raw":"Testo"}""")
            .Write("ocr-progress/CW.json", registry);
        Assert.Single(d.Store().Pages);
    }

    [Fact]
    public void Registro_a_lista_viene_letto()
    {
        using var d = new TempData()
            .Write("ocr/CW/p040.json", """{"book_id":"CW","page_pdf":40,"text_raw":"Testo"}""")
            .Write("ocr-progress/CW.json", """[{"page_pdf":40,"page_printed":41}]""");
        Assert.Contains("Testo", DndTools.LeggiPagina(d.Store(), "CW", "41"));
    }

    [Fact]
    public void Nome_e_slug_numerici_diventano_testo()
    {
        using var d = new TempData()
            .Write("spells.json", """[{"name":42,"slug":7,"desc_html":12,"edition":3.5,"source":null}]""")
            .Write("i18n/it/spells.json", """[{"slug":7,"name":43}]""");
        var s = d.Store();
        var e = s.Get("spells", "7")!;
        Assert.Equal("42", e.NameEn);
        Assert.Equal("43", e.NameIt);
        Assert.Equal("3.5", e.Edition);
        Assert.Equal(1, new LexicalIndex(s).Count);
        Assert.Contains("42", DndTools.LeggiVoce(s, "spells", "7"));
    }

    [Theory]
    [InlineData("""[{"slug":"fireball","name":""")]
    [InlineData("""{"fireball":{"name":"Palla"}}""")]
    [InlineData("""[1,"x",null,{"slug":{"a":1}}]""")]
    [InlineData("")]
    public void Overlay_malformato_lascia_il_testo_inglese_e_avvisa(string overlay)
    {
        using var d = new TempData().Write("spells.json", "[" + GoodSpell + "]").Write("i18n/it/spells.json", overlay);
        var s = d.Store();
        Assert.Contains("Boom", DndTools.LeggiVoce(s, "spells", "fireball"));
        Assert.Contains(s.Warnings, w => w.Contains("i18n/it/spells.json"));
    }

    [Fact]
    public void Unicode_spezzato_non_blocca()
    {
        using var d = new TempData()
            .Write("spells.json", """[{"name":"Rotta \ud83d fine","slug":"rotta","desc_html":"ok \ud83d\ude00 \\ud83d"},""" + GoodSpell + "]");
        var s = d.Store();
        Assert.NotNull(s.Get("spells", "fireball"));
        var e = s.Get("spells", "rotta")!;
        Assert.Equal("Rotta \uFFFD fine", e.NameEn);
        Assert.Contains("\U0001F600", e.TextEn);   // la coppia valida resta
        Assert.Contains("\\ud83d", e.TextEn);      // la barra scritta come testo resta
        Assert.Equal(2, new LexicalIndex(s).Count);
    }

    [Fact]
    public void Byte_non_validi_in_un_file_di_pagina_non_bloccano()
    {
        using var d = new TempData().Write("ocr/CW/p001.json", "x");
        File.WriteAllBytes(Path.Combine(d.Root, "ocr", "CW", "p001.json"), [.. "{\"page_pdf\":1,\"text_raw\":\"a"u8, 0xFF, .. "\"}"u8]);
        Assert.Single(d.Store().Pages);
    }

    [Theory]
    [InlineData("""[]""")]
    [InlineData("""{"PH":"Player's Handbook","CW":{"name_en":5}}""")]
    [InlineData("""{""")]
    public void Catalogo_dei_manuali_anomalo_non_blocca(string sources)
    {
        using var d = new TempData().Write("sources.json", sources).Write("spells.json", "[" + GoodSpell + "]");
        var s = d.Store();
        DndTools.ElencaManuali(s);
        Assert.Contains("Boom", DndTools.LeggiVoce(s, "spells", "fireball"));
    }

    [Fact]
    public void Un_file_base_illeggibile_non_ferma_le_altre_categorie()
    {
        using var d = new TempData().Write("feats.json", "[{").Write("spells.json", "[" + GoodSpell + "]");
        var s = d.Store();
        Assert.NotNull(s.Get("spells", "fireball"));
        Assert.Contains(s.Warnings, w => w.Contains("feats.json"));
    }

    [Fact]
    public void Voce_senza_slug_o_senza_nome_viene_segnalata_o_usa_lo_slug()
    {
        using var d = new TempData().Write("spells.json", """[{"name":"Senza slug"},{"slug":"solo-slug","name":""}]""");
        var s = d.Store();
        Assert.Equal("solo-slug", Assert.Single(s.ByCategory["spells"]).NameEn);
        Assert.Contains(s.Warnings, w => w.Contains("slug"));
    }
}
