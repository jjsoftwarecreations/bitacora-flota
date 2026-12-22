"""Piezas que se repiten: tablas, formularios, foto y dibujo del recorrido."""

import math
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QDate, QIODevice, QPointF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QKeySequence, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import geo, imagenes
from ..base import hoy

ROJO, NARANJA, VERDE, GRIS, MARCA = "#a8261c", "#99500b", "#1c6b45", "#587078", "#0f6473"
SIN_FECHA = QDate(1990, 1, 1)


def fecha(texto):
    """2026-06-05 pasa a 05/06/2026."""
    return f"{texto[8:10]}/{texto[5:7]}/{texto[:4]}" if texto else ""


def vencimiento(texto):
    """La fecha, en rojo si ya pasó."""
    return (fecha(texto), ROJO) if texto and texto < hoy() else fecha(texto)


def etiqueta(texto, nombre="", ajustar=False):
    e = QLabel(texto, objectName=nombre, wordWrap=ajustar)
    e.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return e


def boton(texto, accion, principal=False):
    b = QPushButton(texto, objectName="principal" if principal else "", cursor=Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda: accion())
    b.setAutoDefault(False)
    return b


def fila(*piezas):
    """Pone las piezas en línea. None empuja lo que sigue hacia la derecha."""
    linea = QHBoxLayout(spacing=8)
    for pieza in piezas:
        if pieza is None:
            linea.addStretch(1)
        else:
            linea.addWidget(pieza)
    return linea


def hoja(*piezas):
    """Panel blanco con las piezas una debajo de otra."""
    marco = QFrame(objectName="hoja")
    columna = QVBoxLayout(marco, spacing=8)
    columna.setContentsMargins(18, 14, 18, 16)
    for pieza in piezas:
        columna.addWidget(pieza) if isinstance(pieza, QWidget) else columna.addLayout(pieza)
    return marco


def confirmar(padre, pregunta, accion):
    caja = QMessageBox(QMessageBox.Icon.Question, "Confirmar", pregunta, parent=padre)
    si = caja.addButton(accion, QMessageBox.ButtonRole.AcceptRole)
    caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    caja.exec()
    return caja.clickedButton() is si


class Tabla(QTableWidget):
    """Tabla de solo lectura. Cada fila recuerda el id de lo que muestra."""

    def __init__(self, columnas, vacia, al_abrir=None, al_elegir=None):
        super().__init__(0, len(columnas))
        self.vacia, self.ids = vacia, []
        self.setHorizontalHeaderLabels(columnas)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setShowGrid(False)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(42)
        cabecera = self.horizontalHeader()
        cabecera.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        cabecera.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setHighlightSections(False)
        cabecera.setStretchLastSection(True)
        if al_abrir:
            self.itemActivated.connect(lambda celda: al_abrir(self.ids[celda.row()]))
        if al_elegir:
            self.itemSelectionChanged.connect(lambda: al_elegir(self.elegida()))

    def mostrar(self, filas):
        """«filas» trae pares (id, textos). Un texto puede venir con su color: (texto, color)."""
        antes = self.elegida()
        self.blockSignals(True)
        self.ids = [i for i, _ in filas]
        self.setRowCount(len(filas))
        for n, (_, textos) in enumerate(filas):
            for columna, texto in enumerate(textos):
                texto, color = texto if isinstance(texto, tuple) else (texto, None)
                celda = QTableWidgetItem("" if texto is None else str(texto))
                if color:
                    celda.setForeground(QBrush(QColor(color)))
                    letra = self.font()
                    letra.setBold(True)
                    celda.setFont(letra)
                self.setItem(n, columna, celda)
        self.clearSelection()
        self.setCurrentCell(-1, -1)
        self.blockSignals(False)
        if antes in self.ids:
            self.selectRow(self.ids.index(antes))
        else:
            self.itemSelectionChanged.emit()

    def elegida(self):
        filas = self.selectionModel().selectedRows()
        return self.ids[filas[0].row()] if filas and filas[0].row() < len(self.ids) else None

    def paintEvent(self, evento):
        super().paintEvent(evento)
        if not self.rowCount():
            pintor = QPainter(self.viewport())
            pintor.setPen(QColor(GRIS))
            pintor.drawText(self.viewport().rect().adjusted(20, 0, -20, 0),
                            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.vacia)


