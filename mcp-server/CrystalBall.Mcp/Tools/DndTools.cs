using System.ComponentModel;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using CrystalBall.Mcp.Data;
using ModelContextProtocol.Server;

namespace CrystalBall.Mcp.Tools;

/// <summary>Strumenti di consultazione D&amp;D 3.5, tutti in sola lettura. Ogni risposta riporta la provenienza.</summary>
[McpServerToolType]
public static partial class DndTools
{
    [McpServerTool(Name = "cerca", ReadOnly = true, Idempotent = true)]
    [Description("Cerca voci di D&D 3.5 (incantesimi, talenti, classi, razze, abilità, mostri, equipaggiamento, regole) per nome o testo, " +
                 "in italiano o in inglese: 'palla di fuoco' e 'fireball' trovano la stessa voce. Restituisce un elenco con categoria, slug, " +
                 "nomi EN/IT, manuale, pagina ed edizione. Per il testo completo usa leggi_voce.")]
    public static string Cerca(
        DataStore store, LexicalIndex index,
        [Description("Testo da cercare (nome o parole del testo), in italiano o inglese")] string? query,
        [Description("Filtro categoria: spells/incantesimi, feats/talenti, classes/classi, races/razze, skills/abilità, monsters/mostri, equipment/equipaggiamento, rules/regole")] string? categoria = null,
        [Description("Filtro edizione: 3.0, 3.5 o \"non indicata\"")] string? edizione = null,
        [Description("Filtro manuale: sigla (es. PH, SpC, CAr) o parte del nome EN/IT")] string? manuale = null,
        [Description("Numero massimo di risultati (1-50)")] int limite = 10)
    {
        if (string.IsNullOrWhiteSpace(query)) return "Errore: indicare il testo da cercare (query).";
        if (query.Length > LexicalIndex.MaxQueryLength) return $"Errore: la ricerca è troppo lunga, al massimo {LexicalIndex.MaxQueryLength} caratteri.";
        string? cat = null;
        if (!string.IsNullOrWhiteSpace(categoria) && (cat = NormalizeCategory(categoria)) is null) return UnknownCategory(categoria);
        var wanted = EditionFilter(edizione);
        if (wanted is null) return $"Errore: edizione sconosciuta '{edizione}'. Valori: 3.0, 3.5, non indicata.";
        manuale = string.IsNullOrWhiteSpace(manuale) ? null : manuale.Trim();
        limite = Math.Clamp(limite, 1, 50);
        bool Matches(Entry e) => (cat is null || e.Category == cat) && (manuale is null || MatchesBook(store, e, manuale));

        var hits = index.Search(query, e => MatchesEdition(e, wanted) && Matches(e), limite).ToList();
        var note = "";
        if (wanted.Length > 0 && !wanted.Contains(NoEdition) &&
            index.Search(query, e => ProvenanceBuilder.Edition(e) is null && Matches(e), int.MaxValue).Count() is > 0 and var excluded)
            note = $"Nota: {DataStore.Plural(excluded, "voce senza edizione indicata esclusa", "voci senza edizione indicata escluse")} dal filtro " +
                   $"(per cercarle: edizione \"{NoEdition}\").\n";
        if (hits.Count == 0)
            return (LexicalIndex.Tokens(query).Any()
                ? $"Nessun risultato per '{query}'."
                : $"Nessun risultato per '{query}': contiene solo parole troppo comuni, indicare una parola più precisa.") + (note.Length > 0 ? "\n" + note : "");

        var sb = new StringBuilder($"{DataStore.Plural(hits.Count, "risultato", "risultati")} per '{query}':\n").Append(note);
        foreach (var (e, score) in hits)
        {
            var (book, _) = ProvenanceBuilder.EnglishRef(store, e);
            sb.Append($"- [{e.Category}] {e.Slug}: {e.NameEn}");
            if (e.NameIt is { } it && it != e.NameEn) sb.Append($" / {it}{MachineName(e)}");
            sb.Append($" - {book.Inline()}");
            sb.Append(ProvenanceBuilder.Edition(e) is { } ed ? $", ed. {ed}" : ", edizione non indicata");
            sb.Append($" (punteggio {score:0.0})\n");
        }
        return sb.ToString();
    }

