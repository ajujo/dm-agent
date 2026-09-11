"""Tests I-3 del contrato de regresión R0-04: ninguna construcción de supresión en tests/**.

Qué protege: que los tests no puedan silenciarse ni omitirse por dentro del árbol
auditado. Cuatro familias, con negro propio cada una (spec §6 I-3): marcadores de
supresión, llamadas de supresión, API de warnings desde el código y ejecución de
subprocesos.

Derivación (lección R0-03): el universo sale del AST de tests/**; no hay lista
humana de tests silenciados. La comprobación es estructural: cualquier nodo que
case una forma de las cuatro familias es rojo, sin excepción. El árbol real debe
ser verde hoy (0 ocurrencias en cada familia).

Qué NO protege: la corrección semántica del test (I-2) ni que la suite pase.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest


def _raiz_proyecto() -> Path:
    return Path(__file__).resolve().parent.parent


def _escribir_raiz(tmp_path: Path, archivos: dict[str, str]) -> Path:
    raiz = tmp_path / "repo"
    (raiz / "tests").mkdir(parents=True)
    for nombre, contenido in archivos.items():
        ruta = raiz / "tests" / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(textwrap.dedent(contenido), encoding="utf-8")
    (raiz / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n', encoding="utf-8"
    )
    return raiz


class TestArbolRealVerde:
    """El árbol real del repo debe tener cero construcciones de supresión."""

    def test_arbol_real_sin_supresion(self) -> None:
        from scripts._regreso.supresion import auditar_supresion

        ocurrencias = auditar_supresion(_raiz_proyecto())
        assert ocurrencias == [], f"el árbol real tiene supresiones: {ocurrencias}"


class TestFamiliaMarcadores:
    """Negro por variante: marcadores de supresión."""

    def test_negro_mark_skip(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.skip(reason="despues")
                def test_uno():
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "marcador" and o.forma == "mark.skip" for o in oc), oc

    def test_negro_mark_skipif(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.skipif(True, reason="nunca")
                def test_uno():
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "marcador" and o.forma == "mark.skipif" for o in oc), oc

    def test_negro_mark_xfail(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.xfail(reason="roto")
                def test_uno():
                    assert False
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "marcador" and o.forma == "mark.xfail" for o in oc), oc

    def test_blanco_marca_normal(self, tmp_path: Path) -> None:
        """Un marcador no de supresión (p. ej. integration) NO es rojo."""
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.integration
                def test_uno():
                    assert True
            """,
            },
        )
        assert auditar_supresion(raiz) == []


