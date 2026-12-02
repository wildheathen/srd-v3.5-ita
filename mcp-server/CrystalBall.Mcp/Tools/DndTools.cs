using System.ComponentModel;
using System.Text;
using CrystalBall.Mcp.Data;
using ModelContextProtocol.Server;

namespace CrystalBall.Mcp.Tools;

/// <summary>Strumenti di consultazione D&amp;D 3.5, tutti in sola lettura. Ogni risposta riporta la provenienza.</summary>
[McpServerToolType]
public static class DndTools
{
    [McpServerTool(Name = "cerca", ReadOnly = true, Idempotent = true)]
    [Description("Cerca voci di D&D 3.5 (incantesimi, talenti, classi, razze, abilità, mostri, equipaggiamento, regole) per nome o testo, " +
                 "in italiano o in inglese: 'palla di fuoco' e 'fireball' trovano la stessa voce. Restituisce un elenco con categoria, slug, " +
                 "nomi EN/IT, manuale, pagina ed edizione. Per il testo completo usa leggi_voce.")]
    public static string Cerca(
        DataStore store, LexicalIndex index,
        [Description("Testo da cercare (nome o parole del testo), in italiano o inglese")] string query,
        [Description("Filtro categoria: spells/incantesimi, feats/talenti, classes/classi, races/razze, skills/abilità, monsters/mostri, equipment/equipaggiamento, rules/regole")] string? categoria = null,
        [Description("Filtro edizione: 3.0 o 3.5")] string? edizione = null,
        [Description("Filtro manuale: sigla (es. PH, SpC, CAr) o parte del nome EN/IT")] string? manuale = null,
        [Description("Numero massimo di risultati (1-50)")] int limite = 10)
    {
        string? cat = null;
        if (!string.IsNullOrWhiteSpace(categoria) && (cat = NormalizeCategory(categoria)) is null)
            return $"Errore: categoria sconosciuta '{categoria}'. Valori: {string.Join(", ", DataStore.Categories)}.";
        limite = Math.Clamp(limite, 1, 50);
        var hits = index.Search(query, e =>
            (cat is null || e.Category == cat) &&
            (edizione is null || ProvenanceBuilder.Edition(e) == edizione.Trim()) &&
            (manuale is null || MatchesBook(store, e, manuale)), limite).ToList();
        if (hits.Count == 0) return $"Nessun risultato per '{query}'.";

        var sb = new StringBuilder($"{hits.Count} risultati per '{query}':\n");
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
        [Description("Categoria della voce (come in cerca)")] string categoria,
        [Description("Slug della voce, come restituito da cerca (es. fireball)")] string slug,
        [Description("Lingua preferita: it o en")] string lingua = "it",
        [Description("Lunghezza massima del testo restituito, in caratteri")] int max_caratteri = 8000)
    {
        var cat = NormalizeCategory(categoria);
        if (cat is null) return $"Errore: categoria sconosciuta '{categoria}'.";
        var e = store.Get(cat, slug.Trim());
        if (e is null) return $"Errore: nessuna voce '{slug}' in {cat}. Usa cerca per trovare lo slug.";
        var lang = lingua.Trim().ToLowerInvariant() == "en" ? "en" : "it";
        var (text, prov) = ProvenanceBuilder.Resolve(store, e, lang);
        max_caratteri = Math.Clamp(max_caratteri, 200, 50000);

        var sb = new StringBuilder();
        if (prov.MachineLabel is not null) sb.AppendLine(prov.MachineLabel);
        sb.AppendLine($"# {(lang == "it" && e.NameIt is { } n ? n : e.NameEn)}" + (e.NameIt is { } ni && ni != e.NameEn ? $" ({(lang == "it" ? e.NameEn : ni)}){MachineName(e)}" : ""));
        sb.AppendLine($"Categoria: {DataStore.CategoryNamesIt[cat]} ({cat}) | Slug: {e.Slug}");
        sb.AppendLine(prov.Format());
        foreach (var f in StatFields(cat))
            if (e.En.Str(f) is { Length: > 0 } v) sb.AppendLine($"{f}: {v}");
        sb.AppendLine();
        sb.AppendLine(text.Length > max_caratteri ? text[..max_caratteri] + "\n[...testo troncato]" : text);
        return sb.ToString();
    }

