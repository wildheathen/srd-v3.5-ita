# Changelog

Tutte le modifiche rilevanti al progetto Crystal Ball sono annotate in questo file.

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto usa il [Versionamento Semantico](https://semver.org/lang/it/).

## [Non rilasciato]

### Aggiunto
- Modello dati 1.0.0 (tappa 2 della issue #32): ogni voce dichiara la lingua del testo (`language`), da dove viene (`text_origin`), il libro (`book_id`, `book_id_it`) e la pagina, separata per l'edizione inglese e quella italiana (`page_printed_en`, `page_printed_it`). Le regole sono in `schemas/`, la versione in `data/schema-version.json`. (#32)
- `scripts/migrate_provenance.py`: riempie i campi nuovi dai dati già presenti, senza inventare. Si può rilanciare; `--check` mostra i conteggi senza scrivere. (#32)
- Connettore MCP in C# (`mcp-server/`, .NET 10, ModelContextProtocol 2.2.0): strumenti `cerca`, `leggi_voce`, `leggi_pagina`, `elenca_manuali`, `stato_traduzioni`, tutti in sola lettura e con la provenienza (manuale, pagina, edizione, origine del testo) in ogni risposta. Ricerca lessicale bilingue (*fireball* = *palla di fuoco*). Modalità stdio (predefinita) e HTTP (`--http`) con token Bearer e limite di richieste facoltativi. 12 test xUnit. (#32)
- Script per Google Colab in `scripts/colab/`: prova di modelli OCR, traduzione ed embedding; OCR a lotti di manuali interi con Chandra OCR 2 (`ocr_batch.py`); estrazione del testo dai PDF digitali (`extract_text.py`); analisi dello strato di testo dei PDF (`pdf_inspect.py`); copia verificata con MD5 verso Google Drive o la VM (`drive_upload.sh`); elenco delle GPU permesse (`colab_gpus.py`); pilota della sessione (`colab_session.sh`). (#32)
- Report della prova del 2026-12-02 (`docs/colab-bench-2026-12.md`): Chandra OCR 2 per l'OCR, Gemma-4-31B per la traduzione, Qwen3-Embedding-4B per la ricerca semantica.
- Testi OCR delle pagine campione (`data/ocr/`), confronto tra modelli (`data/ocr/_bench/`), registro di avanzamento per manuale (`data/ocr-progress/<libro>.json`) e catalogo dei PDF su Drive con soli metadati (`data/ocr-progress/catalogo-pdf.json`).
- `HANDOFF.md`: stato del lavoro per chi riprende.

### Modificato
- L'import da Crowdin (`scripts/crowdin_sync.py`) conserva i campi di provenienza. Se Crowdin cambia il testo di una voce, la sua origine torna `unknown`. (#32)
- I test richiedono `jsonschema` (aggiunto a `requirements.txt` e al workflow di deploy). (#32)
- `.gitignore`: esclusi PDF, immagini delle pagine, input rigenerabili e output grezzo di Colab (`colab-out/`).

### Corretto
- Equipaggiamento: tolte 12 righe identiche ripetute (288 → 276); un test vieta gli slug doppi in tutte le categorie. (#32)
- Abilità: il trucco "Listen to This" ha lo slug `listen-to-this` e non mescola più i suoi testi con l'abilità Ascoltare. (#32)
- Conteggi delle voci in `README.md` e `CLAUDE.md`. (#32)

### Problemi noti
- Equipaggiamento: gli oggetti generici (per esempio serratura, locanda, pasti, selle) non hanno prezzo né gruppo, persi dal parser.
- L'overlay italiano degli incantesimi marcato `translation_source: ocr` non coincide con il testo ufficiale dell'SRD italiano (somiglianza mediana 0,62 su 498 voci).
- Il glossario Crowdin in alcuni termini contraddice l'SRD italiano (es. *Range* = "Gittata" contro "Raggio di azione").
- Il "pag. N" negli overlay italiani spesso non è una pagina italiana: la memoria di traduzione di Crowdin ha sostituito "p. 11" con lo stesso "pag. 106" in libri diversi (tutti i 183 riferimenti distinti dei talenti hanno una sola resa). `page_printed_it` usa solo le pagine confermate da 5clone.com.
- 302 descrizioni italiane di mostri e classi sono in realtà in inglese, con tradotte solo le etichette.
- Il dettaglio di 23 razze in italiano va in errore: l'import da Crowdin ha trasformato `traits` da elenco a testo.
- Le pagine con mappe non sono lette correttamente da nessun modello OCR provato.
