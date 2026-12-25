@echo off
setlocal
cd /d "%~dp0"
tasklist /FI "IMAGENAME eq XStudio.exe" /NH 2>nul | find /i "XStudio.exe" >nul && (
    echo XStudio is still open. Close it, then press a key.
    pause >nul
)
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
    echo Python was not found. Install Python 3.11 or newer from python.org
    goto fail
)
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt -r requirements-dev.txt || goto fail
".venv\Scripts\python.exe" -m PyInstaller --noconfirm packaging\xstudio.spec || goto fail
start "" /wait "dist\XStudio\XStudio.exe" --self-test
if errorlevel 1 goto fail
echo.
echo Done: %~dp0dist\XStudio\XStudio.exe
start "" "dist\XStudio\XStudio.exe"
pause
exit /b 0
:fail
echo The build failed.
pause
exit /b 1
