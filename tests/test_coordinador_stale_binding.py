"""Regresiones de durabilidad del coordinador W4 — stale snapshot, binding, resurrección.

Cierra C-W4-01/02/03/M-W4-01: el `u` del llamador es una **expectativa**, no la autoridad;
la autoridad es `turno_pendiente.json`. Un snapshot stale no puede publicar, borrar ni
resucitar estado durable. Toda mutación exige binding de campaña y `turno_tx_id`, e
igualdad canónica completa.

Autoridad: kernel R1-05 NK3/NK7.3/NK13/NK1.5-ter; modelo S1 (`transicion.py:31-33`).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.unidad import TurnoPendiente, serializar_turno_pendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    ErrorCardinalidadUnidad,
    ErrorProductorUnidad,
    ErrorProgramacionUnidad,
    ErrorUnidadDesincronizada,
    Llamador,
)

CAMPAÑA = "campana_stale"
SID = "sesion-stale"
CABECERA = b'{"tipo":"sesion","campa\xc3\xb1a_id":"campana_stale","timestamp":"t"}\n'


def _pending_path(tmp: Path) -> Path:
    return tmp / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE


def _bytes(tmp: Path) -> bytes:
    return _pending_path(tmp).read_bytes()


def _co(tmp: Path, tipo: str = "NORMAL", *, ejecutor_replay=None) -> CoordinadorUnidad:
    d = tmp / "campañas" / CAMPAÑA
    (d / "narrativa").mkdir(parents=True, exist_ok=True)
    (d / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (tmp / "sesiones").mkdir(parents=True, exist_ok=True)
    (tmp / "sesiones" / f"{SID}.jsonl").write_bytes(CABECERA)
    co = CoordinadorUnidad(tmp, CAMPAÑA, ejecutor_replay=ejecutor_replay)
    co.begin_unidad(
        tipo, sesion_predecesora_id=SID, sesion_objetivo_id=SID, llamador=Llamador.EXTERNO
    )
    return co


def _inscribir_append(co: CoordinadorUnidad, seg: bytes, offset: int = len(CABECERA)) -> int:
    ctx = co.contexto
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    sub = ctx.preparar_suboperacion_append(
        op,
        nombre="S.user",
        artefacto=f"sesiones/{SID}.jsonl",
        bytes_canonicos=seg,
        offset_inicial=offset,
        prefijo_sellado=CABECERA + seg,
        session_id=SID,
    )
    u = co.leer_unidad()
    return next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)


# --------------------------------------------------------------------------- #
# S1 — publicar stale pierde un efecto nuevo (C-W4-01)
# --------------------------------------------------------------------------- #


def test_publicar_stale_no_pierde_efecto_nuevo(tmp_path: Path) -> None:
    """`publicar_efecto_aplicado(U0_stale, …)` con disco U1 ⇒ conflicto, U1 intacto."""
    co = _co(tmp_path)
    seg1 = b'{"u":"uno"}\n'
    seq1 = _inscribir_append(co, seg1)
    U0 = co.leer_unidad()  # snapshot que B conserva
    seg2 = b'{"u":"dos"}\n'
    _inscribir_append(co, seg2, offset=len(CABECERA) + len(seg1))  # U1 tiene 2 efectos
    U1_bytes = _bytes(tmp_path)
    assert len(json.loads(U1_bytes)["suboperaciones"]) == 2
    # El efecto físico del primero existe.
    (tmp_path / f"sesiones/{SID}.jsonl").write_bytes(CABECERA + seg1)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(U0, seq1, Clasificacion.APPLIED)
    # Disco byte-for-byte intacto: el efecto nuevo NO desapareció.
    assert _bytes(tmp_path) == U1_bytes
    assert len(json.loads(_bytes(tmp_path))["suboperaciones"]) == 2


# --------------------------------------------------------------------------- #
# S2 — preparar stale no duplica/pierde effect_seq
# --------------------------------------------------------------------------- #


def test_preparar_stale_no_duplica_effect_seq(tmp_path: Path) -> None:
    """Dos preparaciones secuenciales producen effect_seq contiguos sin colisión."""
    co = _co(tmp_path)
    ctx = co.contexto
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    ctx.preparar_suboperacion_append(
        op,
        nombre="a0",
        artefacto=f"sesiones/{SID}.jsonl",
        bytes_canonicos=b"x",
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + b"x",
        session_id=SID,
    )
    ctx.preparar_suboperacion_append(
        op,
        nombre="a1",
        artefacto=f"sesiones/{SID}.jsonl",
        bytes_canonicos=b"y",
        offset_inicial=len(CABECERA) + 1,
        prefijo_sellado=CABECERA + b"xy",
        session_id=SID,
    )
    u = co.leer_unidad()
    assert [s.efecto.effect_seq for s in u.suboperaciones] == [0, 1]
    assert u.effects_enrolled == 2


# --------------------------------------------------------------------------- #
# S3 — recover stale no actúa sobre snapshot viejo
# --------------------------------------------------------------------------- #


def test_recover_stale_no_sobrescribe_durable_nuevo(tmp_path: Path) -> None:
    """`recover_effect(U0_stale)` con disco U1 ⇒ conflicto, sin escrituras."""
    co = _co(tmp_path)
    seg1 = b'{"u":"uno"}\n'
    seq1 = _inscribir_append(co, seg1)
    U0 = co.leer_unidad()
    _inscribir_append(co, b'{"u":"dos"}\n', offset=len(CABECERA) + len(seg1))
    U1_bytes = _bytes(tmp_path)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.recover_effect(U0, seq1)
    assert _bytes(tmp_path) == U1_bytes


# --------------------------------------------------------------------------- #
# S4 — clean_abort stale no borra U vigente (C-W4-02)
# --------------------------------------------------------------------------- #


def test_clean_abort_stale_no_borra_u_vigente(tmp_path: Path) -> None:
    """`clean_abort(U0)` con disco U1 (nuevo efecto) ⇒ conflicto, U1 permanece."""
    co = _co(tmp_path, tipo="TOOL")
    U0 = co.leer_unidad()  # elegible: sin efectos
    ctx = co.contexto
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    ctx.preparar_suboperacion_append(
        op,
        nombre="a",
        artefacto=f"sesiones/{SID}.jsonl",
        bytes_canonicos=b"z\n",
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + b"z\n",
        session_id=SID,
    )
    U1_bytes = _bytes(tmp_path)
    assert len(json.loads(U1_bytes)["suboperaciones"]) == 1
    with pytest.raises(ErrorUnidadDesincronizada):
        co.clean_abort(U0)
    assert _bytes(tmp_path) == U1_bytes  # evidencia vigente NO borrada


def test_recover_residuo_stale_no_borra(tmp_path: Path) -> None:
    """La cadena recover→residuo→clean-abort tampoco borra un durable más nuevo."""

    co = _co(tmp_path, tipo="TOOL")
    U0 = co.leer_unidad()
    ctx = co.contexto
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    ctx.preparar_suboperacion_append(
        op,
        nombre="a",
        artefacto=f"sesiones/{SID}.jsonl",
        bytes_canonicos=b"z\n",
        offset_inicial=len(CABECERA),
        prefijo_sellado=CABECERA + b"z\n",
        session_id=SID,
    )
    U1_bytes = _bytes(tmp_path)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.recover_effect(U0, 0)
    assert _bytes(tmp_path) == U1_bytes


# --------------------------------------------------------------------------- #
# S5 — pending eliminado + update ⇒ no resurrección (C-W4-01/E)
# --------------------------------------------------------------------------- #


def test_update_tras_pending_eliminado_no_resucita(tmp_path: Path) -> None:
    """Con el pending eliminado, publicar/recover/marcar/preparar ⇒ fail-closed, sin recrear."""
    co = _co(tmp_path)
    seg = b'{"u":"uno"}\n'
    seq = _inscribir_append(co, seg)
    U_stale = co.leer_unidad()
    (tmp_path / f"sesiones/{SID}.jsonl").write_bytes(CABECERA + seg)
    _pending_path(tmp_path).unlink()
    assert not _pending_path(tmp_path).exists()
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(U_stale, seq, Clasificacion.APPLIED)
    assert not _pending_path(tmp_path).exists()  # NO resucitó
    with pytest.raises(ErrorUnidadDesincronizada):
        co.recover_effect(U_stale, seq)
    assert not _pending_path(tmp_path).exists()
    with pytest.raises(ErrorUnidadDesincronizada):
        co.clean_abort(U_stale)
    assert not _pending_path(tmp_path).exists()


def test_preparar_tras_pending_eliminado_no_resucita(tmp_path: Path) -> None:
    """Un productor con el pending eliminado no lo recrea (fail-closed)."""
    co = _co(tmp_path)
    ctx = co.contexto
    _pending_path(tmp_path).unlink()
    with pytest.raises((FileNotFoundError, ErrorUnidadDesincronizada)):
        ctx.preparar_operacion_contenedora("lote", artefactos=[])
    assert not _pending_path(tmp_path).exists()


# --------------------------------------------------------------------------- #
# S6 — tx mismatch en todas las mutaciones
# --------------------------------------------------------------------------- #


def test_tx_mismatch_publicar_recover_clean(tmp_path: Path) -> None:
    """Un `u` con tx distinta de la vigente ⇒ fail-closed en toda mutación."""
    co = _co(tmp_path)
    seg = b'{"u":"uno"}\n'
    seq = _inscribir_append(co, seg)
    (tmp_path / f"sesiones/{SID}.jsonl").write_bytes(CABECERA + seg)
    u = co.leer_unidad()
    u_otra = u.model_copy(deep=True)
    u_otra.turno_tx_id = "tx_ajena"
    U_bytes = _bytes(tmp_path)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(u_otra, seq, Clasificacion.APPLIED)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.recover_effect(u_otra, seq)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.clean_abort(u_otra)
    assert _bytes(tmp_path) == U_bytes


# --------------------------------------------------------------------------- #
# S7 — marcar(APPLIED) prohibido (C-W4-03)
# --------------------------------------------------------------------------- #


def test_marcar_applied_prohibido(tmp_path: Path) -> None:
    """`marcar(…, "APPLIED")` se rechaza: APPLIED solo por `publicar_efecto_aplicado`."""
    co = _co(tmp_path)
    seg = b'{"u":"uno"}\n'
    _inscribir_append(co, seg)
    u = co.leer_unidad()
    identidad = u.suboperaciones[0].efecto.replay_envelope.identidad
    antes = _bytes(tmp_path)
    with pytest.raises(ErrorProductorUnidad):
        co.contexto.marcar(identidad, "APPLIED")
    assert _bytes(tmp_path) == antes
    assert json.loads(_bytes(tmp_path))["suboperaciones"][0]["efecto"]["estado"] == "INTENT"


def test_marcar_undecidable_prohibido(tmp_path: Path) -> None:
    """`marcar(…, "UNDECIDABLE")` se rechaza (desenlace fail-closed de la adjudicación)."""
    co = _co(tmp_path)
    _inscribir_append(co, b'{"u":"uno"}\n')
    u = co.leer_unidad()
    identidad = u.suboperaciones[0].efecto.replay_envelope.identidad
    with pytest.raises(ErrorProductorUnidad):
        co.contexto.marcar(identidad, "UNDECIDABLE")


# --------------------------------------------------------------------------- #
# JOIN binding (M-W4-01)
# --------------------------------------------------------------------------- #


def test_join_interno_con_tx_correcta(tmp_path: Path) -> None:
    """INTERNO + tx esperada == vigente ⇒ JOIN."""
    co = _co(tmp_path)
    tx1 = co.leer_unidad().turno_tx_id
    tx2 = co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        llamador=Llamador.INTERNO,
        turno_tx_id_esperado=tx1,
    )
    assert tx2 == tx1


def test_join_interno_con_tx_ajena_rechazado(tmp_path: Path) -> None:
    """INTERNO + tx esperada ≠ vigente ⇒ ErrorProgramacionUnidad (RECHAZO_IDENTIDAD)."""
    co = _co(tmp_path)
    with pytest.raises(ErrorProgramacionUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id=SID,
            sesion_objetivo_id=SID,
            llamador=Llamador.INTERNO,
            turno_tx_id_esperado="tx_ajena",
        )


def test_join_interno_sin_binding_rechazado(tmp_path: Path) -> None:
    """INTERNO sin `turno_tx_id_esperado` ⇒ ErrorProgramacionUnidad."""
    co = _co(tmp_path)
    with pytest.raises(ErrorProgramacionUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id=SID,
            sesion_objetivo_id=SID,
            llamador=Llamador.INTERNO,
        )


def test_join_interno_sin_pending_error(tmp_path: Path) -> None:
    """Sin pending, INTERNO con tx esperada ⇒ ErrorProgramacionUnidad."""
    d = tmp_path / "campañas" / CAMPAÑA
    d.mkdir(parents=True, exist_ok=True)
    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    with pytest.raises(ErrorProgramacionUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id=SID,
            sesion_objetivo_id=SID,
            llamador=Llamador.INTERNO,
            turno_tx_id_esperado="tx_x",
        )


def test_externo_con_pending_cardinalidad(tmp_path: Path) -> None:
    """EXTERNO con pending presente ⇒ ErrorCardinalidadUnidad."""
    co = _co(tmp_path)
    with pytest.raises(ErrorCardinalidadUnidad):
        co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id=SID,
            sesion_objetivo_id=SID,
            llamador=Llamador.EXTERNO,
        )


# --------------------------------------------------------------------------- #
# Post-replace EIO + reintento con OLD esperado (scope §26)
# --------------------------------------------------------------------------- #


def test_post_replace_eio_reintento_old_no_sobrescribe(tmp_path: Path) -> None:
    """Tras `replace` OK + `fsync(dir)` EIO, el NEW queda visible; reintentar con OLD ⇒ conflicto."""
    from tests._r1_05_harness.faults import FalloInyectado, fallar_en

    co = _co(tmp_path)
    seg = b'{"u":"uno"}\n'
    seq = _inscribir_append(co, seg)
    (tmp_path / f"sesiones/{SID}.jsonl").write_bytes(CABECERA + seg)
    u_old = co.leer_unidad()
    with (
        fallar_en("fsync", ocurrencia=2, excepcion=FalloInyectado),
        pytest.raises(FalloInyectado),
    ):
        co.publicar_efecto_aplicado(u_old, seq, Clasificacion.APPLIED)
    # NEW visible: el estado durable ya es APPLIED.
    assert json.loads(_bytes(tmp_path))["suboperaciones"][0]["efecto"]["estado"] == "APPLIED"
    U_new = _bytes(tmp_path)
    # Reintentar con el OLD esperado ⇒ mismatch ⇒ no sobrescribe.
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(u_old, seq, Clasificacion.APPLIED)
    assert _bytes(tmp_path) == U_new


def test_clean_abort_post_unlink_eio_no_resucita(tmp_path: Path) -> None:
    """unlink OK + fsync(dir) EIO ⇒ pending ausente; una llamada con U viejo no lo recrea."""
    from tests._r1_05_harness.faults import FalloInyectado, fallar_en

    co = _co(tmp_path, tipo="TOOL")
    u = co.leer_unidad()
    with (
        fallar_en("fsync", ocurrencia=1, excepcion=FalloInyectado),
        pytest.raises(FalloInyectado),
    ):
        co.clean_abort(u)
    assert not _pending_path(tmp_path).exists()
    with pytest.raises(ErrorUnidadDesincronizada):
        co.clean_abort(u)
    assert not _pending_path(tmp_path).exists()


# --------------------------------------------------------------------------- #
# Corrupción del current ⇒ fail-closed, no sobrescribe (scope §25)
# --------------------------------------------------------------------------- #


def test_current_corrupto_fail_closed(tmp_path: Path) -> None:
    """Un pending corrupto no se trata como «diferente»: fail-closed, sin sobrescribir."""
    co = _co(tmp_path)
    seg = b'{"u":"uno"}\n'
    seq = _inscribir_append(co, seg)
    u = co.leer_unidad()
    corrupto = b"{ not json"
    _pending_path(tmp_path).write_bytes(corrupto)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    assert _bytes(tmp_path) == corrupto  # no se sobrescribe


# --------------------------------------------------------------------------- #
# Snapshot completo: cambio de frontera/estado también detecta divergencia
# --------------------------------------------------------------------------- #


def test_divergencia_canonica_detecta_cualquier_campo(tmp_path: Path) -> None:
    """La igualdad canónica detecta cambios en cualquier campo load-bearing."""
    co = _co(tmp_path)
    seg = b'{"u":"uno"}\n'
    seq = _inscribir_append(co, seg)
    u = co.leer_unidad()
    u_alterado = u.model_copy(deep=True)
    from dm_agent.esquemas.unidad import FaseEjecucion

    u_alterado.fase_ejecucion = FaseEjecucion.PRODUCIENDO  # campo load-bearing distinto
    (tmp_path / f"sesiones/{SID}.jsonl").write_bytes(CABECERA + seg)
    with pytest.raises(ErrorUnidadDesincronizada):
        co.publicar_efecto_aplicado(u_alterado, seq, Clasificacion.APPLIED)
    # Y una U canónica equivalente SÍ publica.
    publicado = co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    assert str(publicado.suboperaciones[0].efecto.estado) == "APPLIED"


def test_serializacion_canonica_es_la_usada(tmp_path: Path) -> None:
    """Sanity: la comparación usa `serializar_turno_pendiente` (round-trip lossless)."""
    co = _co(tmp_path)
    _inscribir_append(co, b'{"u":"uno"}\n')
    u = co.leer_unidad()
    s = serializar_turno_pendiente(u)
    assert TurnoPendiente.model_validate(s) == u
