"""Constructor del bloque de contexto de guion para el prompt del DM (R2 W4).

Envoltorio de presentación sobre el choke point `proyectar` (`nucleo/disclosure.py`). El
constructor **solo** acepta `ContextoGuion` para construir los bloques: nunca
`GuionAventura`. La resolución de la aventura activa, el guion y la escena actual vive en
los métodos `contexto_dm`/`contexto_jugador`, que delegan el filtrado en `proyectar`.

Es read-only: `cargar_guion` y `cargar_estado_partida` son lecturas puras. No escribe.
"""

from __future__ import annotations

from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.guion_validacion import ErrorGuion
from dm_agent.estado.gestor import ErrorEstado, GestorEstado
from dm_agent.nucleo.disclosure import (
    Audiencia,
    ContextoGuion,
    ErrorDisclosure,
    EscenaContexto,
    proyectar,
)


def _aventura_activa(gestor: GestorEstado, campaña_id: str) -> str | None:
    """Id de la única aventura activa, o `None` si no hay exactamente una (fail-closed)."""
    activas = [
        a.id for a in gestor.listar_aventuras(campaña_id) if a.estado is AventuraEstado.ACTIVA
    ]
    if len(activas) != 1:
        return None
    return activas[0]


def _escena_actual(gestor: GestorEstado, campaña_id: str) -> str:
    """`M.escena_actual` (v2) o `""` si no hay estado (principio de aventura)."""
    try:
        return gestor.cargar_estado_partida(campaña_id).escena_actual
    except ErrorEstado:
        return ""


def _lineas_escena(escena: EscenaContexto, *, dm: bool) -> list[str]:
    lineas: list[str] = []
    if dm:
        lineas += [f"### Escena `{escena.id}` — {escena.titulo}", ""]
        if escena.es_actual:
            lineas.append("_(escena actual)_")
            lineas.append("")
        lineas += [f"- Orden: {escena.orden}", f"- Visibilidad: {escena.visibilidad.value}"]
    else:
        lineas += [f"## {escena.titulo}", ""]
    lineas += [f"- Descripción: {escena.descripcion}"]
    if escena.iluminacion is not None:
        lineas.append(f"- Iluminación: {escena.iluminacion.nivel}")
    if escena.opciones_sugeridas:
        lineas.append("")
        lineas.append("Opciones sugeridas:")
        lineas += [f"- {opcion}" for opcion in escena.opciones_sugeridas]
    if escena.riesgos:
        lineas.append("")
        lineas.append("Riesgos:")
        lineas += [f"- {riesgo}" for riesgo in escena.riesgos]
    if escena.efectos_de_entrada:
        lineas.append("")
        lineas.append("Efectos de entrada:")
        lineas += [
            f"- {clave}: {'sí' if valor else 'no'}"
            for clave, valor in escena.efectos_de_entrada.items()
        ]
    if escena.objetos:
        lineas.append("")
        lineas.append("Objetos de la escena:" if dm else "Objetos visibles en la escena:")
        for objeto in escena.objetos:
            etiqueta = f"`{objeto.id}` " if objeto.id else ""
            lineas.append(f"- {etiqueta}{objeto.nombre} (tipo: {objeto.tipo})")
    if escena.accesos:
        lineas.append("")
        lineas.append("Accesos:")
        for acceso in escena.accesos:
            etiqueta = f"`{acceso.id}` " if acceso.id else ""
            linea = f"- {etiqueta}{acceso.nombre} (tipo: {acceso.tipo})"
            if acceso.destino_escena_id:
                linea += f" → `{acceso.destino_escena_id}`"
            lineas.append(linea)
    if dm and escena.npcs:
        lineas.append("")
        lineas.append("NPCs:")
        for npc in escena.npcs:
            etiqueta = f"`{npc.id}` " if npc.id else ""
            linea = f"- {etiqueta}{npc.nombre}"
            if npc.rol:
                linea += f" ({npc.rol})"
            if npc.secreto:
                linea += f". Secreto: {npc.secreto}"
            lineas.append(linea)
    if dm and escena.encuentros:
        lineas.append("")
        lineas.append("Encuentros:")
        for encuentro in escena.encuentros:
            etiqueta = f"`{encuentro.id}` " if encuentro.id else ""
            lineas.append(f"- {etiqueta}{encuentro.descripcion}")
    if dm and escena.tesoros:
        lineas.append("")
        lineas.append("Tesoros:")
        for tesoro in escena.tesoros:
            etiqueta = f"`{tesoro.id}` " if tesoro.id else ""
            lineas.append(f"- {etiqueta}{tesoro.nombre}")
    lineas.append("")
    return lineas


class ConstructorContextoGuion:
    """Resuelve el contexto permitido y lo presenta como bloque Markdown.

    Los métodos de presentación aceptan **solo** `ContextoGuion` (LOW-3). La resolución
    (`contexto_dm`/`contexto_jugador`) es fail-closed: cualquier anomalía devuelve `None`
    y el llamador no inyecta nada.
    """

    def __init__(self, gestor_estado: GestorEstado) -> None:
        self.gestor = gestor_estado

    def _contexto(self, campaña_id: str, audiencia: Audiencia) -> ContextoGuion | None:
        try:
            aventura_id = _aventura_activa(self.gestor, campaña_id)
            if aventura_id is None:
                return None
            guion = self.gestor.cargar_guion(campaña_id, aventura_id)
            escena_actual = _escena_actual(self.gestor, campaña_id)
            return proyectar(
                guion,
                escena_actual_id=escena_actual,
                audiencia=audiencia,
            )
        except (ErrorDisclosure, ErrorGuion, ErrorEstado):
            return None

    def contexto_dm(self, campaña_id: str) -> ContextoGuion | None:
        """`ContextoDM` de la campaña, o `None` si no hay guion/aventura/escena válidos."""
        return self._contexto(campaña_id, "dm")

    def contexto_jugador(self, campaña_id: str) -> ContextoGuion | None:
        """`ContextoJugador` de la campaña, o `None` en las mismas condiciones."""
        return self._contexto(campaña_id, "jugador")

    def construir_bloque_dm(self, contexto: ContextoGuion) -> str:
        """Bloque Markdown para el prompt del DM a partir de un `ContextoGuion`."""
        if not isinstance(contexto, ContextoGuion):
            raise TypeError(
                "ConstructorContextoGuion.construir_bloque_dm solo acepta ContextoGuion, "
                f"no {type(contexto).__name__}: el guion crudo nunca cruza el boundary"
            )
        lineas: list[str] = [
            "# Guion — capítulo en curso (contexto DM)",
            "",
            f"## Capítulo `{contexto.capitulo_id}` — {contexto.capitulo_titulo}",
            "",
            f"- Resumen: {contexto.capitulo_resumen}",
            "",
        ]
        for escena in contexto.escenas:
            lineas += _lineas_escena(escena, dm=True)
        return "\n".join(lineas).rstrip() + "\n"

    def construir_bloque_jugador(self, contexto: ContextoGuion) -> str:
        """Bloque Markdown seguro para jugador a partir de un `ContextoGuion`."""
        if not isinstance(contexto, ContextoGuion):
            raise TypeError(
                "ConstructorContextoGuion.construir_bloque_jugador solo acepta ContextoGuion, "
                f"no {type(contexto).__name__}: el guion crudo nunca cruza el boundary"
            )
        lineas: list[str] = []
        for escena in contexto.escenas:
            lineas += _lineas_escena(escena, dm=False)
        return "\n".join(lineas).rstrip() + "\n" if lineas else ""
