"""W0-A: identidad canónica (W0-T01…W0-T05).

Contrato: `REFERENCE-DESIGN-R4-W0.md` §1/§4, `TEST-MATRIX-R4-W0.md` W0-T01…T05.
Valores esperados literales: no se deriva el oráculo llamando a la normalización de
producción.
"""

from __future__ import annotations

import pytest

from dm_agent.compendio import (
    ErrorIdentidad,
    IdentidadCanonica,
    namespace_campana,
    slug_componente,
)


def test_t01_round_trip_canonical_identity() -> None:
    identidad = IdentidadCanonica("srd", "clase", "fighter")

    assert str(identidad) == "srd:clase:fighter"
    assert IdentidadCanonica.parse(str(identidad)) == identidad
    assert hash(IdentidadCanonica.parse(str(identidad))) == hash(identidad)

    otra = IdentidadCanonica("campaign_aurora", "especie", "elfo_del_bosque")
    assert str(otra) == "campaign_aurora:especie:elfo_del_bosque"
    assert IdentidadCanonica.parse(str(otra)) == otra

    # Igualdad/hash como value object: una copia parseada es la misma clave.
    assert len({identidad, IdentidadCanonica.parse("srd:clase:fighter")}) == 1


@pytest.mark.parametrize(
    "namespace, kind, local_id",
    [
        ("", "clase", "fighter"),
        ("srd", "", "fighter"),
        ("srd", "clase", ""),
        ("srd", "clase", "bad:colon"),
        ("Srd", "clase", "fighter"),
        ("srd", "Clase", "fighter"),
        ("srd", "clase", "Fighter"),
        ("srd", "clase", "cañeria"),
    ],
)
def test_t02_invalid_components_rejected(namespace: str, kind: str, local_id: str) -> None:
    with pytest.raises(ErrorIdentidad) as exc:
        IdentidadCanonica(namespace, kind, local_id)
    assert exc.value.codigo == "COMPONENTE_INVALIDO"


@pytest.mark.parametrize(
    "texto",
    ["a::b", ":k:id", "srd:clase:", ":clase:fighter", "a:b:c:d", "fighter", ""],
)
def test_t02_parse_malformed_or_invalid(texto: str) -> None:
    with pytest.raises(ErrorIdentidad) as exc:
        IdentidadCanonica.parse(texto)
    assert exc.value.codigo in {"MALFORMADA", "COMPONENTE_INVALIDO"}


def test_t03_deterministic_rejection_and_slug_canonicalization() -> None:
    # La identidad rechaza mayúscula, Unicode y separador (no transforma).
    with pytest.raises(ErrorIdentidad):
        IdentidadCanonica("SRD", "clase", "fighter")
    with pytest.raises(ErrorIdentidad):
        IdentidadCanonica("srd", "clase", "cañeria")
    with pytest.raises(ErrorIdentidad):
        IdentidadCanonica("srd", "clase", "a:b")

    # Mismo input ⇒ mismo output (determinismo), sin depender de locale.
    assert IdentidadCanonica("srd", "clase", "fighter") == IdentidadCanonica(
        "srd", "clase", "fighter"
    )

    # `slug_componente` sí es una normalización determinista (campaña, HC-3).
    assert slug_componente("Cañería") == "caneria"
    assert slug_componente("caneria") == "caneria"
    assert slug_componente("A-B") == "a_b"
    assert slug_componente("a_b") == "a_b"
    assert slug_componente("A-B") == slug_componente("a_b")

    assert namespace_campana("Cañería") == "campaign_caneria"
    assert namespace_campana("Cañería") == namespace_campana("caneria")
    # Distintos no se funden.
    assert namespace_campana("A") != namespace_campana("B")
    assert slug_componente("A") != slug_componente("B")


def test_t04_same_local_id_different_kind() -> None:
    clase = IdentidadCanonica("srd", "clase", "fighter")
    especie = IdentidadCanonica("srd", "especie", "fighter")

    assert clase != especie
    assert len({clase, especie}) == 2
    assert str(clase) != str(especie)


def test_t05_same_kind_id_different_namespace() -> None:
    srd = IdentidadCanonica("srd", "clase", "fighter")
    campana = IdentidadCanonica("campaign_aurora", "clase", "fighter")

    assert srd != campana
    assert len({srd, campana}) == 2
    assert str(srd) == "srd:clase:fighter"
    assert str(campana) == "campaign_aurora:clase:fighter"
