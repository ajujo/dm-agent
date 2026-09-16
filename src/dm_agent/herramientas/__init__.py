"""Herramientas deterministas que el LLM puede invocar via tool_call.

Familias: `ficha`, `dados`, `hp_xp`, `condiciones`, `inventario`, `entidades`,
`combate`, `escena`, `exploracion`, `aventura` (la biblioteca de aventuras de R1-03:
crear, listar, seleccionar, pausar, archivar) y otras. Cada familia se construye con
su factory (`crear_tools_<familia>`); los `__all__` de este paquete no exponen las
factories.
"""

from dm_agent.herramientas.base import Herramienta, ResultadoHerramienta
from dm_agent.herramientas.registro import RegistroHerramientas

__all__ = ["Herramienta", "ResultadoHerramienta", "RegistroHerramientas"]
