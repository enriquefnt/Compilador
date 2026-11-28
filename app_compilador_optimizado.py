import os
import sys
import shutil
import tempfile
import subprocess
import logging
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

from PIL import Image
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from fpdf import FPDF
from PyPDF2 import PdfMerger, PdfReader, PdfWriter
from PyPDF2.errors import PdfReadError


APP_NAME = "Compilador de PDFs"
MAX_OUTPUT_SIZE_BYTES = 3 * 1024 * 1024
selected_mode = None
selected_files = []

# Registro detallado para poder diagnosticar fallos intermitentes.
LOG_DIR = Path.home() / "Documents" / "CompiladorPDF_logs"
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = Path(tempfile.gettempdir()) / "CompiladorPDF_logs"
    LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / "compilador_pdf.log"
logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8",
)


def log_exception(message):
    logging.exception(message)


def validate_pdf(pdf_path, expected_pages=None):
    """Comprueba que el PDF exista, tenga contenido y que todas sus páginas se lean."""
    path = Path(pdf_path)
    if not path.is_file():
        raise ValueError(f"No se creó el archivo: {path}")
    if path.stat().st_size < 20:
        raise ValueError(f"El archivo es demasiado pequeño para ser un PDF válido: {path}")

    with path.open("rb") as stream:
        header = stream.read(8)
    if b"%PDF-" not in header:
        raise ValueError(f"El archivo no tiene una cabecera PDF válida: {path}")

    reader = PdfReader(str(path), strict=False)
    if reader.is_encrypted:
        try:
            result = reader.decrypt("")
            if result == 0:
                raise ValueError(f"El PDF está cifrado con contraseña: {path}")
        except Exception as exc:
            raise ValueError(f"No se puede leer el PDF cifrado: {path}. {exc}") from exc

    page_count = len(reader.pages)
    if page_count < 1:
        raise ValueError(f"El PDF no contiene páginas: {path}")
    if expected_pages is not None and page_count != expected_pages:
        raise ValueError(
            f"El PDF tiene {page_count} páginas; se esperaban {expected_pages}: {path}"
        )

    # Fuerza la lectura de cada página para detectar daños que aparezcan al recorrerlas.
    for index, page in enumerate(reader.pages, start=1):
        try:
            _ = page.mediabox
            _ = page.get("/Resources")
        except Exception as exc:
            raise ValueError(f"No se pudo leer la página {index} de {path}: {exc}") from exc

    return page_count


def txt_to_pdf(text_path, pdf_path):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    with open(text_path, "r", encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            # FPDF clásico no admite todos los caracteres Unicode.
            safe_line = line.rstrip("\r\n").encode("latin-1", "replace").decode("latin-1")
            pdf.multi_cell(0, 10, safe_line)
    pdf.output(str(pdf_path))


def docx_to_pdf(docx_path, pdf_path):
    try:
        doc = Document(docx_path)
    except PermissionError as exc:
        raise PermissionError(
            f"No se pudo leer el documento Word '{docx_path}'. "
            "Comprueba que esté descargado de OneDrive, que no esté bloqueado "
            "por otra aplicación y que tengas permiso para abrirlo."
        ) from exc

    content = []
    for block in doc.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                content.append(text)
        elif isinstance(block, Table):
            for row in block.rows:
                cells = [cell.text.strip().replace("\n", " / ") for cell in row.cells]
                if any(cells):
                    content.append(" | ".join(cells))

    if not content:
        raise ValueError(
            f"El documento Word '{docx_path}' no contiene texto legible. "
            "Los documentos que solo contienen imágenes u objetos no se pueden "
            "convertir con el método actual."
        )

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    for text in content:
        safe_text = text.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 10, safe_text)
    pdf.output(str(pdf_path))


def image_to_pdf(image_path, pdf_path):
    with Image.open(image_path) as source:
        # Convertir a RGB evita errores con PNG transparentes, paletas y escala de grises.
        image = source.convert("RGB")
        try:
            image.save(str(pdf_path), "PDF", resolution=100.0)
        finally:
            image.close()