    [McpServerTool(Name = "leggi_voce", ReadOnly = true, Idempotent = true)]
    [Description("Testo completo di una voce, in italiano se esiste una traduzione, altrimenti in inglese (detto esplicitamente). " +
                 "Riporta sempre la provenienza: manuale, pagina nella lingua del testo, edizione e origine del testo " +
                 "(manuale ufficiale, SRD italiano, traduzione non tracciata, traduzione automatica, testo inglese).")]
    public static string LeggiVoce(
        DataStore store,
        [Description("Categoria della voce (come in cerca)")] string? categoria,
        [Description("Slug della voce, come restituito da cerca (es. fireball)")] string? slug,
        [Description("Lingua preferita: it o en")] string? lingua = "it",
        [Description("Lunghezza massima del testo restituito, in caratteri")] int max_caratteri = 8000)
    {
        if (string.IsNullOrWhiteSpace(categoria)) return "Errore: indicare la categoria della voce.";
        if (string.IsNullOrWhiteSpace(slug)) return "Errore: indicare lo slug della voce (lo restituisce cerca).";
        var cat = NormalizeCategory(categoria);
        if (cat is null) return UnknownCategory(categoria);
        var e = store.Get(cat, slug.Trim());
        if (e is null) return $"Errore: nessuna voce '{slug}' in {cat}. Usa cerca per trovare lo slug.";
        var lang = lingua?.Trim().ToLowerInvariant() == "en" ? "en" : "it";
        var (text, prov) = ProvenanceBuilder.Resolve(store, e, lang);
        max_caratteri = Math.Clamp(max_caratteri, 200, 50000);

        var sb = new StringBuilder();
        if (prov.MachineLabel is not null) sb.AppendLine(prov.MachineLabel);
        sb.AppendLine($"# {(lang == "it" && e.NameIt is { } n ? n : e.NameEn)}" + (e.NameIt is { } ni && ni != e.NameEn ? $" ({(lang == "it" ? e.NameEn : ni)}){MachineName(e)}" : ""));
        sb.AppendLine($"Categoria: {DataStore.CategoryNamesIt[cat]} ({cat}) | Slug: {e.Slug}");
        sb.AppendLine(prov.Format());
        if (e.SameSlug.Count > 0)
            sb.AppendLine($"ATTENZIONE: lo slug '{e.Slug}' è usato da voci diverse ({string.Join("; ", e.SameSlug.Prepend(e).Select(x => x.NameEn))}): " +
                          "qui c'è la prima, e la traduzione può contenere parti dell'altra.");
        var overlay = lang != "it" ? null : prov.State == TranslationState.Machine && !ProvenanceBuilder.IsMachine(e.It) ? e.Machine : e.It;
        foreach (var (label, value) in cat == "equipment" ? ItemFields(e.En, overlay) : StatFields(cat).Select(f => (f, Value(f, e.En, overlay))))
            if (value is not null) sb.AppendLine($"{label}: {value}");
        sb.AppendLine();
        sb.AppendLine(text.Length > max_caratteri ? text[..max_caratteri] + "\n[...testo troncato]" : text);
        return sb.ToString();
    }

    [McpServerTool(Name = "leggi_pagina", ReadOnly = true, Idempotent = true)]
    [Description("Testo di una pagina di un manuale come è stata letta (OCR delle scansioni italiane o testo dei PDF inglesi), " +
                 "con il numero di pagina stampato, lo stato della lettura (letta, rivista_auto, verificata, problema, sconosciuto), " +
                 "l'edizione e l'origine. Dice se il numero di pagina non è verificato.")]
    public static string LeggiPagina(
        DataStore store,
        [Description("Sigla del manuale (es. PH, CAr, SpC): vedi elenca_manuali")] string? manuale,
        [Description("Numero di pagina: un numero (41) o, per i numeri romani, un testo (\"xii\")")] JsonElement pagina,
        [Description("Lingua del testo: it (manuali italiani) o en (manuali inglesi)")] string? lingua = "it",
        [Description("Tipo di numero: stampato (quello sul libro) o pdf (indice della pagina nel PDF, da 0)")] string? numero = "stampato") =>
        LeggiPagina(store, manuale, pagina.ValueKind is JsonValueKind.Number or JsonValueKind.String ? pagina.ToString() : null, lingua, numero);

