"""Tests de `TestigoStorage`/`EntradaInventario` — W1b (R1-05-NK8.5).

Cubren la forma del testigo, la obligatoriedad de `sha256` para artefactos
existentes y la allowlist normativa `RESIDUE104_ALLOWED_WRITERS == ∅`. Sin
inventario físico (W2b).
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    RESIDUE104_ALLOWED_WRITERS,
    EntradaInventario,
    FronterasConfirmadasTestigo,
    MedidaEnBegin,
)
from dm_agent.esquemas.unidad import TestigoStorage as AlmacenTestigo


def _entrada(**over: object) -> EntradaInventario:
    base = {
        "ruta_rel": "campañas/c1/eventos.jsonl",
        "kind": "eventos",
        "id_logico": "eventos",
        "campaña_id": "c1",
        "clase_artefacto": "stream",
        "existe": True,
        "bytes": 10,
        "sha256": "a" * 64,
        "autoritativa": True,
    }
    base.update(over)
    return EntradaInventario(**base)


def _testigo(**over: object) -> AlmacenTestigo:
    base = {
        "campaña_id": "c1",
        "tipo_unidad": "TOOL",
        "medida_en_begin": MedidaEnBegin(
            M_path="campañas/c1/estado_partida.json",
            M_ausente=False,
            inventario=[_entrada()],
            fronteras_confirmadas=FronterasConfirmadasTestigo(),
        ),
        "layout": {"M_path": "campañas/c1/estado_partida.json"},
    }
    base.update(over)
    return AlmacenTestigo(**base)


def test_testigo_valido_round_trip() -> None:
    """Un `TestigoStorage` mínimo hace round-trip por JSON (NK8.5)."""
    t = _testigo()
    assert AlmacenTestigo.model_validate_json(t.model_dump_json()) == t


@pytest.mark.parametrize("tipo", ["TOOL", "CONTROL_CIERRE", "CONTROL_BOOTSTRAP"])
def test_testigo_acepta_tipos_con_testigo(tipo: str) -> None:
    """Los tres tipos que requieren testigo son representables (NK8.5)."""
    assert _testigo(tipo_unidad=tipo).tipo_unidad == tipo


def test_entrada_existente_sin_sha256_se_rechaza() -> None:
    """`sha256` es OBLIGATORIA para artefactos existentes (NK8.5)."""
    with pytest.raises(ValidationError):
        _entrada(existe=True, sha256=None)


def test_entrada_ausente_sin_sha256_es_valida() -> None:
    """Un artefacto ausente no exige `sha256` (NK8.5)."""
    e = _entrada(existe=False, bytes=0, sha256=None)
    assert e.sha256 is None


def test_entrada_kind_invalido_se_rechaza() -> None:
    """`kind` fuera del vocabulario cerrado ⇒ INVALID (NK8.5/NK1.5-ter)."""
    with pytest.raises(ValidationError):
        _entrada(kind="inventado")


def test_entrada_bytes_negativo_se_rechaza() -> None:
    """`bytes` es `int ≥ 0` (NK8.5)."""
    with pytest.raises(ValidationError):
        _entrada(bytes=-1)


def test_residue104_allowlist_es_vacia() -> None:
    """`RESIDUE104_ALLOWED_WRITERS == ∅` (NK1.11-bis; §A54)."""
    assert frozenset() == RESIDUE104_ALLOWED_WRITERS
    assert isinstance(RESIDUE104_ALLOWED_WRITERS, frozenset)


def test_campos_extra_en_testigo_se_rechazan() -> None:
    """`extra="forbid"` en el testigo."""
    with pytest.raises(ValidationError):
        _testigo(campo_que_no_existe=1)
