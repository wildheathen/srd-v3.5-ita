using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace CrystalBall.Mcp.Data;

/// <summary>Quanto del testo mostrato è in italiano.</summary>
public enum TranslationState { None, Partial, Full, Machine, Undetermined }

/// <summary>Un manuale e la pagina che gli appartiene: i due valori vengono sempre dallo stesso gruppo di campi.</summary>
public sealed record BookRef(string? Book, string? BookId, string? Page, string Language)
{
    private string PageLabel => $"{Page} (edizione {(Language == "it" ? "italiana" : "inglese")})";
    private string Name => Book is null ? "" : BookId is null || BookId == Book ? Book : $"{Book} ({BookId})";

    /// <summary>"Manuale: X (SIGLA) | Pagina: p. N (edizione inglese)", con "non indicato" dove manca.</summary>
    public string Header() => $"Manuale: {(Book is null ? "non indicato" : Name)} | Pagina: {(Page is null ? "non indicata" : PageLabel)}";

    /// <summary>"X (SIGLA), p. N (edizione inglese)".</summary>
    public string Inline() => (Book is null ? "manuale non indicato" : Name) + (Page is null ? "" : ", " + PageLabel);

    /// <summary>"X (SIGLA), p. N": per le righe che dicono già la lingua del manuale.</summary>
    public string Short() => Name + (Page is null ? "" : ", " + Page);
}

/// <summary>Provenienza di un testo: lingua vera, manuale e pagina, edizione, origine del testo.</summary>
public sealed record Provenance(
    string Language, TranslationState State, BookRef Ref, string? Edition, string Origin, bool? Reviewed,
    string? MachineLabel = null, string? Also = null, string? Note = null)
{
    public string Format()
    {
        var sb = new StringBuilder();
        sb.Append("Lingua: ").Append(Language).Append(" | Stato: ").AppendLine(State switch
        {
            TranslationState.Full => "tradotto",
            TranslationState.Partial => "parzialmente tradotto",
            TranslationState.Machine => "TRADUZIONE AUTOMATICA",
            TranslationState.Undetermined => "lingua del testo non determinata",
            _ => "testo inglese",
        });
        sb.Append(Ref.Header()).Append(" | Edizione: ").AppendLine(Edition ?? "non indicata");
        sb.Append("Origine del testo: ").Append(Origin);
        if (Reviewed is not null) sb.Append(Reviewed.Value ? " (rivisto)" : " (non rivisto)");
        if (Also is not null) sb.AppendLine().Append(Also);
        if (Note is not null) sb.AppendLine().Append("Nota: ").Append(Note);
        return sb.ToString();
    }
}

/// <summary>
/// Decide quale testo mostrare e da dove viene. Valgono per primi i campi espliciti dello schema (language, text_origin,
/// book_id, page_printed_en, book_id_it, page_printed_it); dove mancano si usano i campi storici.
/// </summary>
public static partial class ProvenanceBuilder
{
    private const string Srd = "SRD";

    public static (string Text, Provenance Prov) Resolve(DataStore store, Entry e, string lang) =>
        lang == "it" ? store.ItalianCache.GetOrAdd(e, x => ResolveItalian(store, x)) : ResolveEnglish(store, e);

    private static (string, Provenance) ResolveEnglish(DataStore store, Entry e, string? note = null)
    {
        var (book, citation) = EnglishRef(store, e);
        return (e.TextEn, new Provenance("en", TranslationState.None, book, Edition(e), EnglishOrigin(e), null, Also: Citation(citation), Note: note));
    }

