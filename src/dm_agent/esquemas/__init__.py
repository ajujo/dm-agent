"""Esquemas de datos compartidos (pydantic v2).

F3.1: esquemas base de estado mecánico — `Ficha`, `EstadoPartida`, `Evento`. R1-01 añade
`Campaña`, el contenedor versionado de campaña (`docs/esquemas/campaña.md`). R1-02 añade
`Aventura` con su ciclo de seis estados (`docs/esquemas/aventura.md`); reexporta también la
tabla de aristas y su consulta porque son la única autoridad del ciclo (§12). Solo modelos
y validaciones; las tools que los manipulan llegan en F3.3+ y las de aventura en R1-03.
"""

from dm_agent.esquemas.aventura import (
    TRANSICIONES_DE_AVENTURA,
    VERSION_ESQUEMA_AVENTURA,
    Aventura,
    AventuraEstado,
    es_transicion_legal,
)
from dm_agent.esquemas.campaña import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.esquemas.estado import EstadoPartida, FaseActual
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario

__all__ = [
    "Atributos",
    "Aventura",
    "AventuraEstado",
    "Campaña",
    "EstadoPartida",
    "Evento",
    "FaseActual",
    "Ficha",
    "ObjetoInventario",
    "TRANSICIONES_DE_AVENTURA",
    "VERSION_ESQUEMA_AVENTURA",
    "VERSION_ESQUEMA_CAMPAÑA",
    "crear_evento",
    "es_transicion_legal",
]
