App: link diretti alle voci (indirizzo per ogni incantesimo, mostro, talento…)

## Problema

- L'indirizzo dell'app non cambia quando si apre una voce. Non si può mandare a un compagno di gioco il link a *Palla di Fuoco* o al *Troll*, né salvarlo nei preferiti.
- Ricaricare la pagina riporta sempre alla lista degli incantesimi, senza voce aperta.
- Il restyling ha aggiunto `history.pushState({ cbDetail: true }, '')`: il tasto Indietro del telefono ora chiude il dettaglio. Però lo stato non ha un indirizzo, quindi resta un passo a metà.

Ci sono anche due effetti secondari:
- cambiando sezione con il dettaglio aperto, resta nella cronologia un passo «vuoto»: premendo Indietro non succede niente di visibile;
- non c'è modo di aprire l'app direttamente su una sezione, per esempio i Mostri.

## Dove sta

- `frontend/app.js`:
  - `showDetail`, `closeDetail`, `forgetDetailHistory`, `initHistory`;
  - il gestore del clic sulle schede (`.tab`);
  - `initApp`, che apre sempre la scheda `spells`.
- Nessun uso di `location.hash` o `hashchange`: verificato con grep il 2026-12-03.

## Proposta

1. **Indirizzi con hash**, così funzionano su GitHub Pages senza server:
   - `#/incantesimi` (sezione);
   - `#/incantesimi/fireball` (voce, con lo slug inglese, che non cambia con la lingua).
   - Nomi delle sezioni da decidere, per esempio `incantesimi`, `talenti`, `mostri`, `regole`…
2. Aprire una voce aggiorna l'indirizzo con `pushState`; chiuderla torna indietro. Cambiare sezione usa `replaceState`, così non resta il passo vuoto.
3. All'avvio, `initApp` legge l'hash: apre la sezione e, se c'è lo slug, carica i dati e apre la voce.
4. Con la lingua inglese l'indirizzo resta lo stesso (lo slug è inglese).
5. Pulsante «Copia link» nella testata del dettaglio. Facoltativo.

## Quando è risolta

- Aprendo `…/#/mostri/troll` in una scheda nuova, l'app mostra direttamente la carta del Troll.
- Sul telefono il tasto Indietro chiude il dettaglio e un secondo Indietro esce dall'app, senza passi vuoti in mezzo.
- Cambiare lingua con una voce aperta non cambia l'indirizzo.
- Un test con node (come quelli in `tests/test_data_schema.py`) verifica la lettura dell'hash: sezione e slug giusti, slug inesistente → solo la sezione.
