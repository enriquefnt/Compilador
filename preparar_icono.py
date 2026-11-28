from pathlib import Path
from PIL import Image, ImageOps
from rembg import remove

INPUT_PATH = Path("C:/Users/enriq/Downloads/Gemini_Generated_Image_qgnj0rqgnj0rqgnj.jpg")
OUT_PNG = Path("C:/Local_web/Compilador/icono_limpio.png")
OUT_ICO = Path("C:/Local_web/Compilador/compilador_pdf.ico")

CANVAS_SIZE = 1024  # Lienzo cuadrado base antes de generar los tamaños del .ico
PADDING_RATIO = 0.08  # 8% de margen libre alrededor del ícono


def preparar_icono(
    input_path: Path = INPUT_PATH,
    out_png: Path = OUT_PNG,
    out_ico: Path = OUT_ICO,
    canvas_size: int = CANVAS_SIZE,
    padding_ratio: float = PADDING_RATIO,
) -> None:
    # 1. Leer imagen y quitar fondo (devuelve RGBA con transparencia real)
    raw_bytes = input_path.read_bytes()
    cutout_bytes = remove(raw_bytes)

    from io import BytesIO
    img = Image.open(BytesIO(cutout_bytes)).convert("RGBA")

    # 2. Recortar bounding box del contenido no transparente
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

    # 3. Escalar manteniendo proporción (sin estirar ni aplastar) dentro del área útil
    inner_size = int(canvas_size * (1 - 2 * padding_ratio))
    img_fitted = ImageOps.contain(img, (inner_size, inner_size), method=Image.Resampling.LANCZOS)

    # 4. Centrar en un lienzo cuadrado transparente
    square_canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    offset_x = (canvas_size - img_fitted.width) // 2
    offset_y = (canvas_size - img_fitted.height) // 2
    square_canvas.paste(img_fitted, (offset_x, offset_y), img_fitted)

    # Guardar PNG limpio y cuadrado
    square_canvas.save(out_png, format="PNG")

    # 5. Generar .ico con tamaños estándar de Windows
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    square_canvas.save(out_ico, format="ICO", sizes=ico_sizes)

    print(f"Listo: {out_png} ({canvas_size}x{canvas_size}) y {out_ico}")


if __name__ == "__main__":
    preparar_icono()