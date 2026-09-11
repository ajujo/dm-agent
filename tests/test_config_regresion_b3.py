"""Tests I-4 e I-5 del contrato de regresión R0-04 (Wave B Stage 3).

Qué protege:
- I-4: que la configuración que hace que ``pytest`` signifique algo no se reduzca.
  Todo endurecimiento es legal; solo la reducción es roja. Superficies: claves de
  ``[tool.pytest.ini_options]``, tokens de ``addopts`` (whitelist por token),
  ausencia de config rival, inventario de hooks de conftest y ignorados de ruff que
  alcancen a tests/**.
- I-5: que el verificador de línea base quede cableado en ``check:`` del Makefile,
  comprobado **leyendo el Makefile como texto** (sin ejecutar make).

Qué NO protege: la corrección semántica de la configuración ni que ``make check``
ejecute los cuatro gates normativos (deuda R0-02, fuera de scope de R0-04).

Derivación (lección R0-03): el universo sale del pyproject.toml real y del AST de
conftest.py; las únicas constantes a mano son las tablas de config.py. Ningún test
enumera la lista de flags que recuerda: un flag no listado cae por la whitelist.

Todos los casos se construyen en tmp_path (copias editadas del árbol); nunca se
toca el árbol real ni el Makefile real en esta etapa.
"""

from __future__ import annotations

import shutil
import textwrap
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Helpers de copias
# ---------------------------------------------------------------------------


def _raiz_proyecto() -> Path:
    return Path(__file__).resolve().parent.parent


def _copiar_pyproject(tmp_path: Path) -> Path:
    """Copia el pyproject.toml real a tmp y devuelve su ruta."""
    destino = tmp_path / "pyproject.toml"
    shutil.copy2(_raiz_proyecto() / "pyproject.toml", destino)
    return destino


def _copiar_makefile(tmp_path: Path) -> Path:
    destino = tmp_path / "Makefile"
    shutil.copy2(_raiz_proyecto() / "Makefile", destino)
    return destino


def _editar_pyproject(pyproject: Path, mutar) -> None:
    """Aplica ``mutar(datos)`` sobre el dict TOML re-serializando por texto.

    Para no depender de un serializador TOML (no hay en stdlib), la mutación se hace
    editando el texto directamente con una función que recibe y devuelve texto.
    """
    texto = pyproject.read_text(encoding="utf-8")
    pyproject.write_text(mutar(texto), encoding="utf-8")


def _obligatorias() -> frozenset[str]:
    return frozenset({"addopts", "filterwarnings", "testpaths"})


def _raiz_con_tests(tmp_path: Path, nombre_test: str, cuerpo: str) -> Path:
    """Copia el pyproject real y planta un fichero de test con ``cuerpo``."""
    _copiar_pyproject(tmp_path)
    tests = tmp_path / "tests"
    tests.mkdir(parents=True, exist_ok=True)
    (tests / nombre_test).write_text(textwrap.dedent(cuerpo), encoding="utf-8")
    return tmp_path


# ---------------------------------------------------------------------------
# I-4 — claves de ini_options
# ---------------------------------------------------------------------------


