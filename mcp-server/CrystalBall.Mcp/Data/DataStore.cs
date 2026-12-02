using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace CrystalBall.Mcp.Data;

/// <summary>Una voce (incantesimo, talento, classe...) con il testo inglese base e l'eventuale overlay italiano.</summary>
public sealed class Entry
{
    public required string Category { get; init; }
    public required string Slug { get; init; }
    public required JsonObject En { get; init; }
    public JsonObject? It { get; init; }

    public string NameEn => En["name"]?.GetValue<string>() ?? Slug;
    public string? NameIt => It?["name"]?.GetValue<string>();

    public string TextEn => DataStore.EntryText(En);
    public string? TextIt => It is null ? null : DataStore.EntryText(It) is { Length: > 0 } t ? t : null;

    public string? Edition => En["edition"]?.ToString();
}

/// <summary>Una pagina letta da un manuale (OCR o testo digitale), con il numero di pagina del PDF e quello stampato.</summary>
public sealed record BookPage(string BookId, string Language, int PagePdf, string? PagePrinted, string Text, string? Model, string? Status, string File);

/// <summary>Carica in memoria i JSON del repository: dati base EN, overlay IT, catalogo manuali, pagine lette.</summary>
public sealed partial class DataStore
{
    public static readonly string[] Categories = ["spells", "feats", "classes", "races", "skills", "monsters", "equipment", "rules"];

    public static readonly Dictionary<string, string> CategoryNamesIt = new()
    {
        ["spells"] = "incantesimi", ["feats"] = "talenti", ["classes"] = "classi", ["races"] = "razze",
        ["skills"] = "abilità", ["monsters"] = "mostri", ["equipment"] = "equipaggiamento", ["rules"] = "regole",
    };

    public string DataPath { get; }
    public IReadOnlyDictionary<string, IReadOnlyList<Entry>> ByCategory { get; }
    public IReadOnlyDictionary<string, JsonObject> Sources { get; }
    public IReadOnlyList<BookPage> Pages { get; }
    private readonly Dictionary<(string, string), Entry> _bySlug = new();

    public DataStore(string dataPath)
    {
        DataPath = dataPath;
        if (!File.Exists(Path.Combine(dataPath, "spells.json")))
            throw new DirectoryNotFoundException($"Cartella dati non valida (manca spells.json): {dataPath}");

        var byCat = new Dictionary<string, IReadOnlyList<Entry>>();
        foreach (var cat in Categories)
        {
            var basePath = Path.Combine(dataPath, cat + ".json");
            if (!File.Exists(basePath)) continue;
            var overlay = new Dictionary<string, JsonObject>();
            var ovPath = Path.Combine(dataPath, "i18n", "it", cat + ".json");
            if (File.Exists(ovPath))
                foreach (var o in ReadArray(ovPath))
                    if (o["slug"]?.GetValue<string>() is { } s) overlay.TryAdd(s, o);

            var list = new List<Entry>();
            foreach (var e in ReadArray(basePath))
            {
                if (e["slug"]?.GetValue<string>() is not { Length: > 0 } slug) continue;
                var entry = new Entry { Category = cat, Slug = slug, En = e, It = overlay.GetValueOrDefault(slug) };
                if (_bySlug.TryAdd((cat, slug), entry)) list.Add(entry); // i duplicati di slug: vince il primo
            }
            byCat[cat] = list;
        }
        ByCategory = byCat;

        var sources = new Dictionary<string, JsonObject>(StringComparer.OrdinalIgnoreCase);
        var srcPath = Path.Combine(dataPath, "sources.json");
        if (File.Exists(srcPath) && JsonNode.Parse(File.ReadAllText(srcPath)) is JsonObject so)
            foreach (var (k, v) in so)
                if (v is JsonObject vo) sources[k] = vo;
        Sources = sources;

        Pages = LoadPages(dataPath);
    }

    public Entry? Get(string category, string slug) => _bySlug.GetValueOrDefault((category, slug));

    private static IEnumerable<JsonObject> ReadArray(string path)
    {
        if (JsonNode.Parse(File.ReadAllText(path)) is not JsonArray arr) yield break;
        foreach (var n in arr)
            if (n is JsonObject o) yield return o;
    }