    internal static string LeggiPagina(DataStore store, string? manuale, string? pagina, string? lingua = "it", string? numero = "stampato")
    {
        if (string.IsNullOrWhiteSpace(manuale)) return "Errore: indicare la sigla del manuale (vedi elenca_manuali).";
        if (DataStore.NormalizePageNumber(pagina) is not { } wanted) return "Errore: indicare il numero di pagina.";
        var lang = lingua?.Trim().ToLowerInvariant() == "en" ? "en" : "it";
        var byPdf = numero?.Trim().ToLowerInvariant() == "pdf";
        var pages = store.Pages.Where(p => p.Language == lang && p.BookId.Equals(manuale.Trim(), StringComparison.OrdinalIgnoreCase)).ToList();
        if (pages.Count == 0)
            return $"Nessuna pagina letta per il manuale '{manuale}' in lingua {lang}. Manuali con pagine: " +
                   string.Join(", ", store.Pages.Where(p => p.Language == lang).Select(p => p.BookId).Distinct().Order());
        var found = pages.Where(p => byPdf ? p.PagePdf.ToString() == wanted : p.PagePrinted == wanted)
            .OrderByDescending(p => p.PrintedVerified).ThenBy(p => p.Status == "problema").ThenBy(p => p.PagePdf).ToList();
        if (found.Count == 0)
            return $"Pagina {wanted} ({(byPdf ? "indice PDF" : "numero stampato")}) non trovata per {manuale} ({lang}). " +
                   $"Pagine disponibili: {pages.Count}.";
        var page = found[0];
        var book = ProvenanceBuilder.BookName(store, page.BookId, lang == "it" ? "name_it" : "name_en") ?? page.BookId;
        var sb = new StringBuilder();
        if (page.TextOrigin == "machine_from_en") sb.AppendLine("*** TRADUZIONE AUTOMATICA dall'inglese: non è il testo di un manuale italiano ***");
        sb.AppendLine($"# {book} ({page.BookId}), pagina stampata {page.PagePrinted ?? "sconosciuta"} (indice PDF {page.PagePdf})");
        sb.AppendLine($"Lingua: {lang} | Edizione: {page.Edition ?? "non indicata"} | Origine: {PageOrigin(page)}");
        sb.AppendLine($"Lettura: {page.Model ?? "strumento non indicato"} | Stato: {page.Status ?? "sconosciuto"} | File: {page.File}");
        if (page.Status == "problema") sb.AppendLine("ATTENZIONE: la lettura di questa pagina ha un problema segnalato, il testo può essere sbagliato.");
        if (page.PagePrinted is not null && !page.PrintedVerified) sb.AppendLine("Avviso: numero di pagina non verificato.");
        if (page.PrintedNote is not null) sb.AppendLine($"Avviso: {page.PrintedNote} come numero di pagina.");
        if (lang == "it" && page.Language == "it" && LanguageDetector.Detect(page.Text) == "en") sb.AppendLine("Avviso: il testo risulta in inglese, anche se il file lo dichiara italiano.");
        if (found.Count > 1)
            sb.AppendLine($"Avviso: più pagine con lo stesso numero; non mostrate: {string.Join(", ", found.Skip(1).Select(p => $"indice PDF {p.PagePdf} ({p.File})"))}.");
        return sb.AppendLine().Append(page.Text).ToString();
    }

    private static string PageOrigin(BookPage p) => p.TextOrigin switch
    {
        "official_it" => "testo ufficiale italiano" + (p.IsOcr ? ", letto con OCR" : ""),
        "official_en" => "testo ufficiale inglese" + (p.IsOcr ? ", letto con OCR" : ""),
        "machine_from_en" => "TRADUZIONE AUTOMATICA dall'inglese",
        "community" => "traduzione della comunità",
        _ => p.IsOcr ? "OCR della scansione di un manuale" : "testo estratto dal PDF di un manuale",
    };

    [McpServerTool(Name = "elenca_manuali", ReadOnly = true, Idempotent = true)]
    [Description("Elenco dei manuali conosciuti con sigla, nome inglese e italiano, numero di voci per manuale e pagine lette disponibili.")]
    public static string ElencaManuali(DataStore store)
    {
        var counts = store.ByCategory.Values.SelectMany(l => l)
            .GroupBy(e => ProvenanceBuilder.EnglishRef(store, e).Ref.BookId ?? "")
            .ToDictionary(g => g.Key, g => g.Count());
        var pages = store.Pages.GroupBy(p => (store.BookId(p.BookId) ?? p.BookId, p.Language)).ToDictionary(g => g.Key, g => g.Count());
        var sb = new StringBuilder($"{store.Sources.Count} manuali:\n");
        foreach (var (id, s) in store.Sources.OrderBy(kv => kv.Key, StringComparer.OrdinalIgnoreCase))
        {
            sb.Append($"- {id}: {s.Str("name_en") ?? "nome inglese non indicato"} / {s.Str("name_it") ?? "nome italiano non indicato"} - voci: {counts.GetValueOrDefault(id)}");
            foreach (var lang in new[] { "it", "en" })
                if (pages.TryGetValue((id, lang), out var n)) sb.Append($", pagine lette {lang}: {n}");
            sb.AppendLine();
        }
        return sb.ToString();
    }