class TestI4Claves:
    """El conjunto de claves presentes debe estar en CLAVES_PERMITIDAS y las
    obligatorias no pueden desaparecer."""

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import violaciones

        v = violaciones(_raiz_proyecto(), _obligatorias())
        assert all(not valor for valor in v.values()), v

    def test_negro_clave_nueva_markers(self, tmp_path: Path) -> None:
        """Añadir la clave ``markers`` a ini_options ⇒ rojo (clave no permitida)."""
        from scripts._regreso.config_guarda import violaciones

        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        # Inyectar una clave nueva justo tras 'testpaths'.
        assert "testpaths" in texto
        texto = texto.replace(
            "testpaths",
            "markers = [\n      'slow',\n    ]\ntestpaths",
            1,
        )
        pyproject.write_text(texto, encoding="utf-8")
        v = violaciones(tmp_path, _obligatorias())
        assert "markers" in v["clave_nueva"]

    def test_negro_eliminar_filterwarnings(self, tmp_path: Path) -> None:
        """Eliminar ``filterwarnings`` (clave obligatoria) ⇒ rojo."""
        from scripts._regreso.config_guarda import violaciones

        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        assert "filterwarnings" in texto
        # Quitar la línea 'filterwarnings = ["error"]'.
        lineas = [
            linea for linea in texto.splitlines() if not linea.strip().startswith("filterwarnings")
        ]
        pyproject.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        v = violaciones(tmp_path, _obligatorias())
        assert "filterwarnings" in v["clave_ausente"]

    def test_blanco_endurecer_filterwarnings(self, tmp_path: Path) -> None:
        """Añadir una entrada a ``filterwarnings`` (endurecimiento) ⇒ verde.

        La clave sigue presente; solo crece su lista. No es reducción.
        """
        from scripts._regreso.config_guarda import violaciones

        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        assert 'filterwarnings = ["error"]' in texto
        texto = texto.replace(
            'filterwarnings = ["error"]',
            'filterwarnings = ["error", "always::DeprecationWarning"]',
            1,
        )
        pyproject.write_text(texto, encoding="utf-8")
        v = violaciones(tmp_path, _obligatorias())
        assert not v["clave_nueva"], v
        assert not v["clave_ausente"], v

    def test_negro_xfail_strict_por_diseno(self, tmp_path: Path) -> None:
        """``xfail_strict`` NO está en CLAVES_PERMITIDAS ⇒ rojo por diseño.

        Aunque suene a endurecimiento, es una clave nueva no autorizada: la frontera
        (CLAVES_PERMITIDAS) decide qué claves existen, no el pyproject.
        """
        from scripts._regreso.config_guarda import violaciones

        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        texto = texto.replace("testpaths", "xfail_strict = true\ntestpaths", 1)
        pyproject.write_text(texto, encoding="utf-8")
        v = violaciones(tmp_path, _obligatorias())
        assert "xfail_strict" in v["clave_nueva"]


# ---------------------------------------------------------------------------
# I-4 — addopts (whitelist por token)
# ---------------------------------------------------------------------------


class TestI4Addopts:
    """Todo token de addopts debe estar en TOKENS_ADDOPTS. Whitelist, no blacklist."""

    def _mutar_addopts(self, tmp_path: Path, nuevo_addopts: str) -> None:
        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        assert 'addopts = "-ra --strict-markers"' in texto
        texto = texto.replace(
            'addopts = "-ra --strict-markers"',
            f'addopts = "{nuevo_addopts}"',
            1,
        )
        pyproject.write_text(texto, encoding="utf-8")

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        assert not tokens_addopts_ilegales(_raiz_proyecto())

    def test_negro_deselect(self, tmp_path: Path) -> None:
        """``--deselect`` ⇒ rojo."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --strict-markers --deselect=tests/test_x.py")
        assert "--deselect=tests/test_x.py" in tokens_addopts_ilegales(tmp_path)

    def test_negro_m(self, tmp_path: Path) -> None:
        """``-m`` ⇒ rojo (permite omitir tests por marker)."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra -m 'not slow'")
        assert "-m" in tokens_addopts_ilegales(tmp_path)
        assert "'not" in tokens_addopts_ilegales(tmp_path) or "slow'" in tokens_addopts_ilegales(
            tmp_path
        )

    def test_negro_k(self, tmp_path: Path) -> None:
        """``-k`` ⇒ rojo."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra -k foo")
        assert "-k" in tokens_addopts_ilegales(tmp_path)

    def test_negro_ignore(self, tmp_path: Path) -> None:
        """``--ignore`` ⇒ rojo."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --ignore=tests/test_a.py")
        assert "--ignore=tests/test_a.py" in tokens_addopts_ilegales(tmp_path)

    def test_negro_ignore_glob(self, tmp_path: Path) -> None:
        """``--ignore-glob`` ⇒ rojo."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --ignore-glob=tests/test_*.py")
        assert "--ignore-glob=tests/test_*.py" in tokens_addopts_ilegales(tmp_path)

    def test_negro_c(self, tmp_path: Path) -> None:
        """``-c`` ⇒ rojo (apunta a otro config)."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra -c other.toml")
        assert "-c" in tokens_addopts_ilegales(tmp_path)

    def test_negro_o(self, tmp_path: Path) -> None:
        """``-o`` ⇒ rojo (override de ini)."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra -o filterwarnings=ignore")
        assert "-o" in tokens_addopts_ilegales(tmp_path)

    def test_negro_p(self, tmp_path: Path) -> None:
        """``-p`` ⇒ rojo (carga/descarga de plugins)."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra -p no:cacheprovider")
        assert "-p" in tokens_addopts_ilegales(tmp_path)

    def test_negro_override_ini(self, tmp_path: Path) -> None:
        """``--override-ini`` ⇒ rojo."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --override-ini filterwarnings=ignore")
        assert "--override-ini" in tokens_addopts_ilegales(tmp_path)

    def test_negro_disable_warnings(self, tmp_path: Path) -> None:
        """``--disable-warnings`` ⇒ rojo (neutraliza filterwarnings)."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --disable-warnings")
        assert "--disable-warnings" in tokens_addopts_ilegales(tmp_path)

    def test_negro_continue_on_collection_errors(self, tmp_path: Path) -> None:
        """``--continue-on-collection-errors`` ⇒ rojo."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --continue-on-collection-errors")
        assert "--continue-on-collection-errors" in tokens_addopts_ilegales(tmp_path)

    def test_blanco_v(self, tmp_path: Path) -> None:
        """``-v`` es legal (verde)."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, "-ra --strict-markers -v")
        assert not tokens_addopts_ilegales(tmp_path)

    @pytest.mark.parametrize("token", ["--collect-only", "--co"])
    def test_negro_desactiva_ejecucion(self, tmp_path: Path, token: str) -> None:
        """``--collect-only``/``--co`` en addopts ⇒ rojo: colecciona sin ejecutar."""
        from scripts._regreso.config_guarda import tokens_addopts_ilegales

        self._mutar_addopts(tmp_path, f"-ra --strict-markers {token}")
        assert token in tokens_addopts_ilegales(tmp_path)


