"""Verificador de directivas # noqa para el contrato de regresión R0-04.

Qué protege: que la Zona A (tests/**, scripts/_regreso/**) tenga cero # noqa,
y que cada directiva de Zona B esté **justificada por evidencia independiente**
que Ruff produzca sobre el árbol actual (DEF-1, opción a).

La legalidad NO se congela como un inventario de pares (ruta, código): eso es
exactamente el exploit que esta versión derrota. Mover una directiva intacta a
una línea donde la causa ya no existe conservaba el par (ruta, código) y dejaba
la guarda en verde. Ahora la legalidad se **deriva**: para cada directiva de
Zona B se ejecuta Ruff ignorando la supresión y se exige que el mismo código que
se suprime sea diagnosticado en la línea de la directiva.

Dos vías de justificación, ambas derivadas del árbol (sin allowlist de nombres):

1. Re-diagnóstico de Ruff. Para códigos que Ruff sabe diagnosticar donde
   corresponde (E402, BLE001), se ejecuta
   ``ruff check --ignore-noqa --no-cache --select <CODIGO> <archivo>`` y se
   exige que el código aparezca en ``<ruta>:<línea de la directiva>:``.

2. Re-export F401 (caso tipado). Ruff trata un import disponible como re-export
   y NO diagnostica F401 salvo ``--select ALL --preview`` (por otras razones).
   Para una directiva ``# noqa: F401`` la legalidad se deriva por AST: la línea
   debe ser un ``ImportFrom``/``Import`` real. No es una excepción por nombre de
   fichero: aplica a cualquier import con esa directiva, y si el import se borra
   o muta, la directiva deja de estar justificada.

Qué NO protege: que el código citado sea el semánticamente correcto (límite H.8).
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

from scripts._regreso.config import ruta_excluida

# Gramática anclada del §8: solo un token COMMENT que case esto al inicio.
_RE_NOQA = re.compile(r"^#\s*noqa(?::\s*[A-Za-z][A-Za-z0-9]*(?:[,\s]+[A-Za-z][A-Za-z0-9]*)*)?")

# Variante sin ancla de inicio: para comprobar que una línea lleva la directiva
# aunque vaya a mitad de línea (p. ej. un import con su supresión al final).
# Busca el token de supresión como comentario, no una mención en prosa.
_RE_NOQA_BUSCAR = re.compile(
    r"(?:^|\s)#\s*noqa(?::\s*[A-Za-z][A-Za-z0-9]*(?:[,\s]+[A-Za-z][A-Za-z0-9]*)*)?\b"
)

# Prefijos de Zona A (derivados estructuralmente del árbol).
_ZONA_A_PREFIJOS: tuple[str, ...] = ("tests/", "scripts/_regreso/")

# Timeout por invocación de Ruff (segundos). Acotado: una llamada por directiva.
_RUFF_TIMEOUT_S = 30


class RuffIndisponible(Exception):
    """Ruff no pudo ejecutarse; la guarda aborta en vez de aprobar sin comprobar."""


@dataclass(frozen=True)
class DirectivaNoqa:
    """Una directiva # noqa localizada: ruta relativa, línea y códigos citados."""

    ruta_rel: str
    linea: int
    codigos: tuple[str, ...]


def _es_zona_a(ruta_rel: str) -> bool:
    """True si la ruta relativa pertenece a la Zona A."""
    return any(ruta_rel.startswith(p) for p in _ZONA_A_PREFIJOS)


def _bytes_reader(data: bytes):
    """Wrapper para tokenize.tokenize que acepta bytes."""
    import io

    return io.BytesIO(data).readline


def extraer_directivas(raiz: Path) -> list[DirectivaNoqa]:
    """Extrae todas las directivas # noqa localizadas (ruta, línea, códigos).

    Usa tokenize.COMMENT + gramática anclada (§8): un extractor por subcadena de
    línea marcaría docstrings y prosa como directivas. Devuelve una lista ordenada
    (determinista) de :class:`DirectivaNoqa`.
    """
    resultado: list[DirectivaNoqa] = []

    for f in sorted(raiz.rglob("*.py")):
        ruta_rel = str(f.relative_to(raiz))
        if ruta_excluida(ruta_rel):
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
            linea = tok.start[0]
            match_str = m.group()
            if ":" in match_str:
                codigos_str = match_str.split(":", 1)[1].strip()
                codigos = tuple(c for c in re.split(r"[,\s]+", codigos_str) if c)
            else:
                codigos = ()
            resultado.append(DirectivaNoqa(ruta_rel, linea, codigos))

    return sorted(resultado, key=lambda d: (d.ruta_rel, d.linea))


