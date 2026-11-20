# Compilador
app para compilar archivos para el CAD

## Reconstruir el ejecutable

El archivo `app_compilador.spec` utiliza `app_compilador_optimizado.py`.
Desde la carpeta del proyecto, ejecutar:

```powershell
pyinstaller --clean --distpath DistribucionApp --workpath build app_compilador.spec
```

El ejecutable se generará en `DistribucionApp\app_compilador.exe`. Mantener la
carpeta `DistribucionApp\gs` junto al ejecutable para que la aplicación pueda
encontrar Ghostscript.

Para generar una copia que se pueda probar mientras `app_compilador.exe` sigue
abierto, usar:

```powershell
pyinstaller --clean --distpath DistribucionApp --workpath build app_compilador_sin_consola.spec
```

Esta variante genera `DistribucionApp\app_compilador_sin_consola.exe`.

## Crear el instalador para usuarios

El script `CompiladorPDF.nsi` crea un instalador por usuario en
`DistribucionApp\CompiladorPDF_Instalador.exe`. Incluye la aplicación,
`ayuda.pdf` y Ghostscript. No requiere privilegios de administrador ni escribe
claves en el registro. Al terminar, el asistente ofrece la casilla `Ver ayuda`
para abrir `ayuda.pdf`.

Con NSIS 3 instalado, ejecutar desde la carpeta del proyecto:

```powershell
makensis.exe CompiladorPDF.nsi
```

La aplicación se instala en `%LOCALAPPDATA%\Programs\CompiladorPDF`. El
instalador no agrega una opción de desinstalación; para quitarla, eliminar esa
carpeta y el acceso directo desde el menú Inicio.