    [McpServerTool(Name = "leggi_pagina", ReadOnly = true, Idempotent = true)]
    [Description("Testo di una pagina di un manuale come è stata letta (OCR delle scansioni italiane o testo dei PDF inglesi), " +
                 "con il numero di pagina stampato e lo stato della lettura (letta, problema, verificata).")]
    public static string LeggiPagina(
        DataStore store,
        [Description("Sigla del manuale (es. PH, CAr, SpC): vedi elenca_manuali")] string manuale,
        [Description("Numero di pagina")] int pagina,
        [Description("Lingua del testo: it (manuali italiani) o en (manuali inglesi)")] string lingua = "it",
        [Description("Tipo di numero: stampato (quello sul libro) o pdf (indice della pagina nel PDF, da 0)")] string numero = "stampato")
    {
        var lang = lingua.Trim().ToLowerInvariant() == "en" ? "en" : "it";
        var byPdf = numero.Trim().ToLowerInvariant() == "pdf";
        var pages = store.Pages.Where(p => p.Language == lang && p.BookId.Equals(manuale.Trim(), StringComparison.OrdinalIgnoreCase)).ToList();
        if (pages.Count == 0)
            return $"Nessuna pagina letta per il manuale '{manuale}' in lingua {lang}. Manuali con pagine: " +
                   string.Join(", ", store.Pages.Where(p => p.Language == lang).Select(p => p.BookId).Distinct().Order());
        var page = byPdf ? pages.FirstOrDefault(p => p.PagePdf == pagina)
                         : pages.FirstOrDefault(p => p.PagePrinted == pagina.ToString());
        if (page is null)
            return $"Pagina {pagina} ({(byPdf ? "indice PDF" : "numero stampato")}) non trovata per {manuale} ({lang}). " +
                   $"Pagine disponibili: {pages.Count}.";
        var book = ProvenanceBuilder.BookName(store, page.BookId, lang == "it" ? "name_it" : "name_en") ?? page.BookId;
        return $"# {book} ({page.BookId}), pagina stampata {page.PagePrinted ?? "sconosciuta"} (indice PDF {page.PagePdf})\n" +
               $"Lingua: {lang} | Lettura: {page.Model ?? "?"} | Stato: {page.Status ?? "letta"} | File: {page.File}\n\n{page.Text}";
    }

    [McpServerTool(Name = "elenca_manuali", ReadOnly = true, Idempotent = true)]
    [Description("Elenco dei manuali conosciuti con sigla, nome inglese e italiano, numero di voci per manuale e pagine lette disponibili.")]
    public static string ElencaManuali(DataStore store)
    {
        var counts = store.ByCategory.Values.SelectMany(l => l)
            .GroupBy(e => ProvenanceBuilder.EnglishRef(store, e).Ref.BookId ?? "")
            .ToDictionary(g => g.Key, g => g.Count(), StringComparer.OrdinalIgnoreCase);
        var pages = store.Pages.GroupBy(p => (p.BookId, p.Language)).ToDictionary(g => g.Key, g => g.Count());
        var sb = new StringBuilder($"{store.Sources.Count} manuali:\n");
        foreach (var (id, s) in store.Sources.OrderBy(kv => kv.Key))
        {
            sb.Append($"- {id}: {s.Str("name_en")} / {s.Str("name_it")} - voci: {counts.GetValueOrDefault(id)}");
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
        var cats = categoria is null ? DataStore.Categories : NormalizeCategory(categoria) is { } c ? [c] : [];
        if (cats.Length == 0) return $"Errore: categoria sconosciuta '{categoria}'.";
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
        return null;
    }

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

    private static string[] StatFields(string cat) => cat switch
    {
        "spells" => ["school", "subschool", "descriptor", "level", "components", "casting_time", "range", "target_area_effect", "duration", "saving_throw", "spell_resistance"],
        "feats" => ["type", "prerequisites"],
        "classes" => ["hit_die", "alignment", "skill_points", "is_prestige"],
        "races" => ["size", "speed", "ability_adjustments", "level_adjustment"],
        "skills" => ["key_ability", "trained_only", "armor_check_penalty"],
        "monsters" => ["type", "challenge_rating", "hit_dice", "armor_class", "alignment", "environment"],
        _ => [],
    };
}
