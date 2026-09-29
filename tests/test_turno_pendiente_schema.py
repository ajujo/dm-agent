"""Tests de `TurnoPendiente` (`U`) — W1b (R1-05-NK1.4/K1.3/K1.3-quater/NK3-ter).

Cubren la representación pura de la unidad: partición discriminada `CLASE-A`/
`CLASE-B` por **presencia** de las tres claves de preparación, fase legal por tipo,
`effect_seq` contiguo/único y ausencia de un segundo booleano de completitud. Sin
producers ni filesystem.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    CLAVES_PREPARACION,
    DueñoEscritor,
    EfectoPersistido,
    EstadoEfecto,
    FaseEjecucion,
    FronterasIniciales,
    Invocacion,
    LLMToolBatch,
    Operacion,
    PruebaManifest,
    ReplayEnvelope,
    TurnoPendiente,
    serializar_turno_pendiente,
)


def _env(clase: str = "APPEND_BACKED", **over: object) -> ReplayEnvelope:
    base = {
        "modo_replay": "REPLAYABLE",
        "dueño_escritor": DueñoEscritor(writer_family="Sesion", schema_version=1),
        "effect_kind": "operacion",
        "transition_kind": "x",
        "clase": clase,
        "campaña_id": "c1",
        "turno_tx_id": "tx1",
        "identidad": "s0",
        "target_logico": "pj:t",
        "target_fisico": "sesiones/s.jsonl",
    }
    base.update(over)
    return ReplayEnvelope(**base)


def _efecto_append(effect_seq: int = 0) -> EfectoPersistido:
    from dm_agent.esquemas.unidad import PruebaAppendReplayable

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
        replay_envelope=_env(),
    )


def _u(**over: object) -> TurnoPendiente:
    base: dict = {
        "turno_tx_id": "tx1",
        "tipo_unidad": "NORMAL",
        "campaña_id": "c1",
        "turno_base": 0,
        "prueba_manifest": PruebaManifest(existia=False, sha256="0" * 64),
        "fronteras_iniciales": FronterasIniciales(),
        "fase_ejecucion": FaseEjecucion.PREPARANDO,
    }
    base.update(over)
    return TurnoPendiente(**base)


# --- A/B partición ------------------------------------------------------------ #


def test_clase_a_omite_las_tres_claves_en_serializacion() -> None:
    """BEGIN (`CLASE-A`): las tres claves de preparación NO existen en el JSON (§A12)."""
    u = _u()
    datos = serializar_turno_pendiente(u)
    for clave in CLAVES_PREPARACION:
        assert clave not in datos, f"{clave} no debe existir en CLASE-A"
    # Round-trip exacto.
    assert TurnoPendiente.model_validate(datos) == u


def test_clase_b_presenta_las_tres_claves() -> None:
    """`CLASE-B`: las tres claves presentes y coherentes (K1.3)."""
    u = _u(
        commit_event={"id": "evt"},
        commit_event_orden=0,
        commit_target_sha256="a" * 64,
    )
    datos = serializar_turno_pendiente(u)
    for clave in CLAVES_PREPARACION:
        assert clave in datos
    assert TurnoPendiente.model_validate(datos) == u


@pytest.mark.parametrize(
    "parcial",
    [
        {"commit_event": {"id": "e"}},
        {"commit_event_orden": 0},
        {"commit_target_sha256": "a" * 64},
        {"commit_event": {"id": "e"}, "commit_event_orden": 0},
    ],
)
def test_clase_b_parcial_es_invalida(parcial: dict) -> None:
    """Una o dos claves presentes ⇒ INVALID (K1.3 regla 2, todo-o-nada)."""
    with pytest.raises(ValidationError):
        _u(**parcial)


def test_claves_de_preparacion_con_null_explicito_es_presencia() -> None:
    """`null` explícito es PRESENCIA ⇒ INVALID (K1.3 regla 1: null ≠ ausente)."""
    with pytest.raises(ValidationError):
        _u(commit_event=None, commit_event_orden=None, commit_target_sha256=None)


def test_round_trip_clase_a_con_nullable_legitimos() -> None:
    """§A13: `CLASE-A` con nullable legítimos a `null` valida e iguala (no `exclude_none`)."""
    u = _u(sesion_predecesora_id=None, sesion_objetivo_id=None, tool_batches=[])
    u2 = TurnoPendiente.model_validate(serializar_turno_pendiente(u))
    assert u2 == u


def test_tool_batches_por_defecto_vacio() -> None:
    """`tool_batches` por defecto es `[]` (no `null`); un `NORMAL` sin tool ⇒ lista vacía."""
    assert _u().tool_batches == []


def test_round_trip_dos_batches_append_only() -> None:
    """Dos `LLMToolBatch` round-trip en orden (append-only, F-08)."""
    b1 = LLMToolBatch(
        batch_id="b1",
        response_identity="r0",
        invocaciones=[Invocacion(ordinal=0, invocation_id="i1", tool_name="t")],
    )
    b2 = LLMToolBatch(
        batch_id="b2",
        response_identity="r1",
        invocaciones=[Invocacion(ordinal=0, invocation_id="i2", tool_name="t")],
    )
    u = _u(tool_batches=[b1, b2])
    u2 = TurnoPendiente.model_validate(serializar_turno_pendiente(u))
    assert [b.batch_id for b in u2.tool_batches] == ["b1", "b2"]
    assert u2 == u


# --- fase por tipo (NK3-ter) -------------------------------------------------- #


def test_fase_ilegal_para_normal_se_rechaza() -> None:
    """`NORMAL` con `CREANDO_OBJETIVO` ⇒ INVALID (NK3-ter regla 1)."""
    with pytest.raises(ValidationError):
        _u(fase_ejecucion=FaseEjecucion.CREANDO_OBJETIVO)


def test_fase_ilegal_para_tool_se_rechaza() -> None:
    """`TOOL` con `PRODUCIENDO_CIERRE` ⇒ INVALID (NK3-ter regla 1)."""
    with pytest.raises(ValidationError):
        _u(tipo_unidad="TOOL", fase_ejecucion=FaseEjecucion.PRODUCIENDO_CIERRE)


def test_fase_legal_por_tipo_se_acepta() -> None:
    """Cada tipo acepta sus fases legales (NK3-ter)."""
    assert _u(fase_ejecucion=FaseEjecucion.PRODUCIENDO).fase_ejecucion is FaseEjecucion.PRODUCIENDO
    assert (
        _u(tipo_unidad="CONTROL_NUEVA", fase_ejecucion=FaseEjecucion.CREANDO_OBJETIVO).tipo_unidad
        == "CONTROL_NUEVA"
    )


def test_tipo_unidad_invalido_se_rechaza() -> None:
    """Un `tipo_unidad` fuera del vocabulario cerrado ⇒ INVALID (NK1.4)."""
    with pytest.raises(ValidationError):
        _u(tipo_unidad="INVENTADO")


# --- effect_seq (NK1.5-bis-2) ------------------------------------------------- #


def test_effect_seq_contiguo_se_acepta() -> None:
    """`effect_seq` contiguo 0..n-1 sobre el total ⇒ válido."""
    u = _u(
        operaciones=[Operacion(op_id="o0", operation_seq=0, nombre="n", efecto=_efecto_append(0))],
        suboperaciones=[],
        effects_enrolled=1,
    )
    assert u.effects_enrolled == 1


def test_effect_seq_duplicado_se_rechaza() -> None:
    """`effect_seq` duplicado ⇒ INVALID (NK1.5-bis-2 regla 3)."""
    from dm_agent.esquemas.unidad import Suboperacion

    with pytest.raises(ValidationError):
        _u(
            operaciones=[
                Operacion(op_id="o0", operation_seq=0, nombre="n", efecto=_efecto_append(0))
            ],
            suboperaciones=[
                Suboperacion(
                    subop_id="tx1:0",
                    subop_seq=0,
                    op_padre="o0",
                    nombre="s",
                    efecto=_efecto_append(0),
                )
            ],
            effects_enrolled=1,
        )


def test_effect_seq_con_hueco_se_rechaza() -> None:
    """`effect_seq` con hueco (no casa con `effects_enrolled`) ⇒ INVALID."""
    with pytest.raises(ValidationError):
        _u(
            operaciones=[
                Operacion(op_id="o0", operation_seq=0, nombre="n", efecto=_efecto_append(2))
            ],
            effects_enrolled=1,
        )


def test_effects_enrolled_desincronizado_se_rechaza() -> None:
    """`effect_seq` no casa con `effects_enrolled` ⇒ INVALID (regla 3)."""
    with pytest.raises(ValidationError):
        _u(
            operaciones=[
                Operacion(op_id="o0", operation_seq=0, nombre="n", efecto=_efecto_append(0))
            ],
            effects_enrolled=5,
        )


def test_operacion_contenedora_pura_sin_efecto_es_valida() -> None:
    """Una `Operacion` con `efecto=null` no aporta `effect_seq` (§A17)."""
    u = _u(operaciones=[Operacion(op_id="o0", operation_seq=0, nombre="n", efecto=None)])
    assert u.operaciones[0].efecto is None


# --- C16 / A36: sin segundo booleano de completitud --------------------------- #


def test_no_existe_campo_booleano_de_completitud() -> None:
    """§A36/C16: `U` no tiene `ejecucion_completa` ni equivalente (la completitud se deriva).

    La completitud se deriva de `fase_ejecucion == COMPLETA`; un campo booleano
    paralelo ⇒ INVALID por `extra="forbid"`.
    """
    assert "ejecucion_completa" not in TurnoPendiente.model_fields
    assert "completa" not in TurnoPendiente.model_fields
    with pytest.raises(ValidationError):
        _u(ejecucion_completa=True)


def test_campos_extra_se_rechazan() -> None:
    """`extra="forbid"`: un campo desconocido ⇒ INVALID."""
    with pytest.raises(ValidationError):
        _u(campo_que_no_existe=1)
