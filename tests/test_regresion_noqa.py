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

    def test_arbol_real_noqa_en_rutas_mutacion_no_cuenta(self) -> None:
        """K15 sobre el ÁRBOL REAL: el extractor no cuenta las menciones de
        'noqa' en el docstring (:34) ni en prosa (:590) de
        ``test_auditoria_rutas_mutacion.py``.

        Los blancos sintéticos reproducen el caso; este lo fija contra el fichero
        real que la spec §8 cita literalmente, para que un cambio que convierta
        una mención en directiva real ponga rojo.
        """
        from pathlib import Path

        from scripts._regreso.noqa import extraer_directivas

        raiz = Path(__file__).resolve().parent.parent
        hits = [
            d for d in extraer_directivas(raiz) if "test_auditoria_rutas_mutacion" in d.ruta_rel
        ]
        assert hits == [], f"menciones de 'noqa' contadas como directivas: {hits}"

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
        inventario = (
            ("src/nucleo/agente.py", "BLE001"),
            ("src/nucleo/bucle.py", "BLE001"),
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
        inventario = (("src/nucleo/agente.py", "BLE001"),)
        assert zona_b_coincide(raiz, inventario) is False

    def test_zona_b_directiva_faltante(self, tmp_path: Path) -> None:
        from scripts._regreso.noqa import zona_b_coincide

        raiz = _escribir_repo(
            tmp_path,
            {
                "src/nucleo/agente.py": "x = 1\n",
            },
        )
        inventario = (("src/nucleo/agente.py", "BLE001"),)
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
        inventario = (("tests/test_a.py", "E501"),)
        # tests/ es Zona A → no puede estar en el inventario de Zona B
        assert zona_b_coincide(raiz, inventario) is False


class TestZonaBJustificada:
    """DEF-1 (opción a): la legalidad de Zona B se deriva de evidencia que Ruff
    produce sobre el árbol actual, no de un inventario congelado de pares.

    El exploit derrotado: mover una directiva intacta a una línea donde la causa
    ya no existe conservaba el par (ruta, código) y dejaba la guarda en verde.
    Ahora la legalidad exige re-diagnóstico de Ruff en la línea de la directiva
    (o, para re-exports F401, que la línea sea un import real por AST).
    """

    def _copiar_repo(self, tmp_path: Path) -> Path:
        """Copia scripts/ y src/ a un repo aislado en tmp_path.

        En scripts/ se copia cada fichero .py (no subdirectorios): el inventario
        de Zona B es una igualdad exacta de pares (ruta, código), y los módulos
        auxiliares bajo scripts/_regreso/ son Zona A (cero # noqa) por diseño.
        """
        import shutil

        raiz = tmp_path / "repo"
        raiz.mkdir()
        origen_scripts = Path(__file__).resolve().parent.parent / "scripts"
        (raiz / "scripts").mkdir()
        for f in sorted(origen_scripts.glob("*.py")):
            shutil.copy2(f, raiz / "scripts" / f.name)
        shutil.copytree(Path(__file__).resolve().parent.parent / "src", raiz / "src")
        return raiz

    def test_blanco_cinco_reales_se_validan(self, tmp_path: Path) -> None:
        """BLANCO: los 5 noqa reales del repo siguen siendo legales (verde)."""
        from scripts._regreso.config import NOQA_ZONA_B
        from scripts._regreso.noqa import zona_b_justificada

        raiz = self._copiar_repo(tmp_path)
        assert zona_b_justificada(raiz, NOQA_ZONA_B) is True

    def test_negro_exploit_mover_e402_a_linea_1(self, tmp_path: Path) -> None:
        """NEGRO: el exploit exacto. Mover el # noqa: E402 de check_perfil.py a la
        línea 1 (por encima del bloque sys.path.insert que lo justifica) hace la
        directiva ilegítima: Ruff deja de diagnosticar E402 en esa línea y la
        guarda se pone roja, aunque el par (ruta, código) siga presente.
        """
        from scripts._regreso.config import NOQA_ZONA_B
        from scripts._regreso.noqa import zona_b_justificada

        raiz = self._copiar_repo(tmp_path)
        p = raiz / "scripts" / "check_perfil.py"
        lineas = p.read_text(encoding="utf-8").splitlines()
        original = [linea for linea in lineas if "noqa: E402" in linea][0]
        resto = [linea for linea in lineas if "noqa: E402" not in linea]
        # Mover la directiva intacta a la línea 1 (antes del sys.path.insert).
        p.write_text(original + "\n" + "\n".join(resto) + "\n")

        assert zona_b_justificada(raiz, NOQA_ZONA_B) is False

    def test_negro_borrar_causa_f401_reexport(self, tmp_path: Path) -> None:
        """NEGRO: borrar el import de re-export F401 (transicion.py:53) elimina la
        causa. La directiva deja de estar justificada y la guarda se pone roja."""
        from scripts._regreso.config import NOQA_ZONA_B
        from scripts._regreso.noqa import zona_b_justificada

        raiz = self._copiar_repo(tmp_path)
        t = raiz / "src" / "dm_agent" / "estado" / "transicion.py"
        lineas = t.read_text(encoding="utf-8").splitlines()
        # La directiva se localiza **por contenido** y no por número de línea. Estaba fijada a
        # la línea 53 (índice 52), un número que solo era cierto en el árbol de R0-04: cualquier
        # import añadido encima la desplaza, y el negro fallaba por el desplazamiento en vez de
        # por lo que comprueba — que al quitar el re-export la directiva pierde su causa. El
        # assert de "línea 53" era además un aserto sobre el tamaño de un fichero, que es justo
        # el tipo de aserción que R0-04-E1 prohíbe fijar.
        indice = next(i for i, linea in enumerate(lineas) if "noqa: F401" in linea)
        assert "Evento" in lineas[indice], "la directiva F401 congelada es la del re-export"
        del lineas[indice]
        t.write_text("\n".join(lineas) + "\n")

        assert zona_b_justificada(raiz, NOQA_ZONA_B) is False

    def test_negro_mover_ble001_a_linea_sin_causa(self, tmp_path: Path) -> None:
        """NEGRO: mover el # noqa: BLE001 de bucle.py a una línea donde Ruff no
        diagnostica BLE001 (un comentario suelto al final del fichero) la pone
        ilegítima, aunque el par siga presente."""
        from scripts._regreso.config import NOQA_ZONA_B
        from scripts._regreso.noqa import zona_b_justificada

        raiz = self._copiar_repo(tmp_path)
        b = raiz / "src" / "dm_agent" / "nucleo" / "bucle.py"
        lineas = b.read_text(encoding="utf-8").splitlines()
        original = [linea for linea in lineas if "noqa: BLE001" in linea][0]
        resto = [linea for linea in lineas if "noqa: BLE001" not in linea]
        # Quitar la directiva de su sitio y añadirla como comentario final.
        b.write_text("\n".join(resto) + "\n" + original + "\n")

        assert zona_b_justificada(raiz, NOQA_ZONA_B) is False

    def test_zona_a_sigue_cero(self, tmp_path: Path) -> None:
        """Zona A (tests/**, scripts/_regreso/**): sigue siendo cero # noqa."""
        from scripts._regreso.noqa import zona_a_vacia

        raiz = self._copiar_repo(tmp_path)
        assert zona_a_vacia(raiz) is True
