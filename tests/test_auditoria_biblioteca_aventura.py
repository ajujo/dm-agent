"""Guarda G-M de R1-03: ninguna tool de `herramientas/**` escribe la meta de aventura.

Formulación (SPEC §9.1): el conjunto de escritores de `aventuras/*/meta.json` que se
llaman desde `herramientas/**` debe ser **vacío**. El aserto de cordura es que la
misma derivación encuentra al menos uno en `estado/`: sin él, un `∅` por montaje roto
pasaría como éxito (lección N-3/C-16 de R1-02).

Descubre, no enumera: una sexta tool que aparezca después tiene que entrar sola.
"""

from __future__ import annotations

import ast
import shutil
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
HERRAMIENTAS = SRC / "herramientas"
ESTADO = SRC / "estado"


def _archivos(raiz: Path) -> list[Path]:
    return sorted(p for p in raiz.rglob("*.py") if "__pycache__" not in p.parts)


def _arbol(archivo: Path) -> ast.Module:
    return ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))


def _escritores_de_meta_aventura_llamados_desde(
    raiz: Path, arbol_completo: Path | None = None
) -> set[str]:
    """Nombres de escritores de `aventuras/*/meta.json` llamados desde módulos en `raiz`.

    Derivación por AST sobre las llamadas: busca `ast.Call` cuyo `func` sea un
    `ast.Attribute` con `attr` igual a un escritor del vocabulario de G-L que
    corresponde al fichero `aventuras/<id>/meta.json`. El único escritor de ese
    fichero hoy es `escribir_meta_aventura_por_texto`, pero la derivación no lo
    lista: deriva del árbol completo los nombres de método que escriben ese fichero
    (por forma de nombre, mismo criterio que `_definiciones_de_escritores` en
    `test_auditoria_rutas_mutacion.py`) y luego busca llamadas a esos nombres.

    `arbol_completo` es la raíz contra la que se derivan los nombres de escritores
    (por defecto `raiz`). Se separa porque en el negro la sonda vive en una copia
    parcial (`copia / "herramientas"`) pero los escritores están definidos en la
    copia completa.

    Devuelve el conjunto de nombres encontrados (vacío si nadie llama).
    """
    import re

    _VERBO = re.compile(r"^(?:guardar|escribir)(?:_.+)?_por_texto$")
    # Derivar los escritores del fichero `aventuras/*/meta.json` por forma de nombre.
    # El criterio es el mismo que en `_definiciones_de_escritores`: verbos guardar/escribir
    # + sufijo `_por_texto`, más `escribir_lista_en`. Aquí se filtra al subconjunto que
    # corresponde al fichero de aventura: el nombre debe contener `aventura`.
    raiz_definiciones = arbol_completo if arbol_completo is not None else raiz
    nombres_escritores: set[str] = set()
    for archivo in _archivos(raiz_definiciones):
        for nodo in ast.walk(_arbol(archivo)):
            if not isinstance(nodo, ast.FunctionDef) or nodo.name.startswith("_"):
                continue
            if (
                _VERBO.match(nodo.name) or nodo.name in {"escribir_lista_en"}
            ) and "aventura" in nodo.name:
                nombres_escritores.add(nodo.name)

    # Buscar llamadas a esos escritores en los módulos de `raiz`.
    llamados: set[str] = set()
    for archivo in _archivos(raiz):
        for nodo in ast.walk(_arbol(archivo)):
            if (
                isinstance(nodo, ast.Call)
                and isinstance(nodo.func, ast.Attribute)
                and nodo.func.attr in nombres_escritores
            ):
                llamados.add(nodo.func.attr)
    return llamados


def _montar_copia(tmp_path: Path) -> Path:
    """Copia el árbol a `tmp_path` y devuelve la raíz equivalente a `SRC`.

    Mismo mecanismo que `_montar_copia` en `test_auditoria_rutas_mutacion.py`:
    se copian todos los `.py`, se excluyen `__pycache__` y `.pyc`.
    """
    destino = tmp_path / "dm_agent"
    shutil.copytree(
        SRC,
        destino,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".mypy_cache", ".ruff_cache"),
    )
    return destino


