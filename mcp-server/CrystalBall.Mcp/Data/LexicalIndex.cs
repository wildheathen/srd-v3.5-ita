using System.Text.RegularExpressions;

namespace CrystalBall.Mcp.Data;

/// <summary>
/// Ricerca lessicale in memoria su nomi (EN e IT, peso alto) e testi (EN e IT), con alias bilingui:
/// "fireball" e "palla di fuoco" trovano la stessa voce. Punteggio BM25 semplificato.
/// </summary>
public sealed partial class LexicalIndex
{
    private sealed record Doc(Entry Entry, string[] NameTokens, Dictionary<string, int> BodyTf, int BodyLen, string NameFolded);

    public const int MaxQueryLength = 500;

    private readonly List<Doc> _docs = [];
    private readonly Dictionary<string, int> _df = new();
    private readonly double _avgLen;

    public LexicalIndex(DataStore store)
    {
        foreach (var list in store.ByCategory.Values)
            foreach (var e in list)
            {
                var names = $"{e.NameEn} {e.NameIt} {e.En.Str("alt_name")}";
                var body = Tokens($"{e.TextEn} {e.TextIt} {e.TextMachine}").ToList();
                var tf = new Dictionary<string, int>();
                foreach (var t in body) tf[t] = tf.GetValueOrDefault(t) + 1;
                foreach (var t in tf.Keys.Concat(Tokens(names)).Distinct()) _df[t] = _df.GetValueOrDefault(t) + 1;
                _docs.Add(new Doc(e, Tokens(names).ToArray(), tf, body.Count,
                    DataStore.Fold(e.NameEn) + "|" + DataStore.Fold(e.NameIt ?? "")));
            }
        _avgLen = _docs.Count == 0 ? 1 : _docs.Average(d => d.BodyLen);
    }

    public int Count => _docs.Count;

    public IEnumerable<(Entry Entry, double Score)> Search(string query, Func<Entry, bool>? filter = null, int limit = 10)
    {
        if (query.Length > MaxQueryLength) query = query[..MaxQueryLength];
        var q = Tokens(query).Distinct().ToArray();
        var qFolded = DataStore.Fold(query.Trim());
        if (q.Length == 0) // solo parole comuni: si accetta il nome esatto
            return qFolded.Length == 0 ? [] : _docs.Where(d => d.NameFolded.Split('|').Contains(qFolded) && (filter is null || filter(d.Entry)))
                .Select(d => (d.Entry, 100.0)).Take(limit);
        double n = _docs.Count;
        var results = new List<(Entry, double)>();
        foreach (var d in _docs)
        {
            if (filter is not null && !filter(d.Entry)) continue;
            double score = 0;
            foreach (var t in q)
            {
                if (!_df.TryGetValue(t, out var df)) continue;
                var idf = Math.Log(1 + (n - df + 0.5) / (df + 0.5));
                if (d.NameTokens.Contains(t)) score += 3 * idf;
                if (d.BodyTf.TryGetValue(t, out var f))
                    score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * d.BodyLen / _avgLen));
            }
            if (score <= 0) continue;
            // nome esatto (EN o IT): in cima
            if (d.NameFolded.Split('|').Contains(qFolded)) score += 100;
            else if (qFolded.Length > 3 && d.NameFolded.Contains(qFolded)) score += 10;
            results.Add((d.Entry, score));
        }
        return results.OrderByDescending(r => r.Item2).Take(limit);
    }

    private static readonly HashSet<string> Stop = ["the", "of", "a", "an", "and", "or", "to", "in", "is", "for", "on", "with", "by",
        "il", "lo", "la", "i", "gli", "le", "di", "da", "del", "della", "dei", "delle", "e", "o", "un", "una", "che", "per", "con", "in", "su", "a", "al", "alla"];

    public static IEnumerable<string> Tokens(string s) =>
        Word().Matches(DataStore.Fold(s)).Select(m => m.Value).Where(t => t.Length > 1 && !Stop.Contains(t));

    [GeneratedRegex(@"[a-z0-9]+")] private static partial Regex Word();
}
