#!/usr/bin/env bash
# Test sulle tabelle (pagine dei PDF digitali con tabelle): chandra, OXR pagina intera, OXR catena completa.
set -u
D="/content/drive/MyDrive/Progetto MCP D&D"; DEST="$D/log/cb-l4a/bench-tabelle"; OUT=/content/tabcmp
log() { echo "$(date +%T) $*"; }
copy() { mkdir -p "$DEST/ocrcmp"; cp -u $OUT/*.json "$DEST/ocrcmp/" 2>/dev/null; for e in chandra oxr oxrfull; do [ -d $OUT/$e ] && cp -ru $OUT/$e "$DEST/ocrcmp/"; done
         cp -ru /content/out/embed2 "$DEST/" 2>/dev/null; cp -u /content/out/bench.log /content/out/oxr_*.log "$DEST/" 2>/dev/null; }
cd /content/cb
log "TABELLE: preparo le pagine"; python ocr_compare.py prepare-tables --k-en 8 --out $OUT
log "TABELLE: chandra"; python ocr_compare.py run --engine chandra --out $OUT; copy
log "OXR: avvio sulla porta 8090"
( cd /content && VLLM_PLUGINS=oxr exec /content/oxr-env/bin/vllm serve /content/oxr-model \
    --trust-remote-code --served-model-name oxr --chat-template /content/oxr-model/chat_template.jinja \
    --dtype bfloat16 --max-model-len 16384 --attention-config '{"backend":"TRITON_ATTN"}' \
    --host 127.0.0.1 --port 8090 --gpu-memory-utilization 0.75 --max-num-seqs 16 ) > /content/out/oxr_vllm.log 2>&1 &
SRV=$!
ok=0; for i in $(seq 1 80); do curl -sf http://127.0.0.1:8090/health >/dev/null && { ok=1; break; }; kill -0 $SRV 2>/dev/null || break; sleep 15; done
if [ $ok = 1 ]; then
  log "OXR pronto: pagina intera"
  python ocr_compare.py run --engine oxr --url http://127.0.0.1:8090/v1 --out $OUT; python ocr_compare.py score-tables --out $OUT; copy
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
python ocr_compare.py score-tables --out $OUT; copy
log "TABELLE_FINITO"
