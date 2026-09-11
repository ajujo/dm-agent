#!/usr/bin/env python3
"""Solo añade entradas nuevas a la línea base de regresión (R0-04).

Uso:
    python scripts/actualizar_linea_base.py [--raiz DIR]

Qué protege (I-6 / §4): que el crecimiento del árbol se refleje en la base sin
que una entrada histórica pueda perder su def. Aborts si una entrada de la línea
base ya no tiene su def correspondiente en el árbol actual — ese es el borrado
injustificado, y este script no lo autoriza (no tiene --sobrescribir ni forma de
retirar; eso es scripts/retirar_prueba.py).

Solo añade ids que no están en la base. No toca retiradas.jsonl.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permite ejecutar sin instalar el paquete (mismo patrón que check_perfil.py).
_RAIZ = Path(__file__).resolve().parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

import json as _json  # noqa: E402

from scripts._regreso.descubrimiento import (  # noqa: E402
    descubrir_fixtures,
    descubrir_helpers,
    descubrir_hooks,
    descubrir_tests,
)
from scripts._regreso.registro import LineaBaseIleal, Registro  # noqa: E402


def _universo_arbol(raiz: Path) -> dict[str, dict[str, object]]:
    """Los cuatro universos derivados (tests+helpers+fixtures+hooks) por id.

    Mismo universo que escribe ``materializar_linea_base``: así el workflow
    normal (``actualizar_linea_base.py``) mantiene la base coherente con *todos*
    los miembros protegidos por I-7, no solo con los tests. Si aquí solo se
    derivaran tests, una fixture/helper nunca entraría en la base y la guarda
    I-7a sería inerte en producción (el hueco que la revisión de conformidad
    encontró: base con 1483 entradas, 0 helpers, 0 fixtures).
    """
    entradas = [
        *descubrir_tests(raiz),
        *descubrir_helpers(raiz),
        *descubrir_fixtures(raiz),
        *descubrir_hooks(raiz),
    ]
    return {e["id"]: e for e in entradas}


def actualizar(raiz: Path) -> tuple[int, int]:
    """Añade a linea_base.jsonl las defs nuevas del árbol.

    Devuelve (n_añadidas, n_historicas). Aborts con SystemExit(1) si alguna
    entrada histórica ha perdido su def.
    """
    dir_datos = raiz / "tests" / "_regreso"
    ruta_base = dir_datos / "linea_base.jsonl"

    if not ruta_base.exists():
        print("✗ linea_base.jsonl ausente: materializar primero", file=sys.stderr)
        raise SystemExit(1)

    reg = Registro(ruta_base)
    try:
        entradas_base = reg.cargar()
    except LineaBaseIleal as e:
        print(f"✗ línea base ilegal: {e}", file=sys.stderr)
        raise SystemExit(1) from e

    base_ids = {e["id"] for e in entradas_base}

    # Las retiradas justifican la ausencia de su def en el árbol.
    ruta_retiradas = dir_datos / "retiradas.jsonl"
    # El esquema de una retirada es {id, ref}, no el de la línea base; se parsea
    # aquí con json estricto (igual que en scripts/_regreso/diferencial.py).
    ids_retirados: set[str] = set()
    if ruta_retiradas.exists():
        for i, linea in enumerate(
            (ln for ln in ruta_retiradas.read_text(encoding="utf-8").split("\n") if ln.strip()),
            start=1,
        ):
            try:
                obj = _json.loads(linea)
            except _json.JSONDecodeError as e:
                print(f"✗ retiradas.jsonl línea {i} no parsea: {e}", file=sys.stderr)
                raise SystemExit(1) from e
            if not isinstance(obj, dict) or not isinstance(obj.get("id"), str) or not obj["id"]:
                print(f"✗ retiradas.jsonl línea {i}: falta 'id' string no vacío", file=sys.stderr)
                raise SystemExit(1)
            ids_retirados.add(obj["id"])

    arbol = _universo_arbol(raiz)

    # Condición de aborto: una entrada histórica, no retirada, sin def en el árbol.
    perdidas = sorted(base_ids - set(arbol) - ids_retirados)
    if perdidas:
        print("✗ entradas históricas que han perdido su def (aborto):", file=sys.stderr)
        for p in perdidas:
            print(f"  - {p}", file=sys.stderr)
        raise SystemExit(1)

    nuevas = sorted(set(arbol) - base_ids)
    for nid in nuevas:
        reg.apendix(arbol[nid])

    return len(nuevas), len(entradas_base)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Solo añade a la línea base de regresión.")
    parser.add_argument("--raiz", type=Path, default=_RAIZ, help="Raíz del repo (por defecto: .).")
    args = parser.parse_args(argv)

    n_añadidas, n_historicas = actualizar(args.raiz)
    print(f"✓ línea base actualizada: +{n_añadidas} nuevas, {n_historicas} históricas intactas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
