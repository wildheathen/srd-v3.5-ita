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
| `translate_batch.py` | VM | traduzione automatica a lotti con Gemma-4-31B (ingresso da `scripts/mt_prepare.py`); `--retry-flagged [tipi]` ritraduce solo i campi da rivedere |
| `mt_units.py`, `mt_checks.py` | PC e VM | misure con segnaposto, scelta delle voci, termini, controlli |
| `embed_bench.py` | VM | multilingual-e5, bge-m3, Qwen3-Embedding: recall@5/10 e MRR |
| `wotc_archive.py` | VM CPU (o PC per prove piccole) | scarica l'archivio web WotC D&D 3e dalla Wayback Machine (vedi sotto) |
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

## Archivio web WotC (articoli D&D 3e, 2000-2009)

`wotc_archive.py` legge l'indice di [orbitalflower](https://orbitalflower.github.io/rpg/wizards-3e-archive.html)
(una sola richiesta) e scarica gli snapshot della Wayback Machine in variante `id_` (originale, senza barra).
Usa solo la libreria standard: **sulla VM non va installato nulla** (niente `setup`). I contenuti scaricati
restano su Drive, **mai nel repository**.

Manifest al 2026-12-02: 3.847 voci (3.819 articoli, 16 pagine indice di sezioni senza elenco, 12 file ZIP di
Living Greyhawk). Il conteggio cambia solo se cambia la pagina indice.

### Lancio (WSL, dalla cartella `scripts/colab`)

```bash
export CB_S=cb-scraper
bash colab_session.sh new cpu                  # = colab new -s cb-scraper, senza --gpu
CB_PAGES=/nessuna bash colab_session.sh push   # solo gli script, senza le pagine PNG dell'OCR
colab drivemount -s cb-scraper                 # lo lancia una persona (vedi "Note pratiche", Drive)
bash colab_session.sh job wotc --max 5         # prova
bash colab_session.sh log wotc
bash colab_session.sh job wotc                 # giro completo; poi log wotc ogni 20-30 minuti
bash colab_session.sh job wotc --pdf           # secondo passaggio, solo dopo che il giro completo è finito
bash colab_session.sh stop                     # sempre; i risultati sono già su Drive
```

`job wotc` scrive in `MyDrive/Progetto MCP D&D/web-archive/wotc-3e/` e si rifiuta di partire se Drive non è
montato. **Un solo `job wotc` alla volta**: due insieme raddoppiano il ritmo delle richieste e si pestano i
file (`log wotc` finisce con `Articoli: {...}` quando il giro è concluso).

### Opzioni

| Opzione | Effetto |
|---|---|
| `--max N` | al massimo N voci nuove (con `--pdf`, anche al massimo N PDF) |
| `--delay S` | secondi tra due richieste (predefinito 5) |
| `--pdf` | dopo gli articoli scarica i PDF linkati, accanto all'articolo |
| `--filtra REGEX` | solo le voci il cui URL originale corrisponde, per esempio `dnd/rg/` |
| `--riprova-mancanti` | ritenta anche le voci segnate senza snapshot |
| `--riestrai` | rifà testo e metadati dagli HTML salvati, senza rete (dopo una correzione all'estrattore) |
| `--index FILE\|URL` | rifà `manifest.json` (senza, riusa quello salvato) |

### Uscita

`manifest.json`, poi una cartella per serie con `<id>.html` (grezzo) e `<id>.json`: titolo, serie, sezione,
data, URL originale e dello snapshot, `autore`, `testo` (paragrafi separati da una riga vuota), `link_pdf`,
`link_zip`, `modello` (`2003`, `2002` o `pagina intera` quando l'impaginazione non è riconosciuta e il testo
comprende anche i menu) e `stato` (`ok` o `mancante`).

- **Ripresa:** rilanciando si salta ciò che c'è. Gli errori passeggeri non vengono registrati e si ritentano.
- **Garbo:** User-Agent `crystal-ball-archiver/0.1`, una richiesta ogni 5 s, attesa raddoppiata (30 s fino a
  15 min) su 429, 5xx ed errori di rete, `Retry-After` rispettato. Dopo 5 voci fallite di fila il giro si
  ferma (può voler dire ore di attese): rilanciare più tardi.
- **ZIP:** `--pdf` scarica solo i PDF. Molti web enhancement e le errata sono ZIP (con dentro i PDF): i loro
  indirizzi sono in `link_zip` ma **non vengono scaricati**.

### Durata

Prova del 2026-12-02 dal PC su 5 articoli: 5 riusciti, 10 richieste, 46 s. Ogni articolo costa due richieste
(`2016id_` risponde 302 verso la data esatta), cioè circa **10 s a voce**: **circa 11 ore** per 3.847 voci se
ci sono tutte. Ogni voce mancante costa almeno il doppio (si interroga la CDX con i due nomi del sito); la
quota di mancanti non è nota, quindi mettere in conto **11-14 ore** (stima). Il secondo passaggio `--pdf`
aggiunge circa 10 s per PDF; quanti siano si saprà a fine giro.

Una VM Colab può chiudersi prima (limite di durata, o inattività: circa 50 minuti senza comandi): controllare
il log spesso e, se la macchina cade, rifare `new cpu`, `push`, `drivemount`, `job wotc`.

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

## Giro dal server (Hetzner, senza PC acceso)

Colab chiude la VM ~20 minuti dopo che nessun client la tiene viva: per i giri lunghi il "custode" (`giro_pc.sh`) gira sul server
`hetzner` (utente `dokploy`, alias in `~/.ssh/config` del PC) dentro il container `cb-colab` (python:3.12-slim + `google-colab-cli`,
`--restart unless-stopped`). Cartelle: `~/cb-colab/home` (login e sessioni della CLI), `~/cb-colab/lavoro/colab` (questi script),
`~/cb-colab/lavoro/stage` (`prev_mt.tgz`, PDF), `~/cb-colab/lavoro/risultati/<sessione>/` (copie e `out-finale.tgz`).

1. Login (una volta, lo fa Davide): `ssh -t hetzner docker exec -it cb-colab colab usage`, apre il link, incolla il codice.
2. Avvio: `ssh hetzner "docker exec -d -w /lavoro/colab -e CB_DEST=/lavoro/risultati -e TENTATIVI=90 cb-colab setsid bash giro_avvia.sh SESSIONE GPU /lavoro/stage SHARD=0/2"`
3. Stato: `ssh hetzner "tail ~/cb-colab/lavoro/risultati/SESSIONE/giro_pc.log"`; risultati con `scp hetzner:cb-colab/lavoro/risultati/SESSIONE/out-finale.tgz .`
