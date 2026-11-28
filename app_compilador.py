import sys
import os
import subprocess
import time
import shutil
import tempfile  # Para crear carpeta temporal estándar
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from fpdf import FPDF
from PyPDF2 import PdfMerger, PdfReader, PdfWriter
from PyPDF2.errors import PdfReadError
from pathlib import Path  # Para manejo seguro de rutas

# Variables globales para modo y archivos seleccionados
selected_mode = None
selected_files = []
MAX_OUTPUT_SIZE_BYTES = 3 * 1024 * 1024


def txt_to_pdf(text_path, pdf_path):
    """Convierte un archivo de texto a PDF."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Arial", size=12)
    with open(text_path, "r", encoding="utf-8") as f:
        for line in f:
            pdf.multi_cell(0, 10, line)
    pdf.output(pdf_path)


def docx_to_pdf(docx_path, pdf_path):
    """Convierte un archivo DOCX a PDF."""
    doc = Document(docx_path)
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
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Arial", size=12)
    for text in content:
        safe_text = text.encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 10, safe_text)
    pdf.output(pdf_path)


def image_to_pdf(image_path, pdf_path):
    """Convierte una imagen a PDF."""
    image = Image.open(image_path)
    if image.mode == "RGBA":
        image = image.convert("RGB")
    image.save(pdf_path, "PDF", resolution=100.0)


def clean_pdf(input_path, output_path):
    """
    Limpia un PDF para evitar errores de lectura.
    Devuelve True si se pudo limpiar, False si el PDF está corrupto.
    """
    try:
        reader = PdfReader(input_path)
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.add_metadata({})
        with open(output_path, "wb") as f_out:
            writer.write(f_out)
        return True
    except PdfReadError as e:
        print(f"Error leyendo el PDF {input_path}: {e}. Saltando este archivo.")
        return False


def compress_pdf(input_path, output_path, compression_level="none"):
    """Comprime progresivamente hasta quedar bajo 3 MiB o informa que no fue posible."""
    input_size = os.path.getsize(input_path)
    if input_size < MAX_OUTPUT_SIZE_BYTES:
        return input_path

    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))

    gs_executable = os.path.join(base_path,"DistribucionApp", "gs", "gs10.05.1", "bin", "gswin64c.exe")
    if not os.path.isfile(gs_executable):
        raise RuntimeError(
            "El PDF supera 3 MiB y no se encontró Ghostscript para comprimirlo."
        )

    profiles = [
        ("ebook", "/ebook", []),
        ("screen", "/screen", []),
        ("screen_60dpi", "/screen", [
            "-dColorImageResolution=60", "-dGrayImageResolution=60",
            "-dAutoFilterColorImages=false", "-dColorImageFilter=/DCTEncode",
            "-dAutoFilterGrayImages=false", "-dGrayImageFilter=/DCTEncode",
            "-dJPEGQ=45",
        ]),
        ("screen_40dpi", "/screen", [
            "-dColorImageResolution=40", "-dGrayImageResolution=40",
            "-dAutoFilterColorImages=false", "-dColorImageFilter=/DCTEncode",
            "-dAutoFilterGrayImages=false", "-dGrayImageFilter=/DCTEncode",
            "-dJPEGQ=25",
        ]),
        ("screen_25dpi", "/screen", [
            "-dColorImageResolution=25", "-dGrayImageResolution=25",
            "-dAutoFilterColorImages=false", "-dColorImageFilter=/DCTEncode",
            "-dAutoFilterGrayImages=false", "-dGrayImageFilter=/DCTEncode",
            "-dJPEGQ=15",
        ]),
    ]
    smallest_size = None
    expected_pages = len(PdfReader(input_path, strict=False).pages)

    for profile_name, pdf_setting, extra_args in profiles:
        keep_output = False
        try:
            if os.path.exists(output_path):
                os.remove(output_path)
            args = [
                gs_executable,
                "-sDEVICE=pdfwrite",
                "-dCompatibilityLevel=1.4",
                f"-dPDFSETTINGS={pdf_setting}",
                *extra_args,
                "-dNOPAUSE",
                "-dQUIET",
                "-dBATCH",
                "-dSAFER",
                f"-sOutputFile={output_path}",
                input_path,
            ]
            result = subprocess.run(
                args, check=False, capture_output=True, text=True, timeout=300
            )
            if result.returncode != 0:
                print(
                    f"Ghostscript ({profile_name}) falló: "
                    f"{result.stderr[-3000:]}"
                )
                continue

            output_pages = len(PdfReader(output_path, strict=False).pages)
            if output_pages != expected_pages:
                raise ValueError(
                    f"El perfil {profile_name} cambió la cantidad de páginas."
                )
            output_size = os.path.getsize(output_path)
            smallest_size = (
                output_size if smallest_size is None
                else min(smallest_size, output_size)
            )
            print(
                f"Perfil {profile_name}: {input_size} -> {output_size} bytes"
            )
            if output_size < MAX_OUTPUT_SIZE_BYTES:
                keep_output = True
                return output_path
        except Exception as e:
            print(f"Falló el perfil {profile_name}: {e}")
        finally:
            if not keep_output and os.path.exists(output_path):
                os.remove(output_path)

    smallest_message = (
        f" El resultado más pequeño fue de "
        f"{smallest_size / (1024 * 1024):.2f} MiB."
        if smallest_size is not None
        else " Ghostscript no pudo generar un PDF comprimido válido."
    )
    raise RuntimeError(
        "No se pudo comprimir el PDF por debajo de 3 MiB."
        f" El archivo original ocupa {input_size / (1024 * 1024):.2f} MiB."
        + smallest_message
    )


def compile_pdfs_in_directory(directory):
    """
    Compila y une PDFs a partir de todos los archivos en un directorio.
    Usa una carpeta temporal estándar para archivos intermedios.
    """
    temp_dir = tempfile.mkdtemp(prefix="temp_pdfs_compilador_")
    print(f"Carpeta temporal creada para directorio: {temp_dir}")

    merger = PdfMerger()

    for filename in sorted(os.listdir(directory)):
        filepath = os.path.join(directory, filename)
        name, ext = os.path.splitext(filename)
        ext = ext.lower()

        try:
            if ext == ".pdf":
                temp_pdf = os.path.join(temp_dir, f"{name}_clean.pdf")
                print(f"Limpiando PDF: {filepath} -> {temp_pdf}")
                if clean_pdf(filepath, temp_pdf):
                    merger.append(temp_pdf)
                else:
                    print(f"Saltando PDF corrupto: {filepath}")
            elif ext in [".png", ".jpg", ".jpeg"]:
                temp_pdf = os.path.join(temp_dir, f"{name}_temp.pdf")
                print(f"Convirtiendo imagen a PDF: {filepath} -> {temp_pdf}")
                image_to_pdf(filepath, temp_pdf)
                merger.append(temp_pdf)
            elif ext == ".txt":
                temp_pdf = os.path.join(temp_dir, f"{name}_temp.pdf")
                print(f"Convirtiendo txt a PDF: {filepath} -> {temp_pdf}")
                txt_to_pdf(filepath, temp_pdf)
                merger.append(temp_pdf)
            elif ext == ".docx":
                temp_pdf = os.path.join(temp_dir, f"{name}_temp.pdf")
                print(f"Convirtiendo docx a PDF: {filepath} -> {temp_pdf}")
                docx_to_pdf(filepath, temp_pdf)
                merger.append(temp_pdf)
            else:
                print(f"Extensión no soportada: {ext}, archivo: {filepath}")
        except Exception as e:
            print(f"Error procesando {filepath}: {e}. Saltando este archivo.")

    dir_name = os.path.basename(os.path.normpath(directory))
    output_pdf = os.path.join(directory, f"1_{dir_name}_UNIDO.pdf")
    print(f"Archivo PDF final: {output_pdf}")

    if len(merger.pages) > 0:
        merger.write(output_pdf)
        merger.close()
    else:
        merger.close()
        shutil.rmtree(temp_dir)
        raise ValueError("No se encontraron archivos PDF válidos para compilar.")

    size_bytes = os.path.getsize(output_pdf)
    print(f"Tamaño archivo final: {size_bytes} bytes")

    if size_bytes < MAX_OUTPUT_SIZE_BYTES:
        compression_level = "none"
    else:
        compression_level = "ebook"

    compressed_pdf = os.path.join(directory, f"{dir_name}_unido_comprimido.pdf")
    print(f"Archivo PDF comprimido: {compressed_pdf}")
    try:
        final_pdf = compress_pdf(
            output_pdf, compressed_pdf, compression_level=compression_level
        )
    except Exception:
        if os.path.exists(output_pdf):
            os.remove(output_pdf)
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    # Si se creó un archivo comprimido, reemplazamos el original y devolvemos la ruta correcta
    if final_pdf != output_pdf:
        os.replace(final_pdf, output_pdf)
        final_path = output_pdf
    else:
        final_path = output_pdf

    try:
        shutil.rmtree(temp_dir)
    except Exception as e:
        print(f"Error eliminando directorio temporal {temp_dir}: {e}")

    # Devolvemos la ruta del archivo final (comprimido o no)
    return final_path


def compile_pdfs_from_files(files):
    """
    Compila y une PDFs a partir de una lista de archivos específicos.
    Usa una carpeta temporal estándar para archivos intermedios.
    NOTA: No elimina la carpeta temporal aquí para evitar borrar el archivo final antes de moverlo.
    """
    temp_dir = tempfile.mkdtemp(prefix="temp_pdfs_compilador_")
    print(f"Carpeta temporal creada para archivos: {temp_dir}")

    merger = PdfMerger()

    for filepath in files:
        print(f"Procesando archivo: {filepath}")
        name, ext = os.path.splitext(os.path.basename(filepath))
        ext = ext.lower()

        try:
            if ext == ".pdf":
                temp_pdf = os.path.join(temp_dir, f"{name}_clean.pdf")
                print(f"Limpiando PDF: {filepath} -> {temp_pdf}")
                if clean_pdf(filepath, temp_pdf):
                    merger.append(temp_pdf)
                else:
                    print(f"Saltando PDF corrupto: {filepath}")
            elif ext in [".png", ".jpg", ".jpeg"]:
                temp_pdf = os.path.join(temp_dir, f"{name}_temp.pdf")
                print(f"Convirtiendo imagen a PDF: {filepath} -> {temp_pdf}")
                image_to_pdf(filepath, temp_pdf)
                merger.append(temp_pdf)
            elif ext == ".txt":
                temp_pdf = os.path.join(temp_dir, f"{name}_temp.pdf")
                print(f"Convirtiendo txt a PDF: {filepath} -> {temp_pdf}")
                txt_to_pdf(filepath, temp_pdf)
                merger.append(temp_pdf)
            elif ext == ".docx":
                temp_pdf = os.path.join(temp_dir, f"{name}_temp.pdf")
                print(f"Convirtiendo docx a PDF: {filepath} -> {temp_pdf}")
                docx_to_pdf(filepath, temp_pdf)
                merger.append(temp_pdf)
            else:
                print(f"Extensión no soportada: {ext}, archivo: {filepath}")
        except Exception as e:
            print(f"Error procesando {filepath}: {e}. Saltando este archivo.")

    output_pdf = os.path.join(temp_dir, "temp_output.pdf")
    print(f"Archivo PDF final temporal: {output_pdf}")

    if len(merger.pages) > 0:
        merger.write(output_pdf)
        merger.close()
    else:
        merger.close()
        # No eliminamos temp_dir aquí para evitar borrar el archivo final
        raise ValueError("No se encontraron archivos PDF válidos para compilar.")

    # Verificar que el archivo final existe antes de continuar
    if not os.path.exists(output_pdf):
        print(f"Error: archivo final no encontrado: {output_pdf}")
        # No eliminamos temp_dir aquí para evitar borrar el archivo final
        raise FileNotFoundError(f"Archivo final no encontrado: {output_pdf}")

    size_bytes = os.path.getsize(output_pdf)
    print(f"Tamaño archivo final: {size_bytes} bytes")

    if size_bytes < MAX_OUTPUT_SIZE_BYTES:
        compression_level = "none"
    else:
        compression_level = "ebook"

    compressed_pdf = os.path.join(temp_dir, "temp_compressed.pdf")
    print(f"Archivo PDF comprimido temporal: {compressed_pdf}")
    try:
        final_pdf = compress_pdf(
            output_pdf, compressed_pdf, compression_level=compression_level
        )
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    print(f"compress_pdf devolvió: {final_pdf}")
    print(f"¿Existe archivo final? {os.path.exists(final_pdf)}")

    # Si se creó un archivo comprimido, reemplazamos el original y devolvemos la ruta correcta
    if final_pdf != output_pdf:
        os.replace(final_pdf, output_pdf)
        final_path = output_pdf
    else:
        final_path = output_pdf

    # NO eliminamos temp_dir aquí para evitar borrar el archivo final
    # La eliminación se hará después de mover el archivo final en run_compilation

    # Devolvemos la ruta del archivo final y la carpeta temporal para eliminarla luego
    return final_path, temp_dir


def select_files():
    """
    Abre un diálogo para seleccionar múltiples archivos y guarda la lista globalmente.
    Muestra en el Entry la cantidad de archivos seleccionados.
    """
    global selected_files, selected_mode
    selected_files = filedialog.askopenfilenames(
        title="Selecciona los archivos a compilar",
        filetypes=[
            ("Todos los archivos", "*.*"),
            ("Archivos PDF", "*.pdf"),
            ("Archivos de texto", "*.txt"),
            ("Archivos Word", "*.docx"),
            ("Imágenes", "*.png;*.jpg;*.jpeg")
        ]
    )
    if selected_files:
        entry_dir.delete(0, tk.END)
        entry_dir.insert(0, f"{len(selected_files)} archivos seleccionados")
        selected_mode = "files"


def run_compilation():
    """
    Ejecuta la compilación según el modo seleccionado (carpeta o archivos).
    Mueve el PDF final a la carpeta Descargas con nombre adecuado. 
    Elimina la carpeta temporal solo después de mover el archivo final.
    """
    global selected_mode, selected_files
    input_value = entry_dir.get()
    if not input_value:
        messagebox.showerror("Error", "Por favor, selecciona una carpeta o archivos válidos.")
        return
    try:
        btn_compile.config(state=tk.DISABLED)
        if selected_mode == "folder":
            output_pdf = compile_pdfs_in_directory(input_value)
            downloads_path = os.path.join(os.path.expanduser("~"), "Downloads")
            dir_name = os.path.basename(os.path.normpath(input_value))
            output_pdf_dest = os.path.join(downloads_path, f"1_{dir_name}_UNIDO.pdf")
            if os.path.exists(output_pdf_dest):
                os.remove(output_pdf_dest)
            print(f"Moviendo archivo final de {output_pdf} a {output_pdf_dest}")
            if not os.path.exists(output_pdf):
                print(f"Error: archivo final no existe: {output_pdf}")
            else:
                shutil.move(output_pdf, output_pdf_dest)
            output_pdf = output_pdf_dest
        elif selected_mode == "files":
            if not selected_files:
                messagebox.showerror("Error", "No hay archivos seleccionados.")
                return
            # Ahora recibimos también la carpeta temporal para eliminarla después
            output_pdf, temp_dir = compile_pdfs_from_files(selected_files)
            downloads_path = os.path.join(os.path.expanduser("~"), "Downloads")
            base_name = "Documentos_UNIDOS"
            i = 1
            while True:
                candidate = os.path.join(downloads_path, f"{base_name}_{i}.pdf")
                if not os.path.exists(candidate):
                    output_pdf_dest = candidate
                    break
                i += 1
            print(f"Moviendo archivo final de {output_pdf} a {output_pdf_dest}")
            if not os.path.exists(output_pdf):
                print(f"Error: archivo final no existe: {output_pdf}")
            else:
                shutil.move(output_pdf, output_pdf_dest)
            # Eliminamos la carpeta temporal solo después de mover el archivo final
            try:
                shutil.rmtree(temp_dir)
            except Exception as e:
                print(f"Error eliminando directorio temporal {temp_dir}: {e}")
            output_pdf = output_pdf_dest
        else:
            messagebox.showerror("Error", "Modo de selección desconocido.")
            return

        messagebox.showinfo("Éxito", f"PDF generado:\n{output_pdf}")
        try:
            os.startfile(output_pdf)
        except Exception as e:
            print(f"No se pudo abrir el archivo: {e}")
    except Exception as e:
        messagebox.showerror("Error", f"Ocurrió un error:\n{e}")
    finally:
        btn_compile.config(state=tk.NORMAL)


root = tk.Tk()
root.title("Compilador de PDFs")
root.geometry("600x150")
root.resizable(False, False)

lbl = tk.Label(root, text="Selecciona el directorio con archivos a compilar:")
lbl.pack(pady=10)

frame = tk.Frame(root)
frame.pack(pady=5, padx=10, fill="x")

entry_dir = tk.Entry(frame, width=50)
entry_dir.pack(side=tk.LEFT, fill="x", expand=True)


def select_directory():
    """
    Abre un diálogo para seleccionar una carpeta y actualiza el Entry y modo.
    """
    global selected_mode
    folder_selected = filedialog.askdirectory()
    if folder_selected:
        entry_dir.delete(0, tk.END)
        entry_dir.insert(0, folder_selected)
        selected_mode = "folder"


btn_browse_folder = tk.Button(frame, text="Seleccionar Carpeta", command=select_directory)
btn_browse_folder.pack(side=tk.LEFT, padx=5)

btn_browse_files = tk.Button(frame, text="Seleccionar Archivos", command=select_files)
btn_browse_files.pack(side=tk.LEFT, padx=5)

btn_compile = tk.Button(root, text="Compilar PDFs", command=run_compilation, width=20)
btn_compile.pack(pady=15)

root.mainloop()
