"""Tests para scripts/_regreso/descubrimiento.py — universos derivados por AST.

Qué protege: que el descubrimiento vea TODA la suite (módulo, clase, anidada),
los helpers por clausura transitiva, fixtures por decorador, hooks y marcadores.
Qué NO protege: que las métricas sean correctas (eso es I-2).

Ningún tamaño de universo aparece en un assert: crecer es libre, encoger sin
retirada es rojo. Los tests aquí fijan el comportamiento sobre árboles sintéticos
en tmp_path, no recuentos del repo real.
"""

from __future__ import annotations

import textwrap
from pathlib import Path


def _escribir_raiz(tmp_path: Path, archivos: dict[str, str]) -> Path:
    """Crea una estructura tests/ sintética en tmp_path."""
    raiz = tmp_path / "repo"
    (raiz / "tests").mkdir(parents=True)
    for nombre, contenido in archivos.items():
        ruta = raiz / "tests" / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(textwrap.dedent(contenido))
    return raiz


class TestDescubrirTests:
    """I-1: toda def test_* a cualquier profundidad."""

    def test_nivel_modulo(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True

                def test_dos():
                    assert 1 == 1
            """,
            },
        )
        tests = descubrir_tests(raiz)
        ids = {t["id"] for t in tests}
        assert "test_a.py::test_uno" in ids
        assert "test_a.py::test_dos" in ids

    def test_metodo_de_clase(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_b.py": """
                class TestAlgo:
                    def test_tres(self):
                        assert True

                    def test_cuatro(self):
                        assert 2 == 2
            """,
            },
        )
        tests = descubrir_tests(raiz)
        ids = {t["id"] for t in tests}
        assert "test_b.py::TestAlgo::test_tres" in ids
        assert "test_b.py::TestAlgo::test_cuatro" in ids

    def test_anidado(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_c.py": """
                class TestExterno:
                    class TestInterno:
                        def test_anidado(self):
                            assert True
            """,
            },
        )
        tests = descubrir_tests(raiz)
        ids = {t["id"] for t in tests}
        assert "test_c.py::TestExterno::TestInterno::test_anidado" in ids

    def test_async_def(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_d.py": """
                async def test_async():
                    assert True
            """,
            },
        )
        tests = descubrir_tests(raiz)
        ids = {t["id"] for t in tests}
        assert "test_d.py::test_async" in ids

    def test_no_detecta_no_test(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_e.py": """
                def helper_no_test():
                    assert True

                def test_real():
                    assert True
            """,
            },
        )
        tests = descubrir_tests(raiz)
        ids = {t["id"] for t in tests}
        assert "test_e.py::helper_no_test" not in ids
        assert "test_e.py::test_real" in ids

    def test_identidad_incluye_modulo(self, tmp_path: Path) -> None:
        """Dos ficheros con el mismo nombre de clase no colisionan."""
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_x.py": """
                class TestPromptTransicion:
                    def test_a(self):
                        assert True
            """,
                "test_y.py": """
                class TestPromptTransicion:
                    def test_b(self):
                        assert True
            """,
            },
        )
        tests = descubrir_tests(raiz)
        ids = {t["id"] for t in tests}
        assert "test_x.py::TestPromptTransicion::test_a" in ids
        assert "test_y.py::TestPromptTransicion::test_b" in ids


class TestDescubrirHelpers:
    """§5: clausura transitiva de helpers con comprobaciones."""

    def test_helper_directo(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_helpers

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def _verificar(x):
                    assert x > 0

                def test_uno():
                    _verificar(1)
            """,
            },
        )
        helpers = descubrir_helpers(raiz)
        ids = {h["id"] for h in helpers}
        assert "test_a.py::_verificar" in ids

    def test_helper_transitivo(self, tmp_path: Path) -> None:
        """K14: reanclar un helper para que solo lo llame otro helper.
        _base tiene assert, _intermedio no → solo _base es helper."""
        from scripts._regreso.descubrimiento import descubrir_helpers

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def _base(x):
                    assert x > 0

                def _intermedio(x):
                    _base(x)

                def test_uno():
                    _intermedio(1)
            """,
            },
        )
        helpers = descubrir_helpers(raiz)
        ids = {h["id"] for h in helpers}
        # _base es alcanzable transitivamente a través de _intermedio.
        assert "test_a.py::_base" in ids
        # _intermedio no tiene comprobación propia → no es helper.
        assert "test_a.py::_intermedio" not in ids

    def test_metodo_self(self, tmp_path: Path) -> None:
        """Los métodos llamados vía self.method() son helpers si tienen comprobaciones."""
        from scripts._regreso.descubrimiento import descubrir_helpers

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                class TestX:
                    def _verificar_sin_dano(self, texto):
                        assert "dano" not in texto

                    def test_uno(self):
                        self._verificar_sin_dano("ok")
            """,
            },
        )
        helpers = descubrir_helpers(raiz)
        ids = {h["id"] for h in helpers}
        assert "test_a.py::TestX::_verificar_sin_dano" in ids

    def test_helper_sin_comprobacion_no_es_helper(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_helpers

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def _crear_dato(x):
                    return x * 2

                def test_uno():
                    assert _crear_dato(3) == 6
            """,
            },
        )
        helpers = descubrir_helpers(raiz)
        ids = {h["id"] for h in helpers}
        assert "test_a.py::_crear_dato" not in ids

    def test_ciclo_termina(self, tmp_path: Path) -> None:
        """A↔B se añade una vez; el recorrido termina. _a tiene assert, _b no."""
        from scripts._regreso.descubrimiento import descubrir_helpers

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def _a(x):
                    assert x > 0
                    _b(x)

                def _b(x):
                    _a(x)

                def test_uno():
                    _a(1)
            """,
            },
        )
        helpers = descubrir_helpers(raiz)
        ids = {h["id"] for h in helpers}
        assert "test_a.py::_a" in ids
        # _b no tiene comprobación propia → no es helper, pero el ciclo termina.
        assert "test_a.py::_b" not in ids

    def test_fixture_no_es_helper(self, tmp_path: Path) -> None:
        """Una fixture con @pytest.fixture no entra en el universo de helpers.

                Negro (I-7a): si la clausura transitiva dejara entrar fixtures por la vía
        común de helpers, una fixture vaciada podría salirse del contrato. La fixture es
        un universo propio (§5) y su vaciado lo cubre I-7b sobre su propia métrica.
        """
        from scripts._regreso.descubrimiento import descubrir_helpers

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.fixture
                def mi_fixture():
                    assert True
                    return 42

                def test_uno(mi_fixture):
                    assert mi_fixture == 42
            """,
            },
        )
        helpers = descubrir_helpers(raiz)
        ids = {h["id"] for h in helpers}
        assert "test_a.py::mi_fixture" not in ids


class TestDescubrirFixtures:
    """§5: toda def decorada con @pytest.fixture."""

    def test_fixture_modulo(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_fixtures

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.fixture
                def fixture_a():
                    return 1

                @pytest.fixture(autouse=True)
                def fixture_b():
                    pass
            """,
            },
        )
        fixtures = descubrir_fixtures(raiz)
        ids = {f["id"] for f in fixtures}
        assert "test_a.py::fixture_a" in ids
        assert "test_a.py::fixture_b" in ids

    def test_fixture_metodo(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_fixtures

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                class TestX:
                    @pytest.fixture
                    def fixture_c(self):
                        return 2
            """,
            },
        )
        fixtures = descubrir_fixtures(raiz)
        ids = {f["id"] for f in fixtures}
        assert "test_a.py::TestX::fixture_c" in ids

    def test_no_fixture_sin_decorador(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_fixtures

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def fixture_like():
                    return 3
            """,
            },
        )
        fixtures = descubrir_fixtures(raiz)
        assert len(fixtures) == 0


