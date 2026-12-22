"""Flota inventada, con fotos dibujadas y recorridos de ejemplo."""

import math
import random
from datetime import date, datetime, timedelta
from io import BytesIO

from PIL import Image, ImageDraw, ImageFilter

from .geo import escribir_recorrido, leer_recorrido

FLOTA = [  # nombre, matrícula, tipo, puerto, capacidad, estado, propietario, casco, notas
    ("Garza", "GN-0147", "Catamarán", "Puntarenas", 48, "Operativa", "Turismo Golfo Sur", "#1f6f8b",
     "Hace el paseo de las islas de viernes a domingo."),
    ("Marisol", "GN-0212", "Lancha", "Paquera", 12, "Operativa", "Cooperativa El Manglar", "#c8553d", "Traslados y buceo."),
    ("Don Eliseo", "GN-0098", "Pesquero", "Puntarenas", 8, "En mantenimiento", "Hermanos Cordero", "#2f5d50",
     "Cambio de bomba de agua en curso."),
    ("Luna Llena", "GN-0305", "Velero", "Tambor", 10, "Operativa", "Náutica Pacífica", "#33415c", ""),
    ("La Perla", "GN-0171", "Pesquero", "Paquera", 9, "Operativa", "Cooperativa El Manglar", "#8a5a44", ""),
    ("Viento Norte", "GN-0266", "Lancha", "Tambor", 14, "Fuera de servicio", "Náutica Pacífica", "#5b7553",
     "En espera de repuesto para el motor izquierdo."),
]
PUERTOS = {"Puntarenas": (9.972, -84.835), "Paquera": (9.832, -84.935), "Tambor": (9.722, -85.012)}
DESTINOS = {"Isla Tortuga": (9.772, -84.893), "Isla San Lucas": (9.938, -84.902), "Isla Cedros": (9.848, -84.880)}
PERSONAS = [  # nombre, documento, cargo, días que le quedan a la licencia
    ("Rosa Alfaro", "P-1041", "Patrón", 210), ("Emilio Quesada", "P-1077", "Patrón", 24),
    ("Tania Brenes", "P-1102", "Marinero", 400), ("Hugo Salas", "P-1123", "Maquinista", -12),
    ("Nadia Coto", "P-1150", "Guía", 330), ("Félix Umaña", "P-1161", "Marinero", 95),
    ("Irma Solano", "P-1188", "Cocinero", 520), ("Raúl Montero", "P-1204", "Marinero", 610),
]
NOVEDADES = [  # embarcación, días atrás, tipo, prioridad, texto, ubicación, días que tardó en resolverse
    (2, 6, "Avería", "Alta", "Fuga en la bomba de agua del motor. No sale hasta cambiarla.", "Puntarenas", None),
    (5, 19, "Avería", "Alta", "El motor izquierdo se apaga en baja. Se pidió el repuesto.", "Tambor", None),
    (0, 3, "Combustible", "Media", "Consumo más alto de lo normal en el último paseo.", "Isla San Lucas", None),
    (1, 9, "Avería", "Baja", "Luz de popa intermitente.", "Isla Cedros", None),
    (3, 2, "Clima", "Media", "Regreso anticipado por viento fuerte.", "Isla Tortuga", None),
    (4, 15, "Otro", "Baja", "Falta reponer dos chalecos.", None, None),
    (0, 41, "Avería", "Media", "Cambio de la batería de servicio.", "Puntarenas", 4),
    (1, 58, "Clima", "Baja", "Salida pospuesta por lluvia.", "Paquera", 1),
]
DOCUMENTOS = [  # embarcación, documento, número, días para que venza
    (0, "Seguro", "S-88213", 38), (0, "Permiso de navegación", "PN-2041", 290), (1, "Certificado de inspección", "CI-733", -5),
    (3, "Seguro", "S-90417", 12), (4, "Permiso de navegación", "PN-1980", 170),
]


