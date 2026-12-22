"""Ventana principal: menú a la izquierda y la página elegida a la derecha."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QDir, Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from .ficha import Ficha
from .paginas import Embarcaciones, Novedades, Personas, Resumen
from .piezas import etiqueta


class Ventana(QMainWindow):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.setWindowTitle("Bitácora de flota")
        self.resize(1280, 800)
        diferencia = round(datetime.now().astimezone().utcoffset().total_seconds() / 3600)
        self.paginas = {"Resumen": Resumen(base), "Embarcaciones": Embarcaciones(base), "Personas": Personas(base),
                        "Novedades": Novedades(base)}
        self.ficha = Ficha(base, diferencia)
        self.pila = QStackedWidget()
        for pagina in (*self.paginas.values(), self.ficha):
            self.pila.addWidget(pagina)

        lado = QWidget(objectName="lado")
        lado.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        lado.setFixedWidth(210)
        menu = QVBoxLayout(lado, spacing=4)
        menu.setContentsMargins(12, 22, 12, 18)
        menu.addWidget(etiqueta("Bitácora de flota", "marca"))
        menu.addSpacing(18)
        self.botones = {}
        for nombre in self.paginas:
            b = self.botones[nombre] = QPushButton(nombre, checkable=True, cursor=Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _, n=nombre: self.ir(n))
            menu.addWidget(b)
        menu.addStretch(1)
        menu.addWidget(etiqueta(f"Datos en\n{base.ruta.name}", ajustar=True))

        centro = QWidget()
        linea = QHBoxLayout(centro, spacing=0)
        linea.setContentsMargins(0, 0, 0, 0)
        linea.addWidget(lado)
        linea.addWidget(self.pila, 1)
        self.setCentralWidget(centro)
        self.paginas["Embarcaciones"].abrir.connect(self.abrir_ficha)
        self.ficha.volver.connect(lambda: self.ir("Embarcaciones"))
        self.ir("Resumen")

    def ir(self, nombre):
        for otro, b in self.botones.items():
            b.setChecked(otro == nombre)
        self.paginas[nombre].refrescar()
        self.pila.setCurrentWidget(self.paginas[nombre])

    def abrir_ficha(self, id_embarcacion):
        self.ficha.mostrar(id_embarcacion)
        self.pila.setCurrentWidget(self.ficha)


def crear_aplicacion(argumentos=()):
    aplicacion = QApplication.instance() or QApplication([*argumentos])
    aplicacion.setApplicationName("Bitácora de flota")
    aplicacion.setStyle("Fusion")
    carpeta = Path(__file__).parent
    QDir.addSearchPath("iconos", str(carpeta))
    aplicacion.setStyleSheet((carpeta / "estilo.qss").read_text(encoding="utf-8"))
    letra = aplicacion.font()
    letra.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Inter", letra.family()])
    aplicacion.setFont(letra)
    return aplicacion
