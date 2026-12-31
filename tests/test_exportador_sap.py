"""Exportador SAP2000 → Excel: núcleo sin interfaz, sobre un SapModel falso."""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from exportador_sap.alias import ALIAS
from exportador_sap.catalogo import Modulo, cargar_catalogo
from exportador_sap.conexion import Conexion
from exportador_sap.escritor import ArchivoEnUso, InfoExcel, TablaExcel, escribir_excel
from exportador_sap.exportar import ExportacionError, exportar_modulo, exportar_modulos
from exportador_sap.rutas import ruta_salida

COLS_FUERZAS = ["Frame", "Station", "OutputCase", "P", "V2", "V3", "T", "M2", "M3"]
UNID_FUERZAS = ["Text", "m", "Text", "Tonf", "Tonf", "Tonf", "Tonf-m", "Tonf-m", "Tonf-m"]


class FalsoDb:
    def __init__(self, tablas: dict[str, tuple[list[str], list[list[str]], list[str]]], model: FalsoModelo):
        self.tablas = tablas
        self.m = model
        self.mostrados_casos: list[list[str]] = []
        self.mostrados_combos: list[list[str]] = []

    def GetAvailableTables(self, *_a):
        return (
            len(self.tablas),
            tuple(self.tablas),
            tuple(["0"] * len(self.tablas)),
            tuple([False] * len(self.tablas)),
            0,
        )

    def GetTableForDisplayArray(self, clave, *_a):
        cols, filas, _u = self.tablas[clave]
        # Las unidades de la API dependen de las unidades presentes en ese momento.
        self.m.unidades_vistas.append(self.m.unidades)
        plano = [str(v) for f in filas for v in f]
        return (clave, 0, tuple(cols), len(filas), tuple(plano), 0)

    def GetAllFieldsInTable(self, clave, *_a):
        cols, _f, unidades = self.tablas[clave]
        return (
            0,
            0,
            len(cols),
            tuple(cols),
            tuple(cols),
            tuple([""] * len(cols)),
            tuple(unidades),
            tuple([True] * len(cols)),
        )

    def GetLoadCasesSelectedForDisplay(self, *_a):
        return (1, ("DEAD",), 0)

    def GetLoadCombinationsSelectedForDisplay(self, *_a):
        return (0, (), 0)

    def SetLoadCasesSelectedForDisplay(self, nombres):
        self.mostrados_casos.append(list(nombres))
        return 0

    def SetLoadCombinationsSelectedForDisplay(self, nombres):
        self.mostrados_combos.append(list(nombres))
        return 0


class _Lista:
    def __init__(self, nombres):
        self.nombres = nombres

    def GetNameList(self, *_a):
        return (len(self.nombres), tuple(self.nombres), 0)


class _Seleccion:
    def __init__(self, barras):
        self.barras = barras

    def GetSelected(self, *_a):
        return (len(self.barras), tuple([2] * len(self.barras)), tuple(self.barras), 0)


class FalsoModelo:
    def __init__(self, tablas, seleccion=()):
        self.unidades = 6  # kN_m_C: las del usuario, que se deben restaurar
        self.unidades_vistas: list[int] = []
        self.DatabaseTables = FalsoDb(tablas, self)
        self.LoadCases = _Lista(["DEAD", "SISMO"])
        self.RespCombo = _Lista(["C1"])
        self.SelectObj = _Seleccion(list(seleccion))

    def GetPresentUnits(self):
        return self.unidades

    def SetPresentUnits(self, u):
        self.unidades = u
        return 0


def _tablas():
    filas = [
        ["B1", 0, "C1", -10, 1, 0, 0, 0, 5],
        ["B2", 0, "C1", -20, 2, 0, 0, 0, 6],
        ["B2", 1.5, "C1", -20, 2, 0, 0, 0, 7],
    ]
    return {
        "Element Forces - Frames": (COLS_FUERZAS, filas, UNID_FUERZAS),
        "Connectivity - Frame": (
            ["Frame", "JointI", "JointJ"],
            [["B1", "1", "2"], ["B2", "2", "3"]],
            ["Text"] * 3,
        ),
        "Joint Coordinates": (["Joint", "XorR", "Y", "Z"], [["1", 0, 0, 0]], ["Text", "m", "m", "m"]),
        "Frame Section Assignments": (["Frame", "AnalSect"], [["B1", "W1"]], ["Text", "Text"]),
    }


