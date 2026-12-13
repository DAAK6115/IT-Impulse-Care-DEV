#!/usr/bin/env bash
# Installation (Linux / macOS / Git Bash) — à lancer depuis le dossier backend : bash scripts/setup.sh
set -e
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
[ -f .env ] || { cp .env.example .env; echo ".env créé depuis .env.example"; }
python manage.py migrate
python manage.py seed
echo
echo "Installation terminée. Lancer le serveur : bash scripts/run.sh"
