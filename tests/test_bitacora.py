"""Pruebas de la base, los recorridos, el mapa y la ventana (sin abrirla en pantalla)."""

import os
import sqlite3
import zipfile
from datetime import date, datetime, timedelta
from io import BytesIO
from xml.etree import ElementTree

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PIL import Image

from bitacora import demo, geo, imagenes, kmz
from bitacora.base import Base, DatoInvalido, hoy

KML = {"k": "http://www.opengis.net/kml/2.2", "gx": "http://www.google.com/kml/ext/2.2"}


def dia(diferencia):
    return (date.today() + timedelta(days=diferencia)).isoformat()


@pytest.fixture
def base(tmp_path):
    abierta = Base(tmp_path / "prueba.db")
    yield abierta
    abierta.conn.close()


@pytest.fixture
def llena(base):
    demo.cargar(base)
    return base


# Base

def test_guarda_corrige_y_recuerda_el_nombre_anterior(base):
    bote = base.guardar("embarcaciones", {"nombre": " Garza ", "matricula": "", "capacidad": 12})
    assert (base.embarcacion(bote)["nombre"], base.embarcacion(bote)["matricula"]) == ("Garza", None)
    base.guardar("embarcaciones", {"nombre": "Garza", "tipo": "Lancha"}, bote)
    assert not base.nombres(bote), "guardar sin cambiar el nombre no debe crear historial"
    base.guardar("embarcaciones", {"nombre": "Garza Azul"}, bote)
    assert [(n["nombre"], n["hasta"]) for n in base.nombres(bote)] == [("Garza", hoy())]


@pytest.mark.parametrize("datos, mensaje", [
    ({"nombre": "Otra", "matricula": "A-1"}, "esa matrícula"), ({"nombre": "  "}, "obligatorio: nombre"),
    ({"nombre": "Otra", "estado": "Volando"}, "fuera de lo permitido"),
    ({"nombre": "Otra", "capacidad": -3}, "fuera de lo permitido")])
def test_explica_por_que_no_guarda(base, datos, mensaje):
    base.guardar("embarcaciones", {"nombre": "Una", "matricula": "A-1"})
    with pytest.raises(DatoInvalido, match=mensaje):
        base.guardar("embarcaciones", datos)
    assert len(base.embarcaciones()) == 1


def test_dos_embarcaciones_pueden_no_tener_matricula(base):
    for nombre in ("Una", "Otra"):
        base.guardar("embarcaciones", {"nombre": nombre, "matricula": " "})
    assert len(base.embarcaciones()) == 2


def test_solo_hay_un_propietario_actual(base):
    bote = base.guardar("embarcaciones", {"nombre": "Garza"})
    base.cambiar_propietario(bote, "Ana", "2025-01-10")
    base.cambiar_propietario(bote, "Luis", "2026-03-01")
    assert [tuple(p)[1:] for p in base.propietarios(bote)] == [("Luis", "2026-03-01", None), ("Ana", "2025-01-10", "2026-03-01")]
    assert base.embarcaciones()[0]["propietario"] == "Luis"


def test_las_embarcaciones_se_archivan_y_no_se_borran(base):
    bote = base.guardar("embarcaciones", {"nombre": "Garza"})
    base.guardar("novedades", {"embarcacion_id": bote, "fecha": hoy(), "tipo": "Avería", "prioridad": "Alta", "descripcion": "x"})
    base.archivar(bote)
    assert not base.embarcaciones() and len(base.embarcaciones(archivadas=True)) == 1
    assert base.cifras()["abiertas"] == 0 and not base.novedades() and len(base.novedades(bote)) == 1
    with pytest.raises(ValueError, match="se archivan"):
        base.borrar("embarcaciones", bote)


def test_una_persona_no_sube_dos_veces_al_mismo_viaje(base):
    bote, persona = base.guardar("embarcaciones", {"nombre": "Garza"}), base.guardar("personas", {"nombre": "Ana", "cargo": "Guía"})
    viaje = base.guardar("viajes", {"embarcacion_id": bote, "fecha": hoy()})
    base.embarcar(viaje, persona)
    with pytest.raises(DatoInvalido, match="ya está en el viaje"):
        base.embarcar(viaje, persona)
    assert base.tripulacion(viaje)[0]["cargo"] == "Guía" == base.viajes_de(persona)[0]["cargo"]
    base.borrar("viajes", viaje)
    assert not base.viajes_de(persona)


