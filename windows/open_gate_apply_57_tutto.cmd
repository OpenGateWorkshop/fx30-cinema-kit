@echo off
rem FX30 (firmware 6.01): the 5.7K (check57, K5, K16, K19, S16) and its two steps on top, R19 (50M 4:2:2 at about 150 Mbps) and T19 (30M 4:2:0 -> 4:2:2 at about 70 Mbps), in ONE USB session, then a read-only session (dump57) in Movie. Extra options are passed on, e.g. --dry-run --selftest --420.
rem WRITES into the camera's memory (not firmware, not settings). It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" apply --57 --con-150 --con-422-70 --movie-check %*
echo.
pause
