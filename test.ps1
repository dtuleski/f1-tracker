# Runs every test (example-based and property-based) on Windows; test.sh does the same
# on macOS and Linux. Property-based tests use the Hypothesis "ci" profile: fixed seed,
# failures print the shrunk example and a @reproduce_failure line to replay it.
# Arguments are passed on to pytest.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    Write-Host 'Creating virtual environment in .venv ...'
    if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv .venv } else { python -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment. Is Python 3.11 or newer installed?' }
}

$marker = Join-Path $PSScriptRoot '.venv\.dev-installed'
$newest = @('requirements.txt', 'requirements-dev.txt' | ForEach-Object { (Get-Item $_).LastWriteTime } | Sort-Object)[-1]
if (-not (Test-Path $marker) -or $newest -gt (Get-Item $marker).LastWriteTime) {
    & $python -m pip install --quiet --upgrade pip
    & $python -m pip install --quiet -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installing the test requirements failed.' }
    New-Item -ItemType File -Force $marker | Out-Null
}

$saved = $env:HYPOTHESIS_PROFILE
if (-not $saved) { $env:HYPOTHESIS_PROFILE = 'ci' }
try { & $python -m pytest @args } finally { $env:HYPOTHESIS_PROFILE = $saved }
exit $LASTEXITCODE
