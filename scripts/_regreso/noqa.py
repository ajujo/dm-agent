"""Extractor de directivas # noqa para el contrato de regresión R0-04.

Qué protege: que la Zona A (tests/**, scripts/_regreso/**) tenga cero # noqa,
y que la Zona B sea exactamente el inventario congelado de pares (ruta, código).
Qué NO protege: que el código citado en # noqa exista en ruff (límite H.8).

Usa tokenize.COMMENT + gramática anclada (§8): un extractor por subcadena de
línea marcaría docstrings y prosa como directivas, poniendo la Zona A no vacía
y el build rojo el día 1.
"""

from __future__ import annotations

import re
import tokenize
from pathlib import Path

# Gramática anclada del §8: solo un token COMMENT que case esto al inicio.
_RE_NOQA = re.compile(r"^#\s*noqa(?::\s*[A-Za-z][A-Za-z0-9]*(?:[,\s]+[A-Za-z][A-Za-z0-9]*)*)?")

# Prefijos de Zona A (derivados estructuralmente del árbol).
_ZONA_A_PREFIJOS: tuple[str, ...] = ("tests/", "scripts/_regreso/")


def _es_zona_a(ruta_rel: str) -> bool:
    """True si la ruta relativa pertenece a la Zona A."""
    return any(ruta_rel.startswith(p) for p in _ZONA_A_PREFIJOS)


def extraer_noqa(raiz: Path) -> set[tuple[str, str | None]]:
    """Extrae todas las directivas # noqa de un repo.

    Devuelve un frozenset de pares (ruta_relativa, código_o_None).
    Solo considera tokens COMMENT que casan la gramática anclada.
    """
    resultado: set[tuple[str, str | None]] = set()

    for f in sorted(raiz.rglob("*.py")):
        ruta_rel = str(f.relative_to(raiz))
        try:
            fuente = f.read_bytes()
        except (OSError, UnicodeDecodeError):
            continue

        try:
            tokens = tokenize.tokenize(_bytes_reader(fuente))
        except (tokenize.TokenError, IndentationError, SyntaxError):
            continue

        for tok in tokens:
            if tok.type != tokenize.COMMENT:
                continue
            m = _RE_NOQA.match(tok.string)
            if not m:
                continue
            # Extraer códigos de la parte capturada por el regex.
            match_str = m.group()
            if ":" in match_str:
                codigos_str = match_str.split(":", 1)[1].strip()
                for codigo in re.split(r"[,\s]+", codigos_str):
                    if codigo:
                        resultado.add((ruta_rel, codigo))
            else:
                resultado.add((ruta_rel, None))

    return resultado


def _bytes_reader(data: bytes):
    """Wrapper para tokenize.tokenize que acepta bytes."""
    import io

    return io.BytesIO(data).readline


def zona_a_vacia(raiz: Path) -> bool:
    """True si la Zona A no tiene ninguna directiva # noqa."""
    for f in sorted(raiz.rglob("*.py")):
        ruta_rel = str(f.relative_to(raiz))
        if not _es_zona_a(ruta_rel):
            continue
        try:
            fuente = f.read_bytes()
        except (OSError, UnicodeDecodeError):
            continue
        try:
            tokens = tokenize.tokenize(_bytes_reader(fuente))
        except (tokenize.TokenError, IndentationError, SyntaxError):
            continue
        for tok in tokens:
            if tok.type != tokenize.COMMENT:
                continue
            if _RE_NOQA.match(tok.string):
                return False
    return True


def zona_b_coincide(raiz: Path, inventario: frozenset[tuple[str, str]]) -> bool:
    """True si el conjunto de directivas fuera de Zona A es exactamente `inventario`.

    También verifica que el inventario no contenga rutas de Zona A.
    """
    # El inventario no puede contener archivos de Zona A.
    for ruta, _ in inventario:
        if _es_zona_a(ruta):
            return False

    # Extraer directivas fuera de Zona A.
    extraidas: set[tuple[str, str]] = set()
    for f in sorted(raiz.rglob("*.py")):
        ruta_rel = str(f.relative_to(raiz))
        if _es_zona_a(ruta_rel):
            continue
        try:
            fuente = f.read_bytes()
        except (OSError, UnicodeDecodeError):
            continue
        try:
            tokens = tokenize.tokenize(_bytes_reader(fuente))
        except (tokenize.TokenError, IndentationError, SyntaxError):
            continue
        for tok in tokens:
            if tok.type != tokenize.COMMENT:
                continue
            m = _RE_NOQA.match(tok.string)
            if not m:
                continue
            match_str = m.group()
            if ":" in match_str:
                codigos_str = match_str.split(":", 1)[1].strip()
                for codigo in re.split(r"[,\s]+", codigos_str):
                    if codigo:
                        extraidas.add((ruta_rel, codigo))
            else:
                # # noqa sin código → no puede estar en el inventario de pares.
                return False

    return extraidas == set(inventario)
