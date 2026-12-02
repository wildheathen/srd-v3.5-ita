# Prova su Colab del 2026-12-02: OCR, traduzione, embedding

Tappa 1 della issue #32. Script in `scripts/colab/`, risultati grezzi per pagina e per voce in `data/ocr/_bench/`.

## Macchine e consumo

| Macchina | Uso | Costo misurato |
|---|---|---|
| L4 24 GB (asia-southeast1) | OCR | 2,73 unità/ora |
| A100-SXM4 **40 GB** (forma Standard) | traduzione, embedding | ~9,6 unità/ora |

- G4 e A100 non disponibili all'avvio (`Service Unavailable`): problema generale di Colab dal 20/11, vedi googlecolab/colabtools#6284. La CLI non declassa a una GPU minore, risponde 503; l'A100 è arrivata dopo ~30 minuti di tentativi ogni 2 minuti.
- Saldo: 599,07 → 594,19 unità alla fine della prova (circa 5 unità, con le due macchine accese in parallelo per ~1 ora). L'A100 è rimasta accesa su richiesta, per tenerla prenotata.
- `scripts/colab/colab_gpus.py` mostra le GPU permesse dal piano (G4, A100, L4, T4; H100 esclusa). "Permessa" non vuol dire "libera": la disponibilità si scopre solo chiedendo la macchina.

## OCR (5 pagine campione, L4, vLLM 0.34)

| Modello | Secondi/pagina | Testo | Tabelle | Ordine di lettura | Pagina stampata | Mappa (Faerûn) |
|---|---|---|---|---|---|---|
| **Chandra OCR 2** (5,3 mld, OpenRAIL) | 78-113 | ottimo | **cifre e intestazioni giuste** | giusto, anche intorno all'illustrazione | scartata | **ripetizione** fino al limite di token |
| LightOnOCR-3-4B (Apache 2.0) | 54-83 | ottimo, conserva il corsivo | cifre giuste, **intestazione ricostruita male** | giusto | letta (59, 41) | luoghi in gran parte veri, con errori e ripetizioni |
| MinerU2.5-Pro-2605 1.2B (Apache 2.0) | **6-8** | buono | cifre e intestazioni giuste (gradi in LaTeX) | **sbagliato** sulla pagina illustrata (parte dalla colonna destra) | letta | quasi niente (357 caratteri) |

Controllo a mano sull'immagine: Arcanista p. 60 (tabella 2-18, 70 celle) e Combattente p. 40 (pagina fotografata con testo intorno a un'illustrazione, tabella 2-13, 60 celle): cifre corrette in tutti e tre i modelli. La prova n. 1 (Docling + EasyOCR) sbagliava le cifre e sulla p. 40 del Combattente produceva 23 caratteri di rumore.

**Scelta provvisoria:** Chandra OCR 2 per le pagine di testo (`data/ocr/<book_id>/`). Da valutare per i lotti: MinerU è ~13 volte più veloce (743 pagine ≈ 1,5 ore di L4 contro ~20) ma va corretto l'ordine di lettura. Il numero di pagina stampato si prende da LightOn/MinerU o dal piè di pagina.

**Regole per la pipeline emerse dalla prova:**
- riconoscere le pagine con **mappe** e trattarle a parte (titolo + elenco luoghi, stato `problema` finché non verificate);
- segnalare le uscite con **righe ripetute** o `finish_reason = length` come `problema`;
- PDF sopra ~100 MB: il caricamento su Colab va fatto a pezzi (meglio: PDF su Drive).

## Traduzione EN→IT (100 incantesimi, A100 40 GB)

Riferimento: **SRD italiano ufficiale** (`sources/pdf-ita/10-incantesimi`), non l'overlay `data/i18n/it/spells.json` (vedi sotto).

| Modello | chrF | Termini glossario | Piedi→metri | Paragrafi uguali | Seconda persona ("tu") | s/voce |
|---|---|---|---|---|---|---|
| **Gemma-4-31B-it QAT w4a16** (Google, 23 GB) | **69,4** | 96,6% | 98,3% | 100% | **0 voci** | 15,5 |
| Qwen3.8-27B FP8 (Qwen, 31 GB) | 65,9 | 94,9% | 98,3% | 100% | 31 voci | 15,0 |
| *testo ufficiale (tetto della misura)* | — | *84,0%* | *96,6%* | — | — | — |

- Con 40 GB non entrano i modelli in BF16 (54-62 GB): si sono usate le versioni compresse **ufficiali**.
- Qwen ignora in 31 voci su 100 l'istruzione di usare la terza persona; Gemma la rispetta sempre.
- Le 100 voci si traducono in ~2,5 minuti per modello con 16 richieste in parallelo.
- La misura dei termini è approssimata: per esempio *Will* = "Volonta" nel glossario (senza accento) conta come errore quando il modello scrive correttamente "Volontà". I modelli superano il testo ufficiale perché usano i termini del glossario anche dove l'SRD italiano ne usa altri.

**Scelta provvisoria:** Gemma-4-31B.

## Embedding (35 domande IT/EN, 6.610 incantesimi e talenti)

| Modello | recall@5 | recall@10 | MRR |
|---|---|---|---|
| **Qwen3-Embedding-4B** | **0,886** | **0,943** | **0,622** |
| BAAI/bge-m3 | 0,714 | 0,800 | 0,448 |
| multilingual-e5-large | 0,657 | 0,800 | 0,517 |
| Qwen3-Embedding-0.6B | 0,600 | 0,686 | 0,439 |
| multilingual-e5-large-instruct | 0,257 | 0,286 | 0,157 (istruzione probabilmente inadatta) |

**Scelta provvisoria:** Qwen3-Embedding-4B (va verificato che giri in ONNX/C# per il connettore, altrimenti bge-m3).

## Problemi trovati nei dati

1. **L'overlay IT degli incantesimi marcato `translation_source: ocr` non è il testo ufficiale.** Su 498 voci presenti anche nell'SRD italiano: somiglianza (F-score trigrammi) mediana 0,62, 128 voci sotto 0,5; seconda persona e frasi assenti dal manuale (es. *Palla di fuoco*).
2. **Il glossario Crowdin a volte contraddice l'SRD italiano** (*Range* = "Gittata" contro "Raggio di azione"; *Caster Level* = "Livello Incantatore"; accenti mancanti).

## Risultati non ancora verificati

- Numero di pagina stampato di Sacerdote (61) e Avventuriero (100): letto da MinerU, non controllato sull'immagine.
- Testo di Sacerdote p. 60 e Avventuriero p. 100: non riletto a mano.
