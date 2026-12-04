@echo off
rem FX30 (firmware 6.01): put back the 5.7K chroma step T20 (30M 4:2:0 at 33 Mbps again; works with the 5.7K state applied or already put back). Add --replug for the two-session way. open_gate_putback_57 (putback --57) also runs it, before K20.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" chroma57-422-70-putback %*
echo.
pause
