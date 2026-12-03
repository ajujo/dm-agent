"""Esquema `Catalogo`: forma del catálogo SRD-lite de R3 (W1).

Este módulo es **solo forma** (W1). Fija la estructura que W2 materializará con el
subconjunto integrado congelado de H2 (4 clases, 4 especies, 4 trasfondos) y que W4
consumirá para construir una `Ficha`. **No** materializa contenido —no hay ninguna
entrada real aquí— ni introduce mecánica de R4 (18 habilidades, salvaciones, hechizos,
daño, equipo rico o progresión).

Fuente a nivel de catálogo (F-6). La identidad de la fuente (`sistema`, `version`,
`licencia`, `atribucion`, `idioma`) vive **una sola vez** en `Catalogo.fuente`. Las
entradas de clase/especie/trasfondo **no** la duplican: `extra="forbid"` rechaza una
`fuente` por entrada. Así hay una única autoridad de fuente y no una copia por dato.

IDs de entrada. `id` es la autoridad de identidad (ID de máquina estable, slug); el
`nombre` es presentación. El gate de `version_schema` vive en el modelo para que lo
apliquen a la vez quien lee y quien escribe, igual que `Campaña`/`GuionAventura`.

Límites R3/R4. El `PaqueteCreacion` solo transporta los hechos mínimos de creación que
R3-A6 permite: identidad del equipo inicial, la aritmética de CA de nivel 1
(`ca_base_equipo`, `tope_destreza`, `escudo`) y una `sugerencia_atributos`. No es un
motor de equipo: R4-04 lo generaliza. `competencias` no aparece aquí (R3-A3/R4-01) y
`es_lanzador` es identidad de clase, sin conjuros (R3-A5/H3).
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia
from dm_agent.esquemas.ficha import Atributos, CategoriaObjeto

TipoResolucionConjuro = Literal[
    "ataque_conjuro",
    "salvacion",
    "impacto_auto",
    "curacion",
    "curacion_condicion",
    "buff",
    "utilidad",
]
AtributoCaracteristica = Literal[
    "fuerza",
    "destreza",
    "constitucion",
    "inteligencia",
    "sabiduria",
    "carisma",
]
FrecuenciaRasgo = Literal["pasivo", "descanso_corto", "descanso_largo", "combate"]

#: Versión del formato del catálogo. Sube solo cuando un campo nuevo lo exija, con su
#: migración (AGENTS.md §10). W1 introduce el formato: no hay nada que migrar, así que
#: nace en 1.
VERSION_ESQUEMA_CATALOGO = 1

#: Un id de catálogo es un **slug** (minúsculas, dígitos y guion bajo, empezando por
#: letra): es la autoridad de identidad que R4 mapeará a reglas y que la `Ficha`
#: guardará como `*_id` (W3). El nombre legible va en `nombre`, nunca en `id`.
_SLUG = re.compile(r"^[a-z][a-z0-9_]*$")


def _exigir_slug(campo: str, valor: str) -> str:
    """Rechaza un id que no sea slug. El error nombra el campo y el valor."""
    if not _SLUG.match(valor):
        raise ValueError(
            f"`{campo}` debe ser un slug estable (minúsculas, dígitos y '_', empezando "
            f"por letra) y viene {valor!r}"
        )
    return valor


class FuenteCatalogo(BaseModel):
    """Identidad de la fuente del catálogo. Única, a nivel de catálogo (F-6).

    Espeja las condiciones de cierre de R3-01 (`H2-FROZEN.md`): sistema, versión,
    licencia, atribución e idioma. No hay `fuente` por entrada.
    """

    model_config = ConfigDict(extra="forbid")

    sistema: CadenaNoVacia = Field(description="Sistema normativo, p. ej. 'srd_5.2.1'.")
    version: CadenaNoVacia = Field(description="Versión del documento, p. ej. '5.2.1'.")
    licencia: CadenaNoVacia = Field(description="Licencia de la fuente, p. ej. 'CC-BY-4.0'.")
    atribucion: CadenaNoVacia = Field(description="Texto de atribución exigido por la licencia.")
    idioma: CadenaNoVacia = Field(description="Idioma de la fuente, p. ej. 'es'.")


class ItemEquipoInicial(BaseModel):
    """Identidad de un objeto del equipo inicial. Sin mecánica de R4-04."""

    model_config = ConfigDict(extra="forbid")

    objeto_id: CadenaNoVacia = Field(description="ID estable del objeto dentro del paquete.")
    nombre: CadenaNoVacia
    cantidad: int = Field(ge=1)
    equipado: bool = False


class PaqueteCreacion(BaseModel):
    """Datos de creación de nivel 1 que el catálogo aporta por clase.

    Solo lo necesario para que W4 pueda construir una `Ficha` válida con valores
    respaldados por la fuente (R3-A6): el equipo inicial, la aritmética de CA de la
    armadura de partida y una sugerencia de los seis atributos. No calcula nada.
    """

    model_config = ConfigDict(extra="forbid")

    equipo_inicial: list[ItemEquipoInicial] = Field(default_factory=list)
    ca_base_equipo: int = Field(ge=0, description="CA base de la armadura inicial.")
    tope_destreza: int = Field(ge=0, description="Tope de Destreza de la armadura inicial.")
    escudo: int = Field(ge=0, description="Bonus de escudo del paquete (0 si no lleva).")
    sugerencia_atributos: Atributos


class EntradaClase(BaseModel):
    """Entrada de clase: identidad, dado de golpe, lanzador y paquete de creación."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    descripcion: CadenaNoVacia
    dado_golpe: int = Field(gt=0, description="Dado de golpe como entero, p. ej. 10 para d10.")
    es_lanzador: bool = Field(description="Identidad de lanzador; R3 no modela conjuros.")
    paquete_creacion: PaqueteCreacion

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)


