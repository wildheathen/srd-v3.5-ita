using CrystalBall.Mcp.Data;

namespace Microsoft.Extensions.DependencyInjection;

/// <summary>Registrazione di dati e strumenti, uguale per stdio e HTTP.</summary>
public static class McpSetup
{
    public static IMcpServerBuilder AddCrystalBall(this IServiceCollection services, DataStore store, LexicalIndex index, string? instructions) =>
        services.AddSingleton(store).AddSingleton(index)
            .AddMcpServer(o => o.ServerInstructions = instructions)
            .WithToolsFromAssembly(typeof(McpSetup).Assembly);
}
