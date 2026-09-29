"""Tests de `LLMToolBatch`/`Invocacion`/`ToolInvocationPlan` — W1b (R1-05-NK4.7-bis).

Cubren ordinales contiguos, identidad por invocación, append-only de `tool_plans`
y validez de `tool_batches` en `NORMAL`. Sin productores ni execución de tools.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    DueñoEscritor,
    EfectoPersistido,
    EstadoEfecto,
    Invocacion,
    LLMToolBatch,
    PruebaAppendReplayable,
    ReplayEnvelope,
    ToolInvocationPlan,
)


def _efecto(effect_seq: int = 0) -> EfectoPersistido:
    return EfectoPersistido(
        clase="APPEND_BACKED",
        estado=EstadoEfecto.INTENT,
        effect_seq=effect_seq,
        prueba=PruebaAppendReplayable(
            artefacto="sesiones/s.jsonl",
            offset_inicial=0,
            bytes_len=1,
            payload_sha256="a" * 64,
            offset_final_esperado=1,
            bytes_canonicos_hex="00",
        ),
        replay_envelope=ReplayEnvelope(
            modo_replay="REPLAYABLE",
            dueño_escritor=DueñoEscritor(writer_family="Sesion", schema_version=1),
            effect_kind="operacion",
            transition_kind="x",
            clase="APPEND_BACKED",
            campaña_id="c1",
            turno_tx_id="tx1",
            identidad="s0",
            target_logico="t",
            target_fisico="sesiones/s.jsonl",
        ),
    )


def _inv(ordinal: int = 0) -> Invocacion:
    return Invocacion(
        ordinal=ordinal,
        invocation_id=f"inv{ordinal}",
        tool_name="hp_xp.aplicar_dano",
        args_canonicos={"x": 1},
    )


# --- LLMToolBatch ---------------------------------------------------------- #


def test_batch_ordinales_contiguos_es_valido() -> None:
    """Ordinales `0..n-1` contiguos ⇒ válido (NK4.7-bis)."""
    b = LLMToolBatch(batch_id="b1", response_identity="r1", invocaciones=[_inv(0), _inv(1)])
    assert [i.ordinal for i in b.invocaciones] == [0, 1]


def test_batch_ordinales_con_hueco_se_rechaza() -> None:
    """Un hueco en los ordinales ⇒ INVALID (NK4.7-bis)."""
    with pytest.raises(ValidationError):
        LLMToolBatch(batch_id="b1", response_identity="r1", invocaciones=[_inv(0), _inv(2)])


def test_batch_invocation_id_repetido_se_rechaza() -> None:
    """`invocation_id` repetido ⇒ INVALID (NK4.7-bis regla 2)."""
    with pytest.raises(ValidationError):
        LLMToolBatch(
            batch_id="b1",
            response_identity="r1",
            invocaciones=[
                Invocacion(ordinal=0, invocation_id="dup", tool_name="t"),
                Invocacion(ordinal=1, invocation_id="dup", tool_name="t"),
            ],
        )


def test_batch_preserva_model_tool_call_id() -> None:
    """`model_tool_call_id` es información adicional conservada (NK4.7-ter)."""
    b = LLMToolBatch(
        batch_id="b1",
        response_identity="r1",
        invocaciones=[
            Invocacion(ordinal=0, invocation_id="i0", model_tool_call_id="call_abc", tool_name="t")
        ],
    )
    assert b.invocaciones[0].model_tool_call_id == "call_abc"


def test_batch_round_trip() -> None:
    """Round-trip por JSON del batch."""
    b = LLMToolBatch(batch_id="b1", response_identity="r1", invocaciones=[_inv(0)])
    assert LLMToolBatch.model_validate_json(b.model_dump_json()) == b


# --- ToolInvocationPlan ---------------------------------------------------- #


def test_plan_con_efectos_presellados_es_valido() -> None:
    """Un plan porta los appends de `S.tool_call`/`S.tool_result` pre-sellados (NK4.7-bis)."""
    plan = ToolInvocationPlan(
        invocation_id="i0",
        ordinal=0,
        tool="hp_xp.aplicar_dano",
        mutante=True,
        efectos_previstos=[2],
        effect_seq_base=2,
        tool_result_canonico={"ok": True},
        tool_result_effect_seq=4,
        append_tool_call=_efecto(3),
        append_tool_result=_efecto(4),
    )
    assert plan.append_tool_call.effect_seq == 3
    assert plan.append_tool_result.effect_seq == 4


def test_plan_sin_appends_se_rechaza() -> None:
    """Los appends pre-sellados son obligatorios en el plan (NK4.7-bis regla 4)."""
    with pytest.raises(ValidationError):
        ToolInvocationPlan(
            invocation_id="i0",
            ordinal=0,
            tool="t",
            mutante=True,
            tool_result_effect_seq=0,
        )


def test_plan_ordinal_negativo_se_rechaza() -> None:
    """`ordinal`/`effect_seq_base` son `int ≥ 0`."""
    with pytest.raises(ValidationError):
        ToolInvocationPlan(
            invocation_id="i0",
            ordinal=-1,
            tool="t",
            mutante=False,
            effect_seq_base=0,
            tool_result_effect_seq=0,
            append_tool_call=_efecto(0),
            append_tool_result=_efecto(0),
        )