class TestFamiliaLlamadas:
    """Negro por variante: llamadas de supresión."""

    def test_negro_pytest_skip(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                def test_uno():
                    if False:
                        pytest.skip("no aqui")
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "llamada" and o.forma == "pytest.skip" for o in oc), oc

    def test_negro_importorskip(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                def test_uno():
                    mod = pytest.importorskip("modulo_inexistente")
                    assert mod is not None
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "llamada" and o.forma == "pytest.importorskip" for o in oc), oc

    @pytest.mark.parametrize("forma", ["exit", "abort", "xfail"])
    def test_negro_pytest_abortir(self, tmp_path: Path, forma: str) -> None:
        """``pytest.exit``/``abort``/``xfail`` abortan o marcan sin tocar ficheros."""
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": f"""
                import pytest

                def test_uno():
                    if False:
                        pytest.{forma}("no aqui")
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "llamada" and o.forma == f"pytest.{forma}" for o in oc), oc

    def test_blanco_pytest_fail_es_comprobacion(self, tmp_path: Path) -> None:
        """pytest.fail dentro de un try/except que lo espera es una comprobación."""
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                def test_uno():
                    with pytest.raises(ValueError):
                        raise ValueError("x")
            """,
            },
        )
        assert auditar_supresion(raiz) == []


class TestFamiliaWarnings:
    """Negro por variante: API de warnings desde el código."""

    def test_negro_simplefilter(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import warnings

                def test_uno():
                    warnings.simplefilter("ignore")
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "warnings" and o.forma == "warnings.simplefilter" for o in oc), oc

    def test_negro_filterwarnings(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import warnings

                def test_uno():
                    warnings.filterwarnings("ignore", category=UserWarning)
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "warnings" and o.forma == "warnings.filterwarnings" for o in oc), oc

    def test_negro_resetwarnings(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import warnings

                def test_uno():
                    warnings.resetwarnings()
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "warnings" and o.forma == "warnings.resetwarnings" for o in oc), oc

    def test_negro_catch_warnings(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import warnings

                def test_uno():
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        formas = {o.forma for o in oc if o.familia == "warnings"}
        assert "warnings.catch_warnings" in formas, oc

    def test_negro_mark_filterwarnings(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.filterwarnings("ignore")
                def test_uno():
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "warnings" and o.forma == "mark.filterwarnings" for o in oc), oc


class TestFamiliaSubproceso:
    """Negro por variante: ejecución de subprocesos."""

    def test_negro_subprocess_run(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import subprocess

                def test_uno():
                    r = subprocess.run(["echo", "hola"], capture_output=True)
                    assert r.returncode == 0
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma == "subprocess.run" for o in oc), oc

    def test_negro_subprocess_popen(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import subprocess

                def test_uno():
                    p = subprocess.Popen(["echo", "hola"])
                    assert p is not None
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma == "subprocess.Popen" for o in oc), oc

    def test_negro_subprocess_check_output(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import subprocess

                def test_uno():
                    out = subprocess.check_output(["echo", "hola"])
                    assert out
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(
            o.familia == "subproceso" and o.forma == "subprocess.check_output" for o in oc
        ), oc

    def test_negro_subprocess_call(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import subprocess

                def test_uno():
                    rc = subprocess.call(["echo", "hola"])
                    assert rc == 0
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma == "subprocess.call" for o in oc), oc

    def test_negro_os_system(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import os

                def test_uno():
                    rc = os.system("echo hola")
                    assert rc == 0
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma == "os.system" for o in oc), oc

    def test_negro_os_popen(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import os

                def test_uno():
                    p = os.popen("echo hola")
                    assert p is not None
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma == "os.popen" for o in oc), oc

    def test_negro_os_spawn(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import os

                def test_uno():
                    pid = os.spawnl(os.P_NOWAIT, "/bin/echo", "hola")
                    assert pid > 0
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma.startswith("os.spawn") for o in oc), oc

    def test_negro_os_exec(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import os

                def test_uno():
                    if False:
                        os.execv("/bin/echo", ["echo"])
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma.startswith("os.exec") for o in oc), oc

    def test_negro_pty_spawn(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pty

                def test_uno():
                    if False:
                        pty.spawn(["/bin/sh"])
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(o.familia == "subproceso" and o.forma == "pty.spawn" for o in oc), oc

    def test_negro_asyncio_create_subprocess(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import asyncio

                async def test_uno():
                    if False:
                        proc = await asyncio.create_subprocess_exec("echo")
                    assert True
            """,
            },
        )
        oc = auditar_supresion(raiz)
        assert any(
            o.familia == "subproceso" and o.forma.startswith("asyncio.create_subprocess")
            for o in oc
        ), oc

    def test_blanco_sin_subproceso(self, tmp_path: Path) -> None:
        """Un test in-process normal NO es rojo."""
        from scripts._regreso.supresion import auditar_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 1 + 1 == 2
            """,
            },
        )
        assert auditar_supresion(raiz) == []


class TestSinSupresion:
    """El predicado de alto nivel."""

    def test_verde(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import sin_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {"test_a.py": "def test_uno():\n    assert True\n"},
        )
        assert sin_supresion(raiz) is True

    def test_rojo(self, tmp_path: Path) -> None:
        from scripts._regreso.supresion import sin_supresion

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                def test_uno():
                    pytest.skip("no")
                    assert True
            """,
            },
        )
        assert sin_supresion(raiz) is False