    private static (string, Provenance) ResolveItalian(DataStore store, Entry e)
    {
        var (enRef, citation) = EnglishRef(store, e);
        var text = e.TextIt is { } t && !SameText(t, e.TextEn) ? t : null;
        var lang = text is null ? null : TrueLanguage(text, e.It!);
        var isMachine = IsMachine(e.It);

        if (text is not null && lang == "it" && isMachine) return Machine(e, e.It!, text, enRef, citation);
        if (text is not null && lang == "it")
        {
            var partial = LanguageDetector.HasBlockIn(text, "en");
            return (text, new Provenance("it", partial ? TranslationState.Partial : TranslationState.Full, ItalianRef(store, e, enRef), Edition(e),
                ItalianOrigin(e.It!), e.It.Bool("reviewed"), Also: Join(EnglishLine(enRef), Citation(citation)),
                Note: partial ? "alcune parti del testo sono ancora in inglese" : null));
        }

        if (e.Machine is { } m && e.TextMachine is { } mt && !SameText(mt, e.TextEn) && TrueLanguage(mt, m) == "it")
            return Machine(e, m, mt, enRef, citation);

        var also = Join(isMachine ? null : ItalianLine(store, e), Citation(citation));
        if (text is not null && lang is null)
            return (text, new Provenance("non determinata", TranslationState.Undetermined, enRef, Edition(e), "origine non verificata", e.It.Bool("reviewed"), Also: also));
        if (text is not null && HasTranslatedLines(text, e.TextEn))
            return (text, new Provenance("en", TranslationState.Partial, enRef, Edition(e),
                EnglishOrigin(e) + (LanguageDetector.HasBlockIn(text, "it") ? $", con alcune parti in italiano ({ItalianOrigin(e.It!)})" : ", con alcune parti tradotte di origine non verificata"), null, Also: also,
                Note: "testo in inglese: sono tradotte solo alcune parti"));
        return (e.TextEn, new Provenance("en", TranslationState.None, enRef, Edition(e), EnglishOrigin(e), null, Also: also,
            Note: "traduzione italiana non disponibile, testo in inglese"));
    }

    private static (string, Provenance) Machine(Entry e, JsonObject o, string text, BookRef enRef, BookRef? citation)
    {
        var details = string.Join(", ", new[] { o.Str("translation_model") is { } m ? $"modello {m}" : null, o.Str("translation_date") is { } d ? $"del {d}" : null }.OfType<string>());
        var label = $"*** TRADUZIONE AUTOMATICA dall'inglese{(details.Length > 0 ? $" ({details})" : "")}: non è il testo di un manuale italiano ***";
        // mai una pagina italiana: il testo non viene da un manuale italiano
        return (text, new Provenance("it", TranslationState.Machine, enRef, Edition(e), "TRADUZIONE AUTOMATICA dall'inglese", o.Bool("reviewed"),
            MachineLabel: label, Also: Citation(citation)));
    }

    // ---------- lingua e origine ----------

    /// <summary>
    /// Lingua del testo: "en" se è dichiarato inglese o se risulta inglese. Dichiararlo italiano non basta, se il testo non lo è.
    /// </summary>
    private static string? TrueLanguage(string text, JsonObject o)
    {
        var declared = o.Str("language")?.ToLowerInvariant();
        if (declared == "en") return "en";
        return LanguageDetector.Detect(text) ?? (declared == "it" ? "it" : null);
    }

    internal static bool IsMachine(JsonObject? o) =>
        o.Str("text_origin") is { } origin ? origin == "machine_from_en" : o.Str("translation_source") == "auto";

    private static string ItalianOrigin(JsonObject o) => o.Str("text_origin") switch
    {
        "official_it" => "testo ufficiale italiano",
        "community" => "traduzione della comunità, approvata su Crowdin",
        _ => o.Str("translation_source") switch
        {
            "ocr" => "OCR di un manuale italiano, non confrontato con il testo ufficiale: origine non verificata",
            "pdf" => "estratto da un PDF italiano: origine non verificata",
            "manual" => "traduzione inserita a mano: origine non verificata",
            { } other => $"{other}: origine non verificata",
            _ => "traduzione italiana di origine non verificata",
        },
    };

    private static string EnglishOrigin(Entry e) => e.En.Str("text_origin") switch
    {
        "official_en" => "testo ufficiale inglese",
        "community" => "testo inglese della comunità",
        { } => "testo inglese di origine non verificata" + Site(e),
        _ => "testo inglese" + Site(e),
    };

    private static string Site(Entry e) => e.En.Str("source_site") is { } s ? $" ({s})" : "";

    /// <summary>Edizione della voce; l'SRD del progetto è quello della 3.5.</summary>
    public static string? Edition(Entry e) => e.Edition ?? (e.En.Str("source") == Srd || e.En.Str("book_id") == Srd ? "3.5" : null);

    // ---------- manuale e pagina ----------

