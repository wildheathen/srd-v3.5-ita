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
