@echo off
rem FX30 (firmware 6.01): 5.7K bitrate step: on top of the 5.7K state (open_gate_apply_57 first, same power-on), XAVC HS 4K 24p (23.98p) 50M 4:2:2 10 bit records at about 150 Mbps (the bit-rate block of Sony's 150 Mbps entry; level 6.0 high tier). Add --420 for 50M 4:2:0 10 bit. One USB session: the 5.7K read-only check first, nothing is written unless K19 is applied.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" bitrate57-150 %*
echo.
pause
