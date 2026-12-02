using System.Text;

namespace CrystalBall.Mcp.Data;

/// <summary>Provenienza di un testo: manuale, pagina nella lingua del testo, edizione, origine del testo.</summary>
public sealed record Provenance(string Language, string? Book, string? BookId, string? Page, string? Edition, string Origin, bool? Reviewed)
{
    public string Format()
    {
        var sb = new StringBuilder();
        sb.Append("Lingua: ").Append(Language);
        if (Book is not null) sb.Append(" | Manuale: ").Append(Book).Append(BookId is null ? "" : $" ({BookId})");
        if (Page is not null) sb.Append(" | Pagina: ").Append(Page);
        if (Edition is not null) sb.Append(" | Edizione: ").Append(Edition);
        sb.Append(" | Origine del testo: ").Append(Origin);
        if (Reviewed is not null) sb.Append(Reviewed.Value ? " (rivisto)" : " (non rivisto)");
        return sb.ToString();
    }
}

public static class ProvenanceBuilder
{
    /// <summary>
    /// Provenienza del testo che si mostra nella lingua chiesta. Se l'italiano manca o è uguale all'inglese,
    /// il testo mostrato è l'inglese e lo si dice esplicitamente.
    /// </summary>
    public static (string Text, Provenance Prov) Resolve(DataStore store, Entry e, string lang)
    {
        var bookId = e.En["source"]?.ToString();
        var bookEn = BookName(store, bookId, "name_en") ?? e.En["source_book"]?.ToString() ?? e.En["manual_name"]?.ToString();
        var pageEn = e.En["reference"]?.ToString() ?? (e.En["source_page"]?.ToString() is { Length: > 0 } sp ? $"p. {sp}" : null);

        if (lang == "it" && e.TextIt is { } textIt && !SameText(textIt, e.TextEn))
        {
            var bookIt = BookName(store, bookId, "name_it") ?? e.It!["manual_name"]?.ToString() ?? e.It["source_book"]?.ToString() ?? bookEn;
            var origin = e.It!["translation_source"]?.ToString() switch
            {
                "ocr" => "ocr dal manuale italiano (non confrontato con il testo ufficiale)",
                "pdf" => "SRD italiano ufficiale (PDF)",
                "manual" => "manuale italiano",
                "machine_from_en" => "TRADUZIONE AUTOMATICA dall'inglese",
                { Length: > 0 } other => other,
                _ => "traduzione italiana di origine non tracciata",
            };
            bool? reviewed = e.It["reviewed"]?.ToString() is { } r ? r.Equals("true", StringComparison.OrdinalIgnoreCase) : null;
            // la pagina italiana esiste solo se l'overlay la riporta; altrimenti non si spaccia quella inglese per italiana
            var pageIt = e.It["reference"]?.ToString() is { Length: > 0 } ri && ri.StartsWith("pag", StringComparison.OrdinalIgnoreCase) ? ri : null;
            return (textIt, new Provenance("it", bookIt, bookId, pageIt, e.Edition, origin, reviewed));
        }

        var originEn = lang == "it"
            ? "testo inglese originale (traduzione italiana non disponibile)"
            : "testo inglese originale" + (e.En["source_site"]?.ToString() is { Length: > 0 } site ? $" ({site})" : "");
        return (e.TextEn, new Provenance("en", bookEn, bookId, pageEn, e.Edition, originEn, null));
    }

    public static string? BookName(DataStore store, string? bookId, string field) =>
        bookId is not null && store.Sources.TryGetValue(bookId, out var s) ? s[field]?.ToString() : null;

    private static bool SameText(string a, string b) =>
        string.Equals(DataStore.Fold(a).Trim(), DataStore.Fold(b).Trim(), StringComparison.Ordinal);
}
