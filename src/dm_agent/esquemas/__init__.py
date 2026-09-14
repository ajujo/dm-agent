"""Esquemas de datos compartidos (pydantic v2).

F3.1: esquemas base de estado mecánico — `Ficha`, `EstadoPartida`, `Evento`. R1-01 añade
`Campaña`, el contenedor versionado de campaña (`docs/esquemas/campaña.md`). Solo modelos y
validaciones; las tools que los manipulan llegan en F3.3+.
"""

from dm_agent.esquemas.campaña import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.esquemas.estado import EstadoPartida, FaseActual
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario

__all__ = [
    "Atributos",
    "Campaña",
    "EstadoPartida",
    "Evento",
    "FaseActual",
    "Ficha",
    "ObjetoInventario",
    "VERSION_ESQUEMA_CAMPAÑA",
    "crear_evento",
]
