"""Registro estructural de reglas del regresor (I-8, R0-04).

Qué protege: que ninguna regla del regresor sea decorativa. Cada regla es un
``dataclass`` congelado con ``negro`` (código que DEBE violarla) y ``blanco``
(código que NO debe violarla), ambos obligatorios por construcción: una regla sin
negro o sin blanco es un ``TypeError`` en import, no un test rojo que nadie mira.

El conjunto de reglas se deriva con ``dataclasses.fields()`` sobre la clase
``ReglasR004``: los campos SON el inventario. El test exige **igualdad** de
conjuntos (no ≥) y ejecuta cada negro (debe disparar) y cada blanco (no debe).

Esto corrige el F3 de la primera pasada, que era una recaída literal del fallo de
R0-03: K3 comparaba ``n(NEGRO_* en globals()) ≥ len(REGLAS_R004)`` siendo
``REGLAS_R004`` una constante escrita a mano por el mismo autor que añade la regla.
Añadir una regla sin negro no cambiaba ninguno de los dos recuentos.

Qué NO protege: que el auditor subyacente sea semánticamente correcto (eso es I-2)
ni que las reglas cubran todas las formas posibles de violación (límite H.8).
"""

from __future__ import annotations

import ast
import dataclasses
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Regla:
    """Una regla del regresor con sus casos de refutación obligatorios.

    ``negro`` y ``blanco`` son obligatorios por construcción: el dataclass no
    permite instanciarlos vacíos (``__post_init__`` lanza). El código se audita
    con :func:`auditar_fragmento` para decidir si dispara o no.
    """

    nombre: str
    descripcion: str
    negro: str  # código que DEBE violar la regla (debe disparar)
    blanco: str  # código que NO debe violarla (no debe disparar)

    def __post_init__(self) -> None:
        if not self.negro.strip():
            raise TypeError(
                f"Regla {self.nombre!r} sin negro: una regla sin caso de refutación es decorativa"
            )
        if not self.blanco.strip():
            raise TypeError(
                f"Regla {self.nombre!r} sin blanco: un negro sin falso-positivo "
                "no demuestra selectividad"
            )


def auditar_fragmento(codigo: str, nombre_regla: str) -> list[str]:
    """Audita un fragmento de código suelto contra la regla ``nombre_regla``.

    Devuelve una lista de violaciones (vacía = blanco). El auditor es el mismo
    que usan las reglas del módulo: cada regla tiene su propio ``_auditar_<slug>``
    que devuelve las violaciones para ese fragmento concreto.

    El fragmento se parsea con ``ast.parse`` y se recorre; no se escribe en disco
    (los negros/blancos son autocontenidos, no dependen del árbol auditado).
    """
    try:
        arbol = ast.parse(codigo)
    except SyntaxError as e:
        return [f"sintaxis inválida: {e}"]

    auditor = _AUDITORS.get(nombre_regla)
    if auditor is None:
        return [f"regla desconocida: {nombre_regla!r} (no tiene auditor registrado)"]
    return auditor(arbol, codigo)


# ---------------------------------------------------------------------------
# Auditores por regla (uno por slug; cada uno devuelve violaciones del fragmento)
# ---------------------------------------------------------------------------


def _auditar_supresion_marcador(arbol: ast.Module, codigo: str) -> list[str]:
    """I-3 familia 1: marcadores de supresión (skip/skipif/xfail)."""
    # El fragmento se audita como si fuera tests/<nombre>.py: se reutiliza el
    # auditor real escribiendo en un tmp in-memory no es posible, así que se
    # delega a una versión local que recorre el AST directamente.
    import tempfile
    from pathlib import Path

    from scripts._regreso.supresion import auditar_supresion

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "tests").mkdir()
        (raiz / "tests" / "fragmento.py").write_text(codigo, encoding="utf-8")
        ocurrencias = auditar_supresion(raiz)
    return [f"{o.familia}:{o.forma}" for o in ocurrencias if o.familia == "marcador"]


def _auditar_supresion_llamada(arbol: ast.Module, codigo: str) -> list[str]:
    """I-3 familia 2: llamadas de supresión (pytest.skip, importorskip)."""
    import tempfile
    from pathlib import Path

    from scripts._regreso.supresion import auditar_supresion

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "tests").mkdir()
        (raiz / "tests" / "fragmento.py").write_text(codigo, encoding="utf-8")
        ocurrencias = auditar_supresion(raiz)
    return [f"{o.familia}:{o.forma}" for o in ocurrencias if o.familia == "llamada"]