def clean_pdf(input_path, output_path):
    """Reescribe un PDF y valida el resultado. Devuelve True solo si es válido."""
    try:
        reader = PdfReader(str(input_path), strict=False)
        if reader.is_encrypted:
            try:
                if reader.decrypt("") == 0:
                    raise ValueError("PDF protegido por contraseña")
            except Exception as exc:
                raise ValueError(f"No se pudo descifrar: {exc}") from exc

        writer = PdfWriter()
        original_pages = len(reader.pages)
        if original_pages == 0:
            raise ValueError("El PDF no contiene páginas")
        for page in reader.pages:
            writer.add_page(page)

        with open(output_path, "wb") as out_stream:
            writer.write(out_stream)

        validate_pdf(output_path, expected_pages=original_pages)
        return True
    except Exception:
        logging.exception("No se pudo limpiar el PDF %s", input_path)
        try:
            Path(output_path).unlink(missing_ok=True)
        except OSError:
            pass
        return False


def get_ghostscript_path():
    if getattr(sys, "frozen", False):
        base_path = Path(sys.executable).resolve().parent
    else:
        base_path = Path(__file__).resolve().parent

    candidates = [
        base_path / "DistribucionApp" / "gs" / "gs10.05.1" / "bin" / "gswin64c.exe",
        base_path / "gs" / "gs10.05.1" / "bin" / "gswin64c.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    # Permite usar Ghostscript instalado en el PATH, si existe.
    executable = shutil.which("gswin64c") or shutil.which("gs")
    return Path(executable) if executable else None


def compress_pdf(input_path, output_path, compression_level="none"):
    """Comprime progresivamente hasta quedar bajo 3 MiB o informa que no fue posible."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    input_size = input_path.stat().st_size
    if input_size < MAX_OUTPUT_SIZE_BYTES:
        return str(input_path)

    gs_executable = get_ghostscript_path()
    if not gs_executable:
        raise RuntimeError(
            "El PDF supera 3 MiB y no se encontró Ghostscript para comprimirlo."
        )

    profiles = [
        ("ebook", "/ebook", []),
        ("screen", "/screen", []),
        (
            "screen_60dpi",
            "/screen",
            [
                "-dColorImageResolution=60",
                "-dGrayImageResolution=60",
                "-dAutoFilterColorImages=false",
                "-dColorImageFilter=/DCTEncode",
                "-dAutoFilterGrayImages=false",
                "-dGrayImageFilter=/DCTEncode",
                "-dJPEGQ=45",
            ],
        ),
        (
            "screen_40dpi",
            "/screen",
            [
                "-dColorImageResolution=40",
                "-dGrayImageResolution=40",
                "-dAutoFilterColorImages=false",
                "-dColorImageFilter=/DCTEncode",
                "-dAutoFilterGrayImages=false",
                "-dGrayImageFilter=/DCTEncode",
                "-dJPEGQ=25",
            ],
        ),
        (
            "screen_25dpi",
            "/screen",
            [
                "-dColorImageResolution=25",
                "-dGrayImageResolution=25",
                "-dAutoFilterColorImages=false",
                "-dColorImageFilter=/DCTEncode",
                "-dAutoFilterGrayImages=false",
                "-dGrayImageFilter=/DCTEncode",
                "-dJPEGQ=15",
            ],
        ),
    ]
    smallest_size = None
    expected_pages = validate_pdf(input_path)

    for profile_name, pdf_setting, extra_args in profiles:
        keep_output = False
        try:
            output_path.unlink(missing_ok=True)
            args = [
                str(gs_executable),
                "-sDEVICE=pdfwrite",
                "-dCompatibilityLevel=1.4",
                f"-dPDFSETTINGS={pdf_setting}",
                *extra_args,
                "-dNOPAUSE",
                "-dQUIET",
                "-dBATCH",
                "-dSAFER",
                f"-sOutputFile={output_path}",
                str(input_path),
            ]
            result = subprocess.run(
                args,
                check=False,
                capture_output=True,
                text=True,
                timeout=300,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode != 0:
                logging.error(
                    "Ghostscript (%s) falló (código %s). stderr=%s stdout=%s",
                    profile_name, result.returncode,
                    result.stderr[-3000:], result.stdout[-3000:]
                )
                continue

            validate_pdf(output_path, expected_pages=expected_pages)
            output_size = output_path.stat().st_size
            smallest_size = (
                output_size if smallest_size is None
                else min(smallest_size, output_size)
            )
            logging.info(
                "Perfil %s: %s bytes -> %s bytes",
                profile_name, input_size, output_size
            )
            if output_size < MAX_OUTPUT_SIZE_BYTES:
                keep_output = True
                return str(output_path)
        except Exception:
            logging.exception(
                "Falló o no pasó la validación el perfil %s para %s",
                profile_name, input_path
            )
        finally:
            if not keep_output:
                output_path.unlink(missing_ok=True)

    raise RuntimeError(
        "No se pudo comprimir el PDF por debajo de 3 MiB. "
        f"El archivo original ocupa {input_size / (1024 * 1024):.2f} MiB"
        + (
            f" y el resultado más pequeño fue de "
            f"{smallest_size / (1024 * 1024):.2f} MiB."
            if smallest_size is not None
            else ". Ghostscript no pudo generar un PDF comprimido válido."
        )
    )


def compression_level_for(size_bytes):
    if size_bytes < MAX_OUTPUT_SIZE_BYTES:
        return "none"
    return "ebook"


def is_previous_output(filename):
    """Evita incorporar productos generados por la propia aplicación."""
    lower = filename.lower()
    return (
        (lower.startswith("1_") and lower.endswith("_unido.pdf"))
        or lower.endswith("_unido_comprimido.pdf")
        or lower.startswith("documentos_unidos_")
        or lower.startswith("temp_output")
        or lower.startswith("temp_compressed")
    )


def append_inputs_to_merger(input_items, temp_dir, merger):
    """Procesa las entradas en orden y devuelve el total de páginas incorporadas."""
    pages_added = 0
    successful_files = 0
    failed_files = []

    for index, input_path in enumerate(input_items, start=1):
        path = Path(input_path)
        if not path.is_file():
            logging.warning("Se omite una ruta que no es archivo: %s", path)
            continue

        ext = path.suffix.lower()
        intermediate = Path(temp_dir) / f"entrada_{index:05d}.pdf"
        try:
            if ext == ".pdf":
                logging.info("Validando/limpiando PDF: %s", path)
                if not clean_pdf(path, intermediate):
                    logging.error("Se omite PDF no legible: %s", path)
                    continue
            elif ext in {".png", ".jpg", ".jpeg"}:
                image_to_pdf(path, intermediate)
                validate_pdf(intermediate)
            elif ext == ".txt":
                txt_to_pdf(path, intermediate)
                validate_pdf(intermediate)
            elif ext == ".docx":
                docx_to_pdf(path, intermediate)
                validate_pdf(intermediate)
            else:
                logging.info("Extensión no soportada; se omite: %s", path)
                continue

            page_count = validate_pdf(intermediate)
            merger.append(str(intermediate))
            pages_added += page_count
            successful_files += 1
            logging.info("Añadido %s (%s páginas)", path, page_count)
        except Exception as exc:
            logging.exception("Error procesando %s", path)
            if ext == ".docx":
                raise ValueError(
                    f"No se pudo compilar el documento Word '{path}': {exc}"
                ) from exc
            failed_files.append(f"{path.name}: {exc}")
            try:
                intermediate.unlink(missing_ok=True)
            except OSError:
                pass

    if pages_added == 0:
        details = (
            "\n\nDetalles de los archivos:\n- " + "\n- ".join(failed_files)
            if failed_files
            else ""
        )
        raise ValueError(
            "No se pudo incorporar ningún archivo válido. "
            "Revisá el registro de errores para conocer los motivos."
            + details
        )

    logging.info(
        "Entradas incorporadas: %s; páginas totales: %s",
        successful_files, pages_added
    )
    return pages_added


def build_pdf(input_items, work_dir):
    """Construye y valida un PDF en una carpeta de trabajo aislada."""
    work_dir = Path(work_dir)
    merged_path = work_dir / "compilado_sin_comprimir.pdf"
    compressed_path = work_dir / "compilado_comprimido.pdf"
    merger = PdfMerger()
    try:
        expected_pages = append_inputs_to_merger(input_items, work_dir, merger)
        with merged_path.open("wb") as stream:
            merger.write(stream)
        merger.close()

        validate_pdf(merged_path, expected_pages=expected_pages)
        logging.info("PDF unido validado: %s (%s páginas)", merged_path, expected_pages)

        level = compression_level_for(merged_path.stat().st_size)
        final_candidate = compress_pdf(merged_path, compressed_path, level)
        # La compresión solo se acepta si pasa validación y mantiene el número de páginas.
        validate_pdf(final_candidate, expected_pages=expected_pages)
        return Path(final_candidate)
    except Exception:
        logging.exception("Falló la generación del PDF")
        try:
            merger.close()
        except Exception:
            pass
        raise


def atomic_copy(source_path, destination_path):
    """Copia a un archivo temporal en destino y reemplaza solo tras validar."""
    source_path = Path(source_path)
    destination_path = Path(destination_path)
    destination_path.parent.mkdir(parents=True, exist_ok=True)

    expected_pages = validate_pdf(source_path)
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{destination_path.stem}_", suffix=".tmp.pdf",
        dir=str(destination_path.parent)
    )
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        shutil.copy2(source_path, temp_path)
        validate_pdf(temp_path, expected_pages=expected_pages)
        os.replace(temp_path, destination_path)
        validate_pdf(destination_path, expected_pages=expected_pages)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def get_downloads_dir():
    downloads = Path.home() / "Downloads"
    if downloads.is_dir():
        return downloads
    # En Windows puede existir una carpeta Descargas localizada.
    localized = Path.home() / "Descargas"
    if localized.is_dir():
        return localized
    downloads.mkdir(parents=True, exist_ok=True)
    return downloads


def get_help_path():
    if getattr(sys, "frozen", False):
        base_path = Path(sys.executable).resolve().parent
    else:
        base_path = Path(__file__).resolve().parent

    candidates = [base_path / "ayuda.pdf", base_path / "DistribucionApp" / "ayuda.pdf"]
    return next((path for path in candidates if path.is_file()), None)


def open_help():
    help_path = get_help_path()
    if help_path is None:
        messagebox.showerror(
            "Ayuda no encontrada",
            "No se encontró el archivo ayuda.pdf junto a la aplicación.",
        )
        return

    try:
        os.startfile(str(help_path))
    except OSError:
        logging.exception("No se pudo abrir el archivo de ayuda: %s", help_path)
        messagebox.showerror(
            "No se pudo abrir la ayuda",
            f"Windows no pudo abrir el archivo:\n{help_path}",
        )


def compile_pdfs_in_directory(directory):
    directory = Path(directory).resolve()
    if not directory.is_dir():
        raise ValueError(f"La carpeta no existe: {directory}")

    inputs = []
    for path in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
        if not path.is_file() or is_previous_output(path.name):
            continue
        if path.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".docx"}:
            inputs.append(path)

    if not inputs:
        raise ValueError("No se encontraron archivos compatibles en la carpeta.")

    with tempfile.TemporaryDirectory(prefix="temp_pdfs_compilador_") as temp_dir:
        final_candidate = build_pdf(inputs, temp_dir)
        dir_name = directory.name or "Documentos"
        destination = get_downloads_dir() / f"1_{dir_name}_UNIDO.pdf"
        atomic_copy(final_candidate, destination)

    logging.info("Compilación por carpeta terminada: %s", destination)
    return str(destination)


def compile_pdfs_from_files(files):
    if not files:
        raise ValueError("No hay archivos seleccionados.")

    with tempfile.TemporaryDirectory(prefix="temp_pdfs_compilador_") as temp_dir:
        final_candidate = build_pdf([Path(f) for f in files], temp_dir)
        downloads = get_downloads_dir()
        base_name = "Documentos_UNIDOS"
        index = 1
        while True:
            destination = downloads / f"{base_name}_{index}.pdf"
            if not destination.exists():
                break
            index += 1
        atomic_copy(final_candidate, destination)

    logging.info("Compilación por selección terminada: %s", destination)
    return str(destination)


def select_files():
    global selected_files, selected_mode
    selected = filedialog.askopenfilenames(
        title="Selecciona los archivos a compilar",
        filetypes=[
            ("Archivos compatibles", "*.pdf *.txt *.docx *.png *.jpg *.jpeg"),
            ("Archivos PDF", "*.pdf"),
            ("Archivos de texto", "*.txt"),
            ("Archivos Word", "*.docx"),
            ("Imágenes", "*.png *.jpg *.jpeg"),
            ("Todos los archivos", "*.*"),
        ],
    )
    if selected:
        selected_files = list(selected)
        entry_dir.delete(0, tk.END)
        entry_dir.insert(0, f"{len(selected_files)} archivos seleccionados")
        selected_mode = "files"


def select_directory():
    global selected_mode
    folder = filedialog.askdirectory(title="Selecciona la carpeta de origen")
    if folder:
        entry_dir.delete(0, tk.END)
        entry_dir.insert(0, folder)
        selected_mode = "folder"


def run_compilation():
    global selected_mode, selected_files
    input_value = entry_dir.get().strip()
    if not input_value:
        messagebox.showerror("Error", "Selecciona una carpeta o archivos válidos.")
        return

    btn_compile.config(state=tk.DISABLED)
    root.update_idletasks()
    try:
        logging.info("Inicio de compilación. Modo=%s", selected_mode)
        if selected_mode == "folder":
            output_path = compile_pdfs_in_directory(input_value)
        elif selected_mode == "files":
            if not selected_files:
                raise ValueError("No hay archivos seleccionados.")
            output_path = compile_pdfs_from_files(selected_files)
        else:
            raise ValueError("Selecciona una carpeta o archivos antes de compilar.")

        pages = validate_pdf(output_path)
        messagebox.showinfo(
            "Compilación terminada",
            f"PDF generado y validado correctamente.\n\n"
            f"Archivo: {output_path}\nPáginas: {pages}\n\n"
            f"Registro de diagnóstico:\n{LOG_FILE}",
        )
        try:
            os.startfile(output_path)
        except Exception:
            logging.exception("El PDF se generó, pero Windows no pudo abrirlo automáticamente.")
    except Exception as exc:
        logging.exception("Error general en la compilación")
        messagebox.showerror(
            "Error de compilación",
            f"No se pudo completar la compilación:\n\n{exc}\n\n"
            f"Consultá el registro para más detalles:\n{LOG_FILE}",
        )
    finally:
        btn_compile.config(state=tk.NORMAL)


root = tk.Tk()
root.title(APP_NAME)
root.geometry("680x190")
root.resizable(False, False)

label = tk.Label(root, text="Selecciona la carpeta o los archivos que querés compilar:")
label.pack(pady=10)

frame = tk.Frame(root)
frame.pack(pady=5, padx=10, fill="x")

entry_dir = tk.Entry(frame, width=55)
entry_dir.pack(side=tk.LEFT, fill="x", expand=True)

btn_browse_folder = tk.Button(frame, text="Seleccionar carpeta", command=select_directory)
btn_browse_folder.pack(side=tk.LEFT, padx=5)

btn_browse_files = tk.Button(frame, text="Seleccionar archivos", command=select_files)
btn_browse_files.pack(side=tk.LEFT, padx=5)

action_frame = tk.Frame(root)
action_frame.pack(pady=12)

btn_compile = tk.Button(action_frame, text="Compilar PDF", command=run_compilation, width=22)
btn_compile.pack(side=tk.LEFT, padx=5)

btn_help = tk.Button(action_frame, text="Ayuda", command=open_help, width=12)
btn_help.pack(side=tk.LEFT, padx=5)

root.mainloop()
