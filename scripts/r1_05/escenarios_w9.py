"""Escenario de crash **real** de la frontera W9 plan durable → APPLY (F-13).

Se ejecuta en el proceso hijo del crash harness (`crash_harness.py` →
`scenario_runner.py`). Vive bajo `scripts/` para que el hijo no importe `tests.*`
(I-3). Reutiliza el harness de W0b; **no** lo modifica.

Frontera: el `LLMToolBatch` y su `ToolInvocationPlan` ya están publicados
(durables), pero **ningún** efecto físico de la invocación se ha aplicado. Tras un
`SIGKILL`, un proceso nuevo debe recuperar el plan y materializarlo **sin** volver a
llamar al LLM ni duplicar. El crash point es determinista: el escenario llama a
`ctx.ready()` (señaliza READY y bloquea) y el padre lo mata. Sin `sleep`.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

__all__ = ["crash_w9_plan_antes_apply"]

_CAMPAÑA = "campana_w9c"
_SID = "sesion-w9c"
_CABECERA = b'{"tipo":"sesion","p2":1}\n'
_TS = "2026-01-01T00:00:00+00:00"


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _montar(ctx: Any) -> None:
    raiz = ctx.storage
    dir_campaña = raiz / "campañas" / _CAMPAÑA
    (dir_campaña / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_campaña / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (raiz / "sesiones").mkdir(parents=True, exist_ok=True)
    (raiz / "sesiones" / f"{_SID}.jsonl").write_bytes(_CABECERA)
    m = {
        "id": "m1",
        "campaña_id": _CAMPAÑA,
        "fase_actual": "exploracion",
        "escena_actual": "",
        "turno": 0,
        "sesion_id": _SID,
        "sesion_bytes_confirmados": len(_CABECERA),
        "sesion_prefix_sha256": _sha256(_CABECERA),
        "narrativa_bytes_confirmados": 0,
        "narrativa_prefix_sha256": _sha256(b""),
        "version_schema": 3,
        "capitulo_id": "",
    }
    (dir_campaña / "estado_partida.json").write_text(json.dumps(m), encoding="utf-8")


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


def crash_w9_plan_antes_apply(ctx: Any, args: dict) -> None:
    """Corte tras publicar batch + plan durable y antes de cualquier APPLY."""
    from dm_agent.estado.coordinador import CoordinadorUnidad, EjecutorReplayReal, Llamador
    from dm_agent.estado.gestor import GestorEstado
    from dm_agent.estado.planificacion import (
        ContextoPlanificacion,
        LlamadaLLM,
        construir_llm_tool_batch,
    )
    from dm_agent.herramientas.planificadores import crear_registro_planificadores

    _montar(ctx)
    gestor = GestorEstado(ctx.storage)
    gestor.guardar_ficha(_CAMPAÑA, _ficha())
    co = CoordinadorUnidad(
        ctx.storage, _CAMPAÑA, ejecutor_replay=EjecutorReplayReal(ctx.storage, _CAMPAÑA)
    )
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=_SID,
        sesion_objetivo_id=_SID,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp=_TS, session_id=_SID))
    batch = construir_llm_tool_batch(
        campaña_id=_CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[
            LlamadaLLM(
                "consecuencia.resolver_caida",
                {"campaña_id": _CAMPAÑA, "personaje_id": "pj:tyr", "tipo_preferido": "captura"},
                "c0",
            )
        ],
    )
    co.publicar_tool_batch(batch)
    reg = crear_registro_planificadores(gestor)
    inv = batch.invocaciones[0]
    ctx_plan = ContextoPlanificacion(_CAMPAÑA, co.leer_unidad().turno_tx_id, _SID, timestamp=_TS)
    co.contexto.publicar_invocacion_planificada(inv, reg.planificar(ctx_plan, inv))
    # Crash durable: batch + plan publicados; ningún efecto físico aplicado.
    ctx.ready()
