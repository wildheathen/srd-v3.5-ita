using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Http;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

// Crystal Ball MCP: consultazione D&D 3.5 in sola lettura.
// Modalità:  (predefinita) stdio  |  --http [--url http://127.0.0.1:5006]
// Variabili: CB_DATA_PATH (cartella data/ del repo), CB_HTTP_URL, CB_HTTP_TOKEN, CB_RATE_LIMIT (richieste/minuto per IP).

var http = args.Contains("--http") || Environment.GetEnvironmentVariable("CB_HTTP_MODE") == "1";
var dataPath = ArgValue(args, "--data") ?? Environment.GetEnvironmentVariable("CB_DATA_PATH") ?? FindDataPath();
if (dataPath is null)
{
    Console.Error.WriteLine("Cartella dati non trovata: imposta CB_DATA_PATH sulla cartella data/ del repository o usa --data <percorso>.");
    return 1;
}

var store = new DataStore(dataPath);
var index = new LexicalIndex(store);
foreach (var w in store.Warnings.Take(50)) Console.Error.WriteLine($"AVVISO: {w}");
if (store.Warnings.Count > 50) Console.Error.WriteLine($"AVVISO: altri {store.Warnings.Count - 50} avvisi non mostrati");
Console.Error.WriteLine($"Crystal Ball MCP: {index.Count} voci, {store.Pages.Count} pagine, {store.Sources.Count} manuali da {dataPath}");

const string instructions =
    "Consultazione di Dungeons & Dragons 3.5 (SRD e manuali) in italiano e inglese. Usa 'cerca' per trovare una voce, " +
    "'leggi_voce' per il testo completo con la provenienza, 'leggi_pagina' per il testo di una pagina di un manuale. " +
    "Cita sempre manuale e pagina indicati nella provenienza e segnala quando il testo è una traduzione automatica o è in inglese.";

if (!http)
{
    // CreateEmptyApplicationBuilder: con stdio CreateApplicationBuilder può bloccarsi (come in Mago-mcp). Log solo su stderr.
    var builder = Host.CreateEmptyApplicationBuilder(settings: null);
    builder.Logging.AddConsole(o => o.LogToStandardErrorThreshold = LogLevel.Trace);
    builder.Services.AddSingleton(store).AddSingleton(index);
    builder.Services.AddMcpServer(o => o.ServerInstructions = instructions)
        .WithStdioServerTransport()
        .WithToolsFromAssembly();
    await builder.Build().RunAsync();
    return 0;
}

var url = ArgValue(args, "--url") ?? Environment.GetEnvironmentVariable("CB_HTTP_URL") ?? "http://127.0.0.1:5006";
var token = Environment.GetEnvironmentVariable("CB_HTTP_TOKEN");
var rate = int.TryParse(Environment.GetEnvironmentVariable("CB_RATE_LIMIT"), out var r) ? r : 60;
var web = WebApplication.CreateBuilder(args);
web.Services.AddSingleton(store).AddSingleton(index);
web.Services.AddMcpServer(o => o.ServerInstructions = instructions)
    .WithHttpTransport(o => o.Stateless = true)
    .WithToolsFromAssembly();
var app = web.Build();
var guard = new AccessGuard(token, rate);
app.Use((ctx, next) => guard.Invoke(ctx, () => next(ctx)));
app.MapGet("/healthz", () => Results.Ok(new { ok = true, voci = index.Count, pagine = store.Pages.Count }));
app.MapMcp("/mcp");
if (string.IsNullOrEmpty(token))
    Console.Error.WriteLine("ATTENZIONE: CB_HTTP_TOKEN non impostato, l'istanza HTTP è aperta a chiunque la raggiunga.");
Console.Error.WriteLine($"In ascolto su {url}/mcp (limite {rate} richieste/minuto per IP)");
await app.RunAsync(url);
return 0;

static string? ArgValue(string[] a, string name)
{
    var i = Array.IndexOf(a, name);
    return i >= 0 && i + 1 < a.Length ? a[i + 1] : null;
}

// Cerca la cartella data/ risalendo dalla cartella dell'eseguibile e da quella corrente (comodo con dotnet run dal repo).
static string? FindDataPath()
{
    foreach (var start in new[] { AppContext.BaseDirectory, Directory.GetCurrentDirectory() })
        for (var d = new DirectoryInfo(start); d is not null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "data", "spells.json"))) return Path.Combine(d.FullName, "data");
    return null;
}
