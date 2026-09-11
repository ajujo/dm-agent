"""Tests in-process del verificador no-pytest (R0-04, K5).

Qué protege: las condiciones de ``validar_linea_base`` (base íntegra, diferencial,
ficheros de guarda por cierre de imports, supresión I-3, silencio de # noqa en
Zona A/B, sombra de módulos, cableado del Makefile). Se prueba **in-process**
importando la función (patrón ``tests/test_check_perfil.py``). Salvo el
re-diagnóstico de # noqa (DEF-1), que invoca Ruff, no hay subprocess.

Derivación (lección R0-03): la condición 5 deriva el universo de ficheros de
guarda por cierre de imports por AST, no por glob ni lista hardcodeada. Se
demuestra que crecer el conjunto (añadir un módulo de guarda de relleno) NO
rompe, y que borrar uno SÍ lo hace.

Qué NO protege: la eliminación total del propio verificador (límite H.3/R-7).
"""

from __future__ import annotations

import json
import shutil
import textwrap
from pathlib import Path

# ---------------------------------------------------------------------------
# Helpers para construir raíces sintéticas en tmp_path
# ---------------------------------------------------------------------------


def _raiz_proyecto() -> Path:
    return Path(__file__).resolve().parent.parent


def _entrada_base(id_: str, **override) -> dict:
    base = {
        "id": id_,
        "n_comprobaciones": 1,
        "n_aserciones": 1,
        "n_raises": 0,
        "n_llamadas_helper": 0,
        "n_parametros": 0,
    }
    base.update(override)
    return base


def _escribir_base(raiz: Path, entradas: list[dict]) -> None:
    dir_datos = raiz / "tests" / "_regreso"
    dir_datos.mkdir(parents=True, exist_ok=True)
    (dir_datos / "__init__.py").write_text("", encoding="utf-8")
    (dir_datos / "linea_base.jsonl").write_text(
        "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entradas),
        encoding="utf-8",
    )
    (dir_datos / "retiradas.jsonl").write_text("", encoding="utf-8")


def _escribir_test(raiz: Path, nombre_mod: str, cuerpo: str) -> None:
    dir_tests = raiz / "tests"
    dir_tests.mkdir(parents=True, exist_ok=True)
    (dir_tests / f"{nombre_mod}.py").write_text(textwrap.dedent(cuerpo), encoding="utf-8")


def _escribir_guardas(raiz: Path) -> None:
    """Copia los ficheros de guarda mínimos necesarios para la condición 5."""
    dir_guardas = raiz / "scripts" / "_regreso"
    dir_guardas.mkdir(parents=True, exist_ok=True)
    origen = _raiz_proyecto() / "scripts" / "_regreso"
    for f in sorted(origen.glob("*.py")):
        shutil.copy2(f, dir_guardas / f.name)
    for nombre in ("check_linea_base.py", "actualizar_linea_base.py", "retirar_prueba.py"):
        shutil.copy2(_raiz_proyecto() / "scripts" / nombre, raiz / "scripts" / nombre)
    # Un test de contrato mínimo que IMPORTA scripts._regreso (lo deriva la
    # condición 5 por AST, no por nombre de fichero).
    (raiz / "tests").mkdir(parents=True, exist_ok=True)
    (raiz / "tests" / "test_regresion_minimo.py").write_text(
        "from scripts._regreso import config\n"
        "\n"
        "\n"
        "def test_minimo():\n"
        "    assert config is not None\n",
        encoding="utf-8",
    )


def _escribir_pyproject(raiz: Path) -> Path:
    """Copia el pyproject.toml real para que la raíz sintética sea saludable.

    Sin él, ``_condicion_config`` (``violaciones`` lee ini_options) reventaría.
    Con la copia real, las claves obligatorias (addopts/filterwarnings/testpaths)
    están presentes y el sintetico es verde de config de verdad.
    """
    destino = raiz / "pyproject.toml"
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(_raiz_proyecto() / "pyproject.toml", destino)
    return destino


def _escribir_makefile(raiz: Path, cableado: bool = True) -> None:
    from scripts._regreso.config import TARGET_VERIFICADOR

    deps = "lint test check-config" + (f" {TARGET_VERIFICADOR}" if cableado else "")
    (raiz / "Makefile").write_text(f".PHONY: check\n\ncheck: {deps}\n", encoding="utf-8")


