"""Descubrimiento de universos por AST para el contrato de regresión R0-04.

Qué protege: que el universo de tests/helpers/fixtures/hooks/marcadores se derive
estructuralmente del árbol, no de listas humanas. Ningún tamaño de universo aparece
en un assert: crecer es libre, encoger sin retirada es rojo.
Qué NO protege: que las métricas sean semánticamente correctas (eso es I-2).

Sin constantes de inventario: los universos salen del AST (§5).
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

# Métricas ordinales de una def, en el orden canónico. Fuente única de verdad
# (Data Clump): las mismas cinco claves viajan por descubrimiento, diferencial
# (los compara) y registro (las exige por entrada). Anadir una metrica es editar
# aqui y nada mas; los demas la derivan.
METRICAS: tuple[str, ...] = (
    "n_comprobaciones",
    "n_aserciones",
    "n_raises",
    "n_llamadas_helper",
    "n_parametros",
)


def iterar_funcs(
    raiz_tests: Path,
) -> list[tuple[Path, str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """Recorre todos los .py bajo raiz_tests y devuelve (ruta_rel, qualname, nodo).

    El qualname es relativo al módulo: "ClaseA::Metodo" o "func_modulo".
    La ruta_rel es relativa a raiz_tests (ej. "test_a.py").
    """
    resultado: list[tuple[Path, str, ast.FunctionDef | ast.AsyncFunctionDef]] = []

    for f in sorted(raiz_tests.rglob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue

        ruta_rel = f.relative_to(raiz_tests)

        def walk(node: ast.AST, prefix: list[str], _ruta: Path = ruta_rel) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qn = "::".join(prefix + [child.name])
                    resultado.append((_ruta, qn, child))
                    walk(child, prefix)
                elif isinstance(child, ast.ClassDef):
                    walk(child, prefix + [child.name])
                else:
                    walk(child, prefix)

        walk(tree, [])

    return resultado


def _nombre_corto(qn: str) -> str:
    """Último segmento del qualname."""
    return qn.split("::")[-1]


def es_test(qn: str) -> bool:
    return _nombre_corto(qn).startswith("test_")


def _tiene_decorador_fixture(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """Devuelve True si el nodo tiene @pytest.fixture (con o sin argumentos)."""
    for dec in node.decorator_list:
        if isinstance(dec, ast.Attribute):
            # @pytest.fixture o @pytest.fixture(autouse=True)
            # → Attribute(value=Name('pytest'), attr='fixture')
            if (
                isinstance(dec.value, ast.Name)
                and dec.value.id == "pytest"
                and dec.attr == "fixture"
            ):
                return True
        elif isinstance(dec, ast.Call):
            func = dec.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "pytest"
                and func.attr == "fixture"
            ):
                return True
    return False


def _llamadas_dentro(node: ast.AST) -> set[str]:
    """Nombres de funciones llamadas dentro del nodo (Name y self.Attribute)."""
    llamadas: set[str] = set()
    for c in ast.walk(node):
        if isinstance(c, ast.Call):
            if isinstance(c.func, ast.Name):
                llamadas.add(c.func.id)
            elif (
                isinstance(c.func, ast.Attribute)
                and isinstance(c.func.value, ast.Name)
                and c.func.value.id == "self"
            ):
                llamadas.add(c.func.attr)
    return llamadas


def _tiene_comprobacion(node: ast.AST) -> bool:
    """True si el nodo contiene al menos un assert o pytest.raises/fail."""
    for c in ast.walk(node):
        if isinstance(c, ast.Assert):
            return True
        if (
            isinstance(c, ast.Call)
            and isinstance(c.func, ast.Attribute)
            and c.func.attr in ("raises", "fail")
            and isinstance(c.func.value, ast.Name)
            and c.func.value.id == "pytest"
        ):
            return True
    return False


def contar_metricas(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    helper_keys: set[tuple[Path, str]],
    ruta_rel: Path,
) -> dict[str, int]:
    """Calcula las métricas de una def según §6."""
    n_aserciones = sum(isinstance(c, ast.Assert) for c in ast.walk(node))

    n_raises = 0
    n_raise_manual = 0
    for c in ast.walk(node):
        if (
            isinstance(c, ast.Call)
            and isinstance(c.func, ast.Attribute)
            and c.func.attr in ("raises", "fail")
            and isinstance(c.func.value, ast.Name)
            and c.func.value.id == "pytest"
        ):
            n_raises += 1
        if isinstance(c, ast.Raise):
            n_raise_manual += 1

    # Llamadas a helpers (mismos nombres cortos en el mismo fichero).
    llamadas = _llamadas_dentro(node)
    n_llamadas_helper = 0
    for nombre in llamadas:
        if (ruta_rel, nombre) in helper_keys or any(
            r == ruta_rel and _nombre_corto(qn) == nombre for (r, qn) in helper_keys
        ):
            # Contar cada llamada individual.
            count = 0
            for c in ast.walk(node):
                if not isinstance(c, ast.Call):
                    continue
                es_name = isinstance(c.func, ast.Name) and c.func.id == nombre
                es_self = (
                    isinstance(c.func, ast.Attribute)
                    and c.func.attr == nombre
                    and isinstance(c.func.value, ast.Name)
                    and c.func.value.id == "self"
                )
                if es_name or es_self:
                    count += 1
            n_llamadas_helper += count

    # Parámetros: @pytest.mark.parametrize con lista de valores.
    n_parametros = 0
    for dec in node.decorator_list:
        if not isinstance(dec, ast.Call):
            continue
        f = dec.func
        es_parametrize = (
            isinstance(f, ast.Attribute)
            and f.attr == "parametrize"
            and isinstance(f.value, ast.Attribute)
            and f.value.attr == "mark"
        )
        if not es_parametrize or len(dec.args) < 2:
            continue
        vals = dec.args[1]
        if isinstance(vals, (ast.List, ast.Tuple)):
            n_parametros += len(vals.elts)

    n_comprobaciones = n_aserciones + n_raises + n_raise_manual + n_llamadas_helper

    valores = {
        "n_aserciones": n_aserciones,
        "n_raises": n_raises,
        "n_llamadas_helper": n_llamadas_helper,
        "n_parametros": n_parametros,
        "n_comprobaciones": n_comprobaciones,
    }
    return {k: valores[k] for k in METRICAS}


def calcular_helpers(
    funcs: list[tuple[Path, str, ast.FunctionDef | ast.AsyncFunctionDef]],
) -> set[tuple[Path, str]]:
    """Clausura transitiva de helpers con comprobaciones (§5).

    Un helper es una def (no test y no fixture) que tiene ≥1 assert o
    pytest.raises/fail, y es transitivamente alcanzable desde un def test_* **o
    desde una fixture** por cadenas de llamada dentro del mismo fichero. Las
    fixtures NO entran en el universo de helpers (son universo propio, §5), pero
    **sienen como semilla** de la clausura: un helper al que solo llama una
    fixture es tan protector como uno al que llama un test, y si no se sembraba
    desde fixtures, vaciarlo pasaba verde (el hueco #4 que la revisión de
    conformidad encontró). El propio fixture sigue protegido por su métrica.
    """
    # Índices por (ruta, nombre_corto) → lista de qns
    por_ruta_nombre: dict[tuple[Path, str], list[str]] = {}
    nodos: dict[tuple[Path, str], ast.FunctionDef | ast.AsyncFunctionDef] = {}
    llamados: dict[tuple[Path, str], set[str]] = {}

    for ruta_rel, qn, node in funcs:
        nombre = _nombre_corto(qn)
        clave = (ruta_rel, qn)
        nodos[clave] = node
        por_ruta_nombre.setdefault((ruta_rel, nombre), []).append(qn)
        llamados[clave] = _llamadas_dentro(node)

    # Tests y fixtures: puntos de partida de la clausura. Las fixtures consumen
    # asserts indirectamente vía helpers, igual que los tests.
    test_keys = {(r, qn) for (r, qn) in nodos if es_test(qn)}
    fixture_keys = {(r, qn) for (r, qn) in nodos if _tiene_decorador_fixture(nodos[(r, qn)])}

    # Alcanzables por clausura transitiva (punto fijo).
    alcanzables: set[tuple[Path, str]] = test_keys | fixture_keys
    cambiado = True
    while cambiado:
        cambiado = False
        for clave in list(nodos.keys()):
            if clave in alcanzables or es_test(clave[1]):
                continue
            if _tiene_decorador_fixture(nodos[clave]):
                # Una fixture es semilla pero nunca helper: no se reclasifica.
                continue
            ruta_rel, qn = clave
            nombre_corto = _nombre_corto(qn)
            # ¿Alguno de los alcanzables en el mismo fichero llama a este nombre?
            for r2, qn2 in list(alcanzables):
                if r2 == ruta_rel and nombre_corto in llamados.get((r2, qn2), set()):
                    alcanzables.add(clave)
                    cambiado = True
                    break

    # Helpers: alcanzables, no test, no fixture, con comprobación.
    helpers: set[tuple[Path, str]] = set()
    for clave in alcanzables:
        ruta_rel, qn = clave
        if es_test(qn):
            continue
        node = nodos[clave]
        if _tiene_decorador_fixture(node):
            continue
        if _tiene_comprobacion(node):
            helpers.add(clave)

    return helpers


def descubrir_tests(raiz: Path) -> list[dict[str, Any]]:
    """Descubre toda def test_* a cualquier profundidad bajo raiz/tests/.

    Identidad: <ruta relativa a tests/>::<qualname relativo al módulo>.
    Métricas según §6.
    """
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return []

    funcs = iterar_funcs(raiz_tests)
    helper_keys = calcular_helpers(funcs)

    resultado: list[dict[str, Any]] = []
    for ruta_rel, qn, node in funcs:
        if not es_test(qn):
            continue
        metricas = contar_metricas(node, helper_keys, ruta_rel)
        entrada: dict[str, Any] = {
            "id": f"{ruta_rel}::{qn}",
            "n_comprobaciones": metricas["n_comprobaciones"],
            "n_aserciones": metricas["n_aserciones"],
            "n_raises": metricas["n_raises"],
            "n_llamadas_helper": metricas["n_llamadas_helper"],
            "n_parametros": metricas["n_parametros"],
        }
        resultado.append(entrada)

    return sorted(resultado, key=lambda e: e["id"])


def descubrir_helpers(raiz: Path) -> list[dict[str, Any]]:
    """Descubre helpers por clausura transitiva (§5)."""
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return []

    funcs = iterar_funcs(raiz_tests)
    helper_keys = calcular_helpers(funcs)

    resultado: list[dict[str, Any]] = []
    for ruta_rel, qn, node in funcs:
        clave = (ruta_rel, qn)
        if clave not in helper_keys:
            continue
        metricas = contar_metricas(node, helper_keys, ruta_rel)
        entrada: dict[str, Any] = {
            "id": f"{ruta_rel}::{qn}",
            "n_comprobaciones": metricas["n_comprobaciones"],
            "n_aserciones": metricas["n_aserciones"],
            "n_raises": metricas["n_raises"],
            "n_llamadas_helper": metricas["n_llamadas_helper"],
            "n_parametros": 0,
        }
        resultado.append(entrada)

    return sorted(resultado, key=lambda e: e["id"])


def descubrir_fixtures(raiz: Path) -> list[dict[str, Any]]:
    """Descubre toda def decorada con @pytest.fixture (§5)."""
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return []

    funcs = iterar_funcs(raiz_tests)
    # helper_keys real (no set()): un fixture cuyo assert vive en un helper que
    # llama debe contar esa llamada como comprobacion, igual que un test. Si se
    # paso set(), una fixture sin assert propio pero que delegaba su comprobacion
    # a un helper tenia n_comprobaciones=0 y quitarle la llamada pasaba verde
    # (hueco #3 de la revision de conformidad).
    helper_keys = calcular_helpers(funcs)
    resultado: list[dict[str, Any]] = []
    for ruta_rel, qn, node in funcs:
        if _tiene_decorador_fixture(node):
            metricas = contar_metricas(node, helper_keys, ruta_rel)
            entrada: dict[str, Any] = {
                "id": f"{ruta_rel}::{qn}",
                "n_comprobaciones": metricas["n_comprobaciones"],
                "n_aserciones": metricas["n_aserciones"],
                "n_raises": metricas["n_raises"],
                "n_llamadas_helper": metricas["n_llamadas_helper"],
                "n_parametros": metricas["n_parametros"],
            }
            resultado.append(entrada)

    return sorted(resultado, key=lambda e: e["id"])


def descubrir_hooks(raiz: Path) -> list[dict[str, Any]]:
    """Descubre toda def pytest_* en cualquier conftest.py (§5)."""
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return []

    resultado: list[dict[str, Any]] = []
    for f in sorted(raiz_tests.rglob("conftest.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        ruta_rel = f.relative_to(raiz_tests)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "pytest_"
            ):
                resultado.append(
                    {
                        "id": f"{ruta_rel}::{node.name}",
                        "n_comprobaciones": 0,
                        "n_aserciones": 0,
                        "n_raises": 0,
                        "n_llamadas_helper": 0,
                        "n_parametros": 0,
                    }
                )

    return sorted(resultado, key=lambda e: e["id"])


# Variables de nivel de módulo en un conftest que excluyen archivos de la
# colecta de pytest. Asignar una (p. ej. ``collect_ignore = ["test_x.py"]``) deja
# fuera guardas del contrato sin tocar un test, con el verificador verde: es la
# misma clase de auto-exención que ``--co``/``testpaths``.
VARIABLES_EXCLUSION_CONFTEST: frozenset[str] = frozenset(
    {"collect_ignore", "collect_ignore_glob", "pytest_plugins"}
)


def descubrir_exclusiones_conftest(raiz: Path) -> list[str]:
    """Nombres de variables de exclusión asignadas a nivel de módulo en conftests.

    Devuelve p. ej. ["tests/conftest.py::collect_ignore"]. Vacío = ningún conftest
    de ``tests/**`` manipula la colecta vía variables de módulo (H.11).
    """
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return []
    halladas: list[str] = []
    for f in sorted(raiz_tests.rglob("conftest.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for nodo in tree.body:  # solo nivel de módulo
            if isinstance(nodo, (ast.Assign, ast.AnnAssign)):
                blancos: list[ast.expr] = (
                    list(nodo.targets) if isinstance(nodo, ast.Assign) else [nodo.target]
                )
                for b in blancos:
                    if isinstance(b, ast.Name) and b.id in VARIABLES_EXCLUSION_CONFTEST:
                        halladas.append(f"{f.relative_to(raiz)}::{b.id}")
    return sorted(halladas)


def descubrir_marcadores(raiz: Path) -> set[str]:
    """Descubre todo @pytest.mark.X en tests/** (§5)."""
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return set()

    marcadores: set[str] = set()
    for f in sorted(raiz_tests.rglob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                _extraer_marcadores(dec, marcadores)
        # pytestmark a nivel de módulo o de clase: la misma forma pytest.mark.X
        # pero en asignación, no en decorator. Sin esto, un @pytest.mark no
        # declarado colocado via ``pytestmark = [pytest.mark.foo]`` escapaba a la
        # guarda de marcadores no declarados.
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for objetivo in node.targets:
                    if isinstance(objetivo, ast.Name) and objetivo.id == "pytestmark":
                        _extraer_de_pytestmark(node.value, marcadores)

    return marcadores


def _extraer_de_pytestmark(value: ast.AST, marcadores: set[str]) -> None:
    """Extrae marcadores de ``pytestmark = pytest.mark.X`` o ``= [ ... ]``."""
    if isinstance(value, (ast.List, ast.Tuple, ast.Set)):
        for elt in value.elts:
            _extraer_marcadores(elt, marcadores)
    else:
        _extraer_marcadores(value, marcadores)


def _extraer_marcadores(node: ast.AST, marcadores: set[str]) -> None:
    """Extrae nombres de marcadores de un nodo de decorator."""
    target = node.func if isinstance(node, ast.Call) else node
    if not isinstance(target, ast.Attribute):
        return
    # pytest.mark.X → attr=X, value=Attribute(attr='mark', value=Name('pytest'))
    if (
        isinstance(target.value, ast.Attribute)
        and target.value.attr == "mark"
        and isinstance(target.value.value, ast.Name)
        and target.value.value.id == "pytest"
    ):
        marcadores.add(target.attr)
