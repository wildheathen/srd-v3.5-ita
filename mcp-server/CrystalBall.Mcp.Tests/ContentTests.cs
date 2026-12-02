using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punti 7, 8 e 9: oggetti con i loro campi, tabelle e campi tradotti non persi, slug doppi segnalati.</summary>
public class ContentTests
{
    private static string Read(string cat, string en, string? it, string slug, string lingua = "it")
    {
        using var d = new TempData().Write(cat + ".json", "[" + en + "]");
        if (it is not null) d.Write($"i18n/it/{cat}.json", "[" + it + "]");
        return DndTools.LeggiVoce(d.Store(), cat, slug, lingua);
    }

    // ---------- punto 7 ----------

    [Fact]
    public void Equipaggiamento_mostra_i_campi_dell_oggetto()
    {
        var r = Read("equipment", """
            {"Simple Weapons":"Longsword","Cost":"15 gp","Dmg (S)":"1d6","Dmg (M)":"1d8","Critical":"19-20/x2","Range Increment":"-","Weight1":"4 lb.","Type2":"Slashing","Altro campo":"qualcosa","_category":"weapon","name":"Longsword","slug":"longsword","source":"SRD"}
            """, """{"slug":"longsword","name":"Spada lunga"}""", "longsword");
        Assert.Contains("# Spada lunga (Longsword)", r);
        Assert.Contains("Costo: 15 gp", r);
        Assert.Contains("Danni (taglia Piccola): 1d6", r);
        Assert.Contains("Danni (taglia Media): 1d8", r);
        Assert.Contains("Critico: 19-20/x2", r);
        Assert.Contains("Peso: 4 lb.", r);
        Assert.Contains("Tipo di danno: Slashing", r);
        Assert.Contains("Altro campo: qualcosa", r);
        Assert.DoesNotContain("Simple Weapons", r); // ripete il nome
        Assert.DoesNotContain("source:", r);
    }

    // ---------- punto 8: tabelle ----------

    [Fact]
    public void Le_righe_di_tabella_tengono_le_celle_anche_vuote()
    {
        var t = DataStore.StripHtml("<p>Prima</p><table><caption>Tabella: prova</caption><tr><th>Livello</th><th>BAB</th><th>Speciale</th></tr>\n<tr><td> 1st </td><td></td><td>Ira<br>1/giorno</td></tr><tr><td></td><td>+2</td><td></td></tr></table><p>Dopo</p>");
        Assert.Equal(["Prima", "Tabella: prova", "Livello | BAB | Speciale", "1st | | Ira 1/giorno", "| +2 |", "Dopo"], t.Split('\n'));
    }

    [Fact]
    public void Le_celle_unite_tengono_l_allineamento() =>
        Assert.Equal(["A | | B", "1 | 2 | 3"], DataStore.StripHtml("<table><tr><th colspan=\"2\">A</th><th>B</th></tr><tr><td>1<td>2<td>3</tr></table>").Split('\n'));

    [Fact]
    public void Titoli_ed_elenchi_vanno_a_capo() =>
        Assert.Equal(["Titolo", "Testo", "uno", "due"], DataStore.StripHtml("<h3>Titolo</h3>Testo<ul><li>uno</li><li>due</li></ul>").Split('\n'));

    [Fact]
    public void La_tabella_della_classe_si_mostra()
    {
        var r = Read("classes", """{"slug":"c","name":"C","desc_html":"<p>The text of it.</p>","table_html":"<table><tr><th>Level</th><th>BAB</th></tr><tr><td>1st</td><td>+1</td></tr></table>"}""", null, "c", "en");
        Assert.Contains("Level | BAB", r);
        Assert.Contains("1st | +1", r);
    }

    [Fact]
    public void La_tabella_gia_nel_testo_non_si_ripete()
    {
        const string table = "<table><tr><th>Level</th><th>BAB</th></tr><tr><td>1st</td><td>+1</td></tr></table>";
        var r = Read("classes", $$"""{"slug":"c","name":"C","desc_html":"<p>The text of it.</p>{{table}}","table_html":"{{table}}"}""", null, "c", "en");
        Assert.Equal(r.IndexOf("Level | BAB", StringComparison.Ordinal), r.LastIndexOf("Level | BAB", StringComparison.Ordinal));
    }

    [Fact]
    public void La_tabella_inglese_resta_se_l_overlay_non_ne_ha_una()
    {
        var r = Read("classes", """{"slug":"c","name":"C","desc_html":"<p>The text of it.</p>","table_html":"<table><tr><th>Level</th><th>BAB</th></tr></table>"}""",
            """{"slug":"c","desc_html":"<p>Il testo della classe è questo.</p>"}""", "c");
        Assert.Contains("Il testo della classe", r);
        Assert.Contains("Level | BAB", r);
    }

    // ---------- punto 8: abilità campo per campo ----------

