"""Adopción administrativa de una campaña legacy (R1-06 W2.a).

**Registro administrativo legacy ≠ creación histórica de campaña.** Esta capability
registra una campaña existente (`meta.json` v1) **sin** apendar ningún evento y sin
fingir que nació ahora. No es un writer: delega la escritura en el **único** writer
físico de `meta.json`, `GestorEstado.escribir_meta_por_texto` (PLAN §5.4).

Contrato congelado (PLAN §5.4/§5.4.1, ADJUDICACION D3/D5/D6):

- input: `DiagnosticoStorage` adoptable (L3) + `ManifestBackup` VERIFIED + id explícito;
- exige backup VERIFIED y **de la misma campaña** antes de mutar;
- deriva sólo campos demostrables (`id`, `nombre` administrativo, `creado_en` lower bound,
  `version_schema`); si `creado_en` no es derivable ⇒ fail-closed;
- idempotente: `meta.json` ausente ⇒ escribe; bytes idénticos al esperado ⇒ no-op; bytes
  distintos ⇒ fail-closed sin reescribir;
- `eventos.jsonl` permanece byte-idéntico (si no existía, sigue ausente).

No transforma `M`, no reconcilia historia, no toca `U`, no crea journal. Eso es W3-W5.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from dm_agent.esquemas.backup import ManifestBackup
from dm_agent.esquemas.campana import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.estado.backup import ErrorBackup, ruta_backup, verificar_backup
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.migracion_deteccion import ClaseStorage, DiagnosticoStorage

SUBDIR_CAMPANAS = "campañas"
_NARRATIVA = ("narrativa", "entradas.jsonl")
_EVENTOS = "eventos.jsonl"


class ErrorAdopcion(Exception):
    """Fallo de adopción administrativa (no resultado de clasificación)."""


class ErrorAdopcionNoAplicable(ErrorAdopcion):
    """La campaña no está en un estado adoptable por W2 (sólo L3)."""


class ErrorBackupNoVerificado(ErrorAdopcion):
    """El backup no alcanza VERIFIED o no pertenece a la campaña objetivo."""


class ErrorCreadoEnNoDerivable(ErrorAdopcion):
    """No hay ningún `timestamp` físico atribuible: `creado_en` no se puede inventar."""


class ErrorMetaConflicto(ErrorAdopcion):
    """`meta.json` ya existe y difiere del objetivo esperado (fail-closed)."""


@dataclass(frozen=True)
class ResultadoAdopcion:
    """Resultado físico de la adopción (`ya_registrada` = no-op idempotente)."""

    campana_id: str
    meta_path: Path
    ya_registrada: bool
    texto_meta: str


# -- derivación de campos (§5.4.1) ------------------------------------------ #


def _timestamps_atribuibles(dir_campana: Path, campaign_id: str) -> list[str]:
    """`timestamp` de registros físicos **atribuibles** a `campaign_id`, en bruto.

    Narrativa: `campaña_id == campaign_id`. Eventos: `datos.campaña_id == campaign_id`.
    Un registro que no declare la campaña **no** es atribuible: no se infiere por path,
    orden ni `mtime`.
    """
    hallados: list[str] = []

    narrativa = dir_campana.joinpath(*_NARRATIVA)
    if narrativa.is_file() and not narrativa.is_symlink():
        for crudo in _lineas_json(narrativa):
            if crudo.get("campaña_id") == campaign_id:
                marca = crudo.get("timestamp")
                if isinstance(marca, str):
                    hallados.append(marca)

    eventos = dir_campana / _EVENTOS
    if eventos.is_file() and not eventos.is_symlink():
        for crudo in _lineas_json(eventos):
            datos = crudo.get("datos")
            if isinstance(datos, dict) and datos.get("campaña_id") == campaign_id:
                marca = crudo.get("timestamp")
                if isinstance(marca, str):
                    hallados.append(marca)

    return hallados


def _lineas_json(ruta: Path) -> list[dict]:
    registros: list[dict] = []
    try:
        contenido = ruta.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return registros
    for linea in contenido.splitlines():
        texto = linea.strip()
        if not texto:
            continue
        try:
            crudo = json.loads(texto)
        except json.JSONDecodeError:
            continue
        if isinstance(crudo, dict):
            registros.append(crudo)
    return registros


def derivar_creado_en(dir_campana: Path, campaign_id: str) -> str:
    """Cota inferior de antigüedad = `min(timestamp)` atribuible, o fail-closed.

    La semántica es **lower bound**, no el instante exacto de creación (PLAN OBS LOW 4).
    Nunca usa `now()`, `mtime` ni `ctime`.
    """
    marcas = _timestamps_atribuibles(dir_campana, campaign_id)
    interpretables: list[tuple[datetime, str]] = []
    for marca in marcas:
        try:
            momento = datetime.fromisoformat(marca)
        except ValueError:
            continue
        if momento.tzinfo is None:
            continue
        interpretables.append((momento, marca))
    if not interpretables:
        raise ErrorCreadoEnNoDerivable(
            f"la campaña {campaign_id!r} no tiene ningún timestamp físico atribuible "
            "(`narrativa/entradas.jsonl` con campaña_id, o `eventos.jsonl` con datos.campaña_id): "
            "`creado_en` es UNKNOWN ⇒ no se registra (fail-closed)"
        )
    return min(interpretables, key=lambda par: par[0])[1]


def derivar_campaña(dir_campana: Path, campaign_id: str) -> Campaña:
    """Construye el `Campaña` objetivo sólo con campos demostrables (§5.4.1)."""
    return Campaña(
        id=campaign_id,
        nombre=campaign_id,
        creado_en=derivar_creado_en(dir_campana, campaign_id),
        version_schema=VERSION_ESQUEMA_CAMPAÑA,
    )


# -- backup gate ------------------------------------------------------------ #


def _exigir_backup_verificado(
    raiz_storage: Path, campaign_id: str, manifest: ManifestBackup
) -> ManifestBackup:
    """Exige backup VERIFIED **de esta campaña**, re-verificado físicamente.

    No basta el flag: se relee el manifest + companion + hashes del directorio de
    backup. Un backup de otra campaña o un `migracion_id` ajeno es fail-closed.
    """
    if manifest.campaign_id != campaign_id:
        raise ErrorBackupNoVerificado(
            f"el backup declara la campaña {manifest.campaign_id!r} y se adopta {campaign_id!r}"
        )
    if not manifest.completo or not manifest.verificado:
        raise ErrorBackupNoVerificado(
            f"el backup de {campaign_id!r} no está COMPLETE/VERIFIED: no autoriza mutación"
        )
    try:
        releido = verificar_backup(ruta_backup(raiz_storage, campaign_id, manifest.migracion_id))
    except ErrorBackup as exc:
        raise ErrorBackupNoVerificado(
            f"el backup de {campaign_id!r} no re-verifica: {exc}"
        ) from exc
    if not releido.verificado or releido.campaign_id != campaign_id:
        raise ErrorBackupNoVerificado(
            f"el backup de {campaign_id!r} no re-verifica como VERIFIED de la misma campaña"
        )
    return releido


# -- adopción --------------------------------------------------------------- #


def resultado_si_ya_registrada(
    raiz_storage: Path | str, campaign_id: str
) -> ResultadoAdopcion | None:
    """Idempotencia física: ¿`meta.json` ya es exactamente el registro esperado?

    - ausente ⇒ `None` (no aplica);
    - presente e idéntico al texto derivado ⇒ `ResultadoAdopcion(ya_registrada=True)`;
    - presente y distinto ⇒ `ErrorMetaConflicto` (no se reescribe).

    No exige backup: es una **lectura** de comprobación, no una mutación. Se usa antes del
    gate de clase para que el retry de una adopción ya completada sea no-op aunque W1 (sin
    journal, W5) clasifique el estado post-adopción como `unknown`/`mixed`.
    """
    raiz = Path(raiz_storage)
    gestor = GestorEstado(raiz)
    ruta_meta = gestor.ruta_meta(campaign_id)
    if ruta_meta.is_symlink():
        raise ErrorMetaConflicto(f"{ruta_meta} es un symlink: no es un registro válido")
    if not ruta_meta.is_file():
        return None
    dir_campana = raiz / SUBDIR_CAMPANAS / campaign_id
    texto = texto_meta_persistido(derivar_campaña(dir_campana, campaign_id))
    try:
        actual = ruta_meta.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ErrorMetaConflicto(f"no se pudo leer {ruta_meta}: {exc}") from exc
    if actual != texto:
        raise ErrorMetaConflicto(
            f"{ruta_meta} ya existe y difiere del registro esperado: no se reescribe "
            "(fail-closed; reparación administrativa explícita)"
        )
    return ResultadoAdopcion(
        campana_id=campaign_id,
        meta_path=ruta_meta,
        ya_registrada=True,
        texto_meta=texto,
    )


def adoptar_campaña_legacy(
    *,
    raiz_storage: Path | str,
    campaign_id: str,
    diagnostico: DiagnosticoStorage,
    manifest: ManifestBackup,
) -> ResultadoAdopcion:
    """Registra `campaign_id` delegando en el writer único de `meta.json`.

    Orden load-bearing: precondición de clase → backup VERIFIED re-verificado → derivación
    de campos → construcción/validación del texto → no-op/conflicto → escritura por el
    writer único → verificación física del resultado.
    """
    raiz_storage = Path(raiz_storage)
    if diagnostico.clase not in (
        ClaseStorage.L3_LEGACY_SIN_META,
        ClaseStorage.L4_M_V1,
        ClaseStorage.L5_M_V2_LEGACY,
    ):
        raise ErrorAdopcionNoAplicable(
            f"la campaña {campaign_id!r} no es adoptable por W2 (clase={diagnostico.clase}); "
            "sólo L3/L4/L5 legacy"
        )
    if diagnostico.tiene_u:
        raise ErrorAdopcionNoAplicable(
            f"la campaña {campaign_id!r} tiene una U pendiente: recovery R1-05 primero (D6)"
        )
    if diagnostico.mixed_schema or diagnostico.unknown or diagnostico.corrupto:
        raise ErrorAdopcionNoAplicable(
            f"la campaña {campaign_id!r} no es adoptable (mixed/unknown/corrupt): fail-closed"
        )

    _exigir_backup_verificado(raiz_storage, campaign_id, manifest)

    dir_campana = raiz_storage / SUBDIR_CAMPANAS / campaign_id
    campaña = derivar_campaña(dir_campana, campaign_id)
    texto = texto_meta_persistido(campaña)

    gestor = GestorEstado(raiz_storage)
    ruta_meta = gestor.ruta_meta(campaign_id)
    if ruta_meta.is_symlink():
        raise ErrorMetaConflicto(
            f"{ruta_meta} es un symlink: no es un registro válido (fail-closed)"
        )
    if ruta_meta.is_file():
        try:
            actual = ruta_meta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ErrorMetaConflicto(f"no se pudo leer {ruta_meta}: {exc}") from exc
        if actual == texto:
            return ResultadoAdopcion(
                campana_id=campaign_id,
                meta_path=ruta_meta,
                ya_registrada=True,
                texto_meta=texto,
            )
        raise ErrorMetaConflicto(
            f"{ruta_meta} ya existe y difiere del registro esperado: no se reescribe "
            "(fail-closed; reparación administrativa explícita)"
        )

    gestor.escribir_meta_por_texto(campaign_id, texto)

    try:
        releido = ruta_meta.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:  # pragma: no cover - IO tras write
        raise ErrorAdopcion(f"no se pudo re-verificar {ruta_meta}: {exc}") from exc
    if releido != texto:
        raise ErrorAdopcion(f"la verificación física de {ruta_meta} no casa con el texto publicado")
    return ResultadoAdopcion(
        campana_id=campaign_id,
        meta_path=ruta_meta,
        ya_registrada=False,
        texto_meta=texto,
    )


__all__ = [
    "ErrorAdopcion",
    "ErrorAdopcionNoAplicable",
    "ErrorBackupNoVerificado",
    "ErrorCreadoEnNoDerivable",
    "ErrorMetaConflicto",
    "ResultadoAdopcion",
    "adoptar_campaña_legacy",
    "derivar_campaña",
    "derivar_creado_en",
    "resultado_si_ya_registrada",
]
