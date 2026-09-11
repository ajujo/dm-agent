"""Candado de paridad AST vs pytest --collect-only para R0-04.

Qué protege: que el descubrimiento por AST no sea ciego a una categoría de tests
(el bug exacto de v1: 276 métodos de clase invisibles). El candado ejecuta
pytest --collect-only y compara con el recuento del AST.
Qué NO protege: que las métricas sean correctas (eso es I-2).

El candado no es la fuente del universo: el universo sale del AST. El candado
existe para demostrar que el AST no es ciego a una categoría.

Tres detalles sin los cuales metería un falso rojo y no un falso verde:
- cwd fijo a la raíz del repo
- -p no:cacheprovider (no pisar la caché de la pasada madre)
- abortar ante salida vacía (un parser que devuelve [] sobre una salida corrupta
  es un contrato que aprueba por no leer nada)
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from scripts._regreso.descubrimiento import descubrir_tests


class ParidadFallida(Exception):
    """El candado de paridad detectó una discrepancia o un fallo."""


_RE_COLLECTED = re.compile(r"^(\d+) tests? collected", re.MULTILINE)


def _parsear_collect_only(salida: str) -> tuple[int, list[str]]:
    """Parsea la salida de pytest --collect-only -q.

    Devuelve (n_summary, [nodeids]). Aborta si la salida es vacía o no casa.
    """
    if not salida.strip():
        raise ParidadFallida(
            "Salida de --collect-only vacía: contrato que aprueba por no leer nada"
        )

    # Extraer nodeids (líneas que empiezan con un path::).
    nodeids: list[str] = []
    for linea in salida.split("\n"):
        linea = linea.strip()
        es_nodeid = (
            "::" in linea
            and not linea.startswith(("=", "-", " "))
            and ("/" in linea or linea.startswith("test_"))
        )
        if es_nodeid:
            nodeids.append(linea)

    # Extraer recuento del summary.
    m = _RE_COLLECTED.search(salida)
    if not m:
        raise ParidadFallida(f"Última línea no casa regex de collected: {salida[-200:]!r}")
    n_summary = int(m.group(1))

    # Verificar que el recuento del summary coincide con nodeids parseados.
    if n_summary != len(nodeids):
        raise ParidadFallida(f"n(summary)={n_summary} != n(nodeids parseados)={len(nodeids)}")

    return n_summary, nodeids


def verificar_paridad(
    raiz: Path,
    *,
    n_ast_inyectado: int | None = None,
    fuerza_salida_vacia: bool = False,
    fuerza_rc: int | None = None,
    extra_pythonpath: str | None = None,
) -> None:
    """Verifica la paridad entre el AST y pytest --collect-only.

    Aborta con ParidadFallida si:
    - rc != 0
    - la salida no parsea
    - len(defs AST) != len({nodeid sin corchetes})

    Parámetros de inyección para tests (no se usan en producción):
    - n_ast_inyectado: sustituye el recuento del AST.
    - fuerza_salida_vacia: simula una salida vacía de pytest.
    - fuerza_rc: simula un rc != 0 de pytest.
    - extra_pythonpath: ruta a añadir al frente de PYTHONPATH del subprocess
      (p. ej. la raíz, cuando el árbol importa ``scripts._regreso``).
    """
    # Recuento del AST.
    if n_ast_inyectado is not None:
        n_ast = n_ast_inyectado
    else:
        tests = descubrir_tests(raiz)
        n_ast = len(tests)

    if fuerza_salida_vacia:
        raise ParidadFallida("Salida de --collect-only vacía (inyectada)")

    if fuerza_rc is not None and fuerza_rc != 0:
        raise ParidadFallida(f"pytest --collect-only rc={fuerza_rc} (inyectado)")

    # Ejecutar pytest --collect-only.
    env = os.environ.copy()
    # Sanear variables que podrían debilitar la pasada.
    for var in ("PYTEST_ADDOPTS",):
        env.pop(var, None)

    if extra_pythonpath:
        # Se añade al FRENTE y se limpia el PYTHONPATH heredado: un heredado
        # podría apuntar a otro repo con su propio scripts/ (falseo de paridad)
        # o a un entorno que tape el del árbol auditado.
        env["PYTHONPATH"] = extra_pythonpath

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-q",
        "-p",
        "no:cacheprovider",
    ]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(raiz),
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
    except subprocess.TimeoutExpired as e:
        raise ParidadFallida("pytest --collect-only timeout (120s)") from e

    if proc.returncode != 0:
        raise ParidadFallida(f"pytest --collect-only rc={proc.returncode}: {proc.stderr[-500:]}")

    n_summary, nodeids = _parsear_collect_only(proc.stdout)

    # Comparar: len(defs AST) vs len({nodeid sin corchetes}).
    # Los nodeids parametrizados tienen [param] al final; la identidad canónica
    # es el nodeid sin corchetes.
    nodeids_sin_corchetes = {nid.split("[")[0] for nid in nodeids}

    if n_ast != len(nodeids_sin_corchetes):
        raise ParidadFallida(
            f"Paridad fallida: n(AST)={n_ast} != n(nodeids únicos sin corchetes)="
            f"{len(nodeids_sin_corchetes)}. "
            f"El AST puede ser ciego a una categoría de tests."
        )
