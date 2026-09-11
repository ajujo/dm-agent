#!/usr/bin/env python3
"""Verificador no-pytest del contrato de regresión del baseline (R0-04, I-5).

Uso:
    python scripts/check_linea_base.py [--raiz DIR]

Es el espejo de ``scripts/check_perfil.py``: API importable in-process
(``validar_linea_base(raiz) -> list[str]``, sin subprocess en la lógica de
validación) + CLI con códigos de salida 0/1/2. Se cablea a ``check:`` del
Makefile como target ``check-regresion`` y se prueba in-process desde
``tests/test_check_linea_base.py`` (patrón ``tests/test_check_perfil.py``).

Las condiciones (SPEC §9 + I-3):
    1. línea base ausente o vacía
    2. la línea base no parsea estrictamente (línea truncada / corrupta)
    3. id duplicado en la línea base
    4. dirección I-6 violada: toda entrada viva ↔ def existente, y toda def
       del árbol está viva o retirada (reutiliza ``evaluar_diferencial``)
    5. ausente alguno de los ficheros de guarda
    I-3. alguna construcción de supresión en tests/** (skip/xfail/warnings/subproceso)

Límite honesto H.3 / R-7: el verificador se auto-exime — un ``git rm`` de este
mismo script deja el gate sin gate, y eso NO es detectable por este contrato
(sin CI no hay ejecutor externo). La condición 5 cubre la degradación parcial
(falta un módulo de guarda o un test de contrato), no la eliminación total del
verificador.

Qué protege: que la línea base exista, sea íntegra, casé con el árbol y que los
ficheros que sostienen el contrato sigan presentes.
Qué NO protege: que ``make check`` ejecute los cuatro gates normativos (deuda
R0-02) ni la eliminación total del propio verificador (H.3).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permite ejecutar sin instalar el paquete (mismo patrón que check_perfil.py).
_RAIZ = Path(__file__).resolve().parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from scripts._regreso.config import TARGET_VERIFICADOR  # noqa: E402
from scripts._regreso.diferencial import (  # noqa: E402
    ContratoRoto,
    evaluar_diferencial,
    evaluar_miembros,
)
from scripts._regreso.makefile import leer_dependencias  # noqa: E402
from scripts._regreso.registro import LineaBaseIleal, Registro  # noqa: E402
from scripts._regreso.supresion import auditar_supresion  # noqa: E402

# Ruta de la línea base relativa a la raíz (constante del contrato).
_RUTA_LINEA_BASE = Path("tests") / "_regreso" / "linea_base.jsonl"


def _condicion_1_y_2(raiz: Path) -> list[str]:
    """Condiciones 1-3: base ausente/vacía, no parsea estricto, id duplicado.

    Usa la carga estricta de ``Registro`` (misma que el diferencial): una línea
    truncada o un id duplicado ya abortan ahí; aquí solo traducimos a mensajes.
    """
    ruta = raiz / _RUTA_LINEA_BASE
    if not ruta.exists():
        return ["cond1: la línea base no existe (tests/_regreso/linea_base.jsonl)"]
    try:
        entradas = Registro(ruta).cargar()
    except LineaBaseIleal as e:
        msg = str(e)
        if "no parsea" in msg or "truncada" in msg or "corrupta" in msg:
            return [f"cond2: la línea base no parsea estrictamente: {msg}"]
        if "duplicado" in msg:
            return [f"cond3: id duplicado en la línea base: {msg}"]
        return [f"cond1-3: línea base inválida: {msg}"]
    if not entradas:
        return ["cond1: la línea base está vacía (0 entradas)"]
    return []


def _condicion_4(raiz: Path) -> list[str]:
    """Condición 4: dirección I-6 — toda entrada viva ↔ def, toda def viva o retirada.

    Cubre el universo de tests (I-1/I-2) y los universos derivados de miembros
    (helpers/fixtures/hooks, I-7a/I-7b).
    """
    try:
        resultados = evaluar_diferencial(raiz)
    except ContratoRoto as e:
        return [f"cond4: {fal}" for fal in e.fallos]
    rojos = [
        r for r in resultados if r.estado in ("ausente", "debilitado", "retirada_reintroducida")
    ]
    mensajes = [f"cond4 (I-6): {r.id} → {r.estado}" for r in rojos]

    # Universos derivados de miembros (helpers/fixtures/hooks, I-7a/I-7b).
    try:
        resultados_miembros = evaluar_miembros(raiz)
    except ContratoRoto as e:
        return mensajes + [f"cond4: {fal}" for fal in e.fallos]
    rojos_miembros = [
        r
        for r in resultados_miembros
        if r.estado in ("ausente", "debilitado", "retirada_reintroducida")
    ]
    mensajes += [f"cond4 (I-7): {r.id} → {r.estado}" for r in rojos_miembros]
    return mensajes


def _condicion_5(raiz: Path) -> list[str]:
    """Condición 5: ausente alguno de los ficheros de guarda.

    El universo se DERIVA, no se enumera (lección R0-03):
    - módulos de guarda = ``scripts/_regreso/*.py`` glob; el contrato exige que
      el paquete exista, no esté vacío y contenga ``__init__.py``. Si falta un
      módulo concreto, el import en la parte superior de este script ya ha
      fallado (rojo estructural antes de llegar aquí); lo que se verifica es la
      integridad del conjunto derivado.
    - entrypoints críticos = ``scripts/check_linea_base.py`` + los demás
      scripts R0-04 derivados por el patrón ``*_linea_base.py`` / ``retirar_prueba.py``.
    - tests de contrato = ``tests/test_regresion_*.py`` + este test, por glob.
    """
    errores: list[str] = []

    dir_guardas = raiz / "scripts" / "_regreso"
    if not dir_guardas.is_dir():
        errores.append("cond5: falta el paquete de guarda scripts/_regreso/")
    else:
        modulos = sorted(dir_guardas.glob("*.py"))
        if not modulos:
            errores.append("cond5: scripts/_regreso/ está vacío")
        elif not (dir_guardas / "__init__.py").exists():
            errores.append("cond5: scripts/_regreso/__init__.py ausente")

    for nombre in ("check_linea_base.py", "actualizar_linea_base.py", "retirar_prueba.py"):
        if not (raiz / "scripts" / nombre).is_file():
            errores.append(f"cond5: falta el entrypoint scripts/{nombre}")

    tests_contrato = sorted((raiz / "tests").glob("test_regresion_*.py"))
    if not tests_contrato:
        errores.append("cond5: no existe ningún test de contrato (tests/test_regresion_*.py)")

    return errores


def _cableado_makefile(raiz: Path) -> list[str]:
    """El verificador debe estar cableado en ``check:`` del Makefile (I-5)."""
    deps = leer_dependencias(raiz / "Makefile", "check")
    if deps is None:
        return ["makefile: el target `check` no existe o no es parseable"]
    if TARGET_VERIFICADOR not in deps:
        return [f"makefile: `{TARGET_VERIFICADOR}` no está cableado en `check:` (deps: {deps})"]
    return []


def _condicion_i3(raiz: Path) -> list[str]:
    """I-3: ninguna construcción de supresión en tests/**.

    Cuatro familias (marcadores, llamadas, warnings, subproceso) auditadas por
    AST desde ``scripts/_regreso/supresion.py``. El árbol real debe ser verde;
    cualquier ocurrencía es un error del contrato.
    """
    ocurrencias = auditar_supresion(raiz)
    return [
        f"I-3: supresión en {o.ruta_rel}:{o.linea} ({o.familia}: {o.forma})" for o in ocurrencias
    ]


def validar_linea_base(raiz: Path) -> list[str]:
    """Valida el contrato de regresión completo. Devuelve lista de errores ([] = ok).

    Sin subprocess en la lógica de validación (el único subprocess del módulo
    vive en ``noqa._ejecutar_ruff`` y no se invoca desde aquí).
    """
    errores: list[str] = []
    errores += _condicion_1_y_2(raiz)
    # La condición 4 solo tiene sentido si la base es legible.
    if not any(e.startswith(("cond2", "cond3")) for e in errores):
        errores += _condicion_4(raiz)
    errores += _condicion_5(raiz)
    errores += _cableado_makefile(raiz)
    errores += _condicion_i3(raiz)
    return errores


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verifica el contrato de regresión del baseline (offline, sin pytest)."
    )
    parser.add_argument(
        "--raiz",
        type=Path,
        default=_RAIZ,
        help="Raíz del repo a validar (por defecto: la raíz de este script).",
    )
    args = parser.parse_args(argv)

    raiz: Path = args.raiz
    if not (raiz / "Makefile").is_file() and not (raiz / "tests").is_dir():
        print(f"✗ raíz no reconocible como repo dm-agent: {raiz}", file=sys.stderr)
        return 2

    errores = validar_linea_base(raiz)
    if errores:
        print(f"✗ contrato de regresión roto ({len(errores)} error(es)):")
        for e in errores:
            print(f"  - {e}")
        return 1

    print(f"✓ contrato de regresión válido en {raiz}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
