using System.Text.RegularExpressions;

namespace CrystalBall.Mcp.Data;

/// <summary>
/// Riconosce la lingua prevalente di un testo contando le parole comuni italiane e inglesi.
/// Le parole che esistono in entrambe le lingue (come "per", "come", "a", "i", "in") non si contano.
/// </summary>
public static partial class LanguageDetector
{
    private static readonly HashSet<string> Italian = ["il", "lo", "gli", "le", "la", "un", "una", "uno", "di", "del", "dello", "della", "dei", "degli",
        "delle", "che", "non", "sono", "è", "nel", "nella", "nei", "nelle", "al", "alla", "alle", "ai", "dal", "dalla", "si", "questo", "questa", "può",
        "possono", "ogni", "con", "ed", "ma", "suo", "sua", "se", "viene", "anche", "su", "sul", "sulla", "da", "tutti", "tutte", "essere"];

    private static readonly HashSet<string> English = ["the", "of", "and", "to", "is", "that", "with", "for", "are", "this", "can", "by", "from", "you",
        "your", "it", "its", "if", "or", "an", "be", "on", "at", "not", "which", "each", "as", "but", "has", "have", "when", "all", "any", "was", "will",
        "their", "his", "her", "gains", "gain"];

    /// <summary>"it", "en" o null se non ci sono parole comuni o sono in parità.</summary>
    public static string? Detect(string text)
    {
        var (it, en) = Count(text);
        return it == en ? null : it > en ? "it" : "en";
    }

    /// <summary>Vero se almeno un paragrafo del testo è chiaramente nella lingua indicata.</summary>
    public static bool HasBlockIn(string text, string lang) => text.Split('\n').Any(line =>
    {
        var (it, en) = Count(line);
        var (wanted, other) = lang == "it" ? (it, en) : (en, it);
        return wanted >= 3 && wanted > 2 * other;
    });

    private static (int It, int En) Count(string text)
    {
        int it = 0, en = 0;
        foreach (var m in Words().EnumerateMatches(text))
        {
            if (m.Length > 8) continue;
            var w = text.Substring(m.Index, m.Length).ToLowerInvariant();
            if (Italian.Contains(w)) it++;
            else if (English.Contains(w)) en++;
        }
        return (it, en);
    }

    [GeneratedRegex(@"\p{L}+")] private static partial Regex Words();
}
