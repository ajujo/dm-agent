"""Backup verificado y restaurable de una campaña legacy (R1-06 W0).

Primitiva productiva `backup → verificar → restaurar a temp`, con contrato
**congelado** por el PLAN R1-06 §6:

- manifest **no autoreferente** (`manifest.json` + `manifest.sha256` companion);
- estados CREATED / COMPLETE / VERIFIED / RESTORABLE;
- per-campaign, aislamiento estricto;
- path safety (todo `relative_path` confinado al root permitido);
- fallo cerrado (IO / ENOSPC / hash / manifest / restore);
- detección de TOCTOU (el source cambia entre inventario y verificación ⇒ NOT VERIFIED);
- el source **nunca** se modifica.

Este módulo **no** migra ni registra campañas: sólo copia y verifica bytes. Las
waves W2+ son quienes mutan storage legacy, y sólo con un backup VERIFIED.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import os
import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from dm_agent.esquemas.backup import (
    VERSION_MANIFEST_BACKUP,
    FicheroBackup,
    ManifestBackup,
    texto_manifest_persistido,
)
from dm_agent.estado.io import fsync_dir

#: Subárbol de backups dentro de `storage/`.
SUBDIR_BACKUPS = "_backups"
#: Subárbol de copias dentro de cada backup.
SUBDIR_FILES = "files"
#: Subárbol de campañas dentro de `storage/`.
SUBDIR_CAMPANAS = "campañas"
NOMBRE_MANIFEST = "manifest.json"
NOMBRE_MANIFEST_SHA256 = "manifest.sha256"
_TAM_BLOQUE = 1024 * 1024


class EstadoBackup(StrEnum):
    """Estado verificable de un backup (contrato congelado)."""

    CREATED = "CREATED"
    COMPLETE = "COMPLETE"
    VERIFIED = "VERIFIED"
    RESTORABLE = "RESTORABLE"


class TipoFalloBackup(StrEnum):
    """Taxonomía mínima de fallos de backup (PLAN §6)."""

    IO = "BACKUP_IO_ERROR"
    ENOSPC = "BACKUP_ENOSPC"
    HASH = "BACKUP_HASH_MISMATCH"
    MANIFEST = "BACKUP_MANIFEST_INVALID"
    RESTORE = "BACKUP_RESTORE_VERIFY_FAILED"


class ErrorBackup(Exception):
    """Fallo de backup. `tipo` distingue lo que cambia recovery/UX."""

    tipo: TipoFalloBackup = TipoFalloBackup.IO


class ErrorBackupIO(ErrorBackup):
    tipo = TipoFalloBackup.IO


class ErrorBackupENOSPC(ErrorBackup):
    tipo = TipoFalloBackup.ENOSPC


class ErrorBackupHashMismatch(ErrorBackup):
    tipo = TipoFalloBackup.HASH


class ErrorBackupManifestInvalido(ErrorBackup):
    tipo = TipoFalloBackup.MANIFEST


class ErrorBackupRestoreVerify(ErrorBackup):
    tipo = TipoFalloBackup.RESTORE


# -- utilidades internas ---------------------------------------------------- #


def _ahora() -> str:
    return datetime.now(UTC).isoformat()


def _sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _sha256_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(_TAM_BLOQUE), b""):
            h.update(bloque)
    return h.hexdigest()


def _es_enospc(exc: BaseException) -> bool:
    return isinstance(exc, OSError) and exc.errno == errno.ENOSPC


def _map_io(exc: OSError, contexto: str) -> ErrorBackup:
    if _es_enospc(exc):
        return ErrorBackupENOSPC(f"{contexto}: {exc}")
    return ErrorBackupIO(f"{contexto}: {exc}")


def _validar_nombre_simple(valor: str, campo: str) -> str:
    if (
        not isinstance(valor, str)
        or not valor.strip()
        or valor in {".", ".."}
        or "/" in valor
        or "\\" in valor
    ):
        raise ErrorBackupIO(
            f"`{campo}` debe ser un nombre simple de componente de ruta y viene {valor!r}"
        )
    return valor


def _ruta_confinada(base: Path, rel: str) -> Path:
    """Devuelve `base/rel` sólo si queda confinada bajo `base` (path safety)."""
    base = Path(base)
    candidato = base / rel
    try:
        base_r = base.resolve()
        cand_r = candidato.resolve()
    except OSError as exc:
        raise _map_io(exc, f"no se pudo resolver {candidato}") from exc
    if cand_r != base_r and base_r not in cand_r.parents:
        raise ErrorBackupIO(f"ruta fuera del root permitido: {rel!r}")
    return candidato


def _publicar_bytes(ruta: Path, datos: bytes) -> None:
    """Publica `datos` de forma atómica y durable (`tmp + fsync + replace + fsync_dir`)."""
    ruta = Path(ruta)
    padre = ruta.parent
    padre.mkdir(parents=True, exist_ok=True)
    tmp = padre / f".{ruta.name}.{uuid.uuid4().hex}.tmp"
    try:
        with tmp.open("wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)
        fsync_dir(padre)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def _copiar_fichero(origen: Path, destino: Path) -> None:
    """Copia bytes exactos de `origen` a `destino` con `flush` + `fsync`."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with origen.open("rb") as fi, destino.open("wb") as fo:
        while True:
            bloque = fi.read(_TAM_BLOQUE)
            if not bloque:
                break
            fo.write(bloque)
        fo.flush()
        os.fsync(fo.fileno())


