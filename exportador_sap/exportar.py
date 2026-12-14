"""Exporta las tablas de un módulo a su Excel. Sin interfaz: lo usa ``main.py`` y los tests."""

from __future__ import annotations

import datetime
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any

from exportador_sap.catalogo import Modulo
from exportador_sap.conexion import Conexion
from exportador_sap.escritor import InfoExcel, TablaExcel, escribir_excel
from exportador_sap.rutas import ruta_salida
from exportador_sap.tablas import leer_tabla, resolver_clave, tablas_disponibles, unidades_de
from exportador_sap.version import EXPORTADOR_VERSION

TON_M_C = 12  # eUnits.Ton_m_C: tonf, m, °C (las unidades de la web)
TIPO_FRAME = 2  # eObjectType.Frame en SelectObj.GetSelected
TABLA_FUERZAS = "Element Forces - Frames"
MAX_FILAS = 500_000  # el lector de la web rechaza más


class ExportacionError(RuntimeError):
    pass


def _ok(codigo: Any) -> bool:
    return codigo in (0, None)


@contextmanager
def unidades_ton_m(model: Any):
    """Fija tonf, m, °C mientras dura la lectura y restaura siempre las del usuario."""
    antes = model.GetPresentUnits()
    try:
        if not _ok(model.SetPresentUnits(TON_M_C)):
            raise ExportacionError("SAP2000 no aceptó cambiar las unidades a tonf, m.")
        yield
    finally:
        model.SetPresentUnits(antes)


def _nombres(resultado: Any) -> list[str]:
    for x in resultado if isinstance(resultado, (tuple, list)) else ():
        if isinstance(x, (tuple, list)):
            return [str(n) for n in x]
    return []


@contextmanager
def casos_visibles(model: Any, avisos: list[str] | None = None):
    """Marca todos los casos y combinaciones «para mostrar» (las tablas solo traen los marcados) y restaura.

    Si no se puede leer la selección previa no se puede restaurar: se deja todo marcado y se añade un aviso
    a ``avisos`` (nunca en silencio).
    """
    db = model.DatabaseTables
    casos = _nombres(model.LoadCases.GetNameList())
    combos = _nombres(model.RespCombo.GetNameList())
    antes_casos: list[str] | None = None
    antes_combos: list[str] | None = None
    try:
        antes_casos = _nombres(db.GetLoadCasesSelectedForDisplay(0, []))
        antes_combos = _nombres(db.GetLoadCombinationsSelectedForDisplay(0, []))
    except Exception as exc:
        antes_casos = antes_combos = None
        if avisos is not None:
            avisos.append(
                "no se pudo leer la selección previa de casos y combinaciones «para mostrar» "
                f"({exc}): en SAP2000 quedan marcados todos; vuelve a elegirlos si lo necesitas"
            )
    try:
        db.SetLoadCasesSelectedForDisplay(casos)
        db.SetLoadCombinationsSelectedForDisplay(combos)
        yield
    finally:
        if antes_casos is not None and antes_combos is not None:
            db.SetLoadCasesSelectedForDisplay(antes_casos)
            db.SetLoadCombinationsSelectedForDisplay(antes_combos)


def barras_seleccionadas(model: Any) -> set[str]:
    """Nombres de las barras seleccionadas en SAP2000 (vacío si no hay selección)."""
    try:
        bruto = model.SelectObj.GetSelected(0, [], [])
    except TypeError:
        bruto = model.SelectObj.GetSelected()
    listas = [list(x) for x in bruto if isinstance(x, (tuple, list))]
    if len(listas) < 2 or len(listas[0]) != len(listas[1]):
        return set()
    return {str(n) for t, n in zip(listas[0], listas[1], strict=True) if int(t) == TIPO_FRAME}