def test_filtros_y_busqueda(llena):
    assert {e["nombre"] for e in llena.embarcaciones(estado="Operativa", puerto="Paquera")} == {"Marisol", "La Perla"}
    assert {e["nombre"] for e in llena.embarcaciones("MANGLAR")} == {"Marisol", "La Perla"}
    assert not llena.embarcaciones("100%") and [p["nombre"] for p in llena.personas("p-1041")] == ["Rosa Alfaro"]
    llena.guardar("embarcaciones", {"nombre": "San José"}), llena.guardar("personas", {"nombre": "Íñigo Pérez"})
    assert all([e["nombre"] for e in llena.embarcaciones(t)] == ["San José"] for t in ("san jose", "SAN JOSÉ", " José "))
    assert [p["nombre"] for p in llena.personas("inigo perez")] == ["Íñigo Pérez"]
    nombres = [p["nombre"] for p in llena.personas()]
    assert nombres.index("Hugo Salas") < nombres.index("Íñigo Pérez") < nombres.index("Rosa Alfaro")
    assert all(n["tipo"] == "Avería" and not n["resuelta"] for n in llena.novedades(tipo="Avería", solo_abiertas=True))


def test_resumen_de_la_flota(llena):
    cifras = llena.cifras()
    assert (cifras["embarcaciones"], cifras["operativas"], cifras["abiertas"], cifras["urgentes"]) == (6, 4, 6, 2)
    meses = llena.viajes_por_mes()
    assert len(meses) == 12 and meses[-1]["mes"] == hoy()[:7] and [m["mes"] for m in meses] == sorted(m["mes"] for m in meses)
    assert sum(t["alta"] + t["media"] + t["baja"] for t in llena.abiertas_por_tipo()) == 6
    vence = llena.vencimientos(60)
    assert [v["vence"] for v in vence] == [dia(d) for d in (-12, -5, 12, 24, 38)]


def test_al_cerrar_deja_un_respaldo_completo_y_conserva_los_ultimos(tmp_path):
    for n in range(4):
        base = Base(tmp_path / "flota.db")
        base.guardar("embarcaciones", {"nombre": f"Bote {n}"})
        copia = base.cerrar(copias=2)
        copia.rename(copia.with_name(f"flota_2026-01-0{n + 1}.db"))
    base = Base(tmp_path / "flota.db")
    ultima = base.cerrar(copias=2)
    assert len(list((tmp_path / "respaldos").glob("*.db"))) == 2
    assert sqlite3.connect(ultima).execute("SELECT COUNT(*) FROM embarcaciones").fetchone()[0] == 4


# Coordenadas y recorridos

@pytest.mark.parametrize("texto, esperado", [
    ("9.9312", 9.9312), ("9,9312 N", 9.9312), ("-84.8527", -84.8527), ("84°51'10\"O", -84.852778), ("84 51 10 W", -84.852778),
    ("S 0 57 10", -0.952778), ("", None), ("  ", None)])
def test_lee_coordenadas(texto, esperado):
    assert geo.leer_coordenada(texto, 180) == esperado


@pytest.mark.parametrize("texto", ["puerto", "95", "10 75 N", "1 2 3 4", "9.9 X"])
def test_rechaza_coordenadas_que_no_entiende(texto):
    with pytest.raises(ValueError, match="coordenada"):
        geo.leer_coordenada(texto, 90)


def test_limpia_el_texto_de_un_gps():
    texto = """Fecha\tLat\tLon\tVel
    2026-06-12 14:40\t-,9416913986\t-80,6365585327\t0\tEspecificar puntos
    2026-06-12 14:30\t-,95\t-80,64\t8
    2026-06-12 14:50;-0.93;-80.62
    2026-06-12 15:00,-0.92,-80.61,7
    2026-06-12 15:10\t95,5\t-80,60
    2026-06-32 15:20\t1\t2
    nota: regreso sin novedad"""
    puntos = geo.leer_recorrido(texto)
    assert [(p.hora.minute, p.lat, p.lon) for p in puntos] == [
        (30, -0.95, -80.64), (40, -0.9416913986, -80.6365585327), (50, -0.93, -80.62), (0, -0.92, -80.61)]
    assert geo.leer_recorrido(geo.escribir_recorrido(puntos)) == puntos


