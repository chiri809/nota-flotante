@echo off
chcp 65001 >nul
setlocal
title Instalador - Compra de Oro live
set "ORIGEN=%~dp0"
set "DESTINO=%LOCALAPPDATA%\NotaFlotante"

echo ============================================
echo   Compra de Oro live - Instalador
echo ============================================
echo.

REM 1) Python (solo si no esta instalado)
set "TIENE_PY=0"
where pythonw >nul 2>&1 && set "TIENE_PY=1"
where pyw >nul 2>&1 && set "TIENE_PY=1"
if "%TIENE_PY%"=="0" (
  echo Python no esta instalado. Instalandolo automaticamente...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  if errorlevel 1 (
    echo.
    echo No se pudo instalar Python automaticamente.
    echo Instalalo desde https://www.python.org/downloads/ marcando Add python.exe to PATH
    echo y luego vuelve a ejecutar este instalador.
    pause
    exit /b 1
  )
)

REM 2) Copiar archivos (si ya estaba instalada, se actualiza y se conserva tu configuracion)
if not exist "%DESTINO%" mkdir "%DESTINO%"
copy /Y "%ORIGEN%nota_flotante.pyw" "%DESTINO%\" >nul
copy /Y "%ORIGEN%DESINSTALAR.bat" "%DESTINO%\" >nul
if not exist "%DESTINO%\config.json" (
  if exist "%ORIGEN%config.json" copy "%ORIGEN%config.json" "%DESTINO%\" >nul
)

REM 3) Accesos directos: Escritorio y Inicio (para que arranque con la PC)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ws = New-Object -ComObject WScript.Shell;" ^
 "foreach ($dest in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Desktop'))) {" ^
 "  Remove-Item (Join-Path $dest 'Nota Flotante.lnk') -ErrorAction SilentlyContinue;" ^
 "  $lnk = $ws.CreateShortcut((Join-Path $dest 'Compra de Oro live.lnk'));" ^
 "  $lnk.TargetPath = '%DESTINO%\nota_flotante.pyw';" ^
 "  $lnk.WorkingDirectory = '%DESTINO%';" ^
 "  $lnk.Save() }"

echo.
echo Listo. Compra de Oro live quedo instalada en:
echo   %DESTINO%
echo Tiene acceso directo en el Escritorio y arrancara sola al encender la PC.
echo.
echo Si la nota ya estaba abierta, cierrala con la X y abrela de nuevo para usar la version nueva.
echo.
start "" "%DESTINO%\nota_flotante.pyw"
timeout /t 6 >nul
endlocal
