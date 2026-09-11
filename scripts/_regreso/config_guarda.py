"""Guarda I-4: la configuración que hace que pytest signifique algo no se reduce.

Qué protege: que el conjunto de claves de ``[tool.pytest.ini_options]``, los tokens
de ``addopts`` (whitelist por token, NO blacklist), la ausencia de config rival y el
inventario de hooks de ``conftest.py`` no se degraden. Todo **endurecimiento** es
legal; solo la **reducción** es roja.

Derivación (lección R0-03): el universo a comprobar sale del ``pyproject.toml`` real
y del AST de los ``conftest.py``; las únicas constantes a mano son las tablas de
``config.py`` (frontera ya autorizada). No se enumera en el test la lista de flags
que recuerda: un ``addopts`` con un flag no listado cae por la whitelist, no porque
alguien lo haya nombrado.

Qué NO protege: que la configuración sea semánticamente correcta ni que ``pytest``
haga lo que se espera de ella (eso es el resto del contrato).
"""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

from scripts._regreso.config import (
    CLAVES_PERMITIDAS,
    CONFIG_RIVAL_PYTEST,
    FILTERWARNINGS_OBLIGATORIO,
    HOOKS_PERMITIDOS,
    MARCADORES_BUILTIN,
    TESTPATHS_OBLIGATORIO,
    TOKENS_ADDOPTS,
    TOKENS_ADDOPTS_OBLIGATORIOS,
    ruta_excluida,
)
from scripts._regreso.descubrimiento import descubrir_exclusiones_conftest


class ConfigReducida(Exception):
    """La configuración de pytest/ruff se ha reducido respecto a lo protegido."""


def _ini_options(pyproject: Path) -> dict:
    datos = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return datos.get("tool", {}).get("pytest", {}).get("ini_options", {}) or {}


def marcadores_no_declarados(raiz: Path) -> list[str]:
    """Marcadores ``@pytest.mark.X`` usados en tests/** y NO declarados (I-3, §5, §7).

    "Declarado" = en la tabla ini ``markers`` (claves) o en ``MARCADORES_BUILTIN``
    (tabla congelada). El universo de *usados* se deriva por AST
    (``descubrir_marcadores``), no por lista. Un marcador nuevo que nadie declaró
    es rojo por esta guarda con independencia de ``--strict-markers``: §6 pide que
    la familia "marcador no declarado" tenga su propio negro, no que dependa del
    paraguas incidental de I-4.
    """
    from scripts._regreso.descubrimiento import descubrir_marcadores

    ini = _ini_options(raiz / "pyproject.toml")
    declarados = set(MARCADORES_BUILTIN)
    markers = ini.get("markers")
    if isinstance(markers, dict):
        declarados.update(markers.keys())
    elif isinstance(markers, list):
        for m in markers:
            # forma "nombre: descripción"
            declarados.add(str(m).split(":", 1)[0].strip())
    usados = descubrir_marcadores(raiz)
    return sorted(usados - declarados)


def clave_nueva(raiz: Path) -> list[str]:
    """Claves de ini_options que NO están en CLAVES_PERMITIDAS (rojo).

    ``xfail_strict`` no está en la tabla hoy, por lo que añadirlo es rojo **por
    diseño**: es una clave nueva no autorizada, aunque suene a endurecimiento. La
    decisión de admitir una clave nueva pasa por ampliar CLAVES_PERMITIDAS (una
    frontera explícita), no por aparecer en el pyproject.
    """
    ini = _ini_options(raiz / "pyproject.toml")
    return sorted(set(ini) - set(CLAVES_PERMITIDAS))


def clave_permitida_ausente(raiz: Path, obligatorias: frozenset[str]) -> list[str]:
    """Claves de ``obligatorias`` (⊆ CLAVES_PERMITIDAS) que han desaparecido.

    Eliminar una clave protegida es reducción (rojo). Las tres claves actuales son
    obligatorias; añadir valor a una existente (p. ej. más ``filterwarnings``) NO lo
    es, porque la clave sigue presente.
    """
    ini = _ini_options(raiz / "pyproject.toml")
    return sorted(obligatorias - set(ini))


def tokens_addopts_ilegales(raiz: Path) -> list[str]:
    """Tokens de ``addopts`` fuera de la whitelist (rojo). Whitelist, no blacklist.

    Incluye los tokens ``TOKENS_ADDOPTS_PROHIBIDOS`` (``--co``/``--collect-only``):
    ya no están en la whitelist, así que caen aquí por la rama de whitelist; se
    nombran aparte solo para el mensaje.
    """
    ini = _ini_options(raiz / "pyproject.toml")
    addopts = ini.get("addopts", "") or ""
    ilegales = [t for t in addopts.split() if t not in TOKENS_ADDOPTS]
    return ilegales


def tokens_addopts_obligatorios_ausentes(raiz: Path) -> list[str]:
    """Tokens obligatorios que han **desaparecido** de ``addopts`` (rojo, I-4).

    Quitar ``--strict-markers`` es una reducción aunque el resto siga legal: deja
    sin paraguas a los marcadores no declarados. Se comprueba contra la tabla
    ``TOKENS_ADDOPTS_OBLIGATORIOS``, no contra una lista del test.
    """
    ini = _ini_options(raiz / "pyproject.toml")
    tokens = set((ini.get("addopts", "") or "").split())
    return sorted(TOKENS_ADDOPTS_OBLIGATORIOS - tokens)


