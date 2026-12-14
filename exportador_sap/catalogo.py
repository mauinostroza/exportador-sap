"""Carga de ``catalogo_modulos.json`` (el mismo archivo que lee la web)."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

NOMBRE_JSON = "catalogo_modulos.json"


@dataclass(frozen=True)
class Modulo:
    id: str
    titulo: str
    archivo: str
    tablas: tuple[str, ...]
    opcionales: tuple[str, ...]


def ruta_catalogo() -> Path:
    # Empaquetado con PyInstaller: --add-data deja el archivo en la raíz de _MEIPASS.
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / NOMBRE_JSON
    aqui = Path(__file__).resolve().parent
    junto = aqui / NOMBRE_JSON  # árbol público (webapp-bridge): copia hecha por scripts/exportar_puente.py
    if junto.is_file():
        return junto
    return aqui.parent / "web" / "src" / "comun" / "excelSap" / NOMBRE_JSON


def cargar_catalogo(ruta: Path | None = None) -> list[Modulo]:
    datos = json.loads((ruta or ruta_catalogo()).read_text(encoding="utf-8"))
    return [
        Modulo(m["id"], m["titulo"], m["archivo"], tuple(m["tablas"]), tuple(m["opcionales"])) for m in datos
    ]
