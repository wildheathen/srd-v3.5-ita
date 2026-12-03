# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Giocatori e master di D&D 3.5, in prevalenza italiani. La usano **durante la sessione, al tavolo**, spesso dal telefono: il master cerca un mostro a metà combattimento, un giocatore controlla un incantesimo o un talento mentre tocca a lui, un incantatore tiene il conto degli incantesimi preparati e lanciati. Fuori dalla sessione la usano per preparare il personaggio (scegliere incantesimi, talenti, classi di prestigio) e la serata (mostri, regole).

## Product Purpose

Crystal Ball è la consultazione veloce del materiale D&D 3.5: SRD inglese, dati estesi di dndtools.net e complete-reference.com, nomi e testi italiani dove ci sono (SRD italiano, Manuale del Giocatore, 5clone, Crowdin, traduzione automatica dichiarata). Successo = trovare la voce giusta in pochi secondi, leggerla senza fatica su un telefono, sapere da quale manuale e pagina viene e in che lingua è il testo.

## Positioning

Italiano prima di tutto, con l'inglese come riserva dichiarata: ogni voce mostra il nome italiano accanto a quello inglese, il manuale (sigla IT/EN) e la pagina, e la provenienza del testo (ufficiale, comunità, traduzione automatica). Copre 3.0 e 3.5 oltre l'SRD (circa 3.600 incantesimi, 3.000 talenti, 750 classi, 2.150 mostri).

## Operating Context

- Tavolo da gioco: telefono in una mano, luce variabile (spesso bassa), attenzione divisa, pochi secondi a disposizione.
- Preparazione a casa: schermo grande, sessioni lunghe di lettura e filtri.
- Il linguaggio dei giocatori italiani: nomi italiani dei manuali (MdG, GdDM, MdM), abbreviazioni come GS (grado di sfida), CA, PF, TS.

## Capabilities and Constraints

- Sito statico su GitHub Pages: `index.html`, `frontend/app.js`, `frontend/style.css`, `frontend/i18n.js`, JSON in `data/`. Nessun build system, nessun backend necessario.
- Schede: Incantesimi, Preparati, Talenti, Appresi, Abilità, Classi, Razze, Equipaggiamento, Mostri, Regole, Stato Traduzioni.
- Funzioni da preservare: ricerca per nome e nel testo con evidenziazione, filtri per scheda, virtual scrolling a righe di altezza fissa, cambio lingua IT/EN con overlay per slug, incantesimi preparati e talenti appresi in `localStorage`, selezione mantenuta al cambio lingua.
- I testi descrittivi sono HTML formattato (`desc_html`), con tabelle anche larghe (tabelle delle classi).
- Dati grandi (spells ~9 MB, monsters ~11 MB): il primo caricamento di una scheda pesa.
- Sviluppo futuro, non ancora deciso: una chat interna nel pannello laterale del desktop, collegata al connettore MCP di Crystal Ball, con risposte che citano manuale e pagina. Per ora c'è solo lo spazio nel layout (vedi `docs/design/idee-future.md`).

## Brand Commitments

- Nome: **Crystal Ball**.
- Italiano come lingua predefinita dell'interfaccia; l'inglese resta selezionabile.
- Nessun asset grafico proprietario (logo, illustrazioni) da preservare. Contenuto solo OGL: niente arte o marchi Wizards of the Coast.

## Evidence on Hand

- Dati reali in `data/*.json` e overlay in `data/i18n/it/`.
- Catalogo dei manuali con sigle EN/IT in `data/sources.json`.
- Nessuna testimonianza, statistica d'uso o recensione: non inventarne.

## Product Principles

1. Al tavolo vince la velocità: la ricerca e il risultato vengono prima di tutto il resto.
2. Il telefono è il caso principale, non l'adattamento.
3. La provenienza è parte della risposta: manuale, pagina, lingua e origine del testo sempre visibili, mai nascosti.
4. Dire la lingua com'è: un testo ancora in inglese si dichiara, non si traveste.
5. Le funzioni che i giocatori usano già (preparati, appresi, filtri) non si rompono per lo stile.

## Accessibility & Inclusion

Uso in luce bassa e con una mano: contrasto almeno WCAG AA, bersagli di tocco da 44 px, tutto raggiungibile da tastiera. Obiettivo: WCAG 2.1 AA (confermato da Davide il 2026-12-03).
