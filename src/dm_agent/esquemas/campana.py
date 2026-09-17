"""Esquema `Campaña`: el contenedor persistente de la experiencia (R1-01).

`ARQUITECTURA.md` §5 y `GLOSARIO.md` definen la Campaña como el contenedor de toda
la partida; hasta R1-01 el nombre era solo un prefijo de ruta y una campaña nacía
por efecto colateral de un `mkdir` lateral (`GestorEstado.crear_campaña_si_no_existe`).

Cuatro campos, y cada dato omitido tiene dueño (`fichas/`, `entidades/`, `combates/`,
`estado_partida.json`) o no existe todavía (`Aventura` es R1-02, `checkpoint` es
R1-05). Un campo sin escritor y sin lector sería la creación parcial que este ticket
combate, escrita desde dentro del contenedor.

Es el **primer esquema del repo que valida su `version_schema`**: los demás aceptan
cualquier entero, así que una campaña escrita por una versión futura se reinterpretaba
como v1 y se corrompía en silencio. El gate vive aquí, en el modelo, de modo que lo
aplican a la vez quien lee (`cargar_campaña`) y quien escribe (el round-trip de
`GestorTransiciones._validar` sobre el texto).
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia

#: Versión del formato de `meta.json`. Sube solo cuando un campo nuevo lo exija, con su
#: migración en `scripts/migraciones/` (AGENTS.md §10). R1-03 **no** la sube: la aventura
#: activa se deriva de `aventuras/*/meta.json` y no hay puntero en este esquema
#: (ADR-0009 D-3). Mantener el comentario anterior era dejar una instrucción de diseño
#: contraria al invariante.
VERSION_ESQUEMA_CAMPAÑA = 1


def _ahora_utc() -> str:
    return datetime.now(UTC).isoformat()


class Campaña(BaseModel):
    """Contenedor versionado de una campaña (`campañas/<id>/meta.json`)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia = Field(description="Nombre simple de directorio; ver `_validar_id`.")
    nombre: CadenaNoVacia
    creado_en: CadenaNoVacia = Field(default_factory=_ahora_utc)
    version_schema: int = VERSION_ESQUEMA_CAMPAÑA

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        """Exige que el `id` sea un **nombre simple** de componente de ruta.

        No es una preferencia de saneamiento: el `id` se usa como componente de todas las rutas
        de la campaña, así que un `id` con separadores escribe fuera de `campañas/<id>`. Ejecutado
        antes de esta validación, `Campaña(id="../evil")` construía bien y
        `GestorEstado.ruta_meta("../evil")` devolvía `<raiz>/campañas/../evil/meta.json`, es decir
        `<raiz>/evil/meta.json`; con `/abs/x` devolvía directamente `/abs/x/meta.json`. El
        conmutador ya aplicaba este mismo criterio al otro segmento que se convierte en ruta —el
        `nombre_archivo` de `_ruta_del_escritor`—, y era incoherente que el criterio estuviera en
        la capa que escribe y no en el esquema que declara el dato.

        El invariante I-1 es `id == nombre del directorio`, y lo que hace este validador es que el
        `id` sea **capaz** de ser un nombre de directorio. El contraste `id` vs directorio lo hace
        `cargar_campaña` en la lectura, porque un fichero también llega del disco y ahí el `id` ya
        no es una entrada del llamador.

        Se replica la regla del conmutador y no la llamo desde aquí: el esquema no puede importar
        `estado/` (es la capa de abajo y sería un ciclo), así que la forma del dato se declara en
        el esquema y el camino se resuelve arriba.
        """
        partes = Path(valor).parts
        if len(partes) != 1 or partes[0] != valor or partes[0] in {".", ".."}:
            raise ValueError(
                f"`id` debe ser un nombre simple de campaña (sin separadores de ruta y distinto "
                f"de '.' y '..') y viene {valor!r}; el id es el nombre del directorio de la "
                "campaña"
            )
        return valor

    @field_validator("creado_en")
    @classmethod
    def _validar_fecha(cls, valor: str) -> str:
        """Exige ISO-8601 con zona, también para el valor **traído de disco**.

        El `default_factory` sella ISO-8601 UTC, pero eso solo cubre la construcción por defecto.
        `creado_en` es un `CadenaNoVacia`, así que un `meta.json` escrito a mano con
        `"creado_en": "ayer"` se cargaba como campaña válida: el `default_factory` no interviene
        cuando el valor viene dado, y sin validador el campo admitía cualquier cadena no vacía. El
        campo tiene una forma declarada, y lo que hay en disco tiene que cumplirla: un valor que no
        se puede interpretar no es metadato, es un fichero que no se entiende.

        Se exige zona y no se exige UTC. Lo que se persiste es UTC, pero una campaña cuyo
        `creado_en` traiga otro desplazamiento es interpretable y no tiene por qué abortar;
        rechazarla sería inventarse una política que nadie escribió.
        """
        try:
            fecha = datetime.fromisoformat(valor)
        except ValueError as e:
            raise ValueError(
                f"`creado_en` debe ser ISO-8601 (p. ej. '2026-09-12T14:03:11.482731+00:00') y "
                f"viene {valor!r}"
            ) from e
        if fecha.tzinfo is None:
            raise ValueError(
                f"`creado_en` debe llevar zona horaria y viene {valor!r} sin zona: sin zona no se "
                "puede ordenar una campaña en el tiempo"
            )
        return valor

    @model_validator(mode="after")
    def _validar_version(self) -> Campaña:
        """Rechaza cualquier `version_schema` ≠ 1, hacia arriba y hacia abajo.

        No se rechaza solo `> 1`: no sabemos interpretar un 2, así que un 2 en disco es
        una anomalía que debe abortar, no material para reinterpretar como v1. Un 0 o un
        negativo denuncian un escritor roto, no una versión antigua soportada: no hay
        formato previo del que migrar (§1.4 de la spec), R1-01 introduce el formato.
        """
        if self.version_schema != VERSION_ESQUEMA_CAMPAÑA:
            raise ValueError(
                f"`meta.json` declara version_schema={self.version_schema} y este "
                f"programa solo entiende la {VERSION_ESQUEMA_CAMPAÑA}; se requiere una "
                f"migración antes de leer la campaña {self.id!r}"
            )
        return self
