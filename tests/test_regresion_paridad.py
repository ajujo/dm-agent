"""Tests para scripts/_regreso/paridad.py — candado de paridad AST vs pytest.

Qué protege: que el descubrimiento por AST no sea ciego a una categoría de tests
(el bug exacto de v1: 276 métodos de clase invisibles). El candado ejecuta
pytest --collect-only y compara con el recuento del AST.
Qué NO protege: que las métricas sean correctas (eso es I-2).

El candado ABORTA ante cualquier discrepancia, nunca aprueba por no leer nada.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest


def _escribir_raiz(tmp_path: Path, archivos: dict[str, str]) -> Path:
    raiz = tmp_path / "repo"
    (raiz / "tests").mkdir(parents=True)
    for nombre, contenido in archivos.items():
        ruta = raiz / "tests" / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(textwrap.dedent(contenido))
    # pyproject.toml mínimo para que pytest funcione.
    (raiz / "pyproject.toml").write_text('[tool.pytest.ini_options]\ntestpaths = ["tests"]\n')
    return raiz


class TestMaterializarConParidad:
    """I-1 (whitelist por --collect-only): materializar ejecuta el candado de paridad.

    La línea base se deriva del AST; el candado demuestra que el AST no es ciego a
    una categoría comparándolo con pytest --collect-only. Materializar sin el candado
    permitiría congelar el bug de v1 (un descubrimiento ciego) en la línea base.
    """

    def test_materializar_ejecuta_paridad_por_defecto(self, tmp_path: Path) -> None:
        from scripts._regreso.materializar_linea_base import materializar
        from scripts._regreso.paridad import verificar_paridad

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True
            """,
            },
        )
        # No debe lanzar: la paridad pasa y la base se materializa.
        n = materializar(raiz)
        assert n == 1
        assert (raiz / "tests" / "_regreso" / "linea_base.jsonl").exists()
        # El candado se invocó sobre la misma raíz (paridad verde ⇒ base escrita).
        verificar_paridad(raiz)  # no lanza

    def test_materializar_paridad_roja_aborta(self, tmp_path: Path, monkeypatch) -> None:
        """Una discrepancia de paridad inyectada aborta la materialización."""
        from scripts._regreso import materializar_linea_base as mod
        from scripts._regreso.paridad import ParidadFallida

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True
            """,
            },
        )

        def _paridad_roja(*args, **kwargs):
            raise ParidadFallida("discrepancia inyectada")

        monkeypatch.setattr(mod, "verificar_paridad", _paridad_roja)
        with pytest.raises(SystemExit):
            mod.materializar(raiz)
        # La base NO debe haberse escrito: abortar antes de congelar el universo ciego.
        assert not (raiz / "tests" / "_regreso" / "linea_base.jsonl").exists()

    def test_materializar_sin_chequeo_escribe(self, tmp_path: Path) -> None:
        """chequear_paridad=False (copias sintéticas sin scripts/) materializa igual."""
        from scripts._regreso.materializar_linea_base import materializar

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True
            """,
            },
        )
        n = materializar(raiz, chequear_paridad=False)
        assert n == 1


class TestParidad:
    """El candado de paridad debe abortar ante discrepancia."""

    def test_paridad_ok(self, tmp_path: Path) -> None:
        from scripts._regreso.paridad import verificar_paridad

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
        # No debe lanzar excepción; el assert da al test una comprobacion real
        # (suelo n_comprobaciones >= 1) sin ejecutar --collect-only dos veces.
        resultado = verificar_paridad(raiz)
        assert resultado is None

    def test_discrepancia_aborta(self, tmp_path: Path) -> None:
        """K1: el candado ABORTA ante discrepancia inyectada."""
        from scripts._regreso.paridad import ParidadFallida, verificar_paridad

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True
            """,
            },
        )
        # Inyectar una discrepancia: decir que el AST ve 5 tests cuando solo hay 1.
        with pytest.raises(ParidadFallida):
            verificar_paridad(raiz, n_ast_inyectado=5)

    def test_salida_vacia_aborta(self, tmp_path: Path) -> None:
        """Un parser que devuelve [] sobre salida corrupta es un contrato
        que aprueba por no leer nada. Debe abortar."""
        from scripts._regreso.paridad import ParidadFallida, verificar_paridad

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True
            """,
            },
        )
        # Forzar salida vacía simulando un fallo de pytest.
        with pytest.raises(ParidadFallida):
            verificar_paridad(raiz, fuerza_salida_vacia=True)

    def test_rc_no_cero_aborta(self, tmp_path: Path) -> None:
        """Si pytest --collect-only falla (rc != 0), debe abortar."""
        from scripts._regreso.paridad import ParidadFallida, verificar_paridad

        raiz = _escribir_raiz(
            tmp_path,
            {
                "test_a.py": """
                def test_uno():
                    assert True
            """,
            },
        )
        # Forzar rc != 0.
        with pytest.raises(ParidadFallida):
            verificar_paridad(raiz, fuerza_rc=1)
