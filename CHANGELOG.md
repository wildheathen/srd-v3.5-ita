# Changelog

Tutte le modifiche rilevanti al progetto Crystal Ball sono annotate in questo file.

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto usa il [Versionamento Semantico](https://semver.org/lang/it/).

## [Non rilasciato]

### Aggiunto
- Restyling unito a master (ramo `feat/revamp-grafico`, poi `fix/issue-38-offline`, nel ramo `feat/integra-revamp-offline`):
  - Impostazioni (ingranaggio nella testata): tema chiaro/scuro/automatico, dimensione del testo, suggerimenti sulle sigle, indice laterale, pannello aperto, animazioni ridotte, valori iniziali dei filtri, manuali della campagna (stessa chiave `crystalball_campaign_books` della #35) e legenda delle sigle; salvate in `crystalball_settings`;
  - Preparati come componente unico per la scheda del telefono e il pannello laterale del desktop; sul desktop `#/preparati` apre il pannello;
  - suggerimenti sulle sigle (manuali, scuole, GS, CA, PF, TS, Str/Sop/Mag, caratteristiche) al passaggio, al tocco e da tastiera;
  - indice laterale delle voci lunghe (`frontend/text-index.js`) con la sezione corrente evidenziata;
  - avanzamento del caricamento dei file grandi (MB arrivati);
  - il link a una voce resta quello della #36 (`#/incantesimi/fireball`, accetta anche i nomi inglesi delle sezioni); la versione provvisoria del ramo (`openFromAddress`) è tolta.
- Pagina del manuale per gli incantesimi, presa dal testo dei manuali letti: `scripts/build_pagine_incantesimi.py` (`--check` conta senza scrivere; idempotente; rapporto in `docs/pagine-incantesimi.md`, storico delle pagine italiane sostituite in `docs/pagine-incantesimi-sostituite.csv`; test in `tests/test_build_pagine_incantesimi.py`). Riusa i blocchi di definizione di `build_glossary_manuali.py` (titolo + scuola + `Level:`/`Livello:`); la pagina è quella del titolo, il numero stampato viene dal file pagina o dal piè di pagina letto dall'OCR, solo se ha lo scarto del resto del libro; altrimenti si scrive solo `page_pdf_en`/`page_pdf_it` (indice del PDF). Abbinamento solo con libro della voce, titolo uguale al nome (inglese; italiano dall'overlay o dai glossari), scuola uguale e un blocco per voce. Primo giro (2026-12-07): voci con `page_printed_en` da 2.131 a 2.574 sulle 2.594 dei 30 manuali con testo inglese (CD 0→106, PH2 3→117, Fr 1→95, DM 2→41, Mag 0→34, CS 2→28, HB 0→22; CAr 120→122 su 123), 2.347 provate dal blocco nel testo; voci con `page_printed_it` dei 6 manuali con OCR italiano da 978 a 1.034 (PH 561→602, CAr 139→142, CW 0→6), 907 provate dall'OCR; 11 pagine italiane di 5clone sostituite, 8 conflitti lasciati e segnalati, 5 dubbi non scritti.
- L'app mostra la pagina dai campi espliciti (`explicitPage` in `frontend/app.js`): `page_printed_en` di `book_id` e `page_printed_it` di `book_id_it` quando il libro è quello della citazione, al posto della pagina della citazione; senza numero stampato vale la pagina della citazione e, se manca, "pag. N del PDF" (stringa `books.pdf_page`). Nella lingua italiana le righe EN con la pagina passano da 2.232 a 2.846 incantesimi su 3.623 (Complete Mage 4→128, Player's Handbook II 3→122, Frostburn 1→95); 112 righe EN che mostravano una pagina italiana ("pag. 90" nel `reference` inglese) mostrano ora la pagina inglese; 27 righe IT cambiano (per esempio *Clone*: Crowdin "pag. 256", OCR "pag. 214").
- OCR del *Libro delle Imprese Eroiche* italiano (BE, 192 pagine, Chandra OCR 2 su Colab L4) in `data/ocr/BE/`, con la voce nel catalogo dei PDF. Il glossario dai manuali usa anche la coppia *Book of Exalted Deeds* / *Libro delle Imprese Eroiche*: 110 coppie in più (93 incantesimi, 7 talenti, 12 classi); in totale 1.182 coppie, 1.094 confermate, 71 nuove, 17 in conflitto.
- Traduzione automatica nell'app (#32, tappa 7): in italiano l'app legge anche `data/i18n/it-machine/` e la usa solo dove manca il testo vero (`mergeMachineOverlay` in `frontend/i18n.js`); il dettaglio porta l'etichetta «Traduzione automatica, non ancora rivista». Overlay generato con `scripts/mt_apply.py` dai risultati di Colab (Gemma-4-31B): 8.088 voci, 14.137 campi (incantesimi 2.688, talenti 2.846, mostri 1.761, classi 646, abilità 110, razze 32, regole 4, equipaggiamento 1); 867 campi restano segnati da rivedere, 226 scartati. Suggerimenti per Crowdin in `data/crowdin-suggestions/it/` (da caricare senza approvazione automatica).
- Testo inglese letto con l'OCR su Colab: *Dragon Magic* (DM, 159 pagine, nuovo) e il resto di DD (123 pagine, ora 237 su 237), con `scripts/import_ocr.py`; 3 pagine segnate con problema per manuale. Catalogo rigenerato.
- Uso offline e app installabile (#38):
  - service worker (`sw.js`): salva l'app all'installazione e i dati man mano che si aprono sezioni e voci; senza rete l'app si apre con ciò che è già stato visto. Il testo degli incantesimi preparati e dei talenti appresi viene salvato subito;
  - `manifest.webmanifest` e icone (`frontend/icons/`, generate da `scripts/build_icons.py`): l'app si installa dal browser;
  - quando un deploy cambia l'app compare «È disponibile una nuova versione» con «Ricarica»; un deploy che non tocca i dati non fa riscaricare i dati salvati.
- `scripts/build_site.py`: costruisce il sito come il deploy (che ora lo usa), anche in locale.
- Manuali della campagna (#35): il master sceglie i manuali ammessi e le voci degli altri spariscono da tutte le schede con voci (incantesimi, talenti, abilità, classi, razze, equipaggiamento, mostri). Salvati in `localStorage` (`crystalball_campaign_books`, elenco di id di `data/sources.json`); barra «Manuali della campagna: N · cambia · disattiva» accanto al conteggio dei risultati, anche sul telefono; «disattiva» vale fino al ricaricamento. Le voci di cui non si conosce il manuale (1.856 mostri) restano visibili e portano la scritta «Senza manuale». Funzioni `getCampaignBooks()` e `setCampaignBooks(ids)` per la pagina Impostazioni.
- Filtro per manuale a scelta multipla in ogni scheda con voci: finestra con ricerca, manuali raggruppati (base, Complete, supplementi, Forgotten Realms, Eberron, altre ambientazioni, avventure, altri; tipo preso da `data/books-master.json`), numero di voci per manuale, «Tutti», «Nessuno» e «Salva come manuali della campagna». Sostituisce il menu a tendina «Tutti i manuali» degli incantesimi.

### Corretto
- Unione restyling + offline: la traduzione automatica (`data/i18n/it-machine/`) vale anche con l'indice leggero e i pezzi della #38 (`loadDataOverlay` carica `it` e `it-machine` della stessa cartella, `index`/`detail`/`i18n`, e li fonde con `mergeMachineOverlay`); l'indice porta anche `language`, così la lista e il dettaglio scelgono lo stesso testo. `text-index.js` e `tables.js` sono copiati da `build_site.py` (ora tutti gli script di `frontend/`), hanno `?v=<commit>` e sono nella lista che il service worker salva all'installazione. I suggerimenti sulle sigle usano `hasText` invece di confrontare il testo con la chiave (con la #38 `t()` non restituisce più la chiave).
- `scripts/fix_books.py`: una pagina inglese trovata nel blocco di definizione (`page_pdf_en`) non si toglie più perché un altro libro ha il titolo allo stesso numero (*Sacred Haven*: Complete Divine p. 178 e Spell Compendium p. 178). Il controllo `test_spell_pages_and_citations_agree_with_the_read_books` verifica queste pagine sul file `pNNN.json`.
- Telefono: aprendo una voce quando la lista ha pochi risultati (dopo una ricerca o un filtro) la barra delle sezioni saliva subito sotto il titolo e copriva il testo. Lista e barra hanno ora righe fisse nella griglia (`main` riga 3, `.bottombar` riga 4); test in `tests/test_app_height.py`.
- Traduzione automatica: «tiro salve», «tiro di salvataggio» e «CD del salvataggio» diventano «tiro salvezza» e «CD del tiro salvezza» (`fix_terms` in `scripts/colab/mt_checks.py`, applicata da `mt_apply.py` senza ritradurre).
- Dati delle tabelle, dei link e dell'HTML (#47). Script ripetibile `scripts/fix_issue47.py` (`--check` conta senza scrivere; idempotente), censimento su tutte le categorie in `docs/issue-47-censimento.md`, casi senza fonte certa in `tests/fixtures/issue47_casi_aperti.json`, test in `tests/test_issue47_dati.py`:
  - celle con «?» al posto di trattini, segni meno e apostrofi persi da dndtools.net: riempite solo da una riga della stessa tabella nella fonte (SRD inglese o manuale inglese letto). Classi da 81 a 15 celle (Duskblade, Bladesinger, Psychic Warrior, Paladin...), abilità da 68 a 4; la riga del 20° livello della Duskblade completata e il suo «Spells per Day» largo 6 colonne invece di 10. Restano aperte 26 celle nelle voci inglesi (nessuna fonte, o la fonte diversa o con «?» anche lei);
  - tabelle italiane delle abilità lette male dal PDF (Equilibrio, Intrattenere e altre): il testo dell'SRD italiano rimesso in tabella con la forma del Manuale del Giocatore italiano letto, solo dove le lettere e le cifre coincidono esattamente; da 26 abilità a 9 ancora aperte (Scalare, Concentrazione, Cavalcare...);
  - 164 link alle pagine `/skills/` di dndtools.net nelle classi (13 voci) ora aprono la voce dell'abilità (`#/abilita/<slug>`, come i rimandi della #40);
  - HTML bilanciato in tutte le categorie: per esempio 35 razze e 1.576 mostri con chiusure di troppo, 679 classi con tag mai chiusi, 29 classi, 11 talenti e 28 abilità con tag senza «>» (che nascondevano il titolo seguente). Le chiusure si scrivono dove il browser le faceva già;
  - l'import da Crowdin applica le stesse correzioni (come per la #34).
- Telefono: la barra delle sezioni in basso resta attaccata al fondo anche nei browser che non conoscono l'unità `dvh`; prima, con un filtro che lasciava poche voci, saliva subito sotto l'ultima voce. Altezza di riserva `100vh` nel CSS e altezza reale della finestra da `fitAppHeight()`; test in `tests/test_app_height.py`.
- Bottoni con le chiavi al posto del testo («filters.toggle») dopo un deploy (#38): il browser usava l'app nuova con i testi vecchi, rimasti nella sua copia.
  - Ogni file dell'app e dei dati si chiede con la versione del rilascio (`?v=<commit>`): testi, dati, overlay, indice, icone e manifest;
  - il service worker non dà mai a una pagina i file di un altro rilascio, se la rete c'è;
  - se manca un testo nella lingua scelta compare quello inglese, altrimenti un'etichetta leggibile; mai la chiave. Un avviso in console dice quale testo manca.
- Prima visita (#38): anche i dati già caricati prima che il service worker fosse attivo si salvano per l'uso senza rete.
- Cambiando due schede in fretta, il riempimento dei menu non va più in errore.
- Filtri degli incantesimi e dei mostri (#35):
  - una sola voce per classe, nella lingua scelta: «Chierico» trova anche i livelli scritti «Cleric» (con l'overlay italiano da 751 a 1.087 incantesimi); classi base e di prestigio separate nel menu. Chiave unica in `data/class-names.json`, generata da `scripts/build_class_names.py` (`--check` per controllarla);
  - domini fuori dal menu delle classi: 53 domini con l'overlay italiano (7 con la chiave inglese dedotta, segnati `uncertain`);
  - menu dei manuali con il nome del catalogo `data/sources.json` (italiano o inglese) e la sigla: nessuno slug;
  - GS in ordine numerico (1/10, 1/8 … 1/2, 1, 2 …), «Varies» e il trattino in fondo; «Â1/2» va con 1/2;
  - i livelli con una nota («Wu Jen 1 (acqua)») ora contano; con una classe scelta non compaiono più gli incantesimi senza livello.

### Cambiato
- Traduzione automatica: controlli `termine_comune` (espressioni di regole cercate anche in minuscolo: *masterwork* = «perfetto», *attack of opportunity*, *Fortitude save* = tiro salvezza, ecc.) e `inglese_isolato` (parole solo inglesi fuori da corsivi e titoli); prompt v4 con le stesse espressioni. Sulle traduzioni attuali: 190 voci con un termine di regola reso male, 17 con parole inglesi.
- Glossario: i 17 conflitti tra manuali italiani e Crowdin decisi (proposta di Claude chiesta da Davide, motivazioni in `scripts/build_official_glossary.py`, `MANUALI_RIFIUTATI` e `SCELTE`); il glossario si genera con `--manuali`.
- Prova di traduzione con Qwen4-35B-A3B (`translate_bench.py`, modello `qwen4fp8`, solo G4) e opzione `BENCH` in `giro_dicembre.sh`.
- Traduzione automatica, giro di ricontrollo del 2026-12-07 (`--ricontrolla`, A100 dal server, 280 voci in 6 minuti di traduzione, ~2,4 unità): «salvataggio» da 101 a 31 voci, seconda persona da 211 a 132, voci da rivedere da 1.368 a 1.170. Restano errori che nessun controllo vede («di superbia» per *masterwork*, parole inglesi isolate come «softly»).
- Traduzione automatica, conversione delle unità verificata sull'SRD italiano ufficiale (`scripts/colab/mt_units.py`, prove in `tests/test_mt_unita_regole.py`): 1 libbra = 0,5 kg (sotto il mezzo chilo in grammi), 1 miglio = 1,5 km, 1 pollice = 2,5 cm, 1 gallone = 3,7 litri; dedotte iarda (0,9 m), piede quadrato (0,09 m²), piede cubo (27 dm³), oncia (31,25 g). Restano da verificare i gradi Fahrenheit. Applicato senza ritradurre: le voci da rivedere passano da 2.504 a 1.368.
- Traduzione automatica, giro del 2026-12-07 (Colab A100 + G4 pilotate dal server, prompt v3, glossario con i termini dei manuali): 2.974 voci tradotte o ritradotte, comprese le 294 voci miste. Overlay `it-machine`: 8.450 voci, 15.400 campi (prima 8.088 e 14.137); mostri 2.099 (prima 1.761); «tiro salve» sparito, «salvataggio» da 190 a 101 voci. Con i controlli nuovi 2.504 voci risultano da rivedere (1.654 per unità da verificare). Le voci già «ok» con errori che i controlli di allora non vedevano (imperativi, «salvataggio») non sono state ritradotte: serve un giro con `--ricontrolla`.
- Glossario della traduzione con i termini dei manuali italiani (`build_official_glossary.py --manuali --senza-conflitti`): 986 termini confermati da manuale, 58 aggiunti, 3.269 termini passati al modello; i 14 conflitti tra manuale e Crowdin restano con la forma di Crowdin finché Davide non li decide (`docs/glossario-manuali-conflitti.md`).
- Caricamento più leggero (#38). Misure in locale, italiano, file non compressi:
  - ogni file di dati arriva una volta sola: prima Incantesimi, Talenti, Abilità, Mostri ed Equipaggiamento scaricavano due volte base e overlay;
  - sezioni grandi divise in un indice leggero (campi di lista e filtri, `data/index/`) e nel testo intero a pezzi da circa 150 KB (`data/detail/`), caricato quando si apre la voce. Generati nel deploy da `scripts/build_index.py`, non nel repository. Avvio (Incantesimi): 24,6 MB di richieste → 0,93 MB. Lista Mostri: 38 MB di richieste (19 MB di file, due volte) → 0,39 MB; aprire un mostro: circa 0,26 MB;
  - «Cerca nella descrizione» carica il testo intero della sezione solo quando si cerca davvero, con un messaggio che lo dice;
  - una copia locale senza build carica i file interi come prima.
- Valori dei campi in italiano (#39), con le misure in metri:
  - incantesimi: componenti, tempo di lancio, raggio, bersaglio/area/effetto, durata, tiro salvezza e resistenza agli incantesimi. Tradotti 19.048 valori su 20.010 (95,2%; prima 0). Per esempio Individuazione del Magico mostra «1 azione standard», «18 m», «Nessuno»;
  - mostri: tipo e taglia («Gigante Grande») e il blocco statistiche. Le capacità speciali sono ancora in gran parte in inglese (dal 26% al 34% tradotto);
  - un valore si traduce intero o resta in inglese, mai a metà. Copertura per campo in `docs/campi-brevi-copertura.md`, valori rimasti in `docs/campi-brevi-non-coperti.csv`;
  - ogni valore dice da dove viene (`field_origin` nell'overlay): `official_it` dall'SRD italiano (2.730), `deterministic_from_en` dalle regole fisse, non ufficiale.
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
- Tabelle dei testi nello stile delle carte (`frontend/tables.js`, solo a video, dati invariati):
  - testata del colore della carta, anche doppia o senza `<th>`; righe alternate e bordi leggeri; note e titoli di gruppo distinti;
  - numeri a destra, dadi e valori corti allineati;
  - tabelle vicine larghe uguali; quelle con molte colonne si allargano e sul telefono scorrono dentro la cornice, con la prima colonna sempre in vista;
  - segni «sì» e «no» al posto delle immagini mancanti nelle abilità di classe.
- Righe della lista virtuale da 56 px (carta da 52 più 4 di stacco), intestazioni da 40 (`VS_ROW_HEIGHT`, `VS_HEADER_HEIGHT`).
- «GS» al posto di «CR» in italiano; stringhe che erano fisse in inglese («Skill Trick», «Yes/No», «(trained)», errore dello stato traduzioni) passate a i18n.

### Corretto
- Il filtro per tipo dei mostri e il blocco statistiche funzionano anche con i valori italiani («Gigante Grande», «Temp +11», «For 23»).

### Aggiunto
- Link diretti alle voci (#36): ogni voce ha un indirizzo con hash (`#/mostri/troll`, `#/incantesimi/fireball`; lo slug è quello inglese, uguale in ogni lingua).
  - L'app si apre sulla sezione e sulla voce dell'indirizzo, anche quando l'hash cambia (Indietro/Avanti, indirizzo scritto a mano); una voce inesistente apre solo la sezione.
  - Aprire una voce scrive l'indirizzo, cambiare sezione lo sostituisce: niente passi vuoti; Indietro chiude il dettaglio, un secondo Indietro esce.
  - Cambiando sezione con un dettaglio aperto la cronologia torna sotto il dettaglio (e sotto i rimandi seguiti, #40) e viene riscritta: Indietro non riapre più un dettaglio della sezione di prima.
  - Integrato con la #40: stessi nomi di sezione, stesso stato di cronologia (`cbDetail`, `depth`); all'avvio l'app usa `openEntry`.
  - Pulsante «Copia link» nella testata del dettaglio.
  - Test in `tests/test_routing.py`.
- Rimandi cliccabili (#40): nelle descrizioni degli incantesimi i nomi in corsivo che coincidono esattamente con un incantesimo (italiano o inglese, senza distinguere maiuscole e accenti, mai a sé stessi, mai se il nome è ambiguo) sono link alla voce. Il clic usa `openEntry(categoria, slug)`, aggiunge una voce di cronologia con indirizzo `#/incantesimi/<slug>` e Indietro torna all'incantesimo di prima. Misurato sui dati: in italiano 356 rimandi risolti in 203 incantesimi, 267 a sé stessi (non linkati), 367 non risolti (soprattutto vecchi nomi italiani come «individuazione della magia»); in inglese 641 risolti, 705 a sé stessi, 278 non risolti. Test in `tests/test_spell_refs.py`.
- Ogni sezione conserva il suo stato quando si va su un'altra e si torna (#41): testo cercato, menu, livelli spuntati, «Includi edizione 3.0», livelli chiusi, posizione di scorrimento e voce aperta. Lo stato sta anche in `sessionStorage` (chiave `crystalball_tabstate`): sopravvive al ricaricamento ma non alla chiusura della scheda del browser, così il giorno dopo l'app si apre pulita. Cambiando lingua i filtri restano; un valore che non esiste nell'altra lingua torna a «Tutti». «Cerca nella descrizione» resta una preferenza unica, in `localStorage`.
- `scripts/translate_short_fields.py` (regole in `scripts/short_fields.py`): traduce i valori brevi negli overlay italiani; `--check` mostra solo i conteggi.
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
- Impostazioni, «Manuali della campagna»: elenco a scelta multipla con ricerca, conteggio e «Azzera». La scelta resta salvata ed è la stessa dei manuali della campagna della #35, che filtrano le liste.

### Aggiunto
- Mockup della direzione A: tre varianti in più (colori pieni, scure col bordo, icone delle scuole) e pannello laterale del desktop con i Preparati fissati e lo spazio per la futura chat MCP, mostrato a 2560×1080, 1920×1080 e 1440×900. L'idea della chat è in `docs/design/idee-future.md`.
- Mockup statici delle tre direzioni visive, con due varianti ciascuna, in `docs/design/mockup/`: lista degli incantesimi, Palla di Fuoco, Troll e Preparati, su telefono e desktop, con gli screenshot.
- Critica dell'interfaccia (`docs/design/critica-2026-12-03.md`), descrizione del prodotto per il design (`PRODUCT.md`) e tre direzioni visive proposte per il restyling (`docs/design/direzioni-2026-12-03.md`).
- Glossario EN->IT ricavato dai manuali stampati (`data/glossary_manuali.csv`, da `scripts/build_glossary_manuali.py`): 1.073 nomi di incantesimi, talenti, abilità, classi e privilegi di classe presi affiancando l'edizione inglese e quella italiana di Player's Handbook, Complete Arcane, Adventurer, Divine e Warrior. Ogni riga ha libro, pagine inglese e italiana, metodo e prova dell'abbinamento; le coppie incerte sono scartate. Confronto con il glossario ufficiale (998 confermati, 63 nuovi, 12 conflitti) ed errori di OCR trovati in `docs/glossario-manuali-conflitti.md`. Il glossario usato dalla traduzione non cambia. (#32)
- Proposta di precedenza nel glossario della traduzione: `scripts/build_official_glossary.py --manuali` mette SRD italiano, poi manuale, poi Crowdin (solo coppie a confidenza alta; i termini rifiutati da Davide vanno in `MANUALI_RIFIUTATI`). Spenta di default: senza l'opzione `data/glossary_official.csv` resta identico. Con l'opzione oggi: 895 termini Crowdin confermati dal manuale, 10 sostituiti, 53 aggiunti, nessun termine dell'SRD italiano toccato. (#32)
- Traduzione automatica, nomi ufficiali: prima di mandare un testo al modello, `translate_batch.py` scrive in italiano i nomi del glossario riconosciuti con sicurezza (incantesimi negli elenchi e nei corsivi, talenti, abilità, classi e tipi di creatura con le iniziali maiuscole, "*X* spell") e le sigle delle capacità; regole e rischi in `mt_checks.presubstitute`. Il prompt dice di lasciarli come sono (`PROMPT_VERSION` 2). `scripts/mt_presub_report.py` misura l'effetto sul lotto senza chiamare il modello. (#32)
- `translate_batch.py --retry-flagged [tipi]`: ritraduce solo i campi già da rivedere, anche solo per alcuni tipi di problema (per esempio `termine_mancante`); riprende dopo uno spegnimento, non tocca le voci ok e, se il nuovo tentativo è peggiore, tiene il vecchio. `mt_prepare.py --terms-only` rigenera solo `mt_terms.json`, che ora ha il tipo di ogni termine. (#32)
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
- `mt_apply.py` corregge senza ritradurre le sigle delle capacità rimaste in inglese ((Su) -> (Sop), (Ex) -> (Str), (Sp) -> (Mag), sigle verificate nell'SRD italiano) e ricontrolla ogni campo con le regole di oggi: un termine sistemato dalla correzione non resta segnalato. (#32)
- Controlli della traduzione automatica: il "3.5" di "Manuale del Giocatore 3.5" non conta più come numero in più; i nomi rovesciati del glossario ("Dispel Magic, Greater") si cercano nell'ordine del testo ("greater dispel magic") e non più a cavallo di due voci di un elenco; un nome di una parola seguito da un'altra maiuscola ("Mount Othrys") o attaccato con un trattino ("Wolf-Spider") non è più un termine obbligatorio. (#32)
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
- Caratteri corrotti nei testi (#34): 14.072 sequenze riparate con `scripts/fix_mojibake.py` (8.294 nei dati base, 5.492 negli overlay italiani, 286 nel file intermedio di dndtools). Esempi: *Amiq Rasol* ora ha `Con —` (prima `Con Â-`), *Aboleth Grand* «aboleth’s», *Backblast* «Faerûn», *Cold Endurance* «0° F», *Abjurant Champion* «5 × the spell». Nel riquadro delle caratteristiche del restyling i mostri leggibili passano da 1.585 a 1.783.
  - Causa: i testi di complete-reference.com erano codificati più volte (Windows-1252 letto come latin-1, poi UTF-8 riletto come latin-1: "’" diventava "Â" + U+0092); quelli di dndtools.net erano UTF-8 letti come Windows-1252 ("Ã»" per "û"). Poi `fix_monsters.py` aveva sostituito U+0097 e U+0096 con "-" nei campi delle statistiche, perdendo il carattere: da lì vengono i 2.507 `Â-`.
  - Decodifica esatta: 9.596 coppie "Â"/"Ã" + carattere e 1.838 caratteri di controllo C1 isolati (apostrofi, lineette, virgolette, °, ×, û, é, ½).
  - Ricostruite dal contesto, dove il carattere era perso: `Â-` prima di una cifra diventa "–" (1.183: meno e intervalli, per esempio `(–1 size`, `(2–10)`), altrimenti "—" (1.324: nessun valore, per esempio `Con —`, `DR 5/—`); `Ã-` diventa "×" (24, `1d6+4/×4`); `Â1/2` diventa `1/2` (1). La regola è verificata sui byte rimasti nelle descrizioni degli stessi mostri (davanti a una cifra 427 volte su 427 "–"; nei valori come `Con`, `Str`, `Level Adjustment` e `DR x/` 92 volte su 93 "—") e sul testo dell'SRD (davanti a una cifra 652 volte "–", mai "—").
  - 98 trattini morbidi corrotti tolti (invisibili, ma impedivano di trovare "Intelligence" con la ricerca); dove spezzavano una parola a fine riga la parola è riunita ("heal ing" → "healing").
  - 8 correzioni a mano, elencate nello script con il motivo: "they¿re" → "they’re", "SelÛne" → "Selûne", "host‘s" → "host’s".
  - Da rivedere: 2 (talento *Dream of Strength*, base e overlay): "dream" e "touched" sono separati da un a capo; il trattino morbido è tolto ma le due metà non sono riunite. Resta anche "jet· black" nell'incantesimo *Ebon Eyes*: il carattere è quello della fonte, probabilmente era "jet-black".
  - Gli import non rimettono più i caratteri corrotti: `fix_monsters.py` decodifica invece di sostituire con "-", e gli script di complete-reference.com (`cref_*`), di dndtools.net (`dndtools_merge*`, `dndtools_parse_skills.py`) e l'import da Crowdin (`crowdin_sync.py`) riparano i testi in ingresso. I file in `data/i18n/crowdin/` non sono stati toccati: li scrive Crowdin e hanno ancora i testi corrotti.
  - Nuovo test `tests/test_mojibake.py`: fallisce se nei JSON ricompaiono "Â"/"Ã" seguiti da un carattere di continuazione, `Â-`/`Ã-` o caratteri di controllo C1.
- Avanzamento del caricamento: la barra compare solo quando la dimensione totale è vera; con i file compressi del sito si vedono i MB arrivati. (#42)
- Stato traduzioni usabile da tastiera; niente nome inglese uguale all'italiano a parte gli accenti; legenda delle sigle nelle Impostazioni. (#42)
- Carta di 35 razze, 23 mostri e circa 660 classi: la citazione del manuale finiva fuori dalla carta o dentro il testo, e l'indice laterale non compariva. I testi con tag in più, mancanti o tagliati a metà ora vengono chiusi prima di essere mostrati; i dati non cambiano.
- Gettone del GS: "Varies" e gli altri valori lunghi non escono più dal bordo.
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