    [McpServerTool(Name = "stato_traduzioni", ReadOnly = true, Idempotent = true)]
    [Description("Quante voci hanno un testo italiano diverso dall'inglese, per categoria e per origine della traduzione.")]
    public static string StatoTraduzioni(
        DataStore store,
        [Description("Categoria (facoltativa); senza, tutte")] string? categoria = null)
    {
        var only = string.IsNullOrWhiteSpace(categoria) ? null : NormalizeCategory(categoria);
        if (only is null && !string.IsNullOrWhiteSpace(categoria)) return UnknownCategory(categoria);
        return store.StatusCache.GetOrAdd(only ?? "", _ => BuildStatus(store, only is null ? DataStore.Categories : [only]));
    }

    private static string BuildStatus(DataStore store, string[] cats)
    {
        var sb = new StringBuilder("Testo italiano per categoria (\"tradotte\" = testo riconosciuto come italiano in ogni sua parte):\n");
        foreach (var cat in cats)
        {
            if (!store.ByCategory.TryGetValue(cat, out var list)) continue;
            var resolved = list.Select(e => ProvenanceBuilder.Resolve(store, e, "it").Prov).ToList();
            int Count(TranslationState st) => resolved.Count(p => p.State == st);
            var it = Count(TranslationState.Full);
            sb.Append($"- {cat}: {it}/{list.Count} tradotte ({(list.Count == 0 ? 0 : 100.0 * it / list.Count):0}%), ");
            sb.Append(DataStore.Plural(Count(TranslationState.Partial), "parzialmente tradotta", "parzialmente tradotte"));
            sb.Append($", {Count(TranslationState.Machine)} con TRADUZIONE AUTOMATICA, {Count(TranslationState.None)} solo in inglese");
            if (Count(TranslationState.Undetermined) is > 0 and var u) sb.Append($", {u} di lingua non determinata");
            sb.AppendLine();
            foreach (var g in resolved.Where(p => p.State == TranslationState.Full).GroupBy(p => p.Origin).OrderByDescending(g => g.Count()))
                sb.AppendLine($"    {g.Key}: {g.Count()}");
        }
        return sb.ToString();
    }

    // ---------- supporto ----------

    internal static string? NormalizeCategory(string c)
    {
        var f = DataStore.Fold(c.Trim());
        foreach (var cat in DataStore.Categories)
            if (f == cat || f == DataStore.Fold(DataStore.CategoryNamesIt[cat]) || f + "s" == cat) return cat;
        return Singulars.GetValueOrDefault(f);
    }

    private static readonly Dictionary<string, string> Singulars = new()
    {
        ["incantesimo"] = "spells", ["talento"] = "feats", ["classe"] = "classes", ["class"] = "classes", ["razza"] = "races",
        ["mostro"] = "monsters", ["oggetto"] = "equipment", ["oggetti"] = "equipment", ["regola"] = "rules",
    };

    private static string UnknownCategory(string c) => $"Errore: categoria sconosciuta '{c}'. Valori: {string.Join(", ", DataStore.Categories)}.";

    private const string NoEdition = "non indicata";

    /// <summary>Edizioni chieste; lista vuota = nessun filtro; null = valore non riconosciuto.</summary>
    private static string[]? EditionFilter(string? s)
    {
        if (string.IsNullOrWhiteSpace(s)) return [];
        if (s.Trim().Equals(NoEdition, StringComparison.OrdinalIgnoreCase)) return [NoEdition];
        var found = Editions(s);
        return found.Length > 0 ? found : null;
    }

    private static bool MatchesEdition(Entry e, string[] wanted) =>
        wanted.Length == 0 || (ProvenanceBuilder.Edition(e) is { } ed ? Editions(ed).Intersect(wanted).Any() : wanted.Contains(NoEdition));

    /// <summary>Le edizioni nominate in un testo: "3.0, 3.5" = due; accetta anche "3,5", "v3.5", "3.5e".</summary>
    private static string[] Editions(string s) => [.. EditionNumber().Matches(s).Select(m => m.Value.Replace(',', '.')).Distinct()];

    [GeneratedRegex(@"(?<!\d)3[.,][05](?!\d)")] private static partial Regex EditionNumber();

    private static string MachineName(Entry e) => e.NameItIsMachine ? " (nome da TRADUZIONE AUTOMATICA)" : "";

