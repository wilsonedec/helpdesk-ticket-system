@echo off
rem Runs all the automatic tests. Double-click this file.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1

set "PY="
python --version >nul 2>&1 && set "PY=python"
if not defined PY py --version >nul 2>&1 && set "PY=py"
if not defined PY (
  echo Python was not found. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)

%PY% -B -c "import flask" >nul 2>&1 || %PY% -m pip install -r requirements.txt
%PY% -B -m unittest discover -s tests -t . -v
pause
