"""Parser de dependencias de targets del Makefile para R0-04 (I-5).

Qué protege: que el verificador de línea base siga cableado en `check:` sin
ejecutar `make` — se lee el Makefile como texto, lo que es verificable desde
pytest.
Qué NO protege: que las dependencias del target sean correctas semánticamente
(p. ej. que `lint` haga lo que la SPEC dice); solo la presencia de tokens.

Detalle crítico (lección R0-03): el nombre del target se ancla EXACTO antes de
los dos puntos, de modo que `check` no confunda con `check-config:` ni ningún
otro target que lo tenga como prefijo. Las dependencias son los tokens de la
misma línea tras los dos puntos (Makefile:22 = `check: lint test check-config`).
"""

from __future__ import annotations

import re
from pathlib import Path


def leer_dependencias(ruta_makefile: Path, target: str) -> list[str] | None:
    """Devuelve las dependencias de un target, o None si el target no existe.

    Reglas de anclaje:
    - La línea debe empezar por el nombre exacto del target (sin espacios ni
      prefijos), seguido de `:`. Así `check` no casa con `check-config:` y
      viceversa.
    - Se ignoran líneas en blanco y comentarios (`#`).
    - Las dependencias son los tokens separados por espacios tras el primer
      `:`, descartando comentarios de línea (` # ...`) y variables make
      (`$(...)`/`${...}`) que no son tokens simples.

    No ejecuta make: solo lectura de texto.
    """
    if not ruta_makefile.is_file():
        return None
    patron = re.compile(
        r"^" + re.escape(target) + r":(?![\w-])",  # ancla exacta antes del ':'
        re.MULTILINE,
    )
    for linea in ruta_makefile.read_text(encoding="utf-8").splitlines():
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        m = patron.match(linea)
        if not m:
            continue
        resto = linea[m.end() :]
        # Quitar comentario de línea (un '#' precedido de espacio o al inicio).
        hash_idx = _buscar_comentario(resto)
        if hash_idx != -1:
            resto = resto[:hash_idx]
        deps = [t for t in resto.split() if t and not t.startswith("$")]
        return deps
    return None


def _buscar_comentario(texto: str) -> int:
    """Índice del primer '#' que empieza un comentario (no dentro de '$(...)')."""
    en_variable = 0
    for i, ch in enumerate(texto):
        if ch == "$":
            en_variable += 1
        elif ch in ")}" and en_variable > 0:
            en_variable -= 1
        elif ch == "#" and en_variable == 0 and (i == 0 or texto[i - 1] in " \t"):
            # '#' solo es comentario al inicio o tras espacio.
            return i
    return -1
