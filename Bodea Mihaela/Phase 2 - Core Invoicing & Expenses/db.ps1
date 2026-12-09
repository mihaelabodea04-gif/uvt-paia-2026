# Local PostgreSQL 17 for Phase 1 development.
#
# There is no Docker on this machine, so the project ships a portable PostgreSQL distribution (the
# server binaries from the same release the `postgres:17-alpine` image uses) inside .tools/. It runs
# as a normal user process on port 5544 — no admin rights, no Windows service, nothing outside this folder.
#
# This distribution includes the server but no client tools (psql/createdb/pg_isready), so readiness
# checks and database creation go through psycopg — the same driver the API uses.
#
#   .\db.ps1 init     create the data directory (once)
#   .\db.ps1 start    start the server in the background, create the database if needed
#   .\db.ps1 stop     stop it
#   .\db.ps1 status   0 = running, 1 = not running
#   .\db.ps1 reset    stop, delete all data, re-init (destructive)
param([ValidateSet("init", "start", "stop", "status", "reset")] [string]$Action = "status")

$ErrorActionPreference = "Stop"

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
# PostgreSQL's Windows binaries (initdb.exe / postgres.exe) pass paths through the ANSI code page
# during bootstrap, which breaks when a path contains non-ASCII characters. Using 8.3 short paths
# keeps all paths pure ASCII.
function Resolve-AsciiPath([string]$Path) {
    if ($Path -notmatch '[^\x00-\x7F]') { return $Path }
    try {
        $fso = New-Object -ComObject Scripting.FileSystemObject
        $short = $fso.GetFolder($Path).ShortPath
        if ($short -and ($short -notmatch '[^\x00-\x7F]')) { return $short }
    } catch { }
    return $Path
}
$safeHere = Resolve-AsciiPath $here
$toolsRoot = Join-Path $here ".tools"
if (-not (Test-Path (Join-Path $toolsRoot "pgsql\bin\postgres.exe"))) {
    $siblingTools = Join-Path (Split-Path -Parent $here) "Phase 1 — Platform Foundation\.tools"
    if (Test-Path (Join-Path $siblingTools "pgsql\bin\postgres.exe")) { $toolsRoot = $siblingTools }
}
$safeTools = Resolve-AsciiPath $toolsRoot
$pgBin = Join-Path $safeTools "pgsql\bin"
$dataDir = Join-Path $safeHere ".pgdata"
$logFile = Join-Path $safeHere ".pgdata\log\postgresql.log"
$port = 5544
$dbName = "ledger"
$dbUser = "ledger"
$dbPassword = "ledger"
$python = Join-Path $here "backend\.venv\Scripts\python.exe"

function Invoke-Python {
    param([string]$Code)
    # A here-string becomes a "<string>" argument, which Windows PowerShell's native-command quoting
    # corrupts (module-path handling). Passing the code through a -File script avoids the quoting layer
    # entirely. Callers therefore prefer scripts/ helpers over inline snippets.
    & $python -c $Code
    return $LASTEXITCODE -eq 0
}

function Test-Ready {
    $env:PGPASSWORD = $dbPassword
    return Invoke-Python @"
import psycopg
try:
    psycopg.connect(host='127.0.0.1', port=$port, user='$dbUser', password='$dbPassword', dbname='postgres', connect_timeout=2).close()
    raise SystemExit(0)
except Exception:
    raise SystemExit(1)
"@
}

# One Python process that polls until PostgreSQL accepts SQL connections (not just TCP bind,
# since recovery may still be finishing for a moment after the port opens).
$readyScript = @"
import psycopg, sys, time
for _ in range(120):
    try:
        psycopg.connect(host='127.0.0.1', port=$port, user='$dbUser', password='$dbPassword', dbname='postgres', connect_timeout=1).close()
        sys.exit(0)
    except Exception:
        time.sleep(0.25)
sys.exit(1)
"@
$ensureDbScript = Join-Path $here "backend\scripts\create_dev_db.py"

