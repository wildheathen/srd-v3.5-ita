# Changelog

Tutte le modifiche rilevanti al progetto Crystal Ball sono annotate in questo file.

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto usa il [Versionamento Semantico](https://semver.org/lang/it/).

## [Non rilasciato]

### Aggiunto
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

### Modificato
- Il deploy su GitHub Pages pubblica anche `catalogo.html`.
- `.gitignore`: esclusi PDF, immagini delle pagine, input rigenerabili e output grezzo di Colab (`colab-out/`).

### Problemi noti
- Connettore MCP: la revisione del 2026-12-02 ha trovato provenienza errata in molti casi (testo inglese etichettato come italiano, libro e pagina da campi diversi) e un avvio fragile con file anomali; correzioni in corso sul ramo `fix/mcp-revisione`. Non esporre il connettore online prima di quelle correzioni.
- L'importazione da Crowdin (`scripts/crowdin_sync.py`) salta i testi uguali a una traduzione automatica non revisionata: così non diventano testo ufficiale senza etichetta. (#32)
- `.gitignore`: esclusi PDF, immagini delle pagine, input rigenerabili e output grezzo di Colab (`colab-out/`).

### Problemi noti
- `scripts/parse_srd_spells_it.py` abbina male due incantesimi (*Rifugio* e *Trasformazione*): vedi `docs/glossario-conflitti.md`.
- Nell'overlay italiano delle razze `traits` è un testo, mentre l'app si aspetta un elenco.
- L'overlay italiano degli incantesimi marcato `translation_source: ocr` non coincide con il testo ufficiale dell'SRD italiano (somiglianza mediana 0,62 su 498 voci).
- Il glossario Crowdin in alcuni termini contraddice l'SRD italiano (es. *Range* = "Gittata" contro "Raggio di azione").
- Le pagine con mappe non sono lette correttamente da nessun modello OCR provato.
