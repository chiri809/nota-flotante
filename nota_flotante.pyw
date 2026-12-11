# -*- coding: utf-8 -*-
"""
Compra de Oro live — barra horizontal con resultados de un Google Sheet.

- Barra de lado a lado de la pantalla (arriba o abajo), siempre encima de otras ventanas.
- Botón "Encima: SÍ/NO" para activar o desactivar el "siempre encima".
- Botón "—" para minimizar (en modo encima se hace una pastilla pequeña; sin encima se minimiza a la barra de tareas).
- Avisa cuando hay una versión nueva y la instala con un clic (descarga, reemplaza y se reinicia sola).
- Clic derecho sobre la barra: menú con más opciones.
"""
import ast
import csv
import hashlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime

NOMBRE_APP = "Compra de Oro live"
# Hoja publicada en la web con los precios (ya viene cargada, no se pide al instalar)
URL_HOJA = "https://docs.google.com/spreadsheets/d/e/2PACX-1vSOT0xmPOvQWHSA-Ve-q8grZ6OEV2ERbUlTomyopyGzUUZlry3lGpbTsQSYt5LAI58VjY952jIaLBeD/pubhtml?gid=535281062&single=true"
APP_VERSION = "2.0.4"
# Se usa la API de GitHub (api.github.com) porque raw.githubusercontent.com está bloqueado en algunas redes
UPDATE_URL = "https://api.github.com/repos/chiri809/nota-flotante/contents/version.json"
FROZEN = getattr(sys, "frozen", False)  # True cuando corre como .exe
RUTA_PROGRAMA = os.path.abspath(sys.executable if FROZEN else sys.argv[0])
CARPETA = os.path.dirname(RUTA_PROGRAMA)
DIR_INSTALACION = os.path.join(os.environ.get("LOCALAPPDATA") or CARPETA, "CompraDeOroLive")
CONFIG_PATH = os.path.join(CARPETA, "config.json")

CONFIG_POR_DEFECTO = {
    "url": "",
    "actualizar_cada_segundos": 3600,
    "titulo": "Compra de Oro live",
    # Fila 5, columnas A hasta C
    "fila_superior": {"fila": 5, "columnas": ["A", "B", "C"]},
    # Filas 13 a 18, columnas A y D (la fila 13 es el encabezado)
    "tabla": {"fila_inicio": 13, "fila_fin": 18, "columnas": ["A", "D"]},
    "tabla_con_encabezado": True,
    "posicion_barra": "arriba",  # "arriba" o "abajo"
    "siempre_encima": True,
    "minimizada": False,
    "tamano_texto": 9,
    "color_oro": "#A67C00",  # color de los títulos ORO 10k, 14k...
    "transparencia": 0.97,
    # Si queda vacío se usa el archivo version.json del repositorio en GitHub
    "update_url": "",
    "revisar_actualizaciones_cada_horas": 6,
}


# ----------------------------- lógica (sin ventana) -----------------------------
def letra_a_indice(letra):
    """A->0, B->1, ... Z->25, AA->26"""
    n = 0
    for ch in letra.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def normalizar_url(url):
    """Acepta el enlace de 'Publicar en la web' aunque no sea el de CSV."""
    url = url.strip()
    if "/pubhtml" in url:
        url = url.replace("/pubhtml?", "/pub?").replace("/pubhtml", "/pub?")
        sep = "&" if "?" in url and not url.endswith("?") else ""
        url = url + sep + "output=csv"
    elif "/pub" in url and "output=csv" not in url:
        url = url + ("&" if "?" in url else "?") + "output=csv"
    return url


