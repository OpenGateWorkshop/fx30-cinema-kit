@echo off
rem FX30 (firmware 6.01): the 5.7K (check57, K5, K16, K19, S16), R19 and T19 in ONE USB session, without the closing read (the script says what to look at on the screen). This is what the app runs. Extra options are passed on, e.g. --dry-run --selftest --420.
rem WRITES into the camera's memory (not firmware, not settings). It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" apply --57 --con-150 --con-422-70 %*
echo.
pause
