"""Crash boundaries del COMMIT R1-05 (W5) — NK14/NK9.4, vía el harness de W0b.

Demuestra el estado **físico** observable por un proceso nuevo tras ``SIGKILL`` en la
frontera del orden real R0-03 (estado **antes** del evento), y su recuperación
determinista **sin duplicar** el commit event:

- ``antes_m``: `M` predecesor ⇒ ``PREDECESSOR``.
- ``despues_m``: `M == TARGET`, `C` ausente ⇒ ``COMMIT_PENDIENTE`` (append del MISMO evento).
- ``despues_c``: `C` durable ⇒ ``TARGET`` (cero re-despacho).

**SIGKILL no es power-loss**: sólo demuestra terminación abrupta del proceso de usuario y
el estado del namespace. Autoridad: kernel R1-05 NK9.2/NK9.4/NK14; PLAN W5.
"""

from __future__ import annotations

import contextlib
import json
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from dm_agent.estado.commit import Preflight
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    leer_disco,
)

CAMPAÑA = "campana_w5c"
ESC_COMMIT = "escenarios_commit:crash_commit"
RUTA_M = f"campañas/{CAMPAÑA}/estado_partida.json"
RUTA_E = f"campañas/{CAMPAÑA}/eventos.jsonl"
RUTA_U = f"campañas/{CAMPAÑA}/turno_pendiente.json"
RUTA_P = f"campañas/{CAMPAÑA}/transicion_pendiente.json"


@contextmanager
def watchdog(segundos: float = 20.0) -> Iterator[None]:
    """Watchdog POSIX acotado: una regresión contra hangs falla, no cuelga."""

    class _Watchdog(Exception):
        pass

    def _handler(signum: int, frame: object) -> None:
        raise _Watchdog(f"watchdog agotado a {segundos}s")

    anterior = signal.signal(signal.SIGALRM, _handler)
    signal.setitimer(signal.ITIMER_REAL, segundos)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        signal.signal(signal.SIGALRM, anterior)


def _crashear(storage: Path, crash_point: str) -> None:
    with arrancar_escenario(storage, ESC_COMMIT, args={}, crash_point=crash_point) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


def _m(storage: Path) -> dict:
    return json.loads(leer_disco(storage, RUTA_M).decode("utf-8"))


def _e_bytes(storage: Path) -> bytes:
    try:
        return leer_disco(storage, RUTA_E)
    except FileNotFoundError:
        return b""


# --------------------------------------------------------------------------- #
# Crash antes de publicar `M` ⇒ PREDECESSOR
# --------------------------------------------------------------------------- #


def test_crash_antes_m_deja_predecesor(tmp_path: Path) -> None:
    """Crash antes del `os.replace` de `M` ⇒ `M` predecesor, `C` ausente."""
    with watchdog():
        _crashear(tmp_path, "antes_m")
    assert _m(tmp_path)["turno"] == 0
    assert _m(tmp_path).get("evento_confirmado_id") is None
    assert _e_bytes(tmp_path) == b""


# --------------------------------------------------------------------------- #
# Crash tras publicar `M` y antes de `C` ⇒ COMMIT_PENDIENTE
# --------------------------------------------------------------------------- #


def test_crash_despues_m_deja_commit_pendiente(tmp_path: Path) -> None:
    """Crash tras publicar `M` (turno 1) y antes de `C` ⇒ `C` ausente, `M == TARGET`."""
    with watchdog():
        _crashear(tmp_path, "despues_m")
    assert _m(tmp_path)["turno"] == 1
    assert _m(tmp_path).get("evento_confirmado_id") is not None
    assert _e_bytes(tmp_path) == b""  # `C` aún no apendado


def test_recovery_despues_m_completa_por_r0_03_sin_duplicar(tmp_path: Path) -> None:
    """Recovery desde el crash M→C: R0-03 (paso 1) cierra el append SIN duplicar (NK9.1/NK9.7).

    El crash dejó el `transicion_pendiente` vivo; `reparar_transiciones` (paso 1 del
    COMMIT) cierra por huella y apenda el evento del pendiente ⇒ reclasificar da `TARGET`.
    """
    with watchdog():
        _crashear(tmp_path, "despues_m")
    m_antes = _m(tmp_path)
    from dm_agent.estado.coordinador import CoordinadorUnidad

    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    u = co.leer_unidad()
    resultado = co.commit_unidad(u, timestamp="2099-12-31T00:00:00+00:00")
    assert resultado.preflight is Preflight.TARGET
    eventos = [
        json.loads(linea) for linea in _e_bytes(tmp_path).decode("utf-8").splitlines() if linea
    ]
    assert len(eventos) == 1  # ni duplicado ni reconstruido
    assert eventos[0]["id"] == m_antes["evento_confirmado_id"]
    assert eventos[0]["timestamp"] == "2026-01-01T00:00:00+00:00"  # sellado, no regenerado
    assert _m(tmp_path) == m_antes  # `M` no cambió en la recuperación
    assert not (tmp_path / RUTA_U).exists()
    from dm_agent.esquemas.estado import EstadoPartida
    from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado

    m_final = EstadoPartida.model_validate_json(leer_disco(tmp_path, RUTA_M).decode("utf-8"))
    assert verificar_commit_event_confirmado(m_final, _e_bytes(tmp_path)).ok


