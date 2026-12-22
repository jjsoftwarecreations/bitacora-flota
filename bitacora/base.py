"""Base de datos. Todo vive en un solo archivo SQLite, incluidas las fotos.

Es el único módulo que escribe SQL, y no sabe nada de la ventana.
"""

import sqlite3
import unicodedata
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

ESTADOS = ("Operativa", "En mantenimiento", "Fuera de servicio")
TIPOS = ("Avería", "Combustible", "Clima", "Otro")
PRIORIDADES = ("Alta", "Media", "Baja")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS embarcaciones (
    id        INTEGER PRIMARY KEY,
    nombre    TEXT NOT NULL,
    matricula TEXT UNIQUE,
    tipo      TEXT,
    puerto    TEXT,
    capacidad INTEGER CHECK (capacidad > 0),
    estado    TEXT NOT NULL DEFAULT 'Operativa' CHECK (estado IN ('Operativa', 'En mantenimiento', 'Fuera de servicio')),
    notas     TEXT,
    foto      BLOB,
    archivada INTEGER NOT NULL DEFAULT 0
);
-- Nombres y propietarios anteriores: al cambiar uno, el viejo queda aquí.
CREATE TABLE IF NOT EXISTS nombres (
    embarcacion_id INTEGER NOT NULL REFERENCES embarcaciones(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    hasta  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS propietarios (
    embarcacion_id INTEGER NOT NULL REFERENCES embarcaciones(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    desde  TEXT NOT NULL,
    hasta  TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS un_propietario_actual ON propietarios(embarcacion_id) WHERE hasta IS NULL;
CREATE TABLE IF NOT EXISTS personas (
    id             INTEGER PRIMARY KEY,
    nombre         TEXT NOT NULL,
    documento      TEXT UNIQUE,
    cargo          TEXT,
    licencia_vence TEXT,
    notas          TEXT
);
CREATE TABLE IF NOT EXISTS viajes (
    id             INTEGER PRIMARY KEY,
    embarcacion_id INTEGER NOT NULL REFERENCES embarcaciones(id) ON DELETE CASCADE,
    fecha          TEXT NOT NULL,
    puerto         TEXT,
    destino        TEXT,
    descripcion    TEXT,
    recorrido      TEXT  -- un punto por línea, con la hora en UTC
);
CREATE TABLE IF NOT EXISTS tripulacion (
    viaje_id   INTEGER NOT NULL REFERENCES viajes(id) ON DELETE CASCADE,
    persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
    cargo      TEXT,
    PRIMARY KEY (viaje_id, persona_id)
);
CREATE TABLE IF NOT EXISTS novedades (
    id             INTEGER PRIMARY KEY,
    embarcacion_id INTEGER NOT NULL REFERENCES embarcaciones(id) ON DELETE CASCADE,
    fecha          TEXT NOT NULL,
    tipo           TEXT NOT NULL,
    prioridad      TEXT NOT NULL CHECK (prioridad IN ('Alta', 'Media', 'Baja')),
    descripcion    TEXT NOT NULL,
    lat            REAL CHECK (lat BETWEEN -90 AND 90),
    lon            REAL CHECK (lon BETWEEN -180 AND 180),
    resuelta       TEXT
);
CREATE TABLE IF NOT EXISTS documentos (
    id             INTEGER PRIMARY KEY,
    embarcacion_id INTEGER NOT NULL REFERENCES embarcaciones(id) ON DELETE CASCADE,
    nombre         TEXT NOT NULL,
    numero         TEXT,
    vence          TEXT
);
CREATE INDEX IF NOT EXISTS viajes_por_embarcacion ON viajes(embarcacion_id, fecha);
CREATE INDEX IF NOT EXISTS novedades_por_embarcacion ON novedades(embarcacion_id);
CREATE INDEX IF NOT EXISTS tripulacion_por_persona ON tripulacion(persona_id);
"""

# Columnas que se pueden escribir desde los formularios.
CAMPOS = {
    "embarcaciones": ("nombre", "matricula", "tipo", "puerto", "capacidad", "estado", "notas", "foto"),
    "personas": ("nombre", "documento", "cargo", "licencia_vence", "notas"),
    "viajes": ("embarcacion_id", "fecha", "puerto", "destino", "descripcion", "recorrido"),
    "novedades": ("embarcacion_id", "fecha", "tipo", "prioridad", "descripcion", "lat", "lon", "resuelta"),
    "documentos": ("embarcacion_id", "nombre", "numero", "vence"),
}
REPETIDOS = {"embarcaciones.matricula": "Ya hay una embarcación con esa matrícula.",
             "personas.documento": "Ya hay una persona con ese documento.",
             "tripulacion.": "Esa persona ya está en el viaje."}


class DatoInvalido(ValueError):
    """Un dato que la base no acepta, explicado para quien usa el programa."""


def hoy():
    return date.today().isoformat()


def simple(texto):
    """Minúsculas y sin acentos, para que «jose» encuentre a «José»."""
    separado = unicodedata.normalize("NFD", (texto or "").strip().lower())
    return "".join(c for c in separado if not unicodedata.combining(c))


class Base:
    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.ruta)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.create_function("simple", 1, simple, deterministic=True)
        self.conn.executescript(ESQUEMA)

    def cerrar(self, copias=10):
        """Cierra y guarda una copia con fecha. Conserva las últimas."""
        carpeta = self.ruta.parent / "respaldos"
        carpeta.mkdir(exist_ok=True)
        destino = carpeta / f"{self.ruta.stem}_{datetime.now():%Y-%m-%d_%H%M%S}.db"
        with closing(sqlite3.connect(destino)) as copia:
            self.conn.backup(copia)
        self.conn.close()
        for vieja in sorted(carpeta.glob(f"{self.ruta.stem}_*.db"))[:-copias]:
            vieja.unlink()
        return destino

    def filas(self, sql, *valores):
        return self.conn.execute(sql, valores).fetchall()

    def fila(self, sql, *valores):
        return self.conn.execute(sql, valores).fetchone()

    # Guardar y borrar

    def guardar(self, tabla, datos, id_fila=None):
        """Crea o cambia una fila y devuelve su id. Los textos vacíos se guardan como «sin dato»."""
        datos = {c: datos[c] for c in CAMPOS[tabla] if c in datos}
        datos = {c: (v.strip() or None) if isinstance(v, str) else v for c, v in datos.items()}
        try:
            with self.conn:
                if id_fila is None:
                    columnas, marcas = ", ".join(datos), ", ".join("?" * len(datos))
                    sql = f"INSERT INTO {tabla} ({columnas}) VALUES ({marcas})"
                    return self.conn.execute(sql, [*datos.values()]).lastrowid
                if tabla == "embarcaciones" and "nombre" in datos:
                    self._recordar_nombre(id_fila, datos["nombre"])
                cambios = ", ".join(f"{c} = ?" for c in datos)
                self.conn.execute(f"UPDATE {tabla} SET {cambios} WHERE id = ?", [*datos.values(), id_fila])
                return id_fila
        except sqlite3.IntegrityError as error:
            raise DatoInvalido(self._explicar(str(error))) from error

    @staticmethod
    def _explicar(error):
        for columna, mensaje in REPETIDOS.items():
            if columna in error and "UNIQUE" in error:
                return mensaje
        if "NOT NULL" in error:
            return f"Falta un dato obligatorio: {error.rsplit('.', 1)[-1]}."
        return "Hay un dato fuera de lo permitido. Revisa los números y las opciones."

    def _recordar_nombre(self, id_embarcacion, nuevo):
        anterior = self.fila("SELECT nombre FROM embarcaciones WHERE id = ?", id_embarcacion)["nombre"]
        if anterior != nuevo:
            self.conn.execute("INSERT INTO nombres VALUES (?, ?, ?)", (id_embarcacion, anterior, hoy()))

    def borrar(self, tabla, id_fila):
        if tabla not in CAMPOS or tabla == "embarcaciones":
            raise ValueError("Las embarcaciones se archivan, no se borran.")
        with self.conn:
            self.conn.execute(f"DELETE FROM {tabla} WHERE id = ?", (id_fila,))

    def archivar(self, id_embarcacion, archivada=True):
        with self.conn:
            self.conn.execute("UPDATE embarcaciones SET archivada = ? WHERE id = ?", (int(archivada), id_embarcacion))

    def cambiar_propietario(self, id_embarcacion, nombre, desde=None):
        """Cierra el propietario actual y registra el nuevo."""
        desde = desde or hoy()
        with self.conn:
            self.conn.execute("UPDATE propietarios SET hasta = ? WHERE embarcacion_id = ? AND hasta IS NULL",
                              (desde, id_embarcacion))
            self.conn.execute("INSERT INTO propietarios (embarcacion_id, nombre, desde) VALUES (?, ?, ?)",
                              (id_embarcacion, nombre.strip(), desde))

    def embarcar(self, id_viaje, id_persona, cargo=None):
        try:
            with self.conn:
                self.conn.execute("INSERT INTO tripulacion VALUES (?, ?, ?)", (id_viaje, id_persona, cargo or None))
        except sqlite3.IntegrityError as error:
            raise DatoInvalido(self._explicar(str(error))) from error

    def desembarcar(self, id_viaje, id_persona):
        with self.conn:
            self.conn.execute("DELETE FROM tripulacion WHERE viaje_id = ? AND persona_id = ?", (id_viaje, id_persona))

    # Consultas

    def embarcaciones(self, texto="", estado="", puerto="", archivadas=False):
        return self.filas(
            """SELECT e.id, e.nombre, e.matricula, e.tipo, e.puerto, e.capacidad, e.estado, e.archivada,
                      p.nombre AS propietario,
                      (SELECT MAX(fecha) FROM viajes WHERE embarcacion_id = e.id) AS ultimo_viaje,
                      (SELECT COUNT(*) FROM novedades WHERE embarcacion_id = e.id AND resuelta IS NULL) AS abiertas
               FROM embarcaciones e LEFT JOIN propietarios p ON p.embarcacion_id = e.id AND p.hasta IS NULL
               WHERE e.archivada = ? AND (? = '' OR e.estado = ?) AND (? = '' OR e.puerto = ?)
                 AND instr(simple(e.nombre || ' ' || coalesce(e.matricula, '') || ' ' || coalesce(p.nombre, '')), simple(?))
               ORDER BY simple(e.nombre)""",
            int(archivadas), estado, estado, puerto, puerto, texto)

    def embarcacion(self, id_embarcacion):
        return self.fila("SELECT * FROM embarcaciones WHERE id = ?", id_embarcacion)

    def puertos(self):
        return [f[0] for f in self.filas("SELECT DISTINCT puerto FROM embarcaciones WHERE puerto IS NOT NULL ORDER BY 1")]

    def propietarios(self, id_embarcacion):
        return self.filas("SELECT * FROM propietarios WHERE embarcacion_id = ? ORDER BY desde DESC, rowid DESC", id_embarcacion)

    def nombres(self, id_embarcacion):
        return self.filas("SELECT * FROM nombres WHERE embarcacion_id = ? ORDER BY rowid DESC", id_embarcacion)

    def viajes(self, id_embarcacion):
        return self.filas(
            """SELECT v.*, (SELECT COUNT(*) FROM tripulacion WHERE viaje_id = v.id) AS tripulantes
               FROM viajes v WHERE embarcacion_id = ? ORDER BY fecha DESC, id DESC""", id_embarcacion)

    def tripulacion(self, id_viaje):
        return self.filas(
            """SELECT p.id, p.nombre, coalesce(t.cargo, p.cargo) AS cargo FROM tripulacion t
               JOIN personas p ON p.id = t.persona_id WHERE t.viaje_id = ? ORDER BY simple(p.nombre)""", id_viaje)

    def personas(self, texto=""):
        return self.filas(
            """SELECT p.*, COUNT(v.id) AS viajes, COUNT(DISTINCT v.embarcacion_id) AS embarcaciones, MAX(v.fecha) AS ultimo
               FROM personas p LEFT JOIN tripulacion t ON t.persona_id = p.id LEFT JOIN viajes v ON v.id = t.viaje_id
               WHERE instr(simple(p.nombre || ' ' || coalesce(p.documento, '')), simple(?))
               GROUP BY p.id ORDER BY simple(p.nombre)""", texto)

    def viajes_de(self, id_persona):
        return self.filas(
            """SELECT v.fecha, e.nombre AS embarcacion, v.puerto, v.destino, coalesce(t.cargo, p.cargo) AS cargo
               FROM tripulacion t JOIN personas p ON p.id = t.persona_id
               JOIN viajes v ON v.id = t.viaje_id JOIN embarcaciones e ON e.id = v.embarcacion_id
               WHERE t.persona_id = ? ORDER BY v.fecha DESC""", id_persona)

    def novedades(self, id_embarcacion=None, tipo="", solo_abiertas=False):
        return self.filas(
            """SELECT n.*, e.nombre AS embarcacion, e.puerto FROM novedades n JOIN embarcaciones e ON e.id = n.embarcacion_id
               WHERE (? IS NULL OR n.embarcacion_id = ?) AND (? = '' OR n.tipo = ?) AND (? = 0 OR n.resuelta IS NULL)
                 AND (e.archivada = 0 OR ? IS NOT NULL)
               ORDER BY n.resuelta IS NOT NULL, n.fecha DESC, n.id DESC""",
            id_embarcacion, id_embarcacion, tipo, tipo, int(solo_abiertas), id_embarcacion)

    def documentos(self, id_embarcacion):
        return self.filas("SELECT * FROM documentos WHERE embarcacion_id = ? ORDER BY vence IS NULL, vence", id_embarcacion)

    # Resumen de toda la flota

    def cifras(self):
        return self.fila(
            """SELECT (SELECT COUNT(*) FROM embarcaciones WHERE archivada = 0) AS embarcaciones,
                      (SELECT COUNT(*) FROM embarcaciones WHERE archivada = 0 AND estado = 'Operativa') AS operativas,
                      (SELECT COUNT(*) FROM viajes WHERE fecha BETWEEN date('now', 'localtime', '-30 days')
                                                               AND date('now', 'localtime')) AS viajes,
                      COUNT(n.id) AS abiertas, coalesce(SUM(n.prioridad = 'Alta'), 0) AS urgentes
               FROM novedades n JOIN embarcaciones e ON e.id = n.embarcacion_id
               WHERE n.resuelta IS NULL AND e.archivada = 0""")

    def viajes_por_mes(self, meses=12):
        """Los últimos meses, incluidos los que no tuvieron viajes."""
        return self.filas(
            """WITH RECURSIVE serie(mes, n) AS (
                   SELECT date('now', 'localtime', 'start of month'), 1
                   UNION ALL SELECT date(mes, '-1 month'), n + 1 FROM serie WHERE n < ?)
               SELECT substr(mes, 1, 7) AS mes, (SELECT COUNT(*) FROM viajes WHERE substr(fecha, 1, 7) = substr(mes, 1, 7)) AS total
               FROM serie ORDER BY mes""", meses)

    def abiertas_por_tipo(self):
        return self.filas(
            """SELECT n.tipo, SUM(n.prioridad = 'Alta') AS alta, SUM(n.prioridad = 'Media') AS media,
                      SUM(n.prioridad = 'Baja') AS baja
               FROM novedades n JOIN embarcaciones e ON e.id = n.embarcacion_id
               WHERE n.resuelta IS NULL AND e.archivada = 0 GROUP BY n.tipo ORDER BY COUNT(*) DESC""")

    def vencimientos(self, dias=60):
        """Documentos y licencias vencidos o por vencer, del más urgente al menos urgente."""
        return self.filas(
            """SELECT * FROM (
                   SELECT d.nombre AS que, e.nombre AS de_quien, d.vence FROM documentos d
                   JOIN embarcaciones e ON e.id = d.embarcacion_id WHERE e.archivada = 0
                   UNION ALL SELECT 'Licencia', nombre, licencia_vence FROM personas)
               WHERE vence <= date('now', 'localtime', '+' || ? || ' days') ORDER BY vence""", dias)
