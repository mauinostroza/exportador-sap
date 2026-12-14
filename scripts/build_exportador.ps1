param(
    [string]$Python = "py -3.12"
)
# Compila ExportadorSAP.exe (un solo archivo, sin consola) y lo empaqueta en ExportadorSAP.zip.
# Debe ejecutarse en Windows con Python 3.12.
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot ".."))
Set-Location $repo

function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments
    )
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Proceso falló ($LASTEXITCODE): $FilePath $($Arguments -join ' ')"
    }
}

Invoke-Native cmd.exe /c "$Python -m venv .exportador-venv"
$venvPython = Join-Path $repo ".exportador-venv\Scripts\python.exe"
Invoke-Native $venvPython -c "import sys; assert sys.version_info[:2] == (3, 12), f'Requiere Python 3.12, se encontró {sys.version}'"
# Versiones y hashes fijados en requirements-build.txt (se regenera desde requirements-build.in).
Invoke-Native $venvPython -m pip install --require-hashes --no-deps -r requirements-build.txt

# Antes de compilar: el núcleo debe pasar sus pruebas.
Invoke-Native $venvPython -m pytest -q --noconftest tests\test_exportador_sap.py

$catalogo = "exportador_sap\catalogo_modulos.json"
if (-not (Test-Path $catalogo)) { throw "Falta $catalogo" }
# El icono es un .ico ya generado y commiteado (scripts/generar_icono.py): no se genera aquí.
# Ruta absoluta: PyInstaller la resuelve mejor así y el icono queda incrustado en el .exe (RT_GROUP_ICON).
$icono = (Resolve-Path "exportador_sap\recursos\icono.ico").Path

Invoke-Native $venvPython -m PyInstaller --noconfirm --clean --onefile --windowed --paths . `
    --name ExportadorSAP --distpath exportador_dist --workpath exportador_build `
    --add-data "$catalogo;." `
    --add-data "$icono;." --icon $icono `
    --hidden-import win32com.client.dynamic --hidden-import pythoncom --hidden-import openpyxl `
    --hidden-import bridge.viewer.sap2000.reader_utils `
    exportador_sap\main.py

$exe = Join-Path $repo "exportador_dist\ExportadorSAP.exe"
if (-not (Test-Path $exe -PathType Leaf)) { throw "No se generó $exe." }
# El icono debe ir dentro del .exe (si no, el Explorador muestra el genérico aunque la ventana tenga el suyo).
Invoke-Native $venvPython scripts\verificar_icono_exe.py $exe
if (Test-Path (Join-Path $repo "exportador_dist\_internal")) { throw "Debe ser un solo .exe, sin carpeta _internal." }

$dir = "exportador_zip"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $dir
New-Item -ItemType Directory -Force $dir | Out-Null
Copy-Item -Force $exe (Join-Path $dir "ExportadorSAP.exe")
$leeme = @"
Exportador SAP2000 -> Excel
===========================
1. Abre tu modelo en SAP2000 (guardado y analizado).
2. Ejecuta ExportadorSAP.exe, marca los módulos que vas a usar y pulsa «Generar Excel». Elige casos y combinaciones en la ventana que aparece y pulsa «Exportar». Si abriste SAP2000 o cambiaste de modelo después, pulsa «Actualizar conexión».
3. Se crea un Excel por módulo en la carpeta EW_Excel junto al modelo (.sdb), con el nombre «<modelo> - <módulo>.xlsx».
4. En el Workbench, abre el módulo y pulsa «Importar desde Excel».

Para Element Forces - Frames se exportan solo las barras seleccionadas en SAP2000 (todas si no hay selección).
El programa lee en tonf y m (las de la web) y deja las unidades de SAP2000 como estaban. Cada Excel lleva la fila de unidades, así que la web lo entiende sin ambigüedad.
Si el Explorador de Windows muestra todavía el icono antiguo, es la caché de iconos: copia ExportadorSAP.exe a otra carpeta o renómbralo.
Windows puede avisar con SmartScreen la primera vez (el programa no está firmado): «Más información» > «Ejecutar de todas formas».
"@
Set-Content -Path (Join-Path $dir "README.txt") -Value $leeme -Encoding UTF8
Compress-Archive -Path (Join-Path $dir "*") -DestinationPath ExportadorSAP.zip -Force
(Get-FileHash ExportadorSAP.zip -Algorithm SHA256).Hash + "  ExportadorSAP.zip" | Set-Content SHA256SUMS-exportador.txt
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $dir
Write-Host "Creado $repo\ExportadorSAP.zip"
