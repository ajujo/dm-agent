"""Crash tests REALES de la regeneración de `bitacora.md` (R1-05 W10, NK8.4bis/NK14).

Demuestran con `SIGKILL` de proceso real que, tras un crash en cada frontera del
writer atómico, el `.md` queda **antiguo completo** (antes de `replace`) o **nuevo
completo** (tras `replace`) — nunca parcial/truncado — y que la fuente autoritativa
(`entradas.jsonl`, `estado_partida.json`) no se altera. El siguiente proceso
regenera la proyección (recuperación disponible en la misma wave).

El hijo real lo orquesta `scripts/r1_05/crash_harness.py` (fuera de `tests/**` por
I-3); el escenario vive en `scripts/r1_05/escenarios_w10.py`. Sin `subprocess` directo.
"""

from __future__ import annotations

import hashlib
import json
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.memoria.bitacora_proyeccion import (
    EstadoProyeccion,
    detectar_bitacora,
    regenerar_bitacora,
    render_bitacora,
)
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    existe_en_disco,
    leer_disco,
)

CAMPAÑA = "campana_w10c"
ESCENARIO = "escenarios_w10:crash_regenerar_bitacora"

RUTA_N = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
RUTA_M = f"campañas/{CAMPAÑA}/estado_partida.json"
RUTA_MD = f"campañas/{CAMPAÑA}/narrativa/bitacora.md"


@contextmanager
def watchdog(segundos: float = 20.0) -> Iterator[None]:
    """Watchdog POSIX acotado: una regresión contra hangs falla, no cuelga la suite."""

    class _WatchdogDisparado(Exception):
        pass

    def _handler(signum: int, frame: object) -> None:
        raise _WatchdogDisparado(f"watchdog de test agotado a {segundos}s")

    anterior = signal.signal(signal.SIGALRM, _handler)
    signal.setitimer(signal.ITIMER_REAL, segundos)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        signal.signal(signal.SIGALRM, anterior)


def _entradas() -> list[EntradaNarrativa]:
    return [
        EntradaNarrativa(
            id=f"e{i}",
            timestamp=f"2026-02-0{i}T00:00:00+00:00",
            campaña_id=CAMPAÑA,
            tipo="nota",
            contenido=f"contenido {i}",
        )
        for i in (1, 2, 3)
    ]


def _fixture() -> tuple[bytes, dict, bytes]:
    """`(bytes de N, dict de M, bytes canónicos del .md)` — deterministas."""
    entradas = _entradas()
    g = GestorMemoriaNarrativa(Path("."))
    n_bytes = b"".join(g.bytes_de_entrada(e) for e in entradas)
    m = {
        "id": "m1",
        "campaña_id": CAMPAÑA,
        "narrativa_bytes_confirmados": len(n_bytes),
        "narrativa_prefix_sha256": hashlib.sha256(n_bytes).hexdigest(),
        "version_schema": 3,
        "capitulo_id": "",
    }
    return n_bytes, m, render_bitacora(entradas)


def _crashear(storage: Path, args: dict, punto: str) -> None:
    with watchdog(), arrancar_escenario(storage, ESCENARIO, args=args, crash_point=punto) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL, f"el hijo no murió por SIGKILL: rc={rc}"
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


def _args(n_bytes: bytes, m: dict, bitacora: bytes | None = None) -> dict:
    args: dict = {"campaña_id": CAMPAÑA, "n_hex": n_bytes.hex(), "m": m}
    if bitacora is not None:
        args["bitacora_hex"] = bitacora.hex()
    return args


def _fuentes_intactas(storage: Path, n_bytes: bytes, m: dict) -> None:
    assert leer_disco(storage, RUTA_N) == n_bytes
    assert json.loads(leer_disco(storage, RUTA_M).decode("utf-8")) == m


@pytest.mark.parametrize("punto", ["A0", "A1"])
def test_crash_antes_de_replace_md_antiguo_completo(tmp_path: Path, punto: str) -> None:
    """A0/A1: crash antes de `replace` ⇒ `.md` antiguo intacto; sin parcial."""
    n_bytes, m, _ = _fixture()
    previo = b"ANTIGUO COMPLETO\nlinea dos\n"
    _crashear(tmp_path, _args(n_bytes, m, previo), punto)
    assert leer_disco(tmp_path, RUTA_MD) == previo
    assert b"ANTIGUO" in leer_disco(tmp_path, RUTA_MD)
    _fuentes_intactas(tmp_path, n_bytes, m)


@pytest.mark.parametrize("punto", ["A2", "A3"])
def test_crash_tras_replace_md_nuevo_completo(tmp_path: Path, punto: str) -> None:
    """A2/A3: crash tras `replace` ⇒ `.md` nuevo canónico completo."""
    n_bytes, m, canonico = _fixture()
    _crashear(tmp_path, _args(n_bytes, m, b"ANTIGUO COMPLETO\n"), punto)
    assert leer_disco(tmp_path, RUTA_MD) == canonico
    assert b"contenido 1" in leer_disco(tmp_path, RUTA_MD)
    assert b"contenido 3" in leer_disco(tmp_path, RUTA_MD)
    _fuentes_intactas(tmp_path, n_bytes, m)


@pytest.mark.parametrize("punto", ["A0", "A1"])
def test_crash_sin_previo_md_ausente(tmp_path: Path, punto: str) -> None:
    """Sin `.md` previo, crash pre-publicación ⇒ `.md` ausente (nunca parcial)."""
    n_bytes, m, _ = _fixture()
    _crashear(tmp_path, _args(n_bytes, m), punto)
    assert not existe_en_disco(tmp_path, RUTA_MD)
    _fuentes_intactas(tmp_path, n_bytes, m)


@pytest.mark.parametrize("punto", ["A0", "A1", "A2", "A3"])
def test_recovery_siguiente_regenera(tmp_path: Path, punto: str) -> None:
    """Tras el crash, el siguiente proceso detecta y regenera a canónico."""
    n_bytes, m, canonico = _fixture()
    _crashear(tmp_path, _args(n_bytes, m, b"VIEJO\n"), punto)
    # Simula el siguiente arranque (W10 expone el helper; W11 lo enganchará).
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert leer_disco(tmp_path, RUTA_MD) == canonico
    assert detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.CURRENT
    _fuentes_intactas(tmp_path, n_bytes, m)