    /// <summary>
    /// Manuale e pagina inglesi, dallo stesso gruppo di campi; per l'SRD mai una pagina. Citation è il manuale di cui
    /// il dato storico riporta una pagina per una voce presa dall'SRD.
    /// </summary>
    public static (BookRef Ref, BookRef? Citation) EnglishRef(DataStore store, Entry e)
    {
        var en = e.En;
        if (en.Str("book_id") is { } explicitId)
        {
            var id = store.BookId(explicitId) ?? explicitId;
            var page = id == Srd ? null : Page("p.", en.Str("page_printed_en") ?? en.Str("page_printed"));
            return (new BookRef(BookName(store, id, "name_en") ?? id, id, page, "en"), null);
        }

        BookRef? named = null;
        if (en.Str("source_book") is { } sourceBook)
            named = new BookRef(sourceBook, store.FindBookId(sourceBook), Page("p.", en.Str("source_page")), "en");
        else if (en.Str("manual_name") is { } manual)
            named = new BookRef(manual, store.FindBookId(manual), EnglishReference(en.Str("reference")), "en");

        var sourceId = en.Str("source") is { } s ? store.BookId(s) : null; // i siti (dndtools...) non sono manuali
        if (sourceId == Srd)
            return (new BookRef(BookName(store, Srd, "name_en"), Srd, null, "en"), named is { BookId: not Srd } ? named : null);
        if (named is not null) return (named.BookId == Srd ? named with { Page = null } : named, null);
        return (new BookRef(sourceId is null ? null : BookName(store, sourceId, "name_en") ?? sourceId, sourceId, null, "en"), null);
    }

    /// <summary>Manuale e pagina italiani scritti nei campi espliciti dell'overlay.</summary>
    private static BookRef? ExplicitItalianRef(DataStore store, JsonObject? it)
    {
        if (it is null || IsMachine(it)) return null;
        // nomi senza lingua (book_id, page_printed): valgono solo se l'overlay si dichiara italiano
        var generic = it.Str("language") == "it";
        if ((it.Str("book_id_it") ?? (generic ? it.Str("book_id") : null)) is not { } raw) return null;
        var id = store.BookId(raw) ?? raw;
        var page = id == Srd ? null : Page("pag.", it.Str("page_printed_it") ?? (generic ? it.Str("page_printed") : null));
        return new BookRef(BookName(store, id, "name_it") ?? BookName(store, id, "name_en") ?? id, id, page, "it");
    }

    /// <summary>Senza campi espliciti: il manuale della voce inglese col nome italiano, mai la pagina.</summary>
    private static BookRef ItalianRef(DataStore store, Entry e, BookRef enRef) =>
        ExplicitItalianRef(store, e.It)
        ?? (enRef.BookId is { } id
            ? new BookRef(BookName(store, id, "name_it") ?? enRef.Book, id, null, "it")
            : new BookRef(e.It.Str("manual_name") ?? e.It.Str("source_book") ?? enRef.Book, null, null, "it"));

    private static string? ItalianLine(DataStore store, Entry e) =>
        ExplicitItalianRef(store, e.It) is { } r ? "Riferimento italiano: " + r.Short() : null;

    private static string? EnglishLine(BookRef r) => r is { Book: not null, Page: not null } ? "Riferimento inglese: " + r.Short() : null;

    private static string? Citation(BookRef? r) => r?.Book is null ? null : "Citato anche in: " + r.Inline();

    private static string? Join(params string?[] lines) =>
        string.Join(Environment.NewLine, lines.OfType<string>()) is { Length: > 0 } s ? s : null;

    private static string? Page(string prefix, string? number) => number is null ? null : $"{prefix} {number}";

    /// <summary>Nei dati inglesi "p. N" è una pagina; "pag. N" è un residuo italiano e non si usa.</summary>
    private static string? EnglishReference(string? reference) =>
        reference is not null && EnglishPage().IsMatch(reference) ? reference : null;

    public static string? BookName(DataStore store, string? bookId, string field) =>
        bookId is not null && store.Sources.TryGetValue(bookId, out var s) ? s.Str(field) : null;

    // ---------- confronto dei testi ----------

    private static bool SameText(string a, string b) =>
        string.Equals(Whitespace().Replace(DataStore.Fold(a), " ").Trim(), Whitespace().Replace(DataStore.Fold(b), " ").Trim(), StringComparison.Ordinal);

    /// <summary>Vero se l'overlay ha righe nuove che non sono inglesi (titoli, celle, frasi italiane).</summary>
    private static bool HasTranslatedLines(string text, string english)
    {
        var known = english.Split('\n').Select(l => l.Trim()).ToHashSet();
        return text.Split('\n').Any(l => !known.Contains(l.Trim()) && l.Any(char.IsLetter) && LanguageDetector.Detect(l) != "en")
            || text.Split('\n').Any(l => !known.Contains(l.Trim()) && l.Contains(':') && LanguageDetector.Detect(l[..l.IndexOf(':')]) != "en");
    }

    [GeneratedRegex(@"^pp?\. ?\d+(-\d+)?$")] private static partial Regex EnglishPage();
    [GeneratedRegex(@"\s+")] private static partial Regex Whitespace();
}