def _modulo() -> Modulo:
    return Modulo(
        "acero_aisc360",
        "Acero AISC 360",
        "Acero AISC 360",
        ("Element Forces - Frames", "Connectivity - Frame", "Joint Coordinates", "Frame Section Assignments"),
        ("Combination Definitions",),
    )


def _con(model, ruta: Path) -> Conexion:
    return Conexion(None, model, str(ruta), "23.3.1")


AHORA = lambda: datetime.datetime(2026, 12, 14, 10, 0, 0)  # noqa: E731


def test_exporta_un_excel_por_modulo_con_formato_sap(tmp_path):
    modelo = FalsoModelo(_tablas())
    ruta, mensaje = exportar_modulo(_con(modelo, tmp_path / "Cinta.sdb"), _modulo(), ahora=AHORA)
    assert Path(ruta) == tmp_path / "EW_Excel" / "Cinta - Acero AISC 360.xlsx"
    assert "se exportan todas (3 filas)" in mensaje
    libro = load_workbook(ruta)
    assert libro.sheetnames == [
        "Element Forces - Frames",
        "Connectivity - Frame",
        "Joint Coordinates",
        "Frame Section Assignments",
        "EW_Info",
    ]
    hoja = libro["Element Forces - Frames"]
    assert [c.value for c in hoja[2]] == COLS_FUERZAS
    assert [c.value for c in hoja[3]] == UNID_FUERZAS
    assert hoja["D4"].value == -10  # número, no texto
    assert libro["EW_Info"]["B6"].value == "2026-12-14T10:00:00"


def test_fuerza_ton_m_y_restaura_unidades_y_casos(tmp_path):
    modelo = FalsoModelo(_tablas())
    exportar_modulo(_con(modelo, tmp_path / "m.sdb"), _modulo(), ahora=AHORA)
    assert set(modelo.unidades_vistas) == {12}
    assert modelo.unidades == 6
    db = modelo.DatabaseTables
    assert db.mostrados_casos == [["DEAD", "SISMO"], ["DEAD"]]
    assert db.mostrados_combos == [["C1"], []]


def test_restaura_unidades_si_falla_la_lectura(tmp_path):
    modelo = FalsoModelo(_tablas())
    modelo.DatabaseTables.GetTableForDisplayArray = lambda *_a: (_ for _ in ()).throw(RuntimeError("boom"))
    with pytest.raises(RuntimeError, match="boom"):
        exportar_modulo(_con(modelo, tmp_path / "m.sdb"), _modulo(), ahora=AHORA)
    assert modelo.unidades == 6
    assert modelo.DatabaseTables.mostrados_casos[-1] == ["DEAD"]


def test_solo_barras_seleccionadas(tmp_path):
    modelo = FalsoModelo(_tablas(), seleccion=["B2"])
    ruta, mensaje = exportar_modulo(_con(modelo, tmp_path / "m.sdb"), _modulo(), ahora=AHORA)
    assert "sin barras seleccionadas" not in mensaje
    hoja = load_workbook(ruta)["Element Forces - Frames"]
    assert [r[0].value for r in hoja.iter_rows(min_row=4)] == ["B2", "B2"]
    # Las demás tablas van completas.
    assert load_workbook(ruta)["Connectivity - Frame"].max_row == 5


def test_alias_de_version_y_opcional_ausente(tmp_path):
    tablas = _tablas()
    tablas["Frame Output Station Forces"] = tablas.pop("Element Forces - Frames")
    ruta, _ = exportar_modulo(_con(FalsoModelo(tablas), tmp_path / "m.sdb"), _modulo(), ahora=AHORA)
    # La hoja lleva el nombre canónico aunque la clave de SAP2000 sea un alias.
    assert "Element Forces - Frames" in load_workbook(ruta).sheetnames


def test_tabla_obligatoria_ausente_y_sin_analisis(tmp_path):
    tablas = _tablas()
    del tablas["Joint Coordinates"]
    with pytest.raises(ExportacionError, match="Joint Coordinates"):
        exportar_modulo(_con(FalsoModelo(tablas), tmp_path / "m.sdb"), _modulo(), ahora=AHORA)
    tablas = _tablas()
    tablas["Element Forces - Frames"] = (COLS_FUERZAS, [], UNID_FUERZAS)
    with pytest.raises(ExportacionError, match="análisis"):
        exportar_modulo(_con(FalsoModelo(tablas), tmp_path / "m.sdb"), _modulo(), ahora=AHORA)


