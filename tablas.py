"""Lectura de tablas con ``DatabaseTables`` (mismas variantes de firma que el visor del puente)."""

from __future__ import annotations

from typing import Any

from bridge.viewer.sap2000.reader_utils import (
    _available_database_tables,
    _get_database_table_for_display,
)
from exportador_sap.alias import ALIAS, UNIDAD_POR_COLUMNA


class TablaNoDisponible(RuntimeError):
    pass


def resolver_clave(nombre: str, disponibles: list[str]) -> str | None:
    """Primera clave de SAP2000 que coincide (sin mayúsculas) con el nombre o con alguno de sus alias."""
    por_minuscula = {d.lower(): d for d in disponibles}
    for alias in ALIAS.get(nombre, [nombre]):
        clave = por_minuscula.get(alias.lower())
        if clave:
            return clave
    return None


def tablas_disponibles(db: Any) -> list[str]:
    return _available_database_tables(db)


def leer_tabla(db: Any, clave: str) -> tuple[list[str], list[list[Any]]]:
    resultado = _get_database_table_for_display(db, clave)
    if resultado is None:
        raise TablaNoDisponible(f"SAP2000 no devolvió la tabla «{clave}».")
    return resultado


def unidades_de(db: Any, clave: str, columnas: list[str]) -> list[str]:
    """Unidades de cada columna: las que da SAP2000 (ya en las unidades presentes) o, si no, las de tonf y m."""
    de_sap: dict[str, str] = {}
    try:
        crudo = db.GetAllFieldsInTable(clave, 0, 0, [], [], [], [], [])
        listas = [list(x) for x in crudo if isinstance(x, (list, tuple))]
        # Orden de la API: FieldKey, FieldName, Description, UnitsString, IsImportable.
        if len(listas) >= 4 and len(listas[0]) == len(listas[3]):
            de_sap = {str(k): str(u) for k, u in zip(listas[0], listas[3], strict=True)}
    except Exception:
        de_sap = {}
    salida: list[str] = []
    for c in columnas:
        u = de_sap.get(c)
        salida.append(u if u else UNIDAD_POR_COLUMNA.get(c, "Text"))
    return salida
