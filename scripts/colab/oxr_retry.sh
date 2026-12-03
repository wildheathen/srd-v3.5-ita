#!/usr/bin/env bash
# Riprova OXR sulla L4: la porta 8080 è occupata da Colab, OXR va sulla 8090. Poi score e di nuovo gli embedding.
set -u
D="/content/drive/MyDrive/Progetto MCP D&D"; DEST="$D/log/cb-l4a/bench"; OUT=/content/ocrcmp
log() { echo "$(date +%T) $*"; }
copy() { mkdir -p "$DEST/ocrcmp"; cp -u $OUT/*.json "$DEST/ocrcmp/" 2>/dev/null; for e in chandra oxr oxrfull; do [ -d $OUT/$e ] && cp -ru $OUT/$e "$DEST/ocrcmp/"; done
         cp -ru /content/out/embed2 "$DEST/" 2>/dev/null; cp -u /content/out/bench.log /content/out/oxr_*.log "$DEST/" 2>/dev/null; }
cd /content/cb
log "OXR: avvio sulla porta 8090"
( cd /content && VLLM_PLUGINS=oxr exec /content/oxr-env/bin/vllm serve /content/oxr-model \
    --trust-remote-code --served-model-name oxr --chat-template /content/oxr-model/chat_template.jinja \
    --dtype bfloat16 --max-model-len 16384 --attention-config '{"backend":"TRITON_ATTN"}' \
    --host 127.0.0.1 --port 8090 --gpu-memory-utilization 0.75 --max-num-seqs 16 ) > /content/out/oxr_vllm.log 2>&1 &
SRV=$!
ok=0; for i in $(seq 1 80); do curl -sf http://127.0.0.1:8090/health >/dev/null && { ok=1; break; }; kill -0 $SRV 2>/dev/null || break; sleep 15; done
if [ $ok = 1 ]; then
  log "OXR pronto: pagina intera"
  python ocr_compare.py run --engine oxr --url http://127.0.0.1:8090/v1 --out $OUT; python ocr_compare.py score --out $OUT; copy
  log "OXR: catena completa"
  P=/content/oxr-pipe/bin
  ( cd /content/oxr-repo && MODEL_PATH=/content/oxr-model/layout_analysis/last.pth DFINE_DEVICE=cuda exec $P/python -m uvicorn dfine_la.api:app --app-dir services/layout_analyze --host 127.0.0.1 --port 8081 --workers 1 ) > /content/out/oxr_layout.log 2>&1 &
  LA=$!
  sed -e 's#http://127.0.0.1:8080/v1#http://127.0.0.1:8090/v1#' -e 's#port: 8000#port: 8070#' /content/oxr-repo/config.example.yaml > /content/oxr-config.yaml
  ( cd /content && exec $P/oxr serve --config /content/oxr-config.yaml ) > /content/out/oxr_api.log 2>&1 &
  API=$!
  ok2=0; for i in $(seq 1 60); do curl -s -o /dev/null http://127.0.0.1:8070/ && curl -s -o /dev/null http://127.0.0.1:8081/ && { ok2=1; break; }; sleep 10; done
  if [ $ok2 = 1 ]; then python ocr_compare.py run --engine oxrfull --url http://127.0.0.1:8070 --workers 4 --out $OUT
  else log "ERRORE: catena completa non partita (oxr_layout.log, oxr_api.log)"; fi
  kill $API $LA 2>/dev/null
else
  log "ERRORE: OXR non partito (oxr_vllm.log)"
fi
kill $SRV 2>/dev/null; sleep 5
python ocr_compare.py score --out $OUT; copy
log "OCR_BENCH_FINITO"
log "embedding (8 modelli, con misura su CPU)"
python embed_bench.py --models e5,bge,qwen06,qwen4,harrier06,harrier270,granite311,granite97 --cpu --out /content/out/embed2
copy
log "BENCH_FINITO"