def _inventario_fisico(origen: Path) -> list[tuple[str, int, str]]:
    """Inventario `(relative_path, size, sha256)` del árbol, **sin `mtime`**.

    Rechaza symlinks (escape) y entradas no regulares. Ordenado por ruta relativa
    para que el inventario sea determinista.
    """
    origen = Path(origen)
    if origen.is_symlink() or not origen.is_dir():
        raise ErrorBackupIO(f"origen no es un directorio regular: {origen}")
    filas: list[tuple[str, int, str]] = []
    for raiz_actual, dirs, ficheros in os.walk(origen, followlinks=False):
        raiz_actual_p = Path(raiz_actual)
        for nombre_dir in list(dirs):
            ruta_dir = raiz_actual_p / nombre_dir
            if ruta_dir.is_symlink():
                raise ErrorBackupIO(f"symlink no permitido en el source: {ruta_dir}")
        for nombre in ficheros:
            ruta_f = raiz_actual_p / nombre
            if ruta_f.is_symlink():
                raise ErrorBackupIO(f"symlink no permitido en el source: {ruta_f}")
            if not ruta_f.is_file():
                raise ErrorBackupIO(f"entrada no regular en el source: {ruta_f}")
            try:
                size = ruta_f.stat().st_size
                sha = _sha256_fichero(ruta_f)
            except OSError as exc:
                raise _map_io(exc, f"no se pudo leer {ruta_f}") from exc
            filas.append((ruta_f.relative_to(origen).as_posix(), size, sha))
    filas.sort(key=lambda fila: fila[0])
    return filas


def _publicar_manifest(ruta_dir: Path, manifest: ManifestBackup) -> None:
    datos = texto_manifest_persistido(manifest).encode("utf-8")
    _publicar_bytes(ruta_dir / NOMBRE_MANIFEST, datos)
    companion = (_sha256_bytes(datos) + "\n").encode("ascii")
    _publicar_bytes(ruta_dir / NOMBRE_MANIFEST_SHA256, companion)


def _leer_manifest_sin_companion(ruta_dir: Path) -> ManifestBackup:
    ruta_manifest = ruta_dir / NOMBRE_MANIFEST
    if not ruta_manifest.is_file():
        raise ErrorBackupManifestInvalido(f"no existe {ruta_manifest}")
    try:
        datos = ruta_manifest.read_bytes()
    except OSError as exc:
        raise _map_io(exc, f"no se pudo leer {ruta_manifest}") from exc
    try:
        return ManifestBackup.model_validate_json(datos.decode("utf-8"))
    except Exception as exc:  # pydantic ValidationError + Unicode/JSON
        raise ErrorBackupManifestInvalido(f"manifest inválido en {ruta_manifest}: {exc}") from exc


def _leer_manifest(ruta_dir: Path) -> ManifestBackup:
    """Lee el manifest y valida su companion `manifest.sha256` (no autoreferencia)."""
    ruta_manifest = ruta_dir / NOMBRE_MANIFEST
    manifest = _leer_manifest_sin_companion(ruta_dir)
    try:
        datos = ruta_manifest.read_bytes()
    except OSError as exc:
        raise _map_io(exc, f"no se pudo leer {ruta_manifest}") from exc
    ruta_companion = ruta_dir / NOMBRE_MANIFEST_SHA256
    if not ruta_companion.is_file():
        raise ErrorBackupManifestInvalido(f"falta {ruta_companion}")
    try:
        esperado = ruta_companion.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise ErrorBackupManifestInvalido(f"companion ilegible {ruta_companion}: {exc}") from exc
    if _sha256_bytes(datos) != esperado:
        raise ErrorBackupManifestInvalido(
            f"`manifest.sha256` no casa con los bytes de {ruta_manifest}"
        )
    return manifest


