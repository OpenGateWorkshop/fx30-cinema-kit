@echo off
rem FX30 (firmware 6.01): the 3.8K open gate (L5, L16, L19, S16) and U19 (XAVC HS 4K 23.98p 30M 4:2:0 records 3840x2560 4:2:2 10 bit at about 70 Mbps), after the read-only check, all in ONE USB session. No closing read: at the end set Movie, unplug, look at the screen, record.
rem WRITES into the camera's memory (not firmware, not settings). It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" apply --con-u19 %*
echo.
pause
