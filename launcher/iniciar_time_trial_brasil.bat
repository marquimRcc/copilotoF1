@echo off
setlocal
cd /d "%~dp0.."
echo =======================================================
echo Copiloto F1 - Inicializacao e Navegacao Time Trial Brasil
echo Pressione ESC a qualquer momento para cancelar
echo =======================================================
py -3 -m launcher --launch --wait 240 --navigate %*
if errorlevel 1 pause
endlocal
