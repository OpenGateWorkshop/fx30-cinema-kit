@echo off
rem FX30 (firmware 6.01): put the cinema band 2.39 on the 5.7K in memory: Z239S5 sensor (window 5952x2532 from row 814), Z239U16 output 5760x2432, Z239E19 encoder at 2432 rows.
rem WRITES into the camera's memory (not firmware, not settings). It goes ON TOP OF the 5.7K state (open_gate_apply_57 first, same power-on; R19/Q19/T19 before it, if wanted), in ONE USB session that starts with the 5.7K read-only check (check57). A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\fx30_apply.py" band57-239 %*
echo.
pause
