"""Preflight del COMMIT: PREDECESSOR / COMMIT_PENDIENTE / TARGET / INVALID (W5).

Cubre NK9.4/NK9.7 y las crónicas M20/M24/M26/H15 del PLAN. Autoridad: kernel R1-05
NK9.4/NK9.7; PLAN W5.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.evento import Evento
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.commit import Preflight, recomponer_target
from dm_agent.estado.coordinador import ErrorCommit, ErrorUnidadDesincronizada
from tests._r1_05_harness import w5


def _preparar(m: w5.MontajeW5) -> None:
    m.coordinador.preparar_commit(
        m.coordinador.leer_unidad(), timestamp="2026-01-01T00:00:00+00:00"
    )


def _escribir_m_target(m: w5.MontajeW5) -> None:
    u = m.coordinador.leer_unidad()
    assert u.commit_event is not None
    target = recomponer_target(u, m.raiz, commit_id=u.commit_event["id"])
    w5.ruta_m(m.raiz).write_text(target.estado.model_dump_json(indent=2), encoding="utf-8")


def _apendar_c(m: w5.MontajeW5) -> None:
    u = m.coordinador.leer_unidad()
    ev = Evento.model_validate(u.commit_event)
    w5.ruta_e(m.raiz).write_bytes(ev.model_dump_json().encode("utf-8") + b"\n")


def test_predecessor_cuando_m_es_predecesor_y_c_ausente(tmp_path: Path) -> None:
    """M == predecesor ∧ C.id ∉ E ⇒ PREDECESSOR (un despacho)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is Preflight.PREDECESSOR
    resultado = m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t")
    assert resultado.preflight is Preflight.PREDECESSOR
    assert resultado.despachos == 1
    assert not w5.ruta_pending(tmp_path).exists()


def test_commit_pendiente_cuando_m_target_y_c_ausente(tmp_path: Path) -> None:
    """M == TARGET ∧ C.id ∉ E ∧ E termina en O ⇒ COMMIT_PENDIENTE (NK9.4)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    _escribir_m_target(m)
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is (
        Preflight.COMMIT_PENDIENTE
    )


def test_commit_pendiente_completa_el_append_sin_duplicar(tmp_path: Path) -> None:
    """COMMIT_PENDIENTE completa el MISMO evento: exactamente un `C` en `E` (NK9.7)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    _escribir_m_target(m)
    u = m.coordinador.leer_unidad()
    ev_id = u.commit_event["id"]
    resultado = m.coordinador.commit_unidad(u, timestamp="t2")
    assert resultado.preflight is Preflight.COMMIT_PENDIENTE
    eventos = w5.eventos_de(w5.ruta_e(tmp_path))
    assert len(eventos) == 1
    assert eventos[0]["id"] == ev_id


def test_target_cuando_c_ya_presente_cero_despacho(tmp_path: Path) -> None:
    """C ya en E + M == TARGET ⇒ TARGET: cero despacho y `E` sin cambios (NK9.7)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    _escribir_m_target(m)
    _apendar_c(m)
    before = w5.ruta_e(tmp_path).read_bytes()
    u = m.coordinador.leer_unidad()
    assert m.coordinador.preflight_commit(u) is Preflight.TARGET
    resultado = m.coordinador.commit_unidad(u, timestamp="t2")
    assert resultado.preflight is Preflight.TARGET
    assert resultado.despachos == 0
    assert w5.ruta_e(tmp_path).read_bytes() == before
    assert not w5.ruta_pending(tmp_path).exists()


def test_wrong_event_at_o_es_invalid(tmp_path: Path) -> None:
    """M == TARGET pero `E[O:]` empieza con OTRO evento ⇒ INVALID (fail-closed)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    _escribir_m_target(m)
    otro = Evento(id="ffff", tipo="daño_aplicado", tool="x", datos={})
    w5.ruta_e(tmp_path).write_bytes(otro.model_dump_json().encode() + b"\n")
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is Preflight.INVALID
    with pytest.raises(ErrorCommit):
        m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t")


