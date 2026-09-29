"""W9 — cierre de máquina de estados, guardas de cierre y recuperación.

Autoridad: kernel R1-05 NK3-ter/NK12.2 e-ter/NK11.9; prompt §37-§44.
Cubre: trace de fase `NORMAL` (F-12), guarda local de `cerrar_ejecucion` (F-11) y
traducción de errores de recovery (F-09).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.unidad import FaseEjecucion
from dm_agent.estado.coordinador import ErrorPublicacionUnidad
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


def test_f12_trace_de_fase_normal(tmp_path: Path) -> None:
    """F-12/§38: el observable durable recorre exactamente NK3-ter."""
    co = _abrir(tmp_path)
    fases = [str(co.leer_unidad().fase_ejecucion)]
    assert fases[0] == FaseEjecucion.PRODUCIENDO.value

    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[LlamadaLLM("consecuencia.resolver_caida", _args(), "c0")],
    )
    co.publicar_tool_batch(batch)
    fases.append(str(co.leer_unidad().fase_ejecucion))
    assert fases[-1] == FaseEjecucion.EN_ESPERA_DE_TOOL.value

    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    inv = batch.invocaciones[0]
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    co.contexto.publicar_invocacion_planificada(inv, reg.planificar(ctx_plan, inv))
    co.ejecutar_invocacion(inv)
    fases.append(str(co.leer_unidad().fase_ejecucion))
    assert fases[-1] == "PRODUCIENDO"

    co.producir_efecto(co.preparar_s_assistant("fin", timestamp="t", session_id=w6.SID))
    fases.append(str(co.leer_unidad().fase_ejecucion))
    assert fases[-1] == FaseEjecucion.COMPLETA.value

    assert fases == [
        "PRODUCIENDO",
        "EN_ESPERA_DE_TOOL",
        "PRODUCIENDO",
        "COMPLETA",
    ]


def test_f11_cerrar_ejecucion_rechaza_forma_incompleta(tmp_path: Path) -> None:
    """F-11/§42: `cerrar_ejecucion` no publica `COMPLETA` si `validar_U` la rechaza."""
    co = _abrir(tmp_path)  # NORMAL con S.user, sin S.assistant
    with pytest.raises(ErrorPublicacionUnidad):
        co.cerrar_ejecucion(co.leer_unidad())
    # Cero avance: la U sigue en PRODUCENDO.
    assert str(co.leer_unidad().fase_ejecucion) == FaseEjecucion.PRODUCIENDO.value


def test_f11_cerrar_ejecucion_idempotente(tmp_path: Path) -> None:
    """F-43: sobre una unidad ya `COMPLETA`, cerrar de nuevo es idempotente."""
    co = _abrir(tmp_path)
    co.producir_efecto(co.preparar_s_assistant("fin", timestamp="t", session_id=w6.SID))
    u1 = co.cerrar_ejecucion(co.leer_unidad())
    assert str(u1.fase_ejecucion) == FaseEjecucion.COMPLETA.value
    antes = w6.ruta_pending(tmp_path).read_bytes()
    u2 = co.cerrar_ejecucion(co.leer_unidad())
    assert str(u2.fase_ejecucion) == FaseEjecucion.COMPLETA.value
    assert w6.ruta_pending(tmp_path).read_bytes() == antes


def test_f09_recovery_traduce_error_planificacion(tmp_path: Path) -> None:
    """F-09/§44: un fallo de planificación en recovery se traduce a `ErrorTurnoDurable`
    (el REPL lo trata como recuperable), sin borrar el pending."""
    from dm_agent.nucleo.turno_durable import ErrorTurnoDurable, TurnoDurable

    co = _abrir(tmp_path)
    # Batch con una invocación cuyo planificador NO está en el registro inyectado ⇒
    # `reanudar_invocaciones` no puede completarlo y el error se traduce (F-09).
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[LlamadaLLM("dados.tirar", {"caras": 20}, "c0")],
    )
    co.publicar_tool_batch(batch)
    from dm_agent.estado.planificacion import RegistroPlanificadores

    turno = TurnoDurable(
        raiz_storage=tmp_path,
        campaña_id=CAMPAÑA,
        gestor=GestorEstado(tmp_path),
        agente=type("A", (), {"registro": None})(),
        # Registro vacío: `dados.tirar` queda sin planner ⇒ fail-closed traducido.
        planificadores=RegistroPlanificadores(),
    )
    with pytest.raises(ErrorTurnoDurable):
        turno._recuperar_pendiente(co)
    assert w6.ruta_pending(tmp_path).exists()
