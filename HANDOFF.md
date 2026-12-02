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
4. Ricerca semantica nel connettore (ONNX), pacchetto e istruzioni per i client, tappa 2 (modello dati), frontend.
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
