#!/usr/bin/env bash
# Giro su una VM Colab senza Drive (niente drivemount, nessun login): tutto arriva con `colab upload` dal PC
# e i risultati si scaricano con `colab download` (vedi README, "Giro senza Drive").
#   /content/cb            script (colab_session.sh push), con inputs/ preparati da scripts/mt_prepare.py
#   /content/prev_mt.tgz   traduzioni già fatte (facoltativo): la ripresa salta i campi con lo stesso inglese
#   /content/pdf/*.pdf     PDF da leggere con l'OCR (facoltativo)
# Variabili: OCR="ID=/content/pdf/file.pdf" (OCR italiano prima della traduzione), SHARD="i/n",
# MT=0 per fermarsi dopo l'OCR (GPU piccole), RICONTROLLA=1 per rivalutare anche i campi senza problemi registrati, PIP_EXTRA="argomenti di pip" per aggiornare pacchetti dopo le installazioni (es. vLLM di sviluppo per modelli appena usciti), BENCH=modelli (es. qwen4fp8,gemma31qat) per la prova di traduzione di translate_bench.py prima del resto, RETRY=tipi di problema da ritradurre se tradotti con un prompt precedente, WORKERS (predefinito 32).
# Scrive /content/out/giro.log; finisce con GIRO_FINITO. Il kernel va tenuto attivo dal PC (keepalive.sh).
set -u
WORKERS=${WORKERS:-32}; OCR=${OCR:-}; SHARD=${SHARD:-}; MT=${MT:-1}
RETRY=${RETRY:-tutti}
log() { echo "$(date +%T) $*"; }
mkdir -p /content/out /content/ocr-batch/it /content/out/mt

log "installazioni"
bash /content/cb/setup_vm.sh > /content/out/setup.log 2>&1
log "installazioni finite: $(tail -n 3 /content/out/setup.log | tr '\n' ' ')"
if [ -n "${PIP_EXTRA:-}" ]; then
  log "aggiornamento: pip install -U $PIP_EXTRA"
  pip install -q -U $PIP_EXTRA >> /content/out/setup.log 2>&1
  log "aggiornamento finito: $(python -c 'import vllm, transformers; print("vllm", vllm.__version__, "transformers", transformers.__version__)' 2>&1 | tail -n 1)"
fi
if [ -f /content/prev_mt.tgz ]; then
  tar -xzf /content/prev_mt.tgz -C /content/out/mt
  log "traduzioni precedenti: $(find /content/out/mt -name '*.json' | wc -l) file"
fi

cd /content/cb
if [ -n "${BENCH:-}" ]; then
  log "prova di traduzione: $BENCH"
  python translate_bench.py --models "$BENCH" --out /content/out/bench >> /content/out/bench.log 2>&1
  log "PROVA_FINITA: $(tail -n 3 /content/out/bench.log | tr '\n' ' ')"
fi
if [ -n "$OCR" ]; then
  log "OCR $OCR"
  python ocr_batch.py /content/ocr-batch/it "$OCR" --lang it --workers "$WORKERS" >> /content/out/ocr_it.log 2>&1
  log "OCR_FINITO: $(find /content/ocr-batch/it -name 'p*.json' | wc -l) pagine"
fi

[ "$MT" = 1 ] || { log "GIRO_FINITO (solo OCR)"; exit 0; }
log "traduzione ${SHARD:+parte $SHARD}, ritraduzione: $RETRY"
python translate_batch.py --out /content/out/mt --skip-books "CAr,CD,CAd,CW" --retry-flagged "$RETRY" \
  --workers "$WORKERS" ${SHARD:+--shard "$SHARD"} ${RICONTROLLA:+--ricontrolla} >> /content/out/mt.log 2>&1
log "GIRO_FINITO (uscita $?)"