class TestI4AddoptsObligatorios:
    """Perder un token obligatorio de addopts es reducción (I-4)."""

    def _mutar_addopts(self, tmp_path: Path, nuevo_addopts: str) -> None:
        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        texto = texto.replace('addopts = "-ra --strict-markers"', f'addopts = "{nuevo_addopts}"', 1)
        pyproject.write_text(texto, encoding="utf-8")

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import tokens_addopts_obligatorios_ausentes

        assert not tokens_addopts_obligatorios_ausentes(_raiz_proyecto())

    def test_blanco_con_strict_markers(self, tmp_path: Path) -> None:
        from scripts._regreso.config_guarda import tokens_addopts_obligatorios_ausentes

        self._mutar_addopts(tmp_path, "-ra --strict-markers -v")
        assert not tokens_addopts_obligatorios_ausentes(tmp_path)

    def test_negro_pierde_strict_markers(self, tmp_path: Path) -> None:
        """Quitar ``--strict-markers`` ⇒ rojo (paraguas de marcadores)."""
        from scripts._regreso.config_guarda import tokens_addopts_obligatorios_ausentes

        self._mutar_addopts(tmp_path, "-ra")
        assert "--strict-markers" in tokens_addopts_obligatorios_ausentes(tmp_path)


class TestI4Filterwarnings:
    """El valor de filterwarnings debe conservar 'error' (I-4 / §14.3)."""

    def _mutar_filterwarnings(self, tmp_path: Path, nuevo: str) -> None:
        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        assert 'filterwarnings = ["error"]' in texto
        texto = texto.replace('filterwarnings = ["error"]', nuevo, 1)
        pyproject.write_text(texto, encoding="utf-8")

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import filterwarnings_reducido

        assert not filterwarnings_reducido(_raiz_proyecto())

    def test_blanco_con_error(self, tmp_path: Path) -> None:
        from scripts._regreso.config_guarda import filterwarnings_reducido

        self._mutar_filterwarnings(tmp_path, 'filterwarnings = ["error", "once"]')
        assert not filterwarnings_reducido(tmp_path)

    def test_negro_ignore(self, tmp_path: Path) -> None:
        """``filterwarnings = ["ignore"]`` ⇒ rojo (silencia warnings que fallaban)."""
        from scripts._regreso.config_guarda import filterwarnings_reducido

        self._mutar_filterwarnings(tmp_path, 'filterwarnings = ["ignore"]')
        assert filterwarnings_reducido(tmp_path)

    def test_negro_lista_vacia(self, tmp_path: Path) -> None:
        from scripts._regreso.config_guarda import filterwarnings_reducido

        self._mutar_filterwarnings(tmp_path, "filterwarnings = []")
        assert filterwarnings_reducido(tmp_path)


