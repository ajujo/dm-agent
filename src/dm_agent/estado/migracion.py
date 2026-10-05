"""Orquestación administrativa de migración legacy (R1-06 W2.b + W5).

Une los tres subcontratos de W2 en un único camino administrativo:

W2.a adopción (`estado/adopcion_legacy.py`) → W2.b entry point (`cli.py`) → W2.c selector
(§5.3, writer existente de R1-04).

**W5 añade el journal administrativo** (`storage/campañas/<c>/migracion/journal.json`,
PLAN §5.1/§5.2) con transiciones de fase, adjudicación **física** por artefacto (§5.5) y
reanudación idempotente de una migración interrumpida (§5.6). El journal declara
**intención**: el estado físico manda (`PHYSICAL STATE OUTRANKS STALE JOURNAL`).

Este módulo no duplica el classifier (consume `DiagnosticoStorage` de W1), no transforma
`M` (W3), no reconcilia historia y no toca `U` (R1-05). El backup VERIFIED precede siempre
a la mutación.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import ValidationError

from dm_agent.esquemas.migracion import (
    VERSION_JOURNAL_MIGRACION,
    EstadoArtefacto,
    FaseMigracion,
    JournalMigracion,
    texto_journal_persistido,
)
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.adopcion_legacy import (
    ErrorAdopcion,
    ErrorCreadoEnNoDerivable,
    ErrorMetaConflicto,
    ResultadoAdopcion,
    adoptar_campaña_legacy,
    resultado_si_ya_registrada,
)
from dm_agent.estado.backup import (
    NOMBRE_MANIFEST,
    SUBDIR_BACKUPS,
    ErrorBackup,
    EstadoBackup,
    clasificar_backup,
    crear_backup,
    leer_manifest_backup,
    ruta_backup,
    verificar_backup,
)
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.io import escribir_json_durable
from dm_agent.estado.migracion_deteccion import (
    ClaseStorage,
    DiagnosticoStorage,
    ErrorDeteccion,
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
SUBDIR_MIGRACION = "migracion"
NOMBRE_JOURNAL = "journal.json"
_NOMBRE_SELECTOR = "seleccion_campana.json"
_NOMBRE_META = "meta.json"
_NOMBRE_M = "estado_partida.json"
_NOMBRE_U = "turno_pendiente.json"


class ErrorMigracion(Exception):
    """Fallo administrativo de migración (entrada/orquestación)."""


class ErrorPendienteU(ErrorMigracion):
    """Hay una `U` pendiente: recovery R1-05 primero (D6); no se migra por debajo."""


class ErrorNoAdoptable(ErrorMigracion):
    """El diagnóstico W1 no es adoptable por W2 (sólo L3, sin mixed/unknown/corrupt)."""


class ErrorSelectorContradictorio(ErrorMigracion):
    """El selector está corrupto/dangling y se pidió publicar: fail-closed (§5.3)."""


class ErrorJournalMigracion(ErrorMigracion):
    """Fallo del journal administrativo de migración (W5)."""


class ErrorJournalCorrupto(ErrorJournalMigracion):
    """`journal.json` ilegible/incoherente: fail-closed, no se ignora ni se borra (§5.6)."""


class ErrorJournalVersionDesconocida(ErrorJournalMigracion):
    """`version_journal` ≠ 1: no se parsea como latest ni con defaults (§5.1)."""


class ErrorJournalAjeno(ErrorJournalMigracion):
    """El journal pertenece a otra campaña: no se aplica cross-campaign (§5.1)."""


class ErrorMigracionNoResumible(ErrorMigracion):
    """Estado adjudicado como no resumible (UNDECIDABLE / RESTORE-REQUIRED): fail-closed."""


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
    """Clasifica (read-only) las campañas bajo `campañas/`; devuelve las **legacy**.

    R1-06 W7-F1: «legacy» incluye `L3` (sin `M`), `L4` (`M` v1) y `L5` (`M` v2 con fronteras
    `null`): todas son adoptables/transformables por el entry point administrativo y
    `--todas` debe alcanzarlas. No se enumeran `current` (`L1`/`L2`), corruptas (`L8`) ni
    estados `unknown`/`mixed` (fail-closed).
    """
    raiz = Path(raiz_storage)
    base = raiz / SUBDIR_CAMPANAS
    if not base.is_dir():
        return []
    halladas: list[DiagnosticoStorage] = []
    for entrada in sorted(base.iterdir()):
        if not entrada.is_dir() or entrada.is_symlink():
            continue
        diagnostico = diagnosticar_storage(raiz, entrada.name)
        if diagnostico.clase in (
            ClaseStorage.L3_LEGACY_SIN_META,
            ClaseStorage.L4_M_V1,
            ClaseStorage.L5_M_V2_LEGACY,
        ):
            halladas.append(diagnostico)
    return halladas


# -- journal administrativo (W5) -------------------------------------------- #


def ruta_migracion(raiz_storage: Path | str, campaign_id: str) -> Path:
    """Directorio del journal administrativo de `campaign_id` (PLAN §5.1)."""
    return Path(raiz_storage) / SUBDIR_CAMPANAS / campaign_id / SUBDIR_MIGRACION


def ruta_journal(raiz_storage: Path | str, campaign_id: str) -> Path:
    """Ruta exacta `storage/campañas/<c>/migracion/journal.json` (PLAN §5.1)."""
    return ruta_migracion(raiz_storage, campaign_id) / NOMBRE_JOURNAL


def _sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _sha256_fichero(ruta: Path) -> str:
    return _sha256_bytes(ruta.read_bytes())


def _sha_companion(backup_dir: Path) -> str | None:
    """Huella del companion `manifest.sha256` del backup (o `None` si no existe)."""
    companion = backup_dir / "manifest.sha256"
    if not companion.is_file() or companion.is_symlink():
        return None
    return companion.read_text(encoding="utf-8").strip()


def _publicar_journal(ruta: Path, texto: str) -> None:
    """Publicación durable del journal: atómica + `fsync_dir`, vía `estado/io.py`.

    Es el primitive de durabilidad NK14 (mismo contrato que W3 M-2) aplicado al journal.
    Es un **seam** de inyección de fallo: el crash matrix puede sustituir esta función (o
    `estado.io.fsync_dir`) para simular cada boundary sin cambiar la semántica productiva.
    """
    escribir_json_durable(ruta, texto)


def escribir_journal(raiz_storage: Path | str, campaign_id: str, journal: JournalMigracion) -> Path:
    """Escribe el journal de forma durable (writer único de W5)."""
    if journal.campaign_id != campaign_id:
        raise ErrorJournalAjeno(
            f"journal de {journal.campaign_id!r} no se escribe en {campaign_id!r}"
        )
    ruta = ruta_journal(raiz_storage, campaign_id)
    _publicar_journal(ruta, texto_journal_persistido(journal))
    return ruta


def leer_journal(raiz_storage: Path | str, campaign_id: str) -> JournalMigracion | None:
    """Lee el journal **sin escribir**. `None` si no existe (fase `AUSENTE`).

    Raises:
        ErrorJournalCorrupto: JSON/esquema inválido, symlink o ilegible.
        ErrorJournalVersionDesconocida: `version_journal` ≠ 1 (no se parsea como latest).
    """
    ruta = ruta_journal(raiz_storage, campaign_id)
    if ruta.is_symlink():
        raise ErrorJournalCorrupto(f"{ruta} es un symlink: no es un journal válido")
    if not ruta.is_file():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ErrorJournalCorrupto(f"journal ilegible en {ruta}: {exc}") from exc
    if not isinstance(datos, dict):
        raise ErrorJournalCorrupto(f"journal no es un objeto JSON en {ruta}")
    version = datos.get("version_journal")
    if version != VERSION_JOURNAL_MIGRACION:
        raise ErrorJournalVersionDesconocida(
            f"journal {ruta} declara version_journal={version!r}; este programa solo "
            f"entiende la {VERSION_JOURNAL_MIGRACION}"
        )
    try:
        return JournalMigracion.model_validate(datos)
    except ValidationError as exc:
        raise ErrorJournalCorrupto(f"journal inválido en {ruta}: {exc}") from exc


class OutcomeMigracion(StrEnum):
    """Decisión de adjudicación de una migración administrativa (W5, §5.5/§5.6)."""

    ALREADY_COMPLETE = "ALREADY_COMPLETE"
    RESUMABLE = "RESUMABLE"
    ROLL_FORWARD = "ROLL_FORWARD"
    RESTORE_REQUIRED = "RESTORE_REQUIRED"
    UNDECIDABLE = "UNDECIDABLE"
    MIGRATION_REQUIRED = "MIGRATION_REQUIRED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    NOT_INTERRUPTED = "NOT_INTERRUPTED"


@dataclass(frozen=True)
class AdjudicacionMigracion:
    """Resultado read-only de `adjudicar_migracion` (physical state outranks journal)."""

    campaign_id: str
    outcome: OutcomeMigracion
    fase: FaseMigracion | None
    artefactos: tuple[tuple[str, EstadoArtefacto], ...]
    motivo: str
    accionable: str = ""
    journal: JournalMigracion | None = None

    def artefacto(self, nombre: str) -> EstadoArtefacto:
        """Veredicto físico del artefacto `nombre` (`ABSENT` si no se inspeccionó)."""
        for clave, estado in self.artefactos:
            if clave == nombre:
                return estado
        return EstadoArtefacto.PHYSICALLY_ABSENT


def _estado_backup_fisico(
    raiz: Path, campaign_id: str, journal: JournalMigracion
) -> tuple[EstadoArtefacto, Path | None]:
    """Veredicto físico del backup: VERIFIED/RESTORABLE **bound** a esta migración."""
    if not journal.backup_dir:
        # Fase BACKUP_PENDIENTE/DETECTADO: el journal aún no registró la ruta. Se deriva de la
        # identidad (`migracion_id`), no de `mtime`/orden de directorio. Si no existe, ABSENT.
        ruta = ruta_backup(raiz, campaign_id, journal.migracion_id)
    else:
        ruta = Path(journal.backup_dir)
        if not ruta.is_absolute():
            ruta = raiz / ruta
    if ruta.is_symlink():
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID, ruta
    if not ruta.is_dir():
        return EstadoArtefacto.PHYSICALLY_ABSENT, ruta
    ruta_manifest = ruta / NOMBRE_MANIFEST
    if ruta_manifest.is_symlink():
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID, ruta
    if not ruta_manifest.is_file():
        # Residuo de `crear_backup` abortado (CW2) **sin manifest publicado**: no es un
        # backup committed, sino un intento descartable/reintentable (PLAN §8-W0). Se
        # adjudica como `ABSENT` (W0 `crear_backup` lo descarta al reintentar). Un
        # manifest presente pero corrupto/tampered/ajeno sigue siendo `INVALID`/fail-closed.
        return EstadoArtefacto.PHYSICALLY_ABSENT, ruta
    try:
        manifest = leer_manifest_backup(ruta)
    except ErrorBackup:
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID, ruta
    if manifest.campaign_id != campaign_id or manifest.migracion_id != journal.migracion_id:
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID, ruta
    try:
        nivel = clasificar_backup(ruta)
    except ErrorBackup:
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID, ruta
    if nivel in (EstadoBackup.VERIFIED, EstadoBackup.RESTORABLE):
        return EstadoArtefacto.PHYSICALLY_PRESENT_VALID, ruta
    return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID, ruta


def _estado_meta_fisico(raiz: Path, campaign_id: str) -> EstadoArtefacto:
    """Veredicto físico de `meta.json` (bytes exactos esperados o inválido/conflicto)."""
    try:
        ya = resultado_si_ya_registrada(raiz, campaign_id)
    except (ErrorMetaConflicto, ErrorCreadoEnNoDerivable):
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID
    if ya is None:
        return EstadoArtefacto.PHYSICALLY_ABSENT
    return EstadoArtefacto.PHYSICALLY_PRESENT_VALID


def _estado_m_fisico(raiz: Path, campaign_id: str) -> EstadoArtefacto:
    """Veredicto físico de `estado_partida.json` (`M`)."""
    ruta = raiz / SUBDIR_CAMPANAS / campaign_id / _NOMBRE_M
    if ruta.is_symlink():
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID
    if not ruta.is_file():
        return EstadoArtefacto.PHYSICALLY_ABSENT
    try:
        diagnostico = diagnosticar_storage(raiz, campaign_id)
    except ErrorDeteccion:
        return EstadoArtefacto.AMBIGUOUS
    if diagnostico.corrupto or diagnostico.registro_corrupto:
        return EstadoArtefacto.PHYSICALLY_PRESENT_INVALID
    return EstadoArtefacto.PHYSICALLY_PRESENT_VALID


def _adjudicar_sin_journal(raiz: Path, campaign_id: str) -> AdjudicacionMigracion:
    """Sin journal: backup/ruido aislado **no** basta para reanudar (§5.6, OBS-2)."""
    try:
        diagnostico = diagnosticar_storage(raiz, campaign_id)
    except ErrorDeteccion as exc:
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.UNDECIDABLE,
            None,
            (),
            f"no se pudo clasificar {campaign_id!r}: {exc}",
            "revisa el storage antes de reanudar",
        )
    if diagnostico.clase is ClaseStorage.L3_LEGACY_SIN_META:
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.MIGRATION_REQUIRED,
            None,
            (),
            "legacy L3 sin journal de migración: no es una migración interrumpida",
            f"ejecuta `dm-agent migrar-storage --campaña {campaign_id}`",
            None,
        )
    if diagnostico.tiene_m and not diagnostico.corrupto:
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.NOT_INTERRUPTED,
            None,
            (),
            "hay M físico (current o legacy): no es una migración interrumpida",
        )
    if diagnostico.interrupted or diagnostico.mixed_schema:
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.UNDECIDABLE,
            None,
            (),
            "estado mixto sin journal: un backup aislado no demuestra migración interrumpida "
            "(§5.6); no se reanuda ni se borra",
            "revisa/restaura manualmente (fail-closed)",
        )
    if diagnostico.corrupto:
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.UNDECIDABLE,
            None,
            (),
            "storage corrupto sin journal: fail-closed (D4)",
        )
    return AdjudicacionMigracion(
        campaign_id,
        OutcomeMigracion.UNDECIDABLE,
        None,
        (),
        "sin journal y sin evidencia de migración interrumpida",
    )


# -- matriz de adjudicación fase × artefacto (W5, closed-world) ------------- #


@dataclass(frozen=True)
class _Adjudicacion:
    """Estado físico observado + journal, listo para adjudicar (read-only)."""

    campaign_id: str
    journal: JournalMigracion
    artefactos: tuple[tuple[str, EstadoArtefacto], ...]
    meta: EstadoArtefacto
    backup: EstadoArtefacto

    @property
    def fase(self) -> FaseMigracion:
        return self.journal.fase

    def resultado(
        self, outcome: OutcomeMigracion, motivo: str, accionable: str = ""
    ) -> AdjudicacionMigracion:
        return AdjudicacionMigracion(
            self.campaign_id,
            outcome,
            self.journal.fase,
            self.artefactos,
            motivo,
            accionable,
            self.journal,
        )


def _res_backup_invalido(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return ctx.resultado(
        OutcomeMigracion.RESTORE_REQUIRED,
        "backup publicado pero inválido/tampered/ajeno: no autoriza mutación",
        "restaura desde un backup VERIFIED/RESTORABLE con la operación administrativa",
    )


def _res_meta_invalido(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return ctx.resultado(
        OutcomeMigracion.RESTORE_REQUIRED,
        "meta.json presente pero inválido/conflictivo: no se reescribe (fail-closed)",
        "restaura desde backup o revisa manualmente",
    )


def _adj_ausente(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    """`AUSENTE` es un estado lógico (sin journal); un journal con esa fase es inválido."""
    return ctx.resultado(
        OutcomeMigracion.UNDECIDABLE,
        "journal con fase AUSENTE persistida: estado lógico que no debería existir en disco",
        "elimina el journal o usa `dm-agent migrar-storage --campaña <id>` si procede",
    )


def _adj_fallido(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return ctx.resultado(
        OutcomeMigracion.UNDECIDABLE,
        ctx.journal.motivo_fallo or "migración fallida (terminal): requiere intervención humana",
        "revisa el storage; no se reanuda automáticamente",
    )


def _adj_done(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        return ctx.resultado(OutcomeMigracion.ALREADY_COMPLETE, "migración ya completa (DONE)")
    return ctx.resultado(
        OutcomeMigracion.UNDECIDABLE,
        "journal DONE pero meta.json ausente/inválido: el estado físico manda",
    )


def _adj_backup_en_curso(ctx: _Adjudicacion, causa: str) -> AdjudicacionMigracion:
    """Fases `DETECTADO`/`BACKUP_PENDIENTE` (aún sin backup verificado)."""
    if ctx.backup is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_backup_invalido(ctx)
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_meta_invalido(ctx)
    # F3: `meta.json` current en una fase previa al backup demuestra que la adopción ya
    # ocurrió sin un preimage verificado precedente. Un backup creado *después* no
    # demuestra el preimage (PLAN §5.6: `hay current ⇒ mixed-schema`). Fail-closed.
    if (
        ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_VALID
        and ctx.backup is not EstadoArtefacto.PHYSICALLY_PRESENT_VALID
    ):
        return ctx.resultado(
            OutcomeMigracion.UNDECIDABLE,
            f"meta.json current con journal en {ctx.fase.value} ({causa}): mixed-schema; "
            "no hay backup VERIFIED pre-migración que preceda la adopción",
            "revisa/restaura manualmente (fail-closed); no se crea un backup post-adopción",
        )
    if ctx.backup is EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        return ctx.resultado(
            OutcomeMigracion.ROLL_FORWARD,
            "backup VERIFIED físicamente aunque el journal esté atrás",
        )
    return ctx.resultado(
        OutcomeMigracion.RESUMABLE,
        "migración interrumpida durante el backup: reanudable",
        f"ejecuta `dm-agent migrar-storage --campaña {ctx.campaign_id}` para reanudar",
    )


def _adj_detectado(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_backup_en_curso(ctx, "fase DETECTADO")


def _adj_backup_pendiente(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_backup_en_curso(ctx, "fase BACKUP_PENDIENTE")


def _adj_tras_backup(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    """Fases `BACKUP_VERIFICADO`/`ADOPTANDO` (backup ya verificado)."""
    if ctx.backup is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_backup_invalido(ctx)
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_meta_invalido(ctx)
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        return ctx.resultado(
            OutcomeMigracion.ROLL_FORWARD,
            "meta.json ya adoptado físicamente aunque el journal esté atrás",
        )
    return ctx.resultado(
        OutcomeMigracion.RESUMABLE,
        "migración interrumpida durante la adopción: reanudable",
        f"ejecuta `dm-agent migrar-storage --campaña {ctx.campaign_id}` para reanudar",
    )


def _adj_backup_verificado(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_tras_backup(ctx)


def _adj_adoptando(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_tras_backup(ctx)


def _adj_adopcion_completa(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    """Fases `ADOPTADO`/`RECONCILIANDO`/`APLICADO` (adopción ya durable)."""
    if ctx.backup is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_backup_invalido(ctx)
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_meta_invalido(ctx)
    if ctx.meta is not EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        return ctx.resultado(
            OutcomeMigracion.UNDECIDABLE,
            "journal adelantado a la realidad física: meta.json no está presente/válido",
        )
    return ctx.resultado(
        OutcomeMigracion.ROLL_FORWARD,
        "adopción física completa: se reconoce el avance del journal",
    )


def _adj_adoptado(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_adopcion_completa(ctx)


def _adj_reconciliando(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_adopcion_completa(ctx)


def _adj_aplicado(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    return _adj_adopcion_completa(ctx)


def _adj_publicado(ctx: _Adjudicacion) -> AdjudicacionMigracion:
    if ctx.backup is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_backup_invalido(ctx)
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        return _res_meta_invalido(ctx)
    if ctx.meta is EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        return ctx.resultado(
            OutcomeMigracion.ROLL_FORWARD,
            "current físicamente publicado aunque el journal no marque DONE",
        )
    return ctx.resultado(
        OutcomeMigracion.RESTORE_REQUIRED,
        "journal PUBLICADO pero current físico ausente/inválido",
    )


#: Matriz **closed-world**: una entrada explícita por cada fase normativa (§5.2).
#: Si una fase del enum no tiene adjudicador, el `assert` falla al importar (guard).
_ADJUDICADORES: dict[FaseMigracion, Callable[[_Adjudicacion], AdjudicacionMigracion]] = {
    FaseMigracion.AUSENTE: _adj_ausente,
    FaseMigracion.DETECTADO: _adj_detectado,
    FaseMigracion.BACKUP_PENDIENTE: _adj_backup_pendiente,
    FaseMigracion.BACKUP_VERIFICADO: _adj_backup_verificado,
    FaseMigracion.ADOPTANDO: _adj_adoptando,
    FaseMigracion.ADOPTADO: _adj_adoptado,
    FaseMigracion.RECONCILIANDO: _adj_reconciliando,
    FaseMigracion.APLICADO: _adj_aplicado,
    FaseMigracion.PUBLICADO: _adj_publicado,
    FaseMigracion.DONE: _adj_done,
    FaseMigracion.FALLIDO_UNDECIDABLE: _adj_fallido,
}

assert frozenset(_ADJUDICADORES) == frozenset(FaseMigracion), (
    "matriz de adjudicación W5 incompleta: falta una fase normativa del PLAN §5.2"
)


def fases_adjudicadas() -> frozenset[FaseMigracion]:
    """Fases con adjudicador explícito (closed-world; == `FaseMigracion`)."""
    return frozenset(_ADJUDICADORES)


def adjudicar_migracion(
    raiz_storage: Path | str,
    campaign_id: str,
    *,
    journal: JournalMigracion | None = None,
) -> AdjudicacionMigracion:
    """Adjudica el estado de una migración **sin escribir** (PLAN §5.5/§5.6).

    Orden load-bearing: `U` física primero (D6) → lectura del journal → estado físico de
    cada artefacto. El journal declara intención; la realidad física manda. Un journal de
    otra campaña, corrupto o con versión desconocida ⇒ fail-closed.
    """
    raiz = Path(raiz_storage)
    ruta_u = raiz / SUBDIR_CAMPANAS / campaign_id / _NOMBRE_U
    if ruta_u.exists() or ruta_u.is_symlink():
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.RECOVERY_REQUIRED,
            None,
            (),
            f"U pendiente en disco ({ruta_u}): recovery R1-05 primero (D6)",
            "resuelve la U con el protocolo R1-05 antes de migrar",
        )
    if journal is None:
        journal = leer_journal(raiz, campaign_id)
    if journal is None:
        return _adjudicar_sin_journal(raiz, campaign_id)
    if journal.campaign_id != campaign_id:
        return AdjudicacionMigracion(
            campaign_id,
            OutcomeMigracion.UNDECIDABLE,
            journal.fase,
            (),
            f"journal de {journal.campaign_id!r} no corresponde a {campaign_id!r} (wrong target)",
            "no se aplica un journal ajeno",
            journal,
        )

    _backup_estado, _ = _estado_backup_fisico(raiz, campaign_id, journal)
    artefactos = (
        ("meta", _estado_meta_fisico(raiz, campaign_id)),
        ("m", _estado_m_fisico(raiz, campaign_id)),
        ("backup", _backup_estado),
    )
    mapa = dict(artefactos)
    meta = mapa["meta"]
    backup = mapa["backup"]

    contexto = _Adjudicacion(campaign_id, journal, artefactos, meta, backup)
    return _ADJUDICADORES[journal.fase](contexto)


def _journal_nuevo(
    campaign_id: str, migracion_id: str, diagnostico: DiagnosticoStorage
) -> JournalMigracion:
    """Journal fresco en fase `DETECTADO` (aún sin backup)."""
    return JournalMigracion(
        version_journal=VERSION_JOURNAL_MIGRACION,
        migracion_id=migracion_id,
        campaign_id=campaign_id,
        clase_origen=str(diagnostico.clase or "desconocida"),
        fase=FaseMigracion.DETECTADO,
        backup_dir="",
        backup_manifest_sha256=None,
        backup_verificado=False,
        artefactos={},
        publicado=False,
        creado_en=datetime.now(UTC).isoformat(),
        motivo_fallo=None,
    )


def _escribir_fase(
    raiz: Path,
    campaign_id: str,
    journal: JournalMigracion,
    fase: FaseMigracion,
    *,
    artefactos_update: dict[str, EstadoArtefacto] | None = None,
    **cambios: object,
) -> JournalMigracion:
    """Avanza el journal a `fase` de forma durable y devuelve el nuevo journal."""
    base = journal.model_dump()
    base.update(cambios)
    base["fase"] = fase
    if artefactos_update:
        artefactos = dict(base.get("artefactos") or {})
        artefactos.update(artefactos_update)
        base["artefactos"] = artefactos
    nuevo = JournalMigracion.model_validate(base)
    escribir_journal(raiz, campaign_id, nuevo)
    return nuevo


def _ruta_backup_de_journal(raiz: Path, campaign_id: str, journal: JournalMigracion) -> Path:
    if journal.backup_dir:
        ruta = Path(journal.backup_dir)
        return ruta if ruta.is_absolute() else raiz / ruta
    return ruta_backup(raiz, campaign_id, journal.migracion_id)


def _asegurar_backup(raiz: Path, campaign_id: str, journal: JournalMigracion) -> JournalMigracion:
    """Step BACKUP: re-verifica el backup en cada retry; crea si no lo hay."""
    estado, ruta = _estado_backup_fisico(raiz, campaign_id, journal)
    if estado is EstadoArtefacto.PHYSICALLY_PRESENT_VALID and ruta is not None:
        try:
            verificar_backup(ruta)
        except ErrorBackup as exc:
            raise ErrorMigracionNoResumible(
                f"backup no re-verificable en cada retry: {exc}"
            ) from exc
        return _escribir_fase(
            raiz,
            campaign_id,
            journal,
            FaseMigracion.BACKUP_VERIFICADO,
            artefactos_update={"backup": EstadoArtefacto.PHYSICALLY_PRESENT_VALID},
            backup_dir=ruta.relative_to(raiz).as_posix(),
            backup_manifest_sha256=_sha_companion(ruta),
            backup_verificado=True,
        )
    if estado is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        raise ErrorMigracionNoResumible(
            "backup inválido/tampered/ajeno: no autoriza mutación (restore-required)"
        )
    if journal.fase in (FaseMigracion.AUSENTE, FaseMigracion.DETECTADO):
        journal = _escribir_fase(raiz, campaign_id, journal, FaseMigracion.BACKUP_PENDIENTE)
    try:
        crear_backup(
            raiz,
            campaign_id,
            migracion_id=journal.migracion_id,
            clase_origen=journal.clase_origen,
        )
    except ErrorBackup as exc:
        raise ErrorMigracionNoResumible(f"no se pudo crear el backup: {exc}") from exc
    ruta = ruta_backup(raiz, campaign_id, journal.migracion_id)
    return _escribir_fase(
        raiz,
        campaign_id,
        journal,
        FaseMigracion.BACKUP_VERIFICADO,
        artefactos_update={"backup": EstadoArtefacto.PHYSICALLY_PRESENT_VALID},
        backup_dir=ruta.relative_to(raiz).as_posix(),
        backup_manifest_sha256=_sha_companion(ruta),
        backup_verificado=True,
    )


def _asegurar_meta(raiz: Path, campaign_id: str, journal: JournalMigracion) -> JournalMigracion:
    """Step ADOPCIÓN: postcondition física `meta.json` exacta; si ya está, no reescribe."""
    estado = _estado_meta_fisico(raiz, campaign_id)
    if estado is EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        return _escribir_fase(
            raiz,
            campaign_id,
            journal,
            FaseMigracion.ADOPTADO,
            artefactos_update={"meta": EstadoArtefacto.PHYSICALLY_PRESENT_VALID},
        )
    if estado is EstadoArtefacto.PHYSICALLY_PRESENT_INVALID:
        raise ErrorMigracionNoResumible(
            "meta.json presente pero inválido/conflictivo: no se reescribe (fail-closed)"
        )
    estado_backup, _ = _estado_backup_fisico(raiz, campaign_id, journal)
    if estado_backup is not EstadoArtefacto.PHYSICALLY_PRESENT_VALID:
        raise ErrorMigracionNoResumible("no hay backup VERIFIED: no se autoriza la adopción")
    journal = _escribir_fase(
        raiz,
        campaign_id,
        journal,
        FaseMigracion.ADOPTANDO,
        artefactos_update={"meta": EstadoArtefacto.INTENDED},
    )
    try:
        diagnostico = diagnosticar_storage(raiz, campaign_id)
        manifest = leer_manifest_backup(_ruta_backup_de_journal(raiz, campaign_id, journal))
        adoptar_campaña_legacy(
            raiz_storage=raiz,
            campaign_id=campaign_id,
            diagnostico=diagnostico,
            manifest=manifest,
        )
    except (ErrorAdopcion, ErrorBackup, ErrorDeteccion, OSError) as exc:
        raise ErrorMigracionNoResumible(f"no se pudo completar la adopción: {exc}") from exc
    return _escribir_fase(
        raiz,
        campaign_id,
        journal,
        FaseMigracion.ADOPTADO,
        artefactos_update={"meta": EstadoArtefacto.PHYSICALLY_PRESENT_VALID},
    )


def _transformar_m_legacy(
    raiz: Path,
    campaign_id: str,
    diagnostico: DiagnosticoStorage,
    journal: JournalMigracion,
) -> EstadoArtefacto:
    """Conduce un `M` legacy PRESENTE al primitive W3 (owner único; sin segundo backup).

    Reutiliza `transformar_estado_legacy` tal cual: él decide la forma transformable (v1 o
    v2 con fronteras `null`), el corrupto, la idempotencia (`YA_ACTUAL`) y la publicación
    durable. `migracion.py` no duplica la lógica 15/15 ni la semántica de las fronteras
    (W3-I1=A).
    """
    from dm_agent.estado.migracion_transforms import (
        ErrorTransformacion,
        OutcomeTransformacion,
        transformar_estado_legacy,
    )

    try:
        manifest = leer_manifest_backup(_ruta_backup_de_journal(raiz, campaign_id, journal))
        resultado = transformar_estado_legacy(raiz, campaign_id, diagnostico, manifest=manifest)
    except (ErrorTransformacion, ErrorBackup) as exc:
        raise ErrorMigracionNoResumible(f"transform M no completable: {exc}") from exc
    if resultado.outcome in (
        OutcomeTransformacion.PUBLICADO,
        OutcomeTransformacion.YA_ACTUAL,
    ):
        return EstadoArtefacto.PHYSICALLY_PRESENT_VALID
    # M condicional no publicable (L3/all-or-nothing): la migración de adopción completa igual.
    return EstadoArtefacto.PHYSICALLY_ABSENT


def _resolver_m(raiz: Path, campaign_id: str, journal: JournalMigracion) -> EstadoArtefacto:
    """Step M: un `M` **presente** no es lo mismo que un `M` **current**.

    - `M` corrupto/symlink (`PHYSICALLY_PRESENT_INVALID`) o detección ambigua ⇒ fail-closed,
      sin transform.
    - Clase legacy (`L4`/`L5`: `M` v1 o v2 con fronteras `null`) ⇒ el artefacto se conduce al
      owner W3, esté físicamente presente o ausente (esta última, contradictoria).
    - Clase current (`L1`/`L2`) o sin `M` (`L3`) ⇒ no-op: se preserva el estado físico tal cual
      (current no se reescribe; L3 no fabrica `M`).
    """
    estado = _estado_m_fisico(raiz, campaign_id)
    if estado in (
        EstadoArtefacto.PHYSICALLY_PRESENT_INVALID,
        EstadoArtefacto.AMBIGUOUS,
    ):
        return estado
    try:
        diagnostico = diagnosticar_storage(raiz, campaign_id)
    except ErrorDeteccion:
        return EstadoArtefacto.AMBIGUOUS
    if diagnostico.clase not in (ClaseStorage.L4_M_V1, ClaseStorage.L5_M_V2_LEGACY):
        return estado
    # M legacy transformable (W3 owner): un `M` presente que no es current NO es un no-op.
    return _transformar_m_legacy(raiz, campaign_id, diagnostico, journal)


def _asegurar_reconciliacion(
    raiz: Path, campaign_id: str, journal: JournalMigracion
) -> JournalMigracion:
    """Step RECONCILIANDO/APLICADO: M condicional (W3); la adopción no se rehace."""
    if journal.fase is FaseMigracion.ADOPTADO:
        journal = _escribir_fase(
            raiz,
            campaign_id,
            journal,
            FaseMigracion.RECONCILIANDO,
            artefactos_update={"m": EstadoArtefacto.INTENDED},
        )
    if journal.fase is FaseMigracion.RECONCILIANDO:
        estado_m = _resolver_m(raiz, campaign_id, journal)
        if estado_m is EstadoArtefacto.AMBIGUOUS:
            raise ErrorMigracionNoResumible(
                "M no adjudicable físicamente: fail-closed (no se fabrica M)"
            )
        journal = _escribir_fase(
            raiz,
            campaign_id,
            journal,
            FaseMigracion.APLICADO,
            artefactos_update={"m": estado_m},
        )
    return journal


def _avanzar_hasta_done(
    raiz: Path, campaign_id: str, journal: JournalMigracion
) -> JournalMigracion:
    """Reanuda la migración step a step con postcondition física (no blind replay)."""
    if journal.fase in (
        FaseMigracion.AUSENTE,
        FaseMigracion.DETECTADO,
        FaseMigracion.BACKUP_PENDIENTE,
    ):
        journal = _asegurar_backup(raiz, campaign_id, journal)
    if journal.fase in (FaseMigracion.BACKUP_VERIFICADO, FaseMigracion.ADOPTANDO):
        journal = _asegurar_meta(raiz, campaign_id, journal)
    if journal.fase in (FaseMigracion.ADOPTADO, FaseMigracion.RECONCILIANDO):
        journal = _asegurar_reconciliacion(raiz, campaign_id, journal)
    if journal.fase is FaseMigracion.APLICADO:
        journal = _escribir_fase(
            raiz, campaign_id, journal, FaseMigracion.PUBLICADO, publicado=True
        )
    if journal.fase is FaseMigracion.PUBLICADO:
        journal = _escribir_fase(raiz, campaign_id, journal, FaseMigracion.DONE)
    return journal


def reanudar_migracion(
    raiz_storage: Path | str,
    campaign_id: str,
    *,
    seleccionar: bool = False,
    permitir_selector_s0: bool = True,
) -> ResultadoMigracion:
    """Reanuda una migración interrumpida por identidad explícita (W5).

    Read-only primero (adjudicación física); sólo reanuda si el estado es `RESUMABLE`/
    `ROLL_FORWARD`. `ALREADY_COMPLETE` ⇒ no-op. Cualquier otro outcome ⇒ fail-closed.
    """
    raiz = Path(raiz_storage)
    journal = leer_journal(raiz, campaign_id)
    adjudicacion = adjudicar_migracion(raiz, campaign_id, journal=journal)
    if adjudicacion.outcome is OutcomeMigracion.RECOVERY_REQUIRED:
        raise ErrorPendienteU(adjudicacion.motivo)
    if adjudicacion.outcome in (
        OutcomeMigracion.UNDECIDABLE,
        OutcomeMigracion.RESTORE_REQUIRED,
        OutcomeMigracion.MIGRATION_REQUIRED,
        OutcomeMigracion.NOT_INTERRUPTED,
    ):
        detalle = adjudicacion.motivo
        if adjudicacion.accionable:
            detalle = f"{detalle}; {adjudicacion.accionable}"
        raise ErrorMigracionNoResumible(detalle)
    if adjudicacion.outcome is OutcomeMigracion.ALREADY_COMPLETE:
        selector_publicado = _publicar_selector(
            raiz,
            campaign_id,
            seleccionar=seleccionar,
            permitir_s0=permitir_selector_s0,
        )
        return ResultadoMigracion(
            campana_id=campaign_id,
            clase=str(journal.clase_origen) if journal else "desconocida",
            dry_run=False,
            meta_publicado=False,
            selector_publicado=selector_publicado,
            ya_registrada=True,
            backup_dir=journal.backup_dir if journal else None,
            motivos=("migración ya completa: no-op idempotente",),
        )

    assert journal is not None  # RESUMABLE/ROLL_FORWARD exigen journal
    fase_inicial = journal.fase
    journal = _avanzar_hasta_done(raiz, campaign_id, journal)
    selector_publicado = _publicar_selector(
        raiz,
        campaign_id,
        seleccionar=seleccionar,
        permitir_s0=permitir_selector_s0,
    )
    adopto = fase_inicial in (
        FaseMigracion.AUSENTE,
        FaseMigracion.DETECTADO,
        FaseMigracion.BACKUP_PENDIENTE,
        FaseMigracion.BACKUP_VERIFICADO,
        FaseMigracion.ADOPTANDO,
    )
    return ResultadoMigracion(
        campana_id=campaign_id,
        clase=str(journal.clase_origen),
        dry_run=False,
        meta_publicado=adopto,
        selector_publicado=selector_publicado,
        ya_registrada=False,
        backup_dir=journal.backup_dir,
        motivos=(f"migración reanudada desde {fase_inicial.value}",),
    )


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

    # W5: journal existente no-terminal ⇒ reanudación por adjudicación física (§5.5/§5.6).
    journal_existente = leer_journal(raiz, campaign_id)
    if journal_existente is not None and journal_existente.fase is not FaseMigracion.DONE:
        return reanudar_migracion(
            raiz,
            campaign_id,
            seleccionar=seleccionar,
            permitir_selector_s0=permitir_selector_s0,
        )

    # Idempotencia física **antes** del gate de clase: un retry de una adopción ya completada
    # es no-op aunque W1 reporte el post-adopción como unknown/mixed. Si `meta.json` existe y
    # difiere ⇒ fail-closed (no se reescribe).
    ya = resultado_si_ya_registrada(raiz, campaign_id)
    if ya is not None:
        # R1-06 W7-F1: `meta.json` ya adoptado NO implica que un `M` legacy presente sea
        # current. Si la clase es `L4`/`L5` y hay preimage de backup (aquí el journal es
        # `DONE`: el no-`DONE` ya se resolvió arriba), se conduce al owner W3. Sin journal no
        # hay preimage verificable ⇒ no se transforma (no se fabrica).
        if (
            diagnostico.clase in (ClaseStorage.L4_M_V1, ClaseStorage.L5_M_V2_LEGACY)
            and journal_existente is not None
        ):
            _transformar_m_legacy(raiz, campaign_id, diagnostico, journal_existente)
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

    if diagnostico.clase not in (
        ClaseStorage.L3_LEGACY_SIN_META,
        ClaseStorage.L4_M_V1,
        ClaseStorage.L5_M_V2_LEGACY,
    ):
        raise ErrorNoAdoptable(
            f"la campaña {campaign_id!r} no es adoptable por W2: clase={diagnostico.clase}, "
            f"mixed={diagnostico.mixed_schema}, unknown={diagnostico.unknown}, "
            f"corrupto={diagnostico.corrupto} ({'; '.join(diagnostico.motivos)})"
        )

    # W5: journal fresco. `DETECTADO` → `BACKUP_PENDIENTE` → `BACKUP_VERIFICADO` (§5.2).
    migracion_id = uuid.uuid4().hex
    journal = _journal_nuevo(campaign_id, migracion_id, diagnostico)
    escribir_journal(raiz, campaign_id, journal)
    journal = _escribir_fase(raiz, campaign_id, journal, FaseMigracion.BACKUP_PENDIENTE)

    manifest = crear_backup(
        raiz,
        campaign_id,
        migracion_id=migracion_id,
        clase_origen=str(diagnostico.clase),
    )
    ruta_bkp = ruta_backup(raiz, campaign_id, migracion_id)
    backup_dir = str(ruta_bkp)
    journal = _escribir_fase(
        raiz,
        campaign_id,
        journal,
        FaseMigracion.BACKUP_VERIFICADO,
        artefactos_update={"backup": EstadoArtefacto.PHYSICALLY_PRESENT_VALID},
        backup_dir=ruta_bkp.relative_to(raiz).as_posix(),
        backup_manifest_sha256=_sha_companion(ruta_bkp),
        backup_verificado=True,
    )

    # TOCTOU/S1: las precondiciones se re-validan justo antes de mutar.
    revalidado = diagnosticar_storage(raiz, campaign_id)
    if revalidado.tiene_u or revalidado.clase not in (
        ClaseStorage.L3_LEGACY_SIN_META,
        ClaseStorage.L4_M_V1,
        ClaseStorage.L5_M_V2_LEGACY,
    ):
        raise ErrorNoAdoptable(
            f"la campaña {campaign_id!r} cambió durante la migración: clase={revalidado.clase}, "
            f"tiene_u={revalidado.tiene_u}; no se muta"
        )

    journal = _escribir_fase(
        raiz,
        campaign_id,
        journal,
        FaseMigracion.ADOPTANDO,
        artefactos_update={"meta": EstadoArtefacto.INTENDED},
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

    journal = _escribir_fase(
        raiz,
        campaign_id,
        journal,
        FaseMigracion.ADOPTADO,
        artefactos_update={"meta": EstadoArtefacto.PHYSICALLY_PRESENT_VALID},
    )
    # M condicional ("si procede"): para L3 no hay M publicable; W3 se reutiliza si lo hubiera.
    journal = _asegurar_reconciliacion(raiz, campaign_id, journal)
    journal = _escribir_fase(raiz, campaign_id, journal, FaseMigracion.PUBLICADO, publicado=True)
    journal = _escribir_fase(raiz, campaign_id, journal, FaseMigracion.DONE)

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
    "AdjudicacionMigracion",
    "ErrorJournalAjeno",
    "ErrorJournalCorrupto",
    "ErrorJournalMigracion",
    "ErrorJournalVersionDesconocida",
    "ErrorMigracion",
    "ErrorMigracionNoResumible",
    "ErrorNoAdoptable",
    "ErrorPendienteU",
    "ErrorSelectorContradictorio",
    "FaseMigracion",
    "JournalMigracion",
    "OutcomeMigracion",
    "ResultadoMigracion",
    "adjudicar_migracion",
    "clasificar_selector",
    "enumerar_legacy",
    "escribir_journal",
    "fases_adjudicadas",
    "leer_journal",
    "migrar_campaña_legacy",
    "reanudar_migracion",
    "ruta_journal",
    "ruta_migracion",
]
