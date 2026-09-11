"""Paquete de datos del contrato de regresión R0-04.

Este módulo existe solo para que los tests de regresión puedan importar
``tests._regreso.materializar_linea_base`` (y otros helpers) como paquete, sin
añadir la raíz del repo a ``sys.path`` en cada test. El directorio vive bajo
``tests/`` y su nombre empieza por ``_``, así que el globo de recolección
(``test_*.py``) no recoge nada de aquí: los archivos ``linea_base.jsonl`` y
``retiradas.jsonl`` son datos, no tests.

Qué protege: la separación lógica/datos del §9 (datos bajo tests/, lógica bajo
scripts/). Qué NO protege: el contenido semántico de la línea base (I-2/I-6).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Permite `from scripts._regreso.materializar_linea_base import materializar`
# cuando los tests se ejecutan desde la raíz del repo sin instalar el paquete.
_RAIZ = Path(__file__).resolve().parent.parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))