switch ($Action) {
    "init" {
        if (Test-Path (Join-Path $dataDir "PG_VERSION")) {
            Write-Host "Cluster already initialised at $dataDir"
            exit 0
        }
        $passwordFile = Join-Path $safeHere ".pgdata.pw"
        # Explicit ASCII: Windows PowerShell 5.1 writes ANSI by default. The password is ASCII in any case.
        Set-Content -Path $passwordFile -Value $dbPassword -NoNewline -Encoding ASCII
        try {
            & (Join-Path $pgBin "initdb.exe") -D $dataDir -U $dbUser --pwfile=$passwordFile `
                --auth-local=trust --auth-host=scram-sha-256 -E UTF8 --locale=C 2>&1 | Out-Null
        }
        finally {
            Remove-Item -Path $passwordFile -Force -ErrorAction SilentlyContinue
        }
        if (-not (Test-Path (Join-Path $dataDir "PG_VERSION"))) { throw "initdb failed" }
        # -Encoding UTF8 is mandatory: Add-Content defaults to ANSI (cp1252) on Windows PowerShell 5.1.
        # Comments here may contain non-ASCII (em dash), and PostgreSQL parses postgresql.conf as UTF-8,
        # which then fails with: invalid byte sequence for encoding "UTF8": 0x97
        Add-Content -Path (Join-Path $dataDir "postgresql.conf") -Encoding UTF8 -Value @"

# --- project settings (Phase 1 local development) ---
port = $port
listen_addresses = '127.0.0.1'
max_connections = 50

# Log to .pgdata/log/ rather than stdout. The launcher must NOT use Start-Process redirection:
# on Windows that keeps the launching script alive until the child exits, which never happens for a
# server, so `db.ps1 start` would hang forever.
logging_collector = on
log_directory = 'log'
log_filename = 'postgresql.log'
log_rotation_age = 0
log_truncate_on_rotation = off
"@
        Write-Host "Initialised cluster at $dataDir"
    }
    "start" {
        if (-not (Test-Path (Join-Path $dataDir "PG_VERSION"))) { throw "Run '.\db.ps1 init' first." }
        if (Test-Ready) {
            Write-Host "PostgreSQL already running on 127.0.0.1:$port"
        }
        else {
            # Start-Process WITHOUT redirection: redirecting output keeps this script alive until the
            # child exits, and a server never does (that was the original `db.ps1 start` hang).
            # PostgreSQL writes to .pgdata/log/postgresql.log via logging_collector instead.
            Write-Host "Starting PostgreSQL on 127.0.0.1:$port ..."
            Start-Process -FilePath (Join-Path $pgBin "postgres.exe") `
                -ArgumentList @("-D", "`"$dataDir`"") `
                -WorkingDirectory $safeHere -WindowStyle Hidden | Out-Null
            & $python -c $readyScript
            if ($LASTEXITCODE -ne 0) {
                Get-Content (Join-Path $dataDir "log\postgresql.log") -Tail 30 -ErrorAction SilentlyContinue
                throw "PostgreSQL did not become ready on port $port"
            }
        }
        $env:PGPASSWORD = $dbPassword
        $env:PGHOST = "127.0.0.1"
        $env:PGPORT = "$port"
        $env:PGUSER = $dbUser
        $env:PGDATABASE = $dbName
        & $python $ensureDbScript
        if ($LASTEXITCODE -ne 0) { throw "Failed to ensure database '$dbName'" }
        Write-Host "PostgreSQL 17 ready on 127.0.0.1:$port (database '$dbName', user '$dbUser')"
    }
    "stop" {
        if (Test-Path (Join-Path $dataDir "postmaster.pid")) {
            & (Join-Path $pgBin "pg_ctl.exe") -D $dataDir -m fast -w -t 30 stop | Out-Null
        }
        Write-Host "Stopped"
    }
    "status" {
        if (Test-Ready) {
            Write-Host "PostgreSQL running on 127.0.0.1:$port"
            exit 0
        }
        Write-Host "PostgreSQL not running"
        exit 1
    }
    "reset" {
        # Full cycle: stop anything running, wipe, re-init, and come back up. Without the final
        # start the command left the database down while reporting success.
        if (Test-Path (Join-Path $dataDir "PG_VERSION")) {
            if (Test-Path (Join-Path $dataDir "postmaster.pid")) {
                & (Join-Path $pgBin "pg_ctl.exe") -D $dataDir -m immediate stop -t 30 2>$null | Out-Null
                for ($i = 0; $i -lt 20 -and (Test-Path (Join-Path $dataDir "postmaster.pid")); $i++) {
                    Start-Sleep -Milliseconds 500
                }
            }
            Remove-Item -Path $dataDir -Recurse -Force
        }
        & $MyInvocation.MyCommand.Path init
        & $MyInvocation.MyCommand.Path start
    }
}

