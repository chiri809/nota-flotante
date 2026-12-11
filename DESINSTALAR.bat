@echo off
chcp 65001 >nul
title Desinstalar - Compra de Oro live
echo Se quitaran los accesos directos y la carpeta de Compra de Oro live.
echo Si la nota esta abierta, cierrala antes con la X.
echo.
pause
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "foreach ($d in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Desktop'))) {" ^
 "  Remove-Item (Join-Path $d 'Nota Flotante.lnk') -ErrorAction SilentlyContinue;" ^
 "  Remove-Item (Join-Path $d 'Compra de Oro live.lnk') -ErrorAction SilentlyContinue }"
cd /d "%TEMP%"
rd /s /q "%LOCALAPPDATA%\NotaFlotante"
echo.
echo Listo, Compra de Oro live fue desinstalada.
timeout /t 5 >nul
