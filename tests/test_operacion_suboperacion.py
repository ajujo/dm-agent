"""Tests de `Operacion`/`Suboperacion` — W1b (R1-05-NK1.8/NK1.9).

Cubren la contenedora pura (sin prueba ni `effect_seq` propios), la suboperación
con efecto real, `op_padre` y el efecto de dominio previsto. Sin producers.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    DueñoEscritor,
    EfectoPersistido,
    EstadoEfecto,
    Operacion,
    PruebaAppendReplayable,
    ReplayEnvelope,
    Suboperacion,
)


def _efecto(effect_seq: int = 0) -> EfectoPersistido:
    return EfectoPersistido(
        clase="APPEND_BACKED",
        estado=EstadoEfecto.INTENT,
        effect_seq=effect_seq,
        prueba=PruebaAppendReplayable(
            artefacto="sesiones/s.jsonl",
            offset_inicial=0,
            bytes_len=4,
            payload_sha256="a" * 64,
            offset_final_esperado=4,
            bytes_canonicos_hex="00" * 4,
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
            target_logico="pj:t",
            target_fisico="sesiones/s.jsonl",
        ),
    )


def test_operacion_contenedora_pura_es_valida() -> None:
    """Contenedora pura: `efecto=null`, sin clase/estado/prueba (NK1.8)."""
    op = Operacion(op_id="o0", operation_seq=0, nombre="hp_xp.aplicar_dano", efecto=None)
    assert op.efecto is None
    assert "prueba" not in Operacion.model_fields
    assert "estado" not in Operacion.model_fields


def test_operacion_duena_de_un_efecto_es_valida() -> None:
    """Dueña de UN efecto: se modela dentro de `efecto`, no en la operación (NK1.8)."""
    op = Operacion(op_id="o1", operation_seq=1, nombre="sesion.crear", efecto=_efecto(0))
    assert op.efecto is not None
    assert op.efecto.effect_seq == 0


def test_operacion_con_prueba_inventada_es_invalida() -> None:
    """Una prueba/clase/estado en la operación (fuera de `efecto`) ⇒ INVALID (NK1.8)."""
    with pytest.raises(ValidationError):
        Operacion(op_id="o0", operation_seq=0, nombre="n", efecto=None, prueba="x")


def test_operation_seq_negativo_se_rechaza() -> None:
    """`operation_seq` es `int ≥ 0` (NK1.5)."""
    with pytest.raises(ValidationError):
        Operacion(op_id="o0", operation_seq=-1, nombre="n", efecto=None)


def test_suboperacion_con_efecto_real_es_valida() -> None:
    """Una `Suboperacion` porta un `EfectoPersistido` completo (NK1.9)."""
    sub = Suboperacion(subop_id="tx1:0", subop_seq=0, op_padre="o1", nombre="s", efecto=_efecto(0))
    assert sub.efecto.effect_seq == 0
    assert sub.op_padre == "o1"


def test_suboperacion_sin_efecto_completo_se_rechaza() -> None:
    """Una `Suboperacion` sin `efecto` (o con `efecto=null`) ⇒ INVALID (NK1.9)."""
    with pytest.raises(ValidationError):
        Suboperacion(subop_id="tx1:0", subop_seq=0, op_padre="o1", nombre="s")
    with pytest.raises(ValidationError):
        Suboperacion(subop_id="tx1:0", subop_seq=0, op_padre="o1", nombre="s", efecto=None)


def test_subop_seq_negativo_se_rechaza() -> None:
    """`subop_seq` es `int ≥ 0` (NK1.5)."""
    with pytest.raises(ValidationError):
        Suboperacion(subop_id="tx1:0", subop_seq=-1, op_padre="o1", nombre="s", efecto=_efecto(0))


def test_suboperacion_round_trip() -> None:
    """Round-trip por JSON de una suboperación con su efecto."""
    sub = Suboperacion(subop_id="tx1:2", subop_seq=2, op_padre="o1", nombre="s", efecto=_efecto(2))
    sub2 = Suboperacion.model_validate_json(sub.model_dump_json())
    assert sub2 == sub
