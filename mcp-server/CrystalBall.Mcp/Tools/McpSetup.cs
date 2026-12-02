using System.Text.Json;
using CrystalBall.Mcp.Data;
using ModelContextProtocol.Protocol;
using ModelContextProtocol.Server;

namespace Microsoft.Extensions.DependencyInjection;

/// <summary>Registrazione di dati e strumenti, uguale per stdio e HTTP.</summary>
public static class McpSetup
{
    public static IMcpServerBuilder AddCrystalBall(this IServiceCollection services, DataStore store, LexicalIndex index, string? instructions) =>
        services.AddSingleton(store).AddSingleton(index)
            .AddMcpServer(o => o.ServerInstructions = instructions)
            .WithToolsFromAssembly(typeof(McpSetup).Assembly)
            .WithRequestFilters(f => f.AddCallToolFilter(next => async (ctx, ct) =>
            {
                if (ctx.MatchedPrimitive is McpServerTool tool && MissingArguments(tool, ctx.Params?.Arguments) is { Length: > 0 } missing)
                    return Error($"Errore: indicare {string.Join(", ", missing)} per lo strumento {tool.ProtocolTool.Name}.");
                try
                {
                    return await next(ctx, ct);
                }
                catch (Exception ex) when (ex is JsonException or ArgumentException or InvalidOperationException or FormatException)
                {
                    Console.Error.WriteLine($"Errore in {ctx.Params?.Name}: {ex}");
                    return Error($"Errore: argomenti non validi per lo strumento {ctx.Params?.Name}: controllare i tipi dei valori.");
                }
            }));

    private static string[] MissingArguments(McpServerTool tool, IDictionary<string, JsonElement>? given) =>
        tool.ProtocolTool.InputSchema.TryGetProperty("required", out var required) && required.ValueKind == JsonValueKind.Array
            ? [.. required.EnumerateArray().Select(r => r.GetString()!).Where(n => given is null || !given.ContainsKey(n))] : [];

    private static CallToolResult Error(string message) => new() { IsError = true, Content = [new TextContentBlock { Text = message }] };
}
