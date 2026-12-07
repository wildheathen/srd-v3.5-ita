---
name: Crystal Ball
description: Consultazione D&D 3.5 al tavolo, italiano prima di tutto
colors:
  felt: "#0d4a3b"
  felt-deep: "#08372b"
  on-felt: "#eef3ef"
  on-felt-muted: "#b5c8bf"
  brass: "#e2b54d"
  card: "#f3f4ef"
  card-shade: "#e7e9e2"
  card-line: "#d6dad2"
  ink: "#18201c"
  ink-muted: "#4b5650"
  felt-night: "#0a241e"
  felt-night-deep: "#071a15"
  card-night: "#1c2622"
  card-night-shade: "#25302b"
  card-night-line: "#34413b"
  ink-night: "#e9eeea"
  ink-night-muted: "#a9b7af"
  school-abjuration: "#2456a6"
  school-enchantment: "#a32a62"
  school-divination: "#0e6f86"
  school-conjuration: "#8a5a12"
  school-illusion: "#5a3f9e"
  school-evocation: "#b8320b"
  school-necromancy: "#3f4b46"
  school-transmutation: "#2a7034"
  school-universal: "#5b6670"
typography:
  display:
    fontFamily: "Barlow Semi Condensed, Barlow, system-ui, sans-serif"
    fontSize: "2.125rem"
    fontWeight: 700
    lineHeight: 1.05
  label:
    fontFamily: "Barlow Semi Condensed, Barlow, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    letterSpacing: "0.08em"
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  reading:
    fontFamily: "Alegreya, Georgia, serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.62
rounded:
  tag: "6px"
  row: "8px"
  control: "10px"
  card: "14px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
components:
  row:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.row}"
    height: "52px"
  school-tag:
    textColor: "#ffffff"
    rounded: "{rounded.tag}"
    size: "40px x 32px"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.card}"
    rounded: "{rounded.control}"
    height: "44px"
  button-on-felt:
    textColor: "{colors.on-felt}"
    rounded: "{rounded.control}"
    height: "44px"
  token:
    backgroundColor: "{colors.brass}"
    textColor: "{colors.ink}"
    size: "52px"
---

# Design System: Crystal Ball

## Overview

**Creative North Star: «Carte sul tavolo»**

Crystal Ball si usa al tavolo da gioco, spesso col telefono e con poca luce. Il mondo visivo è quello del tavolo:
- un panno verde saturo come fondo;
- ogni voce è una carta in cartoncino chiaro;
- ogni scuola di magia (o tipo di creatura) ha un colore pieno, che fa da etichetta della riga e da banda in testa alla carta.

L'interfaccia resta uno strumento: navigazione, filtri e controlli sono quelli standard del web. Il mondo entra solo con colori, caratteri, densità e la carta con la banda.

La scuola si legge **in testo**: sigla di tre lettere nella riga, nome intero nella banda. Il colore aiuta, ma non è mai l'unico segnale. Davide ha scartato le icone delle scuole: vuole capire leggendo.

**Key Characteristics:**
- Panno verde e carte chiare (di notte carte scure, dal tema del sistema).
- Colori delle scuole pieni, sempre con il testo sopra.
- Numeri da combattimento grandi, in testa alla carta (CA, PF, TS, GS).
- Righe a carta con una tinta leggera della scuola.
- Ottone (`brass`) solo per lo stato attivo, la selezione e il focus.

## Colors

La strategia è «colori pieni»: il panno occupa l'intera superficie dell'app; le scuole colorano etichette, bande e una tinta leggera delle righe.

