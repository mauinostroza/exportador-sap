# Exportador SAP2000 → Excel

Programa portable (`ExportadorSAP.exe`) que lee un modelo abierto en SAP2000 y genera un Excel por módulo.
Ese Excel es el que importa la web del Workbench («Importar desde Excel»).

## Uso

1. Abre el modelo en SAP2000, guárdalo y ejecuta el análisis.
2. Descarga `ExportadorSAP.zip` desde [Releases](../../releases), descomprímelo y ejecuta `ExportadorSAP.exe`.
3. Marca los módulos y pulsa «Generar Excel». Se abre una ventana para elegir casos de carga y combinaciones (los modales vienen desmarcados); la misma elección vale para todos los Excel.
4. El Excel se crea en `EW_Excel`, junto al archivo `.sdb`, con el nombre «<modelo> - <módulo>.xlsx».

Para Element Forces - Frames se exportan solo las barras seleccionadas (todas si no hay selección).
El programa fuerza unidades tonf y m y escribe la fila de unidades en cada hoja.

## Desarrollo

- `exportador_sap/`: núcleo (COM, lectura de tablas, escritura de Excel) y ventana (tkinter).
- `exportador_sap/catalogo_modulos.json`: catálogo módulo → tablas. Es una copia del que usa la web del Workbench
  (`web/src/comun/excelSap/catalogo_modulos.json`). Se actualiza desde ahí, no a mano.
- `bridge/viewer/sap2000/reader_utils.py`: lector de tablas de SAP2000, recortado del que usa el puente (solo lo que usa el exportador).
- `exportador_sap/recursos/icono.ico`: icono del .exe y de la ventana. Se genera con `python scripts/generar_icono.py`
  (requiere Pillow, solo en local; no entra en el build del .exe). El .ico generado va commiteado.
- Pruebas: `python -m pytest -q --noconftest tests/test_exportador_sap.py tests/test_icono_y_conexion.py` (sin SAP2000; Windows no es necesario).
- Compilación: `scripts\build_exportador.ps1` en Windows con Python 3.12, o la acción «Build Exportador SAP2000»
  (manual). La acción publica `ExportadorSAP.zip` y `SHA256SUMS-exportador.txt` como release `exportador-vN`.

Repositorio privado. Requiere SAP2000 instalado y con licencia para la lectura por COM.

## Compilación reproducible

`requirements-build.txt` fija versiones y hashes (se instala con `--require-hashes`). Para actualizarlo, edita
`requirements-build.in` y ejecuta `uv pip compile --python-platform windows --python-version 3.12 --generate-hashes
requirements-build.in -o requirements-build.txt`. El workflow compila con `contents: read` y solo el trabajo de
publicación tiene `contents: write`.