def _raiz_sana(tmp_path: Path) -> Path:
    """Raíz sintética completamente verde: 1 test, base coherente, guarda y Makefile."""
    (tmp_path / "Makefile").parent.mkdir(parents=True, exist_ok=True)
    _escribir_test(
        tmp_path,
        "test_a",
        """\
        def test_uno():
            assert 2 == 1 + 1
        """,
    )
    _escribir_base(tmp_path, [_entrada_base("test_a.py::test_uno")])
    _escribir_guardas(tmp_path)
    _escribir_makefile(tmp_path, cableado=True)
    _escribir_pyproject(tmp_path)
    return tmp_path


# ---------------------------------------------------------------------------
# Árbol sano y árbol real
# ---------------------------------------------------------------------------


class TestVerde:
    def test_arbol_sintetico_sano(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        assert validar_linea_base(_raiz_sana(tmp_path)) == []

    def test_arbol_real_verde(self) -> None:
        """El árbol real del repo debe pasar el verificador (gate cableado)."""
        from scripts.check_linea_base import validar_linea_base

        assert validar_linea_base(_raiz_proyecto()) == []


# ---------------------------------------------------------------------------
# Condición 1 — base ausente o vacía
# ---------------------------------------------------------------------------


class TestCondicion1:
    def test_base_ausente(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "_regreso" / "linea_base.jsonl").unlink()
        errores = validar_linea_base(raiz)
        assert any(e.startswith("cond1") for e in errores), errores

    def test_base_vacia(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "_regreso" / "linea_base.jsonl").write_text("", encoding="utf-8")
        errores = validar_linea_base(raiz)
        assert any("vacía" in e for e in errores), errores


# ---------------------------------------------------------------------------
# Condición 2 — no parsea estrictamente
# ---------------------------------------------------------------------------


class TestCondicion2:
    def test_linea_truncada(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        ruta = raiz / "tests" / "_regreso" / "linea_base.jsonl"
        texto = ruta.read_text(encoding="utf-8")
        ruta.write_text(texto[: len(texto) // 2], encoding="utf-8")  # trunca la única línea
        errores = validar_linea_base(raiz)
        assert any(e.startswith("cond2") for e in errores), errores


# ---------------------------------------------------------------------------
# Condición 3 — id duplicado
# ---------------------------------------------------------------------------


class TestCondicion3:
    def test_id_duplicado(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        ruta = raiz / "tests" / "_regreso" / "linea_base.jsonl"
        linea = ruta.read_text(encoding="utf-8").strip()
        ruta.write_text(linea + "\n" + linea + "\n", encoding="utf-8")
        errores = validar_linea_base(raiz)
        assert any(e.startswith("cond3") for e in errores), errores


# ---------------------------------------------------------------------------
# Condición 4 — dirección I-6 (def borrada sin retirar)
# ---------------------------------------------------------------------------


class TestCondicion4:
    def test_def_borrada_sin_retirar(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_a.py").write_text("", encoding="utf-8")  # borra la def
        errores = validar_linea_base(raiz)
        assert any(e.startswith("cond4") for e in errores), errores

    def test_def_borrada_con_retirar_verde(self, tmp_path: Path) -> None:
        """Borrar la def Y registrarla en retiradas.jsonl ⇒ cond4 verde."""
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_a.py").write_text("", encoding="utf-8")
        (raiz / "tests" / "_regreso" / "retiradas.jsonl").write_text(
            json.dumps({"id": "test_a.py::test_uno", "motivo": "obsoleto"}) + "\n",
            encoding="utf-8",
        )
        assert not any(e.startswith("cond4") for e in validar_linea_base(raiz))


# ---------------------------------------------------------------------------
# Condición 5 — ausente alguno de los ficheros de guarda (universo DERIVADO)
# ---------------------------------------------------------------------------


class TestCondicion5:
    def test_borrar_modulo_de_guarda(self, tmp_path: Path) -> None:
        """Borrar un módulo del paquete derivado ⇒ rojo."""
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        # Borrar el paquete de guarda entero (el glob derivado queda vacío).
        import shutil as _sh

        _sh.rmtree(raiz / "scripts" / "_regreso")
        errores = validar_linea_base(raiz)
        assert any(e.startswith("cond5") and "paquete" in e for e in errores), errores

    def test_borrar_entrypoint(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "scripts" / "retirar_prueba.py").unlink()
        errores = validar_linea_base(raiz)
        assert any("retirar_prueba.py" in e for e in errores), errores

    def test_borrar_tests_de_contrato(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_regresion_minimo.py").unlink()
        errores = validar_linea_base(raiz)
        assert any("contrato importa" in e for e in errores), errores

    def test_crecer_no_rompe(self, tmp_path: Path) -> None:
        """Añadir un módulo de guarda de relleno NO rompe (universo derivado)."""
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "scripts" / "_regreso" / "modulo_relleno.py").write_text(
            "CONSTANTE = 1\n", encoding="utf-8"
        )
        assert validar_linea_base(raiz) == []


# ---------------------------------------------------------------------------
# I-3 — ninguna construcción de supresión en tests/**
# ---------------------------------------------------------------------------


class TestCondicionI3:
    """El verificador debe detectar las cuatro familias de supresión."""

    def test_arbol_real_verde_i3(self) -> None:
        """El árbol real no tiene ninguna construcción de supresión."""
        from scripts.check_linea_base import validar_linea_base

        errores = validar_linea_base(_raiz_proyecto())
        assert not any(e.startswith("I-3") for e in errores), errores

    def test_negro_skip_en_test(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_b.py").write_text(
            textwrap.dedent(
                """
                import pytest

                @pytest.mark.skip(reason="despues")
                def test_uno():
                    assert True
                """
            ),
            encoding="utf-8",
        )
        errores = validar_linea_base(raiz)
        assert any(e.startswith("I-3") and "mark.skip" in e for e in errores), errores

    def test_negro_pytest_skip_llamada(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_b.py").write_text(
            textwrap.dedent(
                """
                import pytest

                def test_uno():
                    if False:
                        pytest.skip("no")
                    assert True
                """
            ),
            encoding="utf-8",
        )
        errores = validar_linea_base(raiz)
        assert any(e.startswith("I-3") and "pytest.skip" in e for e in errores), errores

    def test_negro_subprocess_run(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_b.py").write_text(
            textwrap.dedent(
                """
                import subprocess

                def test_uno():
                    r = subprocess.run(["echo", "x"], capture_output=True)
                    assert r.returncode == 0
                """
            ),
            encoding="utf-8",
        )
        errores = validar_linea_base(raiz)
        assert any(e.startswith("I-3") and "subprocess.run" in e for e in errores), errores

    def test_negro_simplefilter(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_b.py").write_text(
            textwrap.dedent(
                """
                import warnings

                def test_uno():
                    warnings.simplefilter("ignore")
                    assert True
                """
            ),
            encoding="utf-8",
        )
        errores = validar_linea_base(raiz)
        assert any(e.startswith("I-3") and "simplefilter" in e for e in errores), errores


# ---------------------------------------------------------------------------
# Silencio — el código del contrato no puede silenciarse (§8 / I-2)
# ---------------------------------------------------------------------------


class TestCondicionSilencio:
    """Zona A sin # noqa; Zona B dentro del inventario y justificada."""

    def test_arbol_real_sin_zona_a(self) -> None:
        """El árbol real no tiene # noqa en tests/** ni scripts/_regreso/**."""
        from scripts.check_linea_base import validar_linea_base

        errores = validar_linea_base(_raiz_proyecto())
        assert not any("Zona A" in e for e in errores), errores

    def test_blanco_sintetico_sano(self, tmp_path: Path) -> None:
        """Una raíz sin # noqa no dispara la condición (no es siempre-roja)."""
        from scripts.check_linea_base import _condicion_silencio

        assert _condicion_silencio(_raiz_sana(tmp_path)) == []

    def test_negro_zona_a_tests(self, tmp_path: Path) -> None:
        """Un # noqa en tests/** (Zona A) pone rojo el verificador."""
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "test_b.py").write_text(
            "import os  # noqa: F401\n\n\ndef test_dos():\n    assert True\n", encoding="utf-8"
        )
        errores = validar_linea_base(raiz)
        assert any("Zona A" in e and "test_b.py" in e for e in errores), errores

    def test_negro_zona_a_regreso(self, tmp_path: Path) -> None:
        """Un # noqa en scripts/_regreso/** (Zona A) también es rojo."""
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        f = raiz / "scripts" / "_regreso" / "noqa.py"
        f.write_text(f.read_text(encoding="utf-8") + "\nimport sys  # noqa: F401\n", "utf-8")
        errores = validar_linea_base(raiz)
        assert any("Zona A" in e and "scripts/_regreso/noqa.py" in e for e in errores), errores

    def test_negro_zona_b_fuera_inventario(self, tmp_path: Path) -> None:
        """Una directiva nueva en Zona B fuera del inventario es rojo (§8)."""
        from scripts.check_linea_base import _condicion_silencio

        raiz = _raiz_sana(tmp_path)
        scripts = raiz / "scripts"
        # Nuevo fichero en scripts/ (Zona B) con un # noqa que nadie congeló.
        (scripts / "nuevo_script.py").write_text(
            "import os  # noqa: F401\n\nX = 1\n", encoding="utf-8"
        )
        errores = _condicion_silencio(raiz)
        assert any("nuevo_script.py" in e and "inventario" in e for e in errores), errores


# ---------------------------------------------------------------------------
# Sombra — ningún tests/**/*.py tapa un paquete real (§7 / I-4)
# ---------------------------------------------------------------------------


class TestCondicionSombra:
    def test_blanco_sintetico(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import _condicion_sombra

        assert _condicion_sombra(_raiz_sana(tmp_path)) == []

    def test_negro_shadow_dm_agent(self, tmp_path: Path) -> None:
        """tests/dm_agent.py taparía el paquete: rojo."""
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "dm_agent.py").write_text(
            "def test_shadow():\n    assert True\n", encoding="utf-8"
        )
        errores = validar_linea_base(raiz)
        assert any("sombra" in e and "dm_agent" in e for e in errores), errores

    def test_negro_aun_con_test_registrado(self, tmp_path: Path) -> None:
        """El shadow se detecta por tabla, no solo si además hay base inconsistente."""
        from scripts.check_linea_base import _condicion_sombra

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "sub" / "dm_agent.py").parent.mkdir(parents=True, exist_ok=True)
        (raiz / "tests" / "sub" / "dm_agent.py").write_text("VALUE = 1\n", encoding="utf-8")
        assert any("dm_agent" in e for e in _condicion_sombra(raiz))


# ---------------------------------------------------------------------------
# I-4 en el verificador: config no se reduce (fuera de pytest => no auto-exenta)
# ---------------------------------------------------------------------------


def _mutar_addopts_sintetico(raiz: Path, nuevo: str) -> None:
    pp = raiz / "pyproject.toml"
    texto = pp.read_text(encoding="utf-8")
    texto = texto.replace('addopts = "-ra --strict-markers"', f'addopts = "{nuevo}"', 1)
    pp.write_text(texto, encoding="utf-8")


class TestCondicionConfig:
    """El verificador detecta reducciones de config sin depender de pytest.

    El valor de esta condición es que corre **fuera** de pytest: un token que
    desactiva la ejecución (`--co`) o la pérdida de `--strict-markers` se ve
    aunque pytest no ejecute ningún test.
    """

    def test_arbol_real_verde(self) -> None:
        from scripts.check_linea_base import validar_linea_base

        errores = validar_linea_base(_raiz_proyecto())
        assert not any(e.startswith("config ") for e in errores), errores

    def test_blanco_sintetico_sano(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import _condicion_config

        assert _condicion_config(_raiz_sana(tmp_path)) == []

    def test_negro_collect_only(self, tmp_path: Path) -> None:
        """``--co`` en addopts ⇒ rojo del verificador (auto-exención cerrada)."""
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        _mutar_addopts_sintetico(raiz, "-ra --strict-markers --co")
        assert any("--co" in e for e in _condicion_config(raiz))

    def test_negro_pierde_strict_markers(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        _mutar_addopts_sintetico(raiz, "-ra")
        assert any("--strict-markers" in e for e in _condicion_config(raiz))

    def test_negro_clave_ausente(self, tmp_path: Path) -> None:
        """Quitar `testpaths` del ini ⇒ rojo (clave obligatoria perdida)."""
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        pp = raiz / "pyproject.toml"
        texto = pp.read_text(encoding="utf-8").replace(
            'testpaths = ["tests"]', "# testpaths eliminada", 1
        )
        pp.write_text(texto, encoding="utf-8")
        assert any("testpaths" in e for e in _condicion_config(raiz))

    def test_negro_exclusion_conftest(self, tmp_path: Path) -> None:
        """``collect_ignore`` en un conftest ⇒ rojo del verificador (H.11).

        Excluir archivos de la colecta por variable de módulo es la misma
        auto-exención que ``--co``/``testpaths``.
        """
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "conftest.py").write_text(
            "import pytest\n\ncollect_ignore = ['test_regresion_x.py']\n",
            encoding="utf-8",
        )
        assert any("exclusion" in e for e in _condicion_config(raiz))

    def test_negro_testpaths_narrowing(self, tmp_path: Path) -> None:
        """``testpaths`` reducido a un subdir ⇒ rojo del verificador.

        Auto-exención de la misma clase que ``--co``: excluir los tests del
        contrato de la pasada deja las guardas pytest-side sin ejecutarse.
        """
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        pp = raiz / "pyproject.toml"
        texto = pp.read_text(encoding="utf-8").replace(
            'testpaths = ["tests"]', 'testpaths = ["tests/unit"]', 1
        )
        pp.write_text(texto, encoding="utf-8")
        assert any("testpaths" in e for e in _condicion_config(raiz))

    def test_blanco_testpaths_superconjunto(self, tmp_path: Path) -> None:
        """``testpaths = ["tests", "src"]`` cubre tests ⇒ verde (no es blacklist)."""
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        pp = raiz / "pyproject.toml"
        texto = pp.read_text(encoding="utf-8").replace(
            'testpaths = ["tests"]', 'testpaths = ["tests", "src"]', 1
        )
        pp.write_text(texto, encoding="utf-8")
        assert not any("testpaths" in e for e in _condicion_config(raiz))

    def test_negro_hook_filtro_selectivo(self, tmp_path: Path) -> None:
        """Un hook que filtra `items` (no los borra todos) ⇒ rojo del verificador.

        Cierra la auto-exención N2: el hook no vacía la lista, así pytest no da
        rc=5 y seguiría verde; pero descarta tests en silencio. La guarda de hooks
        corre fuera de pytest y lo pille por AST.
        """
        from scripts.check_linea_base import _condicion_config

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "conftest.py").write_text(
            "def pytest_collection_modifyitems(items):\n"
            "    items[:] = [i for i in items if 'test_a' not in i.nodeid]\n",
            encoding="utf-8",
        )
        errores = _condicion_config(raiz)
        assert any("pytest_collection_modifyitems" in e for e in errores), errores


# ---------------------------------------------------------------------------
# I-5 — cableado en `check:` del Makefile (lectura como texto, sin make)
# ---------------------------------------------------------------------------


class TestCableadoMakefile:
    def test_token_ausente_rojo(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        _escribir_makefile(raiz, cableado=False)
        errores = validar_linea_base(raiz)
        assert any("no está cableado" in e for e in errores), errores

    def test_token_presente_verde(self, tmp_path: Path) -> None:
        from scripts.check_linea_base import validar_linea_base

        raiz = _raiz_sana(tmp_path)
        _escribir_makefile(raiz, cableado=True)
        assert not any("makefile" in e for e in validar_linea_base(raiz))


# ---------------------------------------------------------------------------
# CLI (in-process vía main(), sin lanzar el script como subprocess)
# ---------------------------------------------------------------------------


class TestCli:
    def test_main_ok(self, tmp_path: Path, capsys) -> None:
        from scripts.check_linea_base import main

        assert main(["--raiz", str(_raiz_sana(tmp_path))]) == 0

    def test_main_errores(self, tmp_path: Path, capsys) -> None:
        from scripts.check_linea_base import main

        raiz = _raiz_sana(tmp_path)
        (raiz / "tests" / "_regreso" / "linea_base.jsonl").unlink()
        assert main(["--raiz", str(raiz)]) == 1

    def test_main_raiz_invalida(self, tmp_path: Path, capsys) -> None:
        from scripts.check_linea_base import main

        (tmp_path / "no_repo").mkdir()
        assert main(["--raiz", str(tmp_path / "no_repo")]) == 2