@dataclass
class Campo:
    nombre: str
    titulo: str
    tipo: str = "texto"  # texto, parrafo, numero, fecha, lista, sugerencias, latitud o longitud
    opciones: tuple = ()
    obligatorio: bool = False


class Formulario(QDialog):
    """Se arma a partir de una lista de campos y no se cierra hasta que lo escrito sea válido."""

    def __init__(self, padre, titulo, campos, valores, al_guardar, nota=""):
        super().__init__(padre)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(480)
        self.campos, self.al_guardar = campos, al_guardar
        self.controles = {c.nombre: self._control(c, valores.get(c.nombre)) for c in campos}
        rejilla = QFormLayout(spacing=11)
        rejilla.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        for c in campos:
            rejilla.addRow(c.titulo + (" *" if c.obligatorio else ""), self.controles[c.nombre])
        self.error = QLabel(objectName="error", wordWrap=True)
        self.error.hide()
        columna = QVBoxLayout(self, spacing=14)
        columna.setContentsMargins(22, 20, 22, 18)
        if nota:
            columna.addWidget(etiqueta(nota, "suave", ajustar=True))
        columna.addLayout(rejilla)
        columna.addWidget(self.error)
        guardar = boton("Guardar", self.guardar, principal=True)
        guardar.setDefault(True)
        columna.addLayout(fila(None, boton("Cancelar", self.reject), guardar))

    @staticmethod
    def _control(campo, valor):
        if campo.tipo == "parrafo":
            control = QPlainTextEdit(valor or "", tabChangesFocus=True)
            control.setMinimumHeight(90)
        elif campo.tipo == "numero":
            control = QSpinBox(maximum=9999, specialValueText="Sin dato", value=valor or 0)
        elif campo.tipo == "fecha":
            control = QDateEdit(calendarPopup=True, displayFormat="dd/MM/yyyy", minimumDate=SIN_FECHA)
            if not campo.obligatorio:
                control.setSpecialValueText("Sin fecha")
            control.setDate(QDate.fromString(valor[:10], Qt.DateFormat.ISODate) if valor
                            else QDate.currentDate() if campo.obligatorio else SIN_FECHA)
        elif campo.tipo in ("lista", "sugerencias"):
            control = QComboBox(editable=campo.tipo == "sugerencias")
            for opcion in campo.opciones:
                control.addItem(opcion[1], opcion[0]) if isinstance(opcion, tuple) else control.addItem(opcion, opcion)
            if control.isEditable():
                control.setCurrentText(valor or "")
            elif valor is not None:
                control.setCurrentIndex(max(0, control.findData(valor)))
        else:
            control = QLineEdit("" if valor is None else str(valor))
        return control

    def leer(self):
        datos = {}
        for c in self.campos:
            control = self.controles[c.nombre]
            if c.tipo == "parrafo":
                valor = control.toPlainText()
            elif c.tipo == "numero":
                valor = control.value() or None
            elif c.tipo == "fecha":
                valor = None if control.date() == SIN_FECHA else control.date().toString(Qt.DateFormat.ISODate)
            elif c.tipo == "lista":
                valor = control.currentData()
            elif c.tipo == "sugerencias":
                valor = control.currentText()
            elif c.tipo in ("latitud", "longitud"):
                valor = geo.leer_coordenada(control.text(), 90 if c.tipo == "latitud" else 180)
            else:
                valor = control.text()
            if c.obligatorio and (valor is None or not str(valor).strip()):
                raise ValueError(f"Falta un dato: {c.titulo.lower()}.")
            datos[c.nombre] = valor
        return datos

    def guardar(self):
        try:
            self.al_guardar(self.leer())
        except ValueError as error:
            self.error.setText(str(error))
            self.error.show()
        else:
            self.accept()


