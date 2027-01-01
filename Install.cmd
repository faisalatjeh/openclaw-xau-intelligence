@echo off
setlocal
set PYTHONUTF8=1
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  python suite\setup_suite.py
) else (
  py -3 suite\setup_suite.py
)
if errorlevel 1 (
  echo Installation failed. Review output above.
  pause
  exit /b 1
)
call "%USERPROFILE%\.openclaw-intelligence\Start.cmd"
