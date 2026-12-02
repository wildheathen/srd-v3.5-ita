using System.Net;
using System.Net.Http.Headers;
using System.Text;
using CrystalBall.Mcp.Data;
using CrystalBall.Mcp.Http;
using CrystalBall.Mcp.Tools;
using Microsoft.AspNetCore.Builder;
using Xunit;

namespace CrystalBall.Mcp.Tests;

/// <summary>Punti 11, 12 e 13: limite di richieste, dimensioni massime, host ammessi. Server vero su una porta locale libera.</summary>
public class HttpTests
{
    private const string Call = """{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca","arguments":{"query":"fireball"}}}""";

    private sealed class Server : IAsyncDisposable
    {
        private readonly TempData _data = new TempData().Write("spells.json", """[{"slug":"fireball","name":"Fireball","desc_html":"x"}]""");
        private WebApplication _app = null!;
        public HttpClient Client { get; private set; } = null!;

        public static async Task<Server> Start(HttpServerOptions options)
        {
            var s = new Server();
            var store = s._data.Store();
            s._app = HttpServer.Build(store, new LexicalIndex(store), options with { Url = "http://127.0.0.1:0" });
            await s._app.StartAsync();
            s.Client = new HttpClient { BaseAddress = new Uri(s._app.Urls.First()) };
            return s;
        }

        public Task<HttpResponseMessage> Post(string body = Call, Action<HttpRequestMessage>? setup = null, bool chunked = false)
        {
            var r = new HttpRequestMessage(HttpMethod.Post, "/mcp") { Content = new StringContent(body, Encoding.UTF8, "application/json") };
            r.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            r.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("text/event-stream"));
            if (chunked) { r.Headers.TransferEncodingChunked = true; r.Content.Headers.ContentLength = null; }
            setup?.Invoke(r);
            return Client.SendAsync(r);
        }

