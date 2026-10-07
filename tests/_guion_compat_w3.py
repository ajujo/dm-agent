"""Soporte de tests W3→W5: carga de la fixture A y reexport de la implementación PRODUCT.

Tras R2 W5, `proyectar_escena_compatibilidad` y `resolver_destino` son **producto**
(`dm_agent.herramientas.escena`). Este módulo solo conserva la carga de la fixture A para
los tests de equivalencia; ya no define una segunda verdad.
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.guion import Escena, GuionAventura
from dm_agent.herramientas.escena import (
    proyectar_escena_compatibilidad,
    resolver_destino,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"

__all__ = [
    "cargar_fixture",
    "escena_por_id",
    "proyectar_escena_compatibilidad",
    "resolver_destino",
]


def cargar_fixture(nombre: str = "guion_8_escenas.json") -> GuionAventura:
    return GuionAventura.model_validate_json((FIXTURES / nombre).read_text(encoding="utf-8"))


def escena_por_id(guion: GuionAventura, escena_id: str) -> Escena | None:
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            if escena.id == escena_id:
                return escena
    return None
