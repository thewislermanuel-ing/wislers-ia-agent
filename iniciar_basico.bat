@echo off
setlocal
chcp 65001 >nul
title WISLER'S IA AGENT
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
    ".venv\Scripts\python.exe" "agente_basico.py"
) else (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 "agente_basico.py"
    ) else (
        where python >nul 2>&1
        if errorlevel 1 (
            echo [Error] No se encontro Python ni un entorno virtual .venv en esta carpeta.
            pause
            exit /b 1
        )
        python "agente_basico.py"
    )
)

if errorlevel 1 (
    echo.
    echo El agente finalizo con errores.
    pause
)

endlocal
