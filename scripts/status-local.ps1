$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$metadataPath = Join-Path $projectRoot '.runtime\server.json'
if (-not (Test-Path -LiteralPath $metadataPath)) { Write-Output 'Not started.'; return }
$metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
try {
    $health = Invoke-RestMethod "http://127.0.0.1:$($metadata.port)/health" -TimeoutSec 3
    $health | Select-Object service, status, configuration_ready
    Write-Output "Address: http://127.0.0.1:$($metadata.port)"
} catch { Write-Output 'Not responding. Inspect .runtime/server.stderr.log.' }
