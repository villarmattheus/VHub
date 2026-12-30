@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PYW=%~dp0.venv\Scripts\pythonw.exe"
set "PY=%~dp0.venv\Scripts\python.exe"
set "MAIN=%~dp0main.py"

if exist "%PYW%" (
    set "RUNNER=%PYW%"
) else (
    set "RUNNER=%PY%"
)

if not exist "%RUNNER%" (
    echo [ERRO] Python do ambiente virtual nao encontrado em .venv\Scripts\
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%RUNNER%' -ArgumentList '\"%MAIN%\"' -WorkingDirectory '%~dp0' -Verb RunAs"
exit /b 0
