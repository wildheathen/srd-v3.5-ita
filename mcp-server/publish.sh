#!/usr/bin/env bash
# Pubblica il connettore MCP come eseguibile autonomo a file singolo in mcp-server/artifacts/<runtime>/.
# Uso: ./publish.sh                      (win-x64 e linux-x64)
#      RUNTIMES=linux-x64 ./publish.sh   (uno solo)
# Gli argomenti passano a dotnet publish (per esempio --source <cartella> per limitare le origini NuGet).
set -euo pipefail
cd "$(dirname "$0")"
for rid in ${RUNTIMES:-win-x64 linux-x64}; do
  echo "Pubblicazione per $rid in corso..."
  dotnet publish CrystalBall.Mcp -c Release -r "$rid" --self-contained \
    -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:DebugType=embedded \
    -o "artifacts/$rid" "$@"
done
