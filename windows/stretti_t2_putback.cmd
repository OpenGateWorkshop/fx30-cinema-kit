@echo off
rem FX30 (firmware 6.01): put back T2: J6, S17, SQ20, SQ17, L6, everything back to stock.
rem WRITES into the camera's memory. A cold boot (battery out for 10 seconds) also returns the camera to stock, and is simpler.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" square2560-putback %*
echo.
pause
