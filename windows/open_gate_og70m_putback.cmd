@echo off
rem FX30 (firmware 6.01): put back the open-gate chroma step U20 (30M 4:2:0 at 33 Mbps again; works with the open gate applied or already put back). open_gate_putback also runs it, before L20.
rem WRITES into the camera's memory (not firmware, not settings). Needs a saved check_readonly or dump_info that shows the 6.01 software. It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" chroma422-70-putback %*
echo.
pause
