@echo off
TITLE UniGuru Local Qwen 2.5 LLM Service (Port 8001)
cd /d "%~dp0"

set "MODEL_DIR=models\adapters\qwen2.5-7b-indic-squad-mr-remediated"
set "WEIGHTS_FILE=%MODEL_DIR%\adapter_model.safetensors"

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

:: Model selection: 1. Custom argument, 2. Local fine-tuned adapter, 3. Base Qwen
if not "%~1"=="" (
    echo [INFO] Using specified model/checkpoint: %~1
    set "TARGET_MODEL=%~1"
) else if exist "%WEIGHTS_FILE%" (
    echo [INFO] Fine-tuned model weights found at: %MODEL_DIR%
    set "TARGET_MODEL=%MODEL_DIR%"
) else (
    echo [INFO] Loading local Qwen model: Qwen/Qwen2.5-7B-Instruct (4-bit NF4)
    set "TARGET_MODEL=Qwen/Qwen2.5-7B-Instruct"
)

echo.
echo Starting local inference server on port 8001...
echo (Loading weights into GPU memory. Please wait...)
%PYTHON_CMD% inference\serve_local_llm.py --model "%TARGET_MODEL%" --port 8001
pause

