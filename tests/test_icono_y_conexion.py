"""Icono del exportador y reintento de la conexión con SAP2000, sobre un SapModel simulado."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

from exportador_sap.conexion import Conexion, SapNoConectado, conectar

RAIZ = Path(__file__).resolve().parent.parent
ICONO = RAIZ / "exportador_sap" / "recursos" / "icono.ico"
TAMANOS_ESPERADOS = {16, 24, 32, 48, 64, 128, 256}


def _tamanos_ico(ruta: Path) -> list[int]:
    """Lee la cabecera ICO a mano (sin Pillow): cada entrada indica su ancho; 0 significa 256."""
    datos = ruta.read_bytes()
    reservado, tipo, cantidad = struct.unpack("<HHH", datos[:6])
    assert (reservado, tipo) == (0, 1), "no es un archivo .ico"
    return [datos[6 + 16 * i] or 256 for i in range(cantidad)]


def test_el_icono_existe_y_contiene_todos_los_tamanos():
    assert ICONO.is_file(), "falta exportador_sap/recursos/icono.ico (ejecuta scripts/generar_icono.py)"
    assert set(_tamanos_ico(ICONO)) == TAMANOS_ESPERADOS


def test_el_icono_no_depende_de_pillow_en_el_build():
    requisitos = (RAIZ / "requirements-build.in").read_text(encoding="utf-8")
    assert "pillow" not in requisitos.lower()
    script = (RAIZ / "scripts" / "build_exportador.ps1").read_text(encoding="utf-8")
    assert "icono.ico" in script and "--icon" in script


class _Model:
    def __init__(self, ruta: str, version: str = "23.3.1"):
        self.ruta = ruta
        self.version = version
        self.llamadas_unidades = 0

    def GetModelFilename(self, *_a):
        return (self.ruta, 0)

    def GetVersion(self, *_a):
        return (self.version, "", 0)

    def GetPresentUnits(self, *_a):
        self.llamadas_unidades += 1
        return 6


class _SapObject:
    def __init__(self, model: _Model):
        self.SapModel = model


class _BuscadorSimulado:
    """Primera búsqueda: SAP2000 no está abierto. Después aparece con el modelo que tenga en ese momento."""

    def __init__(self, model: _Model, fallos: int = 1):
        self.model = model
        self.fallos = fallos
        self.intentos = 0

    def __call__(self, aceptar):
        self.intentos += 1
        if self.intentos <= self.fallos:
            raise SapNoConectado("No se encontró SAP2000 abierto con un modelo.")
        return aceptar(_SapObject(self.model))


def test_reintentar_tras_abrir_sap_muestra_modelo_y_version():
    modelo = _Model(r"C:\Proyectos\puente.sdb", version="23.3.1")
    buscar = _BuscadorSimulado(modelo, fallos=1)

    with pytest.raises(SapNoConectado):
        conectar(buscar)

    conexion = conectar(buscar)  # el usuario pulsa «Actualizar conexión»
    assert isinstance(conexion, Conexion)
    assert conexion.ruta_modelo.endswith("puente.sdb")
    assert conexion.version == "23.3.1"
    assert buscar.intentos == 2


def test_actualizar_refresca_el_nombre_si_cambia_el_modelo_abierto():
    modelo = _Model(r"C:\Proyectos\uno.sdb")
    buscar = _BuscadorSimulado(modelo, fallos=0)
    assert conectar(buscar).ruta_modelo.endswith("uno.sdb")

    modelo.ruta = r"C:\Proyectos\dos.sdb"  # el usuario abre otro modelo en SAP2000
    assert conectar(buscar).ruta_modelo.endswith("dos.sdb")


def test_modelo_sin_guardar_pide_guardarlo_y_no_conecta():
    modelo = _Model("")
    with pytest.raises(SapNoConectado, match="guárdalo"):
        conectar(_BuscadorSimulado(modelo, fallos=0))


def test_la_reconexion_no_cambia_el_modelo_ni_las_unidades():
    modelo = _Model(r"C:\Proyectos\puente.sdb")
    conectar(_BuscadorSimulado(modelo, fallos=0))
    assert modelo.llamadas_unidades == 1  # solo la llamada inocua de comprobación


def test_el_grupo_de_iconos_del_exe_tiene_todos_los_tamanos():
    import importlib.util

    spec = importlib.util.spec_from_file_location("verificar", RAIZ / "scripts" / "verificar_icono_exe.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    datos = ICONO.read_bytes()
    cantidad = struct.unpack_from("<H", datos, 4)[0]
    # GRPICONDIR como lo guarda el .exe: cada entrada de 14 bytes (id en lugar de desplazamiento).
    grupo = bytearray(struct.pack("<HHH", 0, 1, cantidad))
    for i in range(cantidad):
        grupo += datos[6 + 16 * i : 6 + 16 * i + 12] + struct.pack("<H", i + 1)
    assert modulo.tamanos_de_grupo(bytes(grupo)) == TAMANOS_ESPERADOS


def test_las_entradas_del_icono_no_van_comprimidas():
    # Pillow guarda el 256 como PNG; PyInstaller y el Explorador prefieren DIB sin comprimir.
    datos = ICONO.read_bytes()
    cantidad = struct.unpack_from("<H", datos, 4)[0]
    for i in range(cantidad):
        offset = struct.unpack_from("<I", datos, 6 + 16 * i + 12)[0]
        assert datos[offset : offset + 4] != b"\x89PNG"