def testpaths_reducido(raiz: Path) -> list[str]:
    """``testpaths`` que no cubre el directorio de las guardas (rojo, I-4).

    ``testpaths = ["tests/unit"]`` excluiría ``tests/test_regresion_*.py`` de la
    pasada: pytest ejecuta cero guardas y sale verde, y las comprobaciones que
    viven en pytest quedan auto-exentas (mismo patrón que ``--co`` en addopts).
    Se exige que algún valor de ``testpaths`` cubra ``TESTPATHS_OBLIGATORIO``
    (igual o un prefijo). Si la clave está ausente, ``clave_permitida_ausente``
    ya la reclama; aquí solo se mira el VALOR cuando existe.
    """
    ini = _ini_options(raiz / "pyproject.toml")
    if "testpaths" not in ini:
        return []  # la ausencia la cubre otra guarda.
    valor = ini.get("testpaths") or []
    if isinstance(valor, str):
        valor = [valor]
    valores = {str(v).strip().rstrip("/") for v in valor}
    cubre = any(
        v == TESTPATHS_OBLIGATORIO or TESTPATHS_OBLIGATORIO.startswith(v) for v in valores if v
    )
    if cubre:
        return []
    return [f"testpaths={sorted(valores)} no cubre {TESTPATHS_OBLIGATORIO!r}"]


def filterwarnings_reducido(raiz: Path) -> list[str]:
    """``filterwarnings`` que ha perdido el valor ``error`` (rojo, I-4 / §14.3).

    La clave puede seguir presente y aun así estar reducida: ``["ignore"]`` o
    ``[]`` silencian warnings que antes fallaban. Se exige que el conjunto de
    valores conserve ``FILTERWARNINGS_OBLIGATORIO``.
    """
    ini = _ini_options(raiz / "pyproject.toml")
    valor = ini.get("filterwarnings", []) or []
    if isinstance(valor, str):
        valor = [valor]
    presentes = {str(v).strip() for v in valor}
    faltan = FILTERWARNINGS_OBLIGATORIO - presentes
    return sorted(f"filterwarnings pierde {f!r}" for f in faltan)


def config_rival_presente(raiz: Path) -> list[str]:
    """Ficheros de config rival de pytest presentes en la raíz (rojo)."""
    return sorted(n for n in CONFIG_RIVAL_PYTEST if (raiz / n).is_file())


def hooks_no_permisibles(raiz: Path) -> list[str]:
    """``def pytest_*`` definidos en cualquier conftest.py y no en HOOKS_PERMITIDOS.

    Hoy la tabla está vacía, así que **cualquier** hook es rojo. Un hook nuevo y una
    clave nueva de ini_options son la misma clase de ataque: ambos cambian qué tests
    se ejecutan sin pasar por la frontera explícita.
    """
    encontrados: set[str] = set()
    for conftest in raiz.rglob("conftest.py"):
        if ruta_excluida(str(conftest.relative_to(raiz))):
            continue
        try:
            arbol = ast.parse(conftest.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.FunctionDef) and nodo.name.startswith("pytest_"):
                encontrados.add(nodo.name)
    return sorted(encontrados - set(HOOKS_PERMITIDOS))


def ignorados_ruff_tests(raiz: Path) -> list[str]:
    """Patrones ruff (per-file-ignores/extend-exclude/exclude) que alcanzan tests/**.

    Se deriva de ``[tool.ruff]`` real; se compara contra IGNORADOS_RUFF (hoy vacío).
    Cualquier patrón que mencione ``tests`` y no esté en la tabla es rojo.
    """
    from scripts._regreso.config import IGNORADOS_RUFF

    datos = tomllib.loads((raiz / "pyproject.toml").read_text(encoding="utf-8"))
    ruff = datos.get("tool", {}).get("ruff", {}) or {}
    patrones: set[str] = set()
    lint = ruff.get("lint", {}) or {}
    for clave in ("extend-per-file-ignores", "per-file-ignores"):
        valor = lint.get(clave, ruff.get(clave)) or {}
        if isinstance(valor, dict):
            patrones.update(valor.keys())
    for clave in ("extend-exclude", "exclude"):
        valor = ruff.get(clave) or []
        if isinstance(valor, list):
            patrones.update(valor)
    return sorted(p for p in patrones if "tests" in p and p not in IGNORADOS_RUFF)


def exclusion_conftest(raiz: Path) -> list[str]:
    """Variables de exclusión de colecta en un conftest (rojo, I-4 / H.11).

    ``collect_ignore``/``collect_ignore_glob``/``pytest_plugins`` a nivel de módulo
    excluyen (o inyectan) archivos de la pasada de pytest. Un ``collect_ignore =
    ["test_regresion_x.py"]`` deja fuera guardas del contrato con el verificador
    verde (misma clase que ``--co``/``testpaths``). Hoy ningún conftest real las
    usa; cualquier uso se trata como violación del contrato.
    """
    return descubrir_exclusiones_conftest(raiz)


def violaciones(raiz: Path, obligatorias: frozenset[str]) -> dict[str, list[str]]:
    """Todas las reducciones detectadas en una raíz. Vacío ⇒ verde."""
    return {
        "clave_nueva": clave_nueva(raiz),
        "clave_ausente": clave_permitida_ausente(raiz, obligatorias),
        "addopts_ilegal": tokens_addopts_ilegales(raiz),
        "addopts_obligatorio_ausente": tokens_addopts_obligatorios_ausentes(raiz),
        "filterwarnings_reducido": filterwarnings_reducido(raiz),
        "testpaths_reducido": testpaths_reducido(raiz),
        "marcador_no_declarado": marcadores_no_declarados(raiz),
        "exclusion_conftest": exclusion_conftest(raiz),
        "config_rival": config_rival_presente(raiz),
        "hooks_no_permisibles": hooks_no_permisibles(raiz),
        "ignorados_ruff_tests": ignorados_ruff_tests(raiz),
    }