def exportar_modulos(
    conexion: Conexion,
    modulos: list[Modulo],
    progreso: Callable[[str], None] = lambda _m: None,
    ahora: Callable[[], datetime.datetime] = datetime.datetime.now,
) -> list[tuple[str, str]]:
    """Escribe el Excel de cada módulo (uno independiente por módulo). Cada tabla se lee una sola vez.

    Devuelve [(ruta, mensaje)] en el orden de ``modulos``. Si un módulo falla se lanza su error y los
    Excel de los anteriores ya quedan escritos.
    """
    model = conexion.model
    db = model.DatabaseTables
    disponibles = tablas_disponibles(db)
    for modulo in modulos:
        faltan = [t for t in modulo.tablas if not resolver_clave(t, disponibles)]
        if faltan:
            raise ExportacionError(
                f"Para «{modulo.titulo}», esta versión de SAP2000 no tiene la tabla "
                + ", ".join(f"«{t}»" for t in faltan)
                + "."
            )
    seleccion = barras_seleccionadas(model)
    leidas: dict[str, tuple[list[str], list[list[Any]], list[str]]] = {}
    resultados: list[tuple[str, str]] = []
    avisos_sap: list[str] = []
    with unidades_ton_m(model), casos_visibles(model, avisos_sap):
        for modulo in modulos:
            pedidas = [(t, True) for t in modulo.tablas] + [(t, False) for t in modulo.opcionales]
            avisos: list[str] = list(avisos_sap)
            tablas: list[TablaExcel] = []
            for i, (nombre, obligatoria) in enumerate(pedidas, 1):
                clave = resolver_clave(nombre, disponibles)
                if clave is None:
                    continue  # opcional que esta versión no tiene
                if nombre not in leidas:
                    progreso(f"{modulo.titulo}: leyendo {nombre} ({i}/{len(pedidas)})…")
                    columnas, filas = leer_tabla(db, clave)
                    leidas[nombre] = (columnas, filas, unidades_de(db, clave, columnas))
                columnas, filas, unidades = leidas[nombre]
                if nombre == TABLA_FUERZAS:
                    if seleccion and "Frame" in columnas:
                        k = columnas.index("Frame")
                        filas = [f for f in filas if str(f[k]) in seleccion]
                        if not filas:
                            raise ExportacionError(
                                "Las barras seleccionadas no tienen esfuerzos: ¿está analizado el modelo?"
                            )
                    else:
                        avisos.append(
                            f"sin barras seleccionadas en SAP2000: se exportan todas ({len(filas):,} filas)"
                        )
                    if len(filas) > MAX_FILAS:
                        raise ExportacionError(
                            f"{len(filas):,} filas superan el máximo de {MAX_FILAS:,}. "
                            "Selecciona en SAP2000 las barras que necesitas y vuelve a pulsar."
                        )
                if obligatoria and nombre in (TABLA_FUERZAS, "Joint Reactions") and not filas:
                    raise ExportacionError(
                        f"«{nombre}» está vacía: ejecuta el análisis en SAP2000 y vuelve a pulsar."
                    )
                tablas.append(TablaExcel(nombre, columnas, unidades, filas))
            ruta = ruta_salida(conexion.ruta_modelo, modulo.archivo)
            info = InfoExcel(
                modulo=modulo.titulo,
                modelo=conexion.ruta_modelo,
                version_sap=conexion.version,
                unidades="Tonf, m, C",
                version_exportador=EXPORTADOR_VERSION,
                generado=ahora().isoformat(timespec="seconds"),
            )
            progreso(f"{modulo.titulo}: escribiendo el Excel…")
            escribir_excel(ruta, tablas, info)
            resultados.append(
                (ruta, f"{modulo.titulo}: {ruta}" + (f" ({'; '.join(avisos)})" if avisos else ""))
            )
    return resultados


def exportar_modulo(
    conexion: Conexion,
    modulo: Modulo,
    progreso: Callable[[str], None] = lambda _m: None,
    ahora: Callable[[], datetime.datetime] = datetime.datetime.now,
) -> tuple[str, str]:
    """Un solo módulo. Devuelve (ruta, mensaje final)."""
    ruta, mensaje = exportar_modulos(conexion, [modulo], progreso, ahora)[0]
    return ruta, f"Guardado: {mensaje.split(': ', 1)[1]}"
