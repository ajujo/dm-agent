"""W9 — ventanas de crash del routing: batch/plan/APPLY/result (focal, no matriz W13).

Autoridad: kernel R1-05 NK4.7-bis/N38/A51/A60/NK14; PLAN §W9.
W13 construye la matriz E2E completa de hard-kill; aquí se cubren **sólo** las ventanas
necesarias para demostrar el routing de W9: batch durable, plan durable, dominio APPLIED
con `S.tool_result` pendiente, y continuidad sin rerun ni nuevo LLM.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


def _ficha() -> Any:
    from dm_agent.esquemas.ficha import Atributos, Ficha

    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=0,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


def _args() -> dict[str, Any]:
    return {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "tipo_preferido": "captura"}


def _abrir(tmp_path: Path) -> Any:
    from dm_agent.estado.coordinador import CoordinadorUnidad, EjecutorReplayReal, Llamador

    w6.montar_campaña(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha())
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=w6.SID,
        sesion_objetivo_id=w6.SID,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp="t", session_id=w6.SID))
    return co


def _planificar_primera(tmp_path: Path, co: Any) -> Any:
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[LlamadaLLM("consecuencia.resolver_caida", _args(), "c0")],
    )
    co.publicar_tool_batch(batch)
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    inv = batch.invocaciones[0]
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    plan = reg.planificar(ctx_plan, inv)
    co.contexto.publicar_invocacion_planificada(inv, plan)
    return inv, plan


def test_crash_tras_plan_antes_de_apply(tmp_path: Path) -> None:
    """Plan durable, ningún efecto físico ⇒ recovery aplica (sin LLM)."""
    co = _abrir(tmp_path)
    inv, plan = _planificar_primera(tmp_path, co)
    # Crash: sólo hay plan durable, ningún efecto APPLIED.
    assert w6.ruta_s(tmp_path).read_bytes().count(b'"tool_call"') == 0
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    final = co.reanudar_invocaciones(reg)
    assert final.tool_plans[0].invocation_id == inv.invocation_id
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 1
    assert w6.ruta_n(tmp_path).read_bytes().count(b"consecuencia") == 1


def test_crash_dominio_applied_result_pendiente(tmp_path: Path) -> None:
    """Dominio APPLIED + `S.tool_result` pendiente ⇒ recovery persiste el result pre-sellado."""
    co = _abrir(tmp_path)
    inv, plan = _planificar_primera(tmp_path, co)
    # Aplicar SÓLO el tool_call y el efecto de dominio (dejar el result pendiente).
    durable = co.leer_unidad().tool_plans[0]
    co._producir_por_seq(durable.append_tool_call.effect_seq)
    for seq in durable.efectos_previstos:
        co._producir_por_seq(seq)
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 1
    assert s.count(b'"tool_result"') == 0  # pendiente
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    co.reanudar_invocaciones(reg)
    s2 = w6.ruta_s(tmp_path).read_bytes()
    assert s2.count(b'"tool_result"') == 1  # persistido desde el plan (cero rerun)
    # Idempotente: segundo recovery no duplica.
    co.reanudar_invocaciones(reg)
    assert w6.ruta_s(tmp_path).read_bytes() == s2
