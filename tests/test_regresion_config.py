"""Tests para scripts/_regreso/config.py — tabla autoritativa de configuración.

Qué protege: que las tablas de configuración (CLAVES_PERMITIDAS, TOKENS_ADDOPTS,
HOOKS_PERMITIDOS, NOQA_ZONA_B, MODULOS_PROHIBIDOS_EN_TESTS, IGNORADOS_RUFF)
no se amplíen con entradas nuevas de R0-04.
Qué NO protege: que la configuración sea correcta (eso es I-4/I-5).

Test anti-ampliación: ninguna entrada nueva de R0-04 en ninguna tabla.
"""

from __future__ import annotations

from pathlib import Path


class TestClavesPermitidas:
    """CLAVES_PERMITIDAS: las claves de [tool.pytest.ini_options]."""

    def test_claves_actuales(self) -> None:
        from scripts._regreso.config import CLAVES_PERMITIDAS

        # Las cuatro claves actuales del pyproject.toml.
        assert "addopts" in CLAVES_PERMITIDAS
        assert "filterwarnings" in CLAVES_PERMITIDAS
        assert "testpaths" in CLAVES_PERMITIDAS
        assert "pythonpath" in CLAVES_PERMITIDAS

    def test_xfail_strict_ausente(self) -> None:
        """xfail_strict NO está en la tabla hoy (ausencia intencional)."""
        from scripts._regreso.config import CLAVES_PERMITIDAS

        assert "xfail_strict" not in CLAVES_PERMITIDAS

    def test_no_claves_nuevas(self) -> None:
        """Anti-ampliación: no hay claves nuevas de R0-04."""
        from scripts._regreso.config import CLAVES_PERMITIDAS

        # El conjunto exacto esperado.
        esperado = frozenset({"addopts", "filterwarnings", "pythonpath", "testpaths"})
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
            # Wave E: config pasa a bloque multilínea con E402 en la apertura y se
            # cablean silencio/sombra/config (imports zona_a_vacia, violaciones):
            # total siete directivas E402 en check_linea_base.py.
            ("scripts/check_linea_base.py", "E402"),
            ("scripts/check_linea_base.py", "E402"),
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


class TestWalkProyectoCompleto:
    """Los walk de proyecto-completo (Zona B, conftest rival) no pisan worktrees
    ni entornos anidados. Sin esto, un .worktrees/<rama>/ coexistente hacia ver
    copias de los propios scripts y reportarlas como violaciones.
    """

    def test_dirs_excluidos_congelados(self) -> None:
        """DIRS_EXCLUIDOS_WALK es tabla congelada (no > 0)."""
        from scripts._regreso.config import DIRS_EXCLUIDOS_WALK

        assert frozenset(DIRS_EXCLUIDOS_WALK) == {
            ".git",
            ".venv",
            "venv",
            ".worktrees",
            ".scratch",
            "__pycache__",
            ".mypy_cache",
            ".ruff_cache",
            ".pytest_cache",
            "node_modules",
        }

    def test_ruta_excluida_por_componente(self) -> None:
        """ruta_excluida coincide por componente, en cualquier nivel."""
        from scripts._regreso.config import ruta_excluida

        assert ruta_excluida(".worktrees/r0-04/scripts/x.py")
        assert ruta_excluida("sub/.venv/lib/x.py")
        assert not ruta_excluida("scripts/_regreso/noqa.py")
        assert not ruta_excluida("tests/test_x.py")

    def test_auditoria_zona_b_ignora_worktree_anidado(self, tmp_path: Path) -> None:
        """Un # noqa dentro de .worktrees/ NO cuenta como violacion de Zona B."""
        from scripts._regreso.noqa import extraer_directivas

        real = tmp_path / "scripts" / "a.py"
        real.parent.mkdir(parents=True)
        real.write_text("x = 1  # noqa: E501\n", encoding="utf-8")
        anidado = tmp_path / ".worktrees" / "rama" / "scripts" / "b.py"
        anidado.parent.mkdir(parents=True)
        anidado.write_text("y = 2  # noqa: E501\n", encoding="utf-8")
        rutas = {d.ruta_rel for d in extraer_directivas(tmp_path)}
        assert any(r.endswith("a.py") for r in rutas)
        assert not any(".worktrees" in r for r in rutas)


