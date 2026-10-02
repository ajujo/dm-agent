"""Orquestación administrativa de migración legacy (R1-06 W2.b).

Une los tres subcontratos de W2 en un único camino administrativo:

W2.a adopción (`estado/adopcion_legacy.py`) → W2.b entry point (`cli.py`) → W2.c selector
(§5.3, writer existente de R1-04).

**No hay journal durable ni crash-recovery aquí**: eso es W5 (instrucción de wave). Este
módulo no duplica el classifier (consume `DiagnosticoStorage` de W1), no transforma `M`, no
reconcilia historia y no toca `U`. El backup VERIFIED precede siempre a la mutación.
"""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.adopcion_legacy import (
    ResultadoAdopcion,
    adoptar_campaña_legacy,
    resultado_si_ya_registrada,
)
from dm_agent.estado.backup import SUBDIR_BACKUPS, crear_backup, ruta_backup
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.migracion_deteccion import (
    ClaseStorage,
    DiagnosticoStorage,
    diagnosticar_storage,
)
from dm_agent.estado.resolucion_campana import ErrorResolucionCampaña, validar_registrada
from dm_agent.estado.seleccion import (
    ErrorSeleccionInvalida,
    cargar_seleccion_de_campaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)

SUBDIR_CAMPANAS = "campañas"
_NOMBRE_SELECTOR = "seleccion_campana.json"


class ErrorMigracion(Exception):
    """Fallo administrativo de migración (entrada/orquestación)."""


class ErrorPendienteU(ErrorMigracion):
    """Hay una `U` pendiente: recovery R1-05 primero (D6); no se migra por debajo."""


class ErrorNoAdoptable(ErrorMigracion):
    """El diagnóstico W1 no es adoptable por W2 (sólo L3, sin mixed/unknown/corrupt)."""


class ErrorSelectorContradictorio(ErrorMigracion):
    """El selector está corrupto/dangling y se pidió publicar: fail-closed (§5.3)."""


@dataclass(frozen=True)
class ResultadoMigracion:
    """Resultado de una operación administrativa de migración."""

    campana_id: str
    clase: str
    dry_run: bool
    meta_publicado: bool
    selector_publicado: bool
    ya_registrada: bool
    backup_dir: str | None
    motivos: tuple[str, ...]


# -- selector (§5.3) -------------------------------------------------------- #


def clasificar_selector(raiz_storage: Path) -> tuple[str, str | None]:
    """Estado §5.3 del selector global: `(S0/S1/S2/S3, campaña_id|None)`, read-only."""
    ruta = ruta_seleccion(raiz_storage)
    if ruta.is_symlink():
        return "S2", None
    try:
        seleccion = cargar_seleccion_de_campaña(raiz_storage)
    except ErrorSeleccionInvalida:
        return "S2", None
    if seleccion is None:
        return "S0", None
    gestor = GestorEstado(raiz_storage)
    try:
        validar_registrada(gestor, seleccion.campaña_id)
    except ErrorResolucionCampaña:
        return "S3", seleccion.campaña_id
    return "S1", seleccion.campaña_id


def _respaldar_selector(raiz_storage: Path) -> Path | None:
    """Backup del selector antes de un reemplazo que cambia su valor (§5.3 regla 6)."""
    ruta = ruta_seleccion(raiz_storage)
    if not ruta.is_file() or ruta.is_symlink():
        return None
    marca = datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
    destino_dir = raiz_storage / SUBDIR_BACKUPS / "_selector" / marca
    destino_dir.mkdir(parents=True, exist_ok=True)
    destino = destino_dir / _NOMBRE_SELECTOR
    shutil.copy2(ruta, destino)
    return destino


def _publicar_selector(
    raiz_storage: Path,
    campaign_id: str,
    *,
    seleccionar: bool,
    permitir_s0: bool,
) -> bool:
    """Publica el selector current **sólo** según §5.3. Devuelve si escribió."""
    estado, target = clasificar_selector(raiz_storage)
    if estado == "S2":
        if seleccionar:
            raise ErrorSelectorContradictorio(
                "el selector está corrupto (S2): fail-closed; reparación administrativa explícita"
            )
        return False
    if estado == "S3":
        if seleccionar:
            raise ErrorSelectorContradictorio(
                f"el selector apunta a una campaña no registrada ({target!r}): fail-closed (S3)"
            )
        return False
    if estado == "S0":
        if not (permitir_s0 or seleccionar):
            return False
        guardar_seleccion_de_campaña(raiz_storage, CampañaSeleccionada(campaña_id=campaign_id))
        return True
    # S1 current válido
    if target == campaign_id:
        return False
    if not seleccionar:
        return False
    _respaldar_selector(raiz_storage)
    guardar_seleccion_de_campaña(raiz_storage, CampañaSeleccionada(campaña_id=campaign_id))
    return True


# -- enumeración read-only -------------------------------------------------- #


def enumerar_legacy(raiz_storage: Path | str) -> list[DiagnosticoStorage]:
    """Clasifica (read-only) las campañas reales bajo `campañas/`; devuelve las L3."""
    raiz = Path(raiz_storage)
    base = raiz / SUBDIR_CAMPANAS
    if not base.is_dir():
        return []
    halladas: list[DiagnosticoStorage] = []
    for entrada in sorted(base.iterdir()):
        if not entrada.is_dir() or entrada.is_symlink():
            continue
        diagnostico = diagnosticar_storage(raiz, entrada.name)
        if diagnostico.clase is ClaseStorage.L3_LEGACY_SIN_META:
            halladas.append(diagnostico)
    return halladas


