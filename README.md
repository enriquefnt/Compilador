# Compilador
app para compilar archivos para el CAD

Los archivos DOCX se convierten a partir del texto de sus párrafos y tablas.
Las imágenes y otros objetos incrustados no se convierten.

## Reconstruir el ejecutable

El archivo `app_compilador.spec` utiliza `app_compilador_optimizado.py`.
Instalar primero las dependencias de Python y, desde la carpeta del proyecto,
ejecutar:

```powershell
py -m pip install -r requirements.txt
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

El script `CompiladorPDF.nsi` crea el instalador en
`DistribucionApp\CompiladorPDF_Instalador.exe`. Incluye la aplicación,
`ayuda.pdf`, el icono `compilador_pdf.ico` y Ghostscript. Solicita privilegios
de administrador para instalar en `C:\Program Files\CompiladorPDF`.
El asistente ofrece la opción `Agregar icono al escritorio`, seleccionada por
defecto, y al terminar ofrece `Ver ayuda`, también seleccionada por defecto.
La aplicación tiene además un botón `Ayuda` para abrir `ayuda.pdf`.

Con NSIS 3 instalado, ejecutar desde la carpeta del proyecto:

```powershell
makensis.exe CompiladorPDF.nsi
```

El instalador crea solo el acceso directo al programa en el escritorio, si se
mantiene seleccionada esa opción; no crea un acceso directo a la carpeta.
También agrega accesos para iniciar y desinstalar la aplicación en el menú
Inicio y la registra en la lista de aplicaciones de Windows.
