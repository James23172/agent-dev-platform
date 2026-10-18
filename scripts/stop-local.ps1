$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$metadataPath = Join-Path $projectRoot '.runtime\server.json'
if (-not (Test-Path -LiteralPath $metadataPath)) { Write-Output 'Not started.'; return }
$metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
$serverProcess = Get-Process -Id $metadata.pid -ErrorAction SilentlyContinue
if (-not $serverProcess) { Write-Output 'Already stopped.'; return }
$expectedPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$venvConfiguration = Get-Content -LiteralPath (Join-Path $projectRoot '.venv\pyvenv.cfg')
$pythonHome = ($venvConfiguration | Where-Object { $_ -match '^home\s*=' }) -replace '^home\s*=\s*', ''
$basePython = Join-Path $pythonHome 'python.exe'
$processInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $($metadata.pid)"
$expectedCommand = '-m agent_dev.api --port ' + $metadata.port
if ($metadata.project -ne $projectRoot -or $serverProcess.Path -notin @($expectedPython, $basePython) -or -not $processInfo.CommandLine.EndsWith($expectedCommand)) {
    throw 'Process identity mismatch; refusing to stop an unrelated process.'
}
$token = (Get-Content -LiteralPath (Join-Path $projectRoot '.runtime\control-token') -Raw).Trim()
$null = Invoke-RestMethod "http://127.0.0.1:$($metadata.port)/api/shutdown" -Method Post -Headers @{ 'X-Control-Token' = $token } -TimeoutSec 5
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    if (-not (Get-Process -Id $metadata.pid -ErrorAction SilentlyContinue)) {
        Write-Output 'Stopped; active task processes cleaned up.'
        return
    }
    Start-Sleep -Milliseconds 500
}
throw 'Graceful shutdown timed out. Inspect the server log; no unrelated process was killed.'
