"""Mutabilidad por EFECTOS REALES, no por `modifica[]` (W7, NK4.7-quater C-6).

Una tool que declara `modifica=[]` pero cuyo plan real produce un efecto de dominio
(`N`) es **mutante** y sella `ToolInvocationPlan`. La mutabilidad se deriva del effect
plan real, no de la metadata declarativa.

Autoridad: kernel R1-05 NK4.7-quater; PLAN §W7 (`test_mutabilidad_efectos_reales`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    ErrorPlanificacionUnidad,
    LlamadaLLM,
    PlanInvocacion,
    RegistroPlanificadores,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.registro import RegistroHerramientas
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID
TS = w6.TIMESTAMP


class _ToolEscrituraDirecta:
    """Tool con `modifica=[]` declarativo que ESCRIBE `N` (writer directo, C-6)."""

    nombre = "demo.escritura_directa"
    descripcion = "declara modifica=[] pero escribe N"
    schema: dict[str, Any] = {"type": "object", "properties": {}}
    requiere: list[str] = []
    modifica: list[str] = []  # metadata deliberadamente FALSA

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> Any:  # pragma: no cover - no se ejecuta
        raise AssertionError("la tool no debe ejecutarse durante la planificación")


def _planificador_escritura(ctx: ContextoPlanificacion, inv: Invocacion) -> PlanInvocacion:
    entrada = crear_entrada(
        ctx.campaña_id,
        "nota",
        "efecto real",
        id="n-escritura",
        timestamp=TS,
        sesion_id=ctx.sesion_objetivo_id,
    )
    return PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=dict(inv.args_canonicos),
        ok=True,
        tool_result_canonico={"ok": True},
        timestamp=TS,
        entradas_n=(entrada,),
    )


def _planificador_lectura(ctx: ContextoPlanificacion, inv: Invocacion) -> PlanInvocacion:
    return PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=dict(inv.args_canonicos),
        ok=True,
        tool_result_canonico={"ok": True},
        timestamp=TS,
    )


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    co = w6.abrir(tmp_path)
    reg = RegistroHerramientas()
    reg.registrar(_ToolEscrituraDirecta())
    return co, reg


def test_tool_modifica_vacio_con_efecto_real_es_mutante(tmp_path: Path) -> None:
    """`modifica=[]` con efecto real sobre `N` ⇒ plan `mutante=True` (C-6)."""
    co, reg = _setup(tmp_path)
    tool = reg.obtener("demo.escritura_directa")
    assert tool.modifica == []  # metadata declarativa
    planificadores = RegistroPlanificadores()
    planificadores.registrar(tool.nombre, _planificador_escritura)

    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[LlamadaLLM(tool.nombre, {})],
    )
    u = co.publicar_tool_batch(batch)
    inv = u.tool_batches[0].invocaciones[0]
    ctx_plan = ContextoPlanificacion(
        campaña_id=CAMPAÑA,
        turno_tx_id=u.turno_tx_id,
        sesion_objetivo_id=u.sesion_objetivo_id,
    )
    plan = planificadores.planificar(ctx_plan, inv)
    assert plan.mutante is True
    assert len(plan.entradas_n) == 1

    u2 = co.contexto.publicar_invocacion_planificada(inv, plan)
    assert u2.tool_plans[0].mutante is True
    assert u2.tool_plans[0].efectos_previstos == [1]


def test_tool_sin_efectos_no_es_mutante(tmp_path: Path) -> None:
    """Sin efecto de dominio planificado, `mutante=False` y `efectos_previstos=[]`."""
    co, _ = _setup(tmp_path)
    planificadores = RegistroPlanificadores()
    planificadores.registrar("demo.solo_lectura", _planificador_lectura)
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[LlamadaLLM("demo.solo_lectura", {})],
    )
    u = co.publicar_tool_batch(batch)
    inv = u.tool_batches[0].invocaciones[0]
    plan = planificadores.planificar(
        ContextoPlanificacion(CAMPAÑA, u.turno_tx_id, u.sesion_objetivo_id), inv
    )
    assert plan.mutante is False
    u2 = co.contexto.publicar_invocacion_planificada(inv, plan)
    assert u2.tool_plans[0].mutante is False
    assert u2.tool_plans[0].efectos_previstos == []
    assert u2.tool_plans[0].tool_result_effect_seq == 1


def test_planificador_desconocido_failclosed() -> None:
    """Un `tool_name` sin planificador puro ⇒ fail-closed (no se inventa un plan)."""
    reg = RegistroPlanificadores()
    inv = Invocacion(ordinal=0, invocation_id="x", tool_name="no.existe", args_canonicos={})
    with pytest.raises(ErrorPlanificacionUnidad):
        reg.planificar(ContextoPlanificacion("c", "tx"), inv)
