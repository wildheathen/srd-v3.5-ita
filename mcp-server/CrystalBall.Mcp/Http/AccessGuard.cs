using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Http;

namespace CrystalBall.Mcp.Http;

/// <summary>
/// Protezione minima per chi espone la propria istanza in HTTP (per esempio dietro ngrok):
/// token Bearer facoltativo (CB_HTTP_TOKEN) e limite di richieste al minuto per indirizzo (CB_RATE_LIMIT, 0 = nessuno).
/// /healthz resta libero.
/// </summary>
public sealed class AccessGuard(string? token, int perMinute)
{
    private readonly ConcurrentDictionary<string, (long Minute, int Count)> _hits = new();

    public async Task Invoke(HttpContext ctx, Func<Task> next)
    {
        if (ctx.Request.Path.StartsWithSegments("/healthz")) { await next(); return; }

        if (!string.IsNullOrEmpty(token))
        {
            var auth = ctx.Request.Headers.Authorization.ToString();
            var given = auth.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) ? auth[7..].Trim() : "";
            if (!FixedTimeEquals(given, token))
            {
                ctx.Response.StatusCode = StatusCodes.Status401Unauthorized;
                ctx.Response.Headers.WWWAuthenticate = "Bearer";
                await ctx.Response.WriteAsync("Token mancante o non valido");
                return;
            }
        }

        if (perMinute > 0 && !Allow(ctx.Connection.RemoteIpAddress?.ToString() ?? "?"))
        {
            ctx.Response.StatusCode = StatusCodes.Status429TooManyRequests;
            ctx.Response.Headers.RetryAfter = "60";
            await ctx.Response.WriteAsync("Troppe richieste, riprova tra un minuto");
            return;
        }
        await next();
    }

    internal bool Allow(string key, long? nowMinute = null)
    {
        var minute = nowMinute ?? DateTimeOffset.UtcNow.ToUnixTimeSeconds() / 60;
        var entry = _hits.AddOrUpdate(key, (minute, 1), (_, old) => old.Minute == minute ? (minute, old.Count + 1) : (minute, 1));
        return entry.Count <= perMinute;
    }

    private static bool FixedTimeEquals(string a, string b) =>
        CryptographicOperations.FixedTimeEquals(SHA256.HashData(Encoding.UTF8.GetBytes(a)), SHA256.HashData(Encoding.UTF8.GetBytes(b)));
}
