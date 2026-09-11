#!/usr/bin/env python3
"""Única vía de retirada de una prueba o helper del contrato (R0-04).

Uso:
    python scripts/retirar_prueba.py --id <identidad> --ref <justificación no vacía>
                                     [--raiz DIR]

Qué protege (§4): que toda ausencia de una def registrada quede referenciada por
una justificación documental explícita. Apende a tests/_regreso/retiradas.jsonl y
**nunca** toca linea_base.jsonl (la entrada viva se conserva; el diferencial la
trata como retirada legal). Ámbito: tests y helpers.

Códigos de salida: 0 ok, 2 error de uso / id duplicado en retiradas.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permite ejecutar sin instalar el paquete (mismo patrón que check_perfil.py).
_RAIZ = Path(__file__).resolve().parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from scripts._regreso.registro import LineaBaseIleal, Registro  # noqa: E402


def retirar(raiz: Path, id_prueba: str, ref: str) -> None:
    """Apende {id, ref} a retiradas.jsonl. Aborts si el id ya estaba retirado."""
    if not ref.strip():
        raise SystemExit("✗ --ref no puede estar vacío")

    dir_datos = raiz / "tests" / "_regreso"
    dir_datos.mkdir(parents=True, exist_ok=True)
    ruta = dir_datos / "retiradas.jsonl"

    existentes: set[str] = set()
    if ruta.exists():
        try:
            existentes = {e["id"] for e in Registro(ruta).cargar()}
        except LineaBaseIleal as e:
            raise SystemExit(f"✗ retiradas.jsonl ilegal: {e}") from e

    if id_prueba in existentes:
        raise SystemExit(f"✗ '{id_prueba}' ya está retirada")

    Registro(ruta).apendix({"id": id_prueba, "ref": ref})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Retira una prueba/helper del contrato.")
    parser.add_argument("--id", required=True, help="Identidad canónica de la def.")
    parser.add_argument("--ref", required=True, help="Justificación documental (no vacía).")
    parser.add_argument("--raiz", type=Path, default=_RAIZ, help="Raíz del repo (por defecto: .).")
    args = parser.parse_args(argv)

    retirar(args.raiz, args.id, args.ref)
    print(f"✓ retirada registrada: {args.id} (ref: {args.ref})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
