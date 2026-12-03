App: uso offline e caricamento più leggero (dati da 9-11 MB, file scaricati due volte)

## Problema

Al tavolo il collegamento spesso è scarso o assente: oggi senza rete l'app non funziona. Quando la rete c'è, la prima apertura di una sezione scarica molti megabyte. Alcuni file vengono anche scaricati due volte.

## Numeri misurati (2026-12-03)

**Peso dei dati** caricati dall'app, base più overlay italiano:

| Sezione | Base | Overlay IT |
|---|---|---|
| Mostri | 10,9 MB | 8,6 MB |
| Incantesimi | 8,9 MB | 3,7 MB |
| Classi | 7,2 MB | 6,8 MB |
| Talenti | 5,5 MB | 2,7 MB |
| Regole | 1,4 MB | |

Aprire la sezione Mostri in italiano vuol dire quasi 20 MB, prima della compressione del server.

**Doppio scaricamento.** Nel registro di rete del browser, all'avvio, `data/spells.json` e `data/i18n/it/spells.json` arrivano due volte ciascuno. Lo stesso succede a `monsters.json` e al suo overlay quando si apre Mostri. Il motivo: `populateSpellFilters` (o `populateMonsterFilters`) e `renderResults` chiamano `loadData` insieme, e `loadData` non ricorda le richieste ancora in corso.

**Offline:** nel progetto non ci sono `manifest.webmanifest` né service worker (verificato il 2026-12-03). Anche i font arrivano da Google Fonts.

## Dove sta

- `frontend/app.js`: `loadData`, che tiene in memoria solo i dati già arrivati, e le funzioni `populate*Filters`.
- `index.html`: font da `fonts.googleapis.com`.
- `.github/workflows/deploy.yml`: copia `data/*.json` così come sono.

## Proposta

1. **Una sola richiesta per file:** `loadData` tiene in memoria anche la promessa in corso e la restituisce alle chiamate successive. È una modifica piccola.
2. **Indice leggero più dettagli a richiesta.** Per ogni sezione, un file `data/index/<sezione>.json` con solo i campi usati da lista e filtri (nome, slug, scuola, livello, fonte, edizione, GS, tipo). Il testo completo (`desc_html` e simili) va in pezzi caricati quando si apre la voce. La ricerca «nella descrizione» caricherebbe il testo completo solo quando si attiva. Va valutato con lo schema dati della #32.
3. **App installabile e offline (PWA):**
   - `manifest.webmanifest` e un service worker che salva in cache l'app e i dati delle sezioni già aperte, con un pulsante «Scarica tutto per l'uso offline»;
   - i font copiati nel repository (sono con licenza libera), invece di Google Fonts.
4. Controllare che GitHub Pages serva i JSON compressi: misurare il peso trasferito, non solo quello del file.

## Quando è risolta

- All'avvio ogni file di dati viene scaricato una volta sola (registro di rete del browser).
- Con la rete staccata, dopo una prima visita, l'app si apre e mostra Incantesimi, Preparati e Mostri già visitati.
- Il primo caricamento della lista Mostri trasferisce al massimo 2 MB (misurato con il registro di rete, cache vuota).
- I test esistenti restano verdi; nuovi test controllano che l'indice leggero abbia le stesse voci del file completo.