def test_unidades_de_respaldo_si_la_api_no_las_da(tmp_path):
    modelo = FalsoModelo(_tablas())
    modelo.DatabaseTables.GetAllFieldsInTable = lambda *_a: (_ for _ in ()).throw(
        RuntimeError("sin unidades")
    )
    ruta, _ = exportar_modulo(_con(modelo, tmp_path / "m.sdb"), _modulo(), ahora=AHORA)
    unidades = [c.value for c in load_workbook(ruta)["Element Forces - Frames"][3]]
    assert unidades == ["Text", "m", "Text", "Tonf", "Tonf", "Tonf", "Tonf-m", "Tonf-m", "Tonf-m"]


def test_rutas_windows_y_posix():
    assert (
        ruta_salida(r"C:\Obras\Cinta CT2.sdb", "Acero AISC 360")
        == r"C:\Obras\EW_Excel\Cinta CT2 - Acero AISC 360.xlsx"
    )
    assert ruta_salida("/obras/Cinta.sdb", "Zapata biaxial") == "/obras/EW_Excel/Cinta - Zapata biaxial.xlsx"


def test_archivo_abierto_no_se_sobrescribe(tmp_path, monkeypatch):
    destino = tmp_path / "EW_Excel" / "x.xlsx"
    info = InfoExcel("M", "m.sdb", "23", "KN, m, C", 1, "2026-12-14")
    escribir_excel(str(destino), [TablaExcel("T", ["a"], [""], [[1]])], info)
    import exportador_sap.escritor as esc

    def deniega(*_a):
        raise PermissionError

    monkeypatch.setattr(esc.os, "replace", deniega)
    with pytest.raises(ArchivoEnUso, match="Cierra"):
        escribir_excel(str(destino), [TablaExcel("T", ["a"], [""], [[2]])], info)
    assert load_workbook(destino)["T"]["A4"].value == 1
    assert [p.name for p in destino.parent.iterdir()] == ["x.xlsx"]


def test_catalogo_y_alias_coherentes():
    modulos = cargar_catalogo()
    assert modulos
    for m in modulos:
        for t in (*m.tablas, *m.opcionales):
            assert ALIAS[t][0] == t, t


FIXTURE = Path(__file__).resolve().parent.parent / "web/src/comun/excelSap/__fixtures__/exportador_acero.xlsx"


def test_regenera_fixture_para_el_lector_de_la_web(tmp_path):
    """Vitest (exportador.test.ts) lee este archivo; se regenera con EW_REGENERAR_FIXTURE=1."""
    import os

    if os.environ.get("EW_REGENERAR_FIXTURE") != "1":
        pytest.skip("solo con EW_REGENERAR_FIXTURE=1")
    ruta, _ = exportar_modulo(_con(FalsoModelo(_tablas()), tmp_path / "Cinta.sdb"), _modulo(), ahora=AHORA)
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_bytes(Path(ruta).read_bytes())


def test_varios_modulos_un_excel_cada_uno_y_cada_tabla_se_lee_una_vez(tmp_path):
    modelo = FalsoModelo(_tablas())
    otro = Modulo(
        "equilibrio",
        "Equilibrio plástico",
        "Equilibrio plastico",
        ("Element Forces - Frames", "Joint Coordinates"),
        (),
    )
    resultados = exportar_modulos(_con(modelo, tmp_path / "Cinta.sdb"), [_modulo(), otro], ahora=AHORA)
    assert [Path(r).name for r, _m in resultados] == [
        "Cinta - Acero AISC 360.xlsx",
        "Cinta - Equilibrio plastico.xlsx",
    ]
    assert load_workbook(resultados[1][0]).sheetnames == [
        "Element Forces - Frames",
        "Joint Coordinates",
        "EW_Info",
    ]
    # 4 tablas distintas entre los dos módulos: se leen 4 veces en total, no 6.
    assert len(modelo.unidades_vistas) == 4
    assert modelo.unidades == 6


