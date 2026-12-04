"""Contexto operativo activo (F6.5-B).

En pruebas reales, modelos locales inventan placeholders (`campaña_actual`,
`combate_actual`, `personaje_actual`, o "Tyr" en vez de "tyr") en lugar de
usar los IDs reales de la campaña/combate/personaje activos, aunque esos IDs
ya estén disponibles sin necesidad de preguntar. Este módulo construye un
bloque de texto con los IDs reales, derivados de los gestores existentes
(sin LLM, sin RAG, sin red): se inyecta como mensaje `system` adicional
*después* del bloque de memoria narrativa, para que sea lo último que el
modelo lea antes del historial de conversación y pese más en su decisión.

No es memoria narrativa (eso es `memoria/contexto.py`: continuidad de
historia). Esto es estado mecánico **actual**: qué combate/turno/ronda hay
en curso ahora mismo, recalculado en cada turno a partir de los gestores.
"""

from __future__ import annotations

import unicodedata
from typing import Any

from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.esquemas.ficha import Ficha, ObjetoInventario
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.gestor import ErrorEstado
from dm_agent.nucleo.disclosure import ContextoGuion

_AVISO_PLACEHOLDERS = (
    "Usa estos IDs reales en las herramientas.\n"
    "No uses placeholders como campaña_actual, combate_actual, personaje_actual "
    "o Tyr si el ID real es tyr."
)


TITULO_ESTADO_ACTUAL = "[ESTADO ACTUAL - VERDAD ÚNICA]"

_ESTADOS_COMBATE_CERRADO = ("terminado", "cancelado")


def combate_en_curso(
    gestor_combate: GestorCombateNarrativo, campaña_id: str
) -> CombateNarrativo | None:
    """Combate activo y no cerrado de la campaña, o `None` (misma regla que `combate.iniciar`)."""
    combate = gestor_combate.cargar_activo(campaña_id)
    if combate is None or combate.estado in _ESTADOS_COMBATE_CERRADO:
        return None
    return combate


def cargar_ficha_activa(gestor_estado: Any, campaña_id: str) -> Ficha | None:
    """Ficha del personaje activo (`M.personaje_activo_id` o la única ficha), o `None`."""
    try:
        pid = gestor_estado.cargar_estado_partida(campaña_id).personaje_activo_id
        if not pid:
            fichas = gestor_estado.listar_fichas(campaña_id)
            pid = fichas[0] if len(fichas) == 1 else None
        if not pid:
            return None
        ficha: Ficha = gestor_estado.cargar_ficha(campaña_id, pid)
    except (ErrorEstado, OSError, ValueError):
        return None
    return ficha


def construir_bloque_contexto_operativo(
    gestor_combate: GestorCombateNarrativo,
    campaña_id: str,
    personaje_id: str | None = None,
) -> str:
    """Bloque "CONTEXTO OPERATIVO ACTUAL" con los IDs reales activos.

    `personaje_id`: si no se da, no hay (todavía) un mecanismo formal de
    "personaje activo" en `dm-agent` — se usa el `personaje_id` del combate
    activo de la campaña, si existe. Si no hay combate activo, el bloque de
    combate se omite explícitamente con un aviso ("sin combate activo
    detectado"), nunca falla.
    """
    combate = gestor_combate.cargar_activo(campaña_id)
    if not personaje_id and combate is not None:
        personaje_id = combate.personaje_id

    lineas = ["CONTEXTO OPERATIVO ACTUAL", "", f"- campaña_id activa: {campaña_id}"]
    if personaje_id:
        lineas.append(f"- personaje_id activo: {personaje_id}")

    if combate is None:
        lineas.append("- combate: sin combate activo detectado")
    else:
        lineas.append(f"- combate_id activo: {combate.id}")
        lineas.append(f"- estado combate: {combate.estado}")
        lineas.append(f"- ronda: {combate.ronda}")
        if combate.orden_iniciativa:
            idx = combate.indice_turno_actual % len(combate.orden_iniciativa)
            turno_actual = combate.orden_iniciativa[idx]
            lineas.append(f"- turno actual: {turno_actual.participante_id}")

    lineas += ["", _AVISO_PLACEHOLDERS]
    return "\n".join(lineas)


