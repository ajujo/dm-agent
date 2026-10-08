"""Migración de forma `M` v2 → v3 y derivación autoritativa de capítulo (R2 W6/M1.7).

Fuente de verdad **compartida** entre el script `scripts/migraciones/002_…` y el flujo
productivo de migración (`estado/migracion_transforms.py`). No duplica la derivación.

`capitulo_id` solo se deriva de la aventura activa registrada única y su `GuionAventura`;
si no es inequívoco, `""` (UNKNOWN). No se fabrica ni se busca en scripts ajenos.
"""

from __future__ import annotations

from typing import Any

from dm_agent.estado.coherencia_capitulo import capitulo_de, guion_autoritativo
from dm_agent.estado.gestor import GestorEstado


class ErrorMigracionV3(Exception):
    """El payload no es un `M` v2/v3 migrable por 002 (fail-closed)."""


def migrar_payload_v2_a_v3(payload: dict[str, Any], *, capitulo_id: str = "") -> dict[str, Any]:
    """Transforma **en memoria** un payload v2 en su forma v3 (M1.7).

    - v3 ⇒ copia idéntica (idempotente).
    - v2 ⇒ conserva todos los campos, fija `capitulo_id` (el aportado, o `""`) y
      `version_schema = 3`. **No** deriva capítulo aquí: el aporta el llamador.
    - v1 u otra ⇒ `ErrorMigracionV3` (v1 pasa primero por `001`).
    """
    if not isinstance(payload, dict):
        raise ErrorMigracionV3(f"payload no es un objeto: {type(payload).__name__}")

    version = payload.get("version_schema")
    if version == 3:
        return dict(payload)
    if version != 2:
        raise ErrorMigracionV3(
            f"version_schema={version!r} no migrable por 002 (sólo 2 -> 3; v1 pasa por 001)"
        )

    resultado = dict(payload)
    resultado["capitulo_id"] = capitulo_id
    resultado["version_schema"] = 3
    return resultado


def derivar_capitulo(gestor: GestorEstado, campaña_id: str, escena_actual: str) -> str:
    """Capítulo autoritativo de `escena_actual`, o `""` si no es inequívoco (M1.7).

    Única fuente: la aventura activa registrada única y su `GuionAventura`. Sin escena,
    sin guion resoluble o sin capítulo único ⇒ `""` (UNKNOWN).
    """
    if not escena_actual:
        return ""
    guion, _motivo = guion_autoritativo(gestor, campaña_id)
    if guion is None:
        return ""
    return capitulo_de(guion, escena_actual) or ""
