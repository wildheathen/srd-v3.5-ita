#!/usr/bin/env bash
# Solo traduzione (es. sulla G4) (parte scritta in /content/cb/mt_shard), copie su Drive ogni 3 minuti.
set -u
D="/content/drive/MyDrive/Progetto MCP D&D"; TAG=${TAG:-cb-g4}
log() { echo "$(date +%T) $*"; }
sync() { mkdir -p "$D/traduzioni/mt" "$D/log/$TAG"; [ -d /content/out/mt ] && cp -ru /content/out/mt/. "$D/traduzioni/mt/"; cp -u /content/out/*.log "$D/log/$TAG/" 2>/dev/null; }
until grep -q FATTO /content/out/setup.log 2>/dev/null; do sleep 20; done
log "installazioni finite, parte $(cat /content/cb/mt_shard)"
( while true; do sleep 180; sync; done ) & SYNC_PID=$!
cd /content/cb
python translate_batch.py --out /content/out/mt --skip-books "CAr,CD,CAd,CW" >> /content/out/mt.log 2>&1
sync; kill $SYNC_PID 2>/dev/null; log "TRADUZIONE_FINITA"; sync
