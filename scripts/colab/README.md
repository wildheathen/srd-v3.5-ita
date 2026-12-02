# Prova su Colab: OCR, traduzione, embedding (issue #32, tappa 1)

Script per scegliere i modelli con dati nostri, in una sola sessione Colab con GPU.
I PDF e le immagini delle pagine **non vanno mai nel repository**: le PNG stanno fuori dal repo
(`%TEMP%\cb-ocr-pages`) o sulla VM; i risultati grezzi scaricati stanno in `colab-out/` (ignorata da git).

| File | Dove gira | Cosa fa |
|---|---|---|
| `pages.json` | — | pagine campione (indice PDF da 0) |
| `render_pages.py` | PC o VM | PDF → PNG a 200 dpi (serve PyMuPDF) |
| `prepare_inputs.py` | PC | campione di traduzione (SRD inglese + SRD italiano ufficiale), termini, corpus embedding → `inputs/` |
| `setup_vm.sh` | VM | installa vLLM, sacrebleu, sentence-transformers, chandra-ocr, mineru-vl-utils |
| `vllm_server.py` | VM | avvia/ferma un server vLLM compatibile OpenAI (la stessa interfaccia che userà il C#) |
| `ocr_bench.py` | VM | Chandra OCR 2, LightOnOCR-3-4B, MinerU2.5-Pro sulle pagine → un `.json` e un `.md` per pagina |
| `translate_bench.py` | VM (`--summary-only` anche su PC) | Qwen3.8-27B e Gemma-4-31B-it: chrF, termini, unità, tempo |
| `translate_batch.py` | VM | traduzione automatica a lotti con Gemma-4-31B (ingresso da `scripts/mt_prepare.py`) |
| `mt_units.py`, `mt_checks.py` | PC e VM | misure con segnaposto, scelta delle voci, termini, controlli |
| `embed_bench.py` | VM | multilingual-e5, bge-m3, Qwen3-Embedding: recall@5/10 e MRR |
| `colab_session.sh` | WSL | pilota la sessione: `new`, `push`, `setup`, `job`, `log`, `fetch`, `stop` |

## Sequenza

```bash
python scripts/colab/prepare_inputs.py                       # PC
python scripts/colab/render_pages.py "C:/Users/david/Desktop/D&D" "%TEMP%/cb-ocr-pages"   # PC, con PyMuPDF
# in WSL, dalla cartella scripts/colab:
bash colab_session.sh new G4      # costa unità: solo con l'ok di Davide
bash colab_session.sh push
bash colab_session.sh setup ; bash colab_session.sh log setup
bash colab_session.sh job ocr ; bash colab_session.sh log ocr ; bash colab_session.sh fetch
bash colab_session.sh job translate ; ... ; bash colab_session.sh fetch
bash colab_session.sh job embed ; ... ; bash colab_session.sh fetch
bash colab_session.sh stop        # sempre, anche se qualcosa fallisce
```

## Riferimento per la traduzione

Il testo italiano di riferimento è l'**SRD italiano ufficiale** (`sources/pdf-ita/10-incantesimi/`), non l'overlay
`data/i18n/it/spells.json`: il testo marcato `translation_source: ocr` nell'overlay è una traduzione diversa
(seconda persona, frasi in più) e somiglia all'SRD italiano solo in parte (F-score sui trigrammi, mediana 0,62
su 498 voci; vedi `inputs/overlay_check.json`).

## Note pratiche (sessione del 2026-12-02)

- **GPU:** `bash colab_session.sh gpus` mostra quelle permesse dal piano, non quelle libere. Con G4/A100 esaurite la CLI risponde `Service Unavailable` (non declassa): riprovare a intervalli di 2 minuti con una sessione separata (`--config ~/.config/colab-cli/cb-big.json`, `CB_S=cb-big`). La forma "Standard" dell'A100 è da **40 GB**.
- **Caricamenti:** sopra ~100 MB `colab upload` risponde 500 → file a pezzi da 40 MB. La cartella di destinazione deve esistere già (l'API non la crea, e l'errore è sempre un 500).
- **Lavori lunghi:** lanciarli staccati (`colab_session.sh job ...`) con stdin/stdout del processo scollegati dal kernel, altrimenti `colab exec` resta appeso. `colab exec` perde a volte la connessione ("Connection was lost"): riprovare.
- **vLLM 0.34:** MinerU va con `--max-model-len 8192` e senza `MinerULogitsProcessor` (richiede vLLM < 0.31); Qwen3.8 su 40 GB vuole `--max-num-seqs` basso (strati Mamba).
- **Drive:** `colab drivemount` lo lancia una persona in WSL, con `export BROWSER=/mnt/c/Windows/explorer.exe` per aprire il link nel browser di Windows. Il primo tentativo può fallire (`mount failed`, DriveFS non legge l'utente): riprovare. Montato, la VM vede tutto il Drive: scrivere solo in `MyDrive/Progetto MCP D&D/` (`pdf/`, `ocr/`, `traduzioni/`, `embedding/`, `prove/`).
- **Spegnere** con `colab stop` e controllare `colab sessions` e `colab usage`: le sessioni create con `--config` diverso compaiono come `[?]` nella lista predefinita.
