"""Crash boundaries de los productores W6 (S/N/E/CREATE) — vía harness W0b.

Demuestra, con procesos reales y ``SIGKILL``, las ventanas de NK14 para cada
familia: no hay efecto sin INTENT durable; un INTENT sin efecto es `NOT_APPLIED`
replayable; un efecto físico sin publicación se recupera `APPLIED` sin repetir; y
una publicación `APPLIED` completa no re-ejecuta. **Sin** ``subprocess`` directo
(el harness vive bajo ``scripts/``).

Autoridad: kernel R1-05 NK6.1/NK6.2/NK7.3/NK11.4-ter/NK14; PLAN §W6.
"""

from __future__ import annotations

import json
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.coordinador import CoordinadorUnidad, EjecutorReplayReal, EstadoRecovery
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
    existe_en_disco,
    leer_disco,
)
from tests._r1_05_harness import w6

CAMPAÑA = "campana_w6c"
MODULO = "escenarios_producers_w6"


@dataclass(frozen=True)
class Stream:
    nombre: str
    escenario: str
    artefacto: str
    inicial: bytes


STREAMS = (
    Stream("S", f"{MODULO}:crash_s", "sesiones/sesion-w6c.jsonl", b'{"tipo":"sesion","x":1}\n'),
    Stream(
        "N",
        f"{MODULO}:crash_n",
        "campañas/campana_w6c/narrativa/entradas.jsonl",
        b"",
    ),
    Stream("E", f"{MODULO}:crash_e", "campañas/campana_w6c/eventos.jsonl", b""),
    Stream("CREATE", f"{MODULO}:crash_create", "sesiones/sesion-w6c-nueva.jsonl", b""),
)


@contextmanager
def watchdog(segundos: float = 25.0) -> Iterator[None]:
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


def _crashear(storage: Path, escenario: str, punto: str) -> None:
    with arrancar_escenario(storage, escenario, args={}, crash_point=punto) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


def _ruta_pending(storage: Path) -> Path:
    return storage / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE


def _leer_pending(storage: Path) -> TurnoPendiente:
    return TurnoPendiente.model_validate_json(_ruta_pending(storage).read_text(encoding="utf-8"))


def _leer_artefacto(storage: Path, artefacto: str) -> bytes:
    if existe_en_disco(storage, artefacto):
        return leer_disco(storage, artefacto)
    return b""


def _efecto(pending: TurnoPendiente):
    for dueno in list(pending.operaciones) + list(pending.suboperaciones):
        if dueno.efecto is not None:
            return dueno.efecto
    return None


# --------------------------------------------------------------------------- #
# P0 / P1 — antes y después del INTENT durable
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("stream", STREAMS, ids=[s.nombre for s in STREAMS])
def test_crash_intent_antes_no_hay_efecto(tmp_path: Path, stream: Stream) -> None:
    """Corte antes de publicar el INTENT ⇒ no hay efecto durable (P0)."""
    with watchdog():
        _crashear(tmp_path, stream.escenario, "intent_antes")
    pending = _leer_pending(tmp_path)
    assert pending.effects_enrolled == 0
    assert _efecto(pending) is None
    assert _leer_artefacto(tmp_path, stream.artefacto) == stream.inicial


