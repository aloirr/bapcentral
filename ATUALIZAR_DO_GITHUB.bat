@echo off
rem T-0003: leva os .py/.bat do main para esta pasta (ver atualizar_do_github.py).
rem Uso: ATUALIZAR_DO_GITHUB.bat [--simular] [--assunto T0003] [--origem C:\bapcentral]
rem T-0018 (ADR 0002): --diario (rotina das 06h30) | --primeira-vez --confirmar | --agendar | --remover-agendamento
setlocal
set "PASTA=%~dp0"
if "%PASTA:~-1%"=="\" set "PASTA=%PASTA:~0,-1%"
set "PYTHON=%LOCALAPPDATA%\BAP_TOOLS\.venv\Scripts\python.exe"
set "PY_ARGS="
if exist "%PYTHON%" goto :rodar
set "PYTHON=%PASTA%\.venv\Scripts\python.exe"
if exist "%PYTHON%" goto :rodar
py -3.12 -V >nul 2>&1 && goto :usar_py312
py -3 -V >nul 2>&1 && goto :usar_py3
set "PYTHON=python"
goto :rodar

:usar_py312
set "PYTHON=py"
set "PY_ARGS=-3.12"
goto :rodar

:usar_py3
set "PYTHON=py"
set "PY_ARGS=-3"

:rodar
"%PYTHON%" %PY_ARGS% "%PASTA%\atualizar_do_github.py" %*
set "BAP_CODIGO=%ERRORLEVEL%"
pause
endlocal & exit /b %BAP_CODIGO%
