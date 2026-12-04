@echo off
rem FX30 (firmware 6.01): the 3.8K chroma step U19 alone, on top of the open-gate apply (L19): XAVC HS 4K 24p (23.98p) 30M 4:2:0 10 bit records 3840x2560 4:2:2 10 bit (HEVC RExt) at about 70 Mbps. Needs the apply (with the MP4 header heights) in this power-on and a saved check_readonly or dump_info that shows it.
rem WRITES into the camera's memory (not firmware, not settings). It asks for the firmware version and a typed YES. A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" chroma422-70 %*
echo.
pause
