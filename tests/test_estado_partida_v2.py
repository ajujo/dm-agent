"""Tests de `EstadoPartida` v2 (R1-05-W1a).

Cubren la forma y la validación **pura** de `M` v2 (NK1.1/NK1.3/NK1.9): round-trip,
gate de versión estricto, `null ≠ 0` y coherencia offset⇔huella. Ningún test toca
disco ni activa un producer: W1a no escribe `M` v2.
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from dm_agent.esquemas import VERSION_ESQUEMA_ESTADO
from dm_agent.esquemas.estado import CAMPOS_FRONTERA_V2, EstadoPartida, FaseActual

#: Un `EstadoPartida` v2 mínimo válido (sin personaje ni fronteras).
_MINIMO = {"id": "e1", "campaña_id": "c1"}


def test_v2_valido_round_trip_json() -> None:
    """A/B: un `M` v2 válido hace round-trip por JSON y por `model_validate`."""
    e = EstadoPartida(**_MINIMO, turno=3, escena_actual="esc-2")
    assert e.version_schema == VERSION_ESQUEMA_ESTADO == 3
    assert e.capitulo_id == ""
    assert e.fase_actual is FaseActual.EXPLORACION

    # round-trip por JSON.
    e2 = EstadoPartida.model_validate_json(e.model_dump_json())
    assert e2 == e
    # round-trip por dict.
    e3 = EstadoPartida.model_validate(e.model_dump())
    assert e3 == e


def test_v2_expone_los_siete_campos_de_frontera() -> None:
    """Los 7 campos nuevos de v2 existen y son nullable por defecto (NK1.1)."""
    e = EstadoPartida(**_MINIMO)
    assert len(CAMPOS_FRONTERA_V2) == 7
    for campo in CAMPOS_FRONTERA_V2:
        assert getattr(e, campo) is None, f"{campo} debería ser null por defecto"


@pytest.mark.parametrize("version", [0, 1, 2, -1])
def test_version_incorrecta_se_rechaza_con_migracion(version: int) -> None:
    """C: cualquier `version_schema != 3` se rechaza con mensaje de «migración» (NK1.9)."""
    with pytest.raises(ValidationError) as exc:
        EstadoPartida(**_MINIMO, version_schema=version)
    assert "migración" in str(exc.value), "el gate de versión debe nombrar la migración"


def test_version_v1_en_disco_se_rechaza() -> None:
    """C: un payload v1 persistido (con `sesion_id`) se rechaza, nombrando la migración."""
    payload = json.loads(json.dumps({**_MINIMO, "sesion_id": None, "version_schema": 1}))
    with pytest.raises(ValidationError) as exc:
        EstadoPartida.model_validate(payload)
    assert "migración" in str(exc.value)


def test_null_no_es_cero_y_offset_entero_exige_huella() -> None:
    """F/coherencia: un offset entero sin su huella es `INVALID`; `null`⇔`null` (NK1.1 r.3)."""
    # offset entero con huella null ⇒ INVALID.
    with pytest.raises(ValidationError):
        EstadoPartida(**_MINIMO, sesion_bytes_confirmados=10, sesion_prefix_sha256=None)
    # huella presente con offset null ⇒ INVALID.
    with pytest.raises(ValidationError):
        EstadoPartida(**_MINIMO, sesion_bytes_confirmados=None, sesion_prefix_sha256="a" * 64)
    # null ⇔ null (UNKNOWN) es legal.
    e = EstadoPartida(**_MINIMO, sesion_bytes_confirmados=None, sesion_prefix_sha256=None)
    assert e.sesion_bytes_confirmados is None


def test_offset_cero_con_huella_es_legal_y_distinto_de_null() -> None:
    """`0` = vacío confirmado (exige huella); `null` = UNKNOWN (sin huella). NK1.1 regla 1."""
    vacio = EstadoPartida(
        **_MINIMO, sesion_id="ses-1", sesion_bytes_confirmados=0, sesion_prefix_sha256="b" * 64
    )
    assert vacio.sesion_bytes_confirmados == 0
    desconocido = EstadoPartida(**_MINIMO)
    assert desconocido.sesion_bytes_confirmados is None
    assert vacio != desconocido


def test_offset_negativo_se_rechaza() -> None:
    """F: un offset negativo es estructuralmente imposible (NK1.1)."""
    with pytest.raises(ValidationError):
        EstadoPartida(**_MINIMO, eventos_byte_offset=-1, eventos_prefix_sha256="a" * 64)


def test_eventos_offset_es_precommit_con_huella() -> None:
    """J: `eventos_byte_offset`+`eventos_prefix_sha256` representan el prefijo pre-commit.

    El schema no hashea el evento de commit: sólo representa el par
    offset/huella del prefijo **anterior** a `C` (NK1.1 regla 4-bis). Aquí basta
    con que la forma sea aceptable y el `id` del evento conviva con el offset.
    """
    e = EstadoPartida(
        **_MINIMO,
        eventos_byte_offset=128,
        eventos_prefix_sha256="c" * 64,
        evento_confirmado_id="evt-commit-1",
    )
    assert e.eventos_byte_offset == 128
    assert e.eventos_prefix_sha256 == "c" * 64
    assert e.evento_confirmado_id == "evt-commit-1"


def test_sesion_id_null_con_frontera_entera_se_rechaza() -> None:
    """`sesion_id=null` + frontera de sesión entera ⇒ INVALID (NK1.1 regla 2)."""
    with pytest.raises(ValidationError):
        EstadoPartida(
            **_MINIMO,
            sesion_id=None,
            sesion_bytes_confirmados=5,
            sesion_prefix_sha256="d" * 64,
        )


def test_sesion_id_presente_con_frontera_entera_es_legal() -> None:
    """Un COMMIT escribe `sesion_id` no nulo con su frontera (NK1.1 regla 2)."""
    e = EstadoPartida(
        **_MINIMO,
        sesion_id="ses-1",
        sesion_bytes_confirmados=42,
        sesion_prefix_sha256="e" * 64,
    )
    assert e.sesion_id == "ses-1"


def test_campo_requerido_ausente_se_rechaza() -> None:
    """G: `id`/`campaña_id` son obligatorios (NK1.1)."""
    with pytest.raises(ValidationError):
        EstadoPartida(campaña_id="c1")
    with pytest.raises(ValidationError):
        EstadoPartida(id="e1")


def test_extra_forbid_se_mantiene() -> None:
    """K: `extra="forbid"` sigue vigente (no regresión de convención)."""
    with pytest.raises(ValidationError):
        EstadoPartida(**_MINIMO, campo_que_no_existe=1)
