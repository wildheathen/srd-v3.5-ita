# Handoff — Crystal Ball (issue #32)

Stato del lavoro per chi riprende (persona o agente). Aggiornato a ogni passaggio; la cronologia sta in `CHANGELOG.md`, gli obiettivi e le decisioni nella issue #32.

Ultimo aggiornamento: 2026-12-03 sera, ramo `feat/crystal-ball-mcp` (commit locali, **niente push** senza l'ok di Davide).

## Macchine Colab accese (2026-12-03, 19:50) — come riprendere se una si spegne

Tutto il lavoro si salva su Drive "Il mio Drive/Progetto MCP D&D/" ogni 3 minuti (`ocr/en/`, `ocr/it/`, `traduzioni/`, `log/<VM>/`); una VM persa costa al massimo 3 minuti di pagine. Gli script in `/content/cb` sono quelli di `scripts/colab/` di questo ramo. Keep-alive dal PC (`keepalive.sh`, background) per `cb-big` e `cb-l4a`: Colab chiude le GPU con kernel inattivo (~20 min), vedi la sezione sotto.

| VM (config in `~/.config/colab-cli/` di WSL) | Lavoro | Per riprendere su una VM nuova |
|---|---|---|
| `cb-big`, A100 (`cb-big.json`) | `notte_drive.sh` con `TAG=cb-big BOOKS=DMG,EL,Fr,HB,Mag,PH2`: OCR inglese (DMG fatto, EL in corso), poi PHB italiano, prova di traduzione (40 voci) e lotto completo | `colab new --gpu A100`, `colab_session.sh push`, drivemount (link a Davide, Invio con `tail -f` + `setsid`, vedi `$TEMP/dm_big.sh`), poi stessa riga con le stesse variabili: salta le pagine e le traduzioni già su Drive |
| `cb-l4a`, L4 (`cb-l4a.json`) | `bench_dopo_ocr.sh` (TAG=cb-l4a), poi `oxr_retry.sh` (OXR sulla porta 8090: la 8080 è di Colab): chandra contro OXR (pagina intera e catena completa), poi embedding con RAM su CPU. L'OCR di DD (100/237 su Drive) e DM è **sospeso** | benchmark: rilanciare `bench_dopo_ocr.sh` (rifà tutto, ~1 h). OCR: `notte_drive.sh` con `TAG=cb-l4a BOOKS=DD,DM PHB_IT=0 OCR_ONLY=1 WORKERS=16` |
| `cb-g4`, G4 RTX PRO 6000 96 GB (`cb-g4.json`) | `notte_drive.sh` con `TAG=cb-g4 BOOKS=NONE PHB_IT=0`: solo traduzione, **parte 1/2** (file `/content/cb/mt_shard`); l'A100 fa la parte 0/2 | push, drivemount, `mt_shard` = `1/2`, stessa riga: riprende dalle voci già su Drive `traduzioni/mt/` |

Sul PC: scaricamento degli ZIP WotC (`wotc_archive.py --zip --filtra ...`, log in `%TEMP%\cb-wotc-zip.log`, cartella `%TEMP%\cb-drive-import\web-archive\wotc-3e`; rilanciandolo salta i file già presi), poi scansione Defender e copia su Drive.

**Keep-alive dal lato VM (ricerca del 2026-12-03):** dal 25/09/2026 la CLI non ha più un keep-alive; Colab tiene viva la VM solo con esecuzioni del kernel o connessioni attive. Un `Popen` staccato non conta. La strada documentata: eseguire il lavoro come cella bloccante nel kernel ("the code keeps running, and keeps the session busy, until it ends", API Colab). **Provato sulla T4 `cb-test` il 2026-12-03: NON basta.** Lavoro GPU nel kernel come cella bloccante, client staccato: VM chiusa tra 18 e 22 minuti. Serve una connessione del client (oggi `keepalive.sh` dal PC). Alternative da valutare: Pro+/Ultra (esecuzione in background), Colab Enterprise (timeout fino a 24 h), VM da GCP Marketplace.

## Dashboard di catalogo (ramo `feat/dashboard-aggiornata`, 2026-12-03, commit locale)

- **Fatto**: `scripts/build_dashboard.py` legge i registri `<libro>.json` e `<libro>.en.json` insieme ai file pagina (per la stessa pagina vale lo stato del registro) e conta per lingua. Test in `tests/test_build_dashboard.py`.
- **Dopo ogni nuovo import di pagine** (per esempio il resto di CW in inglese): `python scripts/build_dashboard.py` e commit di `catalogo.html` e `data/catalogo-stato.json`.
- **Numeri alla generazione**: 190 manuali; italiano 735 pagine lette e 8 con problema (5 manuali, OCR); inglese 4.405 lette e 60 con problema (22 manuali; 3.976 pagine da testo digitale, 489 da OCR).
- **Formato di `data/catalogo-stato.json`**: `pdf.it` e `pdf.en` sono elenchi; nuovi `lettura` per manuale e `totali`.
- **Manuale di una voce** (deciso da Davide il 2026-12-03): conta `source`; vale `book_id` solo se `source` non è una sigla di `data/sources.json`, oppure è `SC` o `Ci`. *Spell Compendium* ha 560 voci, *Sunless Citadel* nessuna.
- **Limite**: una voce conta per un solo manuale. Per contare le ristampe in tutti i libri servirebbe un elenco di manuali per voce.
- **Perché non `book_id` sempre**: nelle voci dell'SRD indica spesso una ristampa (barbaro in *Eberron Campaign Setting*, druido in *Sandstorm*) e toglieva a *Complete Arcane*, *Divine* e *Adventurer* incantesimi che il loro testo contiene.

## Tappa 6, distribuzione (ramo `feat/mcp-distribuzione`)

- **Fatto**: `mcp-server/README.md`, `docs/esporre-online.md`, `mcp-server/examples/`, `mcp-server/publish.ps1` e `publish.sh`; codice degli strumenti invariato; 12/12 test superati.
- **Provato** (build che richiede .NET): stdio (initialize, tools/list, chiamate ai 5 strumenti), HTTP in locale (healthz, 401, token, limite), esempio curl del README, `claude mcp add` stdio e HTTP in una configurazione temporanea.
- **In attesa di Davide**: eseguibile autonomo **mai creato**. In cache mancano `Microsoft.NET.ILLink.Tasks`, `Microsoft.NETCore.App.Runtime.{win-x64,linux-x64}`, `Microsoft.AspNetCore.App.Runtime.{win-x64,linux-x64}`, `Microsoft.WindowsDesktop.App.Runtime.win-x64`, `Microsoft.NETCore.App.Host.linux-x64`. Con il sì al download da nuget.org: `./mcp-server/publish.ps1`, poi misurare la dimensione e riprovare stdio con l'eseguibile.
- **Non provato**: ngrok (non installato né scaricato), Claude Desktop, ponte `mcp-remote`, esecuzione su Linux.
- **Risolto su `fix/mcp-revisione`**: dietro un tunnel il limite può valere per ogni utilizzatore (`CB_TRUSTED_PROXIES`), e i tentativi con token errato sono limitati.
- Il README fa clonare il repository: vale quando `mcp-server/` sarà sul ramo predefinito di GitHub.

## Revisione del connettore (ramo `fix/mcp-revisione`)

- **Fatto**: tutti i 14 punti della revisione più quelli bassi, ognuno con test che prima falliva. 193 test superati, anche con i dati migrati di `feat/modello-dati` (`CB_TEST_DATA_PATH=<cartella data>`).
- **Come è fatto**: `TolerantJson` legge i file senza bloccarsi, `LanguageDetector` riconosce la lingua, `ProvenanceBuilder` decide testo e provenienza (campi espliciti dello schema 1.0.0, poi quelli storici), `EntryText` compone il testo, `HttpServer` contiene opzioni e controlli HTTP.
- **Attenzione**: `InvariantGlobalization` sta in `mcp-server/Directory.Build.props`, così i test girano come il programma. Non spostarlo.
- **Da sapere**: fino all'unione di `feat/modello-dati` nessuna voce mostra una pagina italiana, perché i campi espliciti mancano.
- **Per la traduzione automatica**: il connettore legge `data/i18n/it-machine/<categoria>.json`, stesso formato di `data/i18n/it/`.
- **Problemi nei dati, non nel codice**:
  - `listen` usato da due abilità: già risolto su `feat/modello-dati`;
  - colonne spostate nell'equipaggiamento (es. `bolts-5`: il peso sta in "Range Increment") e oggetti senza dati (es. `light-armor`);
  - `barbarian`: testo dell'SRD ma `book_id` Eberron, p. 33; `acrobatic`: libro inglese *Song and Silence*, libro italiano *Manuale del Giocatore*;
  - livelli italiani meno completi degli inglesi (es. `accelerated-movement` perde Ranger e Vigilante).
- **Non provato**: ngrok vero (Host e `X-Forwarded-For` provati solo con richieste costruite a mano), eseguibile linux-x64 dopo le modifiche.

## Dove stanno le cose

| Cosa | Dove |
|---|---|
| PDF dei manuali (mai nel repo) | Google Drive "Il mio Drive/Progetto MCP D&D/": `pdf/` (italiani), `pdf-en/archive-org/{originali,con-testo,page-numbers}/` (inglesi); copie locali in `C:\Users\david\Desktop\D&D\` e `G:\Manuali DnD\` |
| Risultati delle sessioni Colab | Drive `prove/`, `ocr/`, `testo-en/`; copia locale grezza in `colab-out/` (ignorata da git) |
| Catalogo PDF (metadati) | `data/ocr-progress/catalogo-pdf.json` |
| Registro per pagina | `data/ocr-progress/<book_id>.json` |
| Testi OCR | `data/ocr/<book_id>/pNNN.json|.md` (italiano) |
| Testo dei PDF digitali inglesi | `data/text-en/<book_id>/pNNN.json` (in arrivo) |
| Connettore MCP | `mcp-server/` |
| Script Colab e note pratiche | `scripts/colab/README.md` |

## Stato a fine giornata (2026-12-02, 23:45) — da qui si riparte

**Rami:** tutto il lavoro è in `feat/crystal-ball-mcp` (locale, nessun push). Uniti: distribuzione (tappa 6), scraper WotC, traduzione automatica (tappa 4), correzioni del connettore dopo la revisione (193 test .NET verdi), catena notturna. Test Python: 230 superati.
**Da unire:** `feat/modello-dati` (tappa 2): la revisione ha chiesto correzioni (4 bloccanti); l'agente le stava facendo quando il PC è stato spento — riprendere da `git log feat/modello-dati` e rilanciare la revisione prima del merge.

**Notte (gira sulle VM Colab, senza il PC):**
- **A100 `cb-big`** (`--config ~/.config/colab-cli/cb-big.json`): catena `scripts/colab/notte_a100.sh` → fine OCR dei manuali inglesi scansionati (+ PHB italiano) → prova di traduzione 40 voci → lotto completo (~8.950 voci, ~6 h, ~56 unità) → copie su Drive ogni 5 minuti in `Progetto MCP D&D/ocr/` e `traduzioni/`. **Funziona solo se Drive è montato sulla VM** (`drivemount`, lo fa Davide): log in `/content/out/notte.log` e su Drive `traduzioni/notte.log`. Colab chiude la VM quando resta ferma.
- **L4 `cb-bench`**: OCR dei "Perfetto…" italiani (Combattente e Sacerdote finiti, Arcanista e Avventuriero in corso), copia su Drive `ocr/it/` ogni 2 minuti; poi si ferma e Colab la chiude.

**Domattina, in ordine:**
1. `colab sessions` e `colab usage` (entrambe le config): spegnere quello che è ancora acceso.
2. Prendere da Drive `ocr/` e `traduzioni/` → controllare la prova di traduzione (40 voci) e il riepilogo del lotto; `python scripts/mt_apply.py --dry-run` poi senza.
3. Portare nel repo: OCR (`data/ocr/<libro>/`, ricalcolando i flag ripetizioni con il controllo corretto), testo inglese dei PDF digitali (`data/text-en/`, archivio da rifare: l'ultimo tar era incompleto), testo del Web Compendium.
4. Riviste: la copia su Drive (`riviste/`, 196 file) è stata interrotta dallo spegnimento: rilanciare `cb-riviste-up.sh` (salta i file già presenti). Rifare anche *Random Encounters* (web enhancement) e verificare l'MD5 del Web Compendium su Drive.
5. Recuperare le traduzioni Crowdin di `origin/l10n_master` (dopo il merge della tappa 2).
6. Scraper WotC (versione ridotta, 414 articoli: Rules of the Game, Save My Game, Design & Development, web enhancement, errata/FAQ) avviato alle 23:44 sulla VM CPU `cb-scraper` (`--config ~/.config/colab-cli/cb-scraper.json`), scrive su Drive `web-archive/wotc-3e/`. Controllare il log e i `mancante`.
7. PR #33 aperta (push autorizzato da Davide), contiene anche la tappa 2. Controllare il CI.
8. **Drive con rclone (scope `drive.file`)**: rclone v1.76.0 in WSL (`~/.local/bin/rclone`, impronta verificata), login fatto da Davide il 2026-12-02 (remote `cbdrive`, configurazione in `~/.config/rclone/rclone.conf` di WSL: contiene il token, non va mai nel repo). Il token vede solo i file creati da rclone: la cartella di lavoro è **"Crystal Ball (rclone)"**; la vecchia "Progetto MCP D&D" per rclone è invisibile. Copia dei manuali dal PC avviata alle 23:53 con `scripts/colab/rclone_copia_manuali.sh` (interrotta dallo spegnimento: rilanciarla, salta i file già copiati; log in `%TEMP%\cb-rclone-up.log`).
   - Da fare: copiare sulle VM il file di configurazione e usare `rclone copy` al posto di `drivemount`; spostare nella cartella nuova i risultati della notte (OCR, traduzioni, archivio WotC), che finiscono nella vecchia cartella.
   - **Avviso di rclone:** il client Google condiviso di rclone viene dismesso nel 2026: Davide deve creare un proprio client ID OAuth (https://rclone.org/drive/#making-your-own-client-id) e rifare `rclone config`. Preparare le istruzioni passo passo.

## Modello dati (tappa 2) — fatto, ramo `feat/modello-dati`, commit locali

Regole: `schemas/*.schema.json` (versione 1.0.0, dichiarata in `data/schema-version.json`). Logica comune: `scripts/provenance.py`. Migrazione già applicata a `data/`: `scripts/migrate_provenance.py` (`--check` per vedere i conteggi).

- **`translation_source` e `reviewed` restano come sono.** `translation_source` dice *come* il testo è entrato, il nuovo `text_origin` dice *di chi è* il testo. Servono entrambi: `ocr` non vuol dire ufficiale.
- **Origine ufficiale solo con la prova:** almeno il 90% delle sequenze di 5 parole si ritrova in `sources/srd` (inglese) o `sources/pdf-ita` (italiano), **sotto il titolo della voce**. In italiano la maggioranza delle sezioni con quel titolo deve avere quel testo: `talentielenco.html` ha un "Colpo Terrificante" con il testo di Creare Costrutto. Mai `official_it` se `translation_source` è `ocr`.
- **Testo italiano uguale all'inglese, o inglese con poche etichette tradotte:** `language: en`, niente `text_origin`.
- **Testo tradotto solo in parte:** `language: mixed`, `text_origin: mixed` e l'elenco `translated_fields`. Conta tutto il testo che l'app mostra, anche i campi inglesi che l'overlay non copre.
- **`machine_from_en` e `community` le dichiara chi scrive il testo:** la migrazione non le tocca. Le origini ufficiali invece si ricalcolano a ogni giro.
- **Il libro si ricava dal nome, non da `source`:** negli incantesimi `SC` vuol dire Spell Compendium, in `sources.json` è Sunless Citadel (560 voci).
- **Le pagine italiane vengono da 5clone.com**, non dal "pag. N" degli overlay (vedi Problemi noti nel `CHANGELOG.md`).
- **`equipment` è escluso:** `renderEquipment` in `frontend/app.js` mostra a video ogni campo della voce.

Resta da fare:
1. Connettore MCP: legge già i campi nuovi; può usare anche `language: mixed` e `translated_fields` (oggi riconosce i testi misti da solo).
2. Pagine italiane dall'OCR: al momento vengono da 5clone, da confrontare con i manuali letti. Un valore già presente non viene sovrascritto dalla migrazione.
3. `page_pdf_en` e `page_pdf_it` sono nello schema ma ancora vuoti.
4. Aggiungere `FRUpd` a `data/sources.json` (è l'unico libro letto che manca).
5. Decidere dove vanno i manuali inglesi letti con OCR: `data/ocr/CW` e `data/ocr-progress/CW.json` sono già dell'edizione italiana, quindi si sovrascriverebbero. Proposta: `data/text-en/`.
6. Origine `community`: i file di Crowdin non dicono quali traduzioni sono approvate. Da decidere nella tappa 4.
7. Equipaggiamento: rileggere la tabella "Goods and Services" con prezzo e gruppo. Le righe doppie tolte ("Good", "Military", ecc.) erano identiche solo perché questi dati mancano.
8. Crowdin: `origin/l10n_master` ha ancora le chiavi vecchie di `listen`. L'import le separa da solo (`split_old_listen_keys`), ma vanno aggiornate su Crowdin. Alla prima sincronizzazione controllare che `listen.*` e `listen-to-this.*` abbiano i testi giusti (il testo inglese di `listen.name` è cambiato).
9. Correggere i 23 `traits` delle razze e i "pag. N" sbagliati su Crowdin.

## Agenti al lavoro (Paseo, worktree separati)

| Agente | Ramo | Compito |
|---|---|---|
| Analista Opus | `feat/modello-dati` | tappa 2: schema versionato, migrazione della provenienza, test |
| Analista Opus | `feat/traduzione-automatica` | tappa 4: pipeline di traduzione Gemma, glossario ufficiale, overlay separato |
| ~~Esecutore Sonnet~~ | ~~`feat/mcp-distribuzione`~~ | tappa 6 **fatta e unita** (merge `c3705a6`); eseguibili win-x64/linux-x64 provati |
| ~~Esecutore Sonnet~~ | ~~`feat/scraper-archivio-wotc`~~ | scraper **fatto e unito**; da lanciare su VM CPU con l'ok di Davide |
| Esploratore Haiku | (sola lettura) | slug duplicati, rami `l10n_master` e `traduzioni/completamento-it`, numeri del README |
| ~~Analista Opus~~ | (sola lettura) | revisione del connettore **fatta**: 19 punti (6 gravi: testo inglese etichettato italiano, libro/pagina da campi diversi, pagine EN come IT, avvio fragile, accenti con InvariantGlobalization, registro pagine ignorato) |
| Analista Opus | `fix/mcp-revisione` | correzioni del connettore dalla revisione, con test |

I profili Paseo adattati al progetto ("CB · …") sono in `~/.paseo/config.json`: si vedono dopo il riavvio di Paseo. Il Revisore Gemini non parte finché Paseo non rilegge la versione di Antigravity (aggiornato a 1.5.22 il 2026-12-02 dopo un'installazione corrotta).

## Verifica dei dati (2026-12-02)

- `data/equipment.json`: 9 slug duplicati con copie identiche; `data/skills.json`: slug `listen` usato da abilità e trucco (overlay mescolato) → affidati all'agente della tappa 2.
- `origin/l10n_master` (Crowdin): 16 commit non in master con traduzioni più recenti (1.591 campi degli incantesimi: scuola, livello, manuale; ~100 nomi di manuali in talenti e classi). **Da decidere con Davide** come recuperarle (merge del ramo Crowdin o import). `origin/traduzioni/completamento-it` è già tutto in master.
- README/CLAUDE.md: conteggi superati (es. mostri 312 dichiarati contro 2.154 reali) → affidati all'agente della tappa 2.

## Problemi nei dati trovati dalla revisione

- `feats/awesome-blow`: l'overlay italiano contiene il testo di un altro talento (creazione di costrutti).
- `feats/acrobatic`: due manuali diversi tra base (SRD) e overlay (Perfetto Avventuriero).
- ~1.391 incantesimi senza pagina, 1.856 mostri (complete-reference.com) senza manuale.
## Archivio web WotC (ramo `feat/scraper-archivio-wotc`)

- **Fatto (2026-12-02):** `scripts/colab/wotc_archive.py` con test (`tests/test_wotc_archive.py`), `new cpu` e `job wotc` in `colab_session.sh`. Prova dal PC su 5 snapshot veri: 5 riusciti. L'archivio intero **non** è stato scaricato.
- **Da fare:** lanciare il giro sulla VM CPU `cb-scraper` (comandi e durata, circa 11-14 ore, in `scripts/colab/README.md`); a fine giro contare i `mancante` e i `modello: pagina intera`, poi `--pdf`.
- **Da decidere:** scaricare anche gli ZIP (`link_zip`): web enhancement ed errata sono spesso ZIP, che `--pdf` non prende.
## Traduzione automatica (ramo `feat/traduzione-automatica`, tappa 4)

Codice pronto e provato in locale. **La traduzione non è ancora partita e il modello non è stato chiamato.**

1. `python scripts/mt_prepare.py` crea l'ingresso (ignorato da git) e aggiorna `docs/stima-traduzione-automatica.md`.
2. In WSL, da `scripts/colab`: `bash colab_session.sh push`, poi `bash colab_session.sh job mt --limit 40 --out /content/out/mt_prova` (prova breve) e infine `bash colab_session.sh job mt`.
3. `bash colab_session.sh log mt` mostra l'avanzamento, `fetch` scarica i risultati. Rilanciare `job mt` riprende da dove era.
4. `python scripts/mt_apply.py --dry-run`, poi senza `--dry-run`. Non tocca `data/i18n/it/`.

Decisioni che aspettano Davide:
- confermare i conflitti in `docs/glossario-conflitti.md` (il dubbio maggiore: i nomi dei maghi come *di Melf*);
- la regola per libbre, miglia e altre unità (indizi in `docs/stima-traduzione-automatica.md`). Si scrive in `mt_units.py` e si rilancia `mt_apply.py`, senza ritradurre;
- includere o no 295 voci con testo misto (`--include-mixed`) e 397 voci dei manuali in OCR (`--skip-books`);
- caricare i suggerimenti su Crowdin (`crowdin-suggestions.yml`), **mai** con l'approvazione automatica.

Attenzione: l'app non mostra ancora `it-machine` (tappa 7). Per i talenti mostra `benefit`, che l'overlay italiano non ha: anche i 119 talenti già tradotti dovrebbero quindi comparire in inglese (dedotto dal codice, non provato nell'app).

## Prossimi passi

1. Portare nel repo il testo inglese (19 PDF digitali, 4.075 pagine, `data/text-en/`) — Davide ha dato l'ok, i PDF restano fuori.
2. Portare nel repo l'OCR dei manuali italiani e inglesi, ricalcolando i flag `problema` con il controllo ripetizioni corretto (le tabelle non contano).
3. Dashboard di catalogo: cosa abbiamo, a che punto è ogni manuale, cosa manca (anche libri di sola ambientazione).
4. Ricerca semantica nel connettore (ONNX), pacchetto e istruzioni per i client, frontend (la tappa 2, modello dati, è fatta: vedi sopra).

4. Ricerca semantica nel connettore (ONNX), creazione dell'eseguibile autonomo (vedi tappa 6), tappa 2 (modello dati), frontend.
5. Revisione indipendente del codice del connettore.

## Causa trovata: Colab chiude la GPU se il kernel resta inattivo (2026-12-03)

- **Seconda A100 (`cb-big3`) persa alle ~00:39 del 03/12**, a lavoro in corso (vLLM attivo fino a 00:38:44, nessun errore nei log). Ultimo comando dal PC: 00:19. Anche la prima A100 si è chiusa ~20 minuti dopo l'ultimo comando (23:39). La L4, interrogata di continuo, non si è mai chiusa.
- Il README della CLI: *"Sessions stay alive as long as the kernel is active"*. I lavori lanciati staccati (`subprocess.Popen`) non tengono attivo il kernel.
- **Regola:** con una VM GPU accesa, dal PC gira sempre `scripts/colab/keepalive.sh SESSIONE CONFIG` (un comando ogni 4 minuti). Causa non confermata da Google, ma coerente con tutte e tre le macchine.
- **rclone sulle VM non è mai stato usato**: con Drive montato `notte_rclone.sh` copia nella vecchia cartella ed esce prima di rclone. Per decisione di Davide il token di rclone non va più sulle VM: la nuova catena `scripts/colab/notte_drive.sh` usa solo Drive montato e riprende il lavoro già salvato.
- **Salvato su Drive dalla notte** ("Progetto MCP D&D"): OCR italiano completo di CW, CD, CAr, CAd; OCR inglese di CD (204/204), CS (159/159), CW (126/162); archivio WotC completo (414 articoli + 23 PDF). Traduzione mai partita.

## Incidente: A100 persa (2026-12-03, tra 23:39 e 00:00)

L'A100 `cb-big` è sparita tra le 23:39 (ultimo comando riuscito) e le 00:00:25 (gli eventi `session_terminated` con `reason: pruned` della CLI indicano quando la CLI se n'è accorta, non quando la macchina si è chiusa). Persi l'OCR dei manuali inglesi non ancora copiato su Drive (~7 manuali) e la traduzione non partita. Cause possibili, non distinguibili con i dati raccolti:
1. **Limite di macchine in parallelo**: in quell'intervallo sono state create la VM CPU dello scraper (22:41 UTC, terza) e una VM di prova (22:59:55 UTC, quarta). Fonti non ufficiali parlano di 1 sola sessione "ad alte risorse" sui piani a pagamento.
2. **`google.colab.runtime.unassign()`** eseguito sulla VM di prova alle 23:00:01 UTC: ha chiuso la VM di prova, non è escluso che abbia colpito anche l'A100.
Regole da qui: **al massimo 2 VM in parallelo**; **mai `runtime.unassign()`** finché non è provato con una sola VM accesa; risultati copiati su Drive **ogni 5 minuti durante il lavoro**, mai solo a fine lavoro (`scripts/colab/notte_rclone.sh`).

## Lezioni (non ripetere)

- **Colab chiude le macchine ferme** (~50 minuti senza comandi): non si "prenota" una GPU lasciandola inattiva. Se è accesa, deve lavorare.
- `colab exec` a volte resta appeso: usare `timeout` e, se serve, `colab restart-kernel` (i processi lanciati staccati sopravvivono).
- `pkill -f <testo>` dentro `bash -lc` uccide anche il comando stesso: filtrare i PID con `grep "[x]..."`.
- I file oltre ~100 MB vanno caricati a pezzi; la cartella di destinazione deve esistere.
- Il controllo "ripetizioni" dell'OCR deve ignorare le tabelle (celle uguali sono normali).

## Decisioni di Davide (2026-12-02)

- Unione dei rami e gestione dei branch: decide l'agente coordinatore, con controlli (CI) dove utili. Push e PR sempre con l'ok di Davide.
- Crowdin: si può seguire il flusso, ma è poco affidabile (non mantenuto nel 2026); le traduzioni di `l10n_master` vanno recuperate come dato da verificare, dopo la migrazione della tappa 2.
- Più GPU A100 in parallelo: sì, se disponibili.

- Testi generati da PDF e testo inglese dei manuali: **sì nel repo**; PDF e immagini delle pagine: **mai**.
- Riviste: tenere solo quelle per 3.0/3.5.
- Usare le unità Colab (non il PC) per i lavori pesanti; con una GPU accesa, farla lavorare al massimo.
