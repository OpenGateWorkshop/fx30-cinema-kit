@echo off
rem FX30: the app (window). It uses windows\.venv made by setup.cmd (and the Zadig driver, as the launchers do).
rem Options are passed to the app, e.g.  --testo  --a-vuoto
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "..\app\fx30_app.py" %*
if errorlevel 1 pause
