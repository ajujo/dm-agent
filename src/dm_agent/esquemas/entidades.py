"""Esquemas de entidades narrativas estructuradas (F4.6).

Complementan la bitácora narrativa (F4.1): la bitácora responde **qué pasó**;
las entidades responden **quién existe, dónde está, qué sabemos y qué queda
pendiente**. Son estado estructurado *actual* (no append-only): guardar con un
`id` ya existente reemplaza la entidad.

Tipos mínimos: `PNJ`, `Lugar`, `Pista`, `Objetivo`, `FrenteAbierto`. Sin
relaciones complejas, sin facciones, sin mapas: solo lo necesario para dar
continuidad a una campaña narrativa en solitario (D17).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from dm_agent.esquemas.comun import CadenaNoVacia


class EntidadBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    descripcion: str = ""
    estado: str = ""
    tags: list[str] = Field(default_factory=list)
    importancia: int = Field(ge=1, le=5, default=3)
    notas: str = ""
    version_schema: int = 1


class PNJ(EntidadBase):
    rol: str | None = None
    actitud: str | None = None
    ubicacion_id: str | None = None
    relacion_con_personaje: str | None = None


class Lugar(EntidadBase):
    tipo: str | None = None
    conectado_con: list[str] = Field(default_factory=list)


class Pista(EntidadBase):
    origen: str | None = None
    relacionada_con: str | None = None
    resuelta: bool = False


class Objetivo(EntidadBase):
    prioridad: int | None = None
    relacionado_con: str | None = None


class FrenteAbierto(EntidadBase):
    amenaza: str | None = None
    reloj: int | None = Field(default=None, ge=0, le=6)
    consecuencias: str | None = None
    relacionado_con: str | None = None


#: Subtipos persistibles en `entidades/<tipo>.json`, del más específico (más
#: campos propios) al más genérico. `EntidadBase` es `extra="forbid"`, así que
#: una lista heterogénea hay que decodificarla por forma.
_SUBTIPOS: tuple[type[EntidadBase], ...] = (PNJ, Lugar, Pista, Objetivo, FrenteAbierto, EntidadBase)

#: Cualquier entidad persistible, tipada como unión para que `.id` y `.nombre`
#: estén disponibles sin `getattr` (regla AST R5/R6 de R0-03).
SubtipoEntidad = PNJ | Lugar | Pista | Objetivo | FrenteAbierto | EntidadBase


def pnj_desde_crudo(crudo: dict[str, object]) -> SubtipoEntidad:
    """Decodifica una entidad ya persistida según su subtipo real.

    `GestorTransiciones` proyecta el fichero de entidades (lee la lista actual,
    aplica el reemplazo por `id` y valida el texto resultante) y necesita
    reconstruir las entidades vecinas sin perder sus campos propios; un `PNJ`
    validado como `EntidadBase` rechazaría `rol`/`actitud`/…. Se elige el
    subtipo con más campos propios presentes, sin `getattr` dinámico.

    El tipo de retorno es la unión de subtipos (no `EntidadBase`), de modo que
    quien proyecta conserva `.id`/`.importancia` tipados y puede devolver la
    lista a `Sequence[BaseModel]` sin perder el tipado.
    """
    claves = set(crudo)
    for subtipo in _SUBTIPOS:
        propios = set(subtipo.model_fields) - set(EntidadBase.model_fields)
        if subtipo is EntidadBase or propios <= claves:
            return subtipo.model_validate(crudo)
    raise AssertionError("inalcanzable: EntidadBase valida cualquier forma")
