@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Error: Python 3.10 - 3.12 is required. Install from https://www.python.org/
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creating virtual environment (.venv)...
  python -m venv .venv
)

".venv\Scripts\python.exe" -c "import streamlit" >nul 2>nul
if errorlevel 1 (
  echo [2/3] Installing dependencies from requirements.txt...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

if not exist "data\netragraph.db" (
  echo [3/3] Generating synthetic dataset and SQLite DB...
  ".venv\Scripts\python.exe" data\generate_data.py
)

echo Launching NetraGraph on http://localhost:8501 ...
".venv\Scripts\python.exe" -m streamlit run app.py
endlocal
