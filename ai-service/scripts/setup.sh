#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
PY=$(command -v python3.12 || command -v python3.13 || command -v python3)
"$PY" -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12+ needed (numpy 2.5 pin)"'
"$PY" -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
echo "Done. Next: ./scripts/run_mock_core.sh  and  ./scripts/run_ai.sh"
