# Starts the OreConnect API (this tested build) against the system-test database on port 8000.
# Used for manual system testing (ST-01, ST-13, ST-14, IT-09, IT-10). Needs backend/.env for the password and secret key.
$backend = Join-Path $PSScriptRoot "..\backend"
$line = (Get-Content (Join-Path $backend ".env") | Select-String '^DATABASE_URL=').ToString()
$env:DATABASE_URL = ($line -replace '^DATABASE_URL=', '') -replace '/oreconnect$', '/oreconnect_systest'
$venvPython = "E:\STT ass\backend\.venv\Scripts\python.exe"
Set-Location $backend
& $venvPython -m app.seed
& $venvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
