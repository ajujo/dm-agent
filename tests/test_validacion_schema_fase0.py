"""FASE 0 (bloque A): el seam read-only del registro usa el único validador (W8a).

Autoridad: kernel R1-05 NK11.5/R1-05-145; PLAN §W8a
(`tests/test_validacion_schema_fase0.py`). W8a **expone** el validador autoritativo
para FASE 0 por el **mismo** registro; la integración en el despacho productivo y el
gate de exposición llegan en **W8b** (PLAN §W8a rollback: «sin consumidor productivo
hasta W8b/W9»). Por eso este fichero prueba el seam, no el `dispatch` productivo.
"""

from __future__ import annotations

from typing import Any

import pytest

from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.registro import (
    HerramientaNoRegistrada,
    RegistroHerramientas,
)
from dm_agent.herramientas.validacion_schema import validar_argumentos_herramienta

_SCHEMA = {
    "type": "object",
    "properties": {
        "campana_id": {"type": "string"},
        "n": {"type": "integer", "minimum": 1},
    },
    "required": ["campana_id"],
    "additionalProperties": False,
}


class _ToolContada:
    nombre = "falsa.contada"
    descripcion = "doble con contador"
    requiere: list[str] = []
    modifica: list[str] = []
    schema = _SCHEMA
    capacidad = "PUBLIC"

    def __init__(self) -> None:
        self.llamadas: list[dict[str, Any]] = []

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        self.llamadas.append(dict(args))
        return ResultadoHerramienta(ok=True, datos={"args": dict(args)})


@pytest.fixture()
def registro_y_tool() -> tuple[RegistroHerramientas, _ToolContada]:
    tool = _ToolContada()
    registro = RegistroHerramientas()
    registro.registrar(tool)
    return registro, tool


def test_seam_fase0_usa_el_mismo_validador(
    registro_y_tool: tuple[RegistroHerramientas, _ToolContada],
) -> None:
    registro, tool = registro_y_tool
    args = {"campana_id": "A", "n": 0}
    assert registro.validar_argumentos("falsa.contada", args) == validar_argumentos_herramienta(
        tool, args
    )


def test_seam_fase0_resuelve_por_nombre_api(
    registro_y_tool: tuple[RegistroHerramientas, _ToolContada],
) -> None:
    registro, _ = registro_y_tool
    assert registro.resolver("falsa_contada").nombre == "falsa.contada"
    assert registro.validar_argumentos("falsa_contada", {"campana_id": "A"}).ok is True


def test_seam_fase0_tool_desconocida_fail_closed(
    registro_y_tool: tuple[RegistroHerramientas, _ToolContada],
) -> None:
    registro, _ = registro_y_tool
    with pytest.raises(HerramientaNoRegistrada):
        registro.validar_argumentos("no.existe", {})
    with pytest.raises(HerramientaNoRegistrada):
        registro.resolver("no_existe")


def test_seam_fase0_no_ejecuta_la_tool(
    registro_y_tool: tuple[RegistroHerramientas, _ToolContada],
) -> None:
    """Validar no es ejecutar: el seam no llama a `ejecutar` en ningún veredicto."""
    registro, tool = registro_y_tool
    assert registro.validar_argumentos("falsa.contada", {"campana_id": "A"}).ok is True
    assert registro.validar_argumentos("falsa.contada", {"campana_id": 7}).ok is False
    assert registro.validar_argumentos("falsa.contada", {}).ok is False
    assert registro.validar_argumentos("falsa.contada", {"campana_id": "A", "extra": 1}).ok is False
    assert tool.llamadas == []


def test_un_solo_validador_autoritativo(
    registro_y_tool: tuple[RegistroHerramientas, _ToolContada],
) -> None:
    """Mismo `(h.schema, args)` ⇒ mismo veredicto en el seam y en la función libre."""
    registro, tool = registro_y_tool
    for args in (
        {"campana_id": "A"},
        {"campana_id": "A", "n": 1},
        {"campana_id": "A", "n": 0},
        {"campana_id": 7},
        {"extra": 1},
        {},
    ):
        assert registro.validar_argumentos("falsa.contada", args) == validar_argumentos_herramienta(
            tool, args
        )


def test_w8a_no_implementa_gate_de_capacidad() -> None:
    """W8a **no** filtra por `capacidad` (el gate PUBLIC/INTERNAL es W8b, NK11.1 bloque B)."""

    class _ToolInternal(_ToolContada):
        nombre = "falsa.internal"
        capacidad = "INTERNAL"

    registro = RegistroHerramientas()
    registro.registrar(_ToolInternal())
    # El seam de W8a resuelve y valida sin mirar `capacidad`; el gate llega en W8b.
    assert registro.validar_argumentos("falsa.internal", {"campana_id": "A"}).ok is True


def test_turno_confirmar_sigue_no_registrada() -> None:
    """W8a no registra ni expone `turno.confirmar` (I-W13; el gate es W8b)."""
    registro = RegistroHerramientas()
    assert "turno.confirmar" not in registro
    with pytest.raises(HerramientaNoRegistrada):
        registro.validar_argumentos("turno_confirmar", {})
