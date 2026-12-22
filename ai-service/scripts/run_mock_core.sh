#!/usr/bin/env bash
cd "$(dirname "$0")/.." && . .venv/bin/activate && exec uvicorn mock_core.app:app --host 0.0.0.0 --port 8080