def test_textos_con_prefijo_de_formula_se_guardan_como_texto(tmp_path):
    tabla = TablaExcel(
        "T",
        ["Nombre", "Valor"],
        ["Text", "Text"],
        [["=1+1", "x"], ['=HYPERLINK("http://x","y")', "+cmd"], ["@SUM(1)", "-ab"], ["-5", 2.5]],
    )
    info = InfoExcel("m", "=modelo", "23", "u", 1, "g")
    ruta = str(tmp_path / "f.xlsx")
    escribir_excel(ruta, [tabla], info)
    libro = load_workbook(ruta)
    celdas = [c for fila in libro["T"].iter_rows(min_row=4) for c in fila]
    assert [c.value for c in celdas] == ["=1+1", "x", '=HYPERLINK("http://x","y")', "+cmd", "@SUM(1)", "-ab", -5, 2.5]
    assert all(c.data_type != "f" for c in celdas)  # ninguna es fórmula
    assert libro["EW_Info"]["B2"].value == "=modelo"
    assert libro["EW_Info"]["B2"].data_type == "s"


def test_aviso_si_no_se_puede_restaurar_la_seleccion_de_casos(tmp_path):
    modelo = FalsoModelo(_tablas())

    def sin_lectura(*_a):
        raise RuntimeError("firma no soportada")

    modelo.DatabaseTables.GetLoadCasesSelectedForDisplay = sin_lectura
    _ruta, mensaje = exportar_modulos(_con(modelo, tmp_path / "m.sdb"), [_modulo()], ahora=AHORA)[0]
    assert "no se pudo leer la selección previa" in mensaje
    assert "firma no soportada" in mensaje
    assert modelo.unidades == 6  # las unidades sí se restauran
    assert modelo.DatabaseTables.mostrados_casos == [["DEAD", "SISMO"]]  # no se restauró nada: se avisa


def test_sin_aviso_si_la_seleccion_se_restaura(tmp_path):
    modelo = FalsoModelo(_tablas())
    _ruta, mensaje = exportar_modulos(_con(modelo, tmp_path / "m.sdb"), [_modulo()], ahora=AHORA)[0]
    assert "selección previa" not in mensaje


def test_lee_tabla_cuyos_datos_contienen_palabras_de_cabecera():
    """Groups 3 - Assignments: los datos («Frame») no se confunden con los nombres de columna."""
    from exportador_sap.tablas import leer_tabla

    cols = ["GroupName", "ObjectType", "ObjectLabel"]
    filas = [["Mesa correa", "Frame", "94"], ["Proyectado", "Frame", "37"]]

    class Db:
        def GetTableForDisplayArray(self, clave, *_a):
            plano = [v for f in filas for v in f]
            return (clave, 0, tuple(cols), len(filas), tuple(plano), 0)

    columnas, datos = leer_tabla(Db(), "Groups 3 - Assignments")
    assert columnas == cols
    assert datos == filas


def test_unidades_y_nombres_como_en_el_excel_de_sap2000(tmp_path):
    """Cabeceras y unidades tomadas de exportaciones reales de SAP2000 (v17 a v23)."""
    cols = "ComboName ComboType AutoDesign CaseType CaseName ScaleFactor".split()
    tablas = {
        # La API devuelve vacías las unidades de texto, «Yes/No» y «Unitless».
        "Combination Definitions": (cols, [["101", "Linear Add", "No", "Linear Static", "1E5", 1.4]], [""] * 6),
        "Joint Coordinates": (["Joint", "XorR", "SpecialJt"], [["19", 3.305, "Yes"]], ["", "m", ""]),
    }
    modulo = Modulo("x", "X", "X", tuple(tablas), ())
    ruta, _ = exportar_modulo(_con(FalsoModelo(tablas), tmp_path / "m.sdb"), modulo, ahora=AHORA)
    libro = load_workbook(ruta)
    assert list(libro["Combination Definitions"].values) == [
        ("TABLE:  Combination Definitions", None, None, None, None, None),
        tuple(cols),
        ("Text", "Text", "Yes/No", "Text", "Text", "Unitless"),
        ("101", "Linear Add", "No", "Linear Static", "1E5", 1.4),
    ]
    assert list(libro["Joint Coordinates"].values)[2:] == [("Text", "m", "Yes/No"), ("19", 3.305, "Yes")]
