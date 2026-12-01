@echo off
setlocal
cd /d "%~dp0.."
echo =======================================================
echo Copiloto F1 - Simulacao Dry-Run Time Trial Brasil
echo Nenhuma tecla real sera enviada ao jogo
echo =======================================================
py -3 -m launcher --navigate --dry-run --start-delay 2 %*
pause
endlocal
