@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv 2>nul || py -3 -m venv .venv 2>nul || python -m venv .venv
  if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
if not exist ".venv\.enose-ready-v9" (
  "%PY%" -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto fail
  type nul > ".venv\.enose-ready-v9"
)
"%PY%" check_setup.py
if errorlevel 1 (
  del ".venv\.enose-ready-v9" 2>nul
  goto fail
)
"%PY%" -m streamlit run bench.py --server.address 127.0.0.1
pause
exit /b 0
:fail
echo Setup failed. Install Python 3.11 or 3.12, check Internet access, then retry.
pause
exit /b 1