def _auditar_supresion_warnings(arbol: ast.Module, codigo: str) -> list[str]:
    """I-3 familia 3: API de warnings desde el código."""
    import tempfile
    from pathlib import Path

    from scripts._regreso.supresion import auditar_supresion

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "tests").mkdir()
        (raiz / "tests" / "fragmento.py").write_text(codigo, encoding="utf-8")
        ocurrencias = auditar_supresion(raiz)
    return [f"{o.familia}:{o.forma}" for o in ocurrencias if o.familia == "warnings"]


def _auditar_supresion_subproceso(arbol: ast.Module, codigo: str) -> list[str]:
    """I-3 familia 4: ejecución de subprocesos."""
    import tempfile
    from pathlib import Path

    from scripts._regreso.supresion import auditar_supresion

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "tests").mkdir()
        (raiz / "tests" / "fragmento.py").write_text(codigo, encoding="utf-8")
        ocurrencias = auditar_supresion(raiz)
    return [f"{o.familia}:{o.forma}" for o in ocurrencias if o.familia == "subproceso"]


_AUDITORS: dict[str, Callable[[ast.Module, str], list[str]]] = {
    "supresion_marcador": _auditar_supresion_marcador,
    "supresion_llamada": _auditar_supresion_llamada,
    "supresion_warnings": _auditar_supresion_warnings,
    "supresion_subproceso": _auditar_supresion_subproceso,
}


# ---------------------------------------------------------------------------
# Inventario de reglas: los campos SON el conjunto (derivado por dataclasses.fields)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ReglasR004:
    """Inventario estructural de las reglas del regresor R0-04.

    Cada campo es una ``Regla``; ``dataclasses.fields(ReglasR004)`` deriva el
    conjunto. Una regla sin negro o sin blanco no puede existir (TypeError en
    import). El test exige igualdad exacta entre los nombres de campos y los
    nombres de reglas, y ejecuta cada negro/blanco.
    """

    supresion_marcador: Regla = Regla(
        nombre="supresion_marcador",
        descripcion="I-3 familia 1: ningún marcador de supresión (skip/skipif/xfail) en tests/**",
        negro=(
            "import pytest\n@pytest.mark.skip(reason='despues')\ndef test_uno():\n    assert True\n"
        ),
        blanco=("import pytest\n@pytest.mark.integration\ndef test_uno():\n    assert True\n"),
    )
    supresion_llamada: Regla = Regla(
        nombre="supresion_llamada",
        descripcion=(
            "I-3 familia 2: ninguna llamada de supresión (pytest.skip/importorskip) en tests/**"
        ),
        negro=(
            "import pytest\n"
            "def test_uno():\n"
            "    if False:\n"
            "        pytest.skip('no')\n"
            "    assert True\n"
        ),
        blanco=(
            "import pytest\n"
            "def test_uno():\n"
            "    with pytest.raises(ValueError):\n"
            "        raise ValueError('x')\n"
        ),
    )
    supresion_warnings: Regla = Regla(
        nombre="supresion_warnings",
        descripcion="I-3 familia 3: ninguna API de warnings desde el código en tests/**",
        negro=(
            "import warnings\n"
            "def test_uno():\n"
            "    warnings.simplefilter('ignore')\n"
            "    assert True\n"
        ),
        blanco=("import warnings\ndef test_uno():\n    assert True\n"),
    )
    supresion_subproceso: Regla = Regla(
        nombre="supresion_subproceso",
        descripcion="I-3 familia 4: ninguna ejecución de subprocesos en tests/**",
        negro=(
            "import subprocess\n"
            "def test_uno():\n"
            "    r = subprocess.run(['echo', 'x'], capture_output=True)\n"
            "    assert r.returncode == 0\n"
        ),
        blanco=("def test_uno():\n    assert 1 + 1 == 2\n"),
    )


def nombres_reglas() -> frozenset[str]:
    """Deriva el conjunto de nombres de reglas por ``dataclasses.fields``.

    Es la única fuente de verdad: no hay lista paralela escrita a mano. Si se añade
    un campo a ``ReglasR004`` sin auditor en ``_AUDITORS``, el test K3 lo detecta
    (desigualdad de conjuntos).
    """
    return frozenset(f.name for f in dataclasses.fields(ReglasR004))


def reglas() -> dict[str, Regla]:
    """Devuelve todas las reglas como {nombre: Regla}, derivado por fields()."""
    resultado: dict[str, Regla] = {}
    for f in dataclasses.fields(ReglasR004):
        valor = getattr(ReglasR004, f.name)
        if not isinstance(valor, Regla):
            raise TypeError(f"campo {f.name!r} de ReglasR004 no es una Regla")
        resultado[valor.nombre] = valor
    return resultado