def _verificar_ficheros(ruta_dir: Path, manifest: ManifestBackup) -> None:
    base = ruta_dir / SUBDIR_FILES
    for fichero in manifest.files:
        destino = _ruta_confinada(base, fichero.relative_path)
        if not destino.is_file():
            raise ErrorBackupHashMismatch(
                f"falta {fichero.relative_path!r} en el backup {ruta_dir}"
            )
        try:
            size = destino.stat().st_size
            sha = _sha256_fichero(destino)
        except OSError as exc:
            raise _map_io(exc, f"no se pudo verificar {destino}") from exc
        if size != fichero.size or sha != fichero.sha256:
            raise ErrorBackupHashMismatch(
                f"contenido alterado en {fichero.relative_path!r}: "
                f"size={size} sha256={sha} != {fichero.size}/{fichero.sha256}"
            )


def _descartar_backup_parcial(ruta_dir: Path) -> None:
    """Descarta el directorio de backup incompleto (CW2); no oculta el fallo original."""
    if Path(ruta_dir).is_dir():
        shutil.rmtree(ruta_dir, ignore_errors=True)


# -- API productiva --------------------------------------------------------- #


def ruta_backup(raiz_storage: Path | str, campaign_id: str, migracion_id: str) -> Path:
    """`storage/_backups/<campaign_id>/<migracion_id>/` (con ids validados)."""
    _validar_nombre_simple(campaign_id, "campaign_id")
    _validar_nombre_simple(migracion_id, "migracion_id")
    return Path(raiz_storage) / SUBDIR_BACKUPS / campaign_id / migracion_id


def crear_backup(
    raiz_storage: Path | str,
    campaign_id: str,
    *,
    migracion_id: str,
    clase_origen: str = "desconocida",
    origen: Path | str | None = None,
) -> ManifestBackup:
    """Copia verificada de una campaña, per-campaign.

    Inventory (sin `mtime`) → copia byte a byte → `manifest.json` COMPLETE →
    `manifest.sha256` → verificación de hashes → `verificado=true`. Detecta
    TOCTOU re-inventariando el source antes de publicar el manifest.

    Un backup existente con manifest **no** se sobreescribe: se falla cerrado.
    """
    raiz_storage = Path(raiz_storage)
    _validar_nombre_simple(campaign_id, "campaign_id")
    if origen is None:
        origen = raiz_storage / SUBDIR_CAMPANAS / campaign_id
    origen = Path(origen)
    try:
        origen_rel = origen.resolve().relative_to(raiz_storage.resolve()).as_posix()
    except (OSError, ValueError) as exc:
        raise ErrorBackupIO(f"origen fuera del storage permitido: {origen}") from exc

    inventario_inicial = _inventario_fisico(origen)
    destino = ruta_backup(raiz_storage, campaign_id, migracion_id)
    if (destino / NOMBRE_MANIFEST).exists():
        raise ErrorBackupIO(f"el backup ya existe con manifest: {destino}")
    if destino.exists():
        # Residuo parcial de un intento previo (CW2): se descarta y se rehace.
        _descartar_backup_parcial(destino)

    creado = False
    try:
        destino.mkdir(parents=True, exist_ok=False)
        creado = True
        files_dir = destino / SUBDIR_FILES
        files_dir.mkdir(parents=True, exist_ok=False)
        for rel, size, sha in inventario_inicial:
            copia = _ruta_confinada(files_dir, rel)
            _copiar_fichero(origen / rel, copia)
            if copia.stat().st_size != size or _sha256_fichero(copia) != sha:
                raise ErrorBackupHashMismatch(f"copia alterada para {rel!r}")

        # TOCTOU/S1: si el source cambió entre el inventario y ahora, no es VERIFIED.
        if _inventario_fisico(origen) != inventario_inicial:
            raise ErrorBackupHashMismatch(
                f"el source de {campaign_id!r} cambió durante el backup (TOCTOU/S1)"
            )

        manifest = ManifestBackup(
            version_manifest=VERSION_MANIFEST_BACKUP,
            campaign_id=campaign_id,
            migracion_id=migracion_id,
            clase_origen=clase_origen,
            source_root_relative=origen_rel,
            files=[
                FicheroBackup(relative_path=rel, size=size, sha256=sha)
                for rel, size, sha in inventario_inicial
            ],
            completo=True,
            verificado=False,
            creado_en=_ahora(),
        )
        _publicar_manifest(destino, manifest)
        return verificar_backup(destino)
    except ErrorBackup:
        if creado:
            _descartar_backup_parcial(destino)
        raise
    except OSError as exc:
        if creado:
            _descartar_backup_parcial(destino)
        raise _map_io(exc, f"fallo creando backup de {campaign_id!r}") from exc


def leer_manifest_backup(ruta_dir: Path | str) -> ManifestBackup:
    """Lee y verifica el manifest + companion + hashes, **sin** escribir."""
    ruta_dir = Path(ruta_dir)
    manifest = _leer_manifest(ruta_dir)
    _verificar_ficheros(ruta_dir, manifest)
    return manifest


