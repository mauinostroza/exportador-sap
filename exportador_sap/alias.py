"""Nombres alternativos de cada tabla de SAP2000 (cambian entre versiones) y magnitud de cada columna.

Los nombres canónicos son los de ``web/src/comun/excelSap/catalogo_modulos.json``; el primer alias de cada
tabla es siempre ese nombre (lo comprueba ``tests/test_exportador_sap.py``).
"""

from __future__ import annotations

ALIAS: dict[str, list[str]] = {
    "Joint Reactions": ["Joint Reactions", "Analysis Results - Joint Reactions"],
    "Element Forces - Frames": [
        "Element Forces - Frames",
        "Frame Output Station Forces",
        "Frame Forces",
        "Analysis Results - Frame Forces",
        "Object Forces - Frames",
    ],
    "Base Reactions": ["Base Reactions"],
    "Combination Definitions": [
        "Combination Definitions",
        "Load Combination Definitions",
        "Response Combination Definitions",
        "Load Combinations",
        "Combo Definitions",
    ],
    "Joint Coordinates": ["Joint Coordinates", "Point Coordinates", "Objects and Elements - Joints"],
    "Connectivity - Frame": [
        "Connectivity - Frame",
        "Frame Connectivity",
        "Objects and Elements - Frames",
        "Frame Object Connectivity",
    ],
    "Frame Section Assignments": [
        "Frame Section Assignments",
        "Frame Assignments - Sections",
        "Frame Assignments - Section",
        "Frame Properties - Assignments",
    ],
    "Groups 3 - Assignments": ["Groups 3 - Assignments", "Groups 2 - Assignments", "Group Assignments"],
    "Frame Section Properties 01 - General": [
        "Frame Section Properties 01 - General",
        "Frame Props 01 - General",
        "Frame Section Properties - General",
    ],
    "Material Properties 01 - General": ["Material Properties 01 - General", "Material Properties - General"],
    "Material Properties 02 - Basic Mechanical Properties": [
        "Material Properties 02 - Basic Mechanical Properties",
        "Material Properties - Basic Mechanical Properties",
    ],
    "Modal Participating Mass Ratios": ["Modal Participating Mass Ratios"],
}

# Unidades (con el sistema tonf, m) que se escriben si SAP2000 no devuelve la fila de unidades.
_FUERZA = "Tonf"
_MOMENTO = "Tonf-m"
_LONGITUD = "m"
UNIDAD_POR_COLUMNA: dict[str, str] = {
    **{c: _FUERZA for c in ("F1", "F2", "F3", "P", "V2", "V3", "GlobalFX", "GlobalFY", "GlobalFZ")},
    **{c: _MOMENTO for c in ("M1", "M2", "M3", "T", "GlobalMX", "GlobalMY", "GlobalMZ")},
    **{
        c: _LONGITUD
        for c in (
            "Station",
            "ElemStation",
            "XorR",
            "Y",
            "Z",
            "GlobalX",
            "GlobalY",
            "GlobalZ",
            "t3",
            "t2",
            "tf",
            "tw",
            "t2b",
            "tfb",
        )
    },
    "Period": "Sec",
    # SAP2000 devuelve vacía por la API la unidad de estas columnas; su Excel escribe «Unitless» o «Yes/No».
    **{c: "Unitless" for c in ("StepNum", "UX", "UY", "UZ", "RX", "RY", "RZ")},
    **{c: "Unitless" for c in ("SumUX", "SumUY", "SumUZ", "SumRX", "SumRY", "SumRZ")},
    **{c: "Unitless" for c in ("ScaleFactor", "U12", "AMod", "A2Mod", "A3Mod", "JMod")},
    **{c: "Unitless" for c in ("I2Mod", "I3Mod", "MMod", "WMod")},
    **{c: "Yes/No" for c in ("SpecialJt", "IsCurved", "AutoDesign", "ConcCol", "ConcBeam")},
    **{c: "Yes/No" for c in ("FromFile", "TempDepend")},
    "E1": "Tonf/m2",
    "G12": "Tonf/m2",
    "UnitWeight": "Tonf/m3",
}

# Columnas con nombres del modelo: SAP2000 las exporta como texto aunque el nombre sea un número (nudo «19»).
COLUMNAS_TEXTO = frozenset(
    {
        "Joint",
        "JointI",
        "JointJ",
        "Frame",
        "FrameElem",
        "OutputCase",
        "ComboName",
        "CaseName",
        "GroupName",
        "ObjectLabel",
        "SectionName",
        "AutoSelect",
        "AnalSect",
        "DesignSect",
        "MatProp",
        "Material",
        "Grade",
        "GUID",
        "Notes",
    }
)
