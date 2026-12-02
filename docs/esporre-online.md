# Esporre online la propria istanza di Crystal Ball MCP

Guida facoltativa. Per usare il connettore sullo stesso PC basta la modalità stdio, descritta in
[mcp-server/README.md](../mcp-server/README.md): non apre porte e non richiede tunnel.

Serve esporre un'istanza solo per raggiungerla da un altro dispositivo. Non esiste un'istanza centrale: ognuno espone
la propria, a proprio rischio.

## Rischi, da leggere prima

- **Chi ha l'indirizzo e il token legge tutti i dati dell'istanza**, comprese le pagine lette dai manuali presenti in
  `data/`. Condividerli equivale a condividere quei testi: il contenuto che non è sotto Open Game License è protetto
  dal diritto d'autore, e la responsabilità di chi lo rende accessibile è di chi espone l'istanza.
- **Mai senza `CB_HTTP_TOKEN`.** Dietro un tunnel il server ascolta sul PC stesso, quindi senza token parte comunque:
  scrive nel log `ATTENZIONE: CB_HTTP_TOKEN non impostato, l'istanza HTTP è aperta a chiunque la raggiunga.` e risponde
  a tutti gli host ammessi. Se compare questo avviso, fermare il tunnel.
- **Banda**: ogni richiesta consuma la connessione di casa e la quota del piano ngrok.
- **PC acceso**: l'istanza risponde solo con il PC acceso e non sospeso, e con server e tunnel avviati.
- **Il limite di richieste**: dietro il tunnel le richieste arrivano dallo stesso indirizzo locale. Con
  `CB_TRUSTED_PROXIES=127.0.0.1` il server legge l'indirizzo vero scritto dal tunnel e il limite vale per ognuno. Senza,
  vale per la somma di tutti: chi lo esaurisce blocca gli altri fino al minuto successivo. Con quella impostazione
  anche un programma sullo stesso PC può inventarsi un indirizzo.
- **I tentativi con token sbagliato consumano il limite**, ma il token deve comunque essere lungo e casuale.
- **Solo gli host dichiarati**: senza `CB_ALLOWED_HOSTS` con il nome pubblico del tunnel, le richieste ricevono 403.
- **`/healthz` è pubblico**: chiunque abbia l'indirizzo vede che il servizio è attivo e quante voci e pagine contiene.
- **Il tunnel passa da un servizio esterno**: il collegamento HTTPS termina sui server di ngrok, che trattano il
  traffico secondo le loro condizioni.

## Preparazione

1. Creare il programma (vedere [mcp-server/README.md](../mcp-server/README.md)).
2. Installare ngrok dal sito ufficiale, [ngrok.com](https://ngrok.com), creare un account e registrare sul PC il
   proprio authtoken di ngrok, una sola volta:

   ```bash
   ngrok config add-authtoken IL-TUO-AUTHTOKEN-NGROK
   ```

   L'authtoken di ngrok e `CB_HTTP_TOKEN` sono due cose diverse. Nessuno dei due va scritto nel repository.

3. Generare il token del connettore.

   PowerShell 7:

   ```powershell
   [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
   ```

   bash:

   ```bash
   openssl rand -hex 32
   ```

## Avvio

I comandi del server si lanciano dalla radice del repository.

Primo terminale, il server, in ascolto solo sul PC (`127.0.0.1`; non usare `0.0.0.0`, il tunnel non ne ha bisogno):

```powershell
$env:CB_HTTP_TOKEN = 'IL-TUO-TOKEN'
$env:CB_ALLOWED_HOSTS = 'IL-TUO-INDIRIZZO.ngrok-free.app'
$env:CB_TRUSTED_PROXIES = '127.0.0.1'
./mcp-server/artifacts/win-x64/crystal-ball-mcp.exe --http --url http://127.0.0.1:5006 --data ./data
```

```bash
export CB_HTTP_TOKEN='IL-TUO-TOKEN'
export CB_ALLOWED_HOSTS='IL-TUO-INDIRIZZO.ngrok-free.app'
export CB_TRUSTED_PROXIES='127.0.0.1'
./mcp-server/artifacts/linux-x64/crystal-ball-mcp --http --url http://127.0.0.1:5006 --data ./data
```

Secondo terminale, il tunnel:

```bash
ngrok http 5006
```

ngrok mostra nella riga `Forwarding` l'indirizzo pubblico, per esempio `https://IL-TUO-INDIRIZZO.ngrok-free.app`.
L'indirizzo da dare ai client è quello seguito da **`/mcp`**. Se il nome è diverso da quello in `CB_ALLOWED_HOSTS`,
correggere la variabile e riavviare il server.

## Prova

Da un altro dispositivo, in un terminale bash:

```bash
# il servizio risponde
curl https://IL-TUO-INDIRIZZO.ngrok-free.app/healthz

# senza token deve rispondere 401
curl -i https://IL-TUO-INDIRIZZO.ngrok-free.app/mcp

# con il token, elenco degli strumenti
curl https://IL-TUO-INDIRIZZO.ngrok-free.app/mcp \
  -H "Authorization: Bearer IL-TUO-TOKEN" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

## Collegare i client

Claude Code:

```bash
claude mcp add --transport http crystal-ball-remoto https://IL-TUO-INDIRIZZO.ngrok-free.app/mcp --header "Authorization: Bearer IL-TUO-TOKEN"
```

Per Claude Desktop e per il file `.mcp.json` vedere gli esempi in
[mcp-server/examples/](../mcp-server/examples/). Un client che non permette di aggiungere l'header
`Authorization: Bearer` non può collegarsi a un'istanza protetta da token: non togliere il token per aggirare il limite.

## Chiusura

Fermare ngrok e il server con Ctrl+C quando non servono. Se il token è finito in mani altrui (o in una chat, uno
screenshot, un commit), generarne uno nuovo e riavviare il server.
