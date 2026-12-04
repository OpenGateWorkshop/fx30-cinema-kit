@echo off
rem FX30 (firmware 6.01): put the cinema band 2.35 in memory: F235S5 sensor (window 5952x2532 from row 814), F235U16 output 3840x1632, F235E19 encoder at 1632 rows, then a read-only session in Movie.
rem WRITES into the camera's memory (not firmware, not settings). The band goes INSTEAD OF the open gate and of any other band: it refuses if the newest saved check shows the open gate or another band. It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" band235 %*
echo.
pause
