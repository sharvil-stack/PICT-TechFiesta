Set-Location (Join-Path $PSScriptRoot "..")
.\.venv\Scripts\Activate.ps1
ruff check .; pytest -q; python evals/run_evals.py
