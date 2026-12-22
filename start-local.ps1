$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$Ai = Join-Path $Root 'ai-service'
$Frontend = Join-Path $Root 'frontend'
$VenvPython = Join-Path $Ai '.venv\Scripts\python.exe'

if (-not (Test-Path $VenvPython)) { throw 'AI virtual environment is missing. Run setup-local.cmd once first.' }
if (-not (Test-Path (Join-Path $Ai '.env'))) { throw 'ai-service\.env is missing. Run setup-local.cmd first.' }

$mysql = Get-Service -Name 'MySQL80' -ErrorAction SilentlyContinue
if ($mysql -and $mysql.Status -ne 'Running') {
  try { Start-Service -Name 'MySQL80'; Start-Sleep -Seconds 2 }
  catch { Write-Warning 'Could not start MySQL80 automatically. Start it from Windows Services, then run start-local.cmd again.'; throw }
}

$backendCommand = "Set-Location -LiteralPath '$Backend'; .\mvnw.cmd spring-boot:run"
Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit','-NoProfile','-ExecutionPolicy','Bypass','-Command',$backendCommand) -WindowStyle Normal

$aiCommand = "Set-Location -LiteralPath '$Ai'; & '$VenvPython' -m uvicorn app.main:app --host 0.0.0.0 --port 8000"
Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit','-NoProfile','-ExecutionPolicy','Bypass','-Command',$aiCommand) -WindowStyle Normal

$frontCommand = "Set-Location -LiteralPath '$Frontend'; py -3.12 -m http.server 5173 --bind 127.0.0.1"
Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoExit','-NoProfile','-ExecutionPolicy','Bypass','-Command',$frontCommand) -WindowStyle Normal

Start-Sleep -Seconds 2
Start-Process 'http://localhost:5173/'
Write-Host 'Started Spring Boot, AI service, and frontend in separate PowerShell windows.' -ForegroundColor Green
Write-Host 'Keep all three windows open. Close them to stop the services.'
