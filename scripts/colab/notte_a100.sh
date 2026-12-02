#!/usr/bin/env bash
# Catena notturna sull'A100, senza bisogno del PC: fine OCR -> copia su Drive -> prova di traduzione -> lotto completo.
# Copia i risultati su Drive ogni 5 minuti (la VM viene chiusa da Colab quando resta ferma).
D="/content/drive/MyDrive/Progetto MCP D&D"
SKIP="CAr,CD,CAd,CW"
sync() {
  [ -d "$D" ] || return 0
  mkdir -p "$D/ocr" "$D/traduzioni"
  cp -ru /content/ocr-batch/. "$D/ocr/" 2>/dev/null
  for x in mt_prova mt; do [ -d /content/out/$x ] && mkdir -p "$D/traduzioni/$x" && cp -ru /content/out/$x/. "$D/traduzioni/$x/"; done
  cp -u /content/out/*.log "$D/traduzioni/" 2>/dev/null
}
echo "$(date +%T) attendo la fine dell'OCR"
while pgrep -f "[o]cr_batch.py" >/dev/null; do sleep 60; done
echo "$(date +%T) OCR finito; attendo Drive (max 60 min)"
for i in $(seq 1 60); do [ -d "$D" ] && break; sleep 60; done
[ -d "$D" ] && echo "Drive presente" || echo "ATTENZIONE: Drive non montato, i risultati restano solo sulla VM"
sync
( while true; do sleep 300; sync; done ) &
SYNC_PID=$!
cd /content/cb
echo "$(date +%T) prova di traduzione (40 voci)"
python translate_batch.py --limit 40 --out /content/out/mt_prova --skip-books "$SKIP"
sync
echo "$(date +%T) lotto completo"
python translate_batch.py --out /content/out/mt --skip-books "$SKIP"
sync
# niente processi accesi a fine lavoro: la VM resta inattiva e Colab la chiude
kill $SYNC_PID 2>/dev/null
echo "$(date +%T) NOTTE_FINITA"