    private const string Climb = """
        {"slug":"climb","name":"Climb","category":"skill","key_ability":"STR",
         "check":"<p>With a check you can climb the wall.</p>","action":"<p>Climbing is part of the movement.</p>",
         "desc_html":"<h4>Description</h4><p>Use this skill to scale a cliff.</p\n\n<h4>Check</h4><p>With a check you can climb the wall.</p><h4>Action</h4><p>Climbing is part of the movement.</p><h4>Extra</h4><p>This is the extra text.</p>"}
        """;

    private const string ClimbIt = """
        {"slug":"climb","name":"Scalare","check":"<p>Con una prova il personaggio può salire sulla parete.</p>","action":"<p>Climbing is part of the movement.</p>",
         "desc_html":"<h4>Description</h4><p>Use this skill to scale a cliff.</p\n\n<h4>Check</h4><p>With a check you can climb the wall.</p><h4>Action</h4><p>Climbing is part of the movement.</p><h4>Extra</h4><p>This is the extra text.</p>"}
        """;

    [Fact]
    public void Abilita_tradotta_in_parte_mostra_i_campi_tradotti()
    {
        var r = Read("skills", Climb, ClimbIt, "climb");
        Assert.Contains("parzialmente tradotto", r);
        Assert.Contains("può salire sulla parete", r);
        Assert.DoesNotContain("With a check you can climb", r);          // sostituito dal campo italiano
        Assert.Contains("Azione [in inglese]", r);
        Assert.Contains("Climbing is part of the movement", r);
        Assert.Contains("This is the extra text", r);                    // le sezioni senza campo non si perdono
        Assert.Contains("Use this skill to scale a cliff", r);
    }

    [Fact]
    public void Abilita_senza_desc_html_unisce_i_campi()
    {
        var r = Read("skills", """{"slug":"s","name":"S","check":"<p>The check of it.</p>","special":"<p>The special of it.</p>"}""",
            """{"slug":"s","check":"<p>La prova è questa del personaggio.</p>"}""", "s");
        Assert.Contains("La prova è questa", r);
        Assert.Contains("The special of it", r);
    }

    [Fact]
    public void Campi_del_mostro_e_liste_leggibili()
    {
        var r = Read("monsters", """{"slug":"m","name":"M","desc_html":"<p>The text.</p>","attack":"Slam +2 melee","abilities":"Str 12","saves":"Fort +3"}""", null, "m");
        Assert.Contains("attack: Slam +2 melee", r);
        Assert.Contains("abilities: Str 12", r);
        var c = Read("classes", """{"slug":"c","name":"C","desc_html":"<p>The text.</p>","class_skills":["Climb","Jump"]}""", null, "c");
        Assert.Contains("class_skills: Climb, Jump", c);
        var t = Read("races", """{"slug":"r","name":"R","desc_html":"","traits":["Darkvision 60 ft."]}""", null, "r");
        Assert.Contains("traits: Darkvision 60 ft.", t);
    }

    // ---------- statistiche in italiano ----------

    [Fact]
    public void Scuola_e_livello_in_italiano_se_l_overlay_li_ha()
    {
        const string en = """{"slug":"s","name":"S","desc_html":"<p>The text.</p>","school":"Evocation","level":"Sor/Wiz 3","range":"Long"}""";
        const string it = """{"slug":"s","school":"Invocazione","level":"Mag/Str 3"}""";
        var r = Read("spells", en, it, "s");
        Assert.Contains("school: Invocazione (Evocation)", r);
        Assert.Contains("level: Mag/Str 3 (Sor/Wiz 3)", r);
        Assert.Contains("range: Long", r);
        Assert.Contains("school: Evocation", Read("spells", en, it, "s", "en"));
    }

    // ---------- punto 9 ----------

    [Fact]
    public void Slug_usato_da_due_voci_diverse_segnalato()
    {
        using var d = new TempData().Write("skills.json", """[{"slug":"listen","name":"Listen","desc_html":"x"},{"slug":"listen","name":"Listen to This","desc_html":"y"}]""")
            .Write("i18n/it/skills.json", """[{"slug":"listen","name":"Ascoltare"},{"slug":"listen","name":"Ascolta questo"}]""");
        var s = d.Store();
        Assert.Contains(s.Warnings, w => w.Contains("skills.json") && w.Contains("listen") && w.Contains("Listen to This"));
        Assert.Contains(s.Warnings, w => w.Contains("i18n/it/skills.json") && w.Contains("listen"));
        var r = DndTools.LeggiVoce(s, "skills", "listen");
        Assert.Contains("ATTENZIONE: lo slug 'listen' è usato da voci diverse (Listen; Listen to This)", r);
    }

    [Fact]
    public void Copie_identiche_segnalate_solo_all_avvio()
    {
        using var d = new TempData().Write("equipment.json", """[{"slug":"good","name":"Good"},{"slug":"good","name":"Good"}]""");
        var s = d.Store();
        Assert.Contains(s.Warnings, w => w.Contains("equipment.json") && w.Contains("good"));
        Assert.DoesNotContain("ATTENZIONE", DndTools.LeggiVoce(s, "equipment", "good"));
    }
}
