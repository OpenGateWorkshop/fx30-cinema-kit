@echo off
rem FX30 (firmware 6.01): the 5.7K one step per USB session, with an unplug and replug between steps (--replug), and the closing read-only session in Movie (--movie-check). The same guards as open_gate_apply_57.cmd.
rem WRITES into the camera's memory (not firmware, not settings). It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" apply --57 --replug --movie-check %*
echo.
pause
