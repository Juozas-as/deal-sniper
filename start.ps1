$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    Write-Host 'Kuriama Python aplinka. Rekomenduojamas Python 3.13.'
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Nepavyko sukurti Python aplinkos.' }
    & '.\.venv\Scripts\python.exe' -m pip install -r requirements.lock .
    if ($LASTEXITCODE -ne 0) { throw 'Nepavyko įdiegti priklausomybių.' }
}
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
Write-Host 'Dashboard: http://127.0.0.1:8787'
Write-Host 'Programa veiks, kol šis langas atidarytas. Debesijos paleidimui skaitykite README.'
& '.\.venv\Scripts\python.exe' -m sniper.cli serve

