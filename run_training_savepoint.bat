@echo off
TITLE UniGuru Qwen2.5-7B Continued Fine-Tuning Launcher

echo ==============================================================================
echo   UniGuru Qwen2.5-7B Multi-Domain Continued Fine-Tuning Launcher
echo   Features: Automatic Checkpoints every 50 steps + Graceful Ctrl+C Save Point
echo ==============================================================================
echo.

cd /d "%~dp0"

if exist "venv\Scripts\python.exe" (
    set "PYTHON_EXE=venv\Scripts\python.exe"
) else (
    set "PYTHON_EXE=python"
)

set "OUTPUT_DIR=checkpoints\qwen25_multidomain_v002\stage1"
set "RESUME_ARG="

if exist "%OUTPUT_DIR%" (
    for /d %%D in ("%OUTPUT_DIR%\checkpoint-*") do (
        set "RESUME_ARG=--resume"
    )
)

if defined RESUME_ARG (
    echo [INFO] Existing save points detected in %OUTPUT_DIR%
    echo [INFO] Training will automatically RESUME from the latest save point.
) else (
    echo [INFO] Starting fresh fine-tuning session.
)
echo.
echo ==============================================================================
echo   TRAINING CONTROLS:
echo   - Automatic save points are generated every 50 steps.
echo   - Press [Ctrl + C] AT ANY TIME to pause training.
echo     The trainer will immediately save your progress into a save point.
echo   - Run this batch file again to pick up exactly where you left off.
echo ==============================================================================
echo.

%PYTHON_EXE% training\llm_trainer.py ^
    --config config\llm_training_multidomain.yaml ^
    --batch-size 1 ^
    --gradient-accumulation-steps 16 ^
    --max-seq-length 1024 ^
    --save-steps 50 ^
    %RESUME_ARG%

echo.
echo [DONE] Training script exited.
pause
