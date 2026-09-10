"""Tests para scripts/_regreso/noqa.py — extractor de directivas # noqa.

Qué protege: que la Zona A (tests/**, scripts/_regreso/**) tenga cero # noqa,
y que la Zona B sea exactamente el inventario congelado de 5 pares (ruta, código).
Qué NO protege: que el código citado en # noqa exista en ruff (límite H.8).

Los blancos del §8: :34 (docstring con "noqa" en prosa) y :590 (comentario
que empieza por `noqa`) NO cuentan como directiva.
"""

from __future__ import annotations

import textwrap
from pathlib import Path


def _escribir_repo(tmp_path: Path, archivos: dict[str, str]) -> Path:
    """Crea una estructura de repo sintética en tmp_path."""
    raiz = tmp_path / "repo"
    raiz.mkdir()
    for nombre, contenido in archivos.items():
        ruta = raiz / nombre
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(textwrap.dedent(contenido))
    return raiz


class TestExtractorNoqa:
    """El extractor debe usar tokenize.COMMENT + gramática anclada."""

    def test_noqa_simple(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import extraer_noqa

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/modulo.py": """
                x = 1  # noqa
            """,
            },
        )
        directivas = extraer_noqa(raiz)
        assert ("src/modulo.py", None) in directivas

    def test_noqa_con_codigo(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import extraer_noqa

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/modulo.py": """
                x = 1  # noqa: E501
            """,
            },
        )
        directivas = extraer_noqa(raiz)
        assert ("src/modulo.py", "E501") in directivas

    def test_noqa_con_varios_codigos(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import extraer_noqa

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/modulo.py": """
                x = 1  # noqa: E501, F401
            """,
            },
        )
        directivas = extraer_noqa(raiz)
        assert ("src/modulo.py", "E501") in directivas
        assert ("src/modulo.py", "F401") in directivas

    def test_docstring_con_noqa_no_cuenta(self, tmp_path: Path) -> None:
        """K15: un docstring que menciona 'noqa' no es una directiva."""
        from scripts._regreso.noqa import extraer_noqa

        raiz = _escribir_repo(
            tmp_path,
            {
                "tests/test_a.py": '''
                """Este módulo usa noqa para silenciar lint.

                El noqa es una directiva de ruff.
                """
                x = 1
            ''',
            },
        )
        directivas = extraer_noqa(raiz)
        assert len(directivas) == 0

    def test_comentario_con_noqa_en_prosa(self, tmp_path: Path) -> None:
        """K15: un comentario que empieza por `noqa` (backtick) no es directiva."""
        from scripts._regreso.noqa import extraer_noqa

        raiz = _escribir_repo(
            tmp_path,
            {
                "tests/test_a.py": """
                # `noqa` es una directiva de ruff
                x = 1
            """,
            },
        )
        directivas = extraer_noqa(raiz)
        assert len(directivas) == 0

    def test_noqa_en_comentario_inicial(self, tmp_path: Path) -> None:
        """# noqa al inicio de línea es una directiva válida."""
        from scripts._regreso.noqa import extraer_noqa

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/modulo.py": """
                # noqa: E402
                import sys
            """,
            },
        )
        directivas = extraer_noqa(raiz)
        assert ("src/modulo.py", "E402") in directivas


class TestZonaA:
    """Zona A (tests/**, scripts/_regreso/**): cero # noqa."""

    def test_zona_a_vacia(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_a_vacia

        raiz = _escribir_repo(
            tmp_path,
            {
                "tests/test_a.py": "x = 1\n",
                "scripts/_regreso/modulo.py": "y = 2\n",
            },
        )
        assert zona_a_vacia(raiz) is True

    def test_zona_a_con_noqa(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_a_vacia

        raiz = _escribir_repo(
            tmp_path,
            {
                "tests/test_a.py": "x = 1  # noqa\n",
            },
        )
        assert zona_a_vacia(raiz) is False

    def test_zona_a_con_noqa_en_scripts(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_a_vacia

        raiz = _escribir_repo(
            tmp_path,
            {
                "scripts/_regreso/modulo.py": "x = 1  # noqa: F401\n",
            },
        )
        assert zona_a_vacia(raiz) is False


class TestZonaB:
    """Zona B: inventario congelado de pares (ruta, código)."""

    def test_zona_b_igualdad(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_b_coincide

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/nucleo/agente.py": "x = 1  # noqa: BLE001\n",
                "src/nucleo/bucle.py": "y = 2  # noqa: BLE001\n",
            },
        )
        inventario = frozenset(
            {
                ("src/nucleo/agente.py", "BLE001"),
                ("src/nucleo/bucle.py", "BLE001"),
            }
        )
        assert zona_b_coincide(raiz, inventario) is True

    def test_zona_b_directiva_nueva(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_b_coincide

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/nucleo/agente.py": "x = 1  # noqa: BLE001\n",
                "src/otro.py": "y = 2  # noqa: F401\n",
            },
        )
        inventario = frozenset(
            {
                ("src/nucleo/agente.py", "BLE001"),
            }
        )
        assert zona_b_coincide(raiz, inventario) is False

    def test_zona_b_directiva_faltante(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_b_coincide

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/nucleo/agente.py": "x = 1\n",
            },
        )
        inventario = frozenset(
            {
                ("src/nucleo/agente.py", "BLE001"),
            }
        )
        assert zona_b_coincide(raiz, inventario) is False

    def test_zona_b_no_incluye_zona_a(self, tmp_path: Path) -> None:
        """El inventario de Zona B no puede contener archivos de Zona A."""
        from scripts._regreso.noqa import zona_b_coincide

        raiz = _escribir_repo(
            tmp_path,
            {
                "tests/test_a.py": "x = 1\n",
            },
        )
        inventario = frozenset(
            {
                ("tests/test_a.py", "E501"),
            }
        )
        # tests/ es Zona A → no puede estar en el inventario de Zona B
        assert zona_b_coincide(raiz, inventario) is False
