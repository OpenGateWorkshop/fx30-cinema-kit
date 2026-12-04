@echo off
rem FX30 (firmware 6.01): T2, 1:1, a 2560x2560 file on the 3.8K. L5 (the open gate's sensor side), SQ16 (output 2560x2560), SQ19 (encoder and MP4 headers at 2560x2560), S16 (screen) and J5 (horizontal ratio 3/2), then a read-only session in Movie.
rem WRITES into the camera's memory (not firmware, not settings). NTSC, XAVC HS 4K 23.98p, cold booted, in a still mode. It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" square2560 %*
echo.
pause
