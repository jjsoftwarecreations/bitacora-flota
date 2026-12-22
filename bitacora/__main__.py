"""Abre la bitácora. Con --demo usa datos inventados en una carpeta temporal."""

import argparse
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path


def main(argumentos=None):
    p = argparse.ArgumentParser(prog="bitacora", description=__doc__)
    p.add_argument("--demo", action="store_true", help="prueba el programa con datos inventados que se borran al cerrar")
    p.add_argument("--datos", type=Path, default=Path.home() / "Bitácora de flota" / "bitacora.db",
                   help="archivo donde se guarda todo")
    a = p.parse_args(argumentos)

    from .base import Base
    from .ventana.principal import Ventana, crear_aplicacion
    aplicacion = crear_aplicacion(sys.argv[:1])
    with tempfile.TemporaryDirectory(prefix="bitacora_", ignore_cleanup_errors=True) if a.demo else nullcontext() as temporal:
        base = Base(Path(temporal) / "demostracion.db" if a.demo else a.datos)
        if a.demo:
            from .demo import cargar
            cargar(base)
        try:
            ventana = Ventana(base)
            ventana.show()
            return aplicacion.exec()
        finally:
            base.cerrar()


if __name__ == "__main__":
    sys.exit(main())
