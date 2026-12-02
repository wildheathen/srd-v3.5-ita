#!/usr/bin/env bash
# Copia file dal PC a "Il mio Drive/Progetto MCP D&D/<sottocartella>" passando da una VM Colab con Drive montato.
# A pezzi da 40 MB (colab upload rifiuta i file oltre ~100 MB) e con verifica MD5 di ogni file.
# Salta i file già presenti su Drive con la stessa dimensione.
#
# Uso (in WSL): CB_S=cb-big CB_CONFIG=~/.config/colab-cli/cb-big.json bash drive_upload.sh <sottocartella> file1 [file2 ...]
set -uo pipefail
C="timeout 300 /home/gonzo/.local/bin/colab ${CB_CONFIG:+--config $CB_CONFIG}"  # timeout: colab exec a volte resta appeso
S=${CB_S:-cb-bench}
SUB="$1"; shift
DEST="${CB_DEST:-/content/drive/MyDrive/Progetto MCP D&D/$SUB}"  # CB_DEST: qualsiasi cartella sulla VM
STAGE="/content/stage_$$"
JOIN=$(mktemp)
cat > "$JOIN" <<'EOF'
import glob, hashlib, os, sys
stage, dest, name, size = os.environ["CB_STAGE"], os.environ["CB_DEST"], os.environ["CB_NAME"], int(os.environ["CB_SIZE"])
os.makedirs(dest, exist_ok=True)
out = os.path.join(dest, name)
if os.path.exists(out) and os.path.getsize(out) == size and not glob.glob(stage + "/part_*"):
    print("GIA_PRESENTE"); sys.exit(0)
ps = sorted(glob.glob(stage + "/part_*"))
h = hashlib.md5()
with open(out, "wb") as o:
    for p in ps:
        with open(p, "rb") as i:
            b = i.read(); h.update(b); o.write(b)
        os.remove(p)
print("MD5", h.hexdigest(), os.path.getsize(out))
EOF
CHECK=$(mktemp)
cat > "$CHECK" <<'EOF'
import os
p = os.path.join(os.environ["CB_DEST"], os.environ["CB_NAME"])
print("SIZE", os.path.getsize(p) if os.path.exists(p) else -1)
EOF
# cartella di appoggio: va creata davvero, altrimenti ogni upload risponde 500 (colab exec a volte va a vuoto)
for try in 1 2 3; do
  printf '!mkdir -p "%s" && rm -f "%s"/part_* && echo STAGE_OK\n' "$STAGE" "$STAGE" | $C exec -s $S --timeout 100 2>/dev/null | grep -q STAGE_OK && break
  [ $try = 3 ] && { echo "ERRORE: impossibile creare $STAGE sulla VM"; exit 1; }
  sleep 10
done
ok=0; ko=0; skip=0
for f in "$@"; do
  n=$(basename "$f"); size=$(stat -c %s "$f")
  remote=$($C exec -s $S -f "$CHECK" --env "CB_DEST=$DEST" --env "CB_NAME=$n" --timeout 100 2>/dev/null | grep -o "SIZE -\?[0-9]*" | awk '{print $2}')
  if [ "${remote:-x}" = "$size" ]; then echo "SALTATO (già su Drive) $n"; skip=$((skip+1)); continue; fi
  tmp=$(mktemp -d); split -b 40M -d "$f" "$tmp/part_"
  up=1
  for p in "$tmp"/part_*; do
    for try in 1 2 3; do $C upload -s $S "$p" "$STAGE/$(basename "$p")" </dev/null 2>&1 | grep -q Uploaded && break; [ $try = 3 ] && up=0; sleep 5; done
  done
  local_md5=$(md5sum < "$f" | cut -c1-32)
  res=$($C exec -s $S -f "$JOIN" --env "CB_STAGE=$STAGE" --env "CB_DEST=$DEST" --env "CB_NAME=$n" --env "CB_SIZE=$size" --timeout 250 2>&1 | grep -E "^MD5|GIA_PRESENTE" | tail -1)
  if [ $up = 1 ] && echo "$res" | grep -q "$local_md5"; then echo "OK $n ($size byte)"; ok=$((ok+1)); else echo "ERRORE $n: caricamento=$up risposta='$res' md5 locale=$local_md5"; ko=$((ko+1)); fi
  rm -rf "$tmp"
done
rm -f "$JOIN" "$CHECK"
echo "FINE: $ok copiati, $skip già presenti, $ko errori"
