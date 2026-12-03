# Brief e direzioni visive — 2026-12-03

Il prodotto è descritto in `PRODUCT.md`.

## Brief del restyling

- **Chi e quando:** giocatori e master italiani di D&D 3.5, al tavolo, col telefono in mano e la luce bassa. Hanno pochi secondi per trovare una voce e leggerla.
- **Cosa deve far trovare in fretta:**
  - il campo di ricerca, sempre in cima;
  - i numeri che servono in combattimento: CA, PF, TS, GS e attacchi per i mostri; livello, gittata, durata e TS per gli incantesimi;
  - gli slot ancora disponibili nei Preparati;
  - manuale, pagina e lingua del testo.
- **Modo:** strumento da usare (Operate), con un pannello di lettura per le descrizioni lunghe. Il mondo visivo dà solo carattere, colori, densità e un gesto distintivo. Navigazione e controlli restano quelli standard del web.
- **Cosa resta com'è:** dati, filtri, ricerca, scorrimento virtuale (righe da 52 px), i18n, `localStorage`, comportamenti testati. Resta un sito statico senza build.
- **Sbagliato anche se bello:**
  - una pagina che sembra un poster fantasy invece di uno strumento;
  - testo chiaro su sfondo scuro sotto i 4,5:1;
  - controlli piccoli;
  - un'intestazione che ruba spazio alla lista.

### Correzioni comuni a ogni direzione

Valgono per qualunque direzione, dalla critica:
- barra compatta in cima;
- filtri in un pannello «Filtri (n)» sul telefono;
- barra delle schede in basso sul telefono;
- testata fissa del dettaglio con il ritorno alla lista;
- tabelle che scorrono di lato;
- focus visibile e tasti da 44 px;
- contrasto AA;
- font ereditato nei controlli;
- riquadro statistiche in testa ai mostri.

## Le direzioni

Il sorteggio delle direzioni di Impeccable ha girato in modo ridotto: con la telemetria spenta non arrivano proposte esterne, quindi le direzioni vengono tutte dalla lista sotto.

Lista ordinata per pertinenza, presa dal mondo dei giocatori:
1. scheda del personaggio;
2. Manuale del Giocatore 3.5;
3. schermo del master;
4. carte degli incantesimi;
5. collane editoriali italiane con la banda di colore;
6. manoscritto rubricato;
7. mappa quadrettata.

Il sorteggio ha assegnato la 4. La 1 è la scelta di Impeccable. La terza è lo standard del genere, fatto bene.

### A. «Carte sul tavolo» (assegnata dal sorteggio)

- **Mondo:**
  - la tavola da gioco: sfondo panno verde bottiglia scuro;
  - ogni voce è una carta in cartoncino chiaro freddo (non crema) con inchiostro nero;
  - ogni scuola e ogni tipo di creatura ha un colore pieno e saturo per la banda della carta.
- **Caratteri:** titoli in un bastoni semicondensato e robusto; descrizioni in Alegreya, l'attuale, che si legge bene.
- **Densità:** media; le righe della lista restano da 52 px.
- **Gesto distintivo:**
  - il dettaglio si apre come una carta: banda colorata col nome IT/EN, gettone tondo con livello o GS nell'angolo, e una griglia di campi chiave sotto la banda;
  - nella lista, il bordo sinistro spesso di ogni riga è il taglio colorato della carta.
- **Per l'utente:** riconosce scuola e tipo dal colore a colpo d'occhio, e i numeri chiave stanno in cima alla carta.
- **Rischio:** tanti colori da tenere accessibili; carte chiare luminose al buio.

### B. «Scheda del personaggio» (scelta di Impeccable)

- **Mondo:**
  - la scheda cartacea che ogni giocatore conosce;
  - carta bianca fredda, riquadri a filetto sottile, inchiostro nero, e un solo colore «penna blu» per ciò che è dell'utente (preparati, appresi, evidenziazioni);
  - versione notte automatica, a inchiostro invertito.
- **Caratteri:** etichette minuscole in maiuscoletto sopra valori grandi, come i campi della scheda; descrizioni in Alegreya.
- **Densità:** alta, a griglia di riquadri.
- **Gesto distintivo:**
  - ogni valore chiave sta in un riquadro etichettato (CA 16, PF 63, GS 5);
  - nei Preparati gli slot sono cerchietti da annerire, e «Lancia» ne riempie uno come un segno di matita.
- **Per l'utente:** i numeri del combattimento sono grandi e incorniciati; i Preparati funzionano come sulla scheda di carta.
- **Rischio:** è la direzione più familiare e può sembrare un modulo se la griglia non è disciplinata.

### C. «Strumento moderno pulito» (lo standard del genere, fatto bene)

- **Mondo:** caratteri di sistema (Segoe, SF, Roboto), grigi neutri e un solo colore d'accento, tema chiaro e scuro che segue il sistema.
- **Struttura:** barra laterale sul desktop, barra in basso sul telefono.
- **Per l'utente:**
  - la lettura più rapida e familiare, come una buona app di documentazione;
  - niente font da scaricare, quindi più veloce;
  - nessuna atmosfera D&D.
- **Rischio:** anonimo, intercambiabile con qualunque altro strumento.

## Scelta di Davide (2026-12-03)

Direzione **A · Carte sul tavolo**: gli piacciono i colori, le icone e le carte col bordo, su telefono e su desktop. C gli sembra austera, B col bianco non gli piace.

Altre richieste:
- tre varianti in più di A (3 colori pieni, 4 scure col bordo, 5 icone e compatta);
- sul desktop largo, un pannello laterale con i Preparati fissati e lo spazio per la futura chat MCP (`idee-future.md`).

I mockup sono in `mockup/index.html`. La variante finale **aspetta la scelta di Davide**.
