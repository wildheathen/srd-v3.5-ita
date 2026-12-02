using System.Collections.Concurrent;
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

    /// <summary>Traduzione automatica (data/i18n/it-machine), separata da quella italiana.</summary>
    public JsonObject? Machine { get; init; }

    public string NameEn => En.Str("name") ?? Slug;
    public string? NameIt => It.Str("name") is { } n && !(n == NameEn && Machine.Str("name") is not null) ? n : Machine.Str("name");

    /// <summary>Vero se il nome italiano viene da una traduzione automatica.</summary>
    public bool NameItIsMachine => NameIt is not null && (NameIt != It.Str("name") || ProvenanceBuilder.IsMachine(It));

    private string? _textEn;
    public string TextEn => _textEn ??= EntryText.English(En);
    public string? TextIt => EntryText.Overlay(En, It);
    public string? TextMachine => EntryText.Overlay(En, Machine);

    /// <summary>Altre voci con lo stesso slug e un contenuto diverso (errore nei dati).</summary>
    public List<Entry> SameSlug { get; } = [];

    public string? Edition => En.Str("edition");
}

/// <summary>
/// Una pagina letta da un manuale (OCR o testo digitale). PagePrinted è il numero stampato già normalizzato
/// ("051" = "51", numeri romani minuscoli); PrintedVerified dice se è stato controllato.
/// </summary>
public sealed record BookPage(string BookId, string Language, int PagePdf, string? PagePrinted, bool PrintedVerified, string? PrintedNote,
    string Text, string? Model, string? Status, string? Edition, string? TextOrigin, bool IsOcr, string File);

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
    /// <summary>Problemi trovati nei file durante il caricamento: il programma li scrive su stderr.</summary>
    public IReadOnlyList<string> Warnings => _warnings;
    private readonly List<string> _warnings = [];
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
            var overlay = ReadOverlay($"i18n/it/{cat}.json");
            var machine = ReadOverlay($"i18n/it-machine/{cat}.json");

            var list = new List<Entry>();
            var copies = new SortedSet<string>(StringComparer.Ordinal);
            foreach (var e in ReadRecords(cat + ".json"))
            {
                var slug = e.Str("slug")!;
                var entry = new Entry { Category = cat, Slug = slug, En = e, It = overlay.GetValueOrDefault(slug), Machine = machine.GetValueOrDefault(slug) };
                if (_bySlug.TryAdd((cat, slug), entry)) { list.Add(entry); continue; }
                var first = _bySlug[(cat, slug)]; // i duplicati di slug: vince il primo
                if (JsonNode.DeepEquals(first.En, e) || first.SameSlug.Any(x => JsonNode.DeepEquals(x.En, e))) copies.Add(slug);
                else first.SameSlug.Add(entry);
            }
            foreach (var e in list.Where(e => e.SameSlug.Count > 0))
                Warn($"{cat}.json: slug '{e.Slug}' usato da voci diverse ({string.Join("; ", e.SameSlug.Prepend(e).Select(x => x.NameEn))}), resta la prima");
            if (copies.Count > 0) Warn($"{cat}.json: voci ripetute con contenuto identico ({string.Join(", ", copies)})");
            byCat[cat] = list;
        }
        ByCategory = byCat;

        var sources = new Dictionary<string, JsonObject>(StringComparer.Ordinal);
        if (Read("sources.json") is { } sourcesNode)
        {
            if (sourcesNode is not JsonObject so) Warn("sources.json: atteso un oggetto, catalogo dei manuali ignorato");
            else
                foreach (var (k, v) in so)
                    if (v is JsonObject vo) sources[k] = vo;
                    else Warn($"sources.json: manuale '{k}' ignorato, atteso un oggetto");
        }
        Sources = sources;
        foreach (var id in sources.Keys) _sourceIds.TryAdd(id, id);
        foreach (var (id, s) in sources)
            foreach (var field in new[] { "name_en", "name_it" })
                if (s.Str(field) is { } name) _bookByName.TryAdd(FoldTitle(name), id);
        if (Read("book_name_map.json") is JsonObject map)
            foreach (var (name, _) in map)
                if (map.Str(name) is { } id && BookId(id) is { } known) _bookByName.TryAdd(FoldTitle(name), known);

        Pages = LoadPages();
    }

    internal ConcurrentDictionary<Entry, (string Text, Provenance Prov)> ItalianCache { get; } = new();
    private readonly Dictionary<string, string> _bookByName = new();

    /// <summary>Sigla del catalogo scritta come nel catalogo, o null se non è un manuale conosciuto.</summary>
    public string? BookId(string id) => Sources.ContainsKey(id) ? id : _sourceIds.GetValueOrDefault(id);
    private readonly Dictionary<string, string> _sourceIds = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Riepilogo delle traduzioni già calcolato, per categoria ("" = tutte): i dati non cambiano dopo l'avvio.</summary>
    internal ConcurrentDictionary<string, string> StatusCache { get; } = new();

    /// <summary>Sigla del manuale a partire dal titolo inglese o italiano: titolo esatto, senza "3.5", senza sottotitolo.</summary>
    public string? FindBookId(string title)
    {
        var t = FoldTitle(title);
        return _bookByName.GetValueOrDefault(t) ?? _bookByName.GetValueOrDefault(VersionSuffix().Replace(t, ""))
            ?? _bookByName.GetValueOrDefault(t.Split(':')[0].Trim());
    }

    private static string FoldTitle(string s) => Spaces().Replace(Fold(s), " ").Trim();

    public Entry? Get(string category, string slug) => _bySlug.GetValueOrDefault((category, slug));

    private void Warn(string message) => _warnings.Add(message);

    private JsonNode? Read(string relativePath)
    {
        var path = Path.Combine(DataPath, relativePath);
        return File.Exists(path) ? TolerantJson.ReadFile(path, relativePath, Warn) : null;
    }

    /// <summary>Voci di un file (lista di oggetti con slug). Le righe inutilizzabili si saltano con un avviso.</summary>
    private IEnumerable<JsonObject> ReadRecords(string relativePath)
    {
        if (Read(relativePath) is not { } node) yield break;
        if (node is not JsonArray arr)
        {
            Warn($"{relativePath}: attesa una lista di voci, file ignorato");
            yield break;
        }
        var skipped = 0;
        foreach (var n in arr)
            if (n is JsonObject o && o.Str("slug") is not null) yield return o;
            else skipped++;
        if (skipped > 0) Warn($"{relativePath}: {Plural(skipped, "voce ignorata", "voci ignorate")}, senza slug o non valide");
    }

    private Dictionary<string, JsonObject> ReadOverlay(string relativePath)
    {
        var overlay = new Dictionary<string, JsonObject>();
        foreach (var o in ReadRecords(relativePath))
            if (!overlay.TryAdd(o.Str("slug")!, o)) Warn($"{relativePath}: slug '{o.Str("slug")}' presente più volte, vale la prima riga");
        return overlay;
    }

    internal static string Plural(int n, string one, string many) => n == 1 ? $"1 {one}" : $"{n} {many}";

    /// <summary>Pagine lette: data/ocr/&lt;libro&gt;/pNNN.json (italiano) e data/text-en/&lt;libro&gt;/pNNN.json (inglese).</summary>
    private List<BookPage> LoadPages()
    {
        var pages = new List<BookPage>();
        foreach (var (dir, lang) in new[] { ("ocr", "it"), ("text-en", "en") })
        {
            var root = Path.Combine(DataPath, dir);
            if (!Directory.Exists(root)) continue;
            foreach (var bookDir in Directory.GetDirectories(root))
            {
                var book = Path.GetFileName(bookDir);
                if (book.StartsWith('_')) continue; // _bench: confronti tra modelli, non dati
                var registry = ReadRegistry(book);
                foreach (var f in Directory.GetFiles(bookDir, "p*.json"))
                {
                    var rel = Path.GetRelativePath(DataPath, f).Replace('\\', '/');
                    if (Read(rel) is not { } node) continue;
                    if (node is not JsonObject o) { Warn($"{rel}: atteso un oggetto, pagina ignorata"); continue; }
                    var pdf = o.Int("page_pdf") ?? -1;
                    if (pdf < 0) Warn($"{rel}: page_pdf manca o non è un numero intero");
                    var id = o.Str("book_id") ?? book;
                    var language = o.Str("language")?.ToLowerInvariant() ?? lang;
                    var reg = registry.Language == language ? registry.Pages.GetValueOrDefault(pdf) : null;
                    var (printed, verified, note) = PrintedNumber(o, reg);
                    string? pageStatus = o.Str("stato"), regStatus = reg.Str("stato");
                    pages.Add(new BookPage(id, language, pdf, printed, verified, note,
                        o.Str("text_raw") ?? "",
                        o.Str("model") ?? o.Str("engine"),
                        pageStatus == "problema" ? pageStatus : regStatus ?? pageStatus, // un problema segnalato non si perde mai
                        o.Str("edition") ?? BookEdition(id),
                        o.Str("text_origin"),
                        dir == "ocr",
                        rel));
                }
            }
        }
        return pages;
    }

    /// <summary>
    /// Numero stampato di una pagina: prima il registro se verificato, poi quello letto nella pagina, poi il registro non verificato.
    /// </summary>
    private static (string? Printed, bool Verified, string? Note) PrintedNumber(JsonObject page, JsonObject? reg)
    {
        string? own = NormalizePageNumber(page.Str("page_printed")), fromReg = NormalizePageNumber(reg.Str("page_printed"));
        if (fromReg is not null && reg.Bool("page_printed_verificato") == true)
            return (fromReg, true, own is not null && own != fromReg ? $"la lettura della pagina riporta {own}" : null);
        if (own is not null)
            return (own, page.Bool("page_printed_verificato") == true, fromReg is not null && own != fromReg ? $"il registro riporta {fromReg}" : null);
        return (fromReg, false, null);
    }

    /// <summary>"051", "51.0" e " 51 " diventano "51"; i numeri romani diventano minuscoli; vuoto = null.</summary>
    public static string? NormalizePageNumber(string? s)
    {
        s = s?.Trim();
        if (string.IsNullOrEmpty(s)) return null;
        return double.TryParse(s, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var d) && d == Math.Floor(d)
            ? d.ToString("0", CultureInfo.InvariantCulture) : s.ToLowerInvariant();
    }

    /// <summary>Registro data/ocr-progress/&lt;libro&gt;.json: numeri verificati e stato delle pagine, per indice PDF.</summary>
    private (string Language, Dictionary<int, JsonObject> Pages) ReadRegistry(string book)
    {
        var map = new Dictionary<int, JsonObject>();
        var rel = $"ocr-progress/{book}.json";
        if (Read(rel) is not { } node) return ("it", map);
        var root = node as JsonObject;
        if ((node as JsonArray ?? root?["pages"] as JsonArray) is not { } arr)
        {
            Warn($"{rel}: manca l'elenco delle pagine, registro ignorato");
            return ("it", map);
        }
        foreach (var p in arr.OfType<JsonObject>())
            if (p.Int("page_pdf") is { } pdf && !map.TryAdd(pdf, p))
                Warn($"{rel}: page_pdf {pdf} presente più volte, vale la prima riga");
        return (root.Str("language")?.ToLowerInvariant() ?? "it", map);
    }

    /// <summary>Edizione del manuale da sources.json o books-master.json, solo se c'è una risposta sola.</summary>
    public string? BookEdition(string bookId)
    {
        bookId = BookId(bookId) ?? bookId;
        if (Sources.TryGetValue(bookId, out var s) && s.Str("edition") is { } e) return e;
        _masterBooks ??= (Read("books-master.json") as JsonArray)?.OfType<JsonObject>().Where(o => o.Bool("uncertain") != true).ToList() ?? [];
        var byTitle = _masterBooks.Where(o => o.Str("title_en") is { } t && bookId.Equals(FindBookId(t), StringComparison.OrdinalIgnoreCase)).ToList();
        var found = byTitle.Count > 0 ? byTitle : _masterBooks.Where(o => bookId.Equals(o.Str("abbreviation"), StringComparison.OrdinalIgnoreCase));
        return found.Select(o => o.Str("edition")).OfType<string>().Distinct().ToList() is [var one] ? one : null;
    }

    private List<JsonObject>? _masterBooks;

    // ---------- testo ----------

    public static string StripHtml(string html)
    {
        var s = UnclosedEndTags().Replace(html, "\n"); // "</p" senza ">" presente nei dati
        s = Tables().Replace(s, m => TableText(m.Value));
        s = BreakTags().Replace(s, "\n");
        s = Tags().Replace(s, "");
        s = System.Net.WebUtility.HtmlDecode(s);
        s = Spaces().Replace(s, " ");
        s = Newlines().Replace(s, "\n");
        return s.Trim();
    }

    /// <summary>Righe di una tabella con " | " tra le celle; le celle vuote e quelle unite (colspan) restano al loro posto.</summary>
    private static string TableText(string table) => TableRows().Replace(table, row =>
        "\n" + string.Join(" | ", TableCells().Matches(row.Groups[1].Value).SelectMany(c =>
        {
            var text = AnySpace().Replace(Tags().Replace(c.Groups[2].Value, " "), " ").Trim();
            var span = ColSpan().Match(c.Groups[1].Value) is { Success: true } m ? Math.Clamp(int.Parse(m.Groups[1].Value), 1, 20) : 1;
            return Enumerable.Repeat("", span - 1).Prepend(text);
        })));

    /// <summary>
    /// Minuscolo e senza accenti, per confrontare testo italiano e inglese. Usa una tabella: con la globalizzazione
    /// invariante (impostazione del programma) la normalizzazione Unicode di .NET non scompone gli accenti.
    /// </summary>
    public static string Fold(string s)
    {
        var sb = new StringBuilder(s.Length);
        foreach (var c in s)
        {
            var l = char.ToLowerInvariant(c);
            if (l < 0x80) sb.Append(l);
            else if (l is >= '\u0300' and <= '\u036F') continue; // accento scritto come carattere separato
            else if (FoldTable.TryGetValue(l, out var plain)) sb.Append(plain);
            else sb.Append(l);
        }
        return sb.ToString();
    }

    private static readonly Dictionary<char, string> FoldTable = BuildFoldTable(
        ("a", "àáâãäåāăąǎ"), ("ae", "æ"), ("c", "çćĉċč"), ("d", "ďđð"), ("e", "èéêëēĕėęě"), ("g", "ĝğġģ"), ("h", "ĥħ"),
        ("i", "ìíîïĩīĭįıǐ"), ("j", "ĵ"), ("k", "ķ"), ("l", "ĺļľŀł"), ("n", "ñńņňŉ"), ("o", "òóôõöøōŏőǒ"), ("oe", "œ"),
        ("r", "ŕŗř"), ("s", "śŝşšș"), ("ss", "ß"), ("t", "ţťŧț"), ("th", "þ"), ("u", "ùúûüũūŭůűųǔ"), ("w", "ŵ"),
        ("y", "ýÿŷ"), ("z", "źżž"));

    private static Dictionary<char, string> BuildFoldTable(params (string Plain, string Accented)[] rows) =>
        rows.SelectMany(r => r.Accented.Select(c => (c, r.Plain))).ToDictionary(x => x.c, x => x.Plain);

    [GeneratedRegex(@"<br\s*/?>|</p>|</div>|</li>|</tr>|<h[1-6][^>]*>|</h[1-6]>|<[ou]l[^>]*>|</caption>|</?table[^>]*>", RegexOptions.IgnoreCase)] private static partial Regex BreakTags();
    [GeneratedRegex(@" v?\.?3\.5$")] private static partial Regex VersionSuffix();
    [GeneratedRegex(@"</[a-z][a-z0-9]*\s*(?=<|$)", RegexOptions.IgnoreCase)] private static partial Regex UnclosedEndTags();
    [GeneratedRegex(@"<table\b.*?</table>", RegexOptions.IgnoreCase | RegexOptions.Singleline)] private static partial Regex Tables();
    [GeneratedRegex(@"<tr\b[^>]*>(.*?)(?=<tr\b|</tr>|</table>)", RegexOptions.IgnoreCase | RegexOptions.Singleline)] private static partial Regex TableRows();
    [GeneratedRegex(@"<t[hd]\b([^>]*)>(.*?)(?=<t[hd]\b|$)", RegexOptions.IgnoreCase | RegexOptions.Singleline)] private static partial Regex TableCells();
    [GeneratedRegex(@"colspan\s*=\s*[""']?(\d{1,2})", RegexOptions.IgnoreCase)] private static partial Regex ColSpan();
    [GeneratedRegex(@"\s+")] private static partial Regex AnySpace();
    [GeneratedRegex(@"<[^>]+>")] private static partial Regex Tags();
    [GeneratedRegex(@"[ \t ]+")] private static partial Regex Spaces();
    [GeneratedRegex(@"\s*\n\s*")] private static partial Regex Newlines();
}
