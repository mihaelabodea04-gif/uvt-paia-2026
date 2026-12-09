# Downloads the portable toolchain this project needs into .tools/ (no admin rights, nothing global).
#
#   .\setup-tools.ps1
#
# Installs:
#   .tools/node   Node.js LTS (win-x64), checksum-verified against the official SHASUMS256.txt
#   .tools/pgsql  PostgreSQL 17 server binaries (same release as the postgres:17 image)
#
# The binaries are large and .gitignored; this script is what makes a fresh clone reproducible.
param(
    [string]$NodeVersion = "22.23.5",
    [string]$PostgresVersion = "17.12.0"
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$tools = Join-Path $here ".tools"
New-Item -ItemType Directory -Path $tools -Force | Out-Null

# --------------------------------------------------------------------------- Node
$nodeDir = Join-Path $tools "node"
if (Test-Path (Join-Path $nodeDir "node.exe")) {
    Write-Host "Node already present: $(& (Join-Path $nodeDir 'node.exe') --version)"
}
else {
    Write-Host "Downloading Node.js $NodeVersion ..."
    $zipName = "node-v$NodeVersion-win-x64.zip"
    $base = "https://nodejs.org/dist/v$NodeVersion"
    $shasums = Join-Path $tools "SHASUMS256.txt"
    Invoke-WebRequest -Uri "$base/SHASUMS256.txt" -OutFile $shasums -UseBasicParsing
    Invoke-WebRequest -Uri "$base/$zipName" -OutFile (Join-Path $tools $zipName) -UseBasicParsing

    $expected = ((Get-Content $shasums | Select-String -Pattern ([regex]::Escape($zipName) + "$")).Line -split "\s+")[0]
    $actual = (Get-FileHash -Algorithm SHA256 -Path (Join-Path $tools $zipName)).Hash.ToLower()
    if ($expected -ne $actual) { throw "Node.js checksum mismatch: expected $expected, got $actual" }

    Expand-Archive -Path (Join-Path $tools $zipName) -DestinationPath $tools -Force
    Move-Item -Path (Join-Path $tools "node-v$NodeVersion-win-x64") -Destination $nodeDir -Force
    Remove-Item (Join-Path $tools $zipName) -Force
    Write-Host "Node installed: $(& (Join-Path $nodeDir 'node.exe') --version)"
}

# ----------------------------------------------------------------------- PostgreSQL
# The Maven artifact wraps a .txz; Windows' bundled bsdtar extracts it (no tar --xz in zlib).
$pgDir = Join-Path $tools "pgsql"
if (Test-Path (Join-Path $pgDir "bin\postgres.exe")) {
    Write-Host "PostgreSQL already present: $(& (Join-Path $pgDir 'bin\postgres.exe') --version)"
}
else {
    Write-Host "Downloading PostgreSQL $PostgresVersion server binaries ..."
    $jar = Join-Path $tools "pg.zip"
    $url = "https://repo1.maven.org/maven2/io/zonky/test/postgres/embedded-postgres-binaries-windows-amd64/$PostgresVersion/embedded-postgres-binaries-windows-amd64-$PostgresVersion.jar"
    Invoke-WebRequest -Uri $url -OutFile $jar -UseBasicParsing

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [System.IO.Compression.ZipFile]::OpenRead($jar)
    try {
        $entry = $archive.Entries | Where-Object { $_.FullName -like "*.txz" } | Select-Object -First 1
        if (-not $entry) { throw "No .txz found inside $jar" }
        $txz = Join-Path $tools "pg.txz"
        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $txz, $true)
    }
    finally {
        $archive.Dispose()
    }

    New-Item -ItemType Directory -Path $pgDir -Force | Out-Null
    tar -xf $txz -C $pgDir
    Remove-Item $txz, $jar -Force
    Write-Host "PostgreSQL installed: $(& (Join-Path $pgDir 'bin\postgres.exe') --version)"
}

Write-Host ""
Write-Host "Toolchain ready. Next steps:"
Write-Host "  1. cd backend ; python -m venv .venv ; .\.venv\Scripts\Activate.ps1 ; pip install -e ''.[dev]''"
Write-Host "  2. cd frontend ; & ..\.tools\node\npm.cmd install"
Write-Host "  3. .\db.ps1 init ; .\db.ps1 start ; .\dev.ps1 start"

