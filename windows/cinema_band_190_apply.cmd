@echo off
rem FX30 (firmware 6.01): put the cinema band 1.90 DCI in memory: X5 sensor (window 5952x3140 from row 510, as Sony's DCI mode), X16 output 3840x2032, X19 encoder at 2032 rows, then a read-only session in Movie.
rem WRITES into the camera's memory (not firmware, not settings). The band goes INSTEAD OF the open gate: it refuses if the newest saved check shows the open gate. It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" band190 %*
echo.
pause
