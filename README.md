# Compra de Oro live

Barra para Windows que muestra, en tiempo real, resultados de una hoja de Google Sheets
(publicada en la web) y se queda encima de las demás ventanas.

## Instalar
1. Descarga el instalador: [NotaFlotante-Instalador.zip](https://raw.githubusercontent.com/chiri809/nota-flotante/main/descargas/NotaFlotante-Instalador.zip)
2. Descomprime y haz doble clic en `INSTALAR.bat` (instala Python si hace falta).
3. La primera vez pide el enlace de la hoja publicada en la web. Se pega una sola vez.

## Funciones
- Barra horizontal arriba o abajo de la pantalla.
- Botón **Encima: SÍ/NO** para activar o quitar el "siempre encima".
- Botón **—** para minimizar. Clic derecho para más opciones.
- Avisa en la propia barra cuando hay una versión nueva y la instala con un clic (se descarga, reemplaza y reinicia sola).

## Actualizaciones
El programa lee `version.json` de este repositorio. Para publicar una versión nueva:
subir el zip a `descargas/`, actualizar `nota_flotante.pyw` y cambiar el número en `version.json`.

Configuración local (por PC): `%LOCALAPPDATA%\NotaFlotante\config.json`.
