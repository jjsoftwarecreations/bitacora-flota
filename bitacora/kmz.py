"""Exportación a KMZ, el formato de Google Earth: un KML comprimido."""

import zipfile
from datetime import timedelta
from xml.sax.saxutils import escape

COLORES = {"Alta": "ff2b39c0", "Media": "ff1a8ae6", "Baja": "ff5a9e2f"}  # KML los pide como transparencia-azul-verde-rojo
ICONO = "http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png"
CABECERA = ('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2" '
            'xmlns:gx="http://www.google.com/kml/ext/2.2"><Document>')


def _guardar(ruta, partes):
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr("doc.kml", "\n".join([CABECERA, *partes, "</Document></kml>"]))


def _carpeta(nombre, contenido, visible=True):
    return [f"<Folder><name>{escape(nombre)}</name><visibility>{int(visible)}</visibility>", *contenido, "</Folder>"]


def _punto(n, visible):
    detalle = escape(f"{n['fecha']}. {n['tipo']}, prioridad {n['prioridad'].lower()}. {n['descripcion']}")
    return (f"<Placemark><name>{escape(n['embarcacion'])}</name><visibility>{int(visible)}</visibility>"
            f"<styleUrl>#{n['prioridad']}</styleUrl><description>{detalle}</description>"
            f"<Point><coordinates>{n['lon']},{n['lat']}</coordinates></Point></Placemark>")


def exportar_novedades(novedades, ruta):
    """Guarda las novedades con ubicación en dos vistas: por tipo y por prioridad."""
    ubicadas = [n for n in novedades if n["lat"] is not None and n["lon"] is not None]
    partes = ["<name>Novedades de la flota</name>"]
    for prioridad, color in COLORES.items():
        partes.append(f'<Style id="{prioridad}"><IconStyle><color>{color}</color><scale>1.1</scale>'
                      f"<Icon><href>{ICONO}</href></Icon></IconStyle></Style>")
    for titulo, campo, visible in (("Por tipo", "tipo", True), ("Por prioridad", "prioridad", False)):
        grupos = []
        for valor in sorted({n[campo] for n in ubicadas}):
            grupos += _carpeta(valor, [_punto(n, visible) for n in ubicadas if n[campo] == valor], visible)
        partes += _carpeta(titulo, grupos, visible)
    _guardar(ruta, partes)
    return len(ubicadas)


def exportar_recorrido(nombre, puntos, ruta, diferencia_horaria=0):
    """Guarda la ruta como línea y como recorrido animado, en la hora local indicada."""
    desfase = f"{'-' if diferencia_horaria < 0 else '+'}{abs(diferencia_horaria):02d}:00"
    horas = [f"{p.hora + timedelta(hours=diferencia_horaria):%Y-%m-%dT%H:%M:%S}{desfase}" for p in puntos]
    linea = " ".join(f"{p.lon},{p.lat}" for p in puntos)
    _guardar(ruta, [
        f"<name>{escape(nombre)}</name>",
        '<Style id="ruta"><LineStyle><color>ff966218</color><width>4</width></LineStyle></Style>',
        "<Placemark><name>Ruta</name><styleUrl>#ruta</styleUrl><LineString><tessellate>1</tessellate>"
        f"<coordinates>{linea}</coordinates></LineString></Placemark>",
        "<Placemark><name>Recorrido animado</name><gx:Track>",
        *[f"<when>{h}</when>" for h in horas],
        *[f"<gx:coord>{p.lon} {p.lat} 0</gx:coord>" for p in puntos],
        "</gx:Track></Placemark>"])
