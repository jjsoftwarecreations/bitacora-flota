# Bitácora de flota

[![pruebas](https://github.com/jjsoftwarecreations/bitacora-flota/actions/workflows/pruebas.yml/badge.svg)](https://github.com/jjsoftwarecreations/bitacora-flota/actions/workflows/pruebas.yml)

Programa de escritorio para llevar el control de una flota pequeña: embarcaciones, viajes, tripulación, averías y documentos por vencer. Funciona sin internet y guarda todo, incluidas las fotos, en un solo archivo.

**Offline logbook for a small fleet: boats, trips, crew, incidents and GPS tracks.** [More in English](#in-english)

![Demostración: se abre la ficha de una embarcación, se pega un registro de GPS y el programa dibuja y mide el recorrido](docs/demo.gif)

## Qué hace

- Muestra cuántas embarcaciones están operativas, qué averías siguen abiertas y qué permisos o licencias están por vencer.
- Guarda una ficha por embarcación, con foto, propietario y los nombres y dueños anteriores.
- Registra cada viaje con su tripulación y su recorrido. Los puntos del GPS se pegan tal como salen del equipo: el programa los limpia, los dibuja y calcula distancia y velocidad.
- Exporta recorridos animados y mapas de novedades a Google Earth.
- Indica en qué viajes y embarcaciones ha estado cada persona.
- Hace una copia de seguridad cada vez que se cierra.

![Viaje con su recorrido dibujado, la distancia y las personas a bordo](docs/viaje.png)

![Ficha de una embarcación](docs/ficha.png)

## Pruébalo

Necesitas Python 3.11 o superior. La demostración abre una flota inventada que se borra al cerrar:

```bash
git clone https://github.com/jjsoftwarecreations/bitacora-flota
cd bitacora-flota
pip install .
python -m bitacora --demo
```

En Windows también puedes usar `ejecutar.bat`, o `ejecutar.bat demo` para la demostración.

Sin `--demo`, los datos se guardan en tu carpeta personal, en `Bitácora de flota`. Para usar otro lugar, como una carpeta que se sincroniza, indica el archivo:

```bash
python -m bitacora --datos "D:/Flota/bitacora.db"
```

Ábrelo desde una sola computadora a la vez.

## Cómo está organizado

```
bitacora/base.py        Base de datos. El único lugar con SQL
bitacora/geo.py         Coordenadas, limpieza del GPS y distancias
bitacora/kmz.py         Archivos de Google Earth
bitacora/imagenes.py    Reduce las fotos antes de guardarlas
bitacora/ventana/       Interfaz con PySide6
bitacora/demo.py        Flota inventada
```

- La interfaz nunca escribe SQL y la base no sabe que existe una ventana. Por eso cada parte se prueba por separado.
- La propia base impide datos contradictorios, como dos propietarios actuales o la misma matrícula en dos embarcaciones.
- Al guardar una foto se eliminan sus datos ocultos, incluida la ubicación donde se tomó.

## Pruebas

```bash
pip install -e ".[dev]"
pytest
```

Son 37 pruebas. Incluyen recorridos completos por la ventana, como registrar una embarcación, su viaje y su tripulación. En GitHub corren en Windows y Linux con cada cambio.

## In English

Offline desktop app for managing a small fleet: boats, trips, crew, incidents and expiring documents. It cleans raw GPS text, draws routes, measures distance and speed, and exports animated tracks to Google Earth. Built with Python, PySide6 (Qt) and SQLite. All sample data is made up.

---

© 2026 JJ Software Creations. Código publicado como muestra de trabajo. Todos los derechos reservados.
