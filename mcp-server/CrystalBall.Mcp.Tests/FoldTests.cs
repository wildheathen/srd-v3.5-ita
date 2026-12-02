using System.Text.Json;
using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Tools;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punto 5: accenti tolti anche con la globalizzazione invariante, come nel programma vero.</summary>
public class FoldTests
{
    [Fact]
    public void I_test_girano_con_la_stessa_impostazione_del_programma()
    {
        var config = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "crystal-ball-mcp.runtimeconfig.json"));
        var program = JsonDocument.Parse(config).RootElement.GetProperty("runtimeOptions").GetProperty("configProperties")
            .TryGetProperty("System.Globalization.Invariant", out var v) && v.GetBoolean();
        AppContext.TryGetSwitch("System.Globalization.Invariant", out var tests);
        Assert.Equal(program, tests);
    }

    [Theory]
    [InlineData("abilità", "abilita")]
    [InlineData("ABILITÀ", "abilita")]
    [InlineData("palla di fuòco", "palla di fuoco")]
    [InlineData("perché è così più", "perche e cosi piu")]
    [InlineData("Faerûn Åse Ñandú Çà Öl", "faerun ase nandu ca ol")]
    [InlineData("abilità", "abilita")] // accento scritto come carattere separato
    [InlineData("Æther œuvre Łódź ß", "aether oeuvre lodz ss")]
    [InlineData("+1–4 ½", "+1–4 ½")]
    public void Fold_toglie_gli_accenti(string input, string expected) => Assert.Equal(expected, DataStore.Fold(input));

    [Fact]
    public void Le_parole_accentate_non_si_spezzano() =>
        Assert.Equal(["abilita", "velocita"], LexicalIndex.Tokens("abilità velocità"));

    [Theory]
    [InlineData("abilita")]
    [InlineData("abilità")]
    public void Categoria_con_e_senza_accento(string c) => Assert.Equal("skills", DndTools.NormalizeCategory(c));
}
