<#
.SYNOPSIS
  Pubblica il connettore MCP come eseguibile autonomo a file singolo (non richiede .NET sul PC che lo usa).
.DESCRIPTION
  L'uscita va in mcp-server/artifacts/<runtime>/ (ignorata da git). La prima volta .NET scarica da NuGet i runtime pack
  dei sistemi richiesti. Con -Source si limita il ripristino alle origini indicate (per esempio una cartella locale).
.EXAMPLE
  ./publish.ps1
.EXAMPLE
  ./publish.ps1 -Runtime win-x64
.EXAMPLE
  ./publish.ps1 -Runtime win-x64 -Source "$env:USERPROFILE\.nuget\packages"
#>
param(
    [string[]]$Runtime = @('win-x64', 'linux-x64'),
    [string[]]$Source = @()
)
$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'CrystalBall.Mcp'
$sourceArgs = @($Source | ForEach-Object { '--source'; $_ })

foreach ($rid in $Runtime) {
    $out = Join-Path $PSScriptRoot "artifacts/$rid"
    Write-Host "Pubblicazione per $rid in corso..."
    dotnet publish $project -c Release -r $rid --self-contained `
        -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:DebugType=embedded `
        -o $out @sourceArgs
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Pubblicazione per $rid non riuscita (codice $LASTEXITCODE)."
        exit $LASTEXITCODE
    }
    Get-ChildItem $out -File | ForEach-Object { Write-Host ("  {0}  {1:N1} MB" -f $_.FullName, ($_.Length / 1MB)) }
}
