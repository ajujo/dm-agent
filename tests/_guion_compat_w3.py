"""W3 test support: proyección de compatibilidad + resolución de destino (test-side).

La fixture A (`guion_8_escenas.json`) es un **artefacto de regresión** que debe reproducir el
comportamiento legacy de `ESCENAS` sin ser todavía la autoridad de runtime (eso es W5). Este
módulo implementa, **solo para tests**, las funciones puras que la equivalencia necesita:

* `proyectar_escena_compatibilidad(escena, personaje_id)` — forma legacy de `datos["escena"]`.
* `resolver_destino(guion, destino, escena_actual_id="")` — ID exacto → alias global → alias
  local → `None` (fail closed).
* `rotar_opciones_md5` — rotación legacy exacta.

No es producto: W5 promoverá las versiones de producto (§4.7.1/§4.7.2) y las cableará en la
tool. Aquí fijan la equivalencia property-by-property contra el oráculo vivo.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from dm_agent.esquemas.guion import Escena, GuionAventura, TipoRequisito

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def cargar_fixture(nombre: str = "guion_8_escenas.json") -> GuionAventura:
    return GuionAventura.model_validate_json((FIXTURES / nombre).read_text(encoding="utf-8"))


def escena_por_id(guion: GuionAventura, escena_id: str) -> Escena | None:
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            if escena.id == escena_id:
                return escena
    return None


def rotar_opciones_md5(opciones: list[str], personaje_id: str, escena_id: str) -> list[str]:
    """Rotación determinista **idéntica** a `_seleccionar_opciones_escena` (F5.10.1)."""
    if not opciones:
        return []
    semilla = f"{personaje_id}:{escena_id}"
    idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(opciones)
    return opciones[idx:] + opciones[:idx]


def _proyectar_condiciones_legacy(escena: Escena) -> list[dict[str, str]]:
    condiciones: list[dict[str, str]] = []
    for acceso in escena.accesos:
        if acceso.cerradura is None:
            continue
        requisito = acceso.cerradura.requisito
        if requisito.tipo is TipoRequisito.OBJETO:
            condiciones.append(
                {
                    "tipo": "objeto",
                    "objeto": requisito.ref.removeprefix("obj:"),
                    "descripcion": requisito.descripcion,
                }
            )
        elif requisito.tipo is TipoRequisito.CONDICION:
            condiciones.append(
                {
                    "tipo": "condicion",
                    "condicion": requisito.ref,
                    "descripcion": requisito.descripcion,
                }
            )
    return condiciones


def proyectar_escena_compatibilidad(escena: Escena, personaje_id: str) -> dict[str, Any]:
    """Reproduce la forma legacy de `datos["escena"]` (pura, no persistida)."""
    return {
        "id": escena.id,
        "nombre": escena.titulo,
        "descripcion": escena.descripcion,
        "estado": "activa",
        "opciones": rotar_opciones_md5(escena.opciones_sugeridas, personaje_id, escena.id),
        "riesgos": list(escena.riesgos),
        "condiciones_de_acceso": _proyectar_condiciones_legacy(escena),
        "efectos_de_entrada": escena.efectos_de_entrada.a_dict(),
    }


def resolver_destino(guion: GuionAventura, destino: str, escena_actual_id: str = "") -> str | None:
    """Precedencia §4.7.2: ID exacto → alias global → alias local → `None`."""
    baja = destino.strip().lower()
    if escena_por_id(guion, baja) is not None:
        return baja
    if baja in guion.aliases_destino:
        return guion.aliases_destino[baja]
    if escena_actual_id:
        escena = escena_por_id(guion, escena_actual_id)
        if escena is not None:
            for acceso in escena.accesos:
                if baja in {alias.lower() for alias in acceso.alias}:
                    return acceso.destino_escena_id
    return None
