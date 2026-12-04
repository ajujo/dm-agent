"""Planificación de contexto `system` cache-friendly (DM-12, F6.5.1).

Separa el mensaje `system` único en un prefijo estable (system prompt base +
skills internas activas en orden determinista) seguido de los bloques dinámicos
en orden fijo (`memoria` -> `guion` -> `operativo`), maximizando el acierto de
prefix-cache KV en backends locales sin violar el invariante F6.5.1.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

SkillsInput = Mapping[str, str] | Sequence[tuple[str, str]] | Sequence[str]


def calcular_prefix_hash(prefijo_estable: str) -> str:
    """Devuelve el hash SHA-256 corto (16 hex) del prefijo estable."""
    return hashlib.sha256(prefijo_estable.encode("utf-8")).hexdigest()[:16]


def _normalizar_skills(skills_activas: SkillsInput) -> list[str]:
    """Ordena de forma determinista las skills internas activas."""
    if isinstance(skills_activas, Mapping):
        pares = sorted(
            ((str(nombre), str(contenido)) for nombre, contenido in skills_activas.items()),
            key=lambda item: item[0],
        )
        return [
            f"[SKILL:{nombre}]\n{contenido.strip()}"
            for nombre, contenido in pares
            if contenido and contenido.strip()
        ]

    elementos = list(skills_activas)
    if not elementos:
        return []

    if isinstance(elementos[0], tuple):
        pares_seq = sorted(
            ((str(nombre), str(contenido)) for nombre, contenido in elementos),
            key=lambda item: (item[0], item[1]),
        )
        return [
            f"[SKILL:{nombre}]\n{contenido.strip()}"
            for nombre, contenido in pares_seq
            if contenido and contenido.strip()
        ]

    textos = sorted(str(item).strip() for item in elementos if str(item).strip())
    return textos


def construir_prefijo_estable(
    system_prompt: str,
    skills_activas: SkillsInput = (),
) -> str:
    """Construye el prefijo estable: `system_prompt` + skills activas ordenadas."""
    partes: list[str] = []
    if system_prompt and system_prompt.strip():
        partes.append(system_prompt)
    partes.extend(_normalizar_skills(skills_activas))
    return "\n\n".join(partes)


def validar_invariante_system_unico(messages: Sequence[Mapping[str, Any]]) -> None:
    """Garantiza el invariante F6.5.1: un único mensaje `system` al inicio."""
    if not messages:
        raise ValueError("La lista de mensajes no puede estar vacía (falta mensaje system).")
    if messages[0].get("role") != "system":
        raise ValueError("El primer mensaje debe tener role='system' (invariante F6.5.1).")
    for idx, msg in enumerate(messages[1:], start=1):
        if msg.get("role") == "system":
            raise ValueError(
                f"Mensaje system adicional en índice {idx}; solo se permite uno al inicio (F6.5.1)."
            )


@dataclass(frozen=True)
class PlanContextoSystem:
    """Plan ordenado del mensaje `system` único para maximizar prefix-cache KV."""

    prefijo_estable: str
    bloque_memoria: str = ""
    bloque_guion: str = ""
    bloque_operativo: str = ""
    prefix_hash: str = ""

    def __post_init__(self) -> None:
        if not self.prefix_hash:
            object.__setattr__(
                self,
                "prefix_hash",
                calcular_prefix_hash(self.prefijo_estable),
            )

    @classmethod
    def desde_partes(
        cls,
        system_prompt: str,
        *,
        skills_activas: SkillsInput = (),
        bloque_memoria: str = "",
        bloque_guion: str = "",
        bloque_operativo: str = "",
    ) -> PlanContextoSystem:
        """Construye un `PlanContextoSystem` desde `system_prompt` y skills activas."""
        prefijo = construir_prefijo_estable(system_prompt, skills_activas)
        return cls(
            prefijo_estable=prefijo,
            bloque_memoria=bloque_memoria,
            bloque_guion=bloque_guion,
            bloque_operativo=bloque_operativo,
            prefix_hash=calcular_prefix_hash(prefijo),
        )

    def render_system(self) -> str:
        """Renderiza el contenido del único mensaje `system` en orden determinista."""
        partes = [
            bloque
            for bloque in (
                self.prefijo_estable,
                self.bloque_memoria,
                self.bloque_guion,
                self.bloque_operativo,
            )
            if bloque and bloque.strip()
        ]
        return "\n\n".join(partes)

    def construir_mensajes(
        self,
        historial: Sequence[Mapping[str, Any]] = (),
    ) -> list[dict[str, Any]]:
        """Construye `messages` con un único `system` al inicio + `historial`."""
        messages: list[dict[str, Any]] = [{"role": "system", "content": self.render_system()}]
        messages.extend(dict(msg) for msg in historial)
        validar_invariante_system_unico(messages)
        return messages


REGLAS_ANTI_TEATRO = """\
[REGLAS ANTI-TEATRO — obligatorias]
- PROHIBIDO simular mecánicas en prosa. Nunca narres tiradas de dados, pruebas de habilidad, \
inicio o resolución de combates, obtención de objetos ni cambios de escena sin haber invocado \
ANTES la tool real correspondiente (`reglas_prueba_habilidad`, `combate_iniciar`, \
`combate_atacar_enemigo`, `inventario_anadir`, `escena_transicionar`). Sin tool, no ocurrió.
- NO actúes por el jugador ante preguntas. Si el jugador pregunta ("¿la espada parece \
mágica?", "¿está abierta la puerta?"), responde de forma descriptiva sin ejecutar acciones \
físicas ni añadir objetos al inventario hasta que el jugador declare la acción."""

REGLAS_FIDELIDAD_GUION = """\
[FIDELIDAD AL GUION ACTIVO]
- Mientras haya una aventura/guion activo, cíñete a las escenas, accesos, PNJs y objetivos \
definidos en el guion. No inventes mazmorras paralelas, salas inexistentes ni viajes fuera de \
la aventura."""


REGLAS_ESTADO_ACTUAL = """\
[VERDAD ÚNICA DEL ESTADO]
- El bloque `[ESTADO ACTUAL - VERDAD ÚNICA]` es la ÚNICA fuente de verdad sobre la escena \
actual, el combate, lo que el personaje empuña ("En mano / Equipado"), lo que guarda \
("Mochila") y lo que sigue en la sala ("En escena"). Prevalece sobre la narración previa.
- Nunca asumas que el jugador empuña un objeto que no figure en "En mano / Equipado". Un \
objeto "En escena" no es suyo: para cogerlo ejecuta `inventario_anadir`, y para empuñarlo \
`inventario_equipar`. Si ataca con un arma que no tiene equipada, ejecuta antes esas tools \
o narra que no la tiene en la mano."""


REGLAS_TURNOS_COMBATE = """\
[TURNOS DE COMBATE]
- En combate resuelves SOLO la acción del jugador: `combate_atacar_enemigo`, \
`equipo_usar_consumible`, `inventario_anadir`, `inventario_equipar` o `combate_terminar`.
- Los turnos enemigos los resuelve automáticamente el motor después de tu respuesta. Nunca \
tires, narres ni anticipes ataques, daño o movimientos de los enemigos."""


REGLAS_OPCIONES = """\
[OPCIONES NUMERADAS]
- Siempre que cierres tu turno ofreciendo opciones sugeridas, numéralas (`1.`, `2.`, `3.`, \
`4.`), como máximo cuatro y nunca con viñetas.
- Si el jugador responde solo con un número (`1`, `2`, `3` o `4`), está eligiendo esa opción \
de tu último mensaje: ejecútala directamente, con sus tools, sin volver a preguntar."""


def construir_reglas_dm(*, guion_activo: bool) -> str:
    """Reglas anti-teatro y de estado; con guion activo, además turnos de combate y fidelidad."""
    reglas = [REGLAS_ANTI_TEATRO, REGLAS_ESTADO_ACTUAL, REGLAS_OPCIONES]
    if guion_activo:
        reglas += [REGLAS_TURNOS_COMBATE, REGLAS_FIDELIDAD_GUION]
    return "\n\n".join(reglas)
