#!/usr/bin/env bash
# Catena per una VM Colab con GPU che usa solo Drive montato (colab drivemount): niente rclone, nessun token sulla VM.
# Riprende il lavoro già salvato su Drive (pagine OCR e traduzioni già fatte vengono saltate).
# 1) attende Drive, 2) copia PDF e risultati precedenti, 3) installazioni, 4) OCR manuali inglesi + PHB italiano,
# 5) prova e lotto di traduzione. Copia su Drive ogni 3 minuti.
# ATTENZIONE: Colab chiude la VM se il kernel resta inattivo (~20 minuti): dal PC va tenuto attivo con
# scripts/colab/keepalive.sh (un comando ogni 4 minuti). Vedi HANDOFF.md, incidente del 2026-12-03.
set -u
# Variabili (facoltative): TAG nome della VM per i log su Drive (log/<TAG>/), BOOKS sigle inglesi da leggere
# separate da virgole (predefinito: tutte; NONE = nessuna, solo traduzione), PHB_IT=0 per saltare il Manuale del Giocatore italiano,
# OCR_ONLY=1 per fermarsi dopo l'OCR (GPU piccole), WORKERS richieste in parallelo (predefinito 32).
TAG=${TAG:-$(hostname)}; BOOKS=${BOOKS:-}; PHB_IT=${PHB_IT:-1}; OCR_ONLY=${OCR_ONLY:-0}; WORKERS=${WORKERS:-32}
SKIP="CAr,CD,CAd,CW"
EN=("D&D 3.5 - Complete Divine.pdf" "D&D 3.5 - Complete-Scoundrel.pdf" "D&D 3.5 - Complete-Warrior.pdf" "D&D 3.5 - Deities & Demigods.pdf"
    "D&D 3.5 - Dragon-Magic.pdf" "D&D 3.5 - Dungeon-Masters-Guide.pdf" "D&D 3.5 - Epic-Level-Handbook.pdf" "D&D 3.5 - Frostburn.pdf"
    "D&D 3.5 - Heroes of Battle.pdf" "D&D 3.5 - Magic-of-Faerun.pdf" "D&D 3.5 - Players Handbook II.pdf")
IDS=(CD CS CW DD DM DMG EL Fr HB Mag PH2)
PHB="D&D.3.5e.-.ITA].-.Manuale.Base.I.v3.5.-.Manuale.del.Giocatore.(ocr).pdf"
D="/content/drive/MyDrive/Progetto MCP D&D"
log() { echo "$(date +%T) $*"; }
sync() {
  [ -d "$D" ] || { log "Drive non montato: copia saltata"; return; }
  mkdir -p "$D/ocr/en" "$D/ocr/it" "$D/traduzioni"
  cp -ru /content/ocr-batch/en/. "$D/ocr/en/" 2>/dev/null
  cp -ru /content/ocr-batch/it/. "$D/ocr/it/" 2>/dev/null
  for x in mt_prova mt; do [ -d /content/out/$x ] && mkdir -p "$D/traduzioni/$x" && cp -ru /content/out/$x/. "$D/traduzioni/$x/"; done
  mkdir -p "$D/log/$TAG"; cp -u /content/out/*.log "$D/log/$TAG/" 2>/dev/null
}
mkdir -p /content/pdf/en /content/pdf/it /content/ocr-batch/en /content/ocr-batch/it /content/out

log "installazioni in background"
( bash /content/cb/setup_vm.sh > /content/out/setup.log 2>&1; pip -q install chandra-ocr >> /content/out/setup.log 2>&1; echo FATTO >> /content/out/setup.log ) &

log "attendo Drive montato (fino a 30 minuti)"
for i in $(seq 1 60); do [ -d "$D" ] && break; sleep 30; done
[ -d "$D" ] || { log "ERRORE: Drive non montato dopo 30 minuti, mi fermo"; exit 1; }

log "copio i PDF e il lavoro già fatto da Drive"
[ "$BOOKS" = NONE ] || for f in "${EN[@]}"; do cp -n "$D/pdf-en/archive-org/originali/$f" /content/pdf/en/ 2>/dev/null; done
[ "$PHB_IT" = 1 ] && cp -n "$D/pdf/$PHB" /content/pdf/it/ 2>/dev/null
if [ -n "$BOOKS" ]; then  # solo i manuali da leggere: copiare tutte le pagine da Drive richiede ore
  for b in ${BOOKS//,/ }; do [ -d "$D/ocr/en/$b" ] && mkdir -p /content/ocr-batch/en/$b && cp -rn "$D/ocr/en/$b/." /content/ocr-batch/en/$b/ 2>/dev/null; done
else
  cp -rn "$D/ocr/en/." /content/ocr-batch/en/ 2>/dev/null
fi
[ -d "$D/ocr/it/PH" ] && cp -rn "$D/ocr/it/PH" /content/ocr-batch/it/ 2>/dev/null
for x in mt_prova mt; do [ -d "$D/traduzioni/$x" ] && mkdir -p /content/out/$x && cp -rn "$D/traduzioni/$x/." /content/out/$x/; done
log "PDF inglesi: $(ls /content/pdf/en | wc -l)/11, PHB: $(ls /content/pdf/it | wc -l); pagine già fatte: $(find /content/ocr-batch -name 'p*.json' | wc -l)"

until grep -q FATTO /content/out/setup.log 2>/dev/null; do sleep 20; done
log "installazioni finite"

( while true; do sleep 180; sync; done ) & SYNC_PID=$!

cd /content/cb
args=(); for i in "${!EN[@]}"; do
  [ -n "$BOOKS" ] && [[ ",$BOOKS," != *",${IDS[$i]},"* ]] && continue
  [ -s "/content/pdf/en/${EN[$i]}" ] && args+=("${IDS[$i]}=/content/pdf/en/${EN[$i]}")
done
log "OCR inglese: ${#args[@]} manuali"
[ ${#args[@]} -gt 0 ] && python ocr_batch.py /content/ocr-batch/en "${args[@]}" --lang en --workers $WORKERS >> /content/out/ocr_en.log 2>&1
sync
[ "$PHB_IT" = 1 ] && [ -s "/content/pdf/it/$PHB" ] && { log "OCR Manuale del Giocatore italiano"; python ocr_batch.py /content/ocr-batch/it "PH=/content/pdf/it/$PHB" --lang it --workers $WORKERS >> /content/out/ocr_it_phb.log 2>&1; }
sync
if [ "$OCR_ONLY" = 1 ]; then kill $SYNC_PID 2>/dev/null; log "OCR_FINITO (solo OCR)"; sync; exit 0; fi
log "prova di traduzione (40 voci)"
python translate_batch.py --limit 40 --out /content/out/mt_prova --skip-books "$SKIP" >> /content/out/mt.log 2>&1
sync
log "lotto completo di traduzione"
python translate_batch.py --out /content/out/mt --skip-books "$SKIP" >> /content/out/mt.log 2>&1
sync
kill $SYNC_PID 2>/dev/null
log "NOTTE_FINITA"
sync
