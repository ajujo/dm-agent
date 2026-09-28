"""Contrato base de herramientas (tools).

Una `Herramienta` es un handler determinista con:
- nombre único (`<toolset>.<accion>`)
- schema JSON de parámetros
- declaración de qué lee y qué modifica del estado
- capacidad declarada (`PUBLIC`/`INTERNAL`)
- gate de disponibilidad
- ejecución que devuelve `ResultadoHerramienta`
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from dm_agent.nucleo.eventos import Evento

#: Capacidad **declarada** por una tool (NK11.1). Sólo estos dos valores son normativos.
#: `Herramienta` **no** declara el atributo en el `Protocol` (las implementaciones
#: existentes siguen con sus seis miembros); el default normativo `PUBLIC` lo aplica
#: `capacidad_de`. Una tool puede declarar `capacidad: str = CAPACIDAD_INTERNAL` como
#: atributo de clase para oponerse al default.
CAPACIDAD_PUBLIC = "PUBLIC"
CAPACIDAD_INTERNAL = "INTERNAL"
#: Capacidad **solicitada** por un borde externo (`/tool`, LLM, comandos cómodos). No es
#: una capacidad de tool: es el valor con el que `dispatch_api` decide el gate (NK11.1).
CAPACIDAD_EXTERNAL = "EXTERNAL"


def capacidad_de(h: Any) -> str:
    """Capacidad declarada de una herramienta; default normativo `PUBLIC` (NK11.1).

    Las implementaciones existentes **no** declaran `capacidad` y el `Protocol` no se lo
    impone: el default `PUBLIC` no rompe ninguna (NK11.1). El default es el valor
    seguro para el gate: sólo una declaración explícita `INTERNAL` (o un valor distinto
    de `PUBLIC`) impide la invocación externa.
    """
    return getattr(h, "capacidad", CAPACIDAD_PUBLIC)


@dataclass(slots=True)
class ResultadoHerramienta:
    ok: bool
    datos: dict[str, Any] = field(default_factory=dict)
    eventos: list[Evento] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


@runtime_checkable
class Herramienta(Protocol):
    nombre: str
    descripcion: str
    schema: dict[str, Any]
    requiere: list[str]
    modifica: list[str]

    def disponible(self, ctx: Any) -> tuple[bool, str]: ...

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta: ...
