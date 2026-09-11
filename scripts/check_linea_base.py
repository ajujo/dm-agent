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
import ast
import sys
from pathlib import Path

# Permite ejecutar sin instalar el paquete (mismo patrón que check_perfil.py).
_RAIZ = Path(__file__).resolve().parent.parent
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from scripts._regreso.config import (  # noqa: E402
    CLAVES_OBLIGATORIAS,
    MODULOS_PROHIBIDOS_EN_TESTS,
    NOQA_ZONA_B,
    TARGET_VERIFICADOR,
)
from scripts._regreso.config_guarda import violaciones  # noqa: E402
from scripts._regreso.diferencial import (  # noqa: E402
    ContratoRoto,
    evaluar_diferencial,
    evaluar_miembros,
)
from scripts._regreso.makefile import leer_dependencias  # noqa: E402
from scripts._regreso.noqa import zona_a_vacia  # noqa: E402
from scripts._regreso.registro import LineaBaseIleal, Registro  # noqa: E402
from scripts._regreso.supresion import auditar_supresion  # noqa: E402

# Ruta de la línea base relativa a la raíz (constante del contrato).
_RUTA_LINEA_BASE = Path("tests") / "_regreso" / "linea_base.jsonl"


def _condiciones_1_a_3(raiz: Path) -> list[str]:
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


_PAQUETE_GUARDA = "scripts._regreso"


def _importa_modulos_guarda(arbol: ast.AST) -> set[str]:
    """Nombres de módulo de ``scripts._regreso.X`` importados por un AST.

    Reconoce ambas formas: ``from scripts._regreso.X import ..`` / ``import
    scripts._regreso.X`` y ``from scripts._regreso import X``.
    """
    nombres: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            mod = nodo.module or ""
            if mod == _PAQUETE_GUARDA:
                nombres.update(a.name for a in nodo.names)
            elif mod.startswith(_PAQUETE_GUARDA + "."):
                nombres.add(mod.split(".", 2)[2].split(".")[0])
        elif isinstance(nodo, ast.Import):
            for a in nodo.names:
                if a.name.startswith(_PAQUETE_GUARDA + "."):
                    nombres.add(a.name.split(".", 2)[2].split(".")[0])
    return nombres


def _cierre_imports_guarda(raiz: Path) -> set[str]:
    """Cierre transitivo de módulos de guarda alcanzables por import por AST.

    Raíces: este verificador + los entrypoints + los tests de contrato. Se sigue
    el cierre transitivo (un módulo de guarda que importa a otro arrastra al
    segundo). Sin lista de nombres.
    """
    seeds: list[Path] = [Path(__file__)]
    for nombre in ("actualizar_linea_base.py", "retirar_prueba.py"):
        seeds.append(raiz / "scripts" / nombre)
    # Raíces de test: cualquier test del árbol que importe scripts._regreso.
    # Derivado (no por nombre): el fichero que sostiene una guarda entra en el
    # cierre pase como se llame, sin enumerar patrones de nombre concretos.
    for candidato in sorted((raiz / "tests").rglob("*.py")):
        seeds.append(candidato)

    dir_guardas = raiz / "scripts" / "_regreso"
    alcanzados: set[str] = set()
    pendientes: list[Path] = [p for p in seeds if p.is_file()]
    vistos: set[Path] = set()

    while pendientes:
        p = pendientes.pop()
        rp = p.resolve()
        if rp in vistos:
            continue
        vistos.add(rp)
        try:
            arbol = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for nombre in _importa_modulos_guarda(arbol):
            if nombre in alcanzados:
                continue
            alcanzados.add(nombre)
            sub = dir_guardas / f"{nombre}.py"
            if sub.is_file():
                pendientes.append(sub)
    return alcanzados


