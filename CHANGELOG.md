# Changelog

Tutte le modifiche rilevanti al progetto Crystal Ball sono annotate in questo file.

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto usa il [Versionamento Semantico](https://semver.org/lang/it/).

## [Non rilasciato]

### Aggiunto
- Uso offline e app installabile (#38):
  - service worker (`sw.js`): salva l'app all'installazione e i dati man mano che si aprono sezioni e voci; senza rete l'app si apre con ciò che è già stato visto. Il testo degli incantesimi preparati e dei talenti appresi viene salvato subito;
  - `manifest.webmanifest` e icone (`frontend/icons/`, generate da `scripts/build_icons.py`): l'app si installa dal browser;
  - quando un deploy cambia l'app compare «È disponibile una nuova versione» con «Ricarica»; un deploy che non tocca i dati non fa riscaricare i dati salvati.
- `scripts/build_site.py`: costruisce il sito come il deploy (che ora lo usa), anche in locale.

### Corretto
- Bottoni con le chiavi al posto del testo («filters.toggle») dopo un deploy (#38): il browser usava l'app nuova con i testi vecchi, rimasti nella sua copia.
  - Ogni file dell'app e dei dati si chiede con la versione del rilascio (`?v=<commit>`): testi, dati, overlay, indice, icone e manifest;
  - il service worker non dà mai a una pagina i file di un altro rilascio, se la rete c'è;
  - se manca un testo nella lingua scelta compare quello inglese, altrimenti un'etichetta leggibile; mai la chiave. Un avviso in console dice quale testo manca.
- Prima visita (#38): anche i dati già caricati prima che il service worker fosse attivo si salvano per l'uso senza rete.

### Cambiato
- Caricamento più leggero (#38). Misure in locale, italiano, file non compressi:
  - ogni file di dati arriva una volta sola: prima Incantesimi, Talenti, Abilità, Mostri ed Equipaggiamento scaricavano due volte base e overlay;
  - sezioni grandi divise in un indice leggero (campi di lista e filtri, `data/index/`) e nel testo intero a pezzi da circa 150 KB (`data/detail/`), caricato quando si apre la voce. Generati nel deploy da `scripts/build_index.py`, non nel repository. Avvio (Incantesimi): 24,6 MB di richieste → 0,93 MB. Lista Mostri: 38 MB di richieste (19 MB di file, due volte) → 0,39 MB; aprire un mostro: circa 0,26 MB;
  - «Cerca nella descrizione» carica il testo intero della sezione solo quando si cerca davvero, con un messaggio che lo dice;
  - una copia locale senza build carica i file interi come prima.

### Cambiato
- Nuovo aspetto dell'app, direzione «Carte sul tavolo» (variante colori pieni; regole in `DESIGN.md`):
  - panno verde e carte con la banda del colore della scuola o del tipo; sigla della scuola scritta nella riga; gettone con livello o GS;
  - tema scuro quando lo chiede il sistema;
  - controlli da 44 px, focus visibile, contrasto AA;
  - righe, livelli e voci apribili da tastiera; menu dei filtri con etichetta.
- Telefono:
  - barra in basso con «Altro»;
  - filtri dietro il pulsante «Filtri», che mostra quanti sono attivi;
  - dettaglio a tutto schermo con testata fissa e ritorno alla lista;
  - le tabelle delle classi scorrono di lato invece di essere tagliate.
- Il blocco statistiche dei mostri mostra in testa CA, PF, Iniziativa, Velocità, Temp, Rifl, Vol e Lotta, poi gli attacchi e le caratteristiche; il resto è ripiegato.
- Righe della lista virtuale da 56 px (carta da 52 più 4 di stacco), intestazioni da 40 (`VS_ROW_HEIGHT`, `VS_HEADER_HEIGHT`).
- «GS» al posto di «CR» in italiano; stringhe che erano fisse in inglese («Skill Trick», «Yes/No», «(trained)», errore dello stato traduzioni) passate a i18n.

### Aggiunto
- Bozze delle issue rimaste fuori dal restyling (`docs/issue-bozze/`): caratteri corrotti nei dati, doppioni nei filtri, link alle voci, indice delle Regole, uso offline, valori dei campi in inglese, rimandi tra incantesimi, filtri persi al cambio sezione, rilievi minori.
- Il tasto Indietro del telefono ed Esc chiudono il dettaglio.
- Preparati:
  - pallini degli slot liberi, «Lancia» ed «Esaurito»;
  - «Nuovo giorno»;
  - «Modifica», che mostra − uso, ± preparati, rimuovi e «Cancella tutti»;
  - messaggio con «Annulla» dopo Lancia, rimozione, Nuovo giorno e svuotamento. Il formato in `localStorage` non cambia.
- «Prepara» e «Appreso» nella testata del dettaglio.
- Desktop largo (da 1680 px): pannello laterale con i Preparati fissati e la scheda «Chiedi», anteprima non attiva della futura chat MCP. Sotto quella larghezza si apre a cassetto.
- Su schermi larghi la carta di dettaglio va su due colonne: dati a sinistra, testo a destra.
- Testo ancora in inglese segnalato con «Testo ancora in inglese» e `lang="en"`.

### Aggiunto
- Mockup della direzione A: tre varianti in più (colori pieni, scure col bordo, icone delle scuole) e pannello laterale del desktop con i Preparati fissati e lo spazio per la futura chat MCP, mostrato a 2560×1080, 1920×1080 e 1440×900. L'idea della chat è in `docs/design/idee-future.md`.
- Mockup statici delle tre direzioni visive, con due varianti ciascuna, in `docs/design/mockup/`: lista degli incantesimi, Palla di Fuoco, Troll e Preparati, su telefono e desktop, con gli screenshot.
- Critica dell'interfaccia (`docs/design/critica-2026-12-03.md`), descrizione del prodotto per il design (`PRODUCT.md`) e tre direzioni visive proposte per il restyling (`docs/design/direzioni-2026-12-03.md`).
- `scripts/fix_books.py`: corregge libro e pagina delle voci attribuite al manuale sbagliato, solo con una prova nel testo dei manuali letti. (#32)
- `docs/crowdin-da-correggere.csv` (da `scripts/crowdin_dubbi.py`): 2.416 pagine "pag. N" e nomi di manuali da controllare su Crowdin, con il valore giusto dove c'è la prova. (#32)
- *Faerun Update 1* (`FRUpd`) nel catalogo `data/sources.json`. (#32)
- Modello dati 1.0.0 (tappa 2 della issue #32): ogni voce dichiara la lingua del testo (`language`), da dove viene (`text_origin`), il libro (`book_id`, `book_id_it`) e la pagina, separata per l'edizione inglese e quella italiana (`page_printed_en`, `page_printed_it`). Le regole sono in `schemas/`, la versione in `data/schema-version.json`. (#32) `language` vale `mixed` se il testo è tradotto solo in parte, con l'elenco in `translated_fields`.
- `scripts/migrate_provenance.py`: riempie i campi nuovi dai dati già presenti, senza inventare. Si può rilanciare; `--check` mostra i conteggi senza scrivere. (#32)
- Distribuzione del connettore MCP: guida di installazione e uso in `mcp-server/README.md` (Claude Desktop, Claude Code, modalità HTTP), guida facoltativa all'esposizione con ngrok e relativi rischi (`docs/esporre-online.md`), configurazioni di esempio in `mcp-server/examples/`, script `mcp-server/publish.ps1` e `publish.sh` per creare l'eseguibile autonomo a file singolo (win-x64, linux-x64). Non esiste un'istanza centrale: ognuno avvia la propria. (#32)
- Traduzione automatica EN->IT, pronta da lanciare su Colab (la traduzione non è ancora stata eseguita). `scripts/mt_prepare.py` sceglie solo le voci senza testo italiano, `scripts/colab/translate_batch.py` le traduce con ripresa e controlli, `scripts/mt_apply.py` scrive l'overlay separato `data/i18n/it-machine/` e i suggerimenti per Crowdin. Ogni testo porta la provenienza (`text_origin = machine_from_en`, modello, data). Le misure in piedi le converte il codice; le altre unità restano da verificare sul manuale. (#32)
- Glossario ufficiale `data/glossary_official.csv`: la terminologia dell'SRD italiano ha la precedenza su quella di Crowdin. I 91 conflitti sono in `docs/glossario-conflitti.md`. (#32)
- Stima del lavoro di traduzione in `docs/stima-traduzione-automatica.md`: 8.766 voci, circa 6,2 milioni di token. (#32)
- Connettore MCP in C# (`mcp-server/`, .NET 10, ModelContextProtocol 2.2.0): strumenti `cerca`, `leggi_voce`, `leggi_pagina`, `elenca_manuali`, `stato_traduzioni`, tutti in sola lettura e con la provenienza (manuale, pagina, edizione, origine del testo) in ogni risposta. Ricerca lessicale bilingue (*fireball* = *palla di fuoco*). Modalità stdio (predefinita) e HTTP (`--http`) con token Bearer e limite di richieste facoltativi. 12 test xUnit. (#32)
- Script per Google Colab in `scripts/colab/`: prova di modelli OCR, traduzione ed embedding; OCR a lotti di manuali interi con Chandra OCR 2 (`ocr_batch.py`); estrazione del testo dai PDF digitali (`extract_text.py`); analisi dello strato di testo dei PDF (`pdf_inspect.py`); copia verificata con MD5 verso Google Drive o la VM (`drive_upload.sh`); elenco delle GPU permesse (`colab_gpus.py`); pilota della sessione (`colab_session.sh`). (#32)
- Report della prova del 2026-12-02 (`docs/colab-bench-2026-12.md`): Chandra OCR 2 per l'OCR, Gemma-4-31B per la traduzione, Qwen3-Embedding-4B per la ricerca semantica.
- Testi OCR delle pagine campione (`data/ocr/`), confronto tra modelli (`data/ocr/_bench/`), registro di avanzamento per manuale (`data/ocr-progress/<libro>.json`) e catalogo dei PDF su Drive con soli metadati (`data/ocr-progress/catalogo-pdf.json`).
- `HANDOFF.md`: stato del lavoro per chi riprende.
- Dashboard di catalogo `catalogo.html` (generata da `scripts/build_dashboard.py`, dati in `data/catalogo-stato.json`): per ogni manuale PDF disponibili, pagine lette, voci nel database e tradotte, stato; filtri per stato, edizione e titolo.
- `data/books-master.json`: elenco di 188 manuali ufficiali D&D 3.0/3.5 (regole, ambientazioni, avventure, lore) con anno, edizione, tipo e sigla; le voci incerte sono marcate `uncertain`.
- Controlli: `tests/test_repo_hygiene.py` (nessun PDF, libro o immagine di pagina nel repository, nessun file oltre 50 MB, pagine lette ben formate) e workflow `.github/workflows/ci.yml` che esegue pytest e i test del connettore su ogni PR e push fuori da `master`.
- Eseguibili autonomi del connettore provati: win-x64 (101 MB) e linux-x64 (98 MB), un file unico senza .NET installato.
- Catalogo delle riviste Dragon (251-363) e Dungeon (51-200): `data/magazines-catalog.json`, generato da `scripts/classify_magazines.py`. Edizione per numero con i confini verificati sulle copertine (Dragon 274-359 e Dungeon 82-150 = 3.0/3.5); 196 file 3.x tenuti e copiati su Drive (`riviste/`), gli altri scartati come chiesto.
- Web enhancement 3.5 (23 PDF) e *Libro delle Imprese Eroiche* italiano su Drive; `scripts/colab/drive_upload.sh` più robusto (timeout, cartella di appoggio verificata).
- Scraper dell'archivio web di Wizards of the Coast per D&D 3e (`scripts/colab/wotc_archive.py`): manifest di 3.847 voci dall'indice di orbitalflower, download dalla Wayback Machine a ritmo limitato con riserva CDX, HTML grezzo e testo estratto per articolo, secondo passaggio facoltativo per i PDF, ripresa. `colab_session.sh` ha in più `new cpu` e `job wotc`. (#32)
- Accesso a Drive con **rclone** e scope `drive.file` (il token vede solo i file creati da rclone, non il resto del Drive): remote `cbdrive`, cartella "Crystal Ball (rclone)"; copia dei manuali dal PC con `scripts/colab/rclone_copia_manuali.sh` (riprende da dove si era fermata).

### Modificato
- Dashboard di catalogo: le pagine si contano per lingua rispetto alle pagine del PDF di quella lingua, con il modo di lettura (testo digitale o OCR) e le pagine con problema a parte. Un manuale ha il testo disponibile solo se è stata letta ogni lingua di cui c'è il PDF. Se in una lingua ci sono più PDF si vedono tutti. I dati rigenerati comprendono i testi inglesi e italiani arrivati il 2026-12-03. (#32)
- L'import da Crowdin non perde più niente: un export parziale non cancella voci, testi o pagine, e il file cambia solo quando quello nuovo è completo. Le chiavi di voci che non esistono si ignorano. (#32)
- Se Crowdin cambia il testo di una voce, `reviewed` torna `false` e `translation_source` sparisce. L'etichetta della traduzione automatica resta finché un campo è ancora tradotto così. (#32)
- Recuperate da Crowdin (`origin/l10n_master`) 1.693 traduzioni di campi brevi: 1.591 negli incantesimi (1.199 scuole, 235 livelli, 153 manuali, 4 nomi), 81 manuali dei talenti, 21 delle classi. Sono **da verificare**: ogni voce elenca i campi nel nuovo `unverified_fields`. Nessun testo è diventato ufficiale. (#32)
- L'import da Crowdin segna in `unverified_fields` i campi brevi che cambia e scrive il file nell'ordine che aveva: senza novità il file resta identico. (#32)
- L'import da Crowdin (`scripts/crowdin_sync.py`) conserva i campi di provenienza. Se Crowdin cambia il testo di una voce, la sua origine torna `unknown`. (#32)
- I test richiedono `jsonschema` (aggiunto a `requirements.txt` e ai workflow di deploy e dei controlli). (#32)
- Connettore MCP: la pagina italiana si mostra solo se dichiarata dai campi `book_id_it` e `page_printed_it`, mai per le traduzioni automatiche. Le voci dell'SRD non hanno pagina. Valgono per primi i campi dello schema versionato. (#32)
- Connettore MCP, modalità HTTP: **senza token il server non parte se ascolta fuori dal PC** (si forza con `--senza-token` o `CB_ALLOW_NO_TOKEN=1`) e **accetta solo gli host ammessi: chi usa un tunnel deve impostare `CB_ALLOWED_HOSTS`**. Nuova opzione `CB_TRUSTED_PROXIES` per l'indirizzo vero dietro un proxy. Limiti di 64 KB per richiesta e 500 caratteri per ricerca. (#32)
- Connettore MCP: le statistiche tradotte (scuola, livello) sono in italiano con l'inglese tra parentesi. I mostri mostrano anche attacchi, tiri salvezza, caratteristiche e gli altri dati. (#32)
- Il deploy su GitHub Pages pubblica anche `catalogo.html`.
- `.gitignore`: esclusi PDF, immagini delle pagine, input rigenerabili e output grezzo di Colab (`colab-out/`).
- L'importazione da Crowdin (`scripts/crowdin_sync.py`) salta i testi uguali a una traduzione automatica non revisionata: così non diventano testo ufficiale senza etichetta. (#32)

### Corretto
- Dashboard di catalogo: i 560 incantesimi dello *Spell Compendium* non risultano più di *Sunless Citadel*, i trucchi di abilità del *Complete Scoundrel* non risultano più di *CityScape*, e le voci con una sigla di manuale non riconosciuta compaiono sul loro manuale. Ogni voce conta per un solo manuale, anche se è stata ristampata in altri. (#32)
- Dashboard di catalogo: le pagine italiane e inglesi non si sommano più (il *Perfetto Combattente* risultava completo con l'inglese a metà); un manuale con il solo registro delle pagine non risulta più "da leggere"; per il *Magic Item Compendium* il totale è quello del PDF da cui è stato letto. (#32)
- Terza revisione (14 punti, tutti con un test che prima falliva) (#32):
  - libro, pagina e citazione di 481 incantesimi secondo la regola dell'handoff: `book_id` è il libro letto a cui il testo somiglia di più (15 cambiati, per esempio *Blast of Flame* va al Miniatures Handbook, testo identico, invece dello Spell Compendium); `page_printed_en` è sempre una pagina di `book_id` (20 corrette, 17 tolte perché erano di un altro libro, 388 aggiunte dove il titolo e l'inizio del testo stanno su quella pagina); la citazione `manual_name` + `reference` indica una stampa vera (70 nomi e 12 pagine corretti: *Animate Water* "Oriental Adventures p. 13" diventa "Spell Compendium p. 13"). *Stone to Flesh* e *Stoneskin* avevano le pagine scambiate;
  - pagine di 28 talenti, 1 classe, 1 razza e 2 abilità: per esempio *Improved Bull Rush* p. 95 (non 82, pagina della 3.0) e *Mounted Combat* p. 98; 16 talenti del Psionics Handbook avevano "p. 0";
  - *Use Psionic Device* non è del Player's Handbook (né titolo né testo): ora è dell'SRD, senza pagina;
  - 6 classi con `source` "RotW" (in catalogo è `RW`);
  - `fix_books.py` legge i titoli in Title Case (Player's Handbook, Miniatures Handbook) e quelli a rovescio ("Status, Greater" = "Greater Status"); non va più in errore su un libro di una pagina o senza pagina italiana; toglie da `unverified_fields` solo i campi che corregge;
  - provenienza: un testo dichiarato automatico ma ancora inglese non risulta più italiano; una voce nuova da Crowdin ha i campi brevi in `unverified_fields`; tabella e testo dndtools delle classi contano come testo, non come campi brevi;
  - app: sotto "EN" c'era il nome italiano del libro (per esempio *Barbarian*: "EN Manuale del Giocatore 3.5, p. 24" e "IT System Reference Document v3.5" senza pagina); ora "EN Player's Handbook v.3.5, p. 24" e "IT Manuale del Giocatore 3.5, pag. 24". Niente riassunto inglese sopra un incantesimo tradotto con una tabella ancora inglese (18 voci `mixed`), niente riquadro "Testo inglese" vuoto;
  - test: il pannello di dettaglio nei test usa le vere `applyOverlay` e `renderSourceFooter`; il test su *Colpo Terrificante* controlla il testo, non una parola; il test delle sigle controlla tutte le sigle; i test C# sui dati veri falliscono se i dati mancano (prima passavano senza controllare niente; `CB_SKIP_REAL_DATA=1` per saltarli apposta).
- Equipaggiamento riletto dalle tabelle dell'SRD (276 → 269 voci): ogni valore è nella sua colonna (per esempio il peso di `bolts-5` e la gittata di `net`), le armature hanno le loro statistiche, i 170 oggetti di "Goods and Services" hanno prezzo, peso e gruppo, le armi dicono se sono semplici, da guerra o esotiche. Tolte 14 righe che erano titoli di gruppo ("Light armor", "Lock"); le righe generiche hanno un nome completo ("Lock, good") e uno slug nuovo, 7 che si perdevano sono tornate. I numeri di nota non stanno più attaccati ai valori ("1d23" era 1d2 con la nota 3): il testo della nota è in `Notes`. (#32)
- App, in italiano: 119 talenti mostravano le regole in inglese anche se il testo italiano c'era. Ora si vede quello italiano; le regole inglesi stanno in un riquadro da aprire ("Testo inglese"), perché a volte sono più complete. Negli incantesimi tradotti sparisce il riassunto inglese sopra la descrizione. (#32)
- Libro e pagina inglesi di 272 voci: 47 con il testo dell'SRD attribuite a un altro manuale (*Barbarian* a Eberron, *Acrobatic* a Song and Silence) e 225 incantesimi con il nome di un libro e la pagina dello Spell Compendium. (#32)
- `book_id` è il libro da cui viene il testo: 269 incantesimi presi dai *Complete* e da altri manuali risultavano di una ristampa o di un libro più vecchio. La citazione mostrata dall'app (`manual_name`, `reference`) non cambia. (#32)
- `source`: 611 sigle sbagliate. **Nel filtro per manuale 560 incantesimi passano da "Sunless Citadel" a "Spell Compendium"**; 42 trucchi di abilità sono di Complete Scoundrel (non CityScape), 9 voci di Savage Species (non Shining South). (#32)
- `awesome-blow` (*Colpo Terrificante*) ha il suo testo, preso dall'SRD italiano. Il dettaglio di 23 razze in italiano non va più in errore: i tratti sono di nuovo un elenco, anche dopo un import da Crowdin. (#32)
- Lingua dei testi: 11 voci inglesi risultavano miste per colpa di "Con" (Constitution) e altre parole; 10 incantesimi "italiani" con una tabella ancora in inglese ora sono misti. (#32)
- Provenienza: 35 abilità tradotte solo in parte non risultano più italiane; `awesome-blow` non risulta più testo ufficiale (contiene quello di un altro talento). Un testo è ufficiale solo se sta sotto il titolo giusto nell'SRD. (#32)
- Import da Crowdin: le chiavi vecchie di "Listen to This" non si mescolano più con l'abilità Ascoltare. (#32)
- Connettore MCP, testi e provenienza (#32):
  - un testo inglese non è più presentato come "manuale italiano". La lingua si riconosce dal testo, c'è lo stato "parzialmente tradotto" e `stato_traduzioni` conta a parte tradotte, parziali, automatiche e solo inglesi;
  - manuale e pagina vengono sempre dagli stessi campi. Anche il filtro per manuale e `elenca_manuali` usano il libro vero, non la sigla ambigua;
  - le traduzioni automatiche sono etichettate in modo evidente;
  - dove manca, la provenienza dice "non indicato"; `cerca` dice che la pagina è dell'edizione inglese.
- Connettore MCP, contenuti (#32):
  - l'equipaggiamento mostra costo, danni, peso e gli altri campi;
  - le tabelle tengono tutte le celle, quella delle classi si vede e i titoli non si attaccano più al testo;
  - le abilità tradotte in parte mostrano i campi italiani;
  - gli slug doppi sono segnalati.
- Connettore MCP, `leggi_pagina`: il numero verificato nel registro prevale su quello dell'OCR, gli stati "problema" e "sconosciuto" si vedono, i doppioni sono segnalati. Accetta "051", lingua "IT" e numeri romani; riporta edizione e origine. (#32)
- Connettore MCP, ricerca e avvio (#32):
  - un file anomalo non blocca più l'avvio: il motivo compare su stderr;
  - gli accenti si ignorano davvero ("abilita" trova "abilità");
  - filtri vuoti, edizione "3.0, 3.5" e categorie al singolare funzionano;
  - gli errori per argomenti mancanti o sbagliati sono leggibili.
- Connettore MCP, modalità HTTP: anche i tentativi con token sbagliato consumano il limite, e il contatore non cresce all'infinito. (#32)
- Equipaggiamento: tolte 12 righe identiche ripetute (288 → 276); un test vieta gli slug doppi in tutte le categorie. (#32)
- Abilità: il trucco "Listen to This" ha lo slug `listen-to-this` e non mescola più i suoi testi con l'abilità Ascoltare. (#32)
- Conteggi delle voci in `README.md` e `CLAUDE.md`. (#32)

### Problemi noti
- Incantesimi: per 1.336 il libro inglese non è stato letto, quindi `book_id` viene solo dal nome; per 31 il libro è letto ma il testo non si ritrova.
- L'SRD convertito (`sources/pdf-ita/05-talenti/talentielenco.html`) ha il titolo di *Colpo Terrificante* sopra il testo di *Creare Costrutto*. Il testo italiano di *Autorità* (`leadership`) è più corto di quello inglese.
- Connettore MCP: la revisione del 2026-12-02 ha trovato provenienza errata in molti casi (testo inglese etichettato come italiano, libro e pagina da campi diversi) e un avvio fragile con file anomali; correzioni in corso sul ramo `fix/mcp-revisione`. Non esporre il connettore online prima di quelle correzioni.
- `scripts/parse_srd_spells_it.py` abbina male due incantesimi (*Rifugio* e *Trasformazione*): vedi `docs/glossario-conflitti.md`.
- L'overlay italiano degli incantesimi marcato `translation_source: ocr` non coincide con il testo ufficiale dell'SRD italiano (somiglianza mediana 0,62 su 498 voci).
- Il glossario Crowdin in alcuni termini contraddice l'SRD italiano (es. *Range* = "Gittata" contro "Raggio di azione").
- Il "pag. N" negli overlay italiani spesso non è una pagina italiana: la memoria di traduzione di Crowdin ha sostituito "p. 11" con lo stesso "pag. 106" in libri diversi (tutti i 183 riferimenti distinti dei talenti hanno una sola resa). `page_printed_it` usa solo le pagine confermate da 5clone.com.
- 302 descrizioni italiane di mostri e classi sono in inglese (282) o miste (20): per lo più sono tradotte solo le etichette.
- Le pagine con mappe non sono lette correttamente da nessun modello OCR provato.
