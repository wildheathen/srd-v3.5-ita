#!/bin/sh
# Rifà gli screenshot dei mockup della direzione A con Impeccable.
# Serve il server locale: python -m http.server 8765 (dalla radice del repository).
# Uso: sh docs/design/mockup/_screenshot.sh <cartella-della-skill-impeccable>
set -eu
IMP="${1:?percorso della skill impeccable}/scripts/impeccable"
export DO_NOT_TRACK=1 IMPECCABLE_NO_UPDATE_CHECK=1
BASE="http://127.0.0.1:8765/docs/design/mockup/a-carte.html"
OUT="docs/design/mockup/shots"
TMP="$(mktemp -d)"
mkdir -p "$TMP"

shot() { # $1 query+hash  $2 viewport  $3 nome
  "$IMP" shot "$BASE?$1" --viewport "$2" --out "$TMP" >/dev/null 2>&1
  mv "$TMP/$2.png" "$OUT/$3.png"
}

rm -f "$OUT"/a-carte-*.png
for v in 1 2 3 4 5; do
  for sc in lista fuoco mostri troll preparati; do
    shot "v=$v#$sc" 390x844 "a-carte-v$v-$sc-telefono"
  done
  shot "v=$v#lista" 1440x900 "a-carte-v$v-lista-1440x900"
  shot "v=$v#troll" 1920x1080 "a-carte-v$v-troll-1920x1080"
  shot "v=$v#fuoco" 2560x1080 "a-carte-v$v-fuoco-2560x1080"
done
# pannello laterale: 21:9, 16:9 grande, 16:9 piccolo (chiuso e aperto)
shot "v=1#troll" 2560x1080 "a-carte-v1-troll-2560x1080"
shot "v=1&pannello=chat#troll" 2560x1080 "a-carte-v1-troll-2560x1080-chat"
shot "v=1&pannello=chiuso#fuoco" 2560x1080 "a-carte-v1-fuoco-2560x1080-pannello-nascosto"
shot "v=1#fuoco" 1920x1080 "a-carte-v1-fuoco-1920x1080"
shot "v=1&pannello=chat#fuoco" 1920x1080 "a-carte-v1-fuoco-1920x1080-chat"
shot "v=1#troll" 1440x900 "a-carte-v1-troll-1440x900"
shot "v=1&pannello=aperto#troll" 1440x900 "a-carte-v1-troll-1440x900-pannello-aperto"
shot "v=1&pannello=chat#fuoco" 1440x900 "a-carte-v1-fuoco-1440x900-chat"
shot "v=1#preparati" 1440x900 "a-carte-v1-preparati-1440x900"
rm -rf "$TMP"
ls "$OUT"/a-carte-*.png | wc -l
