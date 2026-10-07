"""Esquemas de entrada del generador de personajes asistido (R3 W4).

`EleccionesPersonaje` es la entrada de creación: identidad de campaña, nombre, los tres
IDs canónicos del catálogo H2, nivel, atributos y equipo. Los campos de selección son
**opcionales** para que el dominio pueda representar un borrador incompleto y enumerar
lo que falta (`BorradorPersonaje.faltantes`); quien construye una `Ficha` exige que estén.

Este módulo es **solo forma**: no calcula valores, no carga el catálogo y no persiste.
El servicio puro vive en `dm_agent/personaje/creacion.py` (W4). W5 expone las tools
read-only y W6 la creación efectiva.

Límites R3/R4. No hay `competencias` (R4-01), hechizos (R4/H3), oro (R4-05) ni
progresión: `nivel` nace en 1 y R3 solo crea nivel 1.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from dm_agent.esquemas.catalogo import ItemEquipoInicial
from dm_agent.esquemas.comun import CadenaNoVacia
from dm_agent.esquemas.ficha import Atributos


class EleccionesPersonaje(BaseModel):
    """Selecciones de creación de un personaje (borrador o candidato completo).

    Los tres IDs canónicos y `atributos`/`equipo_inicial` son opcionales para representar
    un borrador parcial: el flujo rápido los completa desde el catálogo (sugerencia de
    atributos y paquete de equipo de la clase); el flujo completo los trae explícitos.
    `personaje_id` explícito es un slug; si falta, W4 lo deriva del nombre.
    """

    model_config = ConfigDict(extra="forbid")

    campaña_id: CadenaNoVacia
    personaje_id: str | None = None
    nombre: CadenaNoVacia
    clase_id: str | None = None
    especie_id: str | None = None
    trasfondo_id: str | None = None
    nivel: int = Field(default=1, ge=1, le=20)
    atributos: Atributos | None = None
    equipo_inicial: list[ItemEquipoInicial] | None = None
    historia: str = ""


class BorradorPersonaje(BaseModel):
    """Resultado del borrador: selecciones efectivas, faltantes y validez.

    `elecciones` es la versión efectiva (el flujo rápido ya trae rellenas la sugerencia de
    atributos y el paquete de equipo). `faltantes` enumera lo que impide construir la
    `Ficha` (selecciones ausentes o valores desconocidos) y `valido` es `not faltantes`.
    """

    model_config = ConfigDict(extra="forbid")

    elecciones: EleccionesPersonaje
    faltantes: list[str] = Field(default_factory=list)
    valido: bool
