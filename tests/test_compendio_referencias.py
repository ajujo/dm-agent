"""W0-A: referencias tipadas y compatibilidad legacy R3 (W0-T09…W0-T11).

Contrato: `REFERENCE-DESIGN-R4-W0.md` §2/§11, `TEST-MATRIX-R4-W0.md` W0-T09…T11.
Sin índice, sin filesystem, sin catálogo: solo semántica de valor.
"""

from __future__ import annotations

import pytest

from dm_agent.compendio import (
    ErrorReferencia,
    IdentidadCanonica,
    ReferenciaTipada,
    parse_referencia,
    resolver_bare_r3,
)


@pytest.mark.parametrize(
    "bare_id, kind_esperado, esperado",
    [
        ("fighter", "clase", "srd:clase:fighter"),
        ("human", "especie", "srd:especie:human"),
        ("acolyte", "trasfondo", "srd:trasfondo:acolyte"),
    ],
)
def test_t09_bare_r3_resolves_to_srd(bare_id: str, kind_esperado: str, esperado: str) -> None:
    resultado = resolver_bare_r3(bare_id, kind_esperado=kind_esperado)

    assert isinstance(resultado, IdentidadCanonica)
    assert str(resultado) == esperado
    assert resultado == IdentidadCanonica("srd", kind_esperado, bare_id)


def test_t09_resolver_bare_r3_is_pure_translation() -> None:
    # Sin kind esperado el propio API falla por forma (keyword-only requerido).
    with pytest.raises(TypeError):
        resolver_bare_r3("fighter")  # type: ignore[call-arg]


def test_t10_campaign_cannot_shadow_bare_r3() -> None:
    # Existe una identidad de campaña con el mismo kind/local_id (value object, sin índice).
    homebrew = IdentidadCanonica("campaign_aurora", "clase", "fighter")

    legacy = resolver_bare_r3("fighter", kind_esperado="clase")

    assert legacy == IdentidadCanonica("srd", "clase", "fighter")
    assert legacy != homebrew
    assert legacy.namespace == "srd"

    # La vía genérica NO acepta el ID desnudo: exige cualificador.
    with pytest.raises(ErrorReferencia) as exc:
        parse_referencia("fighter", kind_esperado="clase")
    assert exc.value.codigo == "SIN_CUALIFICAR"


def test_t10_qualified_reference_is_typed() -> None:
    ref = parse_referencia("srd:clase:fighter", kind_esperado="clase")
    assert ref == ReferenciaTipada(IdentidadCanonica("srd", "clase", "fighter"), "clase")

    with pytest.raises(ErrorReferencia) as exc:
        parse_referencia("srd:especie:fighter", kind_esperado="clase")
    assert exc.value.codigo == "KIND_INCORRECTO"

    with pytest.raises(ErrorReferencia) as exc:
        ReferenciaTipada(IdentidadCanonica("srd", "especie", "human"), "clase")
    assert exc.value.codigo == "KIND_INCORRECTO"


@pytest.mark.parametrize(
    "texto",
    [
        "srd:clase",
        "srd:clase:fighter:extra",
        "srd:clase:",
        "srd::fighter",
        "srd:clase:Bad",
        "srd:clase:a:b",
    ],
)
def test_t11_malformed_qualified_reference(texto: str) -> None:
    with pytest.raises(ErrorReferencia) as exc:
        parse_referencia(texto, kind_esperado="clase")
    assert exc.value.codigo == "MALFORMADA"
