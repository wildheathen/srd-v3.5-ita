using System.Net;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Threading.RateLimiting;
using CrystalBall.Mcp.Data;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.HttpOverrides;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Primitives;
using IPNetwork = System.Net.IPNetwork;

namespace CrystalBall.Mcp.Http;

/// <summary>Opzioni della modalità HTTP, da argomenti e variabili d'ambiente (vedi README).</summary>
public sealed record HttpServerOptions
{
    public string Url { get; init; } = "http://127.0.0.1:5006";
    public string? Token { get; init; }

    /// <summary>Richieste al minuto per indirizzo; 0 = nessun limite, valore negativo = impostazione non valida.</summary>
    public int RatePerMinute { get; init; } = 60;

    /// <summary>Indirizzi o reti dei proxy di cui ci si fida per X-Forwarded-For. Vuoto: l'intestazione si ignora.</summary>
    public string[] TrustedProxies { get; init; } = [];

    /// <summary>Nomi host ammessi oltre a quelli locali. "*.dominio" ammette i sottodomini, "*" qualsiasi host.</summary>
    public string[] AllowedHosts { get; init; } = [];

    /// <summary>Permette di ascoltare fuori da localhost senza token.</summary>
    public bool AllowNoToken { get; init; }

    public static HttpServerOptions From(string[] args, Func<string, string?> env)
    {
        var i = Array.IndexOf(args, "--url");
        var rate = env("CB_RATE_LIMIT");
        return new HttpServerOptions
        {
            Url = (i >= 0 && i + 1 < args.Length ? args[i + 1] : null) ?? NotEmpty(env("CB_HTTP_URL")) ?? "http://127.0.0.1:5006",
            Token = NotEmpty(env("CB_HTTP_TOKEN")),
            RatePerMinute = string.IsNullOrWhiteSpace(rate) ? 60 : int.TryParse(rate, out var r) ? r : -1,
            TrustedProxies = Split(env("CB_TRUSTED_PROXIES")),
            AllowedHosts = Split(env("CB_ALLOWED_HOSTS")),
            AllowNoToken = args.Contains("--senza-token") || env("CB_ALLOW_NO_TOKEN") == "1",
        };
    }

    /// <summary>Motivo per cui il server non deve partire, o null se è tutto a posto.</summary>
    public string? Validate()
    {
        if (RatePerMinute < 0) return "CB_RATE_LIMIT non valido: indicare un numero intero, 0 per nessun limite.";
        foreach (var p in TrustedProxies)
            if (!IPAddress.TryParse(p, out _) && !IPNetwork.TryParse(p, out _))
                return $"CB_TRUSTED_PROXIES non valido: '{p}' non è un indirizzo IP né una rete (esempi: 127.0.0.1, 10.0.0.0/8).";
        foreach (var url in Urls)
        {
            string host;
            try { host = BindingAddress.Parse(url).Host; }
            catch (FormatException) { return $"Indirizzo di ascolto non valido (--url o CB_HTTP_URL): '{url}'."; }
            if (Token is null && !AllowNoToken && !IsLocal(host))
                return $"L'indirizzo '{url}' è raggiungibile da altri dispositivi e CB_HTTP_TOKEN non è impostato: il server non parte. " +
                       "Impostare un token oppure, sapendo che chiunque lo raggiunga potrà usarlo, aggiungere --senza-token (o CB_ALLOW_NO_TOKEN=1).";
        }
        return null;
    }

    internal string[] Urls => Split(Url, ';');

    /// <summary>Host ammessi: quelli locali, quelli scritti negli indirizzi di ascolto e quelli configurati.</summary>
    internal IList<StringSegment> AllHosts =>
        [.. new[] { "localhost", "127.0.0.1", "[::1]" }
            .Concat(Urls.Select(u => BindingAddress.Parse(u).Host).Where(h => h is not ("+" or "*" or "0.0.0.0" or "[::]")))
            .Concat(AllowedHosts).Distinct(StringComparer.OrdinalIgnoreCase).Select(h => new StringSegment(h))];

    private static bool IsLocal(string host) =>
        host.Equals("localhost", StringComparison.OrdinalIgnoreCase) || (IPAddress.TryParse(host.Trim('[', ']'), out var ip) && IPAddress.IsLoopback(ip));

    private static string? NotEmpty(string? s) => string.IsNullOrWhiteSpace(s) ? null : s.Trim();

    private static string[] Split(string? s, params char[] separators) =>
        (s ?? "").Split(separators.Length > 0 ? separators : [',', ';', ' '], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
}

/// <summary>
/// Server HTTP per chi espone la propria istanza (per esempio dietro ngrok). Ordine dei controlli: indirizzo vero del client,
/// limite di richieste (contano anche quelle con token sbagliato), host e origine, dimensione, token. /healthz salta limite e token.
/// </summary>
public static class HttpServer
{
    public const int MaxBodyBytes = 64 * 1024;
    private static readonly PathString Health = "/healthz";