class Foto(QLabel):
    """Muestra una imagen. Se puede elegir con un clic, arrastrar o pegar."""

    cambiada = Signal(bytes)

    def __init__(self, ancho, alto):
        super().__init__(alignment=Qt.AlignmentFlag.AlignCenter, wordWrap=True, acceptDrops=True, objectName="hoja")
        self.setFixedSize(ancho, alto)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.mostrar(None)

    def mostrar(self, contenido):
        imagen = QPixmap()
        if contenido and imagen.loadFromData(contenido):
            tamano = self.size() * self.devicePixelRatioF()
            imagen = imagen.scaled(tamano, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                   Qt.TransformationMode.SmoothTransformation)
            sobra = (imagen.size() - tamano) / 2
            imagen = imagen.copy(sobra.width(), sobra.height(), tamano.width(), tamano.height())
            imagen.setDevicePixelRatio(self.devicePixelRatioF())
            self.setPixmap(imagen)
        else:
            self.setText("Haz clic para poner una foto.\nTambién puedes arrastrarla o pegarla.")

    def recibir(self, contenido):
        try:
            reducida = imagenes.reducir(contenido)
        except ValueError as error:
            QMessageBox.warning(self, "No se pudo usar la foto", str(error))
            return
        self.mostrar(reducida)
        self.cambiada.emit(reducida)

    def _abrir(self, ruta):
        with open(ruta, "rb") as archivo:
            self.recibir(archivo.read())

    def elegir(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Elige una foto", "", "Imágenes (*.jpg *.jpeg *.png *.webp *.bmp)")
        if ruta:
            self._abrir(ruta)

    def mouseReleaseEvent(self, _):
        self.elegir()

    def keyPressEvent(self, evento):
        if evento.matches(QKeySequence.StandardKey.Paste):
            imagen = QApplication.clipboard().image()
            if not imagen.isNull():
                self.recibir(self._en_bytes(imagen))
        elif evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Space):
            self.elegir()
        else:
            super().keyPressEvent(evento)

    @staticmethod
    def _en_bytes(imagen: QImage):
        memoria = QBuffer()
        memoria.open(QIODevice.OpenModeFlag.WriteOnly)
        imagen.save(memoria, "PNG")
        return bytes(memoria.data())

    def dragEnterEvent(self, evento):
        if evento.mimeData().hasUrls():
            evento.acceptProposedAction()

    def dropEvent(self, evento):
        ruta = evento.mimeData().urls()[0].toLocalFile()
        if ruta:
            self._abrir(ruta)


class VistaRecorrido(QWidget):
    """Dibuja la forma del recorrido, con el inicio en verde y el final en rojo."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(190)
        self.puntos, self.mensaje = [], ""

    def mostrar(self, puntos, mensaje=""):
        self.puntos, self.mensaje = puntos, mensaje
        self.update()

    def paintEvent(self, _):
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(QColor("#e3eff2"))
        pintor.drawRoundedRect(self.rect(), 9, 9)
        if len(self.puntos) < 2:
            pintor.setPen(QColor(GRIS))
            pintor.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.mensaje)
            return
        trazo = self._a_pantalla(self.puntos)
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.setPen(QPen(QColor(MARCA), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        pintor.drawPolyline(QPolygonF(trazo))
        for punto, color, radio in ((trazo[0], VERDE, 9), (trazo[-1], ROJO, 5.5)):  # si coinciden, se ven los dos
            pintor.setPen(QPen(QColor("white"), 2))
            pintor.setBrush(QColor(color))
            pintor.drawEllipse(punto, radio, radio)

    def _a_pantalla(self, puntos):
        """Escala el recorrido al tamaño disponible sin deformarlo."""
        medio = math.radians(sum(p.lat for p in puntos) / len(puntos))
        xs, ys = [p.lon * math.cos(medio) for p in puntos], [-p.lat for p in puntos]
        ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
        margen = 22
        escala = min((self.width() - 2 * margen) / (ancho or 1e-9), (self.height() - 2 * margen) / (alto or 1e-9))
        dx, dy = (self.width() - ancho * escala) / 2, (self.height() - alto * escala) / 2
        return [QPointF((x - min(xs)) * escala + dx, (y - min(ys)) * escala + dy) for x, y in zip(xs, ys, strict=True)]
