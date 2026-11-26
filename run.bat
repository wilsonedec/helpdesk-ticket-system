@echo off
rem Starts the Helpdesk Ticket System. Double-click this file.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1

rem Use "python". If this computer only has the "py" launcher, use that instead.
set "PY="
python --version >nul 2>&1 && set "PY=python"
if not defined PY py --version >nul 2>&1 && set "PY=py"
if not defined PY (
  echo Python was not found.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)

rem Install Flask the first time.
%PY% -B -c "import flask" >nul 2>&1 || (
  echo Installing Flask for the first time...
  %PY% -m pip install -r requirements.txt
)

%PY% -B -m backend.main
pause