def _condicion_5(raiz: Path) -> list[str]:
    """Condición 5: ausente alguno de los ficheros de guarda.

    El universo de módulos se DERIVA por cierre de imports por AST (lección
    R0-03), NO por glob ni por los que este script recuerda importar: se recorre
    ``scripts._regreso.X`` desde las raíces (verificador + entrypoints + tests de
    contrato) y se exige que exista cada ``scripts/_regreso/X.py``. Borrar un
    módulo alcanzable solo por pytest (p. ej. ``noqa.py``) pone esta condición
    roja bajo el gate aislado, no solo cuando ``pytest`` reintenta importarlo.

    Además: el paquete existe y tiene ``__init__.py``; entrypoints presentes;
    existe al menos un test de contrato (glob).
    """
    errores: list[str] = []

    dir_guardas = raiz / "scripts" / "_regreso"
    if not dir_guardas.is_dir():
        errores.append("cond5: falta el paquete de guarda scripts/_regreso/")
    elif not (dir_guardas / "__init__.py").exists():
        errores.append("cond5: scripts/_regreso/__init__.py ausente")

    for nombre in sorted(_cierre_imports_guarda(raiz)):
        if not (dir_guardas / f"{nombre}.py").is_file():
            errores.append(f"cond5: falta módulo de guarda scripts/_regreso/{nombre}.py")

    for nombre in ("check_linea_base.py", "actualizar_linea_base.py", "retirar_prueba.py"):
        if not (raiz / "scripts" / nombre).is_file():
            errores.append(f"cond5: falta el entrypoint scripts/{nombre}")

    # Un test de contrato es cualquier fichero de tests/ que importe
    # scripts._regreso (derivado, no por nombre): asi ``test_auditoria_supresion``
    # o ``test_config_regresion_b3`` cuentan igual que ``test_regresion_*``.
    if not _tests_que_importan_guarda(raiz):
        errores.append(
            "cond5: ningún test de contrato importa scripts._regreso "
            "(tests/** sin cobertura del contrato)"
        )

    return errores


