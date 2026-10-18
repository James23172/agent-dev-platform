param([int]$Port = 8011)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runtimePath = Join-Path $projectRoot '.runtime'
New-Item -ItemType Directory -Force -Path $runtimePath | Out-Null
$baseUrl = "http://127.0.0.1:$Port"
try {
    $health = Invoke-RestMethod "$baseUrl/health" -TimeoutSec 2
    if ($health.service -eq 'agent-dev-platform') {
        Write-Output "Already running: $baseUrl"
        return
    }
    throw "Port $Port is occupied by another service."
} catch {
    if ($_.Exception.Message -like '*occupied*') { throw }
}
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $Port is already in use."
}
Push-Location $projectRoot
try {
    & uv sync --locked --extra dev
    if ($LASTEXITCODE -ne 0) { throw 'Dependency synchronization failed.' }
    & npm ci --ignore-scripts --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Browser acceptance dependency installation failed.' }
    $pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
    $serverProcess = Start-Process -FilePath $pythonExe -ArgumentList @('-m', 'agent_dev.api', '--port', $Port) -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runtimePath 'server.stdout.log') -RedirectStandardError (Join-Path $runtimePath 'server.stderr.log')
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        Start-Sleep -Milliseconds 500
        $serverProcess.Refresh()
        if ($serverProcess.HasExited) { throw 'Server exited. Inspect .runtime/server.stderr.log.' }
        try {
            $health = Invoke-RestMethod "$baseUrl/health" -TimeoutSec 2
            if ($health.service -eq 'agent-dev-platform') {
                Write-Output "Running: $baseUrl"
                Write-Output "Configuration ready: $($health.configuration_ready)"
                return
            }
        } catch { }
    }
    throw 'Server readiness timed out. Inspect .runtime/server.stderr.log.'
} finally { Pop-Location }
