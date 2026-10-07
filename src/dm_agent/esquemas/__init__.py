"""Esquemas de datos compartidos (pydantic v2).

F3.1: esquemas base de estado mecánico — `Ficha`, `EstadoPartida`, `Evento`. R1-01 añade
`Campaña`, el contenedor versionado de campaña (`docs/esquemas/campaña.md`). R1-02 añade
`Aventura` con su ciclo de seis estados (`docs/esquemas/aventura.md`); reexporta también la
tabla de aristas y su consulta porque son la única autoridad del ciclo (§12), y en R1-03
los dos constructores puros del evento de aventura con sus constantes de tipo cerradas.
R1-04 añade `CampañaSeleccionada`, el puntero versionado que el selector persistente de
campaña guarda en `storage/seleccion_campana.json`, con su serializador.
R3-01 (W1) añade `Catalogo`, la forma del catálogo SRD-lite con fuente a nivel de catálogo.
Solo modelos y validaciones; las tools que los manipulan llegan en F3.3+ y las de
aventura en R1-03.
"""

from dm_agent.esquemas.aventura import (
    TIPO_EVENTO_AVENTURA_CREADA,
    TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO,
    TRANSICIONES_DE_AVENTURA,
    VERSION_ESQUEMA_AVENTURA,
    Aventura,
    AventuraEstado,
    es_transicion_legal,
    evento_aventura_creada,
    evento_aventura_estado_cambiado,
)
from dm_agent.esquemas.campana import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.esquemas.catalogo import (
    VERSION_ESQUEMA_CATALOGO,
    Catalogo,
    EntradaClase,
    EntradaEspecie,
    EntradaTrasfondo,
    FuenteCatalogo,
    ItemEquipoInicial,
    PaqueteCreacion,
)
from dm_agent.esquemas.estado import VERSION_ESQUEMA_ESTADO, EstadoPartida, FaseActual
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import (
    Atributos,
    Ficha,
    ObjetoInventario,
    ProcedenciaMecanica,
    ProcedenciaValor,
)
from dm_agent.esquemas.guion import (
    VERSION_ESQUEMA_GUION,
    Acceso,
    Capitulo,
    Cerradura,
    EfectosEntrada,
    Encuentro,
    Escena,
    Final,
    GuionAventura,
    Hito,
    Iluminacion,
    NpcGuion,
    ObjetoEscena,
    Requisito,
    Tesoro,
    TipoAcceso,
    TipoRequisito,
    Visibilidad,
)
from dm_agent.esquemas.personaje import BorradorPersonaje, EleccionesPersonaje
from dm_agent.esquemas.seleccion_campana import (
    VERSION_ESQUEMA_SELECCION,
    CampañaSeleccionada,
    texto_seleccion_persistido,
)

__all__ = [
    "Atributos",
    "Aventura",
    "AventuraEstado",
    "Campaña",
    "CampañaSeleccionada",
    "Catalogo",
    "EntradaClase",
    "EntradaEspecie",
    "EntradaTrasfondo",
    "FuenteCatalogo",
    "ItemEquipoInicial",
    "PaqueteCreacion",
    "EstadoPartida",
    "Evento",
    "FaseActual",
    "Ficha",
    "BorradorPersonaje",
    "EleccionesPersonaje",
    "Acceso",
    "Capitulo",
    "Cerradura",
    "EfectosEntrada",
    "Encuentro",
    "Escena",
    "Final",
    "GuionAventura",
    "Hito",
    "Iluminacion",
    "ObjetoEscena",
    "ObjetoInventario",
    "ProcedenciaMecanica",
    "ProcedenciaValor",
    "NpcGuion",
    "Requisito",
    "Tesoro",
    "TipoAcceso",
    "TipoRequisito",
    "Visibilidad",
    "TIPO_EVENTO_AVENTURA_CREADA",
    "TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO",
    "TRANSICIONES_DE_AVENTURA",
    "VERSION_ESQUEMA_AVENTURA",
    "VERSION_ESQUEMA_CAMPAÑA",
    "VERSION_ESQUEMA_CATALOGO",
    "VERSION_ESQUEMA_ESTADO",
    "VERSION_ESQUEMA_GUION",
    "VERSION_ESQUEMA_SELECCION",
    "crear_evento",
    "es_transicion_legal",
    "evento_aventura_creada",
    "evento_aventura_estado_cambiado",
    "texto_seleccion_persistido",
]