def _tests_que_importan_guarda(raiz: Path) -> list[Path]:
    """Ficheros bajo tests/ que importan scripts._regreso (universo de contrato).

    Derivado por AST, no por nombre: la fuente de verdad de "es un test de
    contrato" es que importa el paquete de guarda, no que siga un patron de
    nombre. Evita que un fichero renombrado (p. ej. ``test_config_regresion_b3``)
    quede fuera de la comprobacion "existe >=1 test de contrato".
    """
    out: list[Path] = []
    for f in sorted((raiz / "tests").rglob("*.py")):
        try:
            arbol = ast.parse(f.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        if _importa_modulos_guarda(arbol):
            out.append(f)
    return out


def _condicion_config(raiz: Path) -> list[str]:
    """I-4 en el verificador: la configuracion de pytest no se reduce (§7/§14.3).

    Corre ``config_guarda.violaciones`` (tomllib + AST, **sin subprocess**) dentro
    del verificador. Importe porque cierra una auto-exencion: un token de
    ``addopts`` que desactive la ejecucion (``--co``/``--collect-only``) o un hook
    que descarte ``items`` harian que pytest ejecute cero tests, y las guardas
    que los detectan viven *en* pytest -> auto-exentas. El verificador es un
    target de ``make check`` que corre **fuera** de pytest, asi que ahi si se
    detectan. Cubre: clave nueva/ausente, addopts ilegal/obligatorio perdido,
    filterwarnings reducido, marcador no declarado, config rival, hooks y
    ignorados de ruff sobre tests/**.
    """
    errores: list[str] = []
    for clave, items in violaciones(raiz, CLAVES_OBLIGATORIAS).items():
        for item in items:
            errores.append(f"config ({clave}): {item}")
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


def _directivas_zona_a(raiz: Path) -> list[str]:
    """Rutas con directiva # noqa que caen en Zona A (para el mensaje de error)."""
    from scripts._regreso.noqa import _es_zona_a, extraer_directivas

    return [d.ruta_rel for d in extraer_directivas(raiz) if _es_zona_a(d.ruta_rel)]


def _condicion_silencio(raiz: Path) -> list[str]:
    """I-2 / §8: el código del contrato no puede silenciarse (Zona A/B real).

    Ambas partes corren contra el ÁRBOL REAL que se le pase (no contra una copia
    que excluya tests/ y scripts/_regreso/, que sería decorativa):

    - **Zona A** (``tests/**``, ``scripts/_regreso/**``) sin ninguna directiva
      ``# noqa``: una directiva nueva en cualquier sitio de la Zona A es rojo (§8).
    - **Zona B** (resto): cada directiva presente debe estar en el inventario
      congelado ``NOQA_ZONA_B``. Una directiva **nueva** de Zona B (fuera del
      inventario) es rojo (§8 anti-ampliación).

    Es deliberadamente **sin subprocess** (§9 pieza 6: el verificador es puro,
    espejo de ``check_perfil.py``). La comprobación DEF-1 (que la *causa* de cada
    directiva de Zona B siga siendo real, re-diagnóstico de Ruff en su línea) NO
    vive aquí: la ubica §9 pieza 11 en el lado pytest
    (``tests/test_auditoria_supresion.py`` / ``zona_b_justificada``), donde lanzar
    Ruff está permitido. Aquí solo se comprueba pertenencia al inventario
    (anti-ampliación), que es pura.

    La comprobación *inversa* (inventario sin entradas sobrantes, igualdad de
    multiconjuntos) también vive en el pytest sobre el árbol real.
    """
    errores: list[str] = []
    if not zona_a_vacia(raiz):
        malas = sorted(set(_directivas_zona_a(raiz)))
        errores.append(
            "Zona A no puede contener # noqa (tests/**, scripts/_regreso/**): " + ", ".join(malas)
        )
    for d in _directivas_zona_b_presentes(raiz):
        for codigo in sorted(d.codigos):
            if (d.ruta_rel, codigo) not in _INVENTARIO_NOQA_B:
                errores.append(
                    f"Zona B: directiva # noqa {codigo} en {d.ruta_rel} no está en "
                    "el inventario congelado (§8 anti-ampliación)"
                )
    return errores


def _directivas_zona_b_presentes(raiz: Path):
    """Directivas # noqa del árbol que caen fuera de Zona A."""
    from scripts._regreso.noqa import _es_zona_a, extraer_directivas

    return [d for d in extraer_directivas(raiz) if not _es_zona_a(d.ruta_rel)]


# Pares (ruta, código) del inventario congelado, para pertenencia.
_INVENTARIO_NOQA_B = set(NOQA_ZONA_B)


def _condicion_sombra(raiz: Path) -> list[str]:
    """I-4 / §7: ningún ``tests/**/*.py`` puede tapar un paquete real.

    Deriva los stems de los ficheros bajo tests/ y los compara contra
    ``MODULOS_PROHIBIDOS_EN_TESTS`` (tabla). ``tests/dm_agent.py`` taparía el
    paquete importado. Fuente de verdad: la tabla, no una lista en el test.
    """
    errores: list[str] = []
    for f in sorted((raiz / "tests").rglob("*.py")):
        if f.stem in MODULOS_PROHIBIDOS_EN_TESTS:
            errores.append(
                f"sombra: {f.relative_to(raiz)} tapa el módulo prohibido {f.stem!r} (§7)"
            )
    return errores


def validar_linea_base(raiz: Path) -> list[str]:
    """Valida el contrato de regresión completo. Devuelve lista de errores ([] = ok).

    La lógica es íntegramente in-process y **sin subprocess** (§9 pieza 6): el
    verificador es puro, espejo de ``check_perfil.py``. La re-validación DEF-1 de
    ``# noqa`` (invocar Ruff) vive en el lado pytest (§9 pieza 11), no aquí.
    """
    errores: list[str] = []
    errores += _condiciones_1_a_3(raiz)
    # La condición 4 solo tiene sentido si la base es legible.
    if not any(e.startswith(("cond2", "cond3")) for e in errores):
        errores += _condicion_4(raiz)
    errores += _condicion_5(raiz)
    errores += _cableado_makefile(raiz)
    errores += _condicion_i3(raiz)
    errores += _condicion_silencio(raiz)
    errores += _condicion_sombra(raiz)
    errores += _condicion_config(raiz)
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
