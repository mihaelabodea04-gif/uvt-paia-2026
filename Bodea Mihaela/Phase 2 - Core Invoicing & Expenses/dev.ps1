# Starts the API (uvicorn :8000) and the frontend (Vite :3000) against the local PostgreSQL.
#
#   .\dev.ps1 start    PostgreSQL (if needed) + API + web app, detached
#   .\dev.ps1 stop     stop API and web app (leaves PostgreSQL running)
#   .\dev.ps1 status   what is running?
param([ValidateSet("start", "stop", "status")] [string]$Action = "start")

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $here "backend"
$frontend = Join-Path $here "frontend"
$nodeExe = Join-Path $here ".tools\node\node.exe"
if (-not (Test-Path $nodeExe)) {
    $siblingNode = Join-Path (Split-Path -Parent $here) "Phase 1 — Platform Foundation\.tools\node\node.exe"
    if (Test-Path $siblingNode) { $nodeExe = $siblingNode }
}
$runDir = Join-Path $here ".run"
New-Item -ItemType Directory -Path $runDir -Force | Out-Null

function Show-Status {
    foreach ($name in @("api", "web")) {
        $pidFile = Join-Path $runDir "$name.pid"
        if (Test-Path $pidFile) {
            $processId = Get-Content $pidFile
            $alive = Get-Process -Id $processId -ErrorAction SilentlyContinue
            if ($alive) { Write-Host "$name : running (pid $processId)" }
            else { Write-Host "$name : stopped (stale pid file)" }
        }
        else { Write-Host "$name : not started" }
    }
}

function Stop-Services {
    foreach ($name in @("api", "web")) {
        $pidFile = Join-Path $runDir "$name.pid"
        if (-not (Test-Path $pidFile)) { continue }
        $processId = Get-Content $pidFile
        $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
        if ($process) {
            # Kill the whole tree: uvicorn and vite both spawn children.
            & taskkill /PID $processId /T /F 2>$null | Out-Null
            Write-Host "stopped $name (pid $processId)"
        }
        Remove-Item $pidFile -Force
    }
}

function Wait-For {
    # Defaults must live in a param() block: PowerShell function parameter lists do not accept
    # `= value` (that is C# syntax and produces a misleading "missing terminator" parse error).
    param(
        [scriptblock]$Probe,
        [string]$Label,
        [int]$Attempts = 60
    )
    for ($i = 0; $i -lt $Attempts; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            if (& $Probe) { return $true }
        }
        catch { }
    }
    Write-Warning "$Label did not become ready - see the service output (uvicorn/Vite) above"
    return $false
}

switch ($Action) {
    "start" {
        Stop-Services

        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "db.ps1") status
        if ($LASTEXITCODE -ne 0) {
            & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "db.ps1") start
        }

        $env:DATABASE_URL = "postgresql+psycopg://ledger:ledger@127.0.0.1:5544/ledger"
        $env:ENV = "local"
        $env:ALLOWED_ORIGINS = "http://127.0.0.1:3000,http://localhost:3000"

        # Detached, using this shell's environment. Deliberately *no* -RedirectStandardOutput:
        # combining Start-Process with output redirection blocks on the child's job object on this
        # machine, which made this script hang without starting anything.
        $api = Start-Process -FilePath (Join-Path $backend ".venv\Scripts\python.exe") `
            -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
            -WorkingDirectory $backend -WindowStyle Hidden -PassThru
        Set-Content (Join-Path $runDir "api.pid") $api.Id

        $web = Start-Process -FilePath $nodeExe `
            -ArgumentList @("node_modules\vite\bin\vite.js", "--host", "127.0.0.1", "--port", "3000", "--strictPort") `
            -WorkingDirectory $frontend -WindowStyle Hidden -PassThru
        Set-Content (Join-Path $runDir "web.pid") $web.Id

        Wait-For { (Invoke-RestMethod "http://127.0.0.1:8000/healthz" -TimeoutSec 2).status -eq "ok" } "API" | Out-Null
        Wait-For { (Invoke-WebRequest "http://127.0.0.1:3000/" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } "Web app" | Out-Null

        Write-Host ""
        Write-Host "  App      : http://127.0.0.1:3000"
        Write-Host "  API docs : http://127.0.0.1:8000/docs"
        Write-Host "  Demo     : demo@freelancer.example / demo-password-2026"
        Write-Host "  Stop     : .\dev.ps1 stop"
    }
    "stop" {
        Stop-Services
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "db.ps1") status
    }
    "status" { Show-Status }
}

