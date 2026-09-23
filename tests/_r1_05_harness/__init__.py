"""Paquete de helpers de test de R1-05 (datos y utilidades, **sin** procesos).

Este directorio empieza por ``_``, así que el globo de recolección de pytest
(``test_*.py``) no recoge nada de aquí: son helpers, no tests.

Qué contiene:

- ``storage``: helpers sobre ``tmp_path`` para crear campañas mínimas y leer
  bytes/``sha256``/inventario físico.
- ``asserts``: aserciones físicas (orden de ``fsync``, publicación atómica, sin
  ``.tmp`` residual, bytes exactos, prefijo por ``sha256``).

Qué NO contiene y por qué: la orquestación de procesos reales vive **fuera** de
``tests/**`` (``scripts/r1_05/crash_harness.py``), porque I-3
(``scripts/_regreso/supresion.py``) prohíbe ``subprocess`` dentro de ``tests/**``.
Los tests importan el harness por import y no tocan ``subprocess``.

Igual que ``tests/_regreso/__init__.py``, este módulo añade la raíz del repo a
``sys.path`` para poder importar ``scripts.r1_05.*`` bajo ``pytest`` pelado.
"""

from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent.parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))
