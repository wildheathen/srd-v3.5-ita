R="$HOME/.local/bin/rclone"; T="cbdrive:Crystal Ball (rclone)"
O="--transfers 4 --checksum --log-level NOTICE --stats 60s --stats-one-line"
$R deletefile "$T/cb-prova.txt" 2>/dev/null
$R copy "/mnt/c/Users/david/Desktop/D&D" "$T/pdf" --include "*.pdf" --max-depth 1 $O
$R copy "/mnt/g/Manuali DnD/D-D-3-5e-Ita-Libro-Delle-Imprese-Eroiche_compressed_text.pdf" "$T/pdf" $O
$R copy "/mnt/g/Manuali DnD/dd-3.5-chases-epic-handbook-repo" "$T/pdf-en/archive-org/originali" --include "*.pdf" --exclude "*_text.pdf" $O
$R copy "/mnt/g/Manuali DnD/estratti/pdf-con-testo" "$T/pdf-en/archive-org/con-testo" $O
$R copy "/mnt/g/Manuali DnD/estratti/page-numbers" "$T/pdf-en/archive-org/page-numbers" $O
$R copy "/mnt/g/Manuali DnD/estratti/web-enhancements" "$T/pdf-en/web-enhancements" $O
$R copy "/mnt/g/Manuali DnD/web-compendium" "$T/pdf-en/web-compendium" $O
$R copy "/mnt/g/Manuali DnD/magazines/estratti" "$T/riviste" --files-from <(sed 's#^/mnt/g/Manuali DnD/magazines/estratti/##' /mnt/c/Users/david/AppData/Local/Temp/cb-keep-Dragon.txt /mnt/c/Users/david/AppData/Local/Temp/cb-keep-Dungeon.txt) $O
echo "COPIA_FINITA $(date +%T)"
