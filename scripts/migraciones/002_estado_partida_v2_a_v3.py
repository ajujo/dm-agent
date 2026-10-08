"""Migrador de forma `EstadoPartida` v2 → v3 (R2 W6/NK14.1, M1.7).

Sube `version_schema` de `2` a `3` e introduce `capitulo_id` con el valor **derivado por
el llamador** o `""` (UNKNOWN). **No fabrica capítulo**: la derivación la resuelve el
llamador (`estado.migracion_v3.derivar_capitulo`) y la pasa; si no es inequívoca, `""`.

La transformación pura y la derivación viven en `dm_agent.estado.migracion_v3` (fuente
única compartida con el flujo productivo). Este script aporta el envoltorio de archivo con
**backup verificado** (AGENTS §16).

Cadena estricta: v1 → (001) → v2 → (002) → v3. Un `M` v1 **no** es entrada directa de
`002`; un `M` v3 es idempotente (copia idéntica).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from dm_agent.estado.migracion_v3 import (
    ErrorMigracionV3,
    migrar_payload_v2_a_v3,
)

#: Alias de compatibilidad con el nombre histórico del script.
ErrorMigracion = ErrorMigracionV3


def migrar_archivo(ruta: Path, *, raiz_backups: Path, capitulo_id: str = "") -> Path:
    """Migra el `estado_partida.json` de `ruta` v2→v3 con **backup verificado** (AGENTS §16).

    Antes de mutar, copia el original a `raiz_backups/<timestamp>/<nombre>` y verifica la
    copia por bytes. Escribe el v3 de forma atómica. Idempotente: un archivo ya v3 no se
    reescribe. Devuelve la ruta del backup (aunque no mutara).
    """
    ruta = Path(ruta)
    payload = json.loads(ruta.read_text(encoding="utf-8"))

    if payload.get("version_schema") == 3:
        return _ruta_backup(ruta, raiz_backups)

    nuevo_payload = migrar_payload_v2_a_v3(payload, capitulo_id=capitulo_id)

    backup = _ruta_backup(ruta, raiz_backups)
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ruta, backup)
    if (
        hashlib.sha256(backup.read_bytes()).hexdigest()
        != hashlib.sha256(ruta.read_bytes()).hexdigest()
    ):
        raise ErrorMigracion(f"backup no verificado para {ruta} (AGENTS §16)")

    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(
        json.dumps(nuevo_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporal.replace(ruta)
    return backup


def _ruta_backup(ruta: Path, raiz_backups: Path) -> Path:
    """Ruta de backup determinista basada en el instante de llamada."""
    marca = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    return Path(raiz_backups) / marca / ruta.name


__all__ = ["ErrorMigracion", "ErrorMigracionV3", "migrar_archivo", "migrar_payload_v2_a_v3"]
