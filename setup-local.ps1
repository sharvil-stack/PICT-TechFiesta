$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Ai = Join-Path $Root 'ai-service'
$VenvPython = Join-Path $Ai '.venv\Scripts\python.exe'
$Req = Join-Path $Ai 'requirements.txt'
$Stamp = Join-Path $Ai '.requirements-installed.sha256'

if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Python launcher (py) not found. Install Python 3.12 first.' }
if (-not (Get-Command java -ErrorAction SilentlyContinue)) { throw 'Java is not on PATH. Install JDK 17+ first.' }

if (-not (Test-Path $VenvPython)) {
  Write-Host 'Creating Python 3.12 virtual environment...'
  Push-Location $Ai
  py -3.12 -m venv .venv
  Pop-Location
}

$CurrentHash = (Get-FileHash $Req -Algorithm SHA256).Hash
$PreviousHash = if (Test-Path $Stamp) { (Get-Content $Stamp -Raw).Trim() } else { '' }
if ($CurrentHash -ne $PreviousHash) {
  Write-Host 'Installing/updating AI service dependencies (one-time or requirements changed)...'
  & $VenvPython -m pip install --upgrade pip
  if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
  & $VenvPython -m pip install -r $Req
  if ($LASTEXITCODE -ne 0) { throw 'AI dependencies installation failed.' }
  Set-Content -Path $Stamp -Value $CurrentHash -NoNewline
} else {
  Write-Host 'Python dependencies already installed; skipping pip install.'
}

$EnvFile = Join-Path $Ai '.env'
if (-not (Test-Path $EnvFile)) {
  Copy-Item (Join-Path $Ai '.env.example') $EnvFile
  Write-Host 'Created ai-service\.env from .env.example.'
}

$LocalYml = Join-Path $Root 'backend\src\main\resources\application-local.yml'
if (-not (Test-Path $LocalYml)) {
  Write-Warning 'application-local.yml is missing. Create it from application-example.yml and set local DB credentials plus a random JWT secret.'
}

Write-Host ''
Write-Host 'Setup completed. Start MySQL80 and run start-local.cmd.' -ForegroundColor Green
