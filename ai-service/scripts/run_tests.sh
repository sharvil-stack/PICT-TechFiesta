#!/usr/bin/env bash
cd "$(dirname "$0")/.." && . .venv/bin/activate && ruff check . && pytest -q && python evals/run_evals.py
