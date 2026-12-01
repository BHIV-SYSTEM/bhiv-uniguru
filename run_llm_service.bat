@echo off
TITLE UniGuru Local Qwen 2.5 LLM Service (Port 8001)
cd /d "%~dp0"

set "LATEST_ADAPTER_DIR=models\adapters\qwen25_multidomain_v002"
set "LATEST_WEIGHTS=%LATEST_ADAPTER_DIR%\adapter_model.safetensors"
set "LEGACY_ADAPTER_DIR=models\adapters\qwen2.5-7b-indic-squad-mr-remediated"
set "LEGACY_WEIGHTS=%LEGACY_ADAPTER_DIR%\adapter_model.safetensors"
set "STAGE1_CKPT_ROOT=checkpoints\qwen25_multidomain_v002\stage1"
set "TARGET_MODEL="

echo ==========================================================
echo Starting UniGuru Local Qwen 2.5 LLM Server (Port 8001)
echo Hardware: NVIDIA GeForce RTX 3080 (10GB VRAM) / 4-bit NF4
echo ==========================================================

:: Select Python interpreter
if exist "venv\Scripts\python.exe" (
    set "PYTHON_CMD=venv\Scripts\python.exe"
) else (
    set "PYTHON_CMD=python"
)

:: Model selection:
:: 1. Custom argument
:: 2. Final multi-domain adapter (models\adapters\qwen25_multidomain_v002)
:: 3. Latest Stage 1 checkpoint (checkpoints\qwen25_multidomain_v002\stage1\checkpoint-*)
:: 4. Legacy Marathi Indic-SQuAD adapter
:: 5. Base Qwen/Qwen2.5-7B-Instruct
if not "%~1"=="" (
    echo [INFO] Using specified model/checkpoint: %~1
    set "TARGET_MODEL=%~1"
    goto :launch
)

if exist "%LATEST_WEIGHTS%" (
    echo [INFO] Latest fine-tuned adapter found at: %LATEST_ADAPTER_DIR%
    set "TARGET_MODEL=%LATEST_ADAPTER_DIR%"
    goto :launch
)

if exist "%STAGE1_CKPT_ROOT%" (
    for /f "delims=" %%D in ('dir /b /ad /o-d "%STAGE1_CKPT_ROOT%\checkpoint-*" 2^>nul') do (
        if exist "%STAGE1_CKPT_ROOT%\%%D\adapter_model.safetensors" (
            echo [INFO] Latest Stage 1 checkpoint found at: %STAGE1_CKPT_ROOT%\%%D
            set "TARGET_MODEL=%STAGE1_CKPT_ROOT%\%%D"
            goto :launch
        )
    )
)

if exist "%LEGACY_WEIGHTS%" (
    echo [INFO] Fallback fine-tuned adapter found at: %LEGACY_ADAPTER_DIR%
    set "TARGET_MODEL=%LEGACY_ADAPTER_DIR%"
    goto :launch
)

echo [INFO] Loading base Qwen model: Qwen/Qwen2.5-7B-Instruct (4-bit NF4)
set "TARGET_MODEL=Qwen/Qwen2.5-7B-Instruct"

:launch
echo.
echo Starting local inference server on port 8001...
echo (Loading weights into GPU memory. Please wait...)
%PYTHON_CMD% inference\serve_local_llm.py --model "%TARGET_MODEL%" --port 8001
pause