def test_commit_pendiente_sin_r0_03_se_completa_por_preflight(tmp_path: Path) -> None:
    """Sin `P` de R0-03 (ya cerrado), `M == TARGET` y `C` ausente ⇒ COMMIT_PENDIENTE (NK9.4).

    Es la rama del preflight que completa el append del MISMO evento persistido cuando
    la reparación R0-03 no tiene pendiente que cerrar.
    """
    with watchdog():
        _crashear(tmp_path, "despues_m")
    m_antes = _m(tmp_path)
    ev_id = m_antes["evento_confirmado_id"]
    # Simular el estado «P ya cerrado»: eliminar el pendiente R0-03 a mano (post-crash).
    (tmp_path / RUTA_P).unlink()
    from dm_agent.estado.coordinador import CoordinadorUnidad

    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    u = co.leer_unidad()
    assert co.preflight_commit(u) is Preflight.COMMIT_PENDIENTE
    resultado = co.commit_unidad(u, timestamp="2099-12-31T00:00:00+00:00")
    assert resultado.preflight is Preflight.COMMIT_PENDIENTE
    eventos = [
        json.loads(linea) for linea in _e_bytes(tmp_path).decode("utf-8").splitlines() if linea
    ]
    assert len(eventos) == 1
    assert eventos[0]["id"] == ev_id
    assert eventos[0]["timestamp"] == "2026-01-01T00:00:00+00:00"


# --------------------------------------------------------------------------- #
# Crash tras apendar `C` ⇒ TARGET (cero re-despacho)
# --------------------------------------------------------------------------- #


def test_crash_despues_c_deja_target(tmp_path: Path) -> None:
    """Crash tras el `fsync` del append de `C` ⇒ commit físico demostrado."""
    with watchdog():
        _crashear(tmp_path, "despues_c")
    assert _m(tmp_path)["turno"] == 1
    assert len(_e_bytes(tmp_path)) > 0


def test_recovery_target_no_duplica_evento(tmp_path: Path) -> None:
    """Recovery desde TARGET: cero re-despacho, `E` byte a byte intacto (NK9.7)."""
    with watchdog():
        _crashear(tmp_path, "despues_c")
    e_antes = _e_bytes(tmp_path)
    from dm_agent.estado.coordinador import CoordinadorUnidad

    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    u = co.leer_unidad()
    resultado = co.commit_unidad(u, timestamp="2099-12-31T00:00:00+00:00")
    assert resultado.preflight is Preflight.TARGET
    assert resultado.despachos == 0
    assert _e_bytes(tmp_path) == e_antes  # sin segundo `C`
    assert not (tmp_path / RUTA_U).exists()


def test_r0_03_pendiente_cerrado_tras_crash(tmp_path: Path) -> None:
    """El `transicion_pendiente` colgado por el crash se cierra con R0-03 (NK9.1)."""
    with watchdog():
        _crashear(tmp_path, "despues_c")
    assert (tmp_path / RUTA_P).is_file()  # el crash dejó el pendiente R0-03
    from dm_agent.estado.coordinador import CoordinadorUnidad

    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    co.reparar_r0_03()
    assert not (tmp_path / RUTA_P).exists()  # cerrado por huella


@pytest.mark.parametrize("punto", ["antes_m", "despues_m", "despues_c"])
def test_ningun_punto_duplica_el_commit_event(tmp_path: Path, punto: str) -> None:
    """Ningún punto de crash produce un segundo `C` tras la recuperación."""
    with watchdog():
        _crashear(tmp_path, punto)
    from dm_agent.estado.coordinador import CoordinadorUnidad

    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    u = co.leer_unidad()
    co.commit_unidad(u, timestamp="2099-12-31T00:00:00+00:00")
    eventos = [
        json.loads(linea) for linea in _e_bytes(tmp_path).decode("utf-8").splitlines() if linea
    ]
    ids = [e["id"] for e in eventos]
    assert len(ids) == len(set(ids))  # sin ids duplicados
    m_final = _m(tmp_path)
    assert m_final["evento_confirmado_id"] in ids


def test_recovery_repetida_es_determinista(tmp_path: Path) -> None:
    """Ejecutar la recuperación varias veces es determinista y no acumula eventos (NK9.7)."""
    with watchdog():
        _crashear(tmp_path, "despues_c")
    from dm_agent.estado.coordinador import CoordinadorUnidad, ErrorUnidadDesincronizada

    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    # Primera recuperación: cierra la unidad.
    co.commit_unidad(co.leer_unidad(), timestamp="t1")
    eventos_1 = _e_bytes(tmp_path)
    m_1 = _m(tmp_path)
    # El pending ya no existe: una segunda invocación es fail-closed sin acumular nada.
    with contextlib.suppress(ErrorUnidadDesincronizada, FileNotFoundError):
        co.commit_unidad(co.leer_unidad(), timestamp="t2")
    assert _e_bytes(tmp_path) == eventos_1  # sin eventos acumulados
    assert _m(tmp_path) == m_1
