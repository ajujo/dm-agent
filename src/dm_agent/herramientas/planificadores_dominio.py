"""Planificadores PUROS de transiciones de dominio (W9, D-W9-03).

Una tool mutante de estado crítico se planifica **sin escribir**: calcula su
`ResultadoHerramienta` y sella, antes de cualquier APPLY, la receta de su transición
de dominio (`TransicionDominio`): candidato, eventos (ids/timestamps preasignados),
after-state/oráculo, referencia (`activo.json`) y operación exacta del writer.

La aplicación **no** vuelve a decidir negocio: `CoordinadorUnidad` inscribe la receta
como `EVENT_BACKED`+`DOMAIN_TRANSITION_STATE` y su executor físico delega íntegro en
`GestorTransiciones` (R0-03). Recovery usa la receta durable sellada.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-quater/NK1.7-bis/NK0.5/NK0.6; review
D-W9-03 (`IMPLEMENTATION BACKFILL`); PLAN §W9.
"""

from __future__ import annotations

from typing import Any

from dm_agent.esquemas.aventura import Aventura
from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.esquemas.entidades import EntidadBase
from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    PlanInvocacion,
    TransicionDominio,
)

__all__ = [
    "plan_dominio",
    "transicion_aventura_actualizar_estado",
    "transicion_aventura_crear",
    "transicion_combate",
    "transicion_entidad",
    "transicion_ficha",
]


def _ruta_ficha(campaña_id: str, ficha_id: str) -> str:
    return f"campañas/{campaña_id}/fichas/{ficha_id}.json"


def _ruta_combate(campaña_id: str, combate_id: str) -> str:
    return f"campañas/{campaña_id}/combates/{combate_id}.json"


def _ruta_entidad(campaña_id: str, fichero: str) -> str:
    return f"campañas/{campaña_id}/entidades/{fichero}"


def _ruta_aventura(campaña_id: str, aventura_id: str) -> str:
    return f"campañas/{campaña_id}/aventuras/{aventura_id}/meta.json"


def _texto_ficha(ficha: Ficha) -> str:
    return ficha.model_dump_json(indent=2)


def _texto_combate(combate: CombateNarrativo) -> str:
    import json

    return json.dumps(combate.model_dump(mode="json"), indent=2)


def transicion_ficha(
    campaña_id: str,
    ficha: Ficha,
    eventos: tuple[Evento, ...],
    *,
    nombre: str,
    argumentos_normalizados: dict[str, Any] | None = None,
) -> TransicionDominio:
    """Receta de una transición de `Ficha` (writer `GestorTransiciones.guardar_ficha`)."""
    return TransicionDominio(
        nombre=nombre,
        operacion="ficha",
        ruta=_ruta_ficha(campaña_id, ficha.id),
        target_logico=f"pj:{ficha.id}",
        transition_kind=nombre,
        eventos=tuple(eventos),
        modelo_canonico=_texto_ficha(ficha),
        argumentos_normalizados=dict(argumentos_normalizados or {}),
    )


def transicion_combate(
    campaña_id: str,
    combate: CombateNarrativo,
    eventos: tuple[Evento, ...],
    *,
    nombre: str,
    referencia: dict[str, Any] | None = None,
    argumentos_normalizados: dict[str, Any] | None = None,
) -> TransicionDominio:
    """Receta de una transición de `CombateNarrativo` (incluye `activo.json` si procede)."""
    return TransicionDominio(
        nombre=nombre,
        operacion="combate",
        ruta=_ruta_combate(campaña_id, combate.id),
        target_logico=f"combate:{combate.id}",
        transition_kind=nombre,
        eventos=tuple(eventos),
        modelo_canonico=_texto_combate(combate),
        referencia=dict(referencia) if referencia else None,
        argumentos_normalizados=dict(argumentos_normalizados or {}),
    )


def transicion_entidad(
    campaña_id: str,
    entidad: EntidadBase,
    eventos: tuple[Evento, ...],
    *,
    nombre: str,
    tipo_entidad: str,
    fichero: str,
    after_state_canonico: str,
    argumentos_normalizados: dict[str, Any] | None = None,
) -> TransicionDominio:
    """Receta de una entidad narrativa.

    `modelo_canonico` es la entidad candidata que recibe el writer; `after_state_canonico`
    es el **agregado** completo (`entidades/<fichero>`) que debe quedar en disco y que el
    clasificador usa como oráculo de integridad.
    """
    return TransicionDominio(
        nombre=nombre,
        operacion="entidad",
        ruta=_ruta_entidad(campaña_id, fichero),
        target_logico=f"entidad:{entidad.id}",
        transition_kind=nombre,
        eventos=tuple(eventos),
        modelo_canonico=entidad.model_dump_json(),
        after_state_canonico=after_state_canonico,
        tipo_entidad=tipo_entidad,
        argumentos_normalizados=dict(argumentos_normalizados or {}),
    )


def transicion_aventura_crear(
    aventura: Aventura,
    eventos: tuple[Evento, ...],
    *,
    nombre: str,
    argumentos_normalizados: dict[str, Any] | None = None,
) -> TransicionDominio:
    """Receta de creación de `Aventura` (writer `guardar_aventura`)."""
    return TransicionDominio(
        nombre=nombre,
        operacion="aventura_crear",
        ruta=_ruta_aventura(aventura.campaña_id, aventura.id),
        target_logico=f"aventura:{aventura.id}",
        transition_kind=nombre,
        eventos=tuple(eventos),
        modelo_canonico=aventura.model_dump_json(indent=2),
        argumentos_normalizados=dict(argumentos_normalizados or {}),
    )


def transicion_aventura_actualizar_estado(
    aventura: Aventura,
    eventos: tuple[Evento, ...],
    *,
    nombre: str,
    argumentos_normalizados: dict[str, Any] | None = None,
) -> TransicionDominio:
    """Receta de conmutación de estado de `Aventura` (writer `cambiar_estado_aventura`)."""
    return TransicionDominio(
        nombre=nombre,
        operacion="aventura_estado",
        ruta=_ruta_aventura(aventura.campaña_id, aventura.id),
        target_logico=f"aventura:{aventura.id}",
        transition_kind=nombre,
        eventos=tuple(eventos),
        modelo_canonico=aventura.model_dump_json(indent=2),
        argumentos_normalizados=dict(argumentos_normalizados or {}),
    )


def plan_dominio(
    *,
    tool: str,
    args_canonicos: dict[str, Any],
    ctx: ContextoPlanificacion,
    ok: bool,
    datos: dict[str, Any],
    errores: list[str],
    dominios: tuple[TransicionDominio, ...] = (),
    eventos: tuple[Evento, ...] = (),
    entradas_n: tuple[Any, ...] = (),
) -> PlanInvocacion:
    """Ensambla el `PlanInvocacion` puro de una tool mutante de dominio.

    Si `ok` es `False` no hay mutación: el plan queda `mutante=False` (cero efectos) y
    el `tool_result` sella los errores. Así un fallo de negocio nunca arrastra una
    transición fantasma.
    """
    if not ok:
        return PlanInvocacion(
            tool=tool,
            args_canonicos=dict(args_canonicos),
            ok=False,
            tool_result_canonico={"errores": list(errores)},
            timestamp=ctx.timestamp,
        )
    return PlanInvocacion(
        tool=tool,
        args_canonicos=dict(args_canonicos),
        ok=True,
        tool_result_canonico=dict(datos),
        timestamp=ctx.timestamp,
        entradas_n=tuple(entradas_n),
        eventos=tuple(eventos),
        dominios=tuple(dominios),
    )