class TestDescubrirHooks:
    """§5: toda def pytest_* en cualquier conftest.py."""

    def test_hook_conftest(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_hooks

        raiz = _escribir_raiz(
            tmp_path,
            {
                "conftest.py": """
                def pytest_collection_modifyitems(items):
                    pass
            """,
            },
        )
        hooks = descubrir_hooks(raiz)
        ids = {h["id"] for h in hooks}
        assert "conftest.py::pytest_collection_modifyitems" in ids

    def test_hook_no_en_conftest(self, tmp_path: Path) -> None:
        """Una def pytest_* fuera de conftest.py no es un hook."""
        from scripts._regreso.descubrimiento import descubrir_hooks

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def pytest_something():
                    pass
            """,
            },
        )
        hooks = descubrir_hooks(raiz)
        assert len(hooks) == 0


class TestDescubrirMarcadores:
    """§5: todo @pytest.mark.X en tests/**."""

    def test_marcador_simple(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_marcadores

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.slow
                def test_uno():
                    assert True
            """,
            },
        )
        marcadores = descubrir_marcadores(raiz)
        assert "slow" in marcadores

    def test_marcador_con_param(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_marcadores

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.parametrize("x", [1, 2])
                def test_uno(x):
                    assert x > 0
            """,
            },
        )
        marcadores = descubrir_marcadores(raiz)
        assert "parametrize" in marcadores


class TestMetricas:
    """§6: métricas por def."""

    def test_n_comprobaciones_assert(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert 1 == 1
                    assert 2 == 2
            """,
            },
        )
        tests = descubrir_tests(raiz)
        t = next(t for t in tests if t["id"] == "test_a.py::test_uno")
        assert t["n_aserciones"] == 2
        assert t["n_comprobaciones"] >= 2

    def test_n_raises(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                def test_uno():
                    with pytest.raises(ValueError):
                        int("x")
            """,
            },
        )
        tests = descubrir_tests(raiz)
        t = next(t for t in tests if t["id"] == "test_a.py::test_uno")
        assert t["n_raises"] == 1

    def test_n_llamadas_helper(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def _verificar(x):
                    assert x > 0

                def test_uno():
                    _verificar(1)
                    _verificar(2)
            """,
            },
        )
        tests = descubrir_tests(raiz)
        t = next(t for t in tests if t["id"] == "test_a.py::test_uno")
        assert t["n_llamadas_helper"] == 2

    def test_n_parametros(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                import pytest

                @pytest.mark.parametrize("x", [1, 2, 3])
                def test_uno(x):
                    assert x > 0
            """,
            },
        )
        tests = descubrir_tests(raiz)
        t = next(t for t in tests if t["id"] == "test_a.py::test_uno")
        assert t["n_parametros"] == 3

    def test_raise_manual_cuenta(self, tmp_path: Path) -> None:
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    if False:
                        raise AssertionError("manual")
            """,
            },
        )
        tests = descubrir_tests(raiz)
        t = next(t for t in tests if t["id"] == "test_a.py::test_uno")
        assert t["n_comprobaciones"] >= 1

    def test_suelo_cero(self, tmp_path: Path) -> None:
        """Un test con pass tiene n_comprobaciones == 0."""
        from scripts._regreso.descubrimiento import descubrir_tests

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_vacio():
                    pass
            """,
            },
        )
        tests = descubrir_tests(raiz)
        t = next(t for t in tests if t["id"] == "test_a.py::test_vacio")
        assert t["n_comprobaciones"] == 0
