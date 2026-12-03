# Crystal Ball MCP

Connettore MCP (Model Context Protocol) per consultare D&D 3.5 da Claude Desktop, Claude Code e altri client MCP.
Legge i file JSON della cartella `data/` del repository e offre cinque strumenti in sola lettura: ricerca bilingue
(*fireball* e *palla di fuoco* trovano la stessa voce), testo delle voci e delle pagine lette, elenco dei manuali e
stato delle traduzioni. Il testo di una voce riporta la provenienza: manuale, pagina, edizione e origine del testo.

Non esiste un'istanza centrale: ognuno avvia la propria, sul proprio PC e con la propria copia dei dati.

- **stdio** (predefinita): il client avvia il programma da sé. Nessuna porta aperta.
- **HTTP** (facoltativa): per raggiungere la propria istanza da un altro dispositivo, dietro un tunnel e con un token.
  Vedere [docs/esporre-online.md](../docs/esporre-online.md).

## Requisiti

- `git`, per scaricare e aggiornare i dati.
- Una delle due:
  - **eseguibile autonomo**: sul PC che lo usa non serve .NET. Per crearlo serve invece l'SDK .NET 10;
  - **.NET 10**: SDK per compilare; per il solo avvio della versione non autonoma basta l'ASP.NET Core Runtime 10.

## Ottenere i dati

```bash
git clone https://github.com/wildheathen/srd-v3.5-ita.git
cd srd-v3.5-ita
```

Per aggiornare dati e programma, in seguito:

```bash
git pull
```

I dati sono letti all'avvio: dopo `git pull` riavviare il client (o il server HTTP). Se è cambiato anche il codice di
`mcp-server/`, ripetere la pubblicazione, con il client chiuso.

Il programma cerca la cartella `data/` in quest'ordine:

1. argomento `--data <percorso>`;
2. variabile d'ambiente `CB_DATA_PATH`;
3. ricerca automatica risalendo dalla cartella dell'eseguibile e poi da quella corrente.

Nelle configurazioni dei client conviene indicare sempre il percorso.

## Creare il programma

I comandi si lanciano dalla radice del repository.

Eseguibile autonomo a file singolo, in `mcp-server/artifacts/<sistema>/`:

```powershell
./mcp-server/publish.ps1                    # win-x64 e linux-x64
./mcp-server/publish.ps1 -Runtime win-x64   # solo Windows
```

```bash
./mcp-server/publish.sh                      # win-x64 e linux-x64
RUNTIMES=linux-x64 ./mcp-server/publish.sh   # solo Linux
```

La prima volta .NET scarica da NuGet i pacchetti necessari, compresi i runtime dei sistemi richiesti.

Versione che richiede .NET 10 sul PC:

```bash
dotnet publish mcp-server/CrystalBall.Mcp -c Release -o mcp-server/artifacts/net
```

In questo caso, nelle configurazioni qui sotto, il comando è `dotnet` e il primo argomento è il percorso di
`mcp-server/artifacts/net/crystal-ball-mcp.dll`. Nei client non usare `dotnet run`: i messaggi della compilazione
possono disturbare il protocollo.

## Claude Desktop (stdio)

Aprire il file di configurazione (Impostazioni, Sviluppatore, Modifica configurazione; su Windows è
`%APPDATA%\Claude\claude_desktop_config.json`, su macOS
`~/Library/Application Support/Claude/claude_desktop_config.json`), aggiungere il server e riavviare Claude Desktop.
Nei percorsi Windows le barre rovesciate vanno raddoppiate.

```json
{
  "mcpServers": {
    "crystal-ball": {
      "command": "C:\\percorso\\srd-v3.5-ita\\mcp-server\\artifacts\\win-x64\\crystal-ball-mcp.exe",
      "args": [],
      "env": {
        "CB_DATA_PATH": "C:\\percorso\\srd-v3.5-ita\\data"
      }
    }
  }
}
```

Con la versione che richiede .NET, al posto di `command` e `args`:

```json
"command": "dotnet",
"args": ["C:\\percorso\\srd-v3.5-ita\\mcp-server\\artifacts\\net\\crystal-ball-mcp.dll"]
```

