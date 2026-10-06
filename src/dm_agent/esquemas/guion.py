"""Esquema `GuionAventura`: el modelo estructurado versionado de guion/escena (R2, H1).

H1 FROZEN: la **fuente canónica** del script es este modelo estructurado y versionado;
`guion.md` es una proyección derivada, legible y regenerable, y **no** existe round-trip
Markdown→modelo en R2.

Este módulo es **solo esquema** (W0): tipos, validación intrínseca de forma y el gate de
versión en el modelo. No carga ni escribe ficheros, no valida referencias cruzadas (eso
es `validar_guion`, W1) y no resuelve disclosure (W4). En particular, **no** hay writer
productivo: R2-A4 FROZEN dice que la autoría con evento es R5 y que R2 solo consume el
guion (`escribir_guion_por_texto` llega en W1 como escritor crudo auditado).

Separación script/runtime (R-03): todo lo de aquí es **script** (contenido inmutable).
El runtime vive en `M.escena_actual` / `M.capitulo_id` (punteros, R1-05/W6) y en
`Ficha.inventario`. No se modela aquí puerta abierta, objeto recogido ni descubrimiento
(R6).

Compatibilidad legacy (M2/M3-01): `Escena.riesgos`, `Escena.opciones_sugeridas`,
`Escena.efectos_de_entrada` (`EfectosEntrada`, universo exacto de cuatro claves) y
`GuionAventura.aliases_destino` existen para poder reproducir el comportamiento de las 8
escenas sin inventar hechos del mundo. `Escena.iluminacion = None` significa **NOT
SPECIFIED BY SCRIPT**: no se infiere luz ni oscuridad.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

#: Versión del formato de `guion_estructurado.json`. Espejo de `Aventura`/`Campaña`: sube
#: cuando un ticket añada campos incompatibles y ese bump lleva migración propia; R2 no lo
#: sube (introduce el formato, no hay nada que migrar).
VERSION_ESQUEMA_GUION = 1

#: Un id de escena es un **slug** (minúsculas, dígitos y guion bajo): es el valor que
#: `EstadoPartida.escena_actual` guarda, así que su forma es contrato con R1-05.
_SLUG = re.compile(r"^[a-z][a-z0-9_]*$")


def _exigir_slug(campo: str, valor: str) -> str:
    if not _SLUG.match(valor):
        raise ValueError(
            f"`{campo}` debe ser un slug de escena (minúsculas, dígitos y '_', empezando "
            f"por letra, sin prefijo) y viene {valor!r}"
        )
    return valor


def _exigir_prefijo(prefijo: str, campo: str, valor: str) -> str:
    if not valor.startswith(prefijo) or len(valor) <= len(prefijo):
        raise ValueError(
            f"`{campo}` debe empezar por el prefijo {prefijo!r} y no ser solo el prefijo; "
            f"viene {valor!r}"
        )
    return valor


class Visibilidad(StrEnum):
    """Visibilidad de un dato de guion.

    `OCULTO` significa **no proyectable en R2** (LOW-1): no hay `revelar_requisito` en R2
    (campo especulativo sin consumer); la revelación por descubrimiento es R6. Hasta
    entonces `OCULTO` es indiferenciable de ausente para el runtime.
    """

    JUGADOR = "jugador"
    OCULTO = "oculto"
    DM = "dm"


class TipoAcceso(StrEnum):
    """Tipo físico de un acceso de escena."""

    PUERTA = "puerta"
    VENTANA = "ventana"
    ARCO = "arco"
    ESCALERA = "escalera"
    PASAJE = "pasaje"
    SALIDA = "salida"


class TipoRequisito(StrEnum):
    """Vocabulario cerrado de requisitos. No es un DSL: cuatro formas declaradas."""

    OBJETO = "objeto"
    CONDICION = "condicion"
    ESCENA_VISITADA = "escena_visitada"
    FLAG = "flag"


class Requisito(BaseModel):
    """Condición que un acceso exige. La evaluación es del runtime, no del esquema."""

    model_config = ConfigDict(extra="forbid")

    tipo: TipoRequisito
    ref: str = Field(description="ID estable del requisito.")
    descripcion: str = ""
    mensaje_fallo: str = ""

    @model_validator(mode="after")
    def _validar_condicion(self) -> Requisito:
        """LOW-12: `CONDICION` exige `ref` no vacío (se evalúa contra condiciones de `Ficha`).

        No se construye un evaluador ni un vocabulario de condiciones aquí: solo se rechaza
        la forma que no sería determinista de evaluar.
        """
        if self.tipo is TipoRequisito.CONDICION and not self.ref.strip():
            raise ValueError(
                "`Requisito(tipo=condicion)` exige `ref` no vacío: una condición sin nombre "
                "no se puede evaluar de forma determinista"
            )
        return self


class Cerradura(BaseModel):
    """Estado **inicial** de una cerradura de script (el estado mutable es R6)."""

    model_config = ConfigDict(extra="forbid")

    requisito: Requisito
    estado_inicial: Literal["cerrada", "abierta"] = "cerrada"


class Acceso(BaseModel):
    """Acceso físico de una escena (puerta/ventana/salida/…)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    nombre: str
    tipo: TipoAcceso
    destino_escena_id: str | None = None  # None = salida sin destino (p. ej. ventana ciega)
    requisito: Requisito | None = None
    cerradura: Cerradura | None = None
    visibilidad: Visibilidad = Visibilidad.JUGADOR
    bidireccional: bool = True
    #: Alias **locales** de este acceso (resolución estructurada, W5). Nunca preceden al
    #: índice global `GuionAventura.aliases_destino`.
    alias: list[str] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("acc:", "id", valor)

    @field_validator("destino_escena_id")
    @classmethod
    def _validar_destino(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        return _exigir_slug("destino_escena_id", valor)


class ObjetoEscena(BaseModel):
    """Objeto definido en una escena (contenido; la posesión vive en `Ficha.inventario`)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    nombre: str
    descripcion: str = ""
    tipo: Literal["objeto", "llave", "tesoro", "consumible"] = "objeto"
    visibilidad: Visibilidad = Visibilidad.JUGADOR
    recogible: bool = True

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("obj:", "id", valor)


class EfectosEntrada(BaseModel):
    """Efectos de entrada **autorados** (formalización exacta de los dicts legacy).

    Semántica: `None` = la clave **no existía** en el contenido autorado; `False` =
    existía con valor `False`. `a_dict()` reconstruye el dict legacy exacto omitiendo las
    claves `None`. No es un motor de reglas ni muta estado (preserva cada key/value hoy
    asertado: `cambia_hp`, `requiere_llave`, `pierde_tiempo`, `revela_peligro`).
    """

    model_config = ConfigDict(extra="forbid")

    cambia_hp: bool | None = None
    requiere_llave: bool | None = None
    pierde_tiempo: bool | None = None
    revela_peligro: bool | None = None

    def a_dict(self) -> dict[str, bool]:
        """Reconstruye el dict legacy: omite `None`, conserva `False` explícito."""
        return {clave: valor for clave, valor in self.model_dump().items() if valor is not None}


class Iluminacion(BaseModel):
    """Iluminación **autorada** de una escena."""

    model_config = ConfigDict(extra="forbid")

    nivel: Literal["brillante", "tenue", "oscuridad"]
    descripcion: str = ""
    fuente: str | None = None


class Escena(BaseModel):
    """Definición física de una escena (**script**, inmutable)."""

    model_config = ConfigDict(extra="forbid")

    id: str  # slug: "sotano", … (compatibilidad con `M.escena_actual`)
    titulo: str
    orden: int = Field(ge=0)
    descripcion: str
    #: None = NOT SPECIFIED BY SCRIPT (no se infiere brillo/oscuridad). Solo las fixtures
    #: de capacidad aportan `Iluminacion` cuando tienen evidencia.
    iluminacion: Iluminacion | None = None
    #: Legacy/player content formalizado (no es topología física; NO se interpreta
    #: automáticamente como `Acceso`). Preserva orden/texto/cardinalidad.
    opciones_sugeridas: list[str] = Field(default_factory=list)
    riesgos: list[str] = Field(default_factory=list)
    #: Forma exacta de los `efectos_de_entrada` autorados (no rules engine).
    efectos_de_entrada: EfectosEntrada = Field(default_factory=EfectosEntrada)
    accesos: list[Acceso] = Field(default_factory=list)
    objetos: list[ObjetoEscena] = Field(default_factory=list)
    npcs: list[str] = Field(default_factory=list)  # refs a NpcGuion.id
    encuentro_id: str | None = None
    tesoros: list[str] = Field(default_factory=list)  # refs a Tesoro.id
    flags: list[str] = Field(default_factory=list)  # flags canónicas; NO efectos legados
    visibilidad: Visibilidad = Visibilidad.JUGADOR

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_slug("id", valor)


class Capitulo(BaseModel):
    """Unidad de disclosure con orden. Contiene escenas."""

    model_config = ConfigDict(extra="forbid")

    id: str
    titulo: str
    orden: int = Field(ge=0)
    resumen: str
    escenas: list[Escena]
    visibilidad: Visibilidad = Visibilidad.JUGADOR

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("cap:", "id", valor)


class NpcGuion(BaseModel):
    """NPC de guion. `secreto` es DM-only; sin stats de combate (R4)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    nombre: str
    rol: str = ""
    descripcion: str = ""
    secreto: str = ""
    visibilidad: Visibilidad = Visibilidad.DM

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("npj:", "id", valor)


class Encuentro(BaseModel):
    """Encuentro de guion: referencias a enemigos, sin mecánica (stats son R4)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    descripcion: str
    enemigos: list[str] = Field(default_factory=list)
    visibilidad: Visibilidad = Visibilidad.DM

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("enc:", "id", valor)


class Tesoro(BaseModel):
    """Tesoro de guion: referencias a objetos, sin economía (R4)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    nombre: str
    descripcion: str = ""
    objetos: list[str] = Field(default_factory=list)
    visibilidad: Visibilidad = Visibilidad.DM

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("tes:", "id", valor)


class Hito(BaseModel):
    """Hito de timeline. Sin motor temporal: solo orden y referencia."""

    model_config = ConfigDict(extra="forbid")

    id: str
    orden: int = Field(ge=0)
    tipo: str
    descripcion: str = ""
    referencia_id: str | None = None

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("hit:", "id", valor)


class Final(BaseModel):
    """Final de guion con su condición (evaluación futura, no en el esquema)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    titulo: str
    descripcion: str
    condicion: Requisito | None = None
    visibilidad: Visibilidad = Visibilidad.DM

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        return _exigir_prefijo("fin:", "id", valor)


class GuionAventura(BaseModel):
    """Modelo estructurado versionado completo de una aventura (fuente canónica H1)."""

    model_config = ConfigDict(extra="forbid")

    aventura_id: str
    campaña_id: str
    titulo: str
    version_schema: int = VERSION_ESQUEMA_GUION
    capitulo_inicial_id: str
    flags_declaradas: list[str] = Field(default_factory=list)
    #: D) Índice global de alias de destino (frase → escena_id), context-free, espejo de
    #: `ALIAS_DESTINO`. NO sustituye a los alias locales de `Acceso`.
    aliases_destino: dict[str, str] = Field(default_factory=dict)
    capitulos: list[Capitulo]
    npcs: list[NpcGuion] = Field(default_factory=list)
    encuentros: list[Encuentro] = Field(default_factory=list)
    tesoros: list[Tesoro] = Field(default_factory=list)
    timeline: list[Hito] = Field(default_factory=list)
    finales: list[Final] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validar_version(self) -> GuionAventura:
        """Gate estricto de versión, espejo de `Aventura`: rechaza cualquier valor ≠ 1.

        No se rechaza solo `> 1`: no sabemos interpretar un 2, así que un 2 en disco es una
        anomalía que debe abortar. Un 0 o un negativo denuncian un escritor roto. El mensaje
        **contiene** «migración» porque es la salida ruidosa que exige el gate.
        """
        if self.version_schema != VERSION_ESQUEMA_GUION:
            raise ValueError(
                f"`guion_estructurado.json` declara version_schema={self.version_schema} y "
                f"este programa solo entiende la {VERSION_ESQUEMA_GUION}; se requiere una "
                f"migración antes de leer el guion de la aventura {self.aventura_id!r}"
            )
        return self
