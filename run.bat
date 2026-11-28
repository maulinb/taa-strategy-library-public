@echo off
REM One-click runner (Windows): double-click run.bat
REM Fails loudly: each step is checked; a failed runner never builds the dashboard.
REM Requires Python 3.11 (matches CI).
cd /d "%~dp0"
py -3.11 -c "import sys" 2>nul
if errorlevel 1 (
  echo ERROR: Python 3.11 not found. Install Python 3.11 from python.org. >&2
  pause
  exit /b 1
)
if not exist .venv (
  echo Creating virtual environment...
  py -3.11 -m venv .venv
  if errorlevel 1 exit /b 1
)
call .venv\Scripts\activate.bat
echo Installing requirements...
pip install -q -r requirements.txt
if errorlevel 1 exit /b 1
echo Running full strategy library (this takes a while - hours for 1,500+ modes)...
python run_all_strategies.py
if errorlevel 1 (
  echo FAILED: run_all_strategies.py exited with an error. Dashboard not built. >&2
  pause
  exit /b 1
)
echo Building dashboard...
python generate_dashboard.py
if errorlevel 1 exit /b 1
echo Done. See data\final_summary_report.csv and taa_library_dashboard.html
pause
