"""Materializa tests/_regreso/linea_base.jsonl desde el descubrimiento estructural.

Qué protege: que la línea base provenga del AST real del árbol (errata R0-04-E1),
no de un cardinal escrito a mano. Qué NO protege: el contenido semántico (I-2).

Se usa una única vez al estabilizarse el conjunto de tests propio de R0-04, y no se
congela ningún número: si Wave B/C añaden tests legítimos, la base se regenera.
"""

from __future__ import annotations

from pathlib import Path

from scripts._regreso.descubrimiento import descubrir_tests
from scripts._regreso.registro import Registro


def materializar(raiz: Path) -> int:
    """Escribe linea_base.jsonl (sobrescribiendo) y retiradas.jsonl (vacío).

    Devuelve el número de entradas materializadas. Crea tests/_regreso/.
    """
    dir_datos = raiz / "tests" / "_regreso"
    dir_datos.mkdir(parents=True, exist_ok=True)

    linea_base = dir_datos / "linea_base.jsonl"
    retiradas = dir_datos / "retiradas.jsonl"

    # Sobrescribir la línea base: se regenera completa desde el AST.
    if linea_base.exists():
        linea_base.unlink()

    reg = Registro(linea_base)
    entradas = descubrir_tests(raiz)
    for e in entradas:
        reg.apendix(e)

    # retiradas.jsonl vacío (presente y vacío es válido).
    if not retiradas.exists():
        retiradas.touch()

    return len(entradas)


if __name__ == "__main__":  # pragma: no cover - entrypoint manual
    import sys

    n = materializar(Path("."))
    print(f"linea_base.jsonl: {n} entradas (desde descubrimiento estructural)")
    sys.exit(0)