def test_mide_la_distancia_y_la_velocidad():
    inicio = datetime(2026, 6, 12, 14)
    puntos = [geo.Punto(inicio, 0, -80), geo.Punto(inicio + timedelta(hours=6), 1, -80)]  # un grado de latitud: 60 millas
    distancia, horas, nudos = geo.resumen(puntos)
    assert (round(distancia), horas, round(nudos)) == (60, 6, 10)
    assert geo.resumen([]) == (0, 0, 0) and geo.resumen(puntos[:1]) == (0, 0, 0)


# Google Earth

def leer_kmz(ruta):
    with zipfile.ZipFile(ruta) as archivo:
        return ElementTree.fromstring(archivo.read("doc.kml"))


def test_mapa_de_novedades(llena, tmp_path):
    llena.guardar("novedades", {"descripcion": "Olor a <gas> & humo"}, llena.novedades()[0]["id"])
    cuantas = kmz.exportar_novedades(llena.novedades(), tmp_path / "n.kmz")
    mapa = leer_kmz(tmp_path / "n.kmz")
    assert cuantas == 7 and len(mapa.findall(".//k:Placemark", KML)) == 14  # dos vistas de lo mismo
    assert [c.find("k:name", KML).text for c in mapa.findall("k:Document/k:Folder", KML)] == ["Por tipo", "Por prioridad"]
    assert "Olor a <gas> & humo" in mapa.find(".//k:Placemark/k:description", KML).text + "".join(
        d.text for d in mapa.findall(".//k:description", KML))


def test_recorrido_en_hora_local(tmp_path):
    puntos = geo.leer_recorrido("2026-06-12 02:30 9.9 -84.8\n2026-06-12 03:00 9.8 -84.9")
    kmz.exportar_recorrido("Garza & Marisol", puntos, tmp_path / "r.kmz", -6)
    mapa = leer_kmz(tmp_path / "r.kmz")
    assert [w.text for w in mapa.findall(".//k:when", KML)] == ["2026-06-11T20:30:00-06:00", "2026-06-11T21:00:00-06:00"]
    assert mapa.find(".//k:coordinates", KML).text == "-84.8,9.9 -84.9,9.8"
    assert mapa.find("k:Document/k:name", KML).text == "Garza & Marisol"


# Fotos

def test_reduce_la_foto_y_le_quita_la_ubicacion():
    imagen, salida = Image.new("RGB", (4000, 1000), "red"), BytesIO()
    exif = imagen.getexif()
    exif[0x0112] = 6  # tomada con el teléfono de lado
    exif.get_ifd(0x8825)[1] = "N"  # datos del GPS
    imagen.save(salida, "JPEG", exif=exif)
    reducida = Image.open(BytesIO(imagenes.reducir(salida.getvalue())))
    assert reducida.size == (350, 1400) and not reducida.getexif()


def test_una_foto_transparente_queda_con_fondo_blanco():
    salida = BytesIO()
    Image.new("RGBA", (10, 10), (255, 0, 0, 0)).save(salida, "PNG")
    assert Image.open(BytesIO(imagenes.reducir(salida.getvalue()))).getpixel((5, 5)) == (255, 255, 255)


def test_rechaza_lo_que_no_es_imagen():
    with pytest.raises(ValueError, match="no es una imagen"):
        imagenes.reducir(b"hola")


# Ventana

@pytest.fixture
def ventana(llena):
    from bitacora.ventana.principal import Ventana, crear_aplicacion
    crear_aplicacion()
    return Ventana(llena)


