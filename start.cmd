@echo off
setlocal
cd /d "%~dp0"
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if errorlevel 1 (
  echo Python 3.11 or newer is required. Check python --version and PATH.
  goto failed
)
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import streamlit,pytest; assert streamlit.__version__=='1.55.0' and pytest.__version__=='9.0.2'" >nul 2>&1
if errorlevel 1 (
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
echo EXPIM - Ctrl+C to stop
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.serverAddress 127.0.0.1
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not start EXPIM. See README.md and the error above.
pause
exit /b 1
