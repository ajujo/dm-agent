"""Tests de identidad determinista R1-05 (NK1.10 / NK4.7-ter).

Los `expected` se derivan de `uuid5` con el namespace literal del kernel, calculado
de forma **independiente** al módulo bajo prueba (no tautológicos).
"""

from __future__ import annotations

import uuid

import pytest

from dm_agent.nucleo.identidad import (
    NAMESPACE_R1_05,
    batch_id,
    commit_event_id,
    invocation_id,
    manifest_bootstrap_id,
    namespace_r1_05,
)

#: Namespace literal publicado por el kernel (NK1.10).
LITERAL = "7db4c14c-46af-5b81-a577-b220010a624c"


def test_namespace_literal_del_kernel():
    """`NAMESPACE_R1_05` es el literal publicado, no un valor de runtime (NK1.10)."""
    assert uuid.UUID(LITERAL) == NAMESPACE_R1_05
    assert NAMESPACE_R1_05.hex == LITERAL.replace("-", "")
    assert namespace_r1_05() == NAMESPACE_R1_05


def test_namespace_justificacion_auditable():
    """La fórmula del kernel reproduce el literal (auditabilidad, NK1.10)."""
    calculado = uuid.uuid5(uuid.NAMESPACE_URL, "dm-agent/namespace/r1-05")
    assert calculado == NAMESPACE_R1_05


def test_commit_event_id_formula():
    """`commit_event_id` == `uuid5(NS, f"{c}:{tx}:commit").hex` (NK1.10)."""
    esperado = uuid.uuid5(NAMESPACE_R1_05, "c1:tx1:commit").hex
    assert commit_event_id("c1", "tx1") == esperado


def test_manifest_bootstrap_id_formula():
    """`manifest_bootstrap_id` == `uuid5(NS, f"{c}:{tx}:manifest").hex` (NK1.10)."""
    esperado = uuid.uuid5(NAMESPACE_R1_05, "c1:tx1:manifest").hex
    assert manifest_bootstrap_id("c1", "tx1") == esperado


def test_batch_y_invocation_formulas():
    """`batch_id`/`invocation_id` siguen las fórmulas de NK4.7-ter."""
    b = uuid.uuid5(NAMESPACE_R1_05, "c1:tx1:batch:0").hex
    assert batch_id("c1", "tx1", "0") == b
    inv = uuid.uuid5(NAMESPACE_R1_05, f"tx1:{b}:2").hex
    assert invocation_id("tx1", b, 2) == inv


def test_determinismo_y_sin_uuid4():
    """Mismos inputs ⇒ mismo id; el id es hex de 32 y no depende del reloj."""
    assert commit_event_id("c1", "tx1") == commit_event_id("c1", "tx1")
    assert len(commit_event_id("c1", "tx1")) == 32
    assert invocation_id("tx1", "b", 0) != invocation_id("tx1", "b", 1)


@pytest.mark.parametrize("turno_tx", ["tx1", "tx2"])
def test_commit_distinto_por_tx(turno_tx: str):
    """Distinto `turno_tx_id` ⇒ distinto commit id (identidad de transacción)."""
    assert commit_event_id("c1", turno_tx) != commit_event_id("c1", "otro")
