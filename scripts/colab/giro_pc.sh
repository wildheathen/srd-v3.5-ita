#!/usr/bin/env bash
# Dal PC (WSL), per un giro avviato con giro_dicembre.sh: tiene attivo il kernel, scarica una copia dei risultati
# ogni COPIA secondi e, appena il giro è finito (o la VM è persa), scarica tutto e spegne la VM.
#   bash giro_pc.sh SESSIONE CONFIG CARTELLA_LOCALE [OGNI=240] [COPIA=1200]
# Nella cartella locale: out-<ora>.tgz (copie), out-finale.tgz e giro_pc.log. Si ferma con /tmp/cb-giro-SESSIONE.stop
# FINE=testo che segna la fine nell'ultima riga di giro.log (predefinito GIRO_FINITO). Dopo 2 errori di fila
# riavvia il kernel: Colab a volte perde la connessione, ma i lavori staccati continuano.
set -u
S=${1:?sessione}; CFG=${2:?config}; DEST=${3:?cartella}; EVERY=${4:-240}; COPY=${5:-1200}; FINE=${FINE:-GIRO_FINITO}
C="${COLAB_BIN:-$(command -v colab || echo /home/gonzo/.local/bin/colab)} --config $CFG"
STOP=/tmp/cb-giro-$S.stop; rm -f "$STOP"; mkdir -p "$DEST"
log() { echo "$(date +%T) $*" | tee -a "$DEST/giro_pc.log"; }
fetch() {  # $1 nome del file locale
  printf '%s\n' '!cd /content && tar -czf /content/out.tgz out ocr-batch 2>/dev/null; ls -la /content/out.tgz' \
    | timeout 600 $C exec -s "$S" --timeout 500 >/dev/null 2>&1 \
    && timeout 900 $C download -s "$S" /content/out.tgz "$DEST/$1" >/dev/null 2>&1 \
    && log "copia scaricata: $1 ($(du -h "$DEST/$1" | cut -f1))" || { log "ERRORE nello scaricare $1"; return 1; }
}
fails=0; last=$(date +%s)
while [ ! -f "$STOP" ]; do
  out=$(printf '%s\n' '!tail -n 1 /content/out/giro.log; grep -h "^\[" /content/out/ocr_it.log 2>/dev/null | tail -n 1; tail -n 1 /content/out/mt.log 2>/dev/null' \
        | timeout 120 $C exec -s "$S" --timeout 60 2>&1)
  if [ $? -eq 0 ]; then
    fails=0; log "ok | $(echo "$out" | tr '\n' ' ' | sed 's/.*settings.json//' | cut -c1-400)"
    if echo "$out" | grep -qF "$FINE"; then
      fetch out-finale.tgz && { $C stop -s "$S"; log "VM spenta: giro finito"; $C usage | tail -n 3 | tee -a "$DEST/giro_pc.log"; exit 0; }
    fi
    if [ $(( $(date +%s) - last )) -ge "$COPY" ]; then fetch "out-$(date +%H%M).tgz"; last=$(date +%s); fi
  else
    fails=$((fails+1)); log "ERRORE ($fails) | $(echo "$out" | tail -n 2 | tr '\n' ' ')"
    $C sessions 2>&1 | grep -q "$S" || { log "sessione $S non più attiva: mi fermo"; exit 1; }
    [ $fails -ge 2 ] && { timeout 180 $C restart-kernel -s "$S" >/dev/null 2>&1 && log "kernel riavviato"; }
  fi
  [ $fails -ge 5 ] && { log "5 errori di fila: mi fermo (la VM resta accesa, controllare)"; exit 1; }
  sleep "$EVERY"
done
log "fermato con $STOP"
