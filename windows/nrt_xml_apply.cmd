@echo off
rem FX30 (firmware 6.01): the clip XML (CxxxxM01.XML and the MP4's xml box) says the file's real size (3840x2560, 5760x3840, a band). 14 instructions of libmpr.so in memory. Run it AFTER an open-gate apply, in the same power-on.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; whether the power switch alone does on the FX30 is not known.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" nrt-xml %*
echo.
pause
