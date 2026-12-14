"""Ventana del Exportador SAP2000 → Excel: un botón por módulo, sin opciones."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

from exportador_sap.catalogo import Modulo, cargar_catalogo
from exportador_sap.conexion import Conexion, SapNoConectado, conectar
from exportador_sap.escritor import ArchivoEnUso
from exportador_sap.exportar import ExportacionError, exportar_modulos
from exportador_sap.version import EXPORTADOR_VERSION


def abrir_en_explorador(ruta: str) -> None:  # pragma: no cover - solo Windows
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(ruta)])


def ruta_icono() -> str:
    """Icono de la ventana: en el .exe va dentro del paquete; en desarrollo, junto al código."""
    base = getattr(sys, "_MEIPASS", None) or os.path.join(os.path.dirname(os.path.abspath(__file__)), "recursos")
    return os.path.join(base, "icono.ico")


class Ventana:  # pragma: no cover - interfaz
    def __init__(self, raiz: tk.Tk, modulos: list[Modulo]) -> None:
        self.raiz = raiz
        # Tkinter no es seguro entre hilos: los hilos dejan sus mensajes aquí y la ventana los recoge.
        self.cola: queue.Queue = queue.Queue()
        self.modulos = modulos
        self.conexion: Conexion | None = None
        raiz.title(f"Exportador SAP2000 → Excel (v{EXPORTADOR_VERSION})")
        try:
            raiz.iconbitmap(ruta_icono())
        except tk.TclError:  # sin icono no pasa nada: la ventana funciona igual
            pass
        raiz.geometry("440x600")
        raiz.resizable(False, False)
        self.estado_sap = tk.StringVar(value="Conectando con SAP2000…")
        ttk.Label(raiz, textvariable=self.estado_sap, wraplength=390).pack(padx=12, pady=(12, 4), anchor="w")
        self.actualizar = ttk.Button(raiz, text="Actualizar conexión", command=self.conectar)
        self.actualizar.pack(padx=12, anchor="w")
        ttk.Label(raiz, text="Módulos que vas a usar:").pack(padx=12, pady=(8, 0), anchor="w")
        marco = ttk.Frame(raiz)
        marco.pack(fill="both", expand=True, padx=12, pady=4)
        self.marcas: list[tuple[Modulo, tk.BooleanVar]] = []
        self.checks: list[ttk.Checkbutton] = []
        for m in modulos:
            v = tk.BooleanVar(value=False)
            c = ttk.Checkbutton(marco, text=m.titulo, variable=v)
            c.pack(fill="x", pady=2, anchor="w")
            self.marcas.append((m, v))
            self.checks.append(c)
        self.boton = ttk.Button(raiz, text="Generar Excel", command=self.exportar)
        self.boton.pack(fill="x", padx=12, ipady=8)
        self.linea = tk.StringVar(value="")
        ttk.Label(raiz, textvariable=self.linea, wraplength=390, justify="left").pack(
            padx=12, pady=(0, 12), anchor="w"
        )
        self.habilitar(False)
        raiz.after(100, self.conectar)
        raiz.after(100, self.vaciar_cola)

    def habilitar(self, si: bool) -> None:
        estado = ["!disabled"] if si else ["disabled"]
        self.boton.state(estado)
        for c in self.checks:
            c.state(estado)

    def conectar(self) -> None:
        """Vuelve a buscar SAP2000: refresca modelo, versión y estado. No abre ni modifica nada."""
        self.actualizar.state(["disabled"])
        self.habilitar(False)
        self.estado_sap.set("Conectando con SAP2000…")
        self.hilo(self._conectar, self._conectado)

    def _conectar(self) -> Conexion:
        import pythoncom

        pythoncom.CoInitialize()
        try:
            return conectar()
        finally:
            pythoncom.CoUninitialize()

    def _conectado(self, resultado: Conexion | Exception) -> None:
        self.actualizar.state(["!disabled"])
        if isinstance(resultado, Conexion):
            self.conexion = resultado
            self.estado_sap.set(
                f"SAP2000 {resultado.version} · {os.path.basename(resultado.ruta_modelo)} · conectado"
            )
            self.habilitar(True)
        else:
            self.conexion = None
            self.estado_sap.set(str(resultado))
            self.habilitar(False)

    def exportar(self) -> None:
        elegidos = [m for m, v in self.marcas if v.get()]
        if not elegidos:
            self.linea.set("Marca al menos un módulo.")
            return
        # Se vuelve a conectar en cada exportación: así sigue el modelo abierto en ese momento.
        self.habilitar(False)
        self.linea.set("Conectando…")
        self.hilo(lambda: self._exportar(elegidos), self._exportado)

    def _exportar(self, modulos: list[Modulo]) -> list[tuple[str, str]]:
        import pythoncom

        pythoncom.CoInitialize()
        try:
            conexion = conectar()
            return exportar_modulos(conexion, modulos, lambda m: self.cola.put((self.linea.set, m)))
        finally:
            pythoncom.CoUninitialize()

    def _exportado(self, resultado: list[tuple[str, str]] | Exception) -> None:
        self.habilitar(True)
        if isinstance(resultado, list):
            self.linea.set("\n".join(m for _r, m in resultado))
            abrir_en_explorador(resultado[-1][0])
        elif isinstance(resultado, (ExportacionError, ArchivoEnUso, SapNoConectado)):
            self.linea.set(str(resultado))
        else:
            self.linea.set(f"Error inesperado: {resultado}")

    def vaciar_cola(self) -> None:
        try:
            while True:
                funcion, argumento = self.cola.get_nowait()
                funcion(argumento)
        except queue.Empty:
            pass
        self.raiz.after(100, self.vaciar_cola)

    def hilo(self, trabajo, al_terminar) -> None:
        def correr() -> None:
            try:
                r = trabajo()
            except Exception as exc:  # se muestra en la ventana, nunca se pierde en el hilo
                r = exc
            self.cola.put((al_terminar, r))

        threading.Thread(target=correr, daemon=True).start()


def main() -> None:  # pragma: no cover - interfaz
    raiz = tk.Tk()
    Ventana(raiz, cargar_catalogo())
    raiz.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