def zona_a_vacia(raiz: Path) -> bool:
    """True si la Zona A no tiene ninguna directiva # noqa."""
    return all(not _es_zona_a(d.ruta_rel) for d in extraer_directivas(raiz))


def _directivas_zona_b(raiz: Path) -> list[DirectivaNoqa]:
    """Directivas fuera de Zona A (las candidatas a inventario congelado)."""
    return [d for d in extraer_directivas(raiz) if not _es_zona_a(d.ruta_rel)]


def _ejecutar_ruff(raiz: Path, archivo: str, codigo: str) -> list[tuple[str, int]]:
    """Ejecuta Ruff ignorando la supresión y devuelve los diagnósticos (ruta, línea).

    Invocación: ``python -m ruff check --ignore-noqa --no-cache
    --output-format concise --select <CODIGO> <archivo>`` con cwd en la raíz del
    árbol auditado. Aborta con :class:`RuffIndisponible` si Ruff no responde o
    falla de forma inesperada (nunca aprueba por no poder comprobar).
    """
    cmd = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--ignore-noqa",
        "--no-cache",
        "--output-format",
        "concise",
        "--select",
        codigo,
        archivo,
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(raiz), capture_output=True, text=True, timeout=_RUFF_TIMEOUT_S
        )
    except (subprocess.TimeoutExpired, OSError) as e:
        raise RuffIndisponible(f"ruff no ejecutable para {archivo}: {e}") from e

    # rc 0 = sin diagnósticos; rc 1 = hay diagnósticos. Ambos son respuestas válidas.
    if proc.returncode not in (0, 1):
        raise RuffIndisponible(
            f"ruff rc={proc.returncode} inesperado para {archivo}: {proc.stderr[-300:]}"
        )

    # Parsea concise: <ruta>:<línea>:<col>: <CÓDIGO> <mensaje>
    diagnosticos: list[tuple[str, int]] = []
    for linea in proc.stdout.splitlines():
        m = re.match(r"^(.+?):(\d+):\d+: (\S+) ", linea)
        if m and m.group(3) == codigo:
            diagnosticos.append((m.group(1), int(m.group(2))))
    return diagnosticos


@dataclass(frozen=True)
class _ImportRango:
    """Un import real con su rango de líneas (AST).

    ``end_lineno`` cubre multi-línea: el AST da la línea final del nodo, y un
    paréntesis de cierre en esa línea sigue siendo parte del import.
    """

    start: int
    end: int


def _rango_de_imports(raiz: Path, f_rel: str) -> list[_ImportRango]:
    """Devuelve los rangos de líneas (start, end) de cada import real del fichero.

    Un import multi-línea ocupa desde su primera línea hasta la última línea de
    su nodo AST (donde cierra el paréntesis): una directiva ``# noqa`` colgada
    en esa línea final sigue justificando al import, igual que en la primera.
    """
    f = raiz / f_rel
    try:
        fuente = f.read_text(encoding="utf-8")
        arbol = ast.parse(fuente)
    except (OSError, UnicodeDecodeError, SyntaxError):
        return []
    return [
        _ImportRango(nodo.lineno, getattr(nodo, "end_lineno", nodo.lineno))
        for nodo in ast.walk(arbol)
        if isinstance(nodo, (ast.Import, ast.ImportFrom))
    ]


def _directiva_en_cierre_import(raiz: Path, d: DirectivaNoqa) -> bool:
    """True si la directiva está en la última línea de un import multi-línea real.

    Solo cubre el caso legítimo de una directiva colgada en la línea de cierre
    del paréntesis (Ruff ancla el diagnóstico en la primera línea del nodo). No
    justifica una directiva movida a otra línea arbitraria: exige que la línea
    sea exactamente ``end_lineno`` de un import que empieza antes (multi-línea).
    """
    return any(r.start < d.linea == r.end for r in _rango_de_imports(raiz, d.ruta_rel))


def _es_import_con_noqa(raiz: Path, d: DirectivaNoqa) -> bool:
    """True si la línea de la directiva pertenece a un ``Import``/``ImportFrom`` real.

    Caso tipado para re-exports F401: Ruff estructuralmente no diagnostica F401
    sobre un import disponible (lo trata como re-export), así que la legalidad se
    deriva del AST — la línea debe estar dentro del rango de un import con esa
    directiva. No es una allowlist de nombres: aplica a cualquier import, y si el
    import se borra o muta, la comprobación falla.
    """
    if not any(r.start <= d.linea <= r.end for r in _rango_de_imports(raiz, d.ruta_rel)):
        return False
    f = raiz / d.ruta_rel
    try:
        linea_fichero = f.read_text(encoding="utf-8").splitlines()[d.linea - 1]
    except (OSError, UnicodeDecodeError, IndexError):
        return False
    return bool(_RE_NOQA_BUSCAR.search(linea_fichero))