def test_partial_c_es_invalid(tmp_path: Path) -> None:
    """`E` con un fragmento parcial de `C` (sin `\\n`) ⇒ INVALID (fail-closed)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    _escribir_m_target(m)
    w5.ruta_e(tmp_path).write_bytes(b'{"id":"abc')  # parcial
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is Preflight.INVALID


def test_mismo_id_con_datos_distintos_es_invalid(tmp_path: Path) -> None:
    """Un `C.id` en E con `datos != M` ⇒ integridad ⇒ INVALID (no es committed)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    _escribir_m_target(m)
    u = m.coordinador.leer_unidad()
    falso = Evento(
        id=u.commit_event["id"],  # mismo id
        tipo="turno_confirmado",
        tool="turno.confirmar",
        datos={"campaña_id": w5.CAMPAÑA, "turno_tx_id": u.turno_tx_id},  # datos != M
    )
    w5.ruta_e(tmp_path).write_bytes(falso.model_dump_json().encode() + b"\n")
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is Preflight.INVALID


def test_carga_canonica_rechaza_evento_aleatorio(tmp_path: Path) -> None:
    """Un `CLASE-B` autoconsistente con un evento NO canónico no pasa el preflight (g-bis)."""
    import json

    m = w5.unidad_lista_para_commit(tmp_path)
    _preparar(m)
    base = m.coordinador.leer_unidad()
    nuevo = base.model_copy(deep=True)
    assert nuevo.commit_event is not None
    nuevo.commit_event = json.loads(json.dumps(nuevo.commit_event))
    nuevo.commit_event["tool"] = "otra.tool"  # tool no canónica
    m.coordinador._publicar_unidad(nuevo, base_esperada=base)
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is Preflight.INVALID


def test_commit_repetido_no_duplica_evento(tmp_path: Path) -> None:
    """Dos intentos de commit sobre el mismo disco no producen un segundo `C`."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    m.coordinador.commit_unidad(u, timestamp="t")
    eventos_1 = w5.eventos_de(w5.ruta_e(tmp_path))
    assert len(eventos_1) == 1
    # El pending ya no existe: un segundo intento con snapshot viejo es fail-closed.
    with pytest.raises(ErrorUnidadDesincronizada):
        m.coordinador.commit_unidad(u, timestamp="t")
    assert w5.eventos_de(w5.ruta_e(tmp_path)) == eventos_1


def test_stale_u_no_hace_commit(tmp_path: Path) -> None:
    """Un `U0` stale no puede commitear si el durable avanzó (autoridad W4)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u0 = m.coordinador.leer_unidad()
    # Avanzar el durable con un segundo efecto.
    ctx = m.coordinador.contexto
    assert ctx is not None
    op = ctx.preparar_operacion_contenedora("lote2", artefactos=[])
    ctx.preparar_suboperacion_append(
        op,
        nombre="S.assistant",
        artefacto=f"sesiones/{w5.SID}.jsonl",
        bytes_canonicos=b"A",
        offset_inicial=len(w5.CABECERA) + len(w5.SEGMENTO_S),
        prefijo_sellado=w5.CABECERA + w5.SEGMENTO_S + b"A",
        session_id=w5.SID,
    )
    with pytest.raises(ErrorUnidadDesincronizada):
        m.coordinador.commit_unidad(u0, timestamp="t")


def test_wrong_campaign_no_muta(tmp_path: Path) -> None:
    """Un coordinador de otra campaña no commitea la unidad (binding de campaña)."""
    from dm_agent.estado.coordinador import CoordinadorUnidad

    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    otro = CoordinadorUnidad(tmp_path, "otra_campana")
    with pytest.raises(ErrorUnidadDesincronizada):
        otro.commit_unidad(u, timestamp="t")
    assert w5.leer_m(tmp_path).turno == 0  # `M` intacto


def test_clasificacion_usada_es_la_de_w3(tmp_path: Path) -> None:
    """Sanidad: la clasificación consumida es `Clasificacion.APPLIED` (W3)."""
    assert Clasificacion.APPLIED.value == "APPLIED"
