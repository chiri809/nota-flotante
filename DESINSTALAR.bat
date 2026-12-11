@echo off
chcp 65001 >nul
title Desinstalar - Nota Flotante
echo Se quitaran los accesos directos y la carpeta de Nota Flotante.
echo Si la nota esta abierta, cierrala antes con la X.
echo.
pause
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "foreach ($d in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Desktop'))) {" ^
 "  Remove-Item (Join-Path $d 'Nota Flotante.lnk') -ErrorAction SilentlyContinue }"
cd /d "%TEMP%"
rd /s /q "%LOCALAPPDATA%\NotaFlotante"
echo.
echo Listo, Nota Flotante fue desinstalada.
timeout /t 5 >nul
