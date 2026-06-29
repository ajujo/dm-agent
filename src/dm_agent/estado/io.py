"""Utilidades de E/S atómica para el paquete estado."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def _escribir_json_atomico(ruta: Path, texto: str) -> None:
    """Escribe `texto` de forma atómica (tmp + fsync + replace)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_nombre = tempfile.mkstemp(dir=str(ruta.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_nombre, ruta)
    except BaseException:
        Path(tmp_nombre).unlink(missing_ok=True)
        raise