        public async ValueTask DisposeAsync()
        {
            Client.Dispose();
            await _app.DisposeAsync();
            _data.Dispose();
        }
    }

    private static readonly HttpServerOptions Open = new() { RatePerMinute = 0 };

    [Fact]
    public async Task Una_chiamata_normale_funziona()
    {
        await using var s = await Server.Start(Open with { Token = "segreto" });
        var r = await s.Post(setup: m => m.Headers.Authorization = new("Bearer", "segreto"));
        Assert.Equal(HttpStatusCode.OK, r.StatusCode);
        Assert.Contains("fireball", await r.Content.ReadAsStringAsync());
    }

    // ---------- punto 11 ----------

    [Fact]
    public async Task Anche_i_token_sbagliati_consumano_il_limite()
    {
        await using var s = await Server.Start(Open with { Token = "segreto", RatePerMinute = 2 });
        Assert.Equal(HttpStatusCode.Unauthorized, (await s.Post()).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await s.Post()).StatusCode);
        var r = await s.Post();
        Assert.Equal(HttpStatusCode.TooManyRequests, r.StatusCode);
        Assert.NotNull(r.Headers.RetryAfter);
    }

    [Fact]
    public async Task X_Forwarded_For_non_creduto_da_proxy_non_dichiarati()
    {
        await using var s = await Server.Start(Open with { RatePerMinute = 2 });
        for (var i = 1; i <= 2; i++) Assert.Equal(HttpStatusCode.OK, (await s.Post(setup: m => m.Headers.Add("X-Forwarded-For", $"203.0.113.{i}"))).StatusCode);
        Assert.Equal(HttpStatusCode.TooManyRequests, (await s.Post(setup: m => m.Headers.Add("X-Forwarded-For", "203.0.113.9"))).StatusCode);
    }

    [Theory]
    [InlineData("127.0.0.1")]
    [InlineData("127.0.0.0/8")]
    public async Task X_Forwarded_For_creduto_dai_proxy_dichiarati(string proxy)
    {
        await using var s = await Server.Start(Open with { RatePerMinute = 1, TrustedProxies = [proxy] });
        Assert.Equal(HttpStatusCode.OK, (await s.Post(setup: m => m.Headers.Add("X-Forwarded-For", "203.0.113.1"))).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await s.Post(setup: m => m.Headers.Add("X-Forwarded-For", "203.0.113.2"))).StatusCode);
        Assert.Equal(HttpStatusCode.TooManyRequests, (await s.Post(setup: m => m.Headers.Add("X-Forwarded-For", "203.0.113.1"))).StatusCode);
        // il primo valore lo scrive il client: conta solo quello aggiunto dal proxy
        Assert.Equal(HttpStatusCode.TooManyRequests, (await s.Post(setup: m => m.Headers.Add("X-Forwarded-For", "198.51.100.7, 203.0.113.1"))).StatusCode);
    }

    [Fact]
    public async Task Healthz_resta_senza_token_e_senza_limite()
    {
        await using var s = await Server.Start(Open with { Token = "segreto", RatePerMinute = 1 });
        for (var i = 0; i < 3; i++) Assert.Equal(HttpStatusCode.OK, (await s.Client.GetAsync("/healthz")).StatusCode);
    }

    [Fact]
    public void Indirizzi_ipv6_della_stessa_rete_contano_insieme()
    {
        Assert.Equal(HttpServer.PartitionKey(IPAddress.Parse("2001:db8:1:2::1")), HttpServer.PartitionKey(IPAddress.Parse("2001:db8:1:2:ffff::9")));
        Assert.NotEqual(HttpServer.PartitionKey(IPAddress.Parse("2001:db8:1:2::1")), HttpServer.PartitionKey(IPAddress.Parse("2001:db8:1:3::1")));
        Assert.Equal(HttpServer.PartitionKey(IPAddress.Parse("10.0.0.1")), HttpServer.PartitionKey(IPAddress.Parse("::ffff:10.0.0.1")));
    }

    // ---------- punto 12 ----------

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Corpo_oltre_64_KB_rifiutato(bool chunked)
    {
        await using var s = await Server.Start(Open);
        var r = await s.Post(Call.Replace("fireball", new string('a', 70_000)), chunked: chunked);
        Assert.Equal(HttpStatusCode.RequestEntityTooLarge, r.StatusCode);
    }

    [Fact]
    public void Query_oltre_500_caratteri_rifiutata()
    {
        using var d = new TempData();
        var s = d.Store();
        var i = new LexicalIndex(s);
        Assert.StartsWith("Errore", DndTools.Cerca(s, i, new string('a', 501)));
        Assert.StartsWith("Nessun risultato", DndTools.Cerca(s, i, new string('a', 500)));
    }

    // ---------- punto 13 ----------

    [Fact]
    public async Task Host_non_ammesso_rifiutato()
    {
        await using var s = await Server.Start(Open);
        Assert.Equal(HttpStatusCode.Forbidden, (await s.Post(setup: m => m.Headers.Host = "evil.example")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await s.Post(setup: m => m.Headers.Host = "localhost")).StatusCode);
    }

    [Theory]
    [InlineData("https://evil.example", HttpStatusCode.Forbidden)]
    [InlineData("null", HttpStatusCode.Forbidden)]
    [InlineData("http://localhost:3000", HttpStatusCode.OK)]
    public async Task Origin_controllato(string origin, HttpStatusCode expected)
    {
        await using var s = await Server.Start(Open);
        Assert.Equal(expected, (await s.Post(setup: m => m.Headers.Add("Origin", origin))).StatusCode);
    }

    [Theory]
    [InlineData("mio.ngrok-free.app")]
    [InlineData("*.ngrok-free.app")]
    [InlineData("*")]
    public async Task Host_aggiunto_ammesso(string allowed)
    {
        await using var s = await Server.Start(Open with { AllowedHosts = [allowed] });
        Assert.Equal(HttpStatusCode.OK, (await s.Post(setup: m => m.Headers.Host = "mio.ngrok-free.app")).StatusCode);
    }

    [Theory]
    [InlineData("http://127.0.0.1:5006", true)]
    [InlineData("http://localhost:5006", true)]
    [InlineData("http://[::1]:5006", true)]
    [InlineData("http://0.0.0.0:5006", false)]
    [InlineData("http://[::]:5006", false)]
    [InlineData("http://+:5006", false)]
    [InlineData("http://*:5006", false)]
    [InlineData("http://192.168.1.2:5006", false)]
    [InlineData("http://127.0.0.1:5006;http://0.0.0.0:5007", false)]
    public void Senza_token_si_parte_solo_in_locale(string url, bool ok)
    {
        Assert.Equal(ok, new HttpServerOptions { Url = url }.Validate() is null);
        Assert.Null(new HttpServerOptions { Url = url, Token = "t" }.Validate());
        Assert.Null(new HttpServerOptions { Url = url, AllowNoToken = true }.Validate());
    }

    [Fact]
    public void Configurazione_sbagliata_spiegata()
    {
        Assert.Contains("CB_TRUSTED_PROXIES", new HttpServerOptions { TrustedProxies = ["boh"] }.Validate());
        Assert.Contains("--url", new HttpServerOptions { Url = "boh" }.Validate());
        Assert.Contains("CB_RATE_LIMIT", HttpServerOptions.From([], n => n == "CB_RATE_LIMIT" ? "tanti" : null).Validate());
    }

    [Fact]
    public void Opzioni_da_argomenti_e_variabili()
    {
        var env = new Dictionary<string, string> { ["CB_HTTP_TOKEN"] = "t", ["CB_RATE_LIMIT"] = "7", ["CB_TRUSTED_PROXIES"] = "127.0.0.1, ::1", ["CB_ALLOWED_HOSTS"] = "a.it;b.it", ["CB_ALLOW_NO_TOKEN"] = "1", ["CB_HTTP_URL"] = "http://x:1" };
        var o = HttpServerOptions.From(["--http", "--url", "http://localhost:9"], n => env.GetValueOrDefault(n));
        Assert.Equal(("http://localhost:9", "t", 7, true), (o.Url, o.Token, o.RatePerMinute, o.AllowNoToken));
        Assert.Equal(["127.0.0.1", "::1"], o.TrustedProxies);
        Assert.Equal(["a.it", "b.it"], o.AllowedHosts);
        Assert.True(HttpServerOptions.From(["--senza-token"], _ => null).AllowNoToken);
        Assert.Equal((60, "http://127.0.0.1:5006", false), (HttpServerOptions.From([], _ => null).RatePerMinute, HttpServerOptions.From([], _ => null).Url, HttpServerOptions.From([], _ => null).AllowNoToken));
    }
}
