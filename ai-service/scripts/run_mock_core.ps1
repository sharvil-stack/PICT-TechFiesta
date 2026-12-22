Set-Location (Join-Path $PSScriptRoot "..")
.\.venv\Scripts\Activate.ps1
uvicorn mock_core.app:app --host 0.0.0.0 --port 8080