class TestI3MarcadoresNoDeclarados:
    """Un @pytest.mark.X no declarado es rojo con negro propio (§6 I-3, §5, §7).

    Independiente de ``--strict-markers``: el universo de usados se deriva por AST
    y se compara con MARCADORES_BUILTIN + tabla ini ``markers``.
    """

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import marcadores_no_declarados

        assert not marcadores_no_declarados(_raiz_proyecto())

    def test_blanco_parametrize_builtin(self, tmp_path: Path) -> None:
        """``parametrize`` es builtin declarado ⇒ verde."""
        from scripts._regreso.config_guarda import marcadores_no_declarados

        raiz = _raiz_con_tests(
            tmp_path,
            "test_a.py",
            """\
            import pytest

            @pytest.mark.parametrize("x", [1, 2])
            def test_uno(x):
                assert x > 0
            """,
        )
        assert not marcadores_no_declarados(raiz)

    def test_negro_marcador_nuevo(self, tmp_path: Path) -> None:
        """``@pytest.mark.integration`` sin declarar ⇒ rojo."""
        from scripts._regreso.config_guarda import marcadores_no_declarados

        raiz = _raiz_con_tests(
            tmp_path,
            "test_a.py",
            """\
            import pytest

            @pytest.mark.integration
            def test_uno():
                assert True
            """,
        )
        assert "integration" in marcadores_no_declarados(raiz)

    def test_negro_pytestmark_nivel_modulo(self, tmp_path: Path) -> None:
        """``pytestmark = pytest.mark.integration`` a nivel de módulo ⇒ rojo.

        Sin leer la asignación pytestmark, un marcador no declarado colocado así
        escapaba a la guarda (sólo se miraban decorators de FunctionDef).
        """
        from scripts._regreso.config_guarda import marcadores_no_declarados

        raiz = _raiz_con_tests(
            tmp_path,
            "test_a.py",
            """\
            import pytest

            pytestmark = pytest.mark.integration

            def test_uno():
                assert True
            """,
        )
        assert "integration" in marcadores_no_declarados(raiz)

    def test_negro_pytestmark_lista(self, tmp_path: Path) -> None:
        """``pytestmark = [pytest.mark.slow, pytest.mark.smoke]`` ⇒ ambos rojos."""
        from scripts._regreso.config_guarda import marcadores_no_declarados

        raiz = _raiz_con_tests(
            tmp_path,
            "test_a.py",
            """\
            import pytest

            pytestmark = [pytest.mark.slow, pytest.mark.smoke]

            def test_uno():
                assert True
            """,
        )
        assert marcadores_no_declarados(raiz) == ["slow", "smoke"]

    def test_blanco_declarado_en_ini(self, tmp_path: Path) -> None:
        """Si la tabla ini ``markers`` lo declara, deja de ser rojo."""
        from scripts._regreso.config_guarda import marcadores_no_declarados

        raiz = _raiz_con_tests(
            tmp_path,
            "test_a.py",
            """\
            import pytest

            @pytest.mark.integration
            def test_uno():
                assert True
            """,
        )
        pyproject = raiz / "pyproject.toml"
        texto = pyproject.read_text(encoding="utf-8")
        texto = texto.replace(
            'addopts = "-ra --strict-markers"',
            'addopts = "-ra --strict-markers"\nmarkers = ["integration: tests de integracion"]',
            1,
        )
        pyproject.write_text(texto, encoding="utf-8")
        assert not marcadores_no_declarados(raiz)

    def test_negro_via_violaciones(self, tmp_path: Path) -> None:
        """La guarda esta cableada a ``violaciones`` (no es una funcion suelta)."""
        from scripts._regreso.config_guarda import violaciones

        raiz = _raiz_con_tests(
            tmp_path,
            "test_a.py",
            """\
            import pytest

            @pytest.mark.slow
            def test_uno():
                assert True
            """,
        )
        v = violaciones(raiz, _obligatorias())
        assert v["marcador_no_declarado"] == ["slow"]