class EntradaEspecie(BaseModel):
    """Entrada de especie: identidad + presentación (mínimo de H2, C1)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    descripcion: CadenaNoVacia

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)


class EntradaTrasfondo(BaseModel):
    """Entrada de trasfondo: identidad + presentación (mínimo de H2, C1)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    descripcion: CadenaNoVacia

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)


class EntradaObjeto(BaseModel):
    """Entrada de objeto del compendio R4 (`kind="objeto"`)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    categoria: CategoriaObjeto
    descripcion: CadenaNoVacia
    dano: CadenaNoVacia | None = None
    tipo_dano: CadenaNoVacia | None = None
    propiedades: list[CadenaNoVacia] = Field(default_factory=list)
    ca_base: int | None = Field(default=None, ge=0)
    tope_destreza: int | None = Field(default=None, ge=0)
    bono_ca: int = Field(default=0, ge=0)
    curacion: CadenaNoVacia | None = None
    valor_oro: int = Field(ge=0, default=0)

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)


class EntradaConjuro(BaseModel):
    """Entrada de conjuro del compendio R4 (`kind="conjuro"`)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    nivel: int = Field(ge=0, le=3)
    coste_huecos: int = Field(ge=0, le=3)
    clases: list[CadenaNoVacia] = Field(min_length=1)
    tipo_resolucion: TipoResolucionConjuro
    atributo_salvacion: AtributoCaracteristica | None = None
    mitad_en_exito: bool = False
    dano: CadenaNoVacia | None = None
    dano_nv5: CadenaNoVacia | None = None
    tipo_dano: CadenaNoVacia | None = None
    curacion: CadenaNoVacia | None = None
    condicion_aplicada: CadenaNoVacia | None = None
    descripcion: CadenaNoVacia

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)

    @field_validator("clases")
    @classmethod
    def _validar_clases(cls, valor: list[str]) -> list[str]:
        return [_exigir_slug("clases", c) for c in valor]

    @model_validator(mode="after")
    def _validar_coherencia_conjuro(self) -> EntradaConjuro:
        if self.nivel == 0 and self.coste_huecos != 0:
            raise ValueError("los trucos de nivel 0 deben tener coste_huecos=0")
        if self.nivel > 0 and self.coste_huecos == 0:
            raise ValueError("los conjuros de nivel >= 1 deben tener coste_huecos >= 1")
        if self.tipo_resolucion == "salvacion" and self.atributo_salvacion is None:
            raise ValueError("un conjuro de tipo 'salvacion' requiere 'atributo_salvacion'")
        return self


class EntradaRasgo(BaseModel):
    """Entrada de rasgo de clase/nivel del compendio R4 (`kind="rasgo"`)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    clases_permitidas: list[CadenaNoVacia] = Field(default_factory=list)
    frecuencia: FrecuenciaRasgo
    descripcion: CadenaNoVacia

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)

    @field_validator("clases_permitidas")
    @classmethod
    def _validar_clases_permitidas(cls, valor: list[str]) -> list[str]:
        return [_exigir_slug("clases_permitidas", c) for c in valor]


class Catalogo(BaseModel):
    """Catálogo SRD-lite versionado: forma completa de la fuente y sus entradas."""

    model_config = ConfigDict(extra="forbid")

    version_schema: int = VERSION_ESQUEMA_CATALOGO
    fuente: FuenteCatalogo
    clases: list[EntradaClase] = Field(default_factory=list)
    especies: list[EntradaEspecie] = Field(default_factory=list)
    trasfondos: list[EntradaTrasfondo] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validar_version(self) -> Catalogo:
        """Rechaza cualquier `version_schema` ≠ 1, hacia arriba y hacia abajo.

        No se rechaza solo `> 1`: no sabemos interpretar un 2, así que un 2 en disco es
        una anomalía que debe abortar. Un 0 o un negativo denuncian un escritor roto.
        Espejo del gate de `Campaña`/`GuionAventura`.
        """
        if self.version_schema != VERSION_ESQUEMA_CATALOGO:
            raise ValueError(
                f"el catálogo declara version_schema={self.version_schema} y este programa "
                f"solo entiende la {VERSION_ESQUEMA_CATALOGO}; se requiere una migración "
                "antes de leerlo"
            )
        return self

    @model_validator(mode="after")
    def _validar_ids_unicos(self) -> Catalogo:
        """Exige IDs únicos **dentro de cada categoría**.

        La unicidad se aplica por categoría porque las búsquedas (`obtener_clase`,
        `obtener_especie`, `obtener_trasfondo`) son por categoría y la `Ficha` guarda
        cada identidad en un campo distinto (`clase_id`/`especie_id`/`trasfondo_id`): dos
        categorías pueden compartir un id sin ambigüedad. Lo que no puede haber es dos
        entradas con el mismo id en la misma categoría.
        """
        categorias = (
            ("clases", self.clases),
            ("especies", self.especies),
            ("trasfondos", self.trasfondos),
        )
        for nombre, entradas in categorias:
            vistos: set[str] = set()
            for entrada in entradas:
                if entrada.id in vistos:
                    raise ValueError(f"id duplicado en `{nombre}`: {entrada.id!r}")
                vistos.add(entrada.id)
        return self