## Claude Code (stdio)

Con il comando `claude mcp add` (`--scope user` rende il server disponibile in tutti i progetti):

```powershell
claude mcp add crystal-ball --scope user -e CB_DATA_PATH=C:\percorso\srd-v3.5-ita\data -- C:\percorso\srd-v3.5-ita\mcp-server\artifacts\win-x64\crystal-ball-mcp.exe
```

```bash
claude mcp add crystal-ball --scope user -e CB_DATA_PATH=/percorso/srd-v3.5-ita/data -- /percorso/srd-v3.5-ita/mcp-server/artifacts/linux-x64/crystal-ball-mcp
```

Per controllare: `claude mcp list`.

In alternativa, un file `.mcp.json` nella cartella del progetto in cui si lavora:

```json
{
  "mcpServers": {
    "crystal-ball": {
      "command": "C:\\percorso\\srd-v3.5-ita\\mcp-server\\artifacts\\win-x64\\crystal-ball-mcp.exe",
      "args": ["--data", "C:\\percorso\\srd-v3.5-ita\\data"],
      "env": {}
    }
  }
}
```

## Modalità HTTP

| Argomento | Variabile | Predefinito | Significato |
|---|---|---|---|
| `--http` | `CB_HTTP_MODE=1` | spento (stdio) | Avvia il server HTTP |
| `--url <indirizzo>` | `CB_HTTP_URL` | `http://127.0.0.1:5006` | Indirizzo di ascolto |
| `--data <percorso>` | `CB_DATA_PATH` | ricerca automatica | Cartella `data/` |
| | `CB_HTTP_TOKEN` | nessuno | Token richiesto nell'header `Authorization: Bearer` |
| | `CB_RATE_LIMIT` | `60` | Richieste al minuto per indirizzo IP, comprese quelle con token sbagliato; `0` toglie il limite |
| | `CB_ALLOWED_HOSTS` | solo quelli locali | Altri nomi host da accettare (header `Host` e `Origin`), separati da virgola. `*.dominio` ammette i sottodomini, `*` qualsiasi host |
| | `CB_TRUSTED_PROXIES` | nessuno | Indirizzi IP o reti (per esempio `127.0.0.1` o `10.0.0.0/8`) dei proxy di cui fidarsi per `X-Forwarded-For`, separati da virgola |
| `--senza-token` | `CB_ALLOW_NO_TOKEN=1` | spento | Permette di ascoltare fuori dal PC senza token (sconsigliato) |

Gli argomenti prevalgono sulle variabili.

| Endpoint | Cosa fa |
|---|---|
| `/mcp` | Protocollo MCP (Streamable HTTP, senza sessione) |
| `/healthz` | Controllo di salute: numero di voci e di pagine. Senza token e senza limite, ma solo per gli host ammessi |

Senza `CB_HTTP_TOKEN` il server parte solo se ascolta sul PC stesso (`127.0.0.1` o `localhost`) e avvisa nel log. Su
altri indirizzi (per esempio `0.0.0.0`) si rifiuta di partire, a meno di `--senza-token`.

Le richieste verso un host non ammesso ricevono 403. I nomi locali e quello scritto in `--url` sono sempre ammessi. Chi
usa un tunnel deve aggiungere il nome pubblico a `CB_ALLOWED_HOSTS`.

Limiti fissi: 64 KB per richiesta, 500 caratteri per ricerca.

Avvio (PowerShell):

```powershell
$env:CB_HTTP_TOKEN = 'un-token-lungo-e-casuale'
./mcp-server/artifacts/win-x64/crystal-ball-mcp.exe --http --data ./data
```

Avvio (bash):

```bash
CB_HTTP_TOKEN='un-token-lungo-e-casuale' ./mcp-server/artifacts/linux-x64/crystal-ball-mcp --http --data ./data
```

### Prova con curl

Da un terminale bash (su Windows, Git Bash):

```bash
curl http://127.0.0.1:5006/healthz

curl http://127.0.0.1:5006/mcp \
  -H "Authorization: Bearer un-token-lungo-e-casuale" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cerca","arguments":{"query":"palla di fuoco","limite":3}}}'
```

