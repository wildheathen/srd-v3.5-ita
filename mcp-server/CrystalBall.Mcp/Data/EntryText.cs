using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace CrystalBall.Mcp.Data;

/// <summary>
/// Testo leggibile di una voce: descrizione, campi separati (abilità) e tabella della classe. Con un overlay, i campi
/// tradotti uno per uno prendono il posto di quelli inglesi e quelli rimasti in inglese vengono segnati.
/// </summary>
internal static partial class EntryText
{
    /// <summary>Campi di testo, col titolo che hanno in desc_html e quello italiano.</summary>
    private static readonly (string Field, string Heading, string ItHeading)[] Sections =
    [
        ("benefit", "Benefit", "Beneficio"), ("normal", "Normal", "Normale"), ("check", "Check", "Prova"), ("action", "Action", "Azione"),
        ("try_again", "Try Again", "Ritentare"), ("special", "Special", "Speciale"), ("synergy", "Synergy", "Sinergia"),
        ("restriction", "Restriction", "Restrizioni"), ("untrained", "Untrained", "Senza addestramento"),
        ("prerequisites", "Prerequisite", "Prerequisiti"),
    ];

    private static bool IsTextField(string field) => field != "prerequisites"; // i prerequisiti stanno tra le statistiche

    /// <summary>Testo inglese della voce.</summary>
    public static string English(JsonObject en) => Build(en, null);

    /// <summary>Testo della voce con l'overlay sopra; null se l'overlay non ha testo.</summary>
    public static string? Overlay(JsonObject en, JsonObject? overlay) =>
        overlay is not null && (overlay.Str("desc_html") is not null || Sections.Any(s => IsTextField(s.Field) && overlay.Str(s.Field) is not null))
            && Build(en, overlay) is { Length: > 0 } t ? t : null;

    private static string Build(JsonObject en, JsonObject? overlay)
    {
        string? enHtml = en.Str("desc_html"), html = overlay.Str("desc_html") ?? enHtml;
        var translated = overlay is null ? [] : Sections.Where(s => overlay.Str(s.Field) is { } v && v != en.Str(s.Field)).Select(s => s.Field).ToHashSet();

        string text;
        if (html is null) text = FieldList(en, overlay, translated);
        else if (translated.Count > 0 && html == enHtml) text = MergeSections(html, overlay!, translated);
        else text = DataStore.StripHtml(html);

        if ((overlay.Str("table_html") ?? en.Str("table_html")) is { } table && !ContainsTable(enHtml, en.Str("table_html")))
            text = text + "\n\n" + DataStore.StripHtml(table);
        return text.Trim();
    }

    private static bool ContainsTable(string? html, string? table) =>
        html is not null && table is not null && Rows(DataStore.StripHtml(html)).Contains(Rows(DataStore.StripHtml(table)), StringComparison.Ordinal);

    /// <summary>Le sole righe con celle, per confrontare due tabelle senza il titolo.</summary>
    private static string Rows(string text) => string.Join('\n', text.Split('\n').Where(l => l.Contains('|')));

    private static string FieldList(JsonObject en, JsonObject? overlay, HashSet<string> translated)
    {
        var sb = new StringBuilder();
        foreach (var (field, heading, itHeading) in Sections)
            if (IsTextField(field) && (overlay.Str(field) ?? en.Str(field)) is { } v)
                sb.Append(translated.Count == 0 ? heading : translated.Contains(field) ? itHeading : itHeading + " [in inglese]")
                    .Append(": ").AppendLine(DataStore.StripHtml(v));
        return sb.ToString().ReplaceLineEndings("\n").Trim();
    }

    /// <summary>desc_html inglese diviso per titoli h4: il contenuto dei campi tradotti prende il posto di quello inglese.</summary>
    private static string MergeSections(string html, JsonObject overlay, HashSet<string> translated)
    {
        var parts = H4().Split(html); // testo iniziale, titolo, testo, titolo, testo...
        var sb = new StringBuilder();
        if (DataStore.StripHtml(parts[0]) is { Length: > 0 } intro) sb.Append(intro).Append('\n');
        var used = new HashSet<string>();
        for (var i = 1; i + 1 < parts.Length; i += 2)
        {
            var heading = DataStore.StripHtml(parts[i]);
            var (field, _, itHeading) = Sections.FirstOrDefault(s => s.Heading.Equals(heading, StringComparison.OrdinalIgnoreCase));
            var isTranslated = field is not null && translated.Contains(field);
            if (isTranslated) used.Add(field!);
            sb.Append(itHeading ?? (heading == "Description" ? "Descrizione" : heading)).Append(isTranslated ? "\n" : " [in inglese]\n");
            sb.Append(DataStore.StripHtml(isTranslated ? overlay.Str(field!)! : parts[i + 1])).Append('\n');
        }
        foreach (var (field, _, itHeading) in Sections) // campi tradotti che in desc_html non hanno una sezione
            if (IsTextField(field) && translated.Contains(field) && !used.Contains(field))
                sb.Append(itHeading).Append('\n').Append(DataStore.StripHtml(overlay.Str(field)!)).Append('\n');
        return sb.ToString();
    }

    [GeneratedRegex(@"<h4[^>]*>(.*?)</h4>", RegexOptions.IgnoreCase | RegexOptions.Singleline)] private static partial Regex H4();
}
