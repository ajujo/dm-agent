"""Materializa tests/_regreso/linea_base.jsonl desde el descubrimiento estructural.

Qué protege: que la línea base provenga del AST real del árbol (errata R0-04-E1),
no de un cardinal escrito a mano. Qué NO protege: el contenido semántico (I-2).

Se usa una única vez al estabilizarse el conjunto de tests propio de R0-04, y no se
congela ningún número: si Wave B/C añaden tests legítimos, la base se regenera.
"""

from __future__ import annotations

from pathlib import Path

from scripts._regreso.descubrimiento import (
    descubrir_fixtures,
    descubrir_helpers,
    descubrir_hooks,
    descubrir_tests,
)
from scripts._regreso.paridad import ParidadFallida, verificar_paridad
from scripts._regreso.registro import Registro


def materializar(raiz: Path, *, chequear_paridad: bool = True) -> int:
    """Escribe linea_base.jsonl (sobrescribiendo) y retiradas.jsonl (vacío).

    Materializa los cuatro universos derivados (§5): tests, helpers, fixtures y
    hooks. Cada miembro lleva su identidad canónica y sus métricas AST; la base
    es la fuente de verdad para I-7a/I-7b (desaparición sin retirada y
    debilitamiento de miembros con comprobaciones).

    Con ``chequear_paridad`` (por defecto) ejecuta el candado de paridad
    AST vs pytest --collect-only antes de escribir: una base materializada sobre
    un descubrimiento ciego congelaría el bug de v1, así que la discrepancia
    aborta. Los tests de refutación lo desactivan: mutan el árbol (borran defs,
    vacían helpers) y re-materializan para regenerar la línea base contra el
    árbol ya mutado; ahí pytest --collect-only no puede ejecutarse sobre un
    fichero con una def eliminada a media función, y la paridad ya se verificó
    en la materialización original.

    Devuelve el número de entradas materializadas. Crea tests/_regreso/.
    """
    dir_datos = raiz / "tests" / "_regreso"
    dir_datos.mkdir(parents=True, exist_ok=True)

    linea_base = dir_datos / "linea_base.jsonl"
    retiradas = dir_datos / "retiradas.jsonl"

    # Sobrescribir la línea base: se regenera completa desde el AST.
    if linea_base.exists():
        linea_base.unlink()

    # Candado de paridad (I-1 / R-4): el universo se deriva del AST, y este
    # candado demuestra que el AST no es ciego a una categoría comparándolo con
    # pytest --collect-only. Aborta si hay discrepancia: materializar una base
    # sobre un descubrimiento ciego sería congelar el bug de v1.
    if chequear_paridad:
        # La paridad ejecuta pytest sobre la raíz: si el árbol importa
        # scripts._regreso, la raíz debe estar en sys.path del proceso hijo.
        # Se añade al frente (no se hereda): un PYTHONPATH heredado podría
        # apuntar a otro repo con su propio scripts/ y falsear la paridad.
        try:
            verificar_paridad(raiz, extra_pythonpath=str(raiz.resolve()))
        except ParidadFallida as e:
            raise SystemExit(f"materializar abortada (paridad AST vs --collect-only): {e}") from e

    reg = Registro(linea_base)
    entradas = sorted(
        {
            e["id"]: e
            for e in [
                *descubrir_tests(raiz),
                *descubrir_helpers(raiz),
                *descubrir_fixtures(raiz),
                *descubrir_hooks(raiz),
            ]
        }.values(),
        key=lambda e: e["id"],
    )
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
