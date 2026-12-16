$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot/.."
& .venv/Scripts/python.exe scripts/verify.py
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }