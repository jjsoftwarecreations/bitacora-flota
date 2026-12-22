"""Reduce las fotos antes de guardarlas, para que la base no crezca de más."""

from io import BytesIO

from PIL import Image, ImageOps


def reducir(contenido, lado=1400):
    """Devuelve un JPEG derecho y de tamaño razonable. Lanza ValueError si no es una imagen."""
    try:
        imagen = ImageOps.exif_transpose(Image.open(BytesIO(contenido)))  # las del celular suelen venir giradas
        imagen.thumbnail((lado, lado))
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError("El archivo no es una imagen que se pueda abrir.") from error
    if imagen.mode in ("RGBA", "LA", "P"):  # el JPEG no guarda transparencia: se pone fondo blanco
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGBA", imagen.size, "white")
        fondo.alpha_composite(imagen)
        imagen = fondo
    salida = BytesIO()
    imagen.convert("RGB").save(salida, "JPEG", quality=85)  # al convertir se pierden también los datos del GPS de la foto
    return salida.getvalue()