    /// <summary>Pagine lette: data/ocr/&lt;libro&gt;/pNNN.json (italiano) e data/text-en/&lt;libro&gt;/pNNN.json (inglese).</summary>
    private static List<BookPage> LoadPages(string dataPath)
    {
        var pages = new List<BookPage>();
        foreach (var (dir, lang) in new[] { ("ocr", "it"), ("text-en", "en") })
        {
            var root = Path.Combine(dataPath, dir);
            if (!Directory.Exists(root)) continue;
            foreach (var bookDir in Directory.GetDirectories(root))
            {
                var book = Path.GetFileName(bookDir);
                if (book.StartsWith('_')) continue; // _bench: confronti tra modelli, non dati
                var printedFromRegistry = lang == "it" ? RegistryPrinted(dataPath, book) : new Dictionary<int, string>();
                foreach (var f in Directory.GetFiles(bookDir, "p*.json"))
                {
                    try
                    {
                        if (JsonNode.Parse(File.ReadAllText(f)) is not JsonObject o) continue;
                        var pdf = o["page_pdf"]?.GetValue<int>() ?? -1;
                        pages.Add(new BookPage(
                            o["book_id"]?.ToString() ?? book,
                            o["language"]?.ToString() ?? lang,
                            pdf,
                            o["page_printed"]?.ToString() ?? printedFromRegistry.GetValueOrDefault(pdf),
                            o["text_raw"]?.ToString() ?? "",
                            o["model"]?.ToString() ?? o["engine"]?.ToString(),
                            o["stato"]?.ToString(),
                            Path.GetRelativePath(dataPath, f).Replace('\\', '/')));
                    }
                    catch (JsonException) { /* file di pagina malformato: si salta */ }
                }
            }
        }
        return pages;
    }

    /// <summary>Numeri di pagina stampati dal registro data/ocr-progress/&lt;libro&gt;.json (l'OCR non sempre li legge).</summary>
    private static Dictionary<int, string> RegistryPrinted(string dataPath, string book)
    {
        var map = new Dictionary<int, string>();
        var f = Path.Combine(dataPath, "ocr-progress", book + ".json");
        if (!File.Exists(f)) return map;
        try
        {
            if (JsonNode.Parse(File.ReadAllText(f))?["pages"] is JsonArray arr)
                foreach (var p in arr.OfType<JsonObject>())
                    if (p["page_pdf"]?.GetValue<int>() is int pdf && p["page_printed"]?.ToString() is { Length: > 0 } pr)
                        map[pdf] = pr;
        }
        catch (JsonException) { }
        return map;
    }

    // ---------- testo ----------

    private static readonly string[] TextFields = ["desc_html", "benefit", "normal", "special", "check", "action", "try_again", "synergy", "untrained", "restriction"];

    /// <summary>Testo leggibile di una voce: desc_html (o i campi di testo) senza tag HTML.</summary>
    public static string EntryText(JsonObject o)
    {
        if (o["desc_html"]?.ToString() is { Length: > 0 } d) return StripHtml(d);
        var sb = new StringBuilder();
        foreach (var f in TextFields.Skip(1))
            if (o[f]?.ToString() is { Length: > 0 } v) sb.Append(f).Append(": ").AppendLine(StripHtml(v));
        return sb.ToString().Trim();
    }

    public static string StripHtml(string html)
    {
        var s = BreakTags().Replace(html, "\n");
        s = Tags().Replace(s, "");
        s = System.Net.WebUtility.HtmlDecode(s);
        s = Spaces().Replace(s, " ");
        s = Newlines().Replace(s, "\n");
        return s.Trim();
    }

    /// <summary>Minuscolo e senza accenti, per confrontare testo italiano e inglese.</summary>
    public static string Fold(string s)
    {
        var norm = s.ToLowerInvariant().Normalize(NormalizationForm.FormD);
        var sb = new StringBuilder(norm.Length);
        foreach (var c in norm)
            if (CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark) sb.Append(c);
        return sb.ToString().Normalize(NormalizationForm.FormC);
    }

    [GeneratedRegex(@"<br\s*/?>|</p>|</div>|</li>|</tr>", RegexOptions.IgnoreCase)] private static partial Regex BreakTags();
    [GeneratedRegex(@"<[^>]+>")] private static partial Regex Tags();
    [GeneratedRegex(@"[ \t ]+")] private static partial Regex Spaces();
    [GeneratedRegex(@"\s*\n\s*")] private static partial Regex Newlines();
}
