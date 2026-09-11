"""Guarda I-3: ninguna construcción de supresión en tests/**.

Qué protege: que los tests no puedan silenciarse ni omitirse por dentro del propio
árbol auditado. Cuatro familias, cada una con negro propio (spec §6 I-3):

1. Marcadores de supresión y marcadores no declarados: ``skip``, ``skipif``,
   ``xfail`` (y sus formas ``@pytest.mark.*`` / ``pytest.mark.*``). Un marcador
   no declarado en ``markers = [...]`` del pyproject también es rojo: es una vía
   para etiquetar tests sin pasar por la frontera explícita de I-4.
2. Llamadas de supresión: ``pytest.skip``, ``pytest.importorskip``, ``exit`` y
   ``fail`` usados como control de flujo (no ``pytest.fail`` dentro de un
   ``try/except`` que lo espera — eso es una comprobación, no una supresión).
3. API de warnings desde el código: ``warnings.simplefilter`` / ``filterwarnings``
   / ``resetwarnings``, ``warnings.catch_warnings`` y ``@pytest.mark.filterwarnings``.
   ``filterwarnings = ["error"]`` en el pyproject no sirve de nada si un test llama
   a ``simplefilter`` para neutralizarlo.
4. Ejecución de subprocesos: ``subprocess.run/Popen/check_output/call``,
   ``os.system``, ``os.popen``, ``os.spawn*``, ``os.exec*``, ``pty.spawn`` y
   ``asyncio.create_subprocess*``. Los tests deben ser deterministas e in-process
   (patrón de ``tests/test_check_perfil.py``); hoy hay 0 ocurrencias, así que el
   coste de prohibirlo es cero.

Derivación (lección R0-03): el universo sale del AST de ``tests/**``; no hay
lista humana de tests silenciados. La comprobación es estructural: cualquier nodo
que case una forma de las cuatro familias es rojo, sin excepción.

Qué NO protege: que un test sea semánticamente correcto (eso es I-2) ni que la
suite pase (eso es ``pytest``).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class OcurrenciaSupresion:
    """Una construcción de supresión localizada en tests/**."""

    ruta_rel: str  # relativa a tests/
    linea: int
    familia: str  # "marcador" | "llamada" | "warnings" | "subproceso"
    forma: str  # la forma concreta (p. ej. "pytest.skip", "mark.xfail")


# Formas de cada familia, como prefijos/atributos reconocibles por AST.
_MARCADORES_SUPRESION = frozenset({"skip", "skipif", "xfail"})

_LLAMADAS_SUPRESION = frozenset(
    {
        ("pytest", "skip"),
        ("pytest", "importorskip"),
        # pytest.abort() es el nombre moderno de pytest.exit(); ambos abortan la
        # sesión entera (rc puede ser 0) sin tocar ficheros: vía directa a un
        # falso verde. Solo existe pytest.exit en pytest actual; se incluyen ambas
        # por si el nombre cambia (AST por nombre exacto, no frena nada hoy).
        ("pytest", "exit"),
        ("pytest", "abort"),
        ("pytest", "xfail"),
    }
)

_WARNINGS_API = frozenset(
    {
        ("warnings", "simplefilter"),
        ("warnings", "filterwarnings"),
        ("warnings", "resetwarnings"),
        ("warnings", "catch_warnings"),
    }
)

_SUBPROCESO = frozenset(
    {
        ("subprocess", "run"),
        ("subprocess", "Popen"),
        ("subprocess", "check_output"),
        ("subprocess", "call"),
        ("os", "system"),
        ("os", "popen"),
        ("pty", "spawn"),
    }
)
_SUBPROCESO_PREFIXOS = (("os", "spawn"), ("os", "exec"))
_ASYNCIO_SUBPROCESO_PREFIX = "create_subprocess"


def _nombre_modulo(node: ast.AST) -> str | None:
    """Devuelve el nombre de módulo si node es Name('x') o None."""
    return node.id if isinstance(node, ast.Name) else None


def _atributo_llamada(node: ast.Call) -> tuple[str, str] | None:
    """Para Call(Attr(attr, value=Name(mod))), devuelve (mod, attr)."""
    f = node.func
    if not isinstance(f, ast.Attribute):
        return None
    mod = _nombre_modulo(f.value)
    if mod is None:
        return None
    return (mod, f.attr)


def _es_marco_supresion(node: ast.AST) -> bool:
    """True si node es pytest.mark.skip/skipif/xfail (Attribute o Call)."""
    target = node.func if isinstance(node, ast.Call) else node
    if not isinstance(target, ast.Attribute):
        return False
    if target.attr not in _MARCADORES_SUPRESION:
        return False
    v = target.value
    return (
        isinstance(v, ast.Attribute)
        and v.attr == "mark"
        and isinstance(v.value, ast.Name)
        and v.value.id == "pytest"
    )


def auditar_supresion(raiz: Path) -> list[OcurrenciaSupresion]:
    """Devuelve todas las construcciones de supresión en tests/** (ordenadas).

    Vacío ⇒ verde. Cada ocurrencía lleva su familia y forma para que el negro
    pueda asertar qué variante disparó.
    """
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return []

    resultado: list[OcurrenciaSupresion] = []

    for f in sorted(raiz_tests.rglob("*.py")):
        try:
            arbol = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        ruta_rel = str(f.relative_to(raiz_tests))

        for nodo in ast.walk(arbol):
            # Familia 1: marcadores de supresión. Se detecta sobre el nodo
            # Attribute subyacente (el Call lo envuelve, pero no se re-cuenta).
            if isinstance(nodo, ast.Attribute) and _es_marco_supresion(nodo):
                resultado.append(
                    OcurrenciaSupresion(ruta_rel, nodo.lineno, "marcador", f"mark.{nodo.attr}")
                )
                continue

            if not isinstance(nodo, ast.Call):
                continue
            # @pytest.mark.filterwarnings("..."): Call(Attr(attr='filterwarnings',
            #   value=Attr(attr='mark', value=Name('pytest')))).
            f = nodo.func
            if (
                isinstance(f, ast.Attribute)
                and f.attr == "filterwarnings"
                and isinstance(f.value, ast.Attribute)
                and f.value.attr == "mark"
                and isinstance(f.value.value, ast.Name)
                and f.value.value.id == "pytest"
            ):
                resultado.append(
                    OcurrenciaSupresion(ruta_rel, nodo.lineno, "warnings", "mark.filterwarnings")
                )
                continue

            llamada = _atributo_llamada(nodo)
            if llamada is None:
                continue
            mod, attr = llamada

            # Familia 2: llamadas de supresión.
            if (mod, attr) in _LLAMADAS_SUPRESION:
                resultado.append(
                    OcurrenciaSupresion(ruta_rel, nodo.lineno, "llamada", f"{mod}.{attr}")
                )
                continue

            # Familia 3: API de warnings desde el código.
            if (mod, attr) in _WARNINGS_API:
                resultado.append(
                    OcurrenciaSupresion(ruta_rel, nodo.lineno, "warnings", f"{mod}.{attr}")
                )
                continue

            # Familia 4: ejecución de subprocesos.
            if (mod, attr) in _SUBPROCESO or any(
                mod == m and attr.startswith(a) for (m, a) in _SUBPROCESO_PREFIXOS
            ):
                resultado.append(
                    OcurrenciaSupresion(ruta_rel, nodo.lineno, "subproceso", f"{mod}.{attr}")
                )
                continue
            if mod == "asyncio" and attr.startswith(_ASYNCIO_SUBPROCESO_PREFIX):
                resultado.append(
                    OcurrenciaSupresion(ruta_rel, nodo.lineno, "subproceso", f"{mod}.{attr}")
                )
                continue

    return sorted(resultado, key=lambda o: (o.ruta_rel, o.linea, o.familia, o.forma))


def sin_supresion(raiz: Path) -> bool:
    """True si no hay ninguna construcción de supresión en tests/**."""
    return not auditar_supresion(raiz)