def directiva_justificada(raiz: Path, d: DirectivaNoqa) -> bool:
    """True si la directiva de Zona B está justificada por evidencia independiente.

    - Códigos que Ruff diagnostica (E402, BLE001, ...): exige re-diagnóstico en
      la línea de la directiva. Para un import multi-línea con la directiva
      colgada en la línea de cierre del paréntesis, Ruff ancla el diagnóstico en
      la primera línea del nodo: se acepta también si la directiva está dentro
      del rango AST de ese mismo import (la causa es el mismo nodo). Esto NO
      justifica una directiva movida a otra línea arbitraria: solo las que están
      físicamente dentro del bloque del import.
    - F401 (re-export): Ruff no lo diagnostica sobre un import disponible; la
      legalidad se deriva del AST — la línea debe pertenecer al rango de un
      import real con esa directiva.
    """
    for codigo in d.codigos:
        if codigo == "F401":
            if not _es_import_con_noqa(raiz, d):
                return False
            continue
        diagnosticos = _ejecutar_ruff(raiz, d.ruta_rel, codigo)
        en_linea = any(ruta == d.ruta_rel and linea == d.linea for ruta, linea in diagnosticos)
        if en_linea:
            continue
        # Import multi-línea: la directiva colgada en la línea de cierre del
        # paréntesis no recibe el diagnóstico (Ruff ancla en la primera línea),
        # pero la causa es el mismo nodo. Se acepta solo si la directiva está
        # en la última línea de un import real multi-línea.
        if _directiva_en_cierre_import(raiz, d):
            continue
        return False
    return True


def zona_b_justificada(raiz: Path, inventario: tuple[tuple[str, str], ...]) -> bool:
    """True si las directivas de Zona B casan el inventario Y cada una está justificada.

    Sustituye a la vieja comprobación por par (ruta, código): ahora exige además
    que Ruff (o el AST, para re-exports F401) justifique cada directiva en su línea.
    Si una directiva se mueve/elimina su causa y Ruff deja de diagnosticarla, esto
    devuelve False (el contrato se pone rojo).

    El inventario no puede contener rutas de Zona A, ni directivas sin código.
    """
    for ruta, _ in inventario:
        if _es_zona_a(ruta):
            return False

    extraidas = _directivas_zona_b(raiz)
    # Ninguna directiva sin código (no pueden estar en el inventario de pares).
    if any(not d.codigos for d in extraidas):
        return False

    # Multiconjunto (ruta, código) debe casar exactamente con el inventario.
    vistos: list[tuple[str, str]] = []
    for d in extraidas:
        for codigo in d.codigos:
            vistos.append((d.ruta_rel, codigo))
    if sorted(vistos) != sorted(inventario):
        return False

    # Cada directiva debe estar justificada por evidencia independiente.
    return all(directiva_justificada(raiz, d) for d in extraidas)


# API legada (compatibilidad con tests existentes que esperan pares).
def extraer_noqa(raiz: Path) -> set[tuple[str, str | None]]:
    """Extrae todas las directivas # noqa como pares (ruta_relativa, código_o_None).

    Devuelve un conjunto de pares. Para directivas con varios códigos, aporta un
    par por código. La localización por línea vive en :func:`extraer_directivas`.
    """
    resultado: set[tuple[str, str | None]] = set()
    for d in extraer_directivas(raiz):
        if d.codigos:
            for codigo in d.codigos:
                resultado.add((d.ruta_rel, codigo))
        else:
            resultado.add((d.ruta_rel, None))
    return resultado


def zona_b_coincide(raiz: Path, inventario: tuple[tuple[str, str], ...]) -> bool:
    """True si el conjunto de directivas fuera de Zona A es exactamente `inventario`.

    También verifica que el inventario no contenga rutas de Zona A.

    Nota: esta función conserva la semántica legada (igualdad de pares) para los
    tests existentes. La comprobación fuerte con justificación independiente es
    :func:`zona_b_justificada`.
    """
    for ruta, _ in inventario:
        if _es_zona_a(ruta):
            return False

    extraidas: list[tuple[str, str]] = []
    for d in _directivas_zona_b(raiz):
        if not d.codigos:
            return False
        for codigo in d.codigos:
            extraidas.append((d.ruta_rel, codigo))

    return sorted(extraidas) == sorted(inventario)
