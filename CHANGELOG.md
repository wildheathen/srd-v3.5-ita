# Changelog

Tutte le modifiche rilevanti al progetto Crystal Ball sono annotate in questo file.

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto usa il [Versionamento Semantico](https://semver.org/lang/it/).

## [Non rilasciato]

### Aggiunto
- Traduzione automatica EN->IT, pronta da lanciare su Colab (la traduzione non è ancora stata eseguita). `scripts/mt_prepare.py` sceglie solo le voci senza testo italiano, `scripts/colab/translate_batch.py` le traduce con ripresa e controlli, `scripts/mt_apply.py` scrive l'overlay separato `data/i18n/it-machine/` e i suggerimenti per Crowdin. Ogni testo porta la provenienza (`text_origin = machine_from_en`, modello, data). Le misure in piedi le converte il codice; le altre unità restano da verificare sul manuale. (#32)
- Glossario ufficiale `data/glossary_official.csv`: la terminologia dell'SRD italiano ha la precedenza su quella di Crowdin. I 91 conflitti sono in `docs/glossario-conflitti.md`. (#32)
- Stima del lavoro di traduzione in `docs/stima-traduzione-automatica.md`: 8.766 voci, circa 6,2 milioni di token. (#32)
- Connettore MCP in C# (`mcp-server/`, .NET 10, ModelContextProtocol 2.2.0): strumenti `cerca`, `leggi_voce`, `leggi_pagina`, `elenca_manuali`, `stato_traduzioni`, tutti in sola lettura e con la provenienza (manuale, pagina, edizione, origine del testo) in ogni risposta. Ricerca lessicale bilingue (*fireball* = *palla di fuoco*). Modalità stdio (predefinita) e HTTP (`--http`) con token Bearer e limite di richieste facoltativi. 12 test xUnit. (#32)
- Script per Google Colab in `scripts/colab/`: prova di modelli OCR, traduzione ed embedding; OCR a lotti di manuali interi con Chandra OCR 2 (`ocr_batch.py`); estrazione del testo dai PDF digitali (`extract_text.py`); analisi dello strato di testo dei PDF (`pdf_inspect.py`); copia verificata con MD5 verso Google Drive o la VM (`drive_upload.sh`); elenco delle GPU permesse (`colab_gpus.py`); pilota della sessione (`colab_session.sh`). (#32)
- Report della prova del 2026-12-02 (`docs/colab-bench-2026-12.md`): Chandra OCR 2 per l'OCR, Gemma-4-31B per la traduzione, Qwen3-Embedding-4B per la ricerca semantica.
- Testi OCR delle pagine campione (`data/ocr/`), confronto tra modelli (`data/ocr/_bench/`), registro di avanzamento per manuale (`data/ocr-progress/<libro>.json`) e catalogo dei PDF su Drive con soli metadati (`data/ocr-progress/catalogo-pdf.json`).
- `HANDOFF.md`: stato del lavoro per chi riprende.

### Modificato
- L'importazione da Crowdin (`scripts/crowdin_sync.py`) salta i testi uguali a una traduzione automatica non revisionata: così non diventano testo ufficiale senza etichetta. (#32)
- `.gitignore`: esclusi PDF, immagini delle pagine, input rigenerabili e output grezzo di Colab (`colab-out/`).

### Problemi noti
- `scripts/parse_srd_spells_it.py` abbina male due incantesimi (*Rifugio* e *Trasformazione*): vedi `docs/glossario-conflitti.md`.
- Nell'overlay italiano delle razze `traits` è un testo, mentre l'app si aspetta un elenco.
- L'overlay italiano degli incantesimi marcato `translation_source: ocr` non coincide con il testo ufficiale dell'SRD italiano (somiglianza mediana 0,62 su 498 voci).
- Il glossario Crowdin in alcuni termini contraddice l'SRD italiano (es. *Range* = "Gittata" contro "Raggio di azione").
- Le pagine con mappe non sono lette correttamente da nessun modello OCR provato.
