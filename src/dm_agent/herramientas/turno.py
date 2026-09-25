"""Tool interna `turno.confirmar` — el único escritor de `M` (NK11.8, W5).

El coordinador construye el `TARGET` en memoria y llama **programáticamente** a esta
tool por la vía normal del conmutador (`GestorTransiciones.guardar_estado`), **nunca**
escribiendo `M` directamente. Así se cumple `AGENTS.md §8` («ninguna ruta no-tool
modifica `EstadoPartida`; se hace a través de una tool con validación»).

Frontera de wave (I-W13/W8b). En W5 la tool **existe como función/clase interna** pero
**NO** se registra en ningún `RegistroHerramientas` productivo: el coordinador la
instancia/importa directamente, así que no entra en `esquemas_disponibles` ni es
alcanzable por `/tool`/LLM. La capacidad `INTERNAL` y su gate llegan en W8b.

Delega en `GestorTransiciones.guardar_estado` con **≥1 evento** obligatorio (el
`commit_event` canónico): el conmutador serializa el texto **una vez**, lo valida y lo
huella, de modo que la huella del `transicion_pendiente` (R0-03) corresponde a los bytes
escritos. El orden de R0-03 (estado **antes** de eventos) es el que hace posible el
estado intermedio `COMMIT_PENDIENTE` (NK9.4).
"""

from __future__ import annotations

from typing import Any

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.transicion import GestorTransiciones, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta

#: Token del escritor de `M` en la tabla del conmutador (R0-03).
_ESCRITOR_ESTADO = "estado_partida"
#: Nombre del fichero de `M` (dueño: `gestor.py`).
#: (Conservado como documentación de la ruta; la transición usa `guardar_estado_confirmado`.)
_FICHERO_ESTADO = "estado_partida.json"


class TurnoConfirmar:
    """Tool interna que confirma el punto jugable `M == TARGET` (NK11.8).

    No es alcanzable externamente: **no** se registra en el `RegistroHerramientas`
    productivo hasta W8b. El coordinador la usa por import/instancia directa.
    """

    nombre = "turno.confirmar"
    descripcion = (
        "Confirma el punto jugable de una unidad (escritor único de EstadoPartida). "
        "INTERNAL: no alcanzable desde /tool ni desde el LLM."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "target": {"type": "object"},
            "eventos": {"type": "array"},
            "tipo_unidad": {"type": "string"},
            "turno_tx_id": {"type": "string"},
        },
        "required": ["campaña_id", "target", "eventos", "tipo_unidad", "turno_tx_id"],
    }
    requiere: list[str] = ["estado_partida.json"]
    modifica: list[str] = ["estado_partida.json", "eventos.jsonl"]
    #: Declaración de capacidad (el gate real llega en W8b). Aquí es informativa: la
    #: tool no se registra, así que la capacidad no es aún un gate ejecutable.
    capacidad = "INTERNAL"

    def __init__(self, transiciones: GestorTransiciones) -> None:
        self._transiciones = transiciones

    @classmethod
    def desde_raiz(cls, raiz: Any) -> TurnoConfirmar:
        """Construye la tool con su conmutador a partir de una raíz de storage."""
        from dm_agent.estado.eventos import RegistroEventosEstado

        gestor = GestorEstado(raiz)
        transiciones = GestorTransiciones(gestor, RegistroEventosEstado(raiz))
        gestor.cablear(transiciones)
        return cls(transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        """Siempre disponible programáticamente; el gate `EXTERNAL` es W8b."""
        return True, ""

    def ejecutar(
        self,
        ctx: Any,
        *,
        campaña_id: str,
        target: dict[str, Any] | EstadoPartida,
        eventos: list[Evento] | list[dict[str, Any]],
        tipo_unidad: str,
        turno_tx_id: str,
    ) -> ResultadoHerramienta:
        """Confirma `M` delegando en el conmutador con ≥1 evento (NK11.8).

        El `TARGET` se valida con el esquema pydantic (`EstadoPartida`) y se delega en
        `GestorTransiciones.guardar_estado`, que abre `transicion_pendiente`, escribe
        `M` (paso 3) y **después** apenda los eventos (paso 5): el orden R0-03 que
        produce `COMMIT_PENDIENTE` si el proceso cae entre ambos.
        """
        del ctx, tipo_unidad, turno_tx_id
        modelo = (
            target if isinstance(target, EstadoPartida) else EstadoPartida.model_validate(target)
        )
        eventos_modelo = [e if isinstance(e, Evento) else Evento.model_validate(e) for e in eventos]
        if not eventos_modelo:
            return ResultadoHerramienta(
                ok=False, errores=["turno.confirmar exige ≥1 evento (I-2/NK11.8)"]
            )
        try:
            self._transiciones.guardar_estado_confirmado(
                campaña_id, modelo, eventos_modelo, tool="turno.confirmar"
            )
        except (TransicionInterrumpida, ValueError, OSError) as exc:
            return ResultadoHerramienta(ok=False, errores=[f"{type(exc).__name__}: {exc}"])
        return ResultadoHerramienta(ok=True, datos={"campaña_id": campaña_id})


__all__ = ["TurnoConfirmar"]
