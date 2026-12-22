"""Ficha de una embarcación: datos, viajes, novedades y documentos."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QGridLayout, QMessageBox, QSplitter, QTabWidget, QVBoxLayout, QWidget

from .. import geo, kmz
from .paginas import COLOR_ESTADO, Pagina, campos_embarcacion, campos_novedad, fila_novedad
from .piezas import Campo, Formulario, Foto, Tabla, VistaRecorrido, boton, confirmar, etiqueta, fecha, fila, hoja, vencimiento

ZONAS = tuple((h, f"UTC{h:+d}" if h else "UTC") for h in range(-11, 13))


class Ficha(Pagina):
    volver = Signal()

    def __init__(self, base, diferencia_horaria=0):
        super().__init__(base, "")
        self.id, self.diferencia_horaria = None, diferencia_horaria
        self.boton_archivar = boton("Archivar", self.archivar)
        self.poner_acciones(boton("Volver a la lista", self.volver.emit), boton("Editar", self.editar), self.boton_archivar)
        self.pestanas = QTabWidget()
        for nombre, armar in (("Datos", self._datos), ("Viajes", self._viajes), ("Novedades", self._novedades),
                              ("Documentos", self._documentos)):
            self.pestanas.addTab(armar(), nombre)
        self.columna.addWidget(self.pestanas)

    def mostrar(self, id_embarcacion):
        self.id = id_embarcacion
        self.pestanas.setCurrentIndex(0)
        self.refrescar()

    def refrescar(self):
        if self.id is None:
            return
        e = self.e = self.base.embarcacion(self.id)
        self.titulo.setText(e["nombre"] + (" (archivada)" if e["archivada"] else ""))
        self.boton_archivar.setText("Restaurar" if e["archivada"] else "Archivar")
        self.foto.mostrar(e["foto"])
        propietarios, nombres = self.base.propietarios(self.id), self.base.nombres(self.id)
        actual = next((p["nombre"] for p in propietarios if not p["hasta"]), "")
        for clave, valor in {"matricula": e["matricula"], "tipo": e["tipo"], "puerto": e["puerto"], "propietario": actual,
                             "capacidad": f"{e['capacidad']} personas" if e["capacidad"] else "",
                             "estado": f"<b style='color:{COLOR_ESTADO[e['estado']]}'>{e['estado']}</b>", "notas": e["notas"]}.items():
            self.datos[clave].setText(valor or "Sin dato")
        self.antes.mostrar([(i, ["Propietario", p["nombre"], fecha(p["desde"]), fecha(p["hasta"])])
                            for i, p in enumerate(propietarios) if p["hasta"]]
                           + [(-1 - i, ["Nombre", n["nombre"], "", fecha(n["hasta"])]) for i, n in enumerate(nombres)])

        self.lista_viajes = {v["id"]: v for v in self.base.viajes(self.id)}
        self.viajes.mostrar([(v["id"], [fecha(v["fecha"]), v["puerto"], v["destino"], v["tripulantes"] or "",
                                        "Sí" if v["recorrido"] else ""]) for v in self.lista_viajes.values()])
        self.lista_novedades = {n["id"]: n for n in self.base.novedades(self.id)}
        self.novedades.mostrar([fila_novedad(n, con_embarcacion=False) for n in self.lista_novedades.values()])
        self.lista_documentos = {d["id"]: d for d in self.base.documentos(self.id)}
        self.documentos.mostrar([(d["id"], [d["nombre"], d["numero"], vencimiento(d["vence"])])
                                 for d in self.lista_documentos.values()])

    # Datos

    def _datos(self):
        pagina = QWidget()
        rejilla = QGridLayout(pagina, spacing=16)
        rejilla.setContentsMargins(0, 14, 0, 0)
        self.foto = Foto(400, 280)
        self.foto.cambiada.connect(lambda contenido: self.base.guardar("embarcaciones", {"foto": contenido}, self.id))
        rejilla.addWidget(self.foto, 0, 0)
        detalle = QGridLayout(horizontalSpacing=22, verticalSpacing=11)
        self.datos = {}
        for n, (clave, nombre) in enumerate((("estado", "Estado"), ("matricula", "Matrícula"), ("tipo", "Tipo"),
                                             ("puerto", "Puerto base"), ("capacidad", "Capacidad"),
                                             ("propietario", "Propietario"), ("notas", "Notas"))):
            self.datos[clave] = etiqueta("", ajustar=True)
            detalle.addWidget(etiqueta(nombre, "suave"), n, 0, Qt.AlignmentFlag.AlignTop)
            detalle.addWidget(self.datos[clave], n, 1)
        detalle.setColumnStretch(1, 1)
        detalle.setRowStretch(7, 1)
        rejilla.addWidget(hoja(detalle, fila(boton("Cambiar propietario", self.cambiar_propietario), None)), 0, 1)
        rejilla.addWidget(etiqueta("Nombres y propietarios anteriores", "subtitulo"), 1, 0, 1, 2)
        self.antes = Tabla(["Dato", "Valor anterior", "Desde", "Hasta"], "No ha cambiado de nombre ni de propietario.")
        rejilla.addWidget(self.antes, 2, 0, 1, 2)
        rejilla.setColumnStretch(1, 1)
        rejilla.setRowStretch(2, 1)
        return pagina

    def _formulario(self, titulo, campos, valores, guardar, nota=""):
        if Formulario(self, titulo, campos, valores, guardar, nota).exec():
            self.refrescar()

    def editar(self):
        self._formulario("Editar embarcación", campos_embarcacion(self.base), dict(self.e),
                         lambda d: self.base.guardar("embarcaciones", d, self.id))

    def cambiar_propietario(self):
        self._formulario("Cambiar propietario", [Campo("nombre", "Nuevo propietario", obligatorio=True),
                                                 Campo("desde", "Desde", "fecha", obligatorio=True)], {},
                         lambda d: self.base.cambiar_propietario(self.id, d["nombre"], d["desde"]),
                         "El propietario actual pasa a la lista de anteriores.")

    def archivar(self):
        if self.e["archivada"] or confirmar(self, f"¿Archivar {self.e['nombre']}? Deja de salir en las listas, pero no se "
                                                  "borra: puedes restaurarla cuando quieras.", "Archivar"):
            self.base.archivar(self.id, not self.e["archivada"])
            self.refrescar()

    # Viajes

    def _viajes(self):
        self.viajes = Tabla(["Fecha", "Salió de", "Destino", "A bordo", "Ruta"], "Todavía no hay viajes.",
                            al_abrir=lambda _: self.editar_viaje(), al_elegir=self._viaje_elegido)
        self.recorrido = VistaRecorrido()
        self.medidas = etiqueta("", "suave", ajustar=True)
        self.tripulacion = Tabla(["Nombre", "Cargo"], "Sin tripulación registrada.")
        self.botones_viaje = [boton("Editar", self.editar_viaje), boton("Borrar", self.borrar_viaje),
                              boton("Pegar recorrido", self.pegar_recorrido), boton("Agregar persona", self.embarcar),
                              boton("Quitar", self.desembarcar)]
        editar, borrar, pegar, agregar, quitar = self.botones_viaje
        self.boton_kmz = boton("Exportar a Google Earth", self.exportar_recorrido)

        izquierda, derecha = QWidget(), QWidget()
        columna = QVBoxLayout(izquierda, spacing=10)
        columna.setContentsMargins(0, 14, 8, 0)
        columna.addLayout(fila(boton("Nuevo viaje", self.nuevo_viaje, principal=True), None, editar, borrar))
        columna.addWidget(self.viajes)
        columna = QVBoxLayout(derecha, spacing=10)
        columna.setContentsMargins(8, 14, 0, 0)
        columna.addLayout(fila(etiqueta("Recorrido", "subtitulo"), None, pegar, self.boton_kmz))
        columna.addWidget(self.recorrido, 3)
        columna.addWidget(self.medidas)
        columna.addLayout(fila(etiqueta("A bordo", "subtitulo"), None, agregar, quitar))
        columna.addWidget(self.tripulacion, 2)
        division = QSplitter()
        division.addWidget(izquierda)
        division.addWidget(derecha)
        division.setSizes([540, 460])
        return division

    def _viaje_elegido(self, id_viaje):
        for b in self.botones_viaje:
            b.setEnabled(id_viaje is not None)
        viaje = self.lista_viajes.get(id_viaje)
        self.puntos = geo.leer_recorrido(viaje["recorrido"] or "") if viaje else []
        self.recorrido.mostrar(self.puntos, "Este viaje no tiene recorrido." if viaje else "Elige un viaje para ver su recorrido.")
        self.boton_kmz.setEnabled(bool(self.puntos))
        notas = (viaje and viaje["descripcion"]) or ""
        if self.puntos:
            distancia, horas, nudos = (f"{n:.1f}".replace(".", ",") for n in geo.resumen(self.puntos))
            notas = f"{distancia} millas náuticas en {horas} horas, a {nudos} nudos en promedio. {notas}"
        self.medidas.setText(notas)
        self.tripulacion.mostrar([(t["id"], [t["nombre"], t["cargo"]]) for t in self.base.tripulacion(id_viaje)] if viaje else [])

    def _campos_viaje(self):
        puertos = tuple(self.base.puertos())
        return [Campo("fecha", "Fecha", "fecha", obligatorio=True), Campo("puerto", "Salió de", "sugerencias", puertos),
                Campo("destino", "Destino", "sugerencias", puertos), Campo("descripcion", "Notas", "parrafo")]

    def nuevo_viaje(self):
        self._formulario("Nuevo viaje", self._campos_viaje(), {"puerto": self.e["puerto"]},
                         lambda d: self.base.guardar("viajes", d | {"embarcacion_id": self.id}))

    def editar_viaje(self):
        id_viaje = self.viajes.elegida()
        self._formulario("Editar viaje", self._campos_viaje(), dict(self.lista_viajes[id_viaje]),
                         lambda d: self.base.guardar("viajes", d, id_viaje))

    def borrar_viaje(self):
        viaje = self.lista_viajes[self.viajes.elegida()]
        if confirmar(self, f"¿Borrar el viaje del {fecha(viaje['fecha'])}? Esto no se puede deshacer.", "Borrar"):
            self.base.borrar("viajes", viaje["id"])
            self.refrescar()

    def pegar_recorrido(self):
        id_viaje = self.viajes.elegida()

        def guardar(datos):
            puntos = geo.leer_recorrido(datos["recorrido"])
            if len(puntos) < 2 and datos["recorrido"].strip():
                raise ValueError("No se encontraron puntos. Cada línea debe tener fecha, hora, latitud y longitud.")
            self.base.guardar("viajes", {"recorrido": geo.escribir_recorrido(puntos)}, id_viaje)
        self._formulario("Recorrido del viaje", [Campo("recorrido", "Puntos", "parrafo")], dict(self.lista_viajes[id_viaje]), guardar,
                         "Copia los puntos de tu GPS y pégalos aquí, sin arreglarlos. La hora se toma como UTC. "
                         "Ejemplo de línea: 2026-06-12 14:30  9,9312  -84,8527")

    def embarcar(self):
        id_viaje = self.viajes.elegida()
        personas = tuple((p["id"], p["nombre"]) for p in self.base.personas())
        if not personas:
            QMessageBox.information(self, "Agregar persona", "Primero registra a la persona en la sección Personas.")
            return
        self._formulario("Agregar persona al viaje", [Campo("persona", "Persona", "lista", personas, True),
                                                      Campo("cargo", "Cargo en este viaje")], {},
                         lambda d: self.base.embarcar(id_viaje, d["persona"], d["cargo"]),
                         "Si dejas el cargo vacío, se usa el habitual de la persona.")

    def desembarcar(self):
        if self.tripulacion.elegida() is not None:
            self.base.desembarcar(self.viajes.elegida(), self.tripulacion.elegida())
            self.refrescar()

    def exportar_recorrido(self):
        viaje = self.lista_viajes[self.viajes.elegida()]
        nombre = f"{self.e['nombre']} {viaje['fecha']}"
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar recorrido", f"{nombre}.kmz", "Google Earth (*.kmz)")
        if not ruta:
            return

        def guardar(datos):
            self.diferencia_horaria = datos["zona"]
            kmz.exportar_recorrido(nombre, self.puntos, ruta, datos["zona"])
        Formulario(self, "Hora local", [Campo("zona", "Mostrar las horas en", "lista", ZONAS)],
                   {"zona": self.diferencia_horaria}, guardar, "El GPS guarda la hora universal. Elige la de tu país.").exec()

    # Novedades y documentos

    def _lista_con_botones(self, tabla, *botones):
        pagina = QWidget()
        columna = QVBoxLayout(pagina, spacing=10)
        columna.setContentsMargins(0, 14, 0, 0)
        columna.addLayout(fila(*botones))
        columna.addWidget(tabla)
        return pagina

    def _novedades(self):
        editar = boton("Editar", lambda: self.editar_novedad(self.novedades.elegida()))
        self.novedades = Tabla(["Fecha", "Tipo", "Prioridad", "Estado", "Qué pasó"], "Sin novedades.",
                               al_abrir=self.editar_novedad, al_elegir=lambda i: editar.setEnabled(i is not None))
        return self._lista_con_botones(self.novedades, boton("Nueva novedad", lambda: self.editar_novedad(None), True), None, editar)

    def editar_novedad(self, id_novedad):
        self._formulario("Editar novedad" if id_novedad else "Nueva novedad", campos_novedad([self.e]),
                         dict(self.lista_novedades[id_novedad]) if id_novedad else {},
                         lambda d: self.base.guardar("novedades", d, id_novedad))

    def _documentos(self):
        editar = boton("Editar", lambda: self.editar_documento(self.documentos.elegida()))
        borrar = boton("Borrar", self.borrar_documento)

        def elegido(id_documento):
            editar.setEnabled(id_documento is not None)
            borrar.setEnabled(id_documento is not None)
        self.documentos = Tabla(["Documento", "Número", "Vence"], "Agrega permisos, seguros o certificados para que el resumen "
                                "avise cuando estén por vencer.", al_abrir=self.editar_documento, al_elegir=elegido)
        return self._lista_con_botones(self.documentos, boton("Nuevo documento", lambda: self.editar_documento(None), True), None,
                                       editar, borrar)

    def editar_documento(self, id_documento):
        campos = [Campo("nombre", "Documento", "sugerencias", ("Seguro", "Permiso de navegación", "Certificado de inspección"), True),
                  Campo("numero", "Número"), Campo("vence", "Vence", "fecha")]
        self._formulario("Editar documento" if id_documento else "Nuevo documento", campos,
                         dict(self.lista_documentos[id_documento]) if id_documento else {},
                         lambda d: self.base.guardar("documentos", d | {"embarcacion_id": self.id}, id_documento))

    def borrar_documento(self):
        documento = self.lista_documentos[self.documentos.elegida()]
        if confirmar(self, f"¿Borrar «{documento['nombre']}»? Esto no se puede deshacer.", "Borrar"):
            self.base.borrar("documentos", documento["id"])
            self.refrescar()
