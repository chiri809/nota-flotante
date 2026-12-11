# Compra de Oro live

Barra para Windows que muestra, en tiempo real, resultados de una hoja de Google Sheets
(publicada en la web) y se queda encima de las demás ventanas.

## Instalar
1. Descarga **CompraDeOroLive.exe**: https://github.com/chiri809/nota-flotante/releases/latest/download/CompraDeOroLive.exe
2. Ábrelo con doble clic. Se instala solo (acceso directo en el Escritorio y arranque con Windows).
3. La primera vez pide el enlace de la hoja publicada en la web. Se pega una sola vez.

Si Windows muestra "Windows protegió su PC": **Más información → Ejecutar de todas formas**
(el programa no está firmado digitalmente).

## Funciones
- Barra horizontal arriba o abajo de la pantalla.
- Botón **Encima: SÍ/NO** para activar o quitar el "siempre encima".
- Botón **—** para minimizar. Clic derecho para más opciones.
- Avisa en la propia barra cuando hay una versión nueva y la instala con un clic.

## Publicar una versión nueva
1. Cambiar `APP_VERSION` en `nota_flotante.pyw` y subir los cambios.
2. Crear una etiqueta `vX.Y.Z`: GitHub compila el `.exe` y lo publica en Releases.
3. Poner la versión nueva y el SHA256 en `version.json`.

Configuración local (por PC): `%LOCALAPPDATA%\CompraDeOroLive\config.json`.
