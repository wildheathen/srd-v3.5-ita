# Handoff — Crystal Ball (issue #32)

Stato del lavoro per chi riprende (persona o agente). Aggiornato a ogni passaggio; la cronologia sta in `CHANGELOG.md`, gli obiettivi e le decisioni nella issue #32.

Ultimo aggiornamento: 2026-12-07 notte.

## Giro Colab dal server Hetzner (avviato il 2026-12-07 alle ~02:45) — da controllare al mattino

Il custode delle VM non è più il PC: gira sul server `hetzner` (utente `dokploy`, alias in `~/.ssh/config` del PC, chiave `hetzner_dokploy` caricata nell'agente SSH di Windows; usare `C:\Windows\System32\OpenSSH\ssh.exe`) nel container Docker `cb-colab` (login della CLI salvato in `~/cb-colab/home`). Istruzioni in `scripts/colab/README.md`, "Giro dal server".
- `cb-s0`: A100, traduzione parte 0/2; `cb-s1`: G4, parte 1/2 (90 tentativi, 3 ore). Prompt v3, ritraduzione di tutti i campi con problemi (`RETRY=tutti`), voci miste incluse (`mt_prepare.py --include-mixed`, 294 in più); restano fuori le voci dei quattro «Perfetto» (CAr, CD, CAd, CW). Lavoro: 2.973 voci. Glossario con i termini dei manuali acceso senza i 14 conflitti (`--manuali --senza-conflitti`, 3.269 termini). Per accendere anche i conflitti dopo la decisione di Davide: rilanciare con solo `--manuali` (o mettere in `MANUALI_RIFIUTATI` quelli da tenere), poi `mt_prepare.py --terms-only`.
- Punto di partenza: `stage/prev_mt.tgz` con tutte le traduzioni precedenti più le 200 voci della notte (A100 fermata alle 01:57 a 200/1407 della parte 0/2).
- Stato: `ssh hetzner "tail -n 3 ~/cb-colab/lavoro/risultati/cb-s0/giro_pc.log ~/cb-colab/lavoro/risultati/cb-s1/giro_pc.log; grep -a -E 'giro avviato|nessuna VM' ~/cb-colab/lavoro/risultati/avvio-*.log"` e `ssh hetzner docker exec cb-colab colab usage`.
- A fine giro: `scp hetzner:cb-colab/lavoro/risultati/cb-s*/out-finale.tgz`, estrarre `out/mt` sopra `colab-out/out/translate_batch/`, poi `python scripts/mt_apply.py`, `python scripts/fix_issue47.py`, test, PR. Se `cb-s1` non ha mai avuto la G4 la parte 1/2 resta da fare (rilanciare con un'altra GPU).
- Se un giro si interrompe: le copie ogni 20 minuti sono in `risultati/<sessione>/out-HHMM.tgz`; la ripresa salta le voci già fatte.

## Punto della situazione (2026-12-07, notte)

**Unito in `master` il 2026-12-06 sera:** #48 (barra in basso senza `dvh`), #49 (OCR inglese di DM e del resto di DD), #51 (issue #47: tabelle, link alle abilità, HTML; script `scripts/fix_issue47.py`), #50 (traduzione automatica nell'app: `data/i18n/it-machine/`, etichetta «Traduzione automatica, non ancora rivista»).

**Colab, giro di dicembre (ramo `feat/gpu-dicembre`):** senza Drive né login. `scripts/colab/giro_avvia.sh SESSIONE GPU STAGING [VAR=...]` (da WSL) chiede la GPU, carica script, `prev_mt.tgz` (traduzioni già fatte) e PDF, lancia `giro_dicembre.sh` sulla VM e `giro_pc.sh` sul PC, che tiene vivo il kernel, scarica una copia ogni 20 minuti in `%TEMP%\cb-giro\<sessione>\` e spegne la VM a `GIRO_FINITO`.
- `cb-dic-g4` (G4): OCR del *Libro delle Imprese Eroiche* italiano (id `BE`, 192 pagine, `OCR=BE=/content/pdf/BE-it.pdf`), poi traduzione parte 1/2.
- `cb-dic-a100` (A100): traduzione parte 0/2.
- Lavoro: 2.551 voci con l'inglese cambiato (correzioni #34, #39, #47) più i campi con `seconda_persona`, `termine_errato`, `termine_mancante`, `inglese_residuo` (prompt v3: «tiro salvezza», «perfetto», niente imperativi).
- Dopo: copiare i risultati in `colab-out/out/translate_batch/` (sopra quelli vecchi), `python scripts/mt_apply.py`, poi `python scripts/fix_issue47.py` (bilancia l'HTML anche in `it-machine`), test. OCR: `python scripts/import_ocr.py <cartella>/ocr-batch/it --lang it --books BE`, poi `scripts/build_dashboard.py` e `scripts/build_glossary_manuali.py`.

**Telefono:** il difetto della barra che sale non si riproduce né in Chrome headless né nel Chrome 124 di un emulatore Android (Pixel 7, `cb-pixel`, pilotabile con `adb forward tcp:9333 localabstract:chrome_devtools_remote`): filtri, tastiera, scorrimento, testo grande. La #48 copre solo i browser senza `dvh`. Serve uno screenshot dal telefono di Davide.

**Qualità della traduzione automatica (campione del 2026-12-06):** leggibile, ma con errori anche nelle voci «ok»: parole inglesi rimaste, seconda persona, «salvataggio», termini del glossario su nomi comuni («una particolare Falsificare»), «di superbia» per *masterwork*.

## Punto della situazione (2026-12-04, notte)

Ramo `feat/integrazione-dicembre`: unisce verso `master` i lavori finiti. Gli altri sono su rami propri.

| Lavoro | Stato | Dove |
|---|---|---|
| #34 caratteri corrotti | finito, unito | `fix/issue-34-caratteri` |
| #35 filtri e manuali della campagna | finito, unito; restano i punti 4 (scuole miste) e 6 (tipi di mostro strani) | `fix/issue-35-filtri` |
| #36 link alle voci e #40 rimandi | finiti, uniti (#40 sta dentro #36) | `fix/issue-36-link` |
| #39 valori in inglese | unito in gran parte; 110 incantesimi non hanno valori neanche in inglese | `fix/issue-39-valori-inglesi` |
| #41 filtri persi | finito, unito | `fix/issue-41-filtri-persi` |
| Glossario dai manuali | unito, spento: servono le scelte di Davide sui 12 conflitti (`docs/glossario-manuali-conflitti.md`) | `feat/glossario-manuali` |
| Termini ufficiali nella traduzione | unito | `feat/mt-glossario` |
| #38 offline e caricamento, compresa la cache delle etichette | unita al restyling, da provare e pubblicare | `feat/integra-revamp-offline` |
| Secondo giro del restyling, #42, tabelle più belle | in corso | `feat/revamp-grafico` |
| #37 indice delle Regole | da iniziare, dopo il restyling | |
| #44 nomi inglesi di 7 domini, #45 testo più scorrevole | aperte, da iniziare | |

**Nell'unione**: #36 e #41 cambiavano entrambe il cambio di scheda. Ora c'è una sola funzione, `activateTab` (async): salva lo stato, aggiorna l'indirizzo, riempie i filtri, ripristina lo stato. Con un link diretto decide l'indirizzo quale voce è aperta. Chi unisce #38 e il restyling deve tenere questa versione.

**Deciso da Davide**: con i manuali della campagna attivi le voci senza manuale (1.856 mostri) restano visibili e segnate «Senza manuale». Il loro manuale va trovato.

**Da verificare**: sul telefono di Davide la pagina si è aperta larga come sul computer. La pagina pubblicata ha il `viewport` giusto; ipotesi non verificata: «Sito desktop» attivo in Chrome.

**Macchine Colab**: A100 (`cb-big`) e G4 (`cb-g4`) ritraducono i testi con termini mancanti (399 e 424 voci, log `/content/out/mt_retry.log`); la L4 (`cb-l4a`) legge con l'OCR DD, poi DM. Alle 23:30 vLLM si era bloccato sulla G4 a metà lavoro (0 token/s, poi `Connection error`): la scheda era sana, è bastato rilanciare.

## Revamp grafico (ramo `feat/revamp-grafico`, 2026-12-03, commit locali)

Restyling dell'app guidato dalla skill Impeccable. Passi: critica e brief (fatti), scelta della direzione (**aspetta Davide**), poi DESIGN.md e restyling di `index.html`, `frontend/style.css` e del markup generato da `frontend/app.js`, senza toccare dati, filtri, ricerca, virtual scrolling, i18n e `localStorage`.

- Critica: `docs/design/critica-2026-12-03.md` (19/40, 22 rilievi; quelli sui dati e sui comportamenti nuovi sono segnati "no" o "decide Davide").
- Prodotto: `PRODUCT.md`. Direzioni proposte: `docs/design/direzioni-2026-12-03.md` (A carte sul tavolo, B scheda del personaggio, C strumento moderno pulito).
- Mockup delle tre direzioni, ciascuna con due varianti, in `docs/design/mockup/` (aprire `index.html`). Sono generati da `_genera.py` a partire da `_body.html`, `_base.css` e `_<direzione>.css`; gli screenshot stanno in `shots/`. Davide li guarda e sceglie: **in attesa di Davide**. Ha già detto sì ai comportamenti nuovi più utili: Indietro ed Esc chiudono il dettaglio; nei Preparati «Lancia» con gli slot rimasti, Annulla e «Nuovo giorno»; «Prepara» nel dettaglio.
- 2026-12-03, più tardi: Davide ha scelto **A · Carte sul tavolo**. Ci sono cinque varianti di A e il pannello laterale del desktop (Preparati fissati, scheda «Chiedi» per la futura chat MCP; idea in `docs/design/idee-future.md`). Screenshot con `_screenshot.sh`. **In attesa di Davide:** quale variante di A; poi DESIGN.md e restyling dell'app.
- 2026-12-03, sera: Davide ha scelto la **variante 3 (colori pieni)**, senza icone, con tema scuro dal sistema e pannello aperto da 1680 px. `DESIGN.md` è scritto e il restyling è fatto (`index.html`, `frontend/style.css`, `frontend/app.js`, stringhe nuove in `frontend/i18n/*.json`).
  - pytest: 507 passati, 8 saltati (overlay automatico non ancora generato).
  - Verificato nel browser a 390, 1440 e 1920 px, tema scuro e chiaro.
  - Rilevatore di Impeccable: restano tre avvisi. Due sono falsi positivi (il contrasto delle righe, il cui fondo sta in uno pseudo-elemento, e il grigio su colore a 5,8:1); il terzo è solo un consiglio sulla spaziatura.
  - ~~In attesa di Davide: prova dell'app e push.~~ Superato dall'unione qui sotto.
  - Da fare dopo, fuori dal restyling: dati (codifica «Â-», doppioni nei filtri), indice delle pagine di Regole. Routing (#36) e uso offline (#38) sono fatti.
- 2026-12-07: **unione con master** nel ramo `feat/integra-revamp-offline` (worktree `C:/Users/david/.paseo/worktrees/2ti2e6ty/cb-integra`, da `origin/master` a `12a5fce2`), commit locali, niente push. Prima `origin/feat/revamp-grafico`, poi `origin/fix/issue-38-offline`.
  - Tenuto tutto di master: `fitAppHeight()` e righe fisse `main`/`.bottombar` nel blocco del telefono, `mergeMachineOverlay` ed etichetta «Traduzione automatica, non ancora rivista», `sameBookName`/`explicitPage` («pag. 214» per *Clone*), `activateTab` unica, routing #36, stato delle schede #41, manuali della campagna #35 (le Impostazioni del restyling usano la stessa chiave e le stesse funzioni).
  - Tolta `openFromAddress` del restyling (anticipava il routing della #36); `#/preparati` sul desktop apre il pannello come voleva il restyling.
  - Con la #38: la traduzione automatica è caricata anche per l'indice leggero e i pezzi (`loadDataOverlay(category, folder)` fonde `it` e `it-machine` della stessa cartella); l'indice porta `language`; `build_site.py` copia tutti gli script di `frontend/`; `sw.js` salva `text-index.js` e `tables.js` all'installazione; il deploy usa `build_site.py` (le righe `sed`/`cp` del restyling non servono più).
  - Test adattati (comportamento cambiato apposta da un ramo, non conflitti): troll in `tests/test_short_fields.py` (etichette dentro `<abbr>` dei suggerimenti), `tests/test_frontend_tables.py` (il deploy ora passa da `build_site.py`), `tests/test_build_site.py` (la lista attesa include la traduzione automatica; il banco carica anche `readJsonWithProgress`).
  - **In attesa di Davide:** prova dell'app (anche installata e senza rete) e push del ramo; poi chiudere `feat/revamp-grafico` e `fix/issue-38-offline`.
- Bozze delle issue (non pubblicate) in `docs/issue-bozze/` (9 file, uno per argomento). **In attesa:** sì di Davide, poi le pubblica il coordinatore.
- Il motore di Impeccable si usa con `DO_NOT_TRACK=1` e `IMPECCABLE_NO_UPDATE_CHECK=1`; niente hook, login, upload, `npx`.

## Prossimi lavori decisi con Davide (2026-12-03 sera)

1. **Glossario nella traduzione** (ramo `feat/mt-glossario`, agente al lavoro): il modello riceve i termini ufficiali ma non li usa (Flame Strike -> "colpo di fiamma" invece di "Colpo Infuocato"; "(Su)" invece di "(Sop)"). Correzione: pre-sostituzione dei termini nel testo inglese, abbreviazioni dei poteri corrette dopo, ritraduzione solo dei campi segnati. Prova prima/dopo sulla GPU prima del lotto.
2. **Glossario ufficiale dai manuali** (approvato da Davide): affiancare i nomi di incantesimi, talenti e abilità tra edizione inglese e italiana dello stesso manuale (PHB, Perfetto Arcanista/Avventuriero/Sacerdote/Combattente: OCR italiano + testo o OCR inglese) per ricavare le traduzioni dell'editore, per manuale. I termini oggi presi da Crowdin (3.094 su 3.215; 1.481 già ritrovati nell'SRD italiano) diventano "ufficiale, da manuale". Prima serve l'import nel repo del PHB italiano e dei manuali inglesi letti il 2026-12-03. **Fatto il primo passo** (ramo `feat/glossario-manuali`, commit locali): vedi la sezione "Glossario dai manuali" qui sotto.
3. **Pipeline OCR per le scansioni future**: OXR due passate (pagina intera + catena completa), chandra solo sulle pagine in disaccordo (soglia 0,95), tabelle da OXR. Misurato su 29 pagine pulite: 97,9% come chandra in ~28% di tempo in meno. Da verificare su pagine scansionate con il PDF digitale dello stesso manuale come riferimento (Complete Arcane, Magic Item Compendium).
4. **Revamp grafico** (ramo `feat/revamp-grafico`): direzione A "Carte sul tavolo", variante 3 "Colori pieni" senza icone (scuola e tipo in testo), tema chiaro e scuro, pannello laterale aperto da 1680 px (Preparati + posto per la futura chat MCP, vedi `docs/design/idee-future.md`).

## Glossario dai manuali (ramo `feat/glossario-manuali`, 2026-12-03, commit locali)

- **Fatto**: `scripts/build_glossary_manuali.py` scrive `data/glossary_manuali.csv` (EN, IT, tipo, libro, pagina_en, pagina_it, metodo, confidenza, più `pdf_en`, `pdf_it` e `prova`) e `docs/glossario-manuali-conflitti.md`. Test in `tests/test_build_glossary_manuali.py`. Si rilancia dopo ogni nuovo import di pagine (circa 35 secondi).
- **Metodo**: blocchi di definizione (incantesimi: titolo + scuola + `Level:/Livello:`; talenti: titolo + `Benefit:/Beneficio:`; abilità: `NOME (INT)`; classi: `Hit Die:/Dado Vita:`; privilegi: etichette `(Ex)/(Str)` dentro due classi abbinate, in ordine). L'ordine non serve: l'edizione italiana è in ordine alfabetico italiano, anche le tabelle sono rinumerate. Si abbina per **impronta** del contenuto (dadi, bonus, CD, pagine citate, caratteristiche, livelli, gradi, monete, componenti, righe della tabella di classe, nomi già abbinati citati nel testo) con vincoli rigidi (scuola e livelli, tipo di talento, caratteristica chiave, Dado Vita e punti abilità). Si accetta solo la coppia migliore in entrambe le direzioni con distacco dal secondo candidato.
- **Numeri** (misurati il 2026-12-03): 1.073 coppie (758 incantesimi, 181 talenti, 42 abilità, 5 caratteristiche, 58 classi, 29 privilegi); 991 a confidenza alta. Contro `data/glossary_official.csv`: **998 confermate, 63 nuove, 12 in conflitto**. Dove il confronto è possibile l'accordo è del 98,8% (998 su 1.010). Un nome uguale a una voce di altro tipo del glossario conta come nuovo (l'incantesimo *Heal* = "Guarigione" contro l'abilità *Heal* = "Guarire"; il privilegio *Moment of Clarity* contro l'incantesimo omonimo). 12 nomi scartati per errore di OCR.
- **Copertura** (coppie su blocchi inglesi trovati): incantesimi 88% nel PHB, 75-91% nei Perfetti; abilità 95% nel PHB; talenti 57% nel PHB, 35-58% nei Perfetti (molti hanno un'impronta povera, "+2 a due abilità"); classi 80% nel PHB, 39-53% nei Perfetti; privilegi 0-20% (solo dove le due classi hanno la stessa sequenza di etichette).
- **Errori di OCR trovati** (non entrano nel glossario, elenco nel rapporto): *Mantello del caos* due volte come titolo a p. 256 del PHB (il secondo è *Martello del caos*, che le liste di p. 189 riportano giusto), *Robustesza Migliorata* (Perfetto Combattente; anche il titolo *Robustesza* del PHB, file `p100`), *Occchi Infuocati*, *Stretta di Piedra*, *Valanga Obbiediente*, *Scugno segreto di Leomund*, *Colpo Dirompende* e altri. *W contro Incantesimo Migliorato* (PHB, file `p094`) non è abbinato.
- **Refusi di Crowdin trovati** (tra i conflitti): *Dimora Nascosa di Leomund* e *Tramutare Roccia in Lava*; il manuale stampa *Dimora Nascosta* e *Trasmutare*. Per *Draconic Heritage* Crowdin ha "Eredità Draconico", il Perfetto Arcanista stampa *Retaggio Draconico* (29 volte).
- **Pagine**: `pagina_en`/`pagina_it` sono il numero stampato (dal PDF digitale o dal piè di pagina letto dall'OCR); se manca, `pdf N`. `pdf_en`/`pdf_it` danno sempre il file `pNNN.json`.

### Aspetta Davide

1. **I 12 conflitti** in `docs/glossario-manuali-conflitti.md`: per ognuno, forma del manuale o del glossario. Da guardare in particolare *Augment Familiar* = "Aumentare famiglia" (4 volte nel Perfetto Combattente, anche nella lista degli incantesimi: "Il famiglia dell'incantatore"; refuso dell'edizione italiana o OCR?), *Ventriloquism* = "Ventriloco", *Tenser's Transformation* (il PHB tiene il nome del mago, l'SRD scrive "Trasformazione del Mago").
2. **Accendere la precedenza** dei manuali nel glossario della traduzione. È pronta, spenta: `python scripts/build_official_glossary.py --manuali` (prima `--check --manuali` per vedere i numeri). Regola: SRD italiano > manuale > Crowdin, solo coppie a confidenza alta; i termini che Davide vuole tenere come sono vanno in `MANUALI_RIFIUTATI` (in cima allo script). Misurato oggi: 895 termini Crowdin confermati (cambia solo `Origine` in `manuale`), **10 sostituiti** (i conflitti di incantesimi e talenti; restano fuori *Tenser's Transformation*, che si aggiunge come termine nuovo accanto a "Transformation" dell'SRD, e *Temple Raider of Olidammara*, a confidenza media; l'incantesimo *Heal* non si aggiunge perché il glossario ha già il termine *Heal* per l'abilità, "Guarire"), 53 aggiunti con Description `[Manuali] <tipo> (<libro>)`, 13 termini dell'SRD confermati, nessuno toccato. Test: `tests/test_glossario_precedenza.py`. Dopo l'accensione va rilanciata la preparazione della traduzione (`scripts/mt_prepare.py`).
3. **Push**: tutto è in commit locali.

### Prossimi passi possibili

- Talenti: più segnali per quelli con impronta povera (le tabelle dei talenti, i rimandi tra capitoli).
- Oggetti magici, condizioni e termini di regola (il glossario del PHB, la riga "Prezzo/Price" degli oggetti): non ancora coperti.
- Rilanciare quando arriva il resto di CW in inglese.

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

## Pendenze sui dati (2026-12-03, ramo `feat/pendenze-dati`, commit locali)

### Aspetta Davide

1. **Nome italiano di 4 manuali.** Crowdin e il catalogo `data/sources.json` non sono d'accordo, e nel repo non c'è una prova certa:

   | Manuale | Crowdin (ora nell'overlay) | Catalogo |
   |---|---|---|
   | Complete Mage (207 campi) | Perfetto Mago | Mago Completo |
   | Miniatures Handbook (45) | Manuale Delle Miniature | Manuale delle Miniature (così anche nel *Perfetto Arcanista* letto con l'OCR) |
   | Sandstorm (2, altri 62 in inglese) | Tempesta di sabbia | Sabbia e Polvere |
   | Oriental Adventures (1) | Cronache Orientali | Oriental Adventures (*Perfetto Sacerdote*, OCR `p012`: "Avventure Orientali") |

2. **Correggere su Crowdin** (`docs/crowdin-da-correggere.csv`, rigenerato con `scripts/crowdin_dubbi.py` dai valori di Crowdin, 2.593 righe al 2026-12-07): 925 manuali di un altro libro, 297 pagine di un altro libro, 195 livelli con una classe di un'altra voce, 333 pagine sbagliate (con il valore giusto), 843 pagine senza prova. Overlay e import sono già corretti da `scripts/fix_manuali_crowdin.py`. Più il testo di `awesome-blow.desc_html`.
3. **Titolo inglese di FRUpd**: nel catalogo c'è solo il nome del file, "Faerun Update 1".
4. **Push**: tutto è in commit locali.

### 1. Tappa 2: i 4 punti bloccanti

Il testo della revisione non è nella issue né nei commit: è nel messaggio delle 22:25 UTC del 2026-12-02 all'agente di `feat/modello-dati`.

| Punto | Stato | Misura |
|---|---|---|
| 1. la CI non installa `jsonschema` | risolto | test completi con le sole librerie della CI (le altre bloccate): 393 superati |
| 2. import Crowdin rotto senza file inglese | risolto | i 2 test falliscono col codice di prima, passano ora |
| 3. inglese marcato italiano | **era risolto solo per le abilità** | 117 talenti "italiani" mostravano le regole inglesi: corretta l'app. 10 incantesimi avevano tabelle inglesi: ora `mixed` |
| 4. `official_it` sul talento sbagliato | risolto | controllo indipendente su tutte le sezioni dell'SRD italiano: 118 ufficiali, 0 sospetti |

Con il codice di prima di `8c87413` falliscono 18 test.

**Seconda revisione (Gemini 4 Neon, su `af1ddb66`): "non unire", 11 punti.** Tutti misurati prima di accettarli:

| Punto | Esito |
|---|---|
| 1. libro e pagina falsi negli incantesimi | vero (225 misurati, più i 47 con testo dell'SRD): corretto |
| 2. etichetta automatica persa | vero nel codice, 0 voci colpite oggi: corretto |
| 3. `reviewed` resta vero se cambia il testo | vero nel codice, 0 voci colpite: corretto |
| 4. l'app nasconde regole inglesi più complete | vero: ora stanno in un riquadro da aprire |
| 5. export parziale cancella voci; file scritto a metà | vero: corretto |
| 6. "Con" sembra italiano; tabelle inglesi | vero: corretto |
| 7. pagina di un libro su un altro | vero nel codice: corretto |
| 8. `language: it` su voce senza testo | vero nel codice: corretto |
| 9. `listen` con chiavi vecchie e nuove insieme | **respinto**: `listen.benefit` non è più nel file inglese, quindi Crowdin toglie insieme tutte le chiavi vecchie |
| 10. schemi | accettato per la voce italiana; **rinviato** per `page` e `ocr-progress`: quei file li sta scrivendo il coordinatore |
| 11. test deboli | accettato in parte; `is_machine_text` un test ce l'ha (`test_machine_translation.py`) |

**Terza revisione (Revisore Gemini, sui 6 commit fino a `869272e7`): nessuna provenienza falsata né dati persi, 14 difetti.** Tutti verificati e corretti, ognuno con un test che falliva sul codice e sui dati di `869272e7` (provato in un worktree temporaneo). I test deboli 11-14 sono stati provati anche rompendo il dato in una copia: il test vecchio passava, il nuovo fallisce.

| Punto | Esito | Misura |
|---|---|---|
| 1. testo dichiarato automatico ma inglese marcato `it` | corretto | `language` misurato anche per le origini dichiarate |
| 2. Crowdin: voce nuova senza `unverified_fields`; `table_html` come campo breve | corretto | `table_html` sta in `MAIN_TEXT`: 0 voci cambiano lingua o origine |
| 3. `fix()` cancella tutti gli `unverified_fields`; KeyError senza `page_printed_it` | corretto | |
| 4. `fix_reprints` sceglieva il libro della pagina, non il più simile | corretto | 15 incantesimi cambiano `book_id` |
| 5. pagina di un altro libro su `book_id` | corretto | incantesimi: prima 18 pagine di un altro libro, ora 0; talenti 8 pagine corrette e 20 aggiunte, 1 classe, 2 abilità, 1 razza |
| 6. citazione incoerente | corretto | prima 71 citazioni con la pagina di un altro libro letto e 25 con il titolo altrove; ora 1 (*Scent*: il titolo sta a p. 180 di due libri, non si sceglie) |
| 7. un libro di una pagina; titoli in Title Case; `RotW` | corretto | |
| 8. `source_book` tradotto sotto "EN" | corretto | un `source_book` non tradotto (2.205 talenti) si comporta come prima |
| 9. riassunto inglese sopra gli incantesimi `mixed` | corretto come chiesto | 18 voci; 12 sono italiane oltre il 64% |
| 10. riquadro "Testo inglese" vuoto | corretto | 0 casi oggi |
| 11-14. test deboli | rafforzati | |

Le correzioni successive a `869272e7` non hanno avuto un'altra revisione indipendente.

### 2. Traduzioni di Crowdin

- Entrati **1.693 campi**, tutti in `unverified_fields`: 1.591 incantesimi, 81 talenti, 21 classi. Persi: 0. Le chiavi vecchie di `listen` le ha separate `split_old_listen_keys`.
- **1 conflitto** con una traduzione già presente: `classes/akodo-champion`, manuale. C'era "Perfetto Arcanista" (libro sbagliato), tenuto "Cronache Orientali", da verificare. Gli altri 1.692 erano ancora in inglese.
- Scuole: una sola resa per scuola, uguale a quella già usata. Livelli: 235 su 235 con le stesse classi e gli stessi numeri dell'inglese.

### 3. Pulizia dei dati

- **Equipaggiamento**: 269 voci, si rigenera con `python scripts/parse_srd.py equipment`. 22 slug nuovi (es. `lock-good`) e 29 tolti: **su Crowdin vanno aggiornati**; finché arrivano le chiavi vecchie, l'import le ignora e tiene le traduzioni nuove.
- **Libri**: `python scripts/fix_books.py --check`. Dopo un merge dei dati va rilanciato, **dopo** `migrate_provenance.py` (che calcola `text_origin` e il primo `book_id`), e di nuovo quando arrivano nuovi manuali in `data/text-en/`: più testi, più prove.

**Regola generale sui campi del libro:**

| Campo | Significato | Ci si può fidare? |
|---|---|---|
| `book_id` | il libro da cui viene **il testo** della voce | sì dove c'è la prova nei manuali letti; altrimenti è ancora quello ricavato dal nome |
| `page_printed_en` | pagina di `book_id`, mai di un altro libro | come sopra; manca dove il testo c'è ma non si trova il titolo, o le pagine lette non hanno numero stampato (CD, CS, CW) |
| `manual_name` / `source_book` + `reference` / `source_page` | **citazione** che l'app mostra: una stampa vera della voce, che può essere una ristampa | sì come coppia; può essere un libro diverso da `book_id` |
| `source` | sigla del catalogo da cui la voce è entrata (per i *Complete* è il libro vero); il filtro per manuale degli incantesimi usa questo | le tre sigle sbagliate note sono corrette; alcuni valori non sono sigle (`dndtools`, `expanded-psionics-handbook`) |

Se il testo sta in più libri vince quello a cui somiglia di più; a parità resta quello che c'è. Se il testo dell'SRD sta nel Player's Handbook, il libro è `PH`: delle 151 voci con `source` SRD e un `book_id` diverso da SRD, quelle davvero sbagliate erano 29 (più 18 incantesimi).

Come la applica `scripts/fix_books.py` (dettagli nella sua docstring):
- **prova del titolo**: il titolo della voce su quella pagina del libro letto, in maiuscolo o in Title Case, anche a rovescio ("Status, Greater" = "Greater Status"). Se il titolo sta su due pagine vicine (tabella dei talenti, intestazione di una classe) vale quella dove comincia il testo della voce, e almeno metà delle sue prime 6 sequenze di parole deve stare lì o sulla pagina dopo;
- **pagina**: cambia solo se quella dichiarata non ha il titolo; si toglie solo con una prova contro (oltre l'ultima pagina, o è la pagina del titolo in un altro libro);
- **libro**: da un libro non letto ci si sposta solo se il testo sta nel libro di `source` o in quello della citazione. Se il libro dichiarato ha il titolo ma non il testo, e l'altro non ha il titolo, il testo è di un'altra voce: non si sposta niente (*Improved Enlarge* ha il testo di *Enlarge Person*);
- **citazione**: se il titolo non sta alla pagina citata e sta a quella pagina di un solo altro libro letto, cambia il nome del libro; se il libro citato è letto e il titolo sta su una sola pagina, cambia la pagina. La citazione italiana dell'overlay segue solo se era il nome inglese non tradotto;
- la regola del libro più simile vale solo per gli incantesimi. Per talenti e classi cambia solo la pagina.

- **Da guardare**: 1.336 incantesimi di libri non letti e 31 con il testo non ritrovato (gli altri 2.236 sono provati, 20 sono troppo corti; conteggi del 2026-12-03 mattina, non rifatti); `source_url` di `barbarian` e simili punta ancora alla pagina dndtools del libro vecchio.
- **Da guardare dopo la terza revisione** (misurati, non corretti):
  - *Improved Enlarge* e *Improved Reduce* (Savage Species, titolo a p. 67) hanno un testo che nel Savage Species non c'è e nel PH sì (0,88 e 0,91): per *Improved Enlarge* è quello di *Enlarge Person*, l'altro non l'ho controllato a mano. Va ripreso il testo giusto;
  - *Lion's Roar*: a p. 92 del Tome of Battle c'è il titolo ma non il testo (somiglianza sotto 0,3): con ogni probabilità è la manovra omonima, quindi la citazione "Tome of Battle p. 92" è sbagliata (il libro ora è lo Spell Compendium, p. 133);
  - *Scent*: titolo a p. 180 sia nel Book of Exalted Deeds sia nello Spell Compendium, citazione "Serpent Kingdoms p. 180" lasciata;
  - 264 incantesimi hanno in `reference` (inglese) un "pag. N": sembrano pagine italiane, la migrazione non le usa;
  - (misure fatte con il primo prototipo dello script, prima delle ultime regole sui titoli) 3 talenti somigliano di più a un altro libro letto (*Deft Strike* Draconomicon 0,85 contro Complete Adventurer 0,80; *Tactile Trapsmith* Complete Scoundrel 1,00 contro 0,74; *Sunder* 3.0 Psionics Handbook 0,66): la regola del libro più simile non è applicata ai talenti;
  - 15 talenti citano un libro non letto con la pagina del titolo in un libro letto (es. *Daunting Presence*, Libris Mortis p. 25 = Miniatures Handbook p. 25): non corretti, la correzione della citazione vale solo per gli incantesimi.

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
  - equipaggiamento, `barbarian` e `acrobatic`: corretti il 2026-12-03;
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
**Unito:** `feat/modello-dati` (tappa 2, merge `4252d93`); verifica dei 4 punti bloccanti in "Pendenze sui dati".

**Notte (gira sulle VM Colab, senza il PC):**
- **A100 `cb-big`** (`--config ~/.config/colab-cli/cb-big.json`): catena `scripts/colab/notte_a100.sh` → fine OCR dei manuali inglesi scansionati (+ PHB italiano) → prova di traduzione 40 voci → lotto completo (~8.950 voci, ~6 h, ~56 unità) → copie su Drive ogni 5 minuti in `Progetto MCP D&D/ocr/` e `traduzioni/`. **Funziona solo se Drive è montato sulla VM** (`drivemount`, lo fa Davide): log in `/content/out/notte.log` e su Drive `traduzioni/notte.log`. Colab chiude la VM quando resta ferma.
- **L4 `cb-bench`**: OCR dei "Perfetto…" italiani (Combattente e Sacerdote finiti, Arcanista e Avventuriero in corso), copia su Drive `ocr/it/` ogni 2 minuti; poi si ferma e Colab la chiude.

**Domattina, in ordine:**
1. `colab sessions` e `colab usage` (entrambe le config): spegnere quello che è ancora acceso.
2. Prendere da Drive `ocr/` e `traduzioni/` → controllare la prova di traduzione (40 voci) e il riepilogo del lotto; `python scripts/mt_apply.py --dry-run` poi senza.
3. Portare nel repo: OCR (`data/ocr/<libro>/`, ricalcolando i flag ripetizioni con il controllo corretto), testo inglese dei PDF digitali (`data/text-en/`, archivio da rifare: l'ultimo tar era incompleto), testo del Web Compendium.
4. Riviste: la copia su Drive (`riviste/`, 196 file) è stata interrotta dallo spegnimento: rilanciare `cb-riviste-up.sh` (salta i file già presenti). Rifare anche *Random Encounters* (web enhancement) e verificare l'MD5 del Web Compendium su Drive.
5. ~~Recuperare le traduzioni Crowdin di `origin/l10n_master`~~ fatto il 2026-12-03 (vedi "Pendenze sui dati").
6. Scraper WotC (versione ridotta, 414 articoli: Rules of the Game, Save My Game, Design & Development, web enhancement, errata/FAQ) avviato alle 23:44 sulla VM CPU `cb-scraper` (`--config ~/.config/colab-cli/cb-scraper.json`), scrive su Drive `web-archive/wotc-3e/`. Controllare il log e i `mancante`.
7. PR #33 aperta (push autorizzato da Davide), contiene anche la tappa 2. Controllare il CI.
8. **Drive con rclone (scope `drive.file`)**: rclone v1.76.0 in WSL (`~/.local/bin/rclone`, impronta verificata), login fatto da Davide il 2026-12-02 (remote `cbdrive`, configurazione in `~/.config/rclone/rclone.conf` di WSL: contiene il token, non va mai nel repo). Il token vede solo i file creati da rclone: la cartella di lavoro è **"Crystal Ball (rclone)"**; la vecchia "Progetto MCP D&D" per rclone è invisibile. Copia dei manuali dal PC avviata alle 23:53 con `scripts/colab/rclone_copia_manuali.sh` (interrotta dallo spegnimento: rilanciarla, salta i file già copiati; log in `%TEMP%\cb-rclone-up.log`).
   - Da fare: copiare sulle VM il file di configurazione e usare `rclone copy` al posto di `drivemount`; spostare nella cartella nuova i risultati della notte (OCR, traduzioni, archivio WotC), che finiscono nella vecchia cartella.
   - **Avviso di rclone:** il client Google condiviso di rclone viene dismesso nel 2026: Davide deve creare un proprio client ID OAuth (https://rclone.org/drive/#making-your-own-client-id) e rifare `rclone config`. Preparare le istruzioni passo passo.

## Modello dati (tappa 2) — fatto, ramo `feat/modello-dati`, commit locali

Valori brevi (gittata, durata, tipo del mostro...): `python scripts/translate_short_fields.py`, da rilanciare dopo un merge dei dati o un cambio dei nomi italiani. L'origine di ogni valore sta in `field_origin`, campo facoltativo aggiunto senza cambiare la versione dello schema (#39): lo schema delle pagine la fissa a 1.0.0.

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
4. ~~Aggiungere `FRUpd` a `data/sources.json`~~ fatto il 2026-12-03.
5. Decidere dove vanno i manuali inglesi letti con OCR: `data/ocr/CW` e `data/ocr-progress/CW.json` sono già dell'edizione italiana, quindi si sovrascriverebbero. Proposta: `data/text-en/`.
6. Origine `community`: i file di Crowdin non dicono quali traduzioni sono approvate. Da decidere nella tappa 4.
7. ~~Equipaggiamento: rileggere la tabella "Goods and Services"~~ fatto il 2026-12-03.
8. Crowdin: `origin/l10n_master` ha ancora le chiavi vecchie di `listen`. L'import le separa da solo (`split_old_listen_keys`), ma vanno aggiornate su Crowdin. Alla prima sincronizzazione controllare che `listen.*` e `listen-to-this.*` abbiano i testi giusti (il testo inglese di `listen.name` è cambiato).
9. ~~Correggere i 23 `traits` delle razze~~ fatto il 2026-12-03. I "pag. N" su Crowdin: elenco pronto in `docs/crowdin-da-correggere.csv`.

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

- ~~`feats/awesome-blow`, `feats/acrobatic`~~ corretti il 2026-12-03 (su Crowdin restano da correggere).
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
- ~~la regola per libbre, miglia e altre unità~~ fatta il 2026-12-07 (vedi CHANGELOG); restano i gradi Fahrenheit;
- includere o no 295 voci con testo misto (`--include-mixed`) e 397 voci dei manuali in OCR (`--skip-books`);
- caricare i suggerimenti su Crowdin (`crowdin-suggestions.yml`), **mai** con l'approvazione automatica.

### Nomi ufficiali e ritraduzione (ramo `feat/mt-glossario`, 2026-12-03, commit locali)

Problema misurato dal coordinatore sulle prime 3.732 voci: 892 campi di testo su 2.045 da rivedere, il più frequente `termine_mancante` (1.336). Cambiato, senza chiamare il modello:
- **Sigle** (Su)/(Ex)/(Sp) -> (Sop)/(Str)/(Mag) (verificate nel glossario dell'SRD italiano): le corregge `mt_apply.py`, che ricontrolla anche ogni campo con le regole attuali. Non serve ritradurre.
- **Pre-sostituzione** (`mc.presubstitute`, prompt versione 2): i nomi del glossario riconosciuti con sicurezza vanno al modello già in italiano. Su `mt_batch.jsonl`: 4.934 voci su 8.950 hanno almeno una sostituzione (4.723 senza contare le sigle), 44.401 sostituzioni. Per regola: maiuscole 17.231, corsivo 13.892, sigle 11.729, "*X* spell" 785, elenchi "5th—" 764. 893 nomi si trovano solo al plurale e non si sostituiscono. Campione guardato a mano: 30 sostituzioni su 30 giuste, dopo aver corretto due regole che sbagliavano ("Undulating Displacement", "Wolf-Spider"). Si rimisura con `python -I scripts/mt_presub_report.py`.
- **Controllo**: il "3.5" che viene dal glossario non è più un numero in più; via i falsi termini "Mount Othrys" e "Harm, Mass" (due voci di un elenco). Restano falsi positivi noti i **domini** (Evil, Plant: il glossario dà Malvagio e Pianta, il dominio è Male e Vegetale).

Per usarlo sulle VM (in attesa del coordinatore):
1. Sul PC `python scripts/mt_prepare.py --terms-only` (fatto in locale: 3.222 termini, 4 in più del file già copiato; ambiguo solo `Heal`). Poi copiare `inputs/mt_terms.json`, `mt_checks.py` e `translate_batch.py` sulla VM. Con il `mt_terms.json` vecchio (senza tipo) la pre-sostituzione vale solo per i nomi di più parole in corsivo o con le maiuscole.
2. Finito il lotto, con le stesse opzioni (`--out`, `--skip-books`, parte): prima `python translate_batch.py ... --retry-flagged termine_mancante --dry-run`, poi senza `--dry-run`. Ritraduce solo i campi già da rivedere con un prompt vecchio; non tocca le voci ok; se si spegne, la stessa riga riprende. Senza tipi (`--retry-flagged`) riprova ogni problema.
3. `python scripts/mt_apply.py --dry-run`, poi senza.

Rischi: le sostituzioni seguono il glossario, quindi anche le decisioni ancora aperte (*Mage's Sword* = "Spada", i nomi dei maghi tolti, vedi `docs/glossario-conflitti.md`); il modello potrebbe ritoccare un nome già italiano (lo segnala `termine_mancante`); 7.798 sostituzioni sono nomi di una parola con la maiuscola (quasi tutte abilità prima di "check"), quelle con più margine d'errore.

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
