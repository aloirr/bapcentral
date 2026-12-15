@echo off
REM ===========================================================================
REM  ENVIAR O SITE SEM VPN
REM  Envia apenas os arquivos atuais da pasta para a BAP Central na web,
REM  sem baixar do Protheus e sem alterar planilhas. Use sem VPN.
REM
REM  Fica na mesma pasta do bap_automation.py.
REM  O log vai para SISTEMA BAP\logs\enviar_site_sem_vpn.log
REM ===========================================================================
chcp 65001 >nul
setlocal

set "PASTA=%~dp0"
if "%PASTA:~-1%"=="\" set "PASTA=%PASTA:~0,-1%"
set "LOG=SISTEMA BAP\logs\enviar_site_sem_vpn.log"

cd /d "%PASTA%" || goto :erro_pasta
if not exist "SISTEMA BAP\logs" mkdir "SISTEMA BAP\logs"
if not exist "%PASTA%\bap_automation.py" goto :erro_arquivo

echo.
echo ====================================================
echo  ENVIAR O SITE SEM VPN
echo  Envia apenas os arquivos atuais da pasta, sem baixar nem regerar.
echo  Nao feche esta janela.
echo ====================================================
echo.

>> "%LOG%" echo.
>> "%LOG%" echo INICIO %date% %time% em %COMPUTERNAME% por %USERNAME% - so enviar web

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
"%PYTHON%" %PY_ARGS% "%PASTA%\bap_automation.py" --so-enviar-web --espelho "%LOG%"
set "CODIGO=%ERRORLEVEL%"
>> "%LOG%" echo FIM %date% %time% - codigo de saida: %CODIGO%

echo.
if "%CODIGO%"=="0" goto :fim_ok
echo Terminou com erro - codigo %CODIGO%. Veja o log:
echo %PASTA%\%LOG%
goto :fim

:fim_ok
echo Processo concluido. Confira o resultado acima ou no log:
echo %PASTA%\%LOG%

:fim
echo.
pause
endlocal & exit /b %CODIGO%

:erro_pasta
echo Pasta "%PASTA%" nao encontrada.
pause
endlocal & exit /b 1

:erro_arquivo
echo bap_automation.py nao esta em "%PASTA%".
echo Coloque este arquivo na pasta de trabalho do BAP Central.
pause
endlocal & exit /b 1
