"""Enganche a la instancia de SAP2000 ya abierta (nunca abre una nueva).

Misma estrategia que ``SapSession.attach`` de ``bridge/sap2000_agent.py`` (que no se puede importar: exige el
token del agente y crea su sesión): primero ``Helper.GetObject`` y, si falla, la tabla de objetos activos (ROT).
Todo en enlace tardío con pywin32.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Callable

PROG_IDS = ("CSI.SAP2000.API.SapObject", "CSI.SAP2000.API.SapObject.1", "Sap2000.SapObject")
HELPER_PROG_IDS = ("CSI.SAP2000.API.Helper", "CSI.SAP2000.Helper", "SAP2000v1.Helper", "SAP2000.Helper")


class SapNoConectado(RuntimeError):
    pass


@dataclass
class Conexion:
    sap_object: Any
    model: Any
    ruta_modelo: str
    version: str


def nombre_modelo(model: Any) -> str:
    """``GetModelFilename`` devuelve a veces (ruta, ret) y a veces (ret, ruta) según el enlace."""
    bruto = model.GetModelFilename()
    if isinstance(bruto, (tuple, list)):
        return next((x.strip() for x in bruto if isinstance(x, str) and x.strip()), "")
    return str(bruto or "").strip()


def version_de(model: Any) -> str:
    try:
        bruto = model.GetVersion()
        if isinstance(bruto, (tuple, list)):
            return next((str(x) for x in bruto if isinstance(x, str) and x), "")
        return str(bruto)
    except Exception:
        return ""


def _aceptar(obj: Any) -> Conexion:
    model = getattr(obj, "SapModel", None)
    if model is None:
        raise SapNoConectado("SAP2000 no entregó el modelo.")
    ruta = nombre_modelo(model)
    if not ruta:
        raise SapNoConectado("El modelo de SAP2000 no está guardado: guárdalo y vuelve a pulsar.")
    model.GetPresentUnits()  # llamada inocua: falla si la API registrada no es la de esta versión
    return Conexion(obj, model, os.path.normpath(ruta), version_de(model))


def _buscar_sap(aceptar: Callable[[Any], Conexion]) -> Conexion:  # pragma: no cover - solo Windows con SAP2000
    import pythoncom
    import win32com.client.dynamic

    errores: list[str] = []
    for helper_id in HELPER_PROG_IDS:
        try:
            helper = win32com.client.dynamic.Dispatch(helper_id)
        except Exception as exc:
            errores.append(f"{helper_id}: {exc}")
            continue
        for prog_id in PROG_IDS:
            try:
                return aceptar(helper.GetObject(prog_id))
            except SapNoConectado:
                raise
            except Exception as exc:
                errores.append(f"{helper_id}/{prog_id}: {exc}")
    for prog_id in PROG_IDS:
        try:
            clsid = str(pythoncom.CLSIDFromProgID(prog_id))
            dispatch = pythoncom.GetActiveObject(clsid).QueryInterface(pythoncom.IID_IDispatch)
            return aceptar(win32com.client.dynamic.Dispatch(dispatch))
        except SapNoConectado:
            raise
        except Exception as exc:
            errores.append(f"ROT {prog_id}: {exc}")
    raise SapNoConectado(
        "No se encontró SAP2000 abierto con un modelo. Abre el modelo en SAP2000 y pulsa «Actualizar conexión». "
        f"(Detalle: {errores[-1] if errores else 'sin detalle'})"
    )


def conectar(buscar: Callable[[Callable[[Any], Conexion]], Conexion] | None = None) -> Conexion:
    """Busca la instancia abierta y la valida. ``buscar`` se sustituye en las pruebas por un SapModel simulado."""
    return (buscar or _buscar_sap)(_aceptar)
