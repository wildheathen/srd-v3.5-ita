# Handoff — Crystal Ball (issue #32)

Stato del lavoro per chi riprende (persona o agente). Aggiornato a ogni passaggio; la cronologia sta in `CHANGELOG.md`, gli obiettivi e le decisioni nella issue #32.

Ultimo aggiornamento: 2026-12-02 22:35, ramo `feat/crystal-ball-mcp` (commit locali, **niente push** senza l'ok di Davide).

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

## In corso adesso

- **L4 (`cb-bench`, 2,73 unità/ora)**: OCR a lotti con Chandra dei "Perfetto…" italiani. Combattente finito (160 pagine, 27 min); Sacerdote, Arcanista, Avventuriero in corso. Drive montato: i risultati vanno anche in Drive `ocr/it/` ogni 2 minuti.
- **A100 40 GB (`cb-big`, ~9,6 unità/ora, `--config ~/.config/colab-cli/cb-big.json`)**: installazioni e caricamento degli 11 manuali inglesi scansionati + Manuale del Giocatore italiano, poi OCR a lotti.
- **Magazine** (Dragon 251-363, Dungeon 51-200) in download da Davide in `G:\Manuali DnD\magazines`: da scompattare, tenere solo i numeri 3.0/3.5.
- **Ricerca** di altri archivi 3.0/3.5 e analisi di orbitalflower.github.io e del "Web Compendium".

## Modello dati (tappa 2) — fatto, ramo `feat/modello-dati`, commit locali

Regole: `schemas/*.schema.json` (versione 1.0.0, dichiarata in `data/schema-version.json`). Logica comune: `scripts/provenance.py`. Migrazione già applicata a `data/`: `scripts/migrate_provenance.py` (`--check` per vedere i conteggi).

- **`translation_source` e `reviewed` restano come sono.** `translation_source` dice *come* il testo è entrato, il nuovo `text_origin` dice *di chi è* il testo. Servono entrambi: `ocr` non vuol dire ufficiale.
- **Origine ufficiale solo con la prova:** almeno il 90% delle sequenze di 5 parole si ritrova in `sources/srd` (inglese) o `sources/pdf-ita` (italiano). Mai `official_it` se `translation_source` è `ocr`.
- **Testo italiano uguale all'inglese, o inglese con sole etichette tradotte:** `language: en`, niente `text_origin`.
- **Il libro si ricava dal nome, non da `source`:** negli incantesimi `SC` vuol dire Spell Compendium, in `sources.json` è Sunless Citadel (560 voci).
- **Le pagine italiane vengono da 5clone.com**, non dal "pag. N" degli overlay (vedi Problemi noti nel `CHANGELOG.md`).
- **`equipment` è escluso:** `renderEquipment` in `frontend/app.js` mostra a video ogni campo della voce.

Resta da fare:
1. Connettore MCP: leggere `book_id`, `page_printed_en`, `book_id_it`, `page_printed_it`, `text_origin`, `language`. Oggi usa `source` come sigla e `translation_source` come origine.
2. Pagine italiane dall'OCR: al momento vengono da 5clone, da confrontare con i manuali letti. Un valore già presente non viene sovrascritto dalla migrazione.
3. `page_pdf_en` e `page_pdf_it` sono nello schema ma ancora vuoti.
4. Aggiungere `FRUpd` a `data/sources.json` (è l'unico libro letto che manca).
5. Decidere dove vanno i manuali inglesi letti con OCR: `data/ocr/CW` e `data/ocr-progress/CW.json` sono già dell'edizione italiana, quindi si sovrascriverebbero. Proposta: `data/text-en/`.
6. Origine `community`: i file di Crowdin non dicono quali traduzioni sono approvate. Da decidere nella tappa 4.
7. Equipaggiamento: rileggere la tabella "Goods and Services" con prezzo e gruppo. Le righe doppie tolte ("Good", "Military", ecc.) erano identiche solo perché questi dati mancano.
8. Crowdin: alla prima sincronizzazione controllare che `listen.*` e `listen-to-this.*` abbiano i testi giusti (il testo inglese di `listen.name` è cambiato).
9. Correggere i 23 `traits` delle razze e i "pag. N" sbagliati su Crowdin.

## Prossimi passi

1. Portare nel repo il testo inglese (19 PDF digitali, 4.075 pagine, `data/text-en/`) — Davide ha dato l'ok, i PDF restano fuori.
2. Portare nel repo l'OCR dei manuali italiani e inglesi, ricalcolando i flag `problema` con il controllo ripetizioni corretto (le tabelle non contano).
3. Dashboard di catalogo: cosa abbiamo, a che punto è ogni manuale, cosa manca (anche libri di sola ambientazione).
4. Ricerca semantica nel connettore (ONNX), pacchetto e istruzioni per i client, frontend (la tappa 2, modello dati, è fatta: vedi sopra).
5. Revisione indipendente del codice del connettore.

## Lezioni (non ripetere)

- **Colab chiude le macchine ferme** (~50 minuti senza comandi): non si "prenota" una GPU lasciandola inattiva. Se è accesa, deve lavorare.
- `colab exec` a volte resta appeso: usare `timeout` e, se serve, `colab restart-kernel` (i processi lanciati staccati sopravvivono).
- `pkill -f <testo>` dentro `bash -lc` uccide anche il comando stesso: filtrare i PID con `grep "[x]..."`.
- I file oltre ~100 MB vanno caricati a pezzi; la cartella di destinazione deve esistere.
- Il controllo "ripetizioni" dell'OCR deve ignorare le tabelle (celle uguali sono normali).

## Decisioni di Davide (2026-12-02)

- Testi generati da PDF e testo inglese dei manuali: **sì nel repo**; PDF e immagini delle pagine: **mai**.
- Riviste: tenere solo quelle per 3.0/3.5.
- Usare le unità Colab (non il PC) per i lavori pesanti; con una GPU accesa, farla lavorare al massimo.
