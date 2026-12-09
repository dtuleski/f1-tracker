# Starts F1 Tracker on Windows (run.sh does the same on macOS and Linux): creates the
# virtual environment on first run, installs what's needed, starts the app on this
# computer only and opens the browser. Arguments are passed on to the app.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host 'First run: creating virtual environment in .venv ...'
    if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv .venv } else { python -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment. Is Python 3.11 or newer installed?' }
}

$marker = Join-Path $PSScriptRoot '.venv\.runtime-installed'
if (-not (Test-Path $marker) -or (Get-Item requirements.txt).LastWriteTime -gt (Get-Item $marker).LastWriteTime) {
    Write-Host 'Installing app requirements ...'
    & $python -m pip install --quiet --upgrade pip
    & $python -m pip install --quiet -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installing the requirements failed.' }
    New-Item -ItemType File -Force $marker | Out-Null
}

$saved = $env:PYTHONPATH
$env:PYTHONPATH = if ($saved) { "src;$saved" } else { 'src' }
try { & $python -m app @args } finally { $env:PYTHONPATH = $saved }
exit $LASTEXITCODE
