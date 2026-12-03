#!/usr/bin/env bash
# Catena notturna autosufficiente per una VM Colab con GPU (non serve il PC né drivemount).
# Richiede: /content/cb (script e input), /content/rclone (binario), /root/.config/rclone/rclone.conf (remote cbdrive).
# 1) scarica i PDF da Drive con rclone (riprova finché non ci sono tutti), 2) installazioni,
# 3) OCR dei manuali inglesi scansionati + Manuale del Giocatore italiano, 4) prova e lotto di traduzione.
# I risultati vanno su Drive ogni 5 minuti: se la VM cade, si perdono al massimo 5 minuti di lavoro.
set -u
R=/content/rclone
REMOTE="cbdrive:Crystal Ball (rclone)"
SKIP="CAr,CD,CAd,CW"
EN=("D&D 3.5 - Complete Divine.pdf" "D&D 3.5 - Complete-Scoundrel.pdf" "D&D 3.5 - Complete-Warrior.pdf" "D&D 3.5 - Deities & Demigods.pdf"
    "D&D 3.5 - Dragon-Magic.pdf" "D&D 3.5 - Dungeon-Masters-Guide.pdf" "D&D 3.5 - Epic-Level-Handbook.pdf" "D&D 3.5 - Frostburn.pdf"
    "D&D 3.5 - Heroes of Battle.pdf" "D&D 3.5 - Magic-of-Faerun.pdf" "D&D 3.5 - Players Handbook II.pdf")
IDS=(CD CS CW DD DM DMG EL Fr HB Mag PH2)
PHB="D&D.3.5e.-.ITA].-.Manuale.Base.I.v3.5.-.Manuale.del.Giocatore.(ocr).pdf"
log() { echo "$(date +%T) $*"; }
OLD="/content/drive/MyDrive/Progetto MCP D&D"   # cartella di Drive montata con drivemount (se c'è)
sync() {
  if [ -d "$OLD" ]; then
    mkdir -p "$OLD/ocr" "$OLD/traduzioni"
    cp -ru /content/ocr-batch/. "$OLD/ocr/" 2>/dev/null
    for x in mt_prova mt; do [ -d /content/out/$x ] && mkdir -p "$OLD/traduzioni/$x" && cp -ru /content/out/$x/. "$OLD/traduzioni/$x/"; done
    cp -u /content/out/*.log "$OLD/traduzioni/" 2>/dev/null
    return
  fi
  $R copy /content/ocr-batch "$REMOTE/ocr" --transfers 8 -q 2>/dev/null
  for x in mt_prova mt; do [ -d /content/out/$x ] && $R copy /content/out/$x "$REMOTE/traduzioni/$x" --transfers 8 -q 2>/dev/null; done
  $R copy /content/out "$REMOTE/log" --include "*.log" -q 2>/dev/null
}
mkdir -p /content/pdf/en /content/pdf/it /content/ocr-batch /content/out

log "installazioni in background"
( bash /content/cb/setup_vm.sh > /content/out/setup.log 2>&1; pip -q install chandra-ocr >> /content/out/setup.log 2>&1; echo FATTO >> /content/out/setup.log ) &

log "attendo Drive montato (fino a 15 minuti), poi uso rclone"
for i in $(seq 1 30); do [ -d "$OLD" ] && break; sleep 30; done
if [ -d "$OLD" ]; then
  log "Drive montato: copio i PDF dalla cartella del progetto"
  for f in "${EN[@]}"; do cp -n "$OLD/pdf-en/archive-org/originali/$f" /content/pdf/en/ 2>/dev/null; done
  cp -n "$OLD/pdf/$PHB" /content/pdf/it/ 2>/dev/null
fi
log "scarico i PDF mancanti con rclone (aspetto che la copia dal PC li abbia caricati)"
for try in $(seq 1 120); do
  missing=0
  for f in "${EN[@]}"; do [ -s "/content/pdf/en/$f" ] || { $R copy "$REMOTE/pdf-en/archive-org/originali/$f" /content/pdf/en/ -q 2>/dev/null; [ -s "/content/pdf/en/$f" ] || missing=$((missing+1)); }; done
  [ -s "/content/pdf/it/$PHB" ] || $R copy "$REMOTE/pdf/$PHB" /content/pdf/it/ -q 2>/dev/null
  [ $missing = 0 ] && break
  log "mancano $missing PDF inglesi, riprovo tra 2 minuti"; sleep 120
done
log "PDF inglesi presenti: $(ls /content/pdf/en | wc -l)/11, PHB: $(ls /content/pdf/it | wc -l)"

until grep -q FATTO /content/out/setup.log 2>/dev/null; do sleep 20; done
log "installazioni finite"

( while true; do sleep 300; sync; done ) & SYNC_PID=$!

cd /content/cb
args=(); for i in "${!EN[@]}"; do [ -s "/content/pdf/en/${EN[$i]}" ] && args+=("${IDS[$i]}=/content/pdf/en/${EN[$i]}"); done
log "OCR inglese: ${#args[@]} manuali"
python ocr_batch.py /content/ocr-batch/en "${args[@]}" --lang en --workers 32 >> /content/out/ocr_en.log 2>&1
[ -s "/content/pdf/it/$PHB" ] && { log "OCR Manuale del Giocatore italiano"; python ocr_batch.py /content/ocr-batch/it "PH=/content/pdf/it/$PHB" --lang it --workers 32 >> /content/out/ocr_it.log 2>&1; }
sync
log "prova di traduzione (40 voci)"
python translate_batch.py --limit 40 --out /content/out/mt_prova --skip-books "$SKIP" >> /content/out/mt.log 2>&1
sync
log "lotto completo di traduzione"
python translate_batch.py --out /content/out/mt --skip-books "$SKIP" >> /content/out/mt.log 2>&1
sync
kill $SYNC_PID 2>/dev/null
log "NOTTE_FINITA"
sync