### Primary
- **Panno verde bottiglia** (#0d4a3b): fondo dell'app, delle barre e dei pannelli. La variante più scura (#08372b) fa da intestazione, barra in basso e pannello laterale.
- **Ottone** (#e2b54d): scheda attiva, riga selezionata, anello di focus sul panno, gettone del livello o del GS.

### Neutral
- **Cartoncino** (#f3f4ef), con l'ombra #e7e9e2 e il filo #d6dad2: superficie delle carte e delle righe.
- **Inchiostro** (#18201c) per il testo sulle carte, **inchiostro tenue** (#4b5650) per il testo secondario (≥ 4,5:1 sul cartoncino, anche tinto).
- **Testo sul panno** (#eef3ef) e la sua versione tenue (#b5c8bf, 5,8:1 sul panno).

### Scuole (e tipi di creatura)
Colori pieni con testo bianco ≥ 4,5:1:

| Scuola | Colore |
|---|---|
| Abiurazione | #2456a6 |
| Ammaliamento | #a32a62 |
| Divinazione | #0e6f86 |
| Evocazione | #8a5a12 |
| Illusione | #5a3f9e |
| Invocazione | #b8320b |
| Necromanzia | #3f4b46 |
| Trasmutazione | #2a7034 |
| Universale | #5b6670 |

I tipi di creatura riusano la stessa tavolozza; i giganti hanno un bruno (#6d4c2f).

### Tema notte
Si attiva con `prefers-color-scheme: dark`:
- panno #0a241e, con l'intestazione #071a15;
- carte #1c2622, ombra #25302b, filo #34413b;
- inchiostro #e9eeea, tenue #a9b7af;
- colori delle scuole invariati.

### Named Rules
**Regola del testo sopra.** Un colore di scuola non compare mai da solo: c'è sempre la sigla o il nome.

**Regola dell'ottone.** L'ottone indica solo dove sei: selezione, scheda attiva, focus. Non decora.

## Typography

**Display e etichette:** Barlow Semi Condensed 600/700, maiuscolo spaziato per le etichette (12 px, +0.08em).
**Interfaccia:** Barlow 400/500/600.
**Lettura:** Alegreya 17 px / 1.62 per le descrizioni lunghe, fino a 72 caratteri per riga.

**Scala:**

| Elemento | Dimensione |
|---|---|
| Titolo della carta | 34 px |
| Titolo del pannello | 18 px |
| Nome nella riga | 16 px |
| Secondario | 13 px |
| Etichette | 12 px |
| Valori di combattimento | 28 px, cifre tabulari |

Niente testo sotto i 12 px.

## Layout

**Telefono (< 960 px)**
- In cima la ricerca; sotto, il pulsante «Filtri» che apre i filtri e il conteggio dei risultati.
- La lista occupa tutta l'altezza disponibile.
- In basso una barra con Incantesimi, Preparati, Mostri, Regole e Altro; «Altro» apre le altre sezioni.
- Il dettaglio prende tutto lo schermo, con una testata fissa: «‹ sezione», nome, azione.
- Il tasto Indietro del telefono ed Esc chiudono il dettaglio.

**Desktop (≥ 960 px)**
- Intestazione con la ricerca, schede in riga.
- Lista a sinistra, larga 380-460 px; dettaglio a destra.

**Desktop largo (≥ 1680 px)**
- Terza colonna: il pannello laterale, aperto di default, con i Preparati fissati e la scheda «Chiedi» (anteprima della futura chat MCP).
- Sotto i 1680 px il pannello si apre a cassetto sopra il dettaglio.
- Quando la carta ha almeno 1000 px di spazio, va su due colonne: dati a sinistra, testo a destra.

**Lista virtuale:** righe da 56 px (carta da 52 px più 4 px di stacco), intestazioni di livello da 40 px.

## Elevation & Depth

Le carte stanno sopra il panno con un'ombra morbida e spostata in basso: `0 12px 30px rgba(0,0,0,.35)` più `0 2px 6px rgba(0,0,0,.25)`. Le righe non hanno ombra: lo stacco viene dal colore. Nessun bagliore, nessuna ombra senza spostamento.

## Shapes

Raggi:

| Elemento | Raggio |
|---|---|
| Etichetta | 6 px |
| Riga | 8 px |
| Controlli | 10 px |
| Carta e gruppi | 14 px |
| Gettone | rotondo |

I bordi sono pieni su tutti i lati, mai una barra su un lato solo.

## Components

- **Riga:** carta tinta col colore della scuola, a 4 colonne:
  - etichetta colorata (sigla della scuola, o GS per i mostri);
  - nome italiano con il nome inglese;
  - manuale ed edizione;
  - azione da 44 px (prepara, o appreso).
  - Selezionata: anello d'ottone di 3 px.
- **Intestazione di livello:** testo in ottone maiuscolo e conteggio. È un pulsante con `aria-expanded`.
- **Carta di dettaglio:**
  - banda del colore della scuola, con il tipo in maiuscoletto, il titolo e il nome inglese;
  - gettone d'ottone col livello o il GS;
  - sotto, i campi a griglia (etichetta in maiuscoletto, valore), il testo in Alegreya e la citazione del manuale in fondo.
- **Blocco del mostro:** riquadro di combattimento in testa (CA, PF, Iniziativa, Velocità, Temp, Rifl, Vol, Lotta), poi attacchi, caratteristiche e il resto ripiegato.
- **Tabelle** (`frontend/tables.js`, solo a video):
  - larghe quanto il testo (72 caratteri); da 6 colonne in su si allargano, poi scorrono nella cornice con la prima colonna ferma;
  - testata piena del colore della carta con testo bianco; nella testata doppia il titolo del gruppo è al centro, con un filo sotto;
  - righe alternate con una tinta leggera (9%, 24% nel tema notte), solo fili orizzontali, cornice da 10 px;
  - numeri a destra, valori corti al centro, dadi e serie (+6/+1) a sinistra; cifre tabulari.
- **Preparati:** gruppi per livello. Ogni incantesimo ha:
  - pallini per gli slot (pieni = liberi, vuoti = usati);
  - «Lancia», oppure «Esaurito»;
  - le modifiche (− uso, ± preparati, rimuovi) dietro «Modifica».
  - Messaggio con «Annulla» dopo Lancia, Rimuovi e Nuovo giorno.
- **Pulsanti:**
  - primario: inchiostro pieno;
  - sul panno: bordo chiaro e testo chiaro;
  - tutti alti almeno 44 px.
- **Focus:** anello di 2 px (ottone sul panno, inchiostro sulle carte chiare).

## Do's and Don'ts

- **Do** scrivere sempre scuola e tipo in testo accanto al colore.
- **Do** tenere i numeri di combattimento in cima e grandi.
- **Do** dichiarare il testo ancora in inglese, con `lang="en"` e l'etichetta.
- **Don't** usare icone al posto della sigla della scuola.
- **Don't** bagliori, gradienti decorativi o testo a gradiente.
- **Don't** barre colorate su un lato solo di un riquadro arrotondato.
- **Don't** testo sotto i 12 px o contrasto sotto 4,5:1.
- **Don't** cambiare l'altezza delle righe senza aggiornare `VS_ROW_HEIGHT` in `frontend/app.js`.
