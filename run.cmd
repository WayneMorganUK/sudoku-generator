@echo off
setlocal
rem Launcher for the Sudoku generator. Makes sure a virtual environment is in use, then runs pipeline.py.
rem Usage:  run.cmd                       (prompts for how many puzzles)
rem         run.cmd --count 100           (skip the prompt)
rem         run.cmd --count 100 --out my_puzzles.json

cd /d "%~dp0"
set "PY="

rem 1. Already inside an activated venv?
if defined VIRTUAL_ENV (
    echo [venv] Already active: %VIRTUAL_ENV%
    set "PY=python"
    goto run
)

rem 2. Project venv exists and works? (activation not needed - its python.exe is used directly)
if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        echo [venv] Using project venv: %~dp0venv
        set "PY=venv\Scripts\python.exe"
        goto run
    )
    echo [venv] Existing venv is broken - recreating it...
    set "CLEAR=--clear"
) else (
    echo [venv] No venv found - creating one...
    set "CLEAR="
)

rem 3. Create (or rebuild) the venv
python -m venv %CLEAR% venv
if errorlevel 1 (
    echo [venv] Could not create the virtual environment. Is Python installed and on PATH?
    exit /b 1
)
set "PY=venv\Scripts\python.exe"
if exist requirements.txt "%PY%" -m pip install -r requirements.txt

:run
"%PY%" pipeline.py %*
exit /b %errorlevel%
