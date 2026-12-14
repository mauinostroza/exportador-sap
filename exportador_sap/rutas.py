"""Ruta única del Excel de cada módulo: ``<carpeta del .sdb>\\EW_Excel\\<modelo> - <módulo>.xlsx``."""

from __future__ import annotations

import ntpath
import posixpath

CARPETA = "EW_Excel"


def ruta_salida(ruta_modelo: str, archivo_modulo: str) -> str:
    """Misma ruta siempre para el mismo modelo y módulo (se sobrescribe). Acepta rutas de Windows o POSIX."""
    ruta = ruta_modelo.strip()
    modulo = ntpath if "\\" in ruta or (len(ruta) > 1 and ruta[1] == ":") else posixpath
    carpeta, nombre = modulo.split(ruta)
    modelo = modulo.splitext(nombre)[0]
    return modulo.join(carpeta, CARPETA, f"{modelo} - {archivo_modulo}.xlsx")