def foto(color, tipo, ancho=1000, alto=700):
    """Dibuja un bote sencillo sobre el agua."""
    imagen = Image.new("RGB", (ancho, alto))
    d = ImageDraw.Draw(imagen)
    for y in range(alto):
        t = y / alto
        d.line([(0, y), (ancho, y)], fill=(int(196 + 45 * t), int(222 + 14 * t), 238) if y < alto * 0.55 else
               (int(92 - 50 * (t - 0.55)), int(160 - 90 * (t - 0.55)), int(178 - 70 * (t - 0.55))))
    for x, y, r in ((160, 330, 150), (420, 350, 110), (880, 335, 170)):
        d.ellipse([x - r * 1.6, y - r * 0.35, x + r * 1.6, y + r], fill="#8fb0a9")
    d.rectangle([0, alto * 0.55, ancho, alto], fill="#4f9cad")
    base = 470
    if tipo == "Velero":
        d.line([(500, 90), (500, base)], fill="#6b5b4b", width=9)
        d.polygon([(512, 105), (512, base - 50), (735, base - 50)], fill="#fbfbf7")
        d.polygon([(488, 140), (488, base - 60), (330, base - 60)], fill="#eef1ec")
    else:
        alto_cabina = {"Catamarán": 150, "Pesquero": 190}.get(tipo, 95)
        d.rounded_rectangle([400, base - alto_cabina, 640, base + 10], 14, fill="#f7f8f5")
        for x in range(422, 620, 52):
            d.rounded_rectangle([x, base - alto_cabina + 24, x + 38, base - alto_cabina + 62], 6, fill="#4b6b78")
        if tipo == "Pesquero":
            d.line([(700, base - 210), (700, base)], fill="#6b5b4b", width=8)
            d.line([(700, base - 200), (830, base - 40)], fill="#6b5b4b", width=5)
    d.polygon([(210, base), (810, base), (740, base + 92), (290, base + 92)], fill=color)
    d.polygon([(210, base), (810, base), (802, base + 16), (222, base + 16)], fill="#f7f8f5")
    reflejo = imagen.crop((200, base + 20, 820, base + 92)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    agua = Image.new("RGB", reflejo.size, "#4f9cad")
    imagen.paste(Image.blend(reflejo.filter(ImageFilter.GaussianBlur(7)), agua, 0.6), (200, base + 92))
    for i, y in enumerate(range(int(alto * 0.6), alto, 26)):
        for x in range(-60 + 70 * (i % 2), ancho, 210):
            d.line([(x, y), (x + 70, y)], fill="#6bb1c0", width=3)
    salida = BytesIO()
    imagen.save(salida, "JPEG", quality=88)
    return salida.getvalue()


def recorrido(azar, origen, destino, salida):
    """Texto como el que entrega un GPS, con coma decimal y columnas de más. Va y vuelve."""
    lineas = ["Fecha\tLatitud\tLongitud\tVelocidad"]
    momento = salida
    for desde, hasta, curva in ((origen, destino, 0.018), (destino, origen, 0.012)):
        for i in range(18):
            t = i / 17
            lado = math.sin(t * math.pi) * curva
            lat = desde[0] + (hasta[0] - desde[0]) * t + lado * (hasta[1] - desde[1]) * 6 + azar.gauss(0, 0.0007)
            lon = desde[1] + (hasta[1] - desde[1]) * t + lado + azar.gauss(0, 0.0007)
            lineas.append(f"{momento:%Y-%m-%d %H:%M}\t{lat:.6f}\t{lon:.6f}\t{azar.randint(6, 11)}".replace(".", ","))
            momento += timedelta(minutes=azar.randint(4, 7))
        momento += timedelta(minutes=90)
    return "\n".join(lineas)


def cargar(base, hoy=None, semilla=5):
    azar, hoy = random.Random(semilla), hoy or date.today()

    def dia(diferencia):
        return (hoy + timedelta(days=diferencia)).isoformat()

    personas = [base.guardar("personas", {"nombre": n, "documento": d, "cargo": c, "licencia_vence": dia(v)})
                for n, d, c, v in PERSONAS]
    botes = []
    for nombre, matricula, tipo, puerto, capacidad, estado, propietario, color, notas in FLOTA:
        bote = base.guardar("embarcaciones", {"nombre": nombre, "matricula": matricula, "tipo": tipo, "puerto": puerto,
                                              "capacidad": capacidad, "estado": estado, "notas": notas, "foto": foto(color, tipo)})
        base.cambiar_propietario(bote, propietario, dia(-900))
        botes.append(bote)
    base.guardar("embarcaciones", {"nombre": "Garza Azul"}, botes[0])
    base.cambiar_propietario(botes[0], "Paseos del Golfo", dia(-420))

    for bote, datos in zip(botes, FLOTA, strict=True):
        dias = -4 if datos[5] == "Operativa" else -24
        while dias > -360:
            destino = azar.choice(list(DESTINOS))
            momento = datetime.fromisoformat(dia(dias)) + timedelta(hours=13, minutes=azar.randint(0, 50))
            texto = recorrido(azar, PUERTOS[datos[3]], DESTINOS[destino], momento)
            viaje = base.guardar("viajes", {"embarcacion_id": bote, "fecha": dia(dias), "puerto": datos[3], "destino": destino,
                                            "recorrido": escribir_recorrido(leer_recorrido(texto))})
            for persona in [azar.choice(personas[:2]), *azar.sample(personas[2:], azar.randint(1, 3))]:  # siempre va un patrón
                base.embarcar(viaje, persona)
            dias -= azar.randint(6, 26)

    for bote, dias, tipo, prioridad, texto, lugar, tardo in NOVEDADES:
        lat, lon = (PUERTOS | DESTINOS).get(lugar, (None, None))
        base.guardar("novedades", {"embarcacion_id": botes[bote], "fecha": dia(-dias), "tipo": tipo, "prioridad": prioridad,
                                   "descripcion": texto, "lat": lat, "lon": lon, "resuelta": tardo and dia(-dias + tardo)})
    for bote, nombre, numero, vence in DOCUMENTOS:
        base.guardar("documentos", {"embarcacion_id": botes[bote], "nombre": nombre, "numero": numero, "vence": dia(vence)})
