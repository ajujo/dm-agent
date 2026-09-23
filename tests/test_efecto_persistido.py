"""Tests de `EfectoPersistido` y `replay_envelope` — W1b (R1-05-NK1.5/NK1.6/NK1.7).

Cubren clase⇔prueba, el enum productivo cerrado (sin `"APPEND"`), el sobre
obligatorio, la discriminación FORMA A/B por `modo_replay` y el residuo sólo
`APPEND_BACKED`. Sin adjudicación física (W3).
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import (
    DueñoEscritor,
    EfectoPersistido,
    EstadoEfecto,
    PruebaAppendReplayable,
    PruebaAppendResiduo104,
    PruebaCreate,
    PruebaEvento,
    ReplayEnvelope,
)


def _env(clase: str = "APPEND_BACKED", modo: str = "REPLAYABLE", **over: object) -> ReplayEnvelope:
    base = {
        "modo_replay": modo,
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


def _prueba_evento() -> PruebaEvento:
    return PruebaEvento(eventos=[Evento(id="e1", tipo="t")])


# --- estado enum (C5) --------------------------------------------------------- #


def test_estado_fuera_del_enum_se_rechaza() -> None:
    """`"APPEND"` no es un estado ⇒ INVALID (NK1.5 regla 3; C5)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="EVENT_BACKED",
            estado="APPEND",
            effect_seq=0,
            prueba=_prueba_evento(),
            replay_envelope=_env("EVENT_BACKED", evento_id="e1"),
        )


@pytest.mark.parametrize("estado", ["INTENT", "APPLIED", "NOT_APPLIED", "UNDECIDABLE"])
def test_estados_productivos_validos(estado: str) -> None:
    """Los cuatro estados productivos son representables (NK1.5)."""
    e = EfectoPersistido(
        clase="EVENT_BACKED",
        estado=estado,
        effect_seq=0,
        prueba=_prueba_evento(),
        replay_envelope=_env("EVENT_BACKED", evento_id="e1"),
    )
    assert e.estado.value == estado


# --- clase ⇔ prueba (C4) ------------------------------------------------------ #


def test_event_backed_con_prueba_append_es_invalido() -> None:
    """`EVENT_BACKED` con `PruebaAppend` ⇒ INVALID (NK1.5 regla 1; C4)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="EVENT_BACKED",
            estado=EstadoEfecto.INTENT,
            effect_seq=0,
            prueba=PruebaAppendReplayable(
                artefacto="sesiones/s.jsonl",
                offset_inicial=0,
                bytes_len=4,
                payload_sha256="a" * 64,
                offset_final_esperado=4,
                bytes_canonicos_hex="00" * 4,
            ),
            replay_envelope=_env("EVENT_BACKED"),
        )


def test_append_backed_con_prueba_create_es_invalido() -> None:
    """`APPEND_BACKED` con `PruebaCreate` ⇒ INVALID (NK1.5 regla 1)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="APPEND_BACKED",
            estado=EstadoEfecto.INTENT,
            effect_seq=0,
            prueba=PruebaCreate(
                ruta="r", id_esperado="i", contenido_sha256="c", cabecera_bytes_hex="00"
            ),
            replay_envelope=_env("APPEND_BACKED"),
        )


def test_create_backed_con_prueba_evento_es_invalido() -> None:
    """`CREATE_BACKED` con `PruebaEvento` ⇒ INVALID (NK1.5 regla 1)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="CREATE_BACKED",
            estado=EstadoEfecto.INTENT,
            effect_seq=0,
            prueba=_prueba_evento(),
            replay_envelope=_env("CREATE_BACKED", payload_destino="00"),
        )


def test_event_backed_valido() -> None:
    """`EVENT_BACKED` con `PruebaEvento` es válido (NK1.5)."""
    e = EfectoPersistido(
        clase="EVENT_BACKED",
        estado=EstadoEfecto.INTENT,
        effect_seq=0,
        prueba=_prueba_evento(),
        replay_envelope=_env("EVENT_BACKED", evento_id="e1"),
    )
    assert e.clase == "EVENT_BACKED"


# --- replay_envelope obligatorio (C1) ----------------------------------------- #


def test_replay_envelope_nulo_se_rechaza() -> None:
    """`replay_envelope == null` ⇒ INVALID siempre (NK1.5 regla 4; C1)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="EVENT_BACKED",
            estado=EstadoEfecto.INTENT,
            effect_seq=0,
            prueba=_prueba_evento(),
            replay_envelope=None,
        )


# --- FORMA A/B por modo_replay (NK1.6) ---------------------------------------- #


def test_forma_a_con_modo_replayable_es_valida() -> None:
    """FORMA A ⇔ `REPLAYABLE` (NK1.6 regla 2)."""
    e = EfectoPersistido(
        clase="APPEND_BACKED",
        estado=EstadoEfecto.INTENT,
        effect_seq=0,
        prueba=PruebaAppendReplayable(
            artefacto="sesiones/s.jsonl",
            offset_inicial=10,
            bytes_len=4,
            payload_sha256="a" * 64,
            offset_final_esperado=14,
            bytes_canonicos_hex="00" * 4,
        ),
        replay_envelope=_env("APPEND_BACKED", "REPLAYABLE"),
    )
    assert e.prueba.offset_final_esperado == 14


