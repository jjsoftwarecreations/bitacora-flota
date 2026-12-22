"""Coordenadas y recorridos de GPS."""

import math
import re
from dataclasses import dataclass
from datetime import datetime

NEGATIVOS, POSITIVOS = {"S", "O", "W"}, {"N", "E"}


def leer_coordenada(texto, limite):
    """Pasa a grados decimales. Entiende 9.9312, 9,9312 N y 84°51'10"O.

    «limite» es 90 para la latitud y 180 para la longitud. Lanza ValueError si
    no se entiende, y devuelve None si el texto está vacío.
    """
    texto = texto.strip().upper()
    if not texto:
        return None
    letra = "".join(re.findall(r"[A-ZÁÉÍÓÚ]+", texto))
    partes = [float(p.replace(",", ".")) for p in re.findall(r"\d+(?:[.,]\d+)?", texto)]
    if (letra and letra not in NEGATIVOS | POSITIVOS) or not 1 <= len(partes) <= 3 or any(p > 60 for p in partes[1:]):
        raise ValueError(f"No se entiende la coordenada «{texto}». Ejemplos: 9.9312, 9,9312 N o 84°51'10\"O.")
    grados = sum(p / 60 ** i for i, p in enumerate(partes))
    if grados > limite:
        raise ValueError(f"La coordenada «{texto}» pasa de {limite} grados.")
    return round(-grados if letra in NEGATIVOS or texto[0] in "-−" else grados, 6)


@dataclass(frozen=True)
class Punto:
    hora: datetime  # UTC
    lat: float
    lon: float


def leer_recorrido(texto):
    """Extrae los puntos de un texto copiado de un GPS.

    Acepta coma decimal, ceros omitidos («-,85» es -0.85) y columnas de más. Las
    líneas sin fecha, como títulos y notas, se ignoran.
    """
    puntos = {}
    for linea in texto.splitlines():
        fecha = re.search(r"(\d{4}-\d{2}-\d{2})[ T](\d{1,2}:\d{2}(?::\d{2})?)", linea)
        if not fecha:
            continue
        resto = linea[fecha.end():].replace(";", " ")
        if "." in resto:  # si el decimal es punto, la coma solo separa columnas
            resto = resto.replace(",", " ")
        numeros = re.findall(r"(?<!\S)-?\d*[.,]?\d+(?!\S)", resto)
        try:
            hora = datetime.fromisoformat(f"{fecha[1]} {fecha[2]:0>5}")
            lat, lon = (float(n.replace(",", ".")) for n in numeros[:2])
        except ValueError:
            continue
        if abs(lat) <= 90 and abs(lon) <= 180:
            puntos[hora] = Punto(hora, lat, lon)  # si se repite la hora, vale la última
    return sorted(puntos.values(), key=lambda p: p.hora)


def escribir_recorrido(puntos):
    """Versión limpia que se guarda en la base. leer_recorrido la vuelve a leer igual."""
    return "\n".join(f"{p.hora:%Y-%m-%d %H:%M:%S}\t{p.lat}\t{p.lon}" for p in puntos)


def millas(a, b):
    """Distancia en millas náuticas sobre la superficie de la Tierra."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin(math.radians(b.lon - a.lon) / 2) ** 2)
    return 2 * 3440.065 * math.asin(math.sqrt(h))


def resumen(puntos):
    """Distancia total, horas de viaje y velocidad media en nudos."""
    distancia = sum(millas(a, b) for a, b in zip(puntos, puntos[1:], strict=False))
    horas = (puntos[-1].hora - puntos[0].hora).total_seconds() / 3600 if puntos else 0
    return distancia, horas, distancia / horas if horas else 0