# -- migración -------------------------------------------------------------- #


def migrar_campaña_legacy(
    raiz_storage: Path | str,
    campaign_id: str,
    *,
    seleccionar: bool = False,
    dry_run: bool = False,
    permitir_selector_s0: bool = True,
) -> ResultadoMigracion:
    """Migra **una** campaña legacy por identidad explícita.

    Orden load-bearing: diagnóstico W1 → gate `U` (D6) → adopción de clase (sólo L3) →
    backup VERIFIED (W0) → **re-diagnóstico** (TOCTOU/S1) → adopción (W2.a) → selector
    (W2.c). Si algo falla antes del write, 0 mutación de `meta.json`.
    """
    raiz = Path(raiz_storage)
    diagnostico = diagnosticar_storage(raiz, campaign_id)

    if diagnostico.tiene_u:
        raise ErrorPendienteU(
            f"la campaña {campaign_id!r} tiene una U pendiente: recovery R1-05 primero (D6); "
            "no se migra por debajo de una U"
        )

    if dry_run:
        return ResultadoMigracion(
            campana_id=campaign_id,
            clase=str(diagnostico.clase),
            dry_run=True,
            meta_publicado=False,
            selector_publicado=False,
            ya_registrada=False,
            backup_dir=None,
            motivos=("dry-run: sólo clasificación", *diagnostico.motivos),
        )

    # Idempotencia física **antes** del gate de clase: un retry de una adopción ya completada
    # es no-op aunque W1 (sin journal, W5) reporte el post-adopción como unknown/mixed. Si
    # `meta.json` existe y difiere ⇒ fail-closed (no se reescribe).
    ya = resultado_si_ya_registrada(raiz, campaign_id)
    if ya is not None:
        selector_publicado = _publicar_selector(
            raiz,
            campaign_id,
            seleccionar=seleccionar,
            permitir_s0=permitir_selector_s0,
        )
        return ResultadoMigracion(
            campana_id=campaign_id,
            clase=str(diagnostico.clase),
            dry_run=False,
            meta_publicado=False,
            selector_publicado=selector_publicado,
            ya_registrada=True,
            backup_dir=None,
            motivos=("ya registrada: no-op idempotente", *diagnostico.motivos),
        )

    # Publicación de selector pedida explícitamente: S2/S3 son fail-closed **antes** de mutar
    # (§5.3 regla 4), para no dejar una adopción parcial por un selector irreparable.
    if seleccionar:
        estado_pre, target_pre = clasificar_selector(raiz)
        if estado_pre in {"S2", "S3"}:
            raise ErrorSelectorContradictorio(
                f"selector {estado_pre} ({target_pre!r}): no se publica ni se adopta "
                "(fail-closed; reparación administrativa explícita)"
            )

    if diagnostico.clase is not ClaseStorage.L3_LEGACY_SIN_META:
        raise ErrorNoAdoptable(
            f"la campaña {campaign_id!r} no es adoptable por W2: clase={diagnostico.clase}, "
            f"mixed={diagnostico.mixed_schema}, unknown={diagnostico.unknown}, "
            f"corrupto={diagnostico.corrupto} ({'; '.join(diagnostico.motivos)})"
        )

    migracion_id = uuid.uuid4().hex
    manifest = crear_backup(
        raiz,
        campaign_id,
        migracion_id=migracion_id,
        clase_origen=str(diagnostico.clase),
    )
    backup_dir = str(ruta_backup(raiz, campaign_id, migracion_id))

    # TOCTOU/S1: las precondiciones se re-validan justo antes de mutar.
    revalidado = diagnosticar_storage(raiz, campaign_id)
    if revalidado.tiene_u or revalidado.clase is not ClaseStorage.L3_LEGACY_SIN_META:
        raise ErrorNoAdoptable(
            f"la campaña {campaign_id!r} cambió durante la migración: clase={revalidado.clase}, "
            f"tiene_u={revalidado.tiene_u}; no se muta"
        )

    adopcion: ResultadoAdopcion = adoptar_campaña_legacy(
        raiz_storage=raiz,
        campaign_id=campaign_id,
        diagnostico=revalidado,
        manifest=manifest,
    )

    # Meta adoption confirmada físicamente antes de cualquier publicación de selector.
    if not adopcion.meta_path.is_file():
        raise ErrorMigracion(
            f"la adopción de {campaign_id!r} no dejó meta.json físico: no se publica selector"
        )

    selector_publicado = _publicar_selector(
        raiz,
        campaign_id,
        seleccionar=seleccionar,
        permitir_s0=permitir_selector_s0,
    )

    return ResultadoMigracion(
        campana_id=campaign_id,
        clase=str(diagnostico.clase),
        dry_run=False,
        meta_publicado=not adopcion.ya_registrada,
        selector_publicado=selector_publicado,
        ya_registrada=adopcion.ya_registrada,
        backup_dir=backup_dir,
        motivos=diagnostico.motivos,
    )


__all__ = [
    "ErrorMigracion",
    "ErrorNoAdoptable",
    "ErrorPendienteU",
    "ErrorSelectorContradictorio",
    "ResultadoMigracion",
    "clasificar_selector",
    "enumerar_legacy",
    "migrar_campaña_legacy",
]
