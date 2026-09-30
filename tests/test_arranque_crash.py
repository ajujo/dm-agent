"""Crash tests REALES del arranque/bootstrap (R1-05 W11, NK11.3/NK14).

Convierten en test permanente el probe del closure review: `SIGKILL` de proceso real en
las ventanas load-bearing del bootstrap `CONTROL_BOOTSTRAP CLASE-A`; un **proceso 2**
converge con `RECUPERAR_BOOTSTRAP_CLASE_A` + proyección. Se aserta: 1 sesión, 1 unidad
lógica, 0 efecto/commit duplicado, `M` v2 y admisión posterior ADMITIDO.

El hijo real lo orquesta `scripts/r1_05/crash_harness.py` (fuera de `tests/**` por I-3);
el escenario vive en `scripts/r1_05/escenarios_w11.py`. Sin `subprocess` directo, sin `sleep`.

Autoridad: kernel NK11.3, NK13, NK14; PLAN W11 (`tests/test_arranque_crash.py`).
"""

from __future__ import annotations

import json
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from dm_agent.nucleo import arranque
from dm_agent.nucleo.arranque import EstadoAdmision
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    existe_en_disco,
    leer_disco,
)

CAMPAÑA = "campana_w11c"
ESC_CRASH = "escenarios_w11:crash_bootstrap"
ESC_RECUPERA = "escenarios_w11:startup_recupera_bootstrap"
ESC_PRODUCTIVO = "escenarios_w11:startup_productivo_recupera_bootstrap"

RUTA_M = f"campañas/{CAMPAÑA}/estado_partida.json"
RUTA_U = f"campañas/{CAMPAÑA}/turno_pendiente.json"
PUNTOS = ("pre_effect", "post_effect", "pre_commit")


@contextmanager
def watchdog(segundos: float = 30.0) -> Iterator[None]:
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


def _sesiones(storage: Path) -> list[str]:
    d = storage / "sesiones"
    return sorted(p.name for p in d.glob("*.jsonl")) if d.is_dir() else []


def _crashear(storage: Path, punto: str) -> None:
    with (
        watchdog(),
        arrancar_escenario(storage, ESC_CRASH, args={"campaña_id": CAMPAÑA, "punto": punto}) as esc,
    ):
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL, f"el hijo no murió por SIGKILL: rc={rc}"
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


def _recuperar(storage: Path) -> None:
    """Proceso 2 real: recovery + proyección, deja terminar normalmente."""
    with (
        watchdog(),
        arrancar_escenario(storage, ESC_RECUPERA, args={"campaña_id": CAMPAÑA}) as esc,
    ):
        assert esc.esperar_ready() is True
        esc.continuar()
        resultado = esc.recoger()
    assert resultado.estado is EstadoEscenario.NORMAL, resultado.stderr


def _arranque_productivo(storage: Path) -> None:
    """Proceso 2 PRODUCTIVO: `SesionInteractiva` real sobre el storage con bootstrap roto."""
    with (
        watchdog(),
        arrancar_escenario(storage, ESC_PRODUCTIVO, args={"campaña_id": CAMPAÑA}) as esc,
    ):
        assert esc.esperar_ready() is True
        esc.continuar()
        resultado = esc.recoger()
    assert resultado.estado is EstadoEscenario.NORMAL, resultado.stderr


@pytest.mark.parametrize("punto", PUNTOS)
def test_bootstrap_hardkill_converge_una_sesion(tmp_path: Path, punto: str) -> None:
    """SIGKILL en cada ventana del bootstrap ⇒ proceso 2 converge sin duplicar."""
    _crashear(tmp_path, punto)

    # Post-kill: la `U` del bootstrap sigue presente; M ausente (el commit no ocurrió).
    assert existe_en_disco(tmp_path, RUTA_U)
    assert not existe_en_disco(tmp_path, RUTA_M)

    _recuperar(tmp_path)

    # Convergencia exactamente-una-vez.
    m = json.loads(leer_disco(tmp_path, RUTA_M).decode("utf-8"))
    assert m["version_schema"] == 2
    assert m["sesion_id"] is not None
    assert not existe_en_disco(tmp_path, RUTA_U)
    assert _sesiones(tmp_path) == [f"{m['sesion_id']}.jsonl"]
    assert arranque.admitir_unidad(tmp_path, CAMPAÑA).estado is EstadoAdmision.ADMITIDO


@pytest.mark.parametrize("punto", PUNTOS)
def test_bootstrap_recovery_idempotente(tmp_path: Path, punto: str) -> None:
    """Tras recuperar, un tercer arranque no vuelve a bootstrapear ni duplica estado."""
    _crashear(tmp_path, punto)
    _recuperar(tmp_path)
    m_antes = leer_disco(tmp_path, RUTA_M)
    sesiones = _sesiones(tmp_path)
    _recuperar(tmp_path)  # sin pending: no-op
    assert leer_disco(tmp_path, RUTA_M) == m_antes
    assert _sesiones(tmp_path) == sesiones


@pytest.mark.parametrize("punto", PUNTOS)
def test_bootstrap_hardkill_recupera_por_arranque_productivo(tmp_path: Path, punto: str) -> None:
    """SIGKILL en cada ventana ⇒ el arranque PRODUCTIVO (`SesionInteractiva`) recupera el
    `CONTROL_BOOTSTRAP` interrumpido antes de aceptar turno (repro F3 de la micro-closure).

    El test anterior prueba la primitiva; este prueba el **borde productivo**. En el estado
    roto, `TurnoDurable.disponible()` es False (M ausente) y el producto dejaba la `U` viva.
    """
    _crashear(tmp_path, punto)
    assert existe_en_disco(tmp_path, RUTA_U)
    assert not existe_en_disco(tmp_path, RUTA_M)

    _arranque_productivo(tmp_path)

    m = json.loads(leer_disco(tmp_path, RUTA_M).decode("utf-8"))
    assert m["version_schema"] == 2
    assert m["sesion_id"] is not None
    assert not existe_en_disco(tmp_path, RUTA_U)
    assert _sesiones(tmp_path) == [f"{m['sesion_id']}.jsonl"]
    assert arranque.admitir_unidad(tmp_path, CAMPAÑA).estado is EstadoAdmision.ADMITIDO


@pytest.mark.parametrize("punto", PUNTOS)
def test_bootstrap_hardkill_productivo_tercer_arranque_idempotente(
    tmp_path: Path, punto: str
) -> None:
    """Tras recuperar por el borde productivo, un tercer arranque productivo no escribe."""
    _crashear(tmp_path, punto)
    _arranque_productivo(tmp_path)
    m_antes = leer_disco(tmp_path, RUTA_M)
    sesiones = _sesiones(tmp_path)
    _arranque_productivo(tmp_path)
    assert leer_disco(tmp_path, RUTA_M) == m_antes
    assert _sesiones(tmp_path) == sesiones
    assert arranque.admitir_unidad(tmp_path, CAMPAÑA).estado is EstadoAdmision.ADMITIDO
