"""Elección de casos y combinaciones al exportar, sobre un SapModel simulado (sin SAP2000)."""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from exportador_sap.catalogo import Modulo
from exportador_sap.conexion import Conexion
from exportador_sap.exportar import OpcionesCasos, exportar_modulos, listar_casos, seleccion_inicial


class _Lista:
    def __init__(self, nombres):
        self.nombres = nombres

    def GetNameList(self, *_a):
        return (len(self.nombres), tuple(self.nombres), 0)


class _Casos(_Lista):
    """Como ``LoadCases``: GetTypeOAPI(nombre, 0, 0) devuelve (tipo, código)."""

    def __init__(self, nombres, tipos):
        super().__init__(nombres)
        self.tipos = tipos

    def GetTypeOAPI(self, nombre, *_a):
        return (self.tipos.get(nombre, 1), 0)


class _Db:
    def __init__(self, model):
        self.m = model
        self.mostrados_casos: list[list[str]] = []
        self.mostrados_combos: list[list[str]] = []

    def GetAvailableTables(self, *_a):
        return (1, ("Joint Coordinates",), ("0",), (False,), 0)

    def GetTableForDisplayArray(self, clave, *_a):
        filas = [["1", 0, 0, 0], ["2", 1, 0, 0]]
        return (clave, 0, ("Joint", "XorR", "Y", "Z"), len(filas), tuple(str(v) for f in filas for v in f), 0)

    def GetAllFieldsInTable(self, clave, *_a):
        cols = ("Joint", "XorR", "Y", "Z")
        return (0, 0, 4, cols, cols, ("",) * 4, ("Text", "m", "m", "m"), (True,) * 4)

    def GetLoadCasesSelectedForDisplay(self, *_a):
        return (2, ("DEAD", "SISMO"), 0)

    def GetLoadCombinationsSelectedForDisplay(self, *_a):
        return (1, ("C1",), 0)

    def SetLoadCasesSelectedForDisplay(self, nombres):
        self.mostrados_casos.append(list(nombres))
        return 0

    def SetLoadCombinationsSelectedForDisplay(self, nombres):
        self.mostrados_combos.append(list(nombres))
        return 0


class _Seleccion:
    def GetSelected(self, *_a):
        return (0, (), (), 0)


class _Modelo:
    def __init__(self, casos, tipos, combos):
        self.SelectObj = _Seleccion()
        self.LoadCases = _Casos(casos, tipos)
        self.RespCombo = _Lista(combos)
        self.DatabaseTables = _Db(self)
        self.unidades = 6

    def GetPresentUnits(self):
        return self.unidades

    def SetPresentUnits(self, u):
        self.unidades = u
        return 0

    def GetModelFilename(self, *_a):
        return ("C:\\Proyectos\\modelo.sdb", 0)

    def GetVersion(self, *_a):
        return ("23.3.1", "", 0)


def _modelo():
    return _Modelo(["DEAD", "SISMO", "MODAL1"], {"MODAL1": 3}, ["C1", "C2"])


def _modulo():
    return Modulo("joints", "Joints", "Joints", ("Joint Coordinates",), ())


def test_listar_casos_detecta_modales_y_combinaciones():
    opciones = listar_casos(_modelo())
    assert opciones == OpcionesCasos(["DEAD", "SISMO", "MODAL1"], ["MODAL1"], ["C1", "C2"])


def test_sin_tipo_legible_el_caso_no_se_considera_modal():
    modelo = _modelo()
    modelo.LoadCases.GetTypeOAPI = lambda *_a: (0,)  # respuesta no reconocida
    assert listar_casos(modelo).modales == []


def test_seleccion_inicial_quita_modales_y_deja_todas_las_combinaciones():
    casos, combos = seleccion_inicial(listar_casos(_modelo()))
    assert casos == ["DEAD", "SISMO"]
    assert combos == ["C1", "C2"]


def test_exporta_solo_los_casos_y_combinaciones_elegidos_y_restaura(tmp_path: Path):
    modelo = _modelo()
    conexion = Conexion(None, modelo, str(tmp_path / "modelo.sdb"), "23.3.1")
    resultados = exportar_modulos(conexion, [_modulo()], casos=["SISMO"], combinaciones=["C2"])
    db = modelo.DatabaseTables
    assert db.mostrados_casos == [["SISMO"], ["DEAD", "SISMO"]]  # elegido, luego restaurado
    assert db.mostrados_combos == [["C2"], ["C1"]]
    assert modelo.unidades == 6
    assert load_workbook(resultados[0][0]).sheetnames[0] == "Joint Coordinates"


def test_sin_eleccion_se_marcan_todos_como_antes(tmp_path: Path):
    modelo = _modelo()
    conexion = Conexion(None, modelo, str(tmp_path / "modelo.sdb"), "23.3.1")
    exportar_modulos(conexion, [_modulo()])
    db = modelo.DatabaseTables
    assert db.mostrados_casos[0] == ["DEAD", "SISMO", "MODAL1"]
    assert db.mostrados_combos[0] == ["C1", "C2"]