    private static bool MatchesBook(DataStore store, Entry e, string q)
    {
        var (book, citation) = ProvenanceBuilder.EnglishRef(store, e);
        // se la voce ha un manuale suo, la sigla in "source" non conta: può essere ambigua (SC)
        var id = book.BookId ?? (book.Book is null ? e.En.Str("source") : null);
        if (id is not null && id.Equals(q.Trim(), StringComparison.OrdinalIgnoreCase)) return true;
        var f = DataStore.Fold(q.Trim());
        if (f.Length < 3) return false;
        string?[] names = [book.Book, citation?.Book,
            ProvenanceBuilder.BookName(store, book.BookId, "name_en"), ProvenanceBuilder.BookName(store, book.BookId, "name_it")];
        return names.Any(n => n is not null && DataStore.Fold(n).Contains(f));
    }

    /// <summary>Valore di una statistica: in italiano, con l'inglese tra parentesi, se l'overlay la traduce.</summary>
    private static string? Value(string field, JsonObject en, JsonObject? overlay)
    {
        string? e = Text(en, field), it = Text(overlay, field);
        return it is null || it == e ? e : e is null ? it : $"{it} ({e})";
    }

    private static string? Text(JsonObject? o, string field) => o?[field] is JsonArray a
        ? string.Join(", ", a.OfType<JsonValue>().Select(v => v.ToString().Trim()).Where(s => s.Length > 0)) is { Length: > 0 } list ? list : null
        : o.Str(field)?.ReplaceLineEndings(", ");

    private static readonly HashSet<string> NotItemFields = ["name", "slug", "source", "desc_html", "alt_name", "edition", "reference", "manual_name",
        "source_book", "source_page", "source_url", "source_site", "language", "text_origin", "book_id", "page_printed_en", "page_pdf_en"];

    private static readonly Dictionary<string, string> ItemLabels = new()
    {
        ["_category"] = "Categoria dell'oggetto", ["Cost"] = "Costo", ["Dmg (S)"] = "Danni (taglia Piccola)", ["Dmg (M)"] = "Danni (taglia Media)",
        ["Critical"] = "Critico", ["Range Increment"] = "Incremento di gittata", ["Weight"] = "Peso", ["Type"] = "Tipo di danno", ["Speed (30 ft.)"] = "Velocità (base 9 m)", ["Speed (20 ft.)"] = "Velocità (base 6 m)",
        ["Group"] = "Gruppo", ["Subgroup"] = "Sottogruppo", ["Notes"] = "Note", ["Armor/Shield Bonus"] = "Bonus di armatura o scudo",
        ["Maximum Dex Bonus"] = "Bonus massimo di Destrezza", ["Armor Check Penalty"] = "Penalità di armatura alla prova",
        ["Arcane Spell Failure Chance"] = "Probabilità di fallimento degli incantesimi arcani",
    };

    /// <summary>Campi propri di un oggetto: tutti, tranne quelli che ripetono il nome. Le cifre in coda al nome del campo sono note a piè di tabella.</summary>
    private static IEnumerable<(string, string?)> ItemFields(JsonObject en, JsonObject? overlay)
    {
        var name = en.Str("name");
        foreach (var (key, _) in en)
        {
            if (NotItemFields.Contains(key) || Text(en, key) is not { } v || v == name) continue;
            var clean = key.TrimEnd('0', '1', '2', '3', '4', '5', '6', '7', '8', '9');
            yield return (ItemLabels.GetValueOrDefault(clean, clean.Length == 0 ? key : clean), Value(key, en, overlay));
        }
    }

    private static string[] StatFields(string cat) => cat switch
    {
        "spells" => ["school", "subschool", "descriptor", "level", "components", "casting_time", "range", "target_area_effect", "duration", "saving_throw", "spell_resistance"],
        "feats" => ["type", "prerequisites"],
        "classes" => ["hit_die", "alignment", "skill_points", "class_skills", "is_prestige"],
        "races" => ["size", "speed", "space", "reach", "ability_adjustments", "level_adjustment", "traits"],
        "skills" => ["key_ability", "trained_only", "armor_check_penalty", "prerequisites"],
        "monsters" => ["type", "challenge_rating", "hit_dice", "initiative", "speed", "armor_class", "base_attack_grapple", "attack", "full_attack",
            "space_reach", "special_attacks", "special_qualities", "saves", "abilities", "skills", "feats", "alignment", "environment", "organization",
            "treasure", "advancement", "level_adjustment"],
        _ => [],
    };
}
