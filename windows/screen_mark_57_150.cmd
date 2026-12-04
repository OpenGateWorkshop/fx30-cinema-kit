@echo off
rem FX30 (firmware 6.01): screen mode marker for the 5.7K + 150 Mbit/s mode (G16): the 3:2 view at the BOTTOM of the rear screen, one black band above it, on top of the screen step S16.
rem WRITES into the camera's memory (not firmware, not settings). Needs S16 in memory, no other marker, and a still mode. It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" mark-bottom %*
echo.
pause
