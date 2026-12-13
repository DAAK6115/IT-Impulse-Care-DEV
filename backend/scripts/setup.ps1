# Installation (Windows PowerShell) — à lancer depuis le dossier backend :
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv")) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\pip.exe install -r requirements.txt
if (-not (Test-Path ".env")) { Copy-Item .env.example .env; Write-Host ".env créé depuis .env.example" }
& .\.venv\Scripts\python.exe manage.py migrate
& .\.venv\Scripts\python.exe manage.py seed
Write-Host ""
Write-Host "Installation terminée. Lancer le serveur : powershell -File scripts\run.ps1"
