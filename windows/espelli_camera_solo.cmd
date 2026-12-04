@echo off
rem FX30: only "eject" from the PC, through libusb, on the mass-storage device 054C:0E0E: TEST UNIT READY, INQUIRY, START STOP UNIT with LoEj 1. The app runs it at the end of a run (Windows).
rem It writes nothing in the camera's memory, settings or card.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_espelli.py" --solo %*
echo.
pause
