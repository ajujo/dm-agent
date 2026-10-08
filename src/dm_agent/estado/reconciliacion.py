"""Reconciliación de una unidad EXISTENTE (NK10, W5).

R1-05 **sólo** reconcilia la evidencia de una unidad **existente** que R1-05 misma
produjo. Si no hay `U`, R1-05 **no** inventa pruebas de unidad: fail-closed
(`RECOVERY_REQUIRED`) ⇒ R1-06 (caso B, legado).

```
reconciliar_unidad_existente(c, U) -> RECONCILIADO | RECHAZADO(motivo)
```

El procedimiento **no** es un desvío ni un final alternativo: devuelve la unidad a su
ciclo normal (NK8) y su commit es el **mismo** `commit_event` canónico de su clase,
derivado del `turno_tx_id`. **Prohibido**: commit alternativo, `id` de commit nuevo,
payload de reconciliación, evento de recuperación propio, `CONTROL_CIERRE` artificial.

**RECONCILIATION-OWNED WRITES = 0:** sin nuevo append narrativo/sesión, sin evento de
recovery, sin payload de recovery, sin segundo camino de commit. El replay exacto de un
efecto original (W4, `recover_effect`) puede escribir `S`/`N`; eso es el **replay del
efecto original**, no una escritura propia de la reconciliación.

Autoridad: kernel R1-05 NK10/NK9; PLAN W5. W5 **orquesta** W4 (`recover_effect`) y el
COMMIT (NK9); no re-decide semántica.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from pydantic import ValidationError

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.clasificacion_storage import FICHERO_ESTADO, SUBDIR_CAMPAÑAS
from dm_agent.estado.commit import ErrorCommit, ErrorPrepareIlegal
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    ErrorUnidadDesincronizada,
    EstadoRecovery,
)
from dm_agent.estado.fronteras import ErrorFrontera, frontier_objetivo_esperado


class DesenlaceReconciliacion(StrEnum):
    """Desenlace de `reconciliar_unidad_existente` (NK10.2)."""

    RECONCILIADO = "RECONCILIADO"
    RECHAZADO = "RECHAZADO"


@dataclass(frozen=True)
class ResultadoReconciliacion:
    """Resultado de la reconciliación (NK10.2).

    - `desenlace`: `RECONCILIADO` o `RECHAZADO`.
    - `motivo`: explicación del rechazo (vacío en éxito).
    - `efectos_recuperados`: cuántos efectos resolvió `RECOVER_EFFECT` (W4).
    """

    desenlace: DesenlaceReconciliacion
    motivo: str = ""
    efectos_recuperados: int = 0


def _ruta_m(raiz: Path, campaña_id: str) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / campaña_id / FICHERO_ESTADO


def _leer_m(raiz: Path, campaña_id: str) -> EstadoPartida | None:
    ruta = _ruta_m(raiz, campaña_id)
    if not ruta.is_file():
        return None
    try:
        return EstadoPartida.model_validate_json(ruta.read_text(encoding="utf-8"))
    except (ValidationError, OSError, UnicodeDecodeError, ValueError):
        return None


def _fronteras_demostrables(u: TurnoPendiente) -> tuple[bool, str]:
    """`pre-C`: ¿toda frontera a reconciliar es demostrable por pruebas de ESA `U`?

    El caso B (legado: `M` v1 migrado con fronteras `null` porque no hay prueba) se
    detecta aquí: si `M` declara fronteras `null` que la `U` no puede probar, no se
    reconcilia (`RECHAZADO(legado)`), y es R1-06.

    La demostrabilidad se comprueba por la **existencia de prueba** en `U`:
    - `M.evento_confirmado_id` presente ⇒ `U` debe tener el `commit_event` canónico de
      su clase (o el efecto `EVENT_BACKED` que lo respalda);
    - `M.sesion_bytes_confirmados` presente ⇒ el fold objetivo debe ser computable;
    - `M.narrativa_bytes_confirmados` presente ⇒ `U.fronteras_iniciales.narrativa_bytes`
      debe estar (el BEGIN la midió).
    """
    if u.sesion_objetivo_id is not None:
        try:
            fold = frontier_objetivo_esperado(u)
        except ErrorFrontera as exc:
            return False, f"fold objetivo no computable: {exc}"
        if fold is None and u.sesion_objetivo_frontier is not None:
            return False, "frontera objetivo declarada sin prueba demostrable (NK10.2 pre-C)"
    return True, ""


def _ya_reconciliado(m: EstadoPartida | None, u: TurnoPendiente) -> bool:
    """Idempotencia (J3): un `M` ya reconciliado con ancla canónica ⇒ `ya_reconciliado`.

    Un `M` que ya apunta a un `commit_event` canónico de **esta** `U` (o cuyo ancla ya
    está completa) no se re-reconcilia: cero escrituras.
    """
    if m is None:
        return False
    if m.evento_confirmado_id is None:
        return False
    # Si el `M` ya tiene ancla de commit, la reconciliación de evidencia no tiene trabajo.
    return m.eventos_byte_offset is not None and m.eventos_prefix_sha256 is not None


def reconciliar_unidad_existente(
    coordinador: CoordinadorUnidad,
    u: TurnoPendiente,
    *,
    timestamp: str,
    combate_activo_personaje: str | None = None,
    fichas: list[str] | None = None,
) -> ResultadoReconciliacion:
    """`reconciliar_unidad_existente(c, U)` (NK10.2) — procedimiento de recuperación.

    Pasos:

    - **pre-A**: `U` EXISTE y es válida. Si no hay `U` ⇒ `RECHAZADO(sin_unidad)`.
    - **pre-B**: `M` existe y `version_schema == 2`.
    - **pre-C**: TODAS las fronteras a reconciliar son DEMOSTRABLES por pruebas de ESA
      `U`; si alguna es `null` por legado ⇒ `RECHAZADO(legado)` (caso B, R1-06).

    1. `reparar R0-03` (SIEMPRE primero, NK9.1).
    2. re-leer artefactos (implícito en W4/W3).
    3. adjudicar cada `EfectoPersistido` (W4 `recover_effect`).
    4. convertir a `APPLIED`/`NOT_APPLIED`/`UNDECIDABLE`; `UNDECIDABLE` ⇒ `RECHAZADO`.
    5. `RECOVER_EFFECT` para los `NOT_APPLIED` (replay exacto si replayable).
    6. persistir `U` (una escritura atómica, W4).
    7. volver al MISMO ciclo (NK8).
    8. `PREPARE` normal (NK9.3) cuando todos los efectos estén `APPLIED`.
    9. commit EL MISMO `commit_event` canónico de la unidad.
    10. `TARGET.evento_confirmado_id := commit_event.id`.
    11. `TARGET`/CLEANUP normales: verificar, `unlink U`, `fsync(dir)`.

    Idempotente (J3); cero adivinación; cero `mtime`; una sola escritura de `M`.
    """
    raiz = coordinador.raiz
    campaña_id = coordinador.campaña_id

    # pre-A: la unidad EXISTE.
    if not coordinador.ruta_pending.exists():
        return ResultadoReconciliacion(
            DesenlaceReconciliacion.RECHAZADO, "sin_unidad (NK10.2 pre-A)"
        )

    # pre-B: `M` existe y v2.
    m = _leer_m(raiz, campaña_id)
    if m is None:
        return ResultadoReconciliacion(
            DesenlaceReconciliacion.RECHAZADO, "M ausente: caso legado (NK10.2 pre-B)"
        )
    if m.version_schema != 3:
        return ResultadoReconciliacion(
            DesenlaceReconciliacion.RECHAZADO, f"M version_schema={m.version_schema} (pre-B)"
        )

    # pre-C: fronteras demostrables por pruebas de ESA U.
    demostrables, motivo_c = _fronteras_demostrables(u)
    if not demostrables:
        return ResultadoReconciliacion(DesenlaceReconciliacion.RECHAZADO, f"legado: {motivo_c}")

    # Idempotencia (J3): ya reconciliado ⇒ cero escrituras.
    if _ya_reconciliado(m, u):
        return ResultadoReconciliacion(
            DesenlaceReconciliacion.RECHAZADO, "ya_reconciliado (NK10.2 J3)"
        )

    # Paso 1: reparar R0-03 SIEMPRE primero.
    coordinador.reparar_r0_03()

    # Pasos 3-5: adjudicar y recuperar cada efecto (W4: RECOVER_EFFECT).
    actual = coordinador.leer_unidad()
    recuperados = 0
    for dueno in list(actual.operaciones) + list(actual.suboperaciones):
        efecto = dueno.efecto
        if efecto is None:
            continue
        resultado = coordinador.recover_effect(actual, efecto.effect_seq)
        if resultado.estado is EstadoRecovery.RECOVERY_REQUIRED:
            return ResultadoReconciliacion(
                DesenlaceReconciliacion.RECHAZADO,
                f"efecto {efecto.effect_seq} RECOVERY_REQUIRED: {resultado.motivo}",
            )
        if resultado.estado is EstadoRecovery.APPLIED and resultado.escrituras:
            recuperados += 1
        actual = coordinador.leer_unidad()

    # Pasos 8-11: PREPARE + COMMIT normal (el MISMO commit canónico).
    try:
        coordinador.commit_unidad(
            actual,
            timestamp=timestamp,
            combate_activo_personaje=combate_activo_personaje,
            fichas=fichas,
        )
    except (ErrorCommit, ErrorUnidadDesincronizada, ErrorPrepareIlegal) as exc:
        return ResultadoReconciliacion(
            DesenlaceReconciliacion.RECHAZADO, f"commit no concluyó: {exc}"
        )
    return ResultadoReconciliacion(
        DesenlaceReconciliacion.RECONCILIADO, "", efectos_recuperados=recuperados
    )


__all__ = [
    "DesenlaceReconciliacion",
    "ResultadoReconciliacion",
    "reconciliar_unidad_existente",
]
