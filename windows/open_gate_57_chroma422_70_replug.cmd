@echo off
rem FX30 (firmware 6.01): 5.7K chroma step T19, the TWO-SESSION way (--replug): on top of the 5.7K state (open_gate_apply_57_replug first, same power-on), XAVC HS 4K 24p (23.98p) 30M 4:2:0 10 bit records 4:2:2 10 bit (HEVC RExt) at about 70 Mbps. Session 1: the 5.7K read-only check (check57) alone; then unplug and replug; session 2: the step, only if that check is still the newest saved one and says READY with K19 applied.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" chroma57-422-70 --replug %*
echo.
pause
