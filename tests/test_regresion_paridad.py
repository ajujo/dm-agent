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
        # No debe lanzar excepción.
        verificar_paridad(raiz)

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
