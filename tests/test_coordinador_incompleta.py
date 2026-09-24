"""Unidad INCOMPLETA: es RECUPERABLE, nunca `INVALID` (NK8.3bis/NK12.5, N25/M2).

Una `U` `CLASE-A` con fase no terminal es un estado durable **válido y
recuperable**; `INVALID` se reserva a formas que ningún productor canónico puede
emitir. El trabajo se deriva de la fase (N26), nunca del disco.

Autoridad: kernel R1-05 NK8.3bis/NK12.5/NK3-bis/NK3-ter; PLAN W4.
"""

from __future__ import annotations

import pydantic
import pytest

from dm_agent.estado.validador_u import ContextoValidacion, validar_U
from tests._r1_05_harness import factories as f


def _ctx() -> ContextoValidacion:
    return ContextoValidacion(campaña_id=f.CAMPAÑA)


def test_clase_a_fase_no_terminal_es_valida_y_recuperable() -> None:
    """`CLASE-A` + fase legal no terminal ⇒ `VALID` (no `INVALID`, N25)."""
    u = f.u_normal(fase=f.FaseEjecucion.PREPARANDO)
    resultado = validar_U(_ctx(), u)
    assert resultado.ok is True
    assert resultado.clase == "CLASE_A"


def test_clase_a_produciendo_es_recuperable() -> None:
    """El contraejemplo de SK-1: `NORMAL` en `PRODUCIENDO` es recuperable."""
    u = f.u_normal(fase=f.FaseEjecucion.PRODUCIENDO)
    resultado = validar_U(_ctx(), u)
    assert resultado.ok is True


def test_fase_ilegal_para_tipo_es_invalida() -> None:
    """`NORMAL` con fase que su tipo no declara es una forma imposible (NK3-ter).

    La `U` no se puede ni construir: el schema la rechaza ⇒ `INVALID`.
    """
    with pytest.raises(pydantic.ValidationError):
        f.u_normal(fase=f.FaseEjecucion.CREANDO_OBJETIVO)


def test_efecto_intent_no_es_invalido() -> None:
    """Un efecto `INTENT` no adjudicado no invalida la `U` (NK5/NK12.5)."""
    artefacto = f"campañas/{f.CAMPAÑA}/narrativa/entradas.jsonl"
    efecto = f.efecto_append(
        effect_seq=0, bytes_canonicos=b'{"x":1}\n', offset_inicial=0, artefacto=artefacto
    )
    u = f.u_con_testigo_y_efecto(tipo_unidad="NORMAL", testigo=None, efecto=efecto)
    resultado = validar_U(_ctx(), u)
    assert resultado.ok is True
