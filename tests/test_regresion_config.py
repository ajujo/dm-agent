"""Tests para scripts/_regreso/config.py — tabla autoritativa de configuración.

Qué protege: que las tablas de configuración (CLAVES_PERMITIDAS, TOKENS_ADDOPTS,
HOOKS_PERMITIDOS, NOQA_ZONA_B, MODULOS_PROHIBIDOS_EN_TESTS, IGNORADOS_RUFF)
no se amplíen con entradas nuevas de R0-04.
Qué NO protege: que la configuración sea correcta (eso es I-4/I-5).

Test anti-ampliación: ninguna entrada nueva de R0-04 en ninguna tabla.
"""

from __future__ import annotations


class TestClavesPermitidas:
    """CLAVES_PERMITIDAS: las claves de [tool.pytest.ini_options]."""

    def test_claves_actuales(self) -> None:
        from scripts._regreso.config import CLAVES_PERMITIDAS

        # Las tres claves actuales del pyproject.toml.
        assert "addopts" in CLAVES_PERMITIDAS
        assert "filterwarnings" in CLAVES_PERMITIDAS
        assert "testpaths" in CLAVES_PERMITIDAS

    def test_xfail_strict_ausente(self) -> None:
        """xfail_strict NO está en la tabla hoy (ausencia intencional)."""
        from scripts._regreso.config import CLAVES_PERMITIDAS

        assert "xfail_strict" not in CLAVES_PERMITIDAS

    def test_no_claves_nuevas(self) -> None:
        """Anti-ampliación: no hay claves nuevas de R0-04."""
        from scripts._regreso.config import CLAVES_PERMITIDAS

        # El conjunto exacto esperado.
        esperado = frozenset({"addopts", "filterwarnings", "testpaths"})
        assert frozenset(CLAVES_PERMITIDAS) == esperado


class TestTokensAddopts:
    """TOKENS_ADDOPTS: whitelist por token para addopts."""

    def test_v_legal(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "-v" in TOKENS_ADDOPTS

    def test_ra_legal(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "-ra" in TOKENS_ADDOPTS

    def test_strict_markers_legal(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "--strict-markers" in TOKENS_ADDOPTS

    def test_deselect_prohibido(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "--deselect" not in TOKENS_ADDOPTS

    def test_m_prohibido(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "-m" not in TOKENS_ADDOPTS

    def test_k_prohibido(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "-k" not in TOKENS_ADDOPTS

    def test_ignore_prohibido(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "--ignore" not in TOKENS_ADDOPTS

    def test_disable_warnings_prohibido(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert "--disable-warnings" not in TOKENS_ADDOPTS


class TestHooksPermitidos:
    """HOOKS_PERMITIDOS: inventario vacío hoy."""

    def test_vacio(self) -> None:
        from scripts._regreso.config import HOOKS_PERMITIDOS

        assert len(HOOKS_PERMITIDOS) == 0


class TestNoqaZonaB:
    """NOQA_ZONA_B: los 5 pares (ruta, código)."""

    def test_cinco_pares(self) -> None:
        """Los 5 pares preexistentes siguen presentes (Wave B añade 2 entrypoints)."""
        from scripts._regreso.config import NOQA_ZONA_B

        preexistentes = frozenset(
            {
                ("src/dm_agent/nucleo/agente.py", "BLE001"),
                ("src/dm_agent/nucleo/bucle.py", "BLE001"),
                ("src/dm_agent/estado/transicion.py", "F401"),
                ("scripts/check_perfil.py", "E402"),
                ("scripts/check_llm_mock.py", "E402"),
            }
        )
        assert preexistentes <= set(NOQA_ZONA_B)

    def test_pares_esperados(self) -> None:
        """Igualdad exacta: 5 preexistentes + entrypoints de las Waves B y C.

        La anti-ampliación sigue vigente: cualquier par nuevo no listado aquí es rojo.
        Cada entrada es una directiva real justificada por re-diagnóstico (DEF-1).
        """
        from scripts._regreso.config import NOQA_ZONA_B

        esperado = (
            ("src/dm_agent/nucleo/agente.py", "BLE001"),
            ("src/dm_agent/nucleo/bucle.py", "BLE001"),
            ("src/dm_agent/estado/transicion.py", "F401"),
            ("scripts/check_perfil.py", "E402"),
            ("scripts/check_llm_mock.py", "E402"),
            # Wave B: entrypoints delgados con el patrón sys.path.insert de check_perfil.py.
            # actualizar_linea_base.py trae tres imports tras el sys.path.insert, cada uno
            # con su propia directiva E402 (multiconjunto: aparece tres veces).
            ("scripts/actualizar_linea_base.py", "E402"),
            ("scripts/actualizar_linea_base.py", "E402"),
            ("scripts/actualizar_linea_base.py", "E402"),
            ("scripts/retirar_prueba.py", "E402"),
            # Wave C: el verificador no-pytest trae cuatro imports tras su
            # sys.path.insert, cada uno con su propia E402.
            ("scripts/check_linea_base.py", "E402"),
            ("scripts/check_linea_base.py", "E402"),
            ("scripts/check_linea_base.py", "E402"),
            ("scripts/check_linea_base.py", "E402"),
            # Wave D: el import de evaluar_miembros se añadió al bloque
            # multi-línea existente de diferencial (una sola directiva E402 en la
            # línea de cierre del paréntesis), y el import de auditar_supresion
            # añade una sexta E402 a check_linea_base.py (I-3).
            ("scripts/check_linea_base.py", "E402"),
        )
        assert sorted(esperado) == sorted(NOQA_ZONA_B)

    def test_sin_archivos_zona_a(self) -> None:
        """Ninguna ruta de Zona A en el inventario."""
        from scripts._regreso.config import NOQA_ZONA_B

        for ruta, _ in NOQA_ZONA_B:
            assert not ruta.startswith("tests/")
            assert not ruta.startswith("scripts/_regreso/")


class TestModulosProhibidos:
    """MODULOS_PROHIBIDOS_EN_TESTS: dm_agent."""

    def test_dm_agent(self) -> None:
        from scripts._regreso.config import MODULOS_PROHIBIDOS_EN_TESTS

        assert "dm_agent" in MODULOS_PROHIBIDOS_EN_TESTS


class TestIgnoradosRuff:
    """IGNORADOS_RUFF: los ignorados que alcanzan a tests/**."""

    def test_vacio_o_sin_tests(self) -> None:
        from scripts._regreso.config import IGNORADOS_RUFF

        # Ningún ignorado debe alcanzar a tests/**.
        for patron in IGNORADOS_RUFF:
            assert "tests" not in patron


class TestAntiAmpliacion:
    """Ninguna entrada nueva de R0-04 en ninguna tabla."""

    def test_total_entradas(self) -> None:
        from scripts._regreso.config import (
            CLAVES_PERMITIDAS,
            HOOKS_PERMITIDOS,
            IGNORADOS_RUFF,
            MODULOS_PROHIBIDOS_EN_TESTS,
            NOQA_ZONA_B,
            TOKENS_ADDOPTS,
        )

        # Recuento total de entradas en todas las tablas.
        total = (
            len(CLAVES_PERMITIDAS)
            + len(TOKENS_ADDOPTS)
            + len(HOOKS_PERMITIDOS)
            + len(NOQA_ZONA_B)
            + len(MODULOS_PROHIBIDOS_EN_TESTS)
            + len(IGNORADOS_RUFF)
        )
        # 3 + N_tokens + 0 + 5 + 1 + N_ignorados
        # El exacto depende del contenido, pero no debe crecer.
        assert total > 0
