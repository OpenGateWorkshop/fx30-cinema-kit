@echo off
rem FX30 (firmware 6.01): show the band 1.66 on the rear screen (F166D16), LAST and ALONE after cinema_band_166_apply.
rem WRITES into the camera's memory (not firmware, not settings). The band goes INSTEAD OF the open gate and of any other band: it refuses if the newest saved check shows the open gate or another band. It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" band166-screen %*
echo.
pause
