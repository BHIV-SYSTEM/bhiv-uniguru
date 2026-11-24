# UniGuru Full-Stack Launcher (Model Server + FastAPI Backend + React Frontend)
$ErrorActionPreference = "Continue"
$RootDir = $PSScriptRoot

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Starting UniGuru Full Stack (LLM + Backend + Frontend)  " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 0. Check and install frontend dependencies if missing
$NodeModules = Join-Path $RootDir "frontend\node_modules"
if (-not (Test-Path $NodeModules)) {
    Write-Host "[PRE-CHECK] frontend\node_modules missing. Installing npm packages..." -ForegroundColor Yellow
    Push-Location (Join-Path $RootDir "frontend")
    npm install
    Pop-Location
}

# 1. Start Local LLM Microservice (Port 8001)
Write-Host "[1/3] Starting Local Qwen LLM Microservice on port 8001..." -ForegroundColor Green
Start-Process -FilePath "cmd.exe" -ArgumentList "/k run_llm_service.bat" -WorkingDirectory $RootDir

Write-Host "Waiting for Qwen LLM model to load into GPU VRAM (Port 8001)..." -ForegroundColor Yellow
$maxAttempts = 45
$attempt = 0
$llmReady = $false
while ($attempt -lt $maxAttempts) {
    Start-Sleep -Seconds 2
    $attempt++
    try {
        $res = Invoke-RestMethod -Uri "http://127.0.0.1:8001/health" -TimeoutSec 2 -ErrorAction Stop
        if ($res.status -eq "ok" -and $res.model_loaded -eq $true) {
            $llmReady = $true
            break
        }
    } catch {}
    Write-Host -NoNewline "."
}
Write-Host ""

if ($llmReady) {
    Write-Host "[SUCCESS] Qwen LLM is loaded in GPU VRAM and ready on port 8001!" -ForegroundColor Green
} else {
    Write-Host "[NOTE] Proceeding with backend startup while LLM finishes loading..." -ForegroundColor Yellow
}

# 2. Start FastAPI Backend (Port 8000)
Write-Host "[2/3] Starting FastAPI Backend on port 8000..." -ForegroundColor Green
Start-Process -FilePath "cmd.exe" -ArgumentList "/k run_backend.bat" -WorkingDirectory $RootDir

Start-Sleep -Seconds 2

# 3. Start React Frontend (Port 5173)
Write-Host "[3/3] Starting React Frontend on port 5173..." -ForegroundColor Green
Start-Process -FilePath "cmd.exe" -ArgumentList "/k run_frontend.bat" -WorkingDirectory $RootDir

Start-Sleep -Seconds 2

Write-Host ""
Write-Host "All 3 services have been launched in separate terminal windows!" -ForegroundColor Cyan
Write-Host "Opening http://localhost:5173 in browser..." -ForegroundColor Yellow
Start-Process "http://localhost:5173"