def verificar_backup(ruta_dir: Path | str) -> ManifestBackup:
    """Re-verifica hashes y companion; marca `verificado=true` de forma durable.

    Idempotente: si ya está verificado no reescribe. Un mismatch ⇒ fail-closed sin
    marcar VERIFIED.
    """
    ruta_dir = Path(ruta_dir)
    manifest = _leer_manifest(ruta_dir)
    _verificar_ficheros(ruta_dir, manifest)
    if not manifest.completo:
        raise ErrorBackupManifestInvalido(f"el manifest de {ruta_dir} no está marcado COMPLETE")
    if manifest.verificado:
        return manifest
    verificado = manifest.model_copy(update={"verificado": True})
    try:
        _publicar_manifest(ruta_dir, verificado)
    except ErrorBackup:
        raise
    except OSError as exc:
        raise _map_io(exc, f"no se pudo publicar VERIFIED en {ruta_dir}") from exc
    return verificado


def clasificar_backup(ruta_dir: Path | str) -> EstadoBackup:
    """Estado alcanzado (CREATED / COMPLETE / VERIFIED / RESTORABLE), read-only."""
    ruta_dir = Path(ruta_dir)
    if not ruta_dir.is_dir():
        raise ErrorBackupManifestInvalido(f"no existe el backup {ruta_dir}")
    if not (ruta_dir / NOMBRE_MANIFEST).is_file():
        if (ruta_dir / SUBDIR_FILES).is_dir():
            return EstadoBackup.CREATED
        raise ErrorBackupManifestInvalido(f"backup sin manifest ni copias: {ruta_dir}")
    manifest = _leer_manifest_sin_companion(ruta_dir)
    if not manifest.completo:
        return EstadoBackup.CREATED
    try:
        _verificar_ficheros(ruta_dir, manifest)
    except ErrorBackupHashMismatch:
        return EstadoBackup.COMPLETE
    # Verificado: exige también companion válido.
    try:
        _leer_manifest(ruta_dir)
    except ErrorBackup:
        return EstadoBackup.COMPLETE
    try:
        probar_restauracion(ruta_dir)
    except ErrorBackup:
        return EstadoBackup.VERIFIED
    return EstadoBackup.RESTORABLE


def probar_restauracion(ruta_dir: Path | str) -> None:
    """Prueba RESTORABLE: restaura a un root temporal y re-verifica. Sin residuo."""
    with tempfile.TemporaryDirectory() as tmp:
        restaurar_backup(ruta_dir, Path(tmp) / "restore")


def restaurar_backup(
    ruta_dir: Path | str,
    destino: Path | str,
    *,
    sobreescribir: bool = False,
) -> ManifestBackup:
    """Restaura el backup en `destino` (root explícito) y verifica el árbol.

    No hace overwrite silencioso: un `destino` no vacío ⇒ fail-closed salvo
    `sobreescribir=True` (operación administrativa explícita). Nunca se usa desde
    startup automáticamente.
    """
    ruta_dir = Path(ruta_dir)
    destino = Path(destino)
    manifest = leer_manifest_backup(ruta_dir)
    if destino.exists():
        if not destino.is_dir():
            raise ErrorBackupIO(f"el destino de restore no es un directorio: {destino}")
        if any(destino.iterdir()) and not sobreescribir:
            raise ErrorBackupIO(
                f"el destino de restore no está vacío: {destino} (fail-closed; usa un root "
                "nuevo o pásalo explícitamente como operación administrativa)"
            )
    try:
        destino.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise _map_io(exc, f"no se pudo crear el destino de restore {destino}") from exc

    base = ruta_dir / SUBDIR_FILES
    for fichero in manifest.files:
        entrada = _ruta_confinada(base, fichero.relative_path)
        salida = _ruta_confinada(destino, fichero.relative_path)
        try:
            _copiar_fichero(entrada, salida)
        except OSError as exc:
            raise _map_io(exc, f"fallo restaurando {fichero.relative_path!r}") from exc

    restaurado = _inventario_fisico(destino)
    esperado = sorted((f.relative_path, f.size, f.sha256) for f in manifest.files)
    if restaurado != esperado:
        raise ErrorBackupRestoreVerify(
            f"el árbol restaurado en {destino} no verifica contra el manifest"
        )
    return manifest


__all__ = [
    "EstadoBackup",
    "TipoFalloBackup",
    "ErrorBackup",
    "ErrorBackupIO",
    "ErrorBackupENOSPC",
    "ErrorBackupHashMismatch",
    "ErrorBackupManifestInvalido",
    "ErrorBackupRestoreVerify",
    "crear_backup",
    "verificar_backup",
    "leer_manifest_backup",
    "clasificar_backup",
    "probar_restauracion",
    "restaurar_backup",
    "ruta_backup",
    "SUBDIR_BACKUPS",
    "SUBDIR_FILES",
    "NOMBRE_MANIFEST",
    "NOMBRE_MANIFEST_SHA256",
]
