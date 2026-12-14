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
from exportador_sap.exportar import (
    ExportacionError,
    OpcionesCasos,
    exportar_modulos,
    listar_casos,
    seleccion_inicial,
)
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
        self.linea.set("Leyendo casos y combinaciones…")
        self.hilo(self._leer_opciones, lambda r: self._mostrar_eleccion(elegidos, r))

    def _leer_opciones(self) -> OpcionesCasos:
        import pythoncom

        pythoncom.CoInitialize()
        try:
            return listar_casos(conectar().model)
        finally:
            pythoncom.CoUninitialize()

    def _mostrar_eleccion(self, elegidos: list[Modulo], resultado: OpcionesCasos | Exception) -> None:
        if not isinstance(resultado, OpcionesCasos):
            self._exportado(resultado)
            return
        ElegirCasos(
            self.raiz,
            resultado,
            al_aceptar=lambda casos, combos: self._lanzar(elegidos, casos, combos),
            al_cancelar=lambda: (self.habilitar(True), self.linea.set("Exportación cancelada.")),
        )

    def _lanzar(self, modulos: list[Modulo], casos: list[str], combinaciones: list[str]) -> None:
        self.habilitar(False)
        self.linea.set("Conectando…")
        self.hilo(lambda: self._exportar(modulos, casos, combinaciones), self._exportado)

    def _exportar(
        self, modulos: list[Modulo], casos: list[str], combinaciones: list[str]
    ) -> list[tuple[str, str]]:
        import pythoncom

        pythoncom.CoInitialize()
        try:
            conexion = conectar()
            return exportar_modulos(
                conexion,
                modulos,
                lambda m: self.cola.put((self.linea.set, m)),
                casos=casos,
                combinaciones=combinaciones,
            )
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


class ListaCasillas(ttk.LabelFrame):  # pragma: no cover - interfaz
    """Lista con casillas, desplazable, y botones «Todas» / «Ninguna»."""

    def __init__(self, padre: tk.Misc, titulo: str, nombres: list[str], marcados: set[str], etiqueta=None) -> None:
        super().__init__(padre, text=titulo)
        cabecera = ttk.Frame(self)
        cabecera.pack(fill="x", padx=6, pady=(4, 2))
        ttk.Button(cabecera, text="Todas", command=lambda: self._marcar(True)).pack(side="left")
        ttk.Button(cabecera, text="Ninguna", command=lambda: self._marcar(False)).pack(side="left", padx=4)
        lienzo = tk.Canvas(self, height=120, highlightthickness=0)
        barra = ttk.Scrollbar(self, orient="vertical", command=lienzo.yview)
        interior = ttk.Frame(lienzo)
        interior.bind("<Configure>", lambda _e: lienzo.configure(scrollregion=lienzo.bbox("all")))
        lienzo.create_window((0, 0), window=interior, anchor="nw")
        lienzo.configure(yscrollcommand=barra.set)
        lienzo.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=(0, 6))
        barra.pack(side="right", fill="y", pady=(0, 6))
        self.marcas: list[tuple[str, tk.BooleanVar]] = []
        for nombre in nombres:
            v = tk.BooleanVar(value=nombre in marcados)
            texto = etiqueta(nombre) if etiqueta else nombre
            ttk.Checkbutton(interior, text=texto, variable=v).pack(anchor="w")
            self.marcas.append((nombre, v))

    def _marcar(self, si: bool) -> None:
        for _n, v in self.marcas:
            v.set(si)

    def elegidos(self) -> list[str]:
        return [n for n, v in self.marcas if v.get()]


class ElegirCasos(tk.Toplevel):  # pragma: no cover - interfaz
    """Ventana previa a exportar: qué casos y combinaciones llevan todos los Excel."""

    def __init__(self, padre: tk.Misc, opciones: OpcionesCasos, al_aceptar, al_cancelar) -> None:
        super().__init__(padre)
        self.title("Casos y combinaciones")
        self.minsize(460, 520)
        self.transient(padre)
        self.al_aceptar = al_aceptar
        self.al_cancelar = al_cancelar
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        marcar_casos, marcar_combos = seleccion_inicial(opciones)
        ttk.Label(
            self,
            text="Elige qué casos y combinaciones llevan todos los Excel. Los casos modales vienen desmarcados.",
            wraplength=400,
        ).pack(side="top", padx=12, pady=(12, 4), anchor="w")
        # Primero los botones y el mensaje, anclados abajo: así nunca quedan tapados por las listas.
        self.linea = tk.StringVar(value="")
        pie = ttk.Frame(self)
        pie.pack(side="bottom", fill="x", padx=12, pady=(4, 12))
        ttk.Button(pie, text="Cancelar", command=self.cancelar).pack(side="right")
        ttk.Button(pie, text="Exportar", command=self.aceptar).pack(side="right", padx=6)
        ttk.Label(self, textvariable=self.linea, wraplength=400).pack(side="bottom", padx=12, anchor="w")
        modales = set(opciones.modales)
        self.casos = ListaCasillas(
            self,
            "Casos de carga",
            opciones.casos,
            set(marcar_casos),
            etiqueta=lambda n: f"{n}  (modal)" if n in modales else n,
        )
        self.casos.pack(side="top", fill="both", expand=True, padx=12, pady=4)
        self.combos = ListaCasillas(self, "Combinaciones", opciones.combinaciones, set(marcar_combos))
        self.combos.pack(side="top", fill="both", expand=True, padx=12, pady=4)
        self.grab_set()

    def aceptar(self) -> None:
        casos, combos = self.casos.elegidos(), self.combos.elegidos()
        if not casos and not combos:
            self.linea.set("Elige al menos un caso o una combinación.")
            return
        self.destroy()
        self.al_aceptar(casos, combos)

    def cancelar(self) -> None:
        self.destroy()
        self.al_cancelar()


def main() -> None:  # pragma: no cover - interfaz
    raiz = tk.Tk()
    Ventana(raiz, cargar_catalogo())
    raiz.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