def test_g_m_ninguna_tool_escribe_la_meta_de_aventura() -> None:
    """Blanco: el conjunto de escritores de `aventuras/*/meta.json` llamados desde
    `herramientas/**` es vacío.

    Aserto de cordura (N-3/C-16): la misma derivación sobre `estado/` encuentra al
    menos uno. Sin él, un `∅` por montaje roto pasaría como éxito.
    """
    # Negro de montaje: los directorios existen y contienen archivos Python.
    assert HERRAMIENTAS.is_dir(), "herramientas/ no existe"
    assert ESTADO.is_dir(), "estado/ no existe"
    assert len(_archivos(HERRAMIENTAS)) > 0, "herramientas/ está vacío"
    assert len(_archivos(ESTADO)) > 0, "estado/ está vacío"

    # Aserto de cordura: la derivación encuentra al menos uno en estado/.
    en_estado = _escritores_de_meta_aventura_llamados_desde(ESTADO)
    assert len(en_estado) >= 1, (
        f"aserto de cordura: la derivación no encontró ningún escritor de meta de "
        f"aventura en estado/ — montaje roto (N-3/C-16). Encontrado: {en_estado}"
    )

    # Blanco: cero escritores llamados desde herramientas/.
    en_herramientas = _escritores_de_meta_aventura_llamados_desde(HERRAMIENTAS)
    assert en_herramientas == set(), (
        f"G-M violada: herramientas/ llama a escritores de meta de aventura: "
        f"{sorted(en_herramientas)}"
    )


def test_g_m_refuta_una_tool_que_escribe_la_meta_de_aventura(tmp_path: Path) -> None:
    """Negro: sembrar en la copia `herramientas/_sonda_aventura.py` una función que
    llame a `self.gestor.escribir_meta_aventura_por_texto(...)` → 1 marca.

    Reproduce la violación de I-A-1. El negro se monta sobre una copia en `tmp_path`
    (regla 3: nunca dentro del repo).
    """
    # Negro de montaje: la copia existe y el escritor está definido en ella.
    copia = _montar_copia(tmp_path)
    assert copia.is_dir(), "la copia no se montó"
    import re

    _VERBO = re.compile(r"^(?:guardar|escribir)(?:_.+)?_por_texto$")
    nombres_definidos: set[str] = set()
    for archivo in _archivos(copia):
        for nodo in ast.walk(_arbol(archivo)):
            if not isinstance(nodo, ast.FunctionDef) or nodo.name.startswith("_"):
                continue
            if _VERBO.match(nodo.name) or nodo.name in {"escribir_lista_en"}:
                nombres_definidos.add(nodo.name)
    assert "escribir_meta_aventura_por_texto" in nombres_definidos, (
        "aserto de montaje: el escritor no está definido en la copia"
    )

    # Sembrar la sonda.
    (copia / "herramientas" / "_sonda_aventura.py").write_text(
        "class _ToolAventuraSonda:\n"
        "    def ejecutar(self, ctx):\n"
        "        return self.gestor.escribir_meta_aventura_por_texto('c', 'a', 't')\n",
        encoding="utf-8",
    )

    # La derivación sobre la copia encuentra exactamente 1 escritor. Los nombres de
    # escritores se derivan contra la copia completa (donde vive la definición), las
    # llamadas se buscan solo en `herramientas/`.
    en_herramientas = _escritores_de_meta_aventura_llamados_desde(
        copia / "herramientas", arbol_completo=copia
    )
    assert en_herramientas == {"escribir_meta_aventura_por_texto"}, (
        f"el negro esperaba {{'escribir_meta_aventura_por_texto'}}, obtuvo: "
        f"{sorted(en_herramientas)}"
    )

    # Y el árbol real sigue limpio.
    assert _escritores_de_meta_aventura_llamados_desde(HERRAMIENTAS) == set()
