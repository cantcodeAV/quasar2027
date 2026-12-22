@echo off
rem Starts VeriPlace without Docker or Node.js. "run.bat --reset" reloads the demo data.
setlocal
cd /d "%~dp0apps\api"
where uv >nul 2>nul || set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul && goto run
echo Installing uv, a small tool that fetches Python and the project's packages...
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
where uv >nul 2>nul || (echo uv could not be installed. Check your internet connection and try again. & pause & exit /b 1)
:run
uv run --python 3.12 --no-default-groups --group local python -m app.scripts.run_local %*
if errorlevel 1 pause