    public static WebApplication Build(DataStore store, LexicalIndex index, HttpServerOptions options, string? instructions = null)
    {
        var web = WebApplication.CreateBuilder();
        web.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = MaxBodyBytes);
        web.Services.AddCrystalBall(store, index, instructions).WithHttpTransport(o => o.Stateless = true);

        if (options.TrustedProxies.Length > 0)
            web.Services.Configure<ForwardedHeadersOptions>(o =>
            {
                o.ForwardedHeaders = ForwardedHeaders.XForwardedFor;
                o.ForwardLimit = null; // si risale finché l'indirizzo è di un proxy dichiarato
                o.KnownProxies.Clear();
                o.KnownIPNetworks.Clear();
                foreach (var p in options.TrustedProxies)
                    if (IPAddress.TryParse(p, out var ip)) o.KnownProxies.Add(ip);
                    else o.KnownIPNetworks.Add(IPNetwork.Parse(p));
            });

        web.Services.AddRateLimiter(o =>
        {
            o.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
            o.OnRejected = async (ctx, ct) =>
            {
                ctx.HttpContext.Response.Headers.RetryAfter = "60";
                await ctx.HttpContext.Response.WriteAsync("Troppe richieste, riprovare tra un minuto", ct);
            };
            // ASP.NET elimina da solo i contatori rimasti fermi: la memoria non cresce all'infinito
            o.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(ctx =>
                options.RatePerMinute == 0 || ctx.Request.Path.StartsWithSegments(Health)
                    ? RateLimitPartition.GetNoLimiter("")
                    : RateLimitPartition.GetFixedWindowLimiter(PartitionKey(ctx.Connection.RemoteIpAddress),
                        _ => new FixedWindowRateLimiterOptions { PermitLimit = options.RatePerMinute, Window = TimeSpan.FromMinutes(1) }));
        });

        var app = web.Build();
        if (options.TrustedProxies.Length > 0) app.UseForwardedHeaders();
        app.UseRateLimiter();

        var hosts = options.AllHosts;
        app.Use(async (ctx, next) =>
        {
            var origin = ctx.Request.Headers.Origin.ToString();
            if (!HostAllowed(ctx.Request.Host, hosts) ||
                (origin.Length > 0 && !(Uri.TryCreate(origin, UriKind.Absolute, out var u) && HostAllowed(new HostString(u.Host), hosts))))
                await Reject(ctx, StatusCodes.Status403Forbidden, "Host o origine non ammessi (vedere CB_ALLOWED_HOSTS)");
            else if (ctx.Request.ContentLength > MaxBodyBytes)
                await Reject(ctx, StatusCodes.Status413PayloadTooLarge, "Richiesta troppo grande: al massimo 64 KB");
            else if (options.Token is { } token && !ctx.Request.Path.StartsWithSegments(Health) && !HasToken(ctx.Request, token))
            {
                ctx.Response.Headers.WWWAuthenticate = "Bearer";
                await Reject(ctx, StatusCodes.Status401Unauthorized, "Token mancante o non valido");
            }
            else
                await next(ctx);
        });

        app.MapGet(Health, () => Results.Ok(new { ok = true, voci = index.Count, pagine = store.Pages.Count }));
        app.MapMcp("/mcp");
        foreach (var url in options.Urls) app.Urls.Add(url);
        return app;
    }

    /// <summary>Chiave del limite: indirizzo IPv4, o rete /64 per IPv6 (un solo utente ne possiede una intera).</summary>
    internal static string PartitionKey(IPAddress? address)
    {
        if (address is null) return "?";
        if (address.IsIPv4MappedToIPv6) address = address.MapToIPv4();
        return address.AddressFamily == AddressFamily.InterNetworkV6 ? Convert.ToHexString(address.GetAddressBytes().AsSpan(0, 8)) : address.ToString();
    }

    private static bool HostAllowed(HostString host, IList<StringSegment> allowed) =>
        allowed.Any(a => a == "*") || (host.HasValue && HostString.MatchesAny(host.Host, allowed));

    private static bool HasToken(HttpRequest request, string token)
    {
        var auth = request.Headers.Authorization.ToString();
        var given = auth.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) ? auth[7..].Trim() : "";
        return CryptographicOperations.FixedTimeEquals(SHA256.HashData(Encoding.UTF8.GetBytes(given)), SHA256.HashData(Encoding.UTF8.GetBytes(token)));
    }

    private static Task Reject(HttpContext ctx, int status, string message)
    {
        ctx.Response.StatusCode = status;
        return ctx.Response.WriteAsync(message);
    }
}
