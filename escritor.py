"""Escribe el .xlsx con el formato de «Export to Excel» de SAP2000 más una hoja ``EW_Info``."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from typing import Any

from openpyxl import Workbook

HOJA_INFO = "EW_Info"
MAX_NOMBRE_HOJA = 31


@dataclass
class TablaExcel:
    nombre: str
    columnas: list[str]
    unidades: list[str]
    filas: list[list[Any]]


@dataclass
class InfoExcel:
    modulo: str
    modelo: str
    version_sap: str
    unidades: str
    version_exportador: int
    generado: str
    extra: dict[str, str] = field(default_factory=dict)


def _numero(valor: Any) -> Any:
    """Los números van como número; el texto, tal cual. Los vacíos, sin celda."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return valor
    texto = str(valor).strip()
    try:
        return float(texto)
    except ValueError:
        return texto


def nombre_hoja(nombre: str) -> str:
    for c in '[]:*?/\\':
        nombre = nombre.replace(c, " ")
    return nombre[:MAX_NOMBRE_HOJA]


def escribir_excel(ruta: str, tablas: list[TablaExcel], info: InfoExcel) -> None:
    libro = Workbook(write_only=True)
    usados: set[str] = set()
    for t in tablas:
        base = nombre_hoja(t.nombre)
        nombre, n = base, 2
        while nombre in usados:
            sufijo = f" ({n})"
            nombre, n = base[: MAX_NOMBRE_HOJA - len(sufijo)] + sufijo, n + 1
        usados.add(nombre)
        hoja = libro.create_sheet(nombre)
        hoja.append([f"TABLE:  {t.nombre}"])
        hoja.append(list(t.columnas))
        hoja.append(list(t.unidades))
        for fila in t.filas:
            hoja.append([_numero(v) for v in fila])
    hoja = libro.create_sheet(HOJA_INFO)
    hoja.append(["Módulo", info.modulo])
    hoja.append(["Modelo", info.modelo])
    hoja.append(["Versión de SAP2000", info.version_sap])
    hoja.append(["Unidades", info.unidades])
    hoja.append(["Versión del exportador", info.version_exportador])
    hoja.append(["Generado", info.generado])
    for t in tablas:
        hoja.append([f"Filas de {t.nombre}", len(t.filas)])
    for k, v in info.extra.items():
        hoja.append([k, v])
    carpeta = os.path.dirname(ruta)
    os.makedirs(carpeta, exist_ok=True)
    # Se escribe en un temporal de la misma carpeta y se sustituye al final: si Excel tiene el
    # archivo abierto, os.replace falla y el anterior queda intacto.
    fd, tmp = tempfile.mkstemp(suffix=".tmp", dir=carpeta)
    os.close(fd)
    try:
        libro.save(tmp)
        os.replace(tmp, ruta)
    except PermissionError:
        raise ArchivoEnUso(ruta) from None
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


class ArchivoEnUso(RuntimeError):
    def __init__(self, ruta: str) -> None:
        super().__init__(f"Cierra «{os.path.basename(ruta)}» en Excel y vuelve a pulsar.")
        self.ruta = ruta
