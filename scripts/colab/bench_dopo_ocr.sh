#!/usr/bin/env bash
# Benchmark su una VM GPU. Con WAIT_OCR=1 attende "OCR_FINITO" in notte.log, altrimenti parte subito.
# 1) OCR: chandra-ocr-2 contro OXR-1.0 (ocr_compare.py), OXR sia "pagina intera" sia catena completa
#    (impaginazione D-FINE + modello + API, come la demo web); OXR in ambienti Python separati
# 2) embedding: qualità sulle domande di D&D + RAM e tempi su CPU (embed_bench.py --cpu)
# Risultati su Drive in log/<TAG>/bench/. Serve Drive montato. Uso: TAG=cb-l4a bash bench_dopo_ocr.sh
set -u
TAG=${TAG:-$(hostname)}
D="/content/drive/MyDrive/Progetto MCP D&D"
DEST="$D/log/$TAG/bench"
OUT=/content/ocrcmp
log() { echo "$(date +%T) $*"; }
copy() { mkdir -p "$DEST"; cp -ru /content/out/embed2 "$DEST/" 2>/dev/null; mkdir -p "$DEST/ocrcmp"
         cp -u $OUT/*.json "$DEST/ocrcmp/" 2>/dev/null; for e in chandra oxr oxrfull; do [ -d $OUT/$e ] && cp -ru $OUT/$e "$DEST/ocrcmp/"; done
         cp -u /content/out/bench.log /content/out/oxr_*.log "$DEST/" 2>/dev/null; }

if [ "${WAIT_OCR:-0}" = 1 ]; then until grep -q "OCR_FINITO" /content/out/notte.log 2>/dev/null; do sleep 60; done; fi
log "parto con i benchmark (prima OXR, poi embedding)"
log "OCR: installo OXR in un ambiente separato, in background"
# su Colab "python -m venv" fallisce (manca ensurepip): ambienti creati con uv, Python 3.12 come chiede OXR
( set -e
  uv venv -q --python 3.12 /content/oxr-env
  uv pip install -q --python /content/oxr-env/bin/python "vllm==0.25.1" "transformers==5.13.1" huggingface_hub
  /content/oxr-env/bin/hf download SoMarkAI/OXR-1.0 --local-dir /content/oxr-model
  uv pip install -q --python /content/oxr-env/bin/python /content/oxr-model/plugins/vllm
  echo OXR_SETUP_FATTO
  git clone --depth 1 -q https://github.com/SoMarkAI/OXR.git /content/oxr-repo
  uv venv -q --python 3.12 /content/oxr-pipe
  uv pip install -q --python /content/oxr-pipe/bin/python torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu130
  uv pip install -q --python /content/oxr-pipe/bin/python -r /content/oxr-repo/services/layout_analyze/requirements.txt
  uv pip install -q --python /content/oxr-pipe/bin/python -c /content/oxr-repo/docker/requirements.allinone.txt /content/oxr-repo
  echo OXR_PIPE_FATTO ) > /content/out/oxr_setup.log 2>&1 &
SETUP=$!
cd /content/cb

log "OCR: preparo le pagine"
python ocr_compare.py prepare --out $OUT && copy
log "OCR: chandra"
python ocr_compare.py run --engine chandra --out $OUT; copy

log "OCR: attendo l'installazione di OXR"
until grep -q -E "OXR_SETUP_FATTO|rror" /content/out/oxr_setup.log 2>/dev/null || ! kill -0 $SETUP 2>/dev/null; do sleep 15; done
log "OCR: avvio OXR"
( cd /content && VLLM_PLUGINS=oxr exec /content/oxr-env/bin/vllm serve /content/oxr-model \
    --trust-remote-code --served-model-name oxr --chat-template /content/oxr-model/chat_template.jinja \
    --dtype bfloat16 --max-model-len 16384 --attention-config '{"backend":"TRITON_ATTN"}' \
    --host 127.0.0.1 --port 8080 --gpu-memory-utilization 0.75 --max-num-seqs 16 ) > /content/out/oxr_vllm.log 2>&1 &
SRV=$!
ok=0; for i in $(seq 1 120); do curl -sf http://127.0.0.1:8080/health >/dev/null && { ok=1; break; }; kill -0 $SRV 2>/dev/null || break; sleep 15; done
if [ $ok = 1 ]; then
  log "OCR: OXR pronto"
  python ocr_compare.py run --engine oxr --url http://127.0.0.1:8080/v1 --out $OUT; copy
  log "OCR: catena completa (impaginazione + API), attendo la sua installazione"
  wait $SETUP
  P=/content/oxr-pipe/bin
  ( cd /content/oxr-repo && MODEL_PATH=/content/oxr-model/layout_analysis/last.pth DFINE_DEVICE=cuda       exec $P/python -m uvicorn dfine_la.api:app --app-dir services/layout_analyze --host 127.0.0.1 --port 8081 --workers 1 )       > /content/out/oxr_layout.log 2>&1 &
  LA=$!
  cp /content/oxr-repo/config.example.yaml /content/oxr-config.yaml
  ( cd /content && exec $P/oxr serve --config /content/oxr-config.yaml ) > /content/out/oxr_api.log 2>&1 &
  API=$!
  ok2=0; for i in $(seq 1 60); do curl -s -o /dev/null http://127.0.0.1:8000/ && curl -s -o /dev/null http://127.0.0.1:8081/ && { ok2=1; break; }; sleep 10; done
  if [ $ok2 = 1 ]; then
    log "OCR: catena completa pronta"
    python ocr_compare.py run --engine oxrfull --url http://127.0.0.1:8000 --workers 4 --out $OUT
  else
    log "ERRORE: catena completa non partita, vedi oxr_setup.log, oxr_layout.log, oxr_api.log"
  fi
  kill $API $LA 2>/dev/null
else
  log "ERRORE: OXR non partito, vedi oxr_vllm.log e oxr_setup.log"
fi
kill $SRV 2>/dev/null
python ocr_compare.py score --out $OUT
copy
log "OCR_BENCH_FINITO"

log "embedding (8 modelli, con misura su CPU)"
python embed_bench.py --models e5,bge,qwen06,qwen4,harrier06,harrier270,granite311,granite97 --cpu --out /content/out/embed2
copy
log "BENCH_FINITO"
copy
