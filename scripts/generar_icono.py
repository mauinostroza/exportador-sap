"""Genera exportador_sap/recursos/icono.ico: dibujo propio (cuadrícula tipo hoja de cálculo + pórtico).

No copia logotipos de terceros. Es reproducible y solo hace falta para regenerar el icono (Pillow no
forma parte del .exe): ``python scripts/generar_icono.py``. El .ico generado se commitea.
"""

from __future__ import annotations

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


def main() -> None:
    grande = fondo()
    portico(grande)
    final = grande.resize((256, 256), Image.Resampling.LANCZOS)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    final.save(SALIDA, format="ICO", sizes=[(t, t) for t in TAMANOS])
    print(f"Creado {SALIDA}")


if __name__ == "__main__":
    main()
