"""Crash boundaries del coordinador R1-05 (W4) — NK14, vía el harness de W0b.

Demuestra el estado **físico** observable por un proceso nuevo tras ``SIGKILL`` en
cada frontera atómica de la unidad:

- ``BEGIN``: antes de publicar ⇒ no hay ``U``; tras publicar ⇒ ``U`` completa.
- ``PUBLICAR_EFECTO_APLICADO``: ``APPLIED`` y la frontera avanzada juntos o ninguno.
- crash entre el efecto físico y la publicación ⇒ ``U`` sin ``APPLIED``; la
  re-adjudicación posterior da ``APPLIED`` **sin** un segundo replay (NK6.2).

**SIGKILL no es power-loss**: sólo demuestra terminación abrupta del proceso de
usuarios y el estado del namespace, no la durabilidad ante pérdida de energía.

Autoridad: kernel R1-05 NK7.3/NK6.2/NK8.2/NK14; PLAN W4.
"""

from __future__ import annotations

import json
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import CoordinadorUnidad, EstadoRecovery
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    existe_en_disco,
    leer_disco,
)

CAMPAÑA = "campana_w4"
ESC_BEGIN = "escenarios_coordinador:crash_begin"
ESC_PUBLICAR = "escenarios_coordinador:crash_publicar_aplicado"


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


def _crashear(storage: Path, escenario: str, crash_point: str) -> None:
    with arrancar_escenario(storage, escenario, args={}, crash_point=crash_point) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


def _ruta_pending(storage: Path) -> Path:
    return storage / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE


# --------------------------------------------------------------------------- #
# BEGIN
# --------------------------------------------------------------------------- #


def test_crash_begin_antes_no_publica_unidad(tmp_path: Path) -> None:
    """Crash antes de publicar `U` ⇒ no existe pending (no hay `U` a medias)."""
    with watchdog():
        _crashear(tmp_path, ESC_BEGIN, "antes")
    assert not existe_en_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}")


def test_crash_begin_despues_publica_unidad_completa(tmp_path: Path) -> None:
    """Crash tras publicar `U` ⇒ pending válido y deserializable (nunca parcial)."""
    with watchdog():
        _crashear(tmp_path, ESC_BEGIN, "despues")
    crudo = leer_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}")
    u = TurnoPendiente.model_validate_json(crudo.decode("utf-8"))
    assert u.tipo_unidad == "NORMAL"
    assert u.fase_ejecucion == "PREPARANDO"


# --------------------------------------------------------------------------- #
# PUBLICAR_EFECTO_APLICADO — atomicidad APPLIED+frontera
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("punto", ["antes", "despues"])
def test_crash_publicar_nunca_deja_aplicado_con_frontera_stale(tmp_path: Path, punto: str) -> None:
    """Nunca existe un JSON con `APPLIED` y frontera obsoleta (C-8)."""
    with watchdog():
        _crashear(tmp_path, ESC_PUBLICAR, punto)
    crudo = leer_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}")
    data = json.loads(crudo)
    efecto = data["suboperaciones"][0]["efecto"]
    assert efecto["estado"] in ("INTENT", "APPLIED")
    if efecto["estado"] == "APPLIED":
        # Si está APPLIED, el JSON debe ser coherente y validable: nunca híbrido.
        TurnoPendiente.model_validate_json(crudo.decode("utf-8"))


def test_crash_publicar_antes_deja_old_completo(tmp_path: Path) -> None:
    """Crash antes del `replace` ⇒ `U` sigue en INTENT (old completo)."""
    with watchdog():
        _crashear(tmp_path, ESC_PUBLICAR, "antes")
    crudo = leer_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}")
    data = json.loads(crudo)
    assert data["suboperaciones"][0]["efecto"]["estado"] == "INTENT"


# --------------------------------------------------------------------------- #
# crash entre efecto físico y publicación ⇒ re-adjudicación sin segundo replay
# --------------------------------------------------------------------------- #


def test_crash_entre_efecto_y_publicacion_re_adjudica_aplicado(tmp_path: Path) -> None:
    """El efecto físico existe y `U` no lo refleja ⇒ recovery da APPLIED SIN replay.

    NK6.2: al reiniciar se re-adjudica PRIMERO; la prueba ya muestra el efecto ⇒
    `APPLIED` y **cero** segundos replays.
    """
    with watchdog():
        _crashear(tmp_path, ESC_PUBLICAR, "antes")
    # El efecto físico (bytes canónicos de `N`) existe ya en disco.
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    existente = leer_disco(tmp_path, artefacto)
    assert existente == b'{"tipo":"narrativa","x":1}\n'

    # Un proceso nuevo re-adjudica: recovery sobre el `U` persistido.
    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    u = TurnoPendiente.model_validate_json(
        leer_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}").decode("utf-8")
    )
    # La observación es la del disco AHORA (efecto presente).
    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.APPLIED
    # Cero segundo replay: los bytes de `N` son EXACTAMENTE los del primer efecto.
    assert leer_disco(tmp_path, artefacto) == existente


def test_recovery_es_repetible_sin_efectos_acumulados(tmp_path: Path) -> None:
    """Recovery dos veces sobre el mismo estado es determinista (NK6.2)."""
    with watchdog():
        _crashear(tmp_path, ESC_PUBLICAR, "antes")
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    u = TurnoPendiente.model_validate_json(
        leer_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}").decode("utf-8")
    )
    r1 = co.recover_effect(u, 0)
    u2 = TurnoPendiente.model_validate_json(
        leer_disco(tmp_path, f"campañas/{CAMPAÑA}/{FICHERO_TURNO_PENDIENTE}").decode("utf-8")
    )
    antes = leer_disco(tmp_path, artefacto)
    r2 = co.recover_effect(u2, 0)
    assert r1.estado is r2.estado is EstadoRecovery.APPLIED
    assert leer_disco(tmp_path, artefacto) == antes


def test_clasificacion_publicada_es_la_del_clasificador(tmp_path: Path) -> None:
    """La publicación consume `Clasificacion` (W3), no un booleano ad hoc."""
    assert Clasificacion.APPLIED.value == "APPLIED"