def descargar_filas(url):
    req = urllib.request.Request(normalizar_url(url), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        texto = r.read().decode("utf-8-sig", errors="replace")
    return list(csv.reader(io.StringIO(texto)))


def celda(filas, fila, col_letra):
    """fila: número de fila de la hoja (1 = primera). Devuelve texto o ''."""
    try:
        return " ".join(filas[fila - 1][letra_a_indice(col_letra)].split())
    except IndexError:
        return ""


def extraer(filas, cfg):
    fs = cfg["fila_superior"]
    superior = [celda(filas, fs["fila"], c) for c in fs["columnas"]]
    t = cfg["tabla"]
    tabla = [
        [celda(filas, f, c) for c in t["columnas"]]
        for f in range(t["fila_inicio"], t["fila_fin"] + 1)
    ]
    return superior, tabla


def con_signo(v):
    """Antepone $ si el texto es un número (3,892.80 -> $3,892.80)."""
    return "$" + v if re.fullmatch(r"-?[\d.,]+", v or "") else v


def version_tupla(v):
    partes = []
    for p in str(v).strip().lstrip("vV").split("."):
        num = "".join(ch for ch in p if ch.isdigit())
        partes.append(int(num) if num else 0)
    return tuple(partes)


def hay_version_nueva(remota, local=APP_VERSION):
    return bool(remota) and version_tupla(remota) > version_tupla(local)


def pedir(url):
    """Prepara la petición; con api.github.com pide el contenido del archivo tal cual."""
    headers = {"User-Agent": "NotaFlotante/" + APP_VERSION, "Accept": "*/*"}
    if "api.github.com" in url:
        headers["Accept"] = "application/vnd.github.raw+json"
    return urllib.request.Request(url, headers=headers)


def obtener_info_update(url):
    """Lee el JSON publicado y devuelve un dict: version, descarga, notas, archivo, sha256."""
    with urllib.request.urlopen(pedir(url), timeout=20) as r:
        data = json.loads(r.read().decode("utf-8-sig"))
    return {
        "version": str(data.get("version") or data.get("tag_name") or ""),
        "descarga": data.get("descarga") or data.get("html_url") or "",
        "notas": data.get("notas") or data.get("body") or "",
        "archivo": data.get("archivo") or "",
        "sha256": str(data.get("sha256") or "").strip().lower(),
    }


def descargar_programa(info, ruta):
    """Descarga la versión nueva, la valida y reemplaza el programa actual.
    Devuelve la versión instalada. En .exe se guarda el anterior como .viejo."""
    if FROZEN:
        with urllib.request.urlopen(pedir(info["archivo"]), timeout=180) as r:
            datos = r.read(80_000_000)
        if datos[:2] != b"MZ" or len(datos) < 2_000_000:
            raise ValueError("el archivo no es el programa")
        sha = info.get("sha256") or ""
        if sha and hashlib.sha256(datos).hexdigest() != sha:
            raise ValueError("la descarga está dañada")
        if not hay_version_nueva(info.get("version", "")):
            raise ValueError("no es una versión más nueva")
        nuevo, viejo = ruta + ".nuevo", ruta + ".viejo"
        with open(nuevo, "wb") as f:
            f.write(datos)
        try:
            os.remove(viejo)
        except OSError:
            pass
        os.replace(ruta, viejo)  # Windows permite renombrar el .exe que está corriendo
        try:
            os.replace(nuevo, ruta)
        except Exception:
            os.replace(viejo, ruta)
            raise
        return info["version"]
    # modo .pyw (desarrollo)
    with urllib.request.urlopen(pedir(info["archivo"]), timeout=30) as r:
        datos = r.read(2_000_000)
    src = datos.decode("utf-8-sig")
    ast.parse(src)  # que sea Python válido
    m = re.search(r'^APP_VERSION = "([^"]+)"', src, re.M)
    if not m or "def main(" not in src:
        raise ValueError("el archivo no es el programa")
    if not hay_version_nueva(m.group(1)):
        raise ValueError("no es una versión más nueva")
    nuevo = ruta + ".nuevo"
    with open(nuevo, "w", encoding="utf-8", newline="") as f:
        f.write(src)
    try:
        shutil.copyfile(ruta, ruta + ".bak")
    except Exception:
        pass
    os.replace(nuevo, ruta)
    return m.group(1)


def lanzar(cmd, cwd):
    """Abre otro proceso sin ventana de consola y sin heredar el entorno de PyInstaller."""
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env.pop("_MEIPASS2", None)
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen(
        cmd, cwd=cwd, env=env, creationflags=flags, close_fds=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def reiniciar_programa(ruta):
    """Abre otra copia del programa (espera a que esta se cierre)."""
    if FROZEN:
        cmd = [ruta, "--reiniciado"]
    else:
        exe = sys.executable
        if os.path.basename(exe).lower() == "python.exe":
            alt = os.path.join(os.path.dirname(exe), "pythonw.exe")
            if os.path.exists(alt):
                exe = alt
        cmd = [exe, ruta, "--reiniciado"]
    lanzar(cmd, os.path.dirname(ruta))


def es_instalado():
    return os.path.normcase(os.path.realpath(CARPETA)) == os.path.normcase(os.path.realpath(DIR_INSTALACION))


def crear_accesos(exe):
    """Accesos directos en el Escritorio y en Inicio (arranca con Windows)."""
    exe_q = exe.replace("'", "''")
    carpeta_q = os.path.dirname(exe).replace("'", "''")
    ps = (
        "$ws = New-Object -ComObject WScript.Shell;"
        "foreach ($d in @([Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('Desktop'))) {"
        " Remove-Item (Join-Path $d 'Nota Flotante.lnk') -ErrorAction SilentlyContinue;"
        " $l = $ws.CreateShortcut((Join-Path $d 'Compra de Oro live.lnk'));"
        " $l.TargetPath = '%s'; $l.WorkingDirectory = '%s'; $l.Save() }" % (exe_q, carpeta_q)
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        creationflags=0x08000000, timeout=90,  # sin ventana
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def instalar_y_abrir():
    """Primera ejecución del .exe descargado: se copia a AppData, crea accesos y abre la barra."""
    import tkinter as tk
    from tkinter import messagebox

    raiz = tk.Tk()
    raiz.withdraw()
    try:
        os.makedirs(DIR_INSTALACION, exist_ok=True)
        destino = os.path.join(DIR_INSTALACION, "CompraDeOroLive.exe")
        if os.path.exists(destino):
            try:
                viejo = destino + ".viejo"
                if os.path.exists(viejo):
                    os.remove(viejo)
                os.replace(destino, viejo)
            except OSError:
                pass
        shutil.copyfile(RUTA_PROGRAMA, destino)
        # traer la configuración de la versión anterior (.pyw) para no volver a pegar el enlace
        cfg_nuevo = os.path.join(DIR_INSTALACION, "config.json")
        cfg_viejo = os.path.join(os.environ.get("LOCALAPPDATA", ""), "NotaFlotante", "config.json")
        if not os.path.exists(cfg_nuevo) and os.path.exists(cfg_viejo):
            shutil.copyfile(cfg_viejo, cfg_nuevo)
        crear_accesos(destino)
        lanzar([destino], DIR_INSTALACION)
        messagebox.showinfo(
            NOMBRE_APP,
            "Instalado. La barra ya aparece en pantalla, hay un acceso directo en el Escritorio "
            "y se abrirá sola al encender la PC.\n\nSi ya tenías la barra abierta, ciérrala con la X "
            "y ábrela de nuevo desde el acceso directo.",
        )
    except Exception as ex:
        messagebox.showerror(NOMBRE_APP, "No se pudo instalar: %s" % ex)
    raiz.destroy()


def cargar_config():
    cfg = dict(CONFIG_POR_DEFECTO)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    if not cfg.get("url"):
        cfg["url"] = URL_HOJA
    return cfg


def guardar_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def instancia_unica(espera=0):
    """Evita abrir dos barras a la vez. Devuelve el socket (hay que mantenerlo) o None.
    Con espera > 0 reintenta ese tiempo (se usa al reiniciar tras una actualización)."""
    limite = time.time() + espera
    while True:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", 47653))
            return s
        except OSError:
            s.close()
            if time.time() >= limite:
                return None
            time.sleep(0.5)


def area_trabajo(raiz):
    """(izq, arriba, der, abajo) de la pantalla sin la barra de tareas de Windows."""
    ancho, alto = raiz.winfo_screenwidth(), raiz.winfo_screenheight()
    try:
        import ctypes
        from ctypes import wintypes

        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
        if abs((rect.right - rect.left) - ancho) <= 4 and rect.bottom - rect.top <= alto:
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    return 0, 0, ancho, alto


# ----------------------------- ventana -----------------------------
def main():
    import tkinter as tk
    from tkinter import simpledialog

    if FROZEN and not es_instalado() and "--sin-instalar" not in sys.argv:
        instalar_y_abrir()
        return

    candado = instancia_unica(15 if "--reiniciado" in sys.argv else 0)
    if candado is None:
        return  # ya hay una barra abierta
    for resto in (RUTA_PROGRAMA + ".viejo", RUTA_PROGRAMA + ".nuevo"):
        try:
            os.remove(resto)
        except OSError:
            pass

    cfg = cargar_config()
    raiz = tk.Tk()
    raiz.withdraw()
    raiz.title(NOMBRE_APP)

    def pedir_url():
        u = simpledialog.askstring(
            NOMBRE_APP,
            "Pega aquí el enlace de tu hoja publicada en la web:",
            parent=raiz,
        )
        return (u or "").strip()

    if not cfg["url"]:
        cfg["url"] = pedir_url()
        if not cfg["url"]:
            return
        guardar_config(cfg)

    BG, FG, MUTED, ACENTO, VERDE = "#FFF3A3", "#2b2b2b", "#6b6000", "#B23A00", "#1B6E2D"
    COLOR_ORO = cfg["color_oro"]
    T = int(cfg["tamano_texto"])
    F_NORMAL = ("Segoe UI", T)
    F_NEG = ("Segoe UI", T, "bold")
    F_CHICO = ("Segoe UI", max(T - 1, 6))

    try:
        raiz.attributes("-alpha", float(cfg["transparencia"]))
    except Exception:
        pass
    raiz.configure(bg=BG)

    # Los títulos antiguos de versiones anteriores se reemplazan por el nombre nuevo
    titulo_barra = cfg["titulo"] if cfg["titulo"] not in ("Compra de Oro", "Resultados", "") else NOMBRE_APP

    estado = {"datos": None, "update_link": "", "update_ver": "", "update_archivo": "", "update_info": None, "actualizando": False}

    # ---- contenedor principal (barra) ----
    contenedor = tk.Frame(raiz, bg=BG)
    der = tk.Frame(contenedor, bg=BG)
    der.pack(side="right", padx=(6, 6))  # primero la derecha: así los botones nunca quedan cortados
    izq = tk.Frame(contenedor, bg=BG)
    izq.pack(side="left", fill="y", padx=(8, 0))

    # ---- pastilla (minimizada) ----
    chip = tk.Frame(raiz, bg=BG)
    lbl_chip = tk.Label(chip, text=" Oro ▸ ", bg=BG, fg=FG, font=F_NEG, cursor="hand2", padx=6, pady=3)
    lbl_chip.pack()

    # ---- controles de la derecha ----
    def boton(texto, comando, fuente=F_CHICO, fg=FG):
        b = tk.Label(der, text=texto, bg=BG, fg=fg, font=fuente, cursor="hand2", padx=5)
        b.bind("<Button-1>", lambda e: comando())
        return b

    btn_cerrar = boton("✕", lambda: salir(), F_NORMAL)
    btn_cerrar.pack(side="right")
    btn_min = boton("—", lambda: minimizar(), F_NORMAL)
    btn_min.pack(side="right")
    btn_encima = boton("", lambda: alternar_encima())
    btn_encima.pack(side="right", padx=(6, 2))
    lbl_estado = tk.Label(der, text="Cargando...", bg=BG, fg=MUTED, font=F_CHICO)
    lbl_estado.pack(side="right", padx=(4, 6))
    lbl_update = tk.Label(der, text="", bg=BG, fg=ACENTO, font=F_NEG, cursor="hand2")
    lbl_update.bind("<Button-1>", lambda e: clic_update())

    def texto_encima():
        if cfg["siempre_encima"]:
            btn_encima.config(text="Encima: SÍ", fg=VERDE)
        else:
            btn_encima.config(text="Encima: NO", fg=MUTED)

    # ---- dibujar datos (parte izquierda) ----
    def marca(parent, texto, fuente, fg):
        return tk.Label(parent, text=texto or "-", bg=BG, fg=fg, font=fuente)

    def separador():
        tk.Frame(izq, bg=MUTED, width=1).pack(side="left", fill="y", padx=9, pady=5)

    def dibujar(superior, tabla):
        superior = list(superior)
        if len(superior) > 1:
            superior[1] = con_signo(superior[1])  # precio de la onza
        tabla = [list(f[:-1]) + [con_signo(f[-1])] if f else f for f in tabla]  # precios por quilate
        for w in izq.winfo_children():
            w.destroy()
        marca(izq, titulo_barra, F_NEG, FG).pack(side="left", pady=3)
        separador()
        # fila superior: etiqueta, valor, unidad
        for i, v in enumerate(superior):
            fuente, color = (F_NEG, FG) if i == 1 else (F_NORMAL, FG if i == 0 else MUTED)
            marca(izq, v, fuente, color).pack(side="left", padx=(0, 6), pady=3)
        separador()
        filas = list(tabla)
        if cfg.get("tabla_con_encabezado") and filas:
            encabezado = filas.pop(0)
            marca(izq, encabezado[-1], F_CHICO, MUTED).pack(side="left", padx=(0, 8), pady=3)
        for fila in filas:
            marca(izq, fila[0], F_NEG, COLOR_ORO).pack(side="left", padx=(0, 3), pady=3)
            marca(izq, fila[-1], F_NEG, FG).pack(side="left", padx=(0, 14), pady=3)
        lbl_chip.config(text=" %s ▸ " % (superior[1] if len(superior) > 1 and superior[1] else "Oro"))
        aplicar_geometria()

    # ---- ventana: modo, tamaño, posición ----
    def aplicar_geometria():
        raiz.update_idletasks()
        izqx, arriba, derx, abajo = area_trabajo(raiz)
        h = raiz.winfo_reqheight()
        if cfg["minimizada"] and cfg["siempre_encima"]:
            w = raiz.winfo_reqwidth()
            x = derx - w
        else:
            w = derx - izqx
            x = izqx
        y = arriba if cfg["posicion_barra"] == "arriba" else abajo - h
        raiz.geometry("%dx%d+%d+%d" % (w, h, x, y))

    def mostrar_segun_estado():
        if cfg["minimizada"] and cfg["siempre_encima"]:
            contenedor.pack_forget()
            chip.pack(fill="both", expand=True)
        else:
            chip.pack_forget()
            contenedor.pack(fill="both", expand=True)
        aplicar_geometria()

    def aplicar_modo_ventana():
        """Sin bordes y siempre encima, o ventana normal (con barra de tareas) si Encima = NO."""
        encima = bool(cfg["siempre_encima"])
        raiz.withdraw()
        raiz.overrideredirect(encima)
        raiz.attributes("-topmost", encima)
        texto_encima()
        mostrar_segun_estado()
        raiz.deiconify()
        if encima:
            raiz.lift()

    def alternar_encima():
        cfg["siempre_encima"] = not cfg["siempre_encima"]
        guardar_config(cfg)
        aplicar_modo_ventana()

    def minimizar():
        if cfg["siempre_encima"]:
            cfg["minimizada"] = True
            guardar_config(cfg)
            mostrar_segun_estado()
        else:
            raiz.iconify()

    def restaurar():
        cfg["minimizada"] = False
        guardar_config(cfg)
        mostrar_segun_estado()

    def mover_barra(donde):
        cfg["posicion_barra"] = donde
        guardar_config(cfg)
        aplicar_geometria()

    def salir():
        try:
            raiz.destroy()
        except Exception:
            pass

    lbl_chip.bind("<Button-1>", lambda e: restaurar())

    # ---- actualizar datos ----
    def trabajo():
        try:
            filas = descargar_filas(cfg["url"])
            datos = extraer(filas, cfg)
            raiz.after(0, lambda: ok(datos))
        except Exception as ex:
            msg = str(ex)[:50]
            raiz.after(0, lambda: error(msg))

    def ok(datos):
        estado["datos"] = datos
        dibujar(*datos)
        lbl_estado.config(text="Act. %s · v%s" % (datetime.now().strftime("%H:%M"), APP_VERSION))
        aplicar_geometria()

    def error(msg):
        if estado["datos"] is None:
            dibujar(["Sin datos", "", ""], [["", ""]] * 2)
        lbl_estado.config(text="Sin conexión · reintento en 5 min")
        raiz.after(5 * 60 * 1000, actualizar)

    def actualizar():
        lbl_estado.config(text="Actualizando...")
        threading.Thread(target=trabajo, daemon=True).start()

    def ciclo():
        actualizar()
        raiz.after(int(cfg["actualizar_cada_segundos"]) * 1000, ciclo)

    # ---- avisos de versión nueva ----
    def abrir_descarga():
        if estado["update_link"]:
            try:
                webbrowser.open(estado["update_link"])
            except Exception:
                pass

    def clic_update():
        if estado["actualizando"]:
            return
        if estado["update_archivo"]:
            estado["actualizando"] = True
            lbl_update.config(text="Descargando actualización...")
            threading.Thread(target=hilo_instalar, daemon=True).start()
        else:
            abrir_descarga()

    def hilo_instalar():
        try:
            ver = descargar_programa(estado["update_info"], RUTA_PROGRAMA)
            raiz.after(0, lambda: reiniciar(ver))
        except Exception as ex:
            msg = str(ex)[:50]
            raiz.after(0, lambda: fallo_instalar(msg))

    def reiniciar(ver):
        lbl_update.config(text="Versión %s instalada. Reiniciando..." % ver)
        try:
            reiniciar_programa(RUTA_PROGRAMA)
        except Exception as ex:
            fallo_instalar(str(ex)[:50])
            return
        salir()

    def fallo_instalar(msg):
        estado["actualizando"] = False
        estado["update_archivo"] = ""  # el siguiente clic abre la descarga en el navegador
        lbl_estado.config(text="No se pudo actualizar solo (%s)" % msg)
        lbl_update.config(text="▲ Versión %s: clic para descargar" % estado["update_ver"])

    def mostrar_update(info, manual):
        ver, archivo = info["version"], info["archivo"]
        if hay_version_nueva(ver):
            estado["update_link"], estado["update_ver"] = info["descarga"], ver
            estado["update_archivo"], estado["update_info"] = archivo, info
            accion = "actualizar" if archivo else "descargar"
            lbl_update.config(text="▲ Versión %s disponible: clic para %s" % (ver, accion))
            lbl_update.pack(side="right", padx=(4, 8), before=lbl_estado)
            aplicar_geometria()
        elif manual:
            lbl_estado.config(text="Estás al día (v%s)" % APP_VERSION)

    def hilo_update(manual):
        try:
            info = obtener_info_update(cfg.get("update_url") or UPDATE_URL)
            raiz.after(0, lambda: mostrar_update(info, manual))
        except Exception:
            if manual:
                raiz.after(0, lambda: lbl_estado.config(text="No se pudo revisar actualizaciones"))

    def revisar_update(manual=False):
        threading.Thread(target=hilo_update, args=(manual,), daemon=True).start()

    def ciclo_update():
        revisar_update()
        raiz.after(int(float(cfg["revisar_actualizaciones_cada_horas"]) * 3600 * 1000), ciclo_update)

    # ---- menú clic derecho ----
    def cambiar_url():
        u = pedir_url()
        if u:
            cfg["url"] = u
            guardar_config(cfg)
            actualizar()

    menu = tk.Menu(raiz, tearoff=0)
    menu.add_command(label="%s v%s" % (NOMBRE_APP, APP_VERSION), state="disabled")
    menu.add_separator()
    menu.add_command(label="Actualizar datos ahora", command=actualizar)
    menu.add_command(label="Buscar actualizaciones del programa", command=lambda: revisar_update(True))
    menu.add_separator()
    menu.add_command(label="Alternar Siempre encima", command=alternar_encima)
    menu.add_command(label="Mover barra arriba", command=lambda: mover_barra("arriba"))
    menu.add_command(label="Mover barra abajo", command=lambda: mover_barra("abajo"))
    menu.add_command(label="Minimizar", command=minimizar)
    menu.add_separator()
    menu.add_command(label="Cambiar enlace de la hoja", command=cambiar_url)
    menu.add_command(label="Cerrar", command=salir)
    raiz.bind_all("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    # ---- arranque ----
    try:
        raiz.attributes("-alpha", float(cfg["transparencia"]))
    except Exception:
        pass
    dibujar(["Cargando...", "", ""], [["", ""]])
    aplicar_modo_ventana()
    ciclo()
    ciclo_update()
    raiz.mainloop()
    candado.close()


if __name__ == "__main__":
    if "--probar" in sys.argv:
        # Autoprueba (la usa la compilación automática): ¿arranca Tk y funciona la lógica?
        try:
            import tkinter as _tk

            _r = _tk.Tk()
            _r.update_idletasks()
            _r.destroy()
            _ok = extraer([["x"] * 6 for _ in range(20)], CONFIG_POR_DEFECTO)
            sys.exit(0 if _ok else 3)
        except SystemExit:
            raise
        except Exception:
            sys.exit(2)
    try:
        main()
    except Exception:
        # Guarda el error en un archivo para poder ver qué pasó
        import traceback

        try:
            with open(os.path.join(CARPETA, "error.log"), "a", encoding="utf-8") as f:
                f.write("\n--- %s ---\n" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                f.write(traceback.format_exc())
        except Exception:
            pass