def llenar(monkeypatch, *respuestas):
    """Contesta los formularios que se abran, en orden. Devuelve los errores que mostraron."""
    from bitacora.ventana import piezas
    errores, respuestas = [], list(respuestas)

    def responder(formulario):
        for nombre, valor in respuestas.pop(0).items():
            control = formulario.controles[nombre]
            if hasattr(control, "setPlainText"):
                control.setPlainText(valor)
            elif hasattr(control, "setDate"):
                control.setDate(piezas.QDate.fromString(valor, piezas.Qt.DateFormat.ISODate))
            elif hasattr(control, "findData") and not control.isEditable():
                control.setCurrentIndex(control.findData(valor))
            elif hasattr(control, "setCurrentText"):
                control.setCurrentText(valor)
            else:
                control.setText(valor)
        formulario.guardar()
        errores.append(formulario.error.text())
        return formulario.result()
    monkeypatch.setattr(piezas.Formulario, "exec", responder)
    return errores


def test_todas_las_paginas_abren(ventana):
    for nombre in ventana.paginas:
        ventana.ir(nombre)
        ventana.grab()
    for id_embarcacion in (1, 3):
        ventana.abrir_ficha(id_embarcacion)
        for n in range(4):
            ventana.ficha.pestanas.setCurrentIndex(n)
            ventana.grab()


def test_registrar_un_viaje_completo(ventana, llena, monkeypatch):
    errores = llenar(monkeypatch, {"nombre": ""}, {"nombre": "Nueva", "matricula": "GN-0147"}, {"nombre": "Nueva", "matricula": "X-1"},
                     {"puerto": "Tambor", "destino": "Isla Tortuga", "fecha": "2026-06-12"}, {"recorrido": "nada"},
                     {"recorrido": "2026-06-12 14:30 9,9 -84,8\n2026-06-12 15:30 9,8 -84,9"}, {"persona": 1, "cargo": "Capitana"})
    lista, ficha = ventana.paginas["Embarcaciones"], ventana.ficha
    for _ in range(3):
        lista.nueva()
    assert ventana.pila.currentWidget() is ficha and ficha.titulo.text() == "Nueva"
    ficha.nuevo_viaje()
    ficha.viajes.selectRow(0)
    ficha.pegar_recorrido()
    ficha.pegar_recorrido()
    ficha.embarcar()
    assert errores[0] == "Falta un dato: nombre." and "esa matrícula" in errores[1] and "No se encontraron puntos" in errores[4]
    assert [errores[i] for i in (2, 3, 5, 6)] == [""] * 4
    viaje = llena.viajes(ficha.id)[0]
    assert (viaje["fecha"], viaje["puerto"], viaje["tripulantes"]) == ("2026-06-12", "Tambor", 1)
    assert "8,4 millas náuticas en 1,0 horas" in ficha.medidas.text()
    assert ficha.tripulacion.item(0, 1).text() == "Capitana"


def test_resolver_y_exportar_novedades(ventana, llena, monkeypatch, tmp_path):
    from bitacora.ventana import paginas
    monkeypatch.setattr(paginas.QFileDialog, "getSaveFileName", lambda *_: (str(tmp_path / "n.kmz"), ""))
    monkeypatch.setattr(paginas.QMessageBox, "information", lambda *_: None)
    pagina = ventana.paginas["Novedades"]
    ventana.ir("Novedades")
    pagina.abiertas.setChecked(True)
    pagina.tabla.selectRow(0)
    elegida = pagina.tabla.elegida()
    pagina.resolver()
    assert elegida not in pagina.tabla.ids and len(pagina.tabla.ids) == 5
    pagina.exportar()
    assert len(leer_kmz(tmp_path / "n.kmz").findall(".//k:Placemark", KML)) == 8


def test_borrar_pide_confirmacion(ventana, llena, monkeypatch):
    from bitacora.ventana import paginas
    respuestas = [False, True]
    monkeypatch.setattr(paginas, "confirmar", lambda *_: respuestas.pop(0))
    pagina = ventana.paginas["Personas"]
    ventana.ir("Personas")
    for quedan in (8, 7):
        pagina.tabla.selectRow(0)
        pagina.borrar()
        assert len(llena.personas()) == quedan


def test_cambiar_la_foto_la_guarda(ventana, llena):
    ventana.abrir_ficha(1)
    antes, salida = llena.embarcacion(1)["foto"], BytesIO()
    Image.new("RGB", (60, 40), "navy").save(salida, "PNG")
    ventana.ficha.foto.recibir(salida.getvalue())
    assert llena.embarcacion(1)["foto"] != antes and Image.open(BytesIO(llena.embarcacion(1)["foto"])).size == (60, 40)
