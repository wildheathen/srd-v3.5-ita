#!/bin/sh
# Giro di controllo: ogni scheda con una voce lunga aperta, a 4 larghezze, in tema chiaro e scuro.
# Serve il server locale (python -m http.server 8765 dalla radice). Uso:
#   sh docs/design/verifica/_giro.sh <cartella-della-skill-impeccable>
set -eu
IMP="${1:?percorso della skill impeccable}/scripts/impeccable"
export DO_NOT_TRACK=1 IMPECCABLE_NO_UPDATE_CHECK=1
OUT="docs/design/verifica"
TMP="$(mktemp -d)"
VOCI="spells/wish feats/power-attack skills/tumble classes/wizard races/aasimar equipment/full-plate monsters/troll rules/combattimento-ii-movimento-e-azioni-speciali translation-status"
for tema in light dark; do
  mkdir -p "$OUT/$tema"
  for v in $VOCI; do
    nome=$(echo "$v" | tr '/' '_')
    for vp in 390x844 1440x900 1920x1080 2560x1080; do
      "$IMP" shot "http://127.0.0.1:8765/?tema=$tema#/$v" --viewport "$vp" --out "$TMP" >/dev/null 2>&1
      mv "$TMP/$vp.png" "$OUT/$tema/$nome-$vp.png"
    done
    # telefono: anche la lista della sezione
    sez=$(echo "$v" | cut -d/ -f1)
    "$IMP" shot "http://127.0.0.1:8765/?tema=$tema#/$sez" --viewport 390x844 --out "$TMP" >/dev/null 2>&1
    mv "$TMP/390x844.png" "$OUT/$tema/${sez}_lista-390x844.png"
  done
done
rm -rf "$TMP"
ls "$OUT"/light "$OUT"/dark | grep -c png
