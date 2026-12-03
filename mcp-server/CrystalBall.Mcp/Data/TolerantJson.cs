using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace CrystalBall.Mcp.Data;

/// <summary>
/// Lettura dei JSON che non si ferma davanti a un file anomalo: chiavi doppie (vale l'ultima), Unicode spezzato
/// (sostituito con U+FFFD), tipi inattesi. Un file illeggibile dà null e un avviso.
/// </summary>
internal static partial class TolerantJson
{
    /// <summary>Contenuto del file, o null (con avviso) se non si riesce a leggerlo.</summary>
    public static JsonNode? ReadFile(string path, string displayName, Action<string> warn)
    {
        try
        {
            var text = File.ReadAllText(path);
            if (text.Contains("\\ud", StringComparison.OrdinalIgnoreCase))
            {
                var broken = false;
                text = SurrogateEscapes().Replace(text, m =>
                {
                    if (!m.Groups["lone"].Success) return m.Value;
                    broken = true;
                    return "\\ufffd";
                });
                if (broken) warn($"{displayName}: caratteri Unicode spezzati, sostituiti");
            }
            using var doc = JsonDocument.Parse(text);
            var duplicates = new SortedSet<string>(StringComparer.Ordinal);
            var node = Convert(doc.RootElement, duplicates);
            if (duplicates.Count > 0) warn($"{displayName}: chiavi doppie nello stesso oggetto ({string.Join(", ", duplicates)}), vale l'ultima");
            return node;
        }
        catch (Exception ex) when (ex is JsonException or IOException or UnauthorizedAccessException or InvalidOperationException or ArgumentException)
        {
            warn($"{displayName}: file ignorato, non leggibile ({ex.Message})");
            return null;
        }
    }

    private static JsonNode? Convert(JsonElement e, SortedSet<string> duplicates)
    {
        switch (e.ValueKind)
        {
            case JsonValueKind.Object:
                var o = new JsonObject();
                foreach (var p in e.EnumerateObject())
                {
                    if (o.ContainsKey(p.Name)) duplicates.Add(p.Name);
                    o[p.Name] = Convert(p.Value, duplicates);
                }
                return o;
            case JsonValueKind.Array:
                var a = new JsonArray();
                foreach (var x in e.EnumerateArray()) a.Add(Convert(x, duplicates));
                return a;
            case JsonValueKind.Null or JsonValueKind.Undefined:
                return null;
            case JsonValueKind.String:
                return JsonValue.Create(e.GetString());
            default:
                return JsonValue.Create(e.Clone());
        }
    }

    /// <summary>Valore come testo: stringhe, numeri e booleani. null se manca, è vuoto o è un oggetto o una lista.</summary>
    public static string? Str(this JsonObject? o, string key)
    {
        if (o is null || !o.TryGetPropertyValue(key, out var n) || n is not JsonValue v) return null;
        var s = v.ToString().Trim();
        return s.Length == 0 ? null : s;
    }

    /// <summary>Numero intero: accetta 41, 41.0 e "41".</summary>
    public static int? Int(this JsonObject? o, string key) =>
        double.TryParse(o.Str(key), NumberStyles.Float, CultureInfo.InvariantCulture, out var d) && d == Math.Floor(d) && Math.Abs(d) < int.MaxValue
            ? (int)d : null;

    /// <summary>Vero o falso, anche scritto come testo. null se manca o non si capisce.</summary>
    public static bool? Bool(this JsonObject? o, string key) => bool.TryParse(o.Str(key), out var b) ? b : null;

    // barra doppia | coppia valida | metà di coppia rimasta sola
    [GeneratedRegex(@"\\\\|\\u[dD][89abAB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2}|(?<lone>\\u[dD][89a-fA-F][0-9a-fA-F]{2})")]
    private static partial Regex SurrogateEscapes();
}