def construir_bloque_personaje_activo(gestor_estado: Any, campaña_id: str) -> str:
    """Resumen real del personaje activo (id, clase, PG, CA, huecos, condiciones).

    Devuelve `""` si no hay personaje activo resoluble. Evita rondas de `personaje_obtener_activo`
    / `ficha_listar`. El inventario vive en `[ESTADO ACTUAL - VERDAD ÚNICA]`.
    """
    ficha = cargar_ficha_activa(gestor_estado, campaña_id)
    if ficha is None:
        return ""
    lineas = [
        "PERSONAJE ACTIVO (estado real; no hace falta consultarlo con tools)",
        "",
        f"- personaje_id: {ficha.id}",
        f"- nombre: {ficha.nombre}",
        f"- clase: {ficha.clase} (nivel {ficha.nivel})",
        f"- PG: {ficha.hp_actual}/{ficha.hp_max}",
        f"- CA: {ficha.ca}",
    ]
    if ficha.huecos_conjuro_max:
        lineas.append(
            f"- huecos de conjuro: {ficha.huecos_conjuro_actual}/{ficha.huecos_conjuro_max}"
        )
    else:
        lineas.append("- huecos de conjuro: ninguno")
    if ficha.condiciones:
        lineas.append(f"- condiciones: {', '.join(ficha.condiciones)}")
    return "\n".join(lineas)


def _clave(texto: str) -> str:
    base = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in base if not unicodedata.combining(c)).strip()


def _linea_objeto(obj: ObjetoInventario) -> str:
    detalle = [d for d in (obj.categoria, obj.dano, obj.tipo_dano) if d]
    sufijo = f" ({', '.join(detalle)})" if detalle else ""
    return f"  - `{obj.id}` {obj.nombre} x{obj.cantidad}{sufijo}"


def _lineas_combate(combate: CombateNarrativo | None) -> list[str]:
    if combate is None:
        return ["- Combate: INACTIVO"]
    lineas = [f"- Combate: ACTIVO (`{combate.id}`, ronda {combate.ronda})"]
    if combate.orden_iniciativa:
        turno = combate.orden_iniciativa[
            combate.indice_turno_actual % len(combate.orden_iniciativa)
        ]
        lineas.append(f"- Turno actual: {turno.nombre} (`{turno.participante_id}`)")
    else:
        lineas.append("- Turno actual: iniciativa pendiente (`combate_tirar_iniciativa`)")
    return lineas


def _lineas_escena(
    contexto: ContextoGuion | None, ficha: Ficha | None
) -> tuple[list[str], list[str]]:
    escena = None
    if contexto is not None:
        escena = next((e for e in contexto.escenas if e.es_actual), None)
    if escena is None:
        return ["- Escena actual: sin escena de guion activa"], ["  - (sin datos de escena)"]
    en_poder: set[str] = set()
    if ficha is not None:
        for propio in ficha.inventario:
            en_poder |= {_clave(propio.id), _clave(propio.nombre)}
    visibles: list[str] = []
    vistos: set[str] = set()
    for obj in escena.objetos:
        claves = {_clave(obj.nombre)} | ({_clave(obj.id)} if obj.id else set())
        if claves & en_poder or claves & vistos:
            continue
        vistos |= claves
        oculto = " [oculto al jugador hasta que lo descubra]" if obj.visibilidad == "dm" else ""
        ident = f"`{obj.id}` " if obj.id else ""
        visibles.append(f"  - {ident}{obj.nombre}{oculto}")
    for tesoro in escena.tesoros:
        for ref in tesoro.objetos:
            if _clave(ref) in en_poder or _clave(ref) in vistos:
                continue
            vistos.add(_clave(ref))
            visibles.append(f"  - `{ref}` (parte de {tesoro.nombre})")
    return (
        [f"- Escena actual: `{escena.id}` — {escena.titulo}"],
        visibles or ["  - (ninguno)"],
    )


def construir_bloque_estado_actual(
    campaña_id: str,
    *,
    gestor_estado: Any | None,
    gestor_combate: GestorCombateNarrativo | None,
    contexto_guion: ContextoGuion | None = None,
) -> str:
    """HUD autoritativo del turno (DM-18d): escena, combate, equipado, mochila y escena.

    Separa lo que el personaje empuña de lo que lleva guardado y de lo que sigue en la
    sala: un objeto de la escena nunca está en manos del jugador hasta que
    `inventario_anadir` (+ `inventario_equipar`) lo mueve a la ficha.
    """
    ficha = cargar_ficha_activa(gestor_estado, campaña_id) if gestor_estado else None
    combate = combate_en_curso(gestor_combate, campaña_id) if gestor_combate else None
    lineas_escena, en_escena = _lineas_escena(contexto_guion, ficha)
    equipado = [o for o in ficha.inventario if o.equipado] if ficha else []
    mochila = [o for o in ficha.inventario if not o.equipado] if ficha else []
    lineas = [TITULO_ESTADO_ACTUAL, "", *lineas_escena, *_lineas_combate(combate)]
    lineas.append("- En mano / Equipado (lo ÚNICO que empuña o viste el personaje):")
    lineas += [_linea_objeto(o) for o in equipado] or ["  - (nada: lucha desarmado)"]
    lineas.append("- Mochila (en el inventario, NO empuñado):")
    lineas += [_linea_objeto(o) for o in mochila] or ["  - (vacía)"]
    lineas.append("- En escena (siguen en la sala; NO son del jugador hasta `inventario_anadir`):")
    lineas += en_escena
    return "\n".join(lineas)
