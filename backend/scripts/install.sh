#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -e .env ]; then
  .venv/bin/python scripts/bootstrap.py
fi
printf '%s\n' 'Inicie com: .venv/bin/python -m app'
