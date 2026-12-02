using CrystalBall.Mcp.Data;

namespace CrystalBall.Mcp.Tests;

/// <summary>Cartella dati temporanea: ogni test scrive solo i file che gli servono.</summary>
internal sealed class TempData : IDisposable
{
    public string Root { get; } = Directory.CreateTempSubdirectory("cb-mcp-").FullName;

    public TempData() => Write("spells.json", "[]");

    public TempData Write(string relativePath, string content)
    {
        var f = Path.Combine(Root, relativePath);
        Directory.CreateDirectory(Path.GetDirectoryName(f)!);
        File.WriteAllText(f, content);
        return this;
    }

    public DataStore Store() => new(Root);

    public void Dispose() => Directory.Delete(Root, recursive: true);
}
