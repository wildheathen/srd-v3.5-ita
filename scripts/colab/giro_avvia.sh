#!/usr/bin/env bash
# Avvia un giro senza Drive su una VM nuova (da WSL, dalla cartella scripts/colab).          <- costa unità
#   bash giro_avvia.sh SESSIONE GPU[,GPU...] STAGING [VAR=valore ...]
# STAGING contiene prev_mt.tgz (facoltativo) e i PDF da caricare (*.pdf, facoltativi). Le VAR vanno a
# giro_dicembre.sh (OCR="BE=/content/pdf/BE-it.pdf", SHARD="0/2", RETRY=...). Chiede la GPU ogni 2 minuti
# CB_DEST: cartella dei risultati (predefinita quella del PC); COLAB_BIN: la CLI (predefinita: quella nel PATH).
# per al massimo TENTATIVI volte (predefinito 15, cioè 30 minuti; Colab risponde 503 quando non ce n'è), poi lancia giro_pc.sh in background.
set -u
S=${1:?sessione}; GPU=${2:?gpu}; STAGE=${3:?cartella}; shift 3
CFG="$HOME/.config/colab-cli/$S.json"
C="${COLAB_BIN:-$(command -v colab || echo /home/gonzo/.local/bin/colab)} --config $CFG"
HERE="$(cd "$(dirname "$0")" && pwd)"
log() { echo "$(date +%T) [$S] $*"; }
# GPU può essere un elenco separato da virgole (es. G4,A100): a ogni tentativo si prova la successiva
IFS=, read -ra GPUS <<< "$GPU"; ok=""
for i in $(seq 1 "${TENTATIVI:-15}"); do
  g=${GPUS[$(( (i - 1) % ${#GPUS[@]} ))]}
  $C new -s "$S" --gpu "$g" && { ok=$g; break; }
  log "GPU $g non disponibile (tentativo $i), riprovo tra 2 minuti"; sleep 120
done
[ -n "$ok" ] && log "GPU ottenuta: $ok"
$C sessions 2>&1 | grep -q "$S" || { log "nessuna VM ottenuta"; exit 1; }
echo '!nvidia-smi --query-gpu=name,memory.total --format=csv' | $C exec -s "$S"
CB_S=$S CB_CONFIG=$CFG CB_PAGES=/nessuna bash "$HERE/colab_session.sh" push >/dev/null
[ -f "$STAGE/prev_mt.tgz" ] && $C upload -s "$S" "$STAGE/prev_mt.tgz" /content/prev_mt.tgz
for f in "$STAGE"/*.pdf; do [ -f "$f" ] && $C upload -s "$S" "$f" "/content/pdf/$(basename "$f")"; done
env=""; for kv in "$@"; do env="$env $(printf '%q' "$kv")"; done
printf 'import subprocess\nf = open("/content/out/giro.log", "a")\np = subprocess.Popen(["bash", "-c", %s], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)\nprint("giro avviato, pid", p.pid)\n' \
  "$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "mkdir -p /content/out; env$env bash /content/cb/giro_dicembre.sh")" \
  | sed '1i import os; os.makedirs("/content/out", exist_ok=True)' | $C exec -s "$S" --timeout 120
DEST="${CB_DEST:-/mnt/c/Users/david/AppData/Local/Temp/cb-giro}/$S"
setsid nohup bash "$HERE/giro_pc.sh" "$S" "$CFG" "$DEST" > /dev/null 2>&1 < /dev/null &
log "controllo dal PC avviato: $DEST/giro_pc.log"
