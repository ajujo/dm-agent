"""Tests de esquemas de frontera y binding puros (R1-05-W1a).

Cubren la forma y validación **pura** de `PruebaManifest` (NK1.2), `SessionFrontier`/
`ConfirmedPrefix` (NK1.3), `FronterasIniciales` (K1.3-bis), `ArtifactRef` (NK1.5-ter) y
`ExpectedAfterState`/`DueñoEscritor` (NK1.7/1.7-bis). Sin disco, sin producers.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    ArtifactRef,
    DueñoEscritor,
    ExpectedAfterState,
    FronterasIniciales,
    PruebaManifest,
    RepresentacionManifest,
    SessionFrontier,
)


def _frontera(**overrides: object) -> SessionFrontier:
    base = {
        "session_id": "ses-1",
        "ruta_relativa": "sesiones/ses-1.jsonl",
        "byte_offset": 100,
        "prefix_sha256": "a" * 64,
        "identidad": "hdr-1",
        "rol": "sesion_predecesora",
    }
    base.update(overrides)
    return SessionFrontier(**base)


def _representacion(**overrides: object) -> RepresentacionManifest:
    base = {
        "id": "M",
        "campaña_id": "c1",
        "turno": 0,
        "sesion_id": None,
        "escena_actual": "",
        "fase_actual": "exploracion",
        "personaje_activo_id": None,
        "sesion_bytes_confirmados": None,
        "sesion_prefix_sha256": None,
        "narrativa_bytes_confirmados": None,
        "narrativa_prefix_sha256": None,
        "evento_confirmado_id": None,
        "eventos_byte_offset": None,
        "eventos_prefix_sha256": None,
        "version_schema": 3,
        "capitulo_id": "",
    }
    base.update(overrides)
    return RepresentacionManifest(**base)


# --- SessionFrontier / ConfirmedPrefix (H/I) ---------------------------------- #


def test_frontera_valida_round_trip() -> None:
    """H: una `SessionFrontier` válida hace round-trip por JSON."""
    f = _frontera()
    f2 = SessionFrontier.model_validate_json(f.model_dump_json())
    assert f2 == f
    assert f2.prefix_sha256 == "a" * 64


def test_frontera_offset_negativo_se_rechaza() -> None:
    """I: un `byte_offset` negativo es imposible (NK1.3)."""
    with pytest.raises(ValidationError):
        _frontera(byte_offset=-1)


def test_frontera_rol_invalido_se_rechaza() -> None:
    """I: `rol` es un vocabulario cerrado (NK1.3)."""
    with pytest.raises(ValidationError):
        _frontera(rol="otro")


def test_frontera_requiere_prefix_sha256() -> None:
    """I: `prefix_sha256` es obligatorio (una frontera nunca es un offset desnudo)."""
    with pytest.raises(ValidationError):
        SessionFrontier(
            session_id="s",
            ruta_relativa="r",
            byte_offset=0,
            identidad="h",
            rol="eventos",
        )


# --- PruebaManifest (NK1.2) --------------------------------------------------- #


def test_prueba_manifest_m_ausente_es_valida() -> None:
    """`existia=false` con `representacion=null` es válido (sólo bootstrap)."""
    p = PruebaManifest(existia=False, sha256="0" * 64)
    assert p.representacion is None


def test_prueba_manifest_presente_exige_representacion() -> None:
    """`existia=true` con `representacion=null` ⇒ U corrupta (NK1.2)."""
    with pytest.raises(ValidationError):
        PruebaManifest(existia=True, sha256="a" * 64, representacion=None)


def test_prueba_manifest_ausente_con_representacion_es_invalida() -> None:
    """`existia=false` con `representacion` presente ⇒ INVALID (NK1.2)."""
    with pytest.raises(ValidationError):
        PruebaManifest(existia=False, sha256="a" * 64, representacion=_representacion())


def test_prueba_manifest_completa_round_trip() -> None:
    """`existia=true` con representación completa hace round-trip."""
    p = PruebaManifest(existia=True, sha256="a" * 64, representacion=_representacion())
    p2 = PruebaManifest.model_validate_json(p.model_dump_json())
    assert p2 == p


# --- FronterasIniciales (K1.3-bis) -------------------------------------------- #


def test_fronteras_iniciales_forma_de_tres_claves() -> None:
    """Forma única: objeto con exactamente `evento_tail`/`sesion_predecesora`/`narrativa_bytes`."""
    fi = FronterasIniciales(evento_tail="ev-9", sesion_predecesora=None, narrativa_bytes=7)
    assert set(fi.model_dump().keys()) == {
        "evento_tail",
        "sesion_predecesora",
        "narrativa_bytes",
    }


def test_fronteras_iniciales_lista_es_invalida() -> None:
    """Una lista (en vez del objeto de tres claves) ⇒ INVALID (K1.3-bis regla 1)."""
    with pytest.raises(ValidationError):
        FronterasIniciales.model_validate([_frontera().model_dump()])


def test_fronteras_iniciales_cuarta_clave_es_invalida() -> None:
    """Una cuarta clave ⇒ INVALID (K1.3-bis regla 1)."""
    with pytest.raises(ValidationError):
        FronterasIniciales(evento_tail=None, sesion_predecesora=None, narrativa_bytes=None, extra=1)


def test_fronteras_iniciales_sesion_predecesora_desnuda_es_invalida() -> None:
    """`sesion_predecesora` con un `id`/entero desnudo ⇒ INVALID (K1.3-bis regla 1)."""
    with pytest.raises(ValidationError):
        FronterasIniciales(evento_tail=None, sesion_predecesora="ses-1", narrativa_bytes=None)


def test_fronteras_iniciales_round_trip_con_frontera() -> None:
    """H: `FronterasIniciales` con `SessionFrontier` hace round-trip."""
    fi = FronterasIniciales(evento_tail="ev-1", sesion_predecesora=_frontera(), narrativa_bytes=0)
    fi2 = FronterasIniciales.model_validate_json(fi.model_dump_json())
    assert fi2 == fi


# --- ArtifactRef (NK1.5-ter) -------------------------------------------------- #


def test_artifact_ref_sesion_es_global() -> None:
    """Una sesión se describe con ruta global y `campaña_id=None` (NK1.5-ter regla 1)."""
    ref = ArtifactRef(
        kind="sesion",
        id_logico="ses-1",
        ruta_relativa="sesiones/ses-1.jsonl",
        campaña_id=None,
        identidad_efecto="op-1",
    )
    assert ref.campaña_id is None


def test_artifact_ref_sesion_bajo_campanas_es_invalido() -> None:
    """Una sesión bajo `campañas/...` ⇒ INVALID (layout irreal, NK1.5-ter regla 1)."""
    with pytest.raises(ValidationError):
        ArtifactRef(
            kind="sesion",
            id_logico="ses-1",
            ruta_relativa="campañas/c1/sesiones/ses-1.jsonl",
            campaña_id=None,
            identidad_efecto="op-1",
        )


def test_artifact_ref_eventos_exige_campana_y_ruta() -> None:
    """`eventos` exige `campaña_id` y ruta relativa a `campañas/` (NK1.5-ter regla 3)."""
    ok = ArtifactRef(
        kind="eventos",
        id_logico="eventos",
        ruta_relativa="campañas/c1/eventos.jsonl",
        campaña_id="c1",
        identidad_efecto="op-1",
    )
    assert ok.campaña_id == "c1"
    with pytest.raises(ValidationError):
        ArtifactRef(
            kind="eventos",
            id_logico="eventos",
            ruta_relativa="campañas/c1/eventos.jsonl",
            campaña_id=None,
            identidad_efecto="op-1",
        )
    with pytest.raises(ValidationError):
        ArtifactRef(
            kind="eventos",
            id_logico="eventos",
            ruta_relativa="otra/eventos.jsonl",
            campaña_id="c1",
            identidad_efecto="op-1",
        )


def test_artifact_ref_kind_invalido_se_rechaza() -> None:
    """I: `kind` fuera del vocabulario cerrado ⇒ INVALID (NK1.5-ter)."""
    with pytest.raises(ValidationError):
        ArtifactRef(
            kind="inventado",
            id_logico="x",
            ruta_relativa="r",
            campaña_id=None,
            identidad_efecto="op-1",
        )


# --- DueñoEscritor / ExpectedAfterState (NK1.7/1.7-bis) ----------------------- #


def test_dueno_escritor_valido() -> None:
    """Un `DueñoEscritor` con familia del vocabulario cerrado es válido (NK1.7)."""
    d = DueñoEscritor(writer_family="Sesion", schema_version=1)
    assert d.writer_family == "Sesion"


def test_dueno_escritor_familia_invalida_se_rechaza() -> None:
    """Una familia fuera del vocabulario ⇒ INVALID (NK1.7-bis regla 1)."""
    with pytest.raises(ValidationError):
        DueñoEscritor(writer_family="FamiliaInventada", schema_version=1)


def test_expected_after_state_session_prefix_ok() -> None:
    """`SESSION_PREFIX` con `writer_family='Sesion'` es válido (NK1.7-bis)."""
    from pydantic import TypeAdapter

    ta = TypeAdapter(ExpectedAfterState)
    a = ta.validate_python(
        {
            "discriminator": "SESSION_PREFIX",
            "writer_family": "Sesion",
            "identidad": "op-1",
            "frontera_esperada": _frontera().model_dump(),
        }
    )
    assert a.discriminator == "SESSION_PREFIX"


def test_expected_after_state_discriminator_desconocido_se_rechaza() -> None:
    """Un `discriminator` fuera del vocabulario ⇒ INVALID (NK1.7-bis regla 2)."""
    from pydantic import TypeAdapter

    ta = TypeAdapter(ExpectedAfterState)
    with pytest.raises(ValidationError):
        ta.validate_python(
            {
                "discriminator": "INVENTADO",
                "writer_family": "Sesion",
                "identidad": "op-1",
            }
        )


def test_expected_after_state_familia_incoherente_se_rechaza() -> None:
    """`SESSION_PREFIX` con `writer_family != 'Sesion'` ⇒ INVALID (NK1.7-bis regla 3)."""
    from pydantic import TypeAdapter

    ta = TypeAdapter(ExpectedAfterState)
    with pytest.raises(ValidationError):
        ta.validate_python(
            {
                "discriminator": "SESSION_PREFIX",
                "writer_family": "GestorTransiciones",
                "identidad": "op-1",
                "frontera_esperada": _frontera().model_dump(),
            }
        )
