"""Esquema `Aventura`: el episodio versionado con ciclo cerrado (R1-02).

`ARQUITECTURA.md` §5 define la aventura como el episodio con ciclo que «contiene
metadatos, guión, timeline y referencias». Aquí viven **solo los metadatos** y su ciclo:
el guión es R2 con el gate humano H1 sin cerrar, y un campo de guión hoy sería la
creación parcial que `AGENTS.md §15` prohíbe.

Es el segundo esquema del repo que valida su `version_schema` (el primero es `Campaña`):
el gate vive en el modelo, así que lo aplican a la vez quien lee (`cargar_aventura`) y
quien escribe (el round-trip de `GestorTransiciones._validar` sobre el texto). Lo que NO
hay aquí es un puntero a la aventura activa: §5 de la spec R1-02 lo rechaza, y la
pregunta «¿cuál está activa?» se deriva del `estado` en cada
`aventuras/<id>/meta.json`.

El `estado` es la única parte mutable del metadato por vía de transición, y está cerrado
por el grafo de `TRANSICIONES_DE_AVENTURA`: **11** aristas legales de **36** pares
ordenados, con `ARCHIVADA` terminal.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia
from dm_agent.esquemas.evento import Evento, crear_evento

#: Versión del formato de `aventuras/<id>/meta.json`. Sube a 2 cuando un ticket añada
#: campos incompatibles, y ese bump lleva su migración en `scripts/migraciones/`
#: (AGENTS.md §10). R1-02 no lo sube: no hay nada que migrar.
VERSION_ESQUEMA_AVENTURA = 1


def _ahora_utc() -> str:
    return datetime.now(UTC).isoformat()


def _nombre_simple(campo: str, valor: str, qué_es: str) -> str:
    """Exige que `valor` sea un **nombre simple** de componente de ruta.

    Un solo criterio para los dos segmentos del dato que se convierten en ruta (`id` y
    `campaña_id`): dos validadores que se copian son dos validadores que pueden dejar de
    coincidir, y el criterio de seguridad no puede ser distinto para el primer segmento del
    camino que para el segundo.

    No es una preferencia de saneamiento: el `id` se convierte en
    `aventuras/<id>/meta.json` y el `campaña_id` en `campañas/<campaña_id>/…`, así que un
    valor con separadores escribe **fuera** de la campaña. Ejecutado antes de este
    validador sobre el esquema hermano: `ruta_meta("../evil")` devolvía
    `<raiz>/campañas/../evil/meta.json`, y con `/abs/x`, un camino absoluto.

    El invariante A-2 es `id == nombre del directorio`, y lo que hace este criterio es que
    el valor sea **capaz** de ser un nombre de directorio. El contraste contra el directorio
    donde el fichero realmente está lo hace la lectura (`cargar_aventura`), porque un
    fichero también llega del disco y ahí el valor ya no es una entrada del llamador.
    """
    partes = Path(valor).parts
    if len(partes) != 1 or partes[0] != valor or partes[0] in {".", ".."}:
        raise ValueError(
            f"`{campo}` debe ser un nombre simple de {qué_es} (sin separadores de ruta y "
            f"distinto de '.' y '..') y viene {valor!r}; el {campo} es el nombre del "
            f"directorio de la {qué_es}"
        )
    return valor


class AventuraEstado(StrEnum):
    """Los seis estados del ciclo. Precedente: `FaseActual` (`esquemas/estado.py`).

    Se persiste como su cadena (§1.17: el enum de cadena serializa como su valor y el
    round-trip devuelve el miembro), así que un valor que no sea uno de estos seis es un
    error de validación y no un regreso al valor por defecto.
    """

    BORRADOR = "borrador"
    GENERADA = "generada"
    ACTIVA = "activa"
    PAUSADA = "pausada"
    COMPLETADA = "completada"
    ARCHIVADA = "archivada"


#: Aristas del ciclo (§6.2 de la spec). Las cuatro decisiones de grafo son **decisiones de
#: ticket** —`ARQUITECTURA.md:131` es un ASCII de una línea y no las fija— y van declaradas
#: en ADR-0009 para que un humano pueda rechazarlas sin reabrir el código:
#:
#: * `ACTIVA → COMPLETADA` directa: **sí**. Exigir pasar por `pausada` obligaría a emitir
#:   dos eventos describiendo una transición que no ocurrió, y dos eventos falsos son peor
#:   registro que una arista.
#: * `GENERADA → PAUSADA`: **no**. `pausada` significa «estuvo activa y se interrumpió»;
#:   sin una `activa` previa la palabra no significa nada. Para salir de `generada` sin
#:   jugarla existe `archivada`.
#: * `COMPLETADA → ACTIVA`: **no**. Reabrir una aventura terminada es un cambio de esquema
#:   (hay que decidir qué pasa con el progreso ya aplicado), no una arista.
#: * `ARCHIVADA` **terminal** y alcanzable desde cualquier estado no archivado. Es además
#:   la pieza que hace que el bloqueo por meta ilegible de §7.2 no sea perpetuo: `archivada`
#:   es el único estado desde el que una meta ya no puede afirmar `activa`.
TRANSICIONES_DE_AVENTURA: dict[AventuraEstado, frozenset[AventuraEstado]] = {
    AventuraEstado.BORRADOR: frozenset({AventuraEstado.GENERADA, AventuraEstado.ARCHIVADA}),
    AventuraEstado.GENERADA: frozenset({AventuraEstado.ACTIVA, AventuraEstado.ARCHIVADA}),
    AventuraEstado.ACTIVA: frozenset(
        {AventuraEstado.PAUSADA, AventuraEstado.COMPLETADA, AventuraEstado.ARCHIVADA}
    ),
    AventuraEstado.PAUSADA: frozenset(
        {AventuraEstado.ACTIVA, AventuraEstado.COMPLETADA, AventuraEstado.ARCHIVADA}
    ),
    AventuraEstado.COMPLETADA: frozenset({AventuraEstado.ARCHIVADA}),
    AventuraEstado.ARCHIVADA: frozenset(),
}


def es_transicion_legal(desde: AventuraEstado, hasta: AventuraEstado) -> bool:
    """¿El par `(desde, hasta)` es una arista del ciclo? **Consulta pura.**

    Solo lee la tabla de aristas: cero sistema de ficheros, cero mutación. §11.1 E-8 lo
    aserta por dos vías —por AST sobre el cuerpo de esta función y conductualmente contra
    un `GestorEstado` cuya raíz no existe— porque una consulta que además escribiera sería
    una segunda vía de mutación del estado, y ninguna de las nueve reglas de la auditoría
    está encima de una función del paquete de esquemas.
    """
    return hasta in TRANSICIONES_DE_AVENTURA[desde]


#: Tipos de evento del ciclo de aventura (R1-03 §6): vocabulario **cerrado**. Los dos
#: constructores puros de abajo son los únicos sitios del repo que construyen un evento
#: de aventura, y el conjunto de tipos `aventura_*` que cualquier test produce es
#: exactamente este par (lo aserta T-A-11 por derivación).
TIPO_EVENTO_AVENTURA_CREADA = "aventura_creada"
TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO = "aventura_estado_cambiado"

#: Actor que figura en los eventos de aventura: quien escribe es el DM (o el jugador por
#: su boca), no un subsistema. Fijo y **no parametrizable**, con el mismo motivo que
#: `_ACTOR_DM` de `herramientas/ficha.py`: `actor` es nullable y un `null` aquí no diría
#: quién escribió el evento.
_ACTOR_DM = "dm"


def evento_aventura_creada(
    nombre: str,
    estado: str,
    *,
    id: str | None = None,
    tool: str | None = None,
    aventura_id: str | None = None,
) -> Evento:
    """Construye el evento `aventura_creada` de una aventura recién guardada.

    Constructor puro (R1-03 §6): no toca ficheros ni estado, solo monta un `Evento`
    vía `crear_evento`. Contrato cerrado:

    * `datos` es **exactamente** `{"nombre", "estado"}` — el constructor no añade claves
      (p. ej. `aventura_id`), porque los eventos que R1-02 ya escribió en `eventos.jsonl`
      tienen esa forma y los nuevos tienen que casar byte a byte.
    * `actor="dm"` fijo y no parametrizable (espejo de `_ACTOR_DM` de `ficha.py`).
    * `objetivo=<aventura_id>`: el **único sitio** donde el id de la aventura aparece en
      el evento, precisamente porque `datos` está cerrado.
    * `tool=` propagado desde el principio: un evento construido sin `tool` y rotulado
      más tarde sería un evento que viajó por el sistema sin dueño.
    * Los valores de `datos` van como `str`, nunca como enum (regla 10): `datos` es
      `dict[str, Any]` persistido en JSON y es la frontera donde los valores se
      normalizan a cadena.
    """
    return crear_evento(
        TIPO_EVENTO_AVENTURA_CREADA,
        id=id,
        actor=_ACTOR_DM,
        objetivo=aventura_id,
        tool=tool,
        datos={"nombre": str(nombre), "estado": str(estado)},
    )


def evento_aventura_estado_cambiado(
    desde: str,
    hacia: str,
    *,
    id: str | None = None,
    tool: str | None = None,
    aventura_id: str | None = None,
) -> Evento:
    """Construye el evento `aventura_estado_cambiado` de una transición del ciclo.

    Constructor puro (R1-03 §6): no toca ficheros ni estado, solo monta un `Evento`
    vía `crear_evento`. Mismo contrato cerrado que `evento_aventura_creada`, con
    `datos` **exactamente** `{"desde", "hacia"}`: las aristas son datos del evento, no
    tipos nuevos (un tipo por arista sería un vocabulario de N nombres sin ninguna
    guarda que lo case contra el árbol).
    """
    return crear_evento(
        TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO,
        id=id,
        actor=_ACTOR_DM,
        objetivo=aventura_id,
        tool=tool,
        datos={"desde": str(desde), "hacia": str(hacia)},
    )


class Aventura(BaseModel):
    """Metadato versionado de un episodio (`aventuras/<id>/meta.json`)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia = Field(description="Nombre simple de directorio; ver `_validar_id`.")
    campaña_id: CadenaNoVacia = Field(
        description="Campaña a la que pertenece el fichero; ver `_validar_campaña_id`."
    )
    nombre: CadenaNoVacia
    estado: AventuraEstado = AventuraEstado.BORRADOR
    creado_en: CadenaNoVacia = Field(default_factory=_ahora_utc)
    version_schema: int = VERSION_ESQUEMA_AVENTURA

    @field_validator("id")
    @classmethod
    def _validar_id(cls, valor: str) -> str:
        """A-2: el `id` es el nombre del directorio de la aventura; ver `_nombre_simple`."""
        return _nombre_simple("id", valor, "aventura")

    @field_validator("campaña_id")
    @classmethod
    def _validar_campaña_id(cls, valor: str) -> str:
        """El **otro** segmento que se convierte en ruta lleva el mismo criterio.

        `campaña_id` se usa para resolver la `ruta_rel` del pendiente contra
        `ruta_campaña(cid)`, así que es exactamente el mismo tipo de dato que el `id`:
        aplicar el criterio a uno y no al otro dejaría la mitad del camino sin validar. Y es
        el campo que permite a la lectura denunciar una meta que declara una campaña distinta
        de la que la contiene (A-2, T-15).
        """
        return _nombre_simple("campaña_id", valor, "campaña")

    @field_validator("creado_en")
    @classmethod
    def _validar_fecha(cls, valor: str) -> str:
        """Exige ISO-8601 con zona, también para el valor **traído de disco**.

        El `default_factory` sella ISO-8601 UTC, pero eso solo cubre la construcción por
        defecto: `creado_en` es un `CadenaNoVacia`, así que una meta escrita a mano con
        `"creado_en": "ayer"` se cargaría como aventura válida. Un valor que no se puede
        interpretar no es metadato desfasado, es un fichero que no se entiende.

        Se exige zona y **no** se exige UTC: lo que se persiste es UTC, pero un valor con
        otro desplazamiento es interpretable y ordenable, y rechazarlo sería convertir una
        preferencia de serialización en una condición de validez del dato.
        """
        try:
            fecha = datetime.fromisoformat(valor)
        except ValueError as e:
            raise ValueError(
                f"`creado_en` debe ser ISO-8601 (p. ej. '2026-09-14T14:03:11.482731+00:00') "
                f"y viene {valor!r}"
            ) from e
        if fecha.tzinfo is None:
            raise ValueError(
                f"`creado_en` debe llevar zona horaria y viene {valor!r} sin zona: sin zona "
                "no se puede ordenar una aventura en el tiempo"
            )
        return valor

    @model_validator(mode="after")
    def _validar_version(self) -> Aventura:
        """Rechaza cualquier `version_schema` ≠ 1, hacia arriba y hacia abajo.

        No se rechaza solo `> 1`: no sabemos interpretar un 2, así que un 2 en disco es una
        anomalía que debe abortar, no material para reinterpretar como v1. Un 0 o un
        negativo denuncian un escritor roto, no una versión antigua soportada: no hay
        formato previo del que migrar, R1-02 introduce el formato.

        Consecuencia honesta (A-1): por el camino de **escritura** el gate es ruidoso
        (aborta, porque `_validar` hace round-trip del texto); por el de **lectura** se
        denuncia como `ErrorEstadoInvalido` nombrando «migración», exactamente como el
        lector de campaña. Y «ausente» sigue siendo una salida distinta y silenciosa.
        """
        if self.version_schema != VERSION_ESQUEMA_AVENTURA:
            raise ValueError(
                f"`meta.json` de la aventura declara version_schema={self.version_schema} y "
                f"este programa solo entiende la {VERSION_ESQUEMA_AVENTURA}; se requiere "
                f"una migración antes de leer la aventura {self.id!r}"
            )
        return self