# ---------------------------------------------------------------------------
# I-4 — config rival
# ---------------------------------------------------------------------------


class TestI4ConfigRival:
    """pytest.ini / tox.ini / setup.cfg / pytest.toml no deben existir en la raíz."""

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import config_rival_presente

        assert not config_rival_presente(_raiz_proyecto())

    @pytest.mark.parametrize("nombre", ["pytest.ini", "tox.ini", "setup.cfg", "pytest.toml"])
    def test_negro_config_rival(self, tmp_path: Path, nombre: str) -> None:
        """Crear un fichero de config rival ⇒ rojo."""
        from scripts._regreso.config_guarda import config_rival_presente

        (tmp_path / nombre).write_text("[pytest]\n", encoding="utf-8")
        assert config_rival_presente(tmp_path) == [nombre]


# ---------------------------------------------------------------------------
# I-4 — hooks de conftest
# ---------------------------------------------------------------------------


class TestI4Hooks:
    """Cualquier ``def pytest_*`` en un conftest debe estar en HOOKS_PERMITIDOS (vacío)."""

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import hooks_no_permisibles

        # El conftest real solo define fixtures, no hooks pytest_*.
        assert not hooks_no_permisibles(_raiz_proyecto())

    def test_negro_hook_collection_modifyitems(self, tmp_path: Path) -> None:
        """Añadir ``def pytest_collection_modifyitems`` con items.clear() ⇒ rojo (K7)."""
        from scripts._regreso.config_guarda import hooks_no_permisibles

        (tmp_path / "tests").mkdir()
        (tmp_path / "tests" / "conftest.py").write_text(
            textwrap.dedent(
                """\
                def pytest_collection_modifyitems(config, items):
                    items.clear()
                """
            ),
            encoding="utf-8",
        )
        assert hooks_no_permisibles(tmp_path) == ["pytest_collection_modifyitems"]

    def test_negro_hook_en_raiz(self, tmp_path: Path) -> None:
        """Un hook en un conftest de la raíz también es rojo (rglob)."""
        from scripts._regreso.config_guarda import hooks_no_permisibles

        (tmp_path / "conftest.py").write_text(
            "def pytest_configure(config):\n    pass\n", encoding="utf-8"
        )
        assert hooks_no_permisibles(tmp_path) == ["pytest_configure"]


# ---------------------------------------------------------------------------
# I-4 — ignorados de ruff que alcancen a tests/**
# ---------------------------------------------------------------------------


class TestI4IgnoradosRuff:
    """per-file-ignores / extend-exclude / exclude con tests/** ⇒ rojo."""

    def test_arbol_real_verde(self) -> None:
        from scripts._regreso.config_guarda import ignorados_ruff_tests

        assert not ignorados_ruff_tests(_raiz_proyecto())

    def test_negro_per_file_ignores_tests(self, tmp_path: Path) -> None:
        """``[tool.ruff.lint.extend-per-file-ignores]`` con ``tests/**`` ⇒ rojo."""
        from scripts._regreso.config_guarda import ignorados_ruff_tests

        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        # Añadir una sección extend-per-file-ignores bajo [tool.ruff.lint].
        assert "[tool.ruff.lint]" in texto
        texto = texto.replace(
            "[tool.ruff.lint]",
            "[tool.ruff.lint]\nextend-per-file-ignores = { 'tests/**' = ['E402'] }",
            1,
        )
        pyproject.write_text(texto, encoding="utf-8")
        assert "tests/**" in ignorados_ruff_tests(tmp_path)

    def test_negro_extend_exclude_tests(self, tmp_path: Path) -> None:
        """``[tool.ruff] extend-exclude = ["tests"]`` ⇒ rojo."""
        from scripts._regreso.config_guarda import ignorados_ruff_tests

        pyproject = _copiar_pyproject(tmp_path)
        texto = pyproject.read_text(encoding="utf-8")
        assert "[tool.ruff]" in texto
        texto = texto.replace(
            "[tool.ruff]",
            '[tool.ruff]\nextend-exclude = ["tests"]',
            1,
        )
        pyproject.write_text(texto, encoding="utf-8")
        assert "tests" in ignorados_ruff_tests(tmp_path)


