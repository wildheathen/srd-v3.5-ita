#!/usr/bin/env bash
# Tiene attivo il kernel di una VM Colab: ogni N secondi esegue un comando breve e annota lo stato.
# Colab chiude le VM con GPU quando il kernel resta inattivo (~20 minuti), anche se un processo staccato lavora.
#   bash keepalive.sh SESSIONE [CONFIG] [SECONDI]     (da WSL; si ferma da solo se la sessione non esiste più)
# Si ferma anche creando il file /tmp/cb-keepalive-SESSIONE.stop
set -u
S=${1:?sessione}; CFG=${2:-}; EVERY=${3:-240}
C="/home/gonzo/.local/bin/colab ${CFG:+--config $CFG}"
STOP=/tmp/cb-keepalive-$S.stop; rm -f "$STOP"
fails=0
while [ ! -f "$STOP" ]; do
  out=$(printf '%s\n' '!tail -n 2 /content/out/notte.log; grep -h "^\[" /content/out/ocr_en.log /content/out/ocr_it_phb.log 2>/dev/null | tail -n 1; tail -n 1 /content/out/mt.log 2>/dev/null' \
        | timeout 120 $C exec -s "$S" --timeout 60 2>&1)
  if [ $? -eq 0 ]; then fails=0; echo "$(date +%T) ok | $(echo "$out" | tr '\n' ' ' | cut -c1-300)"
  else fails=$((fails+1)); echo "$(date +%T) ERRORE ($fails) | $(echo "$out" | tail -n 2 | tr '\n' ' ')"
       $C sessions 2>&1 | grep -q "$S" || { echo "$(date +%T) sessione $S non più attiva: mi fermo"; exit 1; }
  fi
  [ $fails -ge 5 ] && { echo "$(date +%T) 5 errori di fila: mi fermo"; exit 1; }
  sleep "$EVERY"
done
echo "$(date +%T) fermato con $STOP"
