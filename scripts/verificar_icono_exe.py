"""Comprueba que el .exe compilado lleva el icono incrustado (RT_GROUP_ICON con todos los tamaños).

Sin esto, el Explorador de Windows muestra el icono genérico aunque la ventana use el suyo.
Uso (en el venv de compilación): ``python scripts/verificar_icono_exe.py ExportadorSAP.exe``
"""

from __future__ import annotations

import struct
import sys

TAMANOS_ESPERADOS = {16, 24, 32, 48, 64, 128, 256}
RT_GROUP_ICON = 14


def tamanos_de_grupo(datos: bytes) -> set[int]:
    """Anchos de un GRPICONDIR (cabecera de icono dentro del .exe). Un ancho 0 significa 256."""
    _reservado, tipo, cantidad = struct.unpack_from("<HHH", datos, 0)
    if tipo != 1:
        raise ValueError("el recurso no es un grupo de iconos")
    # Cada GRPICONDIRENTRY ocupa 14 bytes; el ancho es su primer byte.
    return {datos[6 + 14 * i] or 256 for i in range(cantidad)}


def tamanos_en_exe(ruta: str) -> set[int]:  # pragma: no cover - requiere pefile y un .exe de Windows
    import pefile

    pe = pefile.PE(ruta, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
    encontrados: set[int] = set()
    for tipo in getattr(pe, "DIRECTORY_ENTRY_RESOURCE", None).entries if hasattr(pe, "DIRECTORY_ENTRY_RESOURCE") else []:
        if tipo.id != RT_GROUP_ICON:
            continue
        for nombre in tipo.directory.entries:
            for idioma in nombre.directory.entries:
                datos = pe.get_data(idioma.data.struct.OffsetToData, idioma.data.struct.Size)
                encontrados |= tamanos_de_grupo(datos)
    return encontrados


def main() -> None:  # pragma: no cover - solo en el build de Windows
    ruta = sys.argv[1]
    tamanos = tamanos_en_exe(ruta)
    faltan = TAMANOS_ESPERADOS - tamanos
    if faltan:
        raise SystemExit(f"{ruta}: el icono no está incrustado completo; faltan tamaños {sorted(faltan)}")
    print(f"Icono incrustado en {ruta}: {sorted(tamanos)}")


if __name__ == "__main__":  # pragma: no cover
    main()
