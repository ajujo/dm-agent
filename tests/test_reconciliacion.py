"""Reconciliación de una unidad existente (NK10.2): J1-J6, idempotencia (W5).

Autoridad: kernel R1-05 NK10.1/NK10.2; PLAN W5 (`tests/test_reconciliacion.py`).
"""

from __future__ import annotations

import json
from pathlib import Path

from dm_agent.esquemas.unidad import FaseEjecucion
from dm_agent.estado.reconciliacion import (
    DesenlaceReconciliacion,
    reconciliar_unidad_existente,
)
from tests._r1_05_harness import w5


def test_j1_reconcilia_unidad_que_cerro_su_efecto(tmp_path: Path) -> None:
    """J1: unidad con efecto APPLIED + fase COMPLETA ⇒ RECONCILIADO por el commit canónico."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    r = reconciliar_unidad_existente(m.coordinador, u, timestamp="2026-01-01T00:00:00+00:00")
    assert r.desenlace is DesenlaceReconciliacion.RECONCILIADO, r.motivo
    assert not w5.ruta_pending(tmp_path).exists()
    assert w5.leer_m(tmp_path).evento_confirmado_id is not None


def test_j2_rechaza_legado_m_v1(tmp_path: Path) -> None:
    """J2/pre-B: un `M` que no es v2 se rechaza (legado ⇒ R1-06)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    # Escribir un `M` v1 a mano (fronteras null, version_schema 1 no valida el esquema v2).
    crudo = json.loads(w5.ruta_m(tmp_path).read_text(encoding="utf-8"))
    crudo["version_schema"] = 1
    crudo.pop("sesion_bytes_confirmados", None)
    w5.ruta_m(tmp_path).write_text(json.dumps(crudo), encoding="utf-8")
    r = reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    assert r.desenlace is DesenlaceReconciliacion.RECHAZADO


def test_j3_idempotente_rechaza_ya_reconciliado(tmp_path: Path) -> None:
    """J3: una segunda invocación sobre un `M` ya reconciliado ⇒ RECHAZADO, cero escrituras."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    r1 = reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    assert r1.desenlace is DesenlaceReconciliacion.RECONCILIADO
    # Ya no hay `U`: la segunda invocación es RECHAZADO(sin_unidad).
    r2 = reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    assert r2.desenlace is DesenlaceReconciliacion.RECHAZADO


def test_pre_a_sin_unidad_rechaza(tmp_path: Path) -> None:
    """pre-A: sin `U` ⇒ RECHAZADO(sin_unidad)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    w5.ruta_pending(tmp_path).unlink()  # eliminar la `U` a mano
    r = reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    assert r.desenlace is DesenlaceReconciliacion.RECHAZADO
    assert "sin_unidad" in r.motivo


def test_reconciliation_owned_writes_cero(tmp_path: Path) -> None:
    """`RECONCILIATION-OWNED WRITES = 0`: sin `N` propio, sin evento de recovery (NK10.2)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    n_antes = (tmp_path / w5.RUTA_N).read_bytes()
    u = m.coordinador.leer_unidad()
    reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    n_despues = (tmp_path / w5.RUTA_N).read_bytes()
    assert n_antes == n_despues  # `N` sin escritura propia de la reconciliación
    eventos = w5.eventos_de(w5.ruta_e(tmp_path))
    # El único evento es el commit canónico: no hay evento de recovery.
    assert len(eventos) == 1
    assert eventos[0]["tipo"] in ("turno_confirmado", "sesion_activada", "estado_inicializado")


def test_commit_canonico_de_la_clase(tmp_path: Path) -> None:
    """La reconciliación usa el MISMO `commit_event` canónico de su clase (NK10.2 paso 9)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    eventos = w5.eventos_de(w5.ruta_e(tmp_path))
    assert eventos[0]["tool"] == "turno.confirmar"
    assert eventos[0]["tipo"] == "turno_confirmado"  # NORMAL
    assert eventos[0]["id"] == w5.leer_m(tmp_path).evento_confirmado_id


def test_j6_commit_event_empieza_en_o_con_datos_igual_m(tmp_path: Path) -> None:
    """J6: tras el COMMIT, `C` empieza en `M.eventos_byte_offset` con `datos == M`."""
    from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado

    m = w5.unidad_lista_para_commit(tmp_path)
    reconciliar_unidad_existente(m.coordinador, m.coordinador.leer_unidad(), timestamp="t")
    m_leido = w5.leer_m(tmp_path)
    e_bytes = w5.ruta_e(tmp_path).read_bytes()
    assert verificar_commit_event_confirmado(m_leido, e_bytes).ok


def test_reconciliar_efecto_ya_aplicado_no_replay(tmp_path: Path) -> None:
    """Un efecto ya APPLIED no se re-ejecuta durante la reconciliación (NK10.2 paso 3)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    s_antes = (tmp_path / "sesiones" / f"{w5.SID}.jsonl").read_bytes()
    reconciliar_unidad_existente(m.coordinador, m.coordinador.leer_unidad(), timestamp="t")
    s_despues = (tmp_path / "sesiones" / f"{w5.SID}.jsonl").read_bytes()
    assert s_antes == s_despues  # sin segundo replay


def test_reconciliacion_conserva_tipo_y_tx(tmp_path: Path) -> None:
    """La reconciliación conserva `tipo_unidad` y `turno_tx_id` de la `U` existente."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    from dm_agent.nucleo.identidad import commit_event_id

    reconciliar_unidad_existente(m.coordinador, u, timestamp="t")
    eventos = w5.eventos_de(w5.ruta_e(tmp_path))
    assert eventos[0]["id"] == commit_event_id(w5.CAMPAÑA, u.turno_tx_id)
    assert eventos[0]["datos"]["turno_tx_id"] == u.turno_tx_id


def test_target_recomputado_no_usa_fase_inventada(tmp_path: Path) -> None:
    """El `TARGET` de la reconciliación no inventa la fase: exige `COMPLETA` (NK6.4)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    base = m.coordinador.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.PRODUCIENDO
    m.coordinador._publicar_unidad(nuevo, base_esperada=base)
    r = reconciliar_unidad_existente(m.coordinador, m.coordinador.leer_unidad(), timestamp="t")
    assert r.desenlace is DesenlaceReconciliacion.RECHAZADO