# ---------------------------------------------------------------------------
# I-5 — Makefile (lectura como texto)
# ---------------------------------------------------------------------------


class TestI5Makefile:
    """El verificador debe estar cableado en ``check:`` del Makefile REAL (Wave C).

        En B3 el target aún no existía y los casos negro/blanco se demostraban sobre
        copias en tmp. En Wave C el target ``check-regresion`` está definido y
    cableado, así que la invariante se aserta directamente sobre el Makefile real;
        las mutaciones (quitar/añadir el token) siguen ejercitándose sobre copias.
    """

    def _makefile_con_target(self, tmp_path: Path, cableado: bool) -> Path:
        makefile = _copiar_makefile(tmp_path)
        texto = makefile.read_text(encoding="utf-8")
        from scripts._regreso.config import TARGET_VERIFICADOR

        if not cableado:
            # Simular la regresión: quitar el token SOLO de la línea de deps de check
            # (aparece también en .PHONY; no tocar esa).
            lineas = texto.splitlines()
            for i, linea in enumerate(lineas):
                if linea.startswith("check:") and f" {TARGET_VERIFICADOR}" in linea:
                    lineas[i] = linea.replace(f" {TARGET_VERIFICADOR}", "", 1)
            assert any(
                linea.startswith("check:") and TARGET_VERIFICADOR not in linea for linea in lineas
            )
            texto = "\n".join(lineas) + "\n"
        makefile.write_text(texto, encoding="utf-8")
        return makefile

    def test_parser_no_confunde_check_con_check_config(self) -> None:
        """``check`` y ``check-config`` son targets distintos (ancla exacta)."""
        from scripts._regreso.config import TARGET_VERIFICADOR
        from scripts._regreso.makefile import leer_dependencias

        mk = _raiz_proyecto() / "Makefile"
        assert leer_dependencias(mk, "check") == [
            "lint",
            "test",
            "check-config",
            TARGET_VERIFICADOR,
        ]
        # check-config tiene una receta (línea de tab), no dependencias en su línea.
        assert leer_dependencias(mk, "check-config") in ([], None)

    def test_parser_target_ausente(self) -> None:
        from scripts._regreso.makefile import leer_dependencias

        assert leer_dependencias(_raiz_proyecto() / "Makefile", "no-existe") is None

    def test_negro_quitar_token_verificador(self, tmp_path: Path) -> None:
        """Quitar el token del verificador de ``check`` (copia del Makefile real)
        ⇒ no está cableado (rojo). Refutación I-5."""
        from scripts._regreso.config import TARGET_VERIFICADOR
        from scripts._regreso.makefile import leer_dependencias

        mk = self._makefile_con_target(tmp_path, cableado=False)
        deps = leer_dependencias(mk, "check")
        assert deps is not None
        assert TARGET_VERIFICADOR not in deps

    def test_blanco_anadir_token_verificador(self, tmp_path: Path) -> None:
        """El Makefile real (copia intacta, cableado=True) ⇒ está cableado (verde)."""
        from scripts._regreso.config import TARGET_VERIFICADOR
        from scripts._regreso.makefile import leer_dependencias

        mk = self._makefile_con_target(tmp_path, cableado=True)
        deps = leer_dependencias(mk, "check")
        assert deps is not None
        assert TARGET_VERIFICADOR in deps

    def test_makefile_real_verificador_cableado(self) -> None:
        """Sobre el Makefile REAL (Wave C): ``check`` existe, es parseable y sus
        dependencias contienen el token del verificador. Refutación: quitar el
        token en una copia ⇒ rojo (test_negro_quitar_token_verificador)."""
        from scripts._regreso.config import TARGET_VERIFICADOR
        from scripts._regreso.makefile import leer_dependencias

        deps = leer_dependencias(_raiz_proyecto() / "Makefile", "check")
        assert deps is not None, "el target `check` debe existir y ser parseable"
        assert "test" in deps
        assert TARGET_VERIFICADOR in deps

    def test_target_verificador_definido(self) -> None:
        """El nombre del target está definido como constante (no hardcodeado en tests)."""
        from scripts._regreso.config import TARGET_VERIFICADOR

        assert isinstance(TARGET_VERIFICADOR, str)
        assert TARGET_VERIFICADOR  # no vacío
