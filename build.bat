@echo off
setlocal
cd /d "%~dp0"
echo Building TaskTimer 4.0 EXE and installer...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_windows_v4.ps1" -BuildInstaller -IsccExe "C:\Program Files\Inno Setup 7\ISCC.exe" %*
if errorlevel 1 (
 echo BUILD FAILED. See error above.
 pause
 exit /b 1
)
echo EXE: dist\v4\TaskTimer\TaskTimer.exe
echo INSTALLER: dist\v4-installer\TaskTimer_4.0_Setup.exe
pause