@pytest.mark.parametrize("stream", STREAMS, ids=[s.nombre for s in STREAMS])
def test_crash_intent_despues_es_replayable(tmp_path: Path, stream: Stream) -> None:
    """INTENT durable sin efecto ⇒ `NOT_APPLIED`; recovery replaya exacto (P1)."""
    with watchdog():
        _crashear(tmp_path, stream.escenario, "intent_despues")
    pending = _leer_pending(tmp_path)
    efecto = _efecto(pending)
    assert efecto is not None and str(efecto.estado) == "INTENT"
    assert _leer_artefacto(tmp_path, stream.artefacto) == stream.inicial
    # Proceso nuevo: recovery replaya el sobre sellado.
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    resultado = co.recover_effect(pending, efecto.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    tras = _leer_artefacto(tmp_path, stream.artefacto)
    assert tras != stream.inicial
    # Segunda recovery: no duplica.
    co.recover_effect(co.leer_unidad(), efecto.effect_seq)
    assert _leer_artefacto(tmp_path, stream.artefacto) == tras


# --------------------------------------------------------------------------- #
# P2 — efecto físico sin publicación APPLIED
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("stream", STREAMS, ids=[s.nombre for s in STREAMS])
def test_crash_efecto_antes_recovery_no_duplica(tmp_path: Path, stream: Stream) -> None:
    """Efecto físico ya escrito, `U` sin `APPLIED` ⇒ recovery `APPLIED` sin repetir (P2)."""
    with watchdog():
        _crashear(tmp_path, stream.escenario, "efecto_antes")
    pending = _leer_pending(tmp_path)
    efecto = _efecto(pending)
    assert efecto is not None and str(efecto.estado) == "INTENT"
    fisico = _leer_artefacto(tmp_path, stream.artefacto)
    assert fisico != stream.inicial
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    resultado = co.recover_effect(pending, efecto.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert _leer_artefacto(tmp_path, stream.artefacto) == fisico  # cero segundo efecto
    # El estado durable quedó APPLIED (la frontera se publicó junto).
    assert str(_efecto(co.leer_unidad()).estado) == "APPLIED"


# --------------------------------------------------------------------------- #
# P4 — publicación APPLIED completa
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("stream", STREAMS, ids=[s.nombre for s in STREAMS])
def test_crash_efecto_despues_retry_no_reejecuta(tmp_path: Path, stream: Stream) -> None:
    """Publicación `APPLIED` durable ⇒ retry no re-ejecuta (P4)."""
    with watchdog():
        _crashear(tmp_path, stream.escenario, "efecto_despues")
    pending = _leer_pending(tmp_path)
    efecto = _efecto(pending)
    assert efecto is not None and str(efecto.estado) == "APPLIED"
    fisico = _leer_artefacto(tmp_path, stream.artefacto)
    assert fisico != stream.inicial
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    resultado = co.recover_effect(pending, efecto.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert resultado.escrituras == 0  # ya APPLIED: cero re-escritura
    assert _leer_artefacto(tmp_path, stream.artefacto) == fisico


# --------------------------------------------------------------------------- #
# CREATE: la frontera objetivo queda coherente tras recuperar
# --------------------------------------------------------------------------- #


def test_crash_create_recupera_frontier_objetivo(tmp_path: Path) -> None:
    """`CREATE` recuperado publica `APPLIED` + `ConfirmedPrefix` en la misma escritura."""
    with watchdog():
        _crashear(tmp_path, f"{MODULO}:crash_create", "intent_despues")
    pending = _leer_pending(tmp_path)
    efecto = _efecto(pending)
    assert efecto is not None
    assert pending.sesion_objetivo_frontier is None  # antes de crear: ausencia legal
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    co.recover_effect(pending, efecto.effect_seq)
    publicada = co.leer_unidad()
    assert publicada.sesion_objetivo_frontier is not None
    cabecera = leer_disco(tmp_path, "sesiones/sesion-w6c-nueva.jsonl")
    assert publicada.sesion_objetivo_frontier.byte_offset == len(cabecera)
    assert (
        publicada.sesion_objetivo_frontier.prefix_sha256
        == __import__("hashlib").sha256(cabecera).hexdigest()
    )


def test_pending_sigue_siendo_clase_a_sin_commit(tmp_path: Path) -> None:
    """En todos los cortes el `U` sigue `CLASE-A`: W6 no emite commit ni `M`."""
    with watchdog():
        _crashear(tmp_path, f"{MODULO}:crash_s", "efecto_antes")
    crudo = json.loads(_ruta_pending(tmp_path).read_text(encoding="utf-8"))
    assert "commit_event" not in crudo
    assert "commit_target_sha256" not in crudo


# --------------------------------------------------------------------------- #
# Writer aplica + lanza (in-process): recovery no repite el efecto
# --------------------------------------------------------------------------- #


def _aplicar_y_lanzar(monkeypatch, objetivo, nombre: str):
    """Envuelve `objetivo.<nombre>` para llamar al real y despues lanzar."""
    original = getattr(objetivo, nombre)

    def envuelto(self, *args, **kwargs):
        original(self, *args, **kwargs)
        raise RuntimeError("writer aplica y luego lanza (W6)")

    monkeypatch.setattr(objetivo, nombre, envuelto)


def test_writer_aplica_y_lanza_s_recovery_no_duplica(tmp_path: Path, monkeypatch) -> None:
    """S: el writer escribe y lanza; el pending queda y recovery da APPLIED sin repetir."""
    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path)
    preparado = co.preparar_s_user("hola", timestamp=w6.TIMESTAMP)
    from dm_agent.persistencia.sesion import Sesion

    _aplicar_y_lanzar(monkeypatch, Sesion, "escribir_bytes_exactos")
    with pytest.raises(RuntimeError):
        co.ejecutar_efecto(preparado)
    assert w6.efecto(co, preparado).estado == "INTENT"
    fisico = w6.ruta_s(tmp_path).read_bytes()
    monkeypatch.undo()
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert w6.ruta_s(tmp_path).read_bytes() == fisico


def test_writer_aplica_y_lanza_n_recovery_no_duplica(tmp_path: Path, monkeypatch) -> None:
    """N: identico sobre `GestorMemoriaNarrativa.escribir_bytes_entrada`."""
    from dm_agent.esquemas.narrativa import EntradaNarrativa
    from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path)
    preparado = co.preparar_n(
        EntradaNarrativa(
            id="n1",
            timestamp=w6.TIMESTAMP,
            campaña_id=w6.CAMPAÑA,
            tipo="nota",
            contenido="x",
        )
    )
    _aplicar_y_lanzar(monkeypatch, GestorMemoriaNarrativa, "escribir_bytes_entrada")
    with pytest.raises(RuntimeError):
        co.ejecutar_efecto(preparado)
    assert w6.efecto(co, preparado).estado == "INTENT"
    fisico = w6.ruta_n(tmp_path).read_bytes()
    monkeypatch.undo()
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert w6.ruta_n(tmp_path).read_bytes() == fisico


def test_writer_aplica_y_lanza_e_recovery_no_duplica(tmp_path: Path, monkeypatch) -> None:
    """E: identico sobre `RegistroEventosEstado.escribir_bytes_evento`."""
    from dm_agent.estado.eventos import RegistroEventosEstado

    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path)
    preparado = co.preparar_evento([w6.evento("ev1")])
    _aplicar_y_lanzar(monkeypatch, RegistroEventosEstado, "escribir_bytes_evento")
    with pytest.raises(RuntimeError):
        co.ejecutar_efecto(preparado)
    assert w6.efecto(co, preparado).estado == "INTENT"
    fisico = w6.ruta_e(tmp_path).read_bytes()
    monkeypatch.undo()
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert w6.ruta_e(tmp_path).read_bytes() == fisico


def test_writer_aplica_y_lanza_create_recovery_no_duplica(tmp_path: Path, monkeypatch) -> None:
    """CREATE: identico sobre `Sesion.crear_estricta`."""
    from dm_agent.persistencia.sesion import Sesion

    w6.montar_campaña(tmp_path)
    co = w6.abrir(
        tmp_path,
        "CONTROL_NUEVA",
        sesion_predecesora_id=w6.SID,
        sesion_objetivo_id="sesion-nueva",
    )
    preparado = co.preparar_create(
        ruta="sesiones/sesion-nueva.jsonl", id_esperado="sesion-nueva", timestamp=w6.TIMESTAMP
    )
    _aplicar_y_lanzar(monkeypatch, Sesion, "crear_estricta")
    with pytest.raises(RuntimeError):
        co.ejecutar_efecto(preparado)
    assert w6.efecto(co, preparado).estado == "INTENT"
    ruta_nueva = tmp_path / "sesiones" / "sesion-nueva.jsonl"
    fisico = ruta_nueva.read_bytes()
    monkeypatch.undo()
    resultado = co.recover_effect(co.leer_unidad(), preparado.effect_seq)
    assert resultado.estado is EstadoRecovery.APPLIED
    assert ruta_nueva.read_bytes() == fisico
