"""Páginas principales: resumen, embarcaciones, personas y novedades."""

import matplotlib
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QSplitter, QVBoxLayout, QWidget

from .. import kmz
from ..base import ESTADOS, PRIORIDADES, TIPOS, hoy
from .piezas import (
    GRIS,
    MARCA,
    NARANJA,
    ROJO,
    VERDE,
    Campo,
    Formulario,
    Tabla,
    boton,
    confirmar,
    etiqueta,
    fecha,
    fila,
    hoja,
    vencimiento,
)

COLOR_ESTADO = {"Operativa": VERDE, "En mantenimiento": NARANJA, "Fuera de servicio": ROJO}
COLOR_PRIORIDAD = {"Alta": ROJO, "Media": NARANJA, "Baja": GRIS}
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")

matplotlib.rcParams.update({"font.family": ["Segoe UI", "Inter", "DejaVu Sans"], "font.size": 10, "axes.edgecolor": "#d5e1e4",
                            "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                            "text.parse_math": False})
matplotlib.set_loglevel("error")  # no todas las computadoras tienen las tres fuentes


def campos_embarcacion(base):
    return [Campo("nombre", "Nombre", obligatorio=True), Campo("matricula", "Matrícula"),
            Campo("tipo", "Tipo", "sugerencias", ("Lancha", "Velero", "Catamarán", "Pesquero", "Remolcador")),
            Campo("puerto", "Puerto base", "sugerencias", tuple(base.puertos())), Campo("capacidad", "Capacidad", "numero"),
            Campo("estado", "Estado", "lista", ESTADOS), Campo("notas", "Notas", "parrafo")]


def campos_novedad(embarcaciones):
    return [Campo("embarcacion_id", "Embarcación", "lista", tuple((e["id"], e["nombre"]) for e in embarcaciones), True),
            Campo("fecha", "Fecha", "fecha", obligatorio=True), Campo("tipo", "Tipo", "lista", TIPOS),
            Campo("prioridad", "Prioridad", "lista", PRIORIDADES),
            Campo("descripcion", "Qué pasó", "parrafo", obligatorio=True),
            Campo("lat", "Latitud", "latitud"), Campo("lon", "Longitud", "longitud")]


def fila_novedad(n, con_embarcacion=True):
    estado = f"Resuelta el {fecha(n['resuelta'])}" if n["resuelta"] else "Abierta"
    prioridad = n["prioridad"] if n["resuelta"] else (n["prioridad"], COLOR_PRIORIDAD[n["prioridad"]])
    textos = [fecha(n["fecha"]), n["embarcacion"], n["tipo"], prioridad, estado, n["descripcion"]]
    return n["id"], textos if con_embarcacion else textos[:1] + textos[2:]


class Pagina(QWidget):
    """Título a la izquierda, botones a la derecha y el contenido debajo."""

    def __init__(self, base, titulo):
        super().__init__(objectName="pagina")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.base = base
        self.titulo = etiqueta(titulo, "titulo")
        self.encabezado = fila(self.titulo, None)
        self.columna = QVBoxLayout(self, spacing=14)
        self.columna.setContentsMargins(28, 22, 28, 24)
        self.columna.addLayout(self.encabezado)

    def poner_acciones(self, *botones):
        for b in botones:
            self.encabezado.addWidget(b)

    def refrescar(self):
        """Vuelve a leer la base."""


class Resumen(Pagina):
    def __init__(self, base):
        super().__init__(base, "Resumen")
        self.cifras = {}
        linea = QHBoxLayout(spacing=14)
        for clave, nombre in (("operativas", "embarcaciones operativas"), ("viajes", "viajes en los últimos 30 días"),
                              ("abiertas", "novedades abiertas"), ("vencimientos", "vencimientos en 60 días")):
            self.cifras[clave] = etiqueta("", "cifra")
            linea.addWidget(hoja(self.cifras[clave], etiqueta(nombre, "suave")))
        self.columna.addLayout(linea)

        self.graficos = [FigureCanvasQTAgg(Figure(layout="constrained", facecolor="none")) for _ in range(2)]
        linea = QHBoxLayout(spacing=14)
        for grafico, titulo, ancho in zip(self.graficos, ("Viajes por mes", "Novedades abiertas"), (3, 2), strict=True):
            grafico.setStyleSheet("background: transparent")
            linea.addWidget(hoja(etiqueta(titulo, "subtitulo"), grafico), ancho)
        self.columna.addLayout(linea, 3)

        self.columna.addWidget(etiqueta("Por vencer", "subtitulo"))
        self.tabla = Tabla(["Vence", "Documento", "De"], "Nada vence en los próximos 60 días.")
        self.columna.addWidget(self.tabla, 2)

    def refrescar(self):
        cifras, vencimientos = self.base.cifras(), self.base.vencimientos()
        self.cifras["operativas"].setText(f"{cifras['operativas']} de {cifras['embarcaciones']}")
        self.cifras["viajes"].setText(str(cifras["viajes"]))
        urgentes = f"  ({cifras['urgentes']} de prioridad alta)" if cifras["urgentes"] else ""
        self.cifras["abiertas"].setText(f"{cifras['abiertas']}<span style='font-size:14px;color:{ROJO}'>{urgentes}</span>")
        self.cifras["vencimientos"].setText(str(len(vencimientos)))
        self.tabla.mostrar([(i, [vencimiento(v["vence"]), v["que"], v["de_quien"]]) for i, v in enumerate(vencimientos)])
        self._viajes()
        self._novedades()

    def _ejes(self, numero):
        figura = self.graficos[numero].figure
        figura.clear()
        ejes = figura.subplots()
        ejes.set_facecolor("none")
        ejes.tick_params(length=0, labelcolor=GRIS)
        return ejes

    def _viajes(self):
        ejes, datos = self._ejes(0), self.base.viajes_por_mes()
        barras = ejes.bar(range(len(datos)), [d["total"] for d in datos], 0.68, color=MARCA)
        ejes.bar_label(barras, [d["total"] or "" for d in datos], padding=2, color="#16323b")
        ejes.set_xticks(range(len(datos)), [MESES[int(d["mes"][5:]) - 1] for d in datos])
        ejes.set_yticks([])
        ejes.set_ylim(0, max([d["total"] for d in datos] + [1]) * 1.12)
        self.graficos[0].draw_idle()

    def _novedades(self):
        ejes, datos = self._ejes(1), self.base.abiertas_por_tipo()[::-1]
        if not datos:
            ejes.set_axis_off()
            ejes.text(0.5, 0.5, "No hay novedades abiertas", ha="center", color=GRIS, transform=ejes.transAxes)
        izquierda = [0] * len(datos)
        for prioridad, color in (("Alta", ROJO), ("Media", "#d9912b"), ("Baja", "#a9bcc1")):
            valores = [d[prioridad.lower()] for d in datos]
            ejes.barh([d["tipo"] for d in datos], valores, 0.6, left=izquierda, color=color, label=prioridad,
                      edgecolor="white", linewidth=1.5)
            izquierda = [a + b for a, b in zip(izquierda, valores, strict=True)]
        for n, total in enumerate(izquierda):
            ejes.text(total, n, f"  {total}", va="center", color="#16323b")
        if datos:
            ejes.set_xticks([])
            ejes.set_xlim(0, max(izquierda) * 1.15)
            ejes.legend(loc="lower center", bbox_to_anchor=(0.45, 1), ncols=3, frameon=False, labelcolor=GRIS, handlelength=1)
        self.graficos[1].draw_idle()


class Embarcaciones(Pagina):
    abrir = Signal(int)

    def __init__(self, base):
        super().__init__(base, "Embarcaciones")
        self.poner_acciones(boton("Nueva embarcación", self.nueva, principal=True))
        self.texto = QLineEdit(placeholderText="Nombre, matrícula o propietario", clearButtonEnabled=True)
        self.estado, self.puerto = QComboBox(), QComboBox()
        self.estado.addItem("Todos los estados", "")
        for estado in ESTADOS:
            self.estado.addItem(estado, estado)
        self.archivadas = QCheckBox("Ver archivadas")
        self.columna.addLayout(fila(self.texto, self.estado, self.puerto, self.archivadas))
        self.tabla = Tabla(["Nombre", "Matrícula", "Tipo", "Puerto base", "Estado", "Novedades", "Último viaje", "Propietario"],
                           "Ninguna embarcación coincide.", al_abrir=self.abrir.emit)
        self.columna.addWidget(self.tabla)
        self.columna.addWidget(etiqueta("Doble clic en una embarcación para abrir su ficha.", "suave"))
        self.texto.textChanged.connect(self.refrescar)
        for lista in (self.estado, self.puerto):
            lista.currentIndexChanged.connect(self.refrescar)
        self.archivadas.toggled.connect(self.refrescar)

    def refrescar(self, *_):
        self.puerto.blockSignals(True)
        elegido = self.puerto.currentData()
        self.puerto.clear()
        self.puerto.addItem("Todos los puertos", "")
        for puerto in self.base.puertos():
            self.puerto.addItem(puerto, puerto)
        self.puerto.setCurrentIndex(max(0, self.puerto.findData(elegido)))
        self.puerto.blockSignals(False)
        filas = self.base.embarcaciones(self.texto.text(), self.estado.currentData(), self.puerto.currentData(),
                                        self.archivadas.isChecked())
        self.tabla.mostrar([(e["id"], [e["nombre"], e["matricula"], e["tipo"], e["puerto"], (e["estado"], COLOR_ESTADO[e["estado"]]),
                                       e["abiertas"] or "", fecha(e["ultimo_viaje"]), e["propietario"]]) for e in filas])

    def nueva(self):
        Formulario(self, "Nueva embarcación", campos_embarcacion(self.base), {},
                   lambda datos: self.abrir.emit(self.base.guardar("embarcaciones", datos))).exec()


class Personas(Pagina):
    def __init__(self, base):
        super().__init__(base, "Personas")
        self.poner_acciones(boton("Nueva persona", self.nueva, principal=True))
        self.texto = QLineEdit(placeholderText="Nombre o documento", clearButtonEnabled=True)
        self.texto.textChanged.connect(self.refrescar)
        self.columna.addWidget(self.texto)
        self.tabla = Tabla(["Nombre", "Documento", "Cargo", "Licencia vence", "Viajes", "Embarcaciones", "Último viaje"],
                           "Nadie coincide con la búsqueda.", al_abrir=self.editar, al_elegir=self._elegida)
        self.de_quien = etiqueta("", "subtitulo")
        self.viajes = Tabla(["Fecha", "Embarcación", "Puerto", "Destino", "Cargo"], "Elige una persona para ver sus viajes.")
        self.boton_editar = boton("Editar", lambda: self.editar(self.tabla.elegida()))
        self.boton_borrar = boton("Borrar", self.borrar)
        abajo = QWidget()
        columna = QVBoxLayout(abajo)
        columna.setContentsMargins(0, 8, 0, 0)
        columna.addLayout(fila(self.de_quien, None, self.boton_editar, self.boton_borrar))
        columna.addWidget(self.viajes)
        division = QSplitter(Qt.Orientation.Vertical)
        division.addWidget(self.tabla)
        division.addWidget(abajo)
        division.setSizes([420, 240])
        self.columna.addWidget(division)

    def refrescar(self, *_):
        self.personas = {p["id"]: p for p in self.base.personas(self.texto.text())}
        self.tabla.mostrar([(p["id"], [p["nombre"], p["documento"], p["cargo"], vencimiento(p["licencia_vence"]),
                                       p["viajes"] or "", p["embarcaciones"] or "", fecha(p["ultimo"])])
                            for p in self.personas.values()])

    def _elegida(self, id_persona):
        for b in (self.boton_editar, self.boton_borrar):
            b.setEnabled(id_persona is not None)
        self.de_quien.setText(f"Viajes de {self.personas[id_persona]['nombre']}" if id_persona else "Viajes")
        self.viajes.mostrar([(i, [fecha(v["fecha"]), v["embarcacion"], v["puerto"], v["destino"], v["cargo"]])
                             for i, v in enumerate(self.base.viajes_de(id_persona))] if id_persona else [])

    def _formulario(self, titulo, valores, id_persona=None):
        campos = [Campo("nombre", "Nombre", obligatorio=True), Campo("documento", "Documento"),
                  Campo("cargo", "Cargo habitual", "sugerencias", ("Patrón", "Marinero", "Maquinista", "Cocinero", "Guía")),
                  Campo("licencia_vence", "Licencia vence", "fecha"), Campo("notas", "Notas", "parrafo")]
        if Formulario(self, titulo, campos, valores, lambda d: self.base.guardar("personas", d, id_persona)).exec():
            self.refrescar()

    def nueva(self):
        self._formulario("Nueva persona", {})

    def editar(self, id_persona):
        self._formulario("Editar persona", dict(self.personas[id_persona]), id_persona)

    def borrar(self):
        persona = self.personas[self.tabla.elegida()]
        aviso = f" También saldrá de {persona['viajes']} viajes." if persona["viajes"] else ""
        if confirmar(self, f"¿Borrar a {persona['nombre']}?{aviso} Esto no se puede deshacer.", "Borrar"):
            self.base.borrar("personas", persona["id"])
            self.refrescar()


class Novedades(Pagina):
    def __init__(self, base):
        super().__init__(base, "Novedades")
        self.poner_acciones(boton("Exportar a Google Earth", self.exportar), boton("Nueva novedad", self.nueva, principal=True))
        self.tipo = QComboBox()
        self.tipo.addItem("Todos los tipos", "")
        for tipo in TIPOS:
            self.tipo.addItem(tipo, tipo)
        self.abiertas = QCheckBox("Solo abiertas")
        self.boton_resolver = boton("Marcar resuelta", self.resolver)
        self.boton_editar = boton("Editar", lambda: self.editar(self.tabla.elegida()))
        self.columna.addLayout(fila(self.tipo, self.abiertas, None, self.boton_resolver, self.boton_editar))
        self.tabla = Tabla(["Fecha", "Embarcación", "Tipo", "Prioridad", "Estado", "Qué pasó"], "No hay novedades que mostrar.",
                           al_abrir=self.editar, al_elegir=self._elegida)
        self.columna.addWidget(self.tabla)
        self.tipo.currentIndexChanged.connect(self.refrescar)
        self.abiertas.toggled.connect(self.refrescar)

    def refrescar(self, *_):
        self.lista = {n["id"]: n for n in self.base.novedades(tipo=self.tipo.currentData(), solo_abiertas=self.abiertas.isChecked())}
        self.tabla.mostrar([fila_novedad(n) for n in self.lista.values()])

    def _elegida(self, id_novedad):
        self.boton_editar.setEnabled(id_novedad is not None)
        self.boton_resolver.setEnabled(id_novedad is not None)
        resuelta = id_novedad is not None and self.lista[id_novedad]["resuelta"]
        self.boton_resolver.setText("Volver a abrir" if resuelta else "Marcar resuelta")

    def resolver(self):
        novedad = self.lista[self.tabla.elegida()]
        self.base.guardar("novedades", {"resuelta": None if novedad["resuelta"] else hoy()}, novedad["id"])
        self.refrescar()

    def nueva(self):
        self._formulario("Nueva novedad", {})

    def editar(self, id_novedad):
        self._formulario("Editar novedad", dict(self.lista[id_novedad]), id_novedad)

    def _formulario(self, titulo, valores, id_novedad=None):
        embarcaciones = self.base.embarcaciones()
        if not embarcaciones:
            QMessageBox.information(self, titulo, "Primero registra una embarcación.")
        elif Formulario(self, titulo, campos_novedad(embarcaciones), valores,
                        lambda d: self.base.guardar("novedades", d, id_novedad),
                        "La ubicación es opcional. Puedes escribirla como 9.9312, 9,9312 N o 84°51'10\"O.").exec():
            self.refrescar()

    def exportar(self):
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar mapa", "Novedades.kmz", "Google Earth (*.kmz)")
        if ruta:
            cuantas = kmz.exportar_novedades(self.lista.values(), ruta)
            QMessageBox.information(self, "Mapa guardado", f"Se guardaron {cuantas} de {len(self.lista)} novedades. "
                                                           "Las demás no tienen ubicación.")
