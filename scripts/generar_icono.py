"""Genera exportador_sap/recursos/icono.ico: dibujo propio (cuadrícula tipo hoja de cálculo + pórtico).

No copia logotipos de terceros. Es reproducible y solo hace falta para regenerar el icono (Pillow no
forma parte del .exe): ``python scripts/generar_icono.py``. El .ico generado se commitea.
"""

from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image, ImageDraw

TAMANOS = (16, 24, 32, 48, 64, 128, 256)
BASE = 1024  # se dibuja grande y se reduce: bordes suaves en todos los tamaños
SALIDA = Path(__file__).resolve().parent.parent / "exportador_sap" / "recursos" / "icono.ico"

VERDE_ARRIBA = (46, 158, 91)
VERDE_ABAJO = (22, 102, 58)
REJILLA = (150, 222, 176, 90)
ACERO = (242, 245, 247, 255)
CONTORNO = (15, 61, 36, 255)


def fondo() -> Image.Image:
    """Baldosa verde con gradiente y cuadrícula, con esquinas redondeadas."""
    gradiente = Image.new("RGBA", (BASE, BASE))
    dibujo = ImageDraw.Draw(gradiente)
    for y in range(BASE):
        t = y / (BASE - 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(VERDE_ARRIBA, VERDE_ABAJO))
        dibujo.line([(0, y), (BASE, y)], fill=color + (255,))

    rejilla = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    lineas = ImageDraw.Draw(rejilla)
    for pos in range(0, BASE + 1, 128):
        lineas.line([(pos, 0), (pos, BASE)], fill=REJILLA, width=6)
        lineas.line([(0, pos), (BASE, pos)], fill=REJILLA, width=6)
    gradiente.alpha_composite(rejilla)

    mascara = Image.new("L", (BASE, BASE), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([(0, 0), (BASE - 1, BASE - 1)], radius=190, fill=255)
    imagen = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    imagen.paste(gradiente, (0, 0), mascara)
    return imagen


def portico(imagen: Image.Image) -> None:
    """Pórtico de acero (estructura de SAP2000) sobre la cuadrícula."""
    dibujo = ImageDraw.Draw(imagen)
    pilares = [(270, 250, 350, 820), (674, 250, 754, 820)]
    for caja in pilares:
        dibujo.rounded_rectangle(caja, radius=18, fill=ACERO, outline=CONTORNO, width=14)
    dibujo.rounded_rectangle((270, 230, 754, 310), radius=18, fill=ACERO, outline=CONTORNO, width=14)
    for x in (310, 714):  # nudos
        dibujo.ellipse((x - 26, 270 - 26, x + 26, 270 + 26), fill=CONTORNO)
        dibujo.polygon([(x, 820), (x - 70, 900), (x + 70, 900)], fill=ACERO, outline=CONTORNO, width=10)
    dibujo.rounded_rectangle((220, 896, 804, 916), radius=8, fill=CONTORNO)  # suelo


def _entrada_bmp(imagen: Image.Image) -> bytes:
    """Imagen en formato DIB (BMP sin cabecera de archivo), como lo espera PyInstaller y Explorer.

    Pillow guarda el 256 comprimido en PNG; aquí todas las entradas van sin comprimir para que el icono
    se incruste completo en el .exe.
    """
    ancho, alto = imagen.size
    pixeles = imagen.convert("RGBA").tobytes()
    filas = bytearray()
    for y in range(alto - 1, -1, -1):  # DIB va de abajo arriba
        fila = pixeles[y * ancho * 4 : (y + 1) * ancho * 4]
        for i in range(0, len(fila), 4):
            r, g, b, a = fila[i : i + 4]
            filas += bytes((b, g, r, a))
    mascara_fila = ((ancho + 31) // 32) * 4  # máscara AND 1 bit, toda a cero: manda el canal alfa
    cabecera = struct.pack("<IiiHHIIiiII", 40, ancho, alto * 2, 1, 32, 0, len(filas), 0, 0, 0, 0)
    return cabecera + bytes(filas) + bytes(mascara_fila * alto)


def escribir_ico(imagen: Image.Image, ruta: Path, tamanos: tuple[int, ...] = TAMANOS) -> None:
    entradas = []
    for t in tamanos:
        datos = _entrada_bmp(imagen.resize((t, t), Image.Resampling.LANCZOS))
        entradas.append((t, datos))
    cabecera = struct.pack("<HHH", 0, 1, len(entradas))
    offset = 6 + 16 * len(entradas)
    directorio = b""
    cuerpo = b""
    for t, datos in entradas:
        ancho_byte = 0 if t >= 256 else t
        directorio += struct.pack("<BBBBHHII", ancho_byte, ancho_byte, 0, 0, 1, 32, len(datos), offset)
        cuerpo += datos
        offset += len(datos)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(cabecera + directorio + cuerpo)


def main() -> None:
    grande = fondo()
    portico(grande)
    final = grande.resize((256, 256), Image.Resampling.LANCZOS)
    escribir_ico(final, SALIDA)
    print(f"Creado {SALIDA}")


if __name__ == "__main__":
    main()
