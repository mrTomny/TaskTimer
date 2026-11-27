@echo off
setlocal
set "TT_V4_PY=%~dp0.venv-v4\Scripts\pythonw.exe"
if not exist "%TT_V4_PY%" (
  echo TaskTimer 4.0 DEV: prepare the isolated environment first.
  exit /b 1
)
start "TaskTimer 4.0 DEV" "%TT_V4_PY%" -B "%~dp0run_tasktimer_v4.py" %*
exit /b 0
