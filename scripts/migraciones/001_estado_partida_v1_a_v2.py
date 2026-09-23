"""Migrador **de forma** `EstadoPartida` v1 → v2 (R1-05-NK14.1).

Este migrador fija **sólo la forma** de los campos: sube `version_schema` de `1` a
`2` e introduce a `null` (UNKNOWN) las fronteras confirmadas de `M` v2 (NK1.1).
**No** crea fronteras históricas y **no** reconcilia nada: `null` = DESCONOCIDO ≠
`0` = vacío confirmado. Un `M` v2 migrado no puede probar sus fronteras ⇒ su
admisión devuelve `RECOVERY_REQUIRED` (eso lo decide la wave que corresponda).

Alcance y límite. El kernel (NK14.1) manda aquí **la forma**, no la migración
productiva de `storage/` real — eso es **R1-06**. Este módulo no recorre campañas,
no arranca nada y no se invoca desde el producto: expone una transformación pura
`migrar_payload_v1_a_v2` y un envoltorio de archivo con **backup verificado**
(AGENTS §16) que los tests ejercitan sobre fixtures temporales.

Espejo `scripts/_regreso/`: la lógica de soporte vive bajo `scripts/`; no es código
productivo ni test de `tests/**`.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

#: Campos que el migrador **introduce** en v2 con valor `null` (UNKNOWN). Los tres
#: offsets + sus tres huellas + el `id` del evento de commit (NK14.1).
CAMPOS_NUEVOS_NULL: tuple[str, ...] = (
    "sesion_bytes_confirmados",
    "sesion_prefix_sha256",
    "evento_confirmado_id",
    "eventos_byte_offset",
    "eventos_prefix_sha256",
    "narrativa_bytes_confirmados",
    "narrativa_prefix_sha256",
)

#: Campos de `M` v1 que el migrador **conserva** sin cambio (NK14.1).
CAMPOS_CONSERVADOS: tuple[str, ...] = (
    "id",
    "campaña_id",
    "personaje_activo_id",
    "fase_actual",
    "escena_actual",
    "turno",
    "sesion_id",
)


class ErrorMigracion(Exception):
    """El payload no es un `EstadoPartida` v1 migrable (fail-closed)."""


def migrar_payload_v1_a_v2(payload: dict) -> dict:
    """Transforma **en memoria** un payload v1 en su forma v2 (NK14.1).

    Idempotente: aplicar sobre un payload ya v2 devuelve una copia idéntica.
    Conserva `sesion_id` y el resto de campos de v1, añade a `null` las fronteras
    nuevas y fija `version_schema = 2`. No calcula ninguna frontera histórica.
    """
    if not isinstance(payload, dict):
        raise ErrorMigracion(f"payload no es un objeto: {type(payload).__name__}")

    version = payload.get("version_schema")
    if version == 2:
        # Idempotencia: ya migrado ⇒ copia idéntica (sin re-añadir ni re-ordenar).
        return dict(payload)
    if version != 1:
        raise ErrorMigracion(
            f"version_schema={version!r} no migrable por 001 (sólo 1 -> 2, NK14.1)"
        )

    resultado: dict = {campo: payload[campo] for campo in CAMPOS_CONSERVADOS if campo in payload}
    # Preservar cualquier campo adicional desconocido de v1 (no inventar pérdidas).
    for clave, valor in payload.items():
        if clave not in resultado and clave != "version_schema":
            resultado[clave] = valor
    for campo in CAMPOS_NUEVOS_NULL:
        resultado[campo] = None
    resultado["version_schema"] = 2
    return resultado


def migrar_archivo(ruta: Path, *, raiz_backups: Path) -> Path:
    """Migra el `estado_partida.json` de `ruta`, con **backup verificado** (AGENTS §16).

    Antes de mutar, copia el original a
    `raiz_backups/<timestamp>/<nombre>` y **verifica** que la copia tiene los mismos
    bytes. Sólo entonces escribe el v2 de forma atómica. Idempotente: un archivo ya
    v2 no se reescribe (bytes idénticos).

    Devuelve la ruta del backup (aunque no se haya mutado). **No** recorre campañas
    ni storage productivo: el llamador decide el archivo.
    """
    ruta = Path(ruta)
    texto = ruta.read_text(encoding="utf-8")
    payload = json.loads(texto)

    if payload.get("version_schema") == 2:
        # Idempotente: ya v2 ⇒ no se toca el archivo; se devuelve la ruta de backup
        # calculada sin escribir (llamada repetible sin efecto).
        return _ruta_backup(ruta, raiz_backups)

    nuevo_payload = migrar_payload_v1_a_v2(payload)

    # Backup ANTES de mutar, verificado por bytes.
    backup = _ruta_backup(ruta, raiz_backups)
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ruta, backup)
    if (
        hashlib.sha256(backup.read_bytes()).hexdigest()
        != hashlib.sha256(ruta.read_bytes()).hexdigest()
    ):
        raise ErrorMigracion(f"backup no verificado para {ruta} (AGENTS §16)")

    # Escritura atómica del v2 (tmp + replace), sin depender del paquete producto.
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
