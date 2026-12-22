Set-Location (Join-Path $PSScriptRoot "..")
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Done. Next: .\scripts\run_mock_core.ps1  and  .\scripts\run_ai.ps1"