def test_forma_a_con_modo_residuo_es_invalida() -> None:
    """FORMA A con `modo_replay` residuo ⇒ INVALID (NK1.6 regla 2/3)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="APPEND_BACKED",
            estado=EstadoEfecto.INTENT,
            effect_seq=0,
            prueba=PruebaAppendReplayable(
                artefacto="sesiones/s.jsonl",
                offset_inicial=0,
                bytes_len=4,
                payload_sha256="a" * 64,
                offset_final_esperado=4,
                bytes_canonicos_hex="00" * 4,
            ),
            replay_envelope=_env("APPEND_BACKED", "RESIDUO_NO_REPLAYABLE_R1_05_104"),
        )


def test_forma_b_residuo_append_es_valida() -> None:
    """FORMA B ⇔ modo residuo ∧ `APPEND_BACKED` ∧ payload/ancla a `null` (NK1.6 regla 3)."""
    e = EfectoPersistido(
        clase="APPEND_BACKED",
        estado=EstadoEfecto.INTENT,
        effect_seq=0,
        prueba=PruebaAppendResiduo104(artefacto="narrativa/entradas.jsonl", offset_inicial=7),
        replay_envelope=_env("APPEND_BACKED", "RESIDUO_NO_REPLAYABLE_R1_05_104"),
    )
    assert e.prueba.offset_inicial == 7


def test_forma_b_con_modo_replayable_es_invalida() -> None:
    """FORMA B con `modo_replay` replayable ⇒ INVALID (NK1.6 regla 3)."""
    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="APPEND_BACKED",
            estado=EstadoEfecto.INTENT,
            effect_seq=0,
            prueba=PruebaAppendResiduo104(artefacto="narrativa/entradas.jsonl", offset_inicial=7),
            replay_envelope=_env("APPEND_BACKED", "REPLAYABLE"),
        )


# --- residuo sólo APPEND_BACKED (C21, NK1.6 regla 4) -------------------------- #


def test_residuo_en_event_backed_se_rechaza() -> None:
    """`EVENT_BACKED` con `modo_replay` residuo ⇒ INVALID (NK1.6 regla 4; C21)."""
    with pytest.raises(ValidationError):
        _env("EVENT_BACKED", "RESIDUO_NO_REPLAYABLE_R1_05_104", evento_id="e1")


def test_residuo_en_create_backed_se_rechaza() -> None:
    """`CREATE_BACKED` con `modo_replay` residuo ⇒ INVALID (NK1.6 regla 4)."""
    with pytest.raises(ValidationError):
        _env("CREATE_BACKED", "RESIDUO_NO_REPLAYABLE_R1_05_104")


def test_residuo_con_payload_destino_es_invalido() -> None:
    """Un residuo con `payload_destino` presente ⇒ INVALID (NK1.7)."""
    with pytest.raises(ValidationError):
        _env("APPEND_BACKED", "RESIDUO_NO_REPLAYABLE_R1_05_104", payload_destino="00")


# --- prueba append: igualdades por construcción ------------------------------- #


def test_append_offset_final_incoherente_se_rechaza() -> None:
    """`offset_final_esperado != offset_inicial + bytes_len` ⇒ INVALID (NK1.6)."""
    with pytest.raises(ValidationError):
        PruebaAppendReplayable(
            artefacto="sesiones/s.jsonl",
            offset_inicial=10,
            bytes_len=4,
            payload_sha256="a" * 64,
            offset_final_esperado=99,
            bytes_canonicos_hex="00" * 4,
        )


def test_prueba_evento_lista_vacia_se_rechaza() -> None:
    """`PruebaEvento` con `eventos == []` ⇒ INVALID (NK1.5-bis regla 1)."""
    with pytest.raises(ValidationError):
        PruebaEvento(eventos=[])


def test_prueba_evento_ids_repetidos_se_rechaza() -> None:
    """`PruebaEvento` con `id` repetido ⇒ INVALID (NK1.5-bis regla 1)."""
    with pytest.raises(ValidationError):
        PruebaEvento(eventos=[Evento(id="e1", tipo="t"), Evento(id="e1", tipo="t")])


def test_efecto_round_trip() -> None:
    """Round-trip por JSON de un efecto `EVENT_BACKED`."""
    e = EfectoPersistido(
        clase="EVENT_BACKED",
        estado=EstadoEfecto.APPLIED,
        effect_seq=3,
        prueba=_prueba_evento(),
        replay_envelope=_env("EVENT_BACKED", evento_id="e1"),
    )
    e2 = EfectoPersistido.model_validate_json(e.model_dump_json())
    assert e2 == e
