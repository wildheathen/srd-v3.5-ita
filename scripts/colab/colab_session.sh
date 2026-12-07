#!/usr/bin/env bash
# Pilota la sessione Colab della prova (da WSL). Ogni sottocomando fa una cosa sola.
#   bash colab_session.sh gpus            GPU permesse dal piano, saldo e consumo (non avvia nulla)
#   bash colab_session.sh new [GPU|cpu]  crea la VM (default G4; cpu = senza GPU)          <- costa unità
#   bash colab_session.sh push            carica script, input e pagine PNG sulla VM
#   bash colab_session.sh setup           installazioni (in background) ; poi: log setup
#   bash colab_session.sh job ocr|translate|embed|wotc|mt   avvia un lavoro in background sulla VM
#   bash colab_session.sh log NOME        ultime righe del log di un lavoro
#   bash colab_session.sh fetch           scarica /content/out in colab-out/ (fuori da git)
#   bash colab_session.sh stop            spegne la VM e mostra sessioni e saldo
set -euo pipefail
C="${COLAB_BIN:-$(command -v colab || echo /home/gonzo/.local/bin/colab)} ${CB_CONFIG:+--config $CB_CONFIG}"
S=${CB_S:-cb-bench}
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
PAGES="${CB_PAGES:-/mnt/c/Users/david/AppData/Local/Temp/cb-ocr-pages}"

bg() {  # $1 nome log, $2 comando shell da lanciare staccato sulla VM
  # stdin/stdout del processo staccati dal kernel: altrimenti exec può restare appeso
  printf 'import subprocess, os\nos.makedirs("/content/out", exist_ok=True)\nf = open("/content/out/%s.log", "a")\np = subprocess.Popen(["bash", "-c", %s], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)\nprint("avviato pid", p.pid)\n' \
    "$1" "$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$2")" | timeout 180 $C exec -s $S --timeout 120
}

case "${1:-}" in
  gpus) /home/gonzo/.local/share/uv/tools/google-colab-cli/bin/python "$HERE/colab_gpus.py" ;;
  new)
    if [ "${2:-}" = cpu ]; then
      $C new -s $S
      $C usage
    else
      $C new -s $S --gpu "${2:-G4}"
      $C usage
      echo '!nvidia-smi' | $C exec -s $S
    fi ;;
  push)
    tmp=$(mktemp -d)
    tar -C "$HERE" --exclude=__pycache__ -czf "$tmp/cb.tgz" .
    $C upload -s $S "$tmp/cb.tgz" /content/cb.tgz
    if [ -d "$PAGES" ]; then tar -C "$PAGES" -czf "$tmp/pages.tgz" . && $C upload -s $S "$tmp/pages.tgz" /content/pages.tgz; fi
    printf '%s\n' '!mkdir -p /content/cb /content/pages /content/pdf && tar -xzf /content/cb.tgz -C /content/cb && (test -f /content/pages.tgz && tar -xzf /content/pages.tgz -C /content/pages || true) && ls /content/cb /content/pages' | $C exec -s $S
    rm -rf "$tmp" ;;
  pdfs)  # alternativa al rendering locale: carica i PDF sulla VM (dopo setup, serve pymupdf) e genera le PNG lì
    PDFDIR="${CB_PDFS:-/mnt/c/Users/david/Desktop/D&D}"
    python3 -c 'import json,sys; [print(p["pdf"]) for p in json.load(open(sys.argv[1]))]' "$HERE/pages.json" |
      while IFS= read -r f; do
        # i file grandi (oltre ~100 MB il server risponde 500) vanno in parti da 40 MB, ricomposte sulla VM
        tmp=$(mktemp -d); split -b 40M -d "$PDFDIR/$f" "$tmp/part_"
        for p in "$tmp"/part_*; do echo "carico $f $(basename "$p")"; $C upload -s $S "$p" "/content/pdf/parts/$(basename "$p")" </dev/null; done
        python3 -c 'import json,sys; print("import glob,os,shutil\nps=sorted(glob.glob(\"/content/pdf/parts/part_*\"))\nwith open(\"/content/pdf/\"+%s,\"wb\") as o:\n  [shutil.copyfileobj(open(p,\"rb\"),o) for p in ps]\n[os.remove(p) for p in ps]\nprint(len(ps),\"parti ricomposte\")" %% json.dumps(sys.argv[1]))' "$f" | $C exec -s $S --timeout 120
        rm -rf "$tmp"
      done
    printf '%s\n' '!cd /content/cb && python render_pages.py /content/pdf /content/pages' | $C exec -s $S --timeout 300 ;;
  setup) bg setup "bash /content/cb/setup_vm.sh" ;;
  job)
    A=$(printf "%q " "${@:3}")  # argomenti con le virgolette giuste (es. espressioni regolari con parentesi)
    case "$2" in
      ocr) bg ocr "python /content/cb/ocr_bench.py $A" ;;
      translate) bg translate "python /content/cb/translate_bench.py $A" ;;
      embed) bg embed "python /content/cb/embed_bench.py $A" ;;
      wotc)  # archivio WotC (VM CPU). Senza la cartella di progetto Drive non è montato: i file andrebbero persi
        drive="/content/drive/MyDrive/Progetto MCP D&D"
        bg wotc "test -d '$drive' || { echo 'Drive non montato: lanciare colab drivemount'; exit 1; }; python -u /content/cb/wotc_archive.py --out '$drive/web-archive/wotc-3e' $A" ;;
      mt) bg mt "python /content/cb/translate_batch.py $A" ;;
      *) echo "lavoro sconosciuto: $2"; exit 2 ;;
    esac ;;
  log) printf 'print(open("/content/out/%s.log", errors="replace").read()[-4000:])\n' "$2" | $C exec -s $S ;;
  fetch)
    mkdir -p "$REPO/colab-out"
    echo '!cd /content && tar -czf /content/out.tgz out' | $C exec -s $S --timeout 300
    $C download -s $S /content/out.tgz "$REPO/colab-out/out.tgz"
    tar -xzf "$REPO/colab-out/out.tgz" -C "$REPO/colab-out" && ls -R "$REPO/colab-out/out" | head -50 ;;
  stop)
    $C stop -s $S || true
    $C sessions
    $C usage ;;
  *) sed -n 2,12p "$0"; exit 2 ;;
esac