class TestAntiAmpliacion:
    """Anti-ampliación real: cada tabla iguala a su inventario exacto.

    Se sustituye el antiguo ``assert total > 0`` (siempre cierto: anadir entradas
    lo mantenía cierto) por igualdades por tabla. El anti-patrón ``≥`` es justo el
    que I-8 documenta; aquí se mata con ``==``.
    """

    def test_claves_exactas(self) -> None:
        from scripts._regreso.config import CLAVES_PERMITIDAS

        assert frozenset(CLAVES_PERMITIDAS) == {
            "addopts",
            "filterwarnings",
            "pythonpath",
            "testpaths",
        }

    def test_claves_obligatorias_exactas(self) -> None:
        """CLAVES_OBLIGATORIAS es tabla congelada = las cuatro claves actuales."""
        from scripts._regreso.config import CLAVES_OBLIGATORIAS

        assert frozenset(CLAVES_OBLIGATORIAS) == {
            "addopts",
            "filterwarnings",
            "pythonpath",
            "testpaths",
        }

    def test_testpaths_obligatorio_congelado(self) -> None:
        """TESTPATHS_OBLIGATORIO es constante congelada = 'tests'."""
        from scripts._regreso.config import TESTPATHS_OBLIGATORIO

        assert TESTPATHS_OBLIGATORIO == "tests"

    def test_variables_exclusion_conftest_congeladas(self) -> None:
        """VARIABLES_EXCLUSION_CONFTEST es tabla congelada = las tres actuales."""
        from scripts._regreso.descubrimiento import VARIABLES_EXCLUSION_CONFTEST

        assert frozenset(VARIABLES_EXCLUSION_CONFTEST) == {
            "collect_ignore",
            "collect_ignore_glob",
            "pytest_plugins",
        }

    def test_tokens_addopts_exactos(self) -> None:
        from scripts._regreso.config import TOKENS_ADDOPTS

        assert frozenset(TOKENS_ADDOPTS) == {
            "-ra",
            "--strict-markers",
            "-v",
            "-x",
            "--tb=short",
            "--tb=long",
            "--tb=line",
            "-q",
        }

    def test_hooks_exactos(self) -> None:
        from scripts._regreso.config import HOOKS_PERMITIDOS

        assert frozenset(HOOKS_PERMITIDOS) == frozenset()

    def test_modulos_prohibidos_exactos(self) -> None:
        from scripts._regreso.config import MODULOS_PROHIBIDOS_EN_TESTS

        assert frozenset(MODULOS_PROHIBIDOS_EN_TESTS) == frozenset({"dm_agent"})

    def test_ignorados_ruff_exactos(self) -> None:
        from scripts._regreso.config import IGNORADOS_RUFF

        assert frozenset(IGNORADOS_RUFF) == frozenset()

    def test_tablas_nuevas_wave_e_exactas(self) -> None:
        """Las tablas anadidas en la ola E tambien quedan congeladas."""
        from scripts._regreso.config import (
            FILTERWARNINGS_OBLIGATORIO,
            TOKENS_ADDOPTS_OBLIGATORIOS,
            TOKENS_ADDOPTS_PROHIBIDOS,
        )

        assert frozenset(TOKENS_ADDOPTS_PROHIBIDOS) == frozenset({"--co", "--collect-only"})
        assert frozenset(TOKENS_ADDOPTS_OBLIGATORIOS) == frozenset({"--strict-markers"})
        assert frozenset(FILTERWARNINGS_OBLIGATORIO) == frozenset({"error"})

    def test_marcadores_builtin_exactos(self) -> None:
        """MARCADORES_BUILTIN es tabla congelada: ampliarla es anti-ampliable."""
        from scripts._regreso.config import MARCADORES_BUILTIN

        assert frozenset(MARCADORES_BUILTIN) == {
            "parametrize",
            "usefixtures",
            "tryfirst",
            "trylast",
            "hookwrapper",
        }