La risposta di `/mcp` arriva nel formato a eventi (`event: message`, poi `data: {...}`).

### Collegare un client in HTTP

Claude Code:

```bash
claude mcp add --transport http crystal-ball-remoto http://127.0.0.1:5006/mcp --header "Authorization: Bearer un-token-lungo-e-casuale"
```

Esempi di file in [examples/](examples/):

| File | Uso |
|---|---|
| `claude_desktop_config.stdio.json` | Claude Desktop, server locale |
| `claude_desktop_config.http.json` | Claude Desktop verso un'istanza HTTP, tramite il ponte `mcp-remote` (di terze parti: richiede Node.js, e `npx` lo scarica) |
| `claude_code.http.mcp.json` | `.mcp.json` di Claude Code verso un'istanza HTTP; il token si legge dalla variabile `CB_HTTP_TOKEN` |

## Strumenti

| Strumento | Cosa fa | Esempio di domanda |
|---|---|---|
| `cerca` | Cerca voci per nome o testo, in italiano o inglese, con filtri per categoria, edizione e manuale | "Quali incantesimi di fuoco ci sono nel Manuale del Giocatore?" |
| `leggi_voce` | Testo completo di una voce, in italiano se c'è, con la provenienza | "Che cosa fa palla di fuoco e a che pagina si trova?" |
| `leggi_pagina` | Testo di una pagina di un manuale, per le sole pagine presenti in `data/` | "Che cosa c'è nella pagina 10 del Perfetto Arcanista?" |
| `elenca_manuali` | Manuali conosciuti, con sigle, numero di voci e pagine lette | "Quali manuali conosci e con quali sigle?" |
| `stato_traduzioni` | Quante voci hanno un testo italiano e da quale origine | "Quanti incantesimi sono tradotti in italiano?" |

La traduzione italiana non copre tutte le voci: dove manca, il testo è in inglese e la risposta lo dice.

### Come leggere la provenienza

- **Lingua e Stato**: la lingua è quella vera del testo, riconosciuta dalle parole, non quella dichiarata dal file. Lo
  stato può essere `tradotto`, `parzialmente tradotto`, `testo inglese`, `TRADUZIONE AUTOMATICA` o
  `lingua del testo non determinata`.
- **Manuale e Pagina** vengono sempre dagli stessi campi. Le voci dell'SRD non hanno pagina. La pagina italiana si
  mostra solo se il file la dichiara (`book_id_it` e `page_printed_it`), mai per una traduzione automatica.
- **Riferimento inglese / Riferimento italiano**: dove si trova la voce nel manuale dell'altra lingua.
- **Origine del testo**: `non verificata` vuol dire che nel progetto non c'è la prova che sia il testo ufficiale.
- Le traduzioni automatiche (cartella `data/i18n/it-machine/` o `text_origin` uguale a `machine_from_en`) iniziano con
  `*** TRADUZIONE AUTOMATICA`.

### Filtri e numeri di pagina

- `edizione`: `3.0`, `3.5` o `non indicata`. Vuoto vuol dire nessun filtro. Una voce `3.0, 3.5` risponde a entrambe.
- `categoria`: in inglese o in italiano, anche al singolare (`incantesimo`, `mostro`).
- `pagina` in `leggi_pagina`: un numero (`41`) o, per i numeri romani, un testo (`"xii"`). Se il registro in
  `data/ocr-progress/` ha verificato il numero, vale quello. Altrimenti la risposta avvisa che non è verificato.

### Avvisi all'avvio

Un file anomalo non ferma il programma: viene saltato o letto in parte e il motivo compare su stderr, con `AVVISO:`.

## Test

```bash
dotnet test mcp-server/CrystalBall.Mcp.Tests
```

Alcuni test leggono i dati veri di `data/`. Per usare un'altra cartella impostare `CB_TEST_DATA_PATH`. Se i dati non si trovano quei test falliscono; per saltarli apposta (per esempio con l'eseguibile copiato fuori dal repository) impostare `CB_SKIP_REAL_DATA=1`.
