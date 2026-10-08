"""Detección y clasificación **read-only** del storage legacy (R1-06 W1).

Este módulo **observa** y **clasifica**; nunca repara, migra, publica ni escribe.
Para el mismo árbol físico, la clasificación es pura: input tree → classifier →
mismo tree (mismos paths, mismos bytes, mismos hashes).

Clases L0-L9 (LEGACY-MATRIX-R1-06 §2, congelado):

- **L0** fresh current (clase A R1-05: `es_storage_nuevo_bootstrapeable`).
- **L1** current clean (`M` v2 admitido, `U` ausente).
- **L2** current + `U` (`M` v2 + `U` válida).
- **L3** legacy sin `meta.json` (sin `M`, con historia, sin registro current).
- **L4** `M` v1.
- **L5** `M` v2 migrado con fronteras `null` (firma `001`).
- **L6** evidencia legacy: selector ausente + `campaña_activa` de `config/proyecto.json`.
  Se surfacea como `selector_estado` (S0) **y** `campaña_activa_legacy` (dato observado);
  nunca es autoridad de runtime.
- **L7** sesión histórica sin cabecera: se expone como `sesion_sin_cabecera`.
- **L8** historia corrupta (`M`/`E`/`N`/`S` inválidos, prefijo/ancla sustituido).
- **L9** migración interrumpida: **no** es clasificable de forma autoritativa en W1
  (el journal es W5); si hay evidencia parcial se marca `interrupted` y se devuelve
  `MIXED_SCHEMA`/`UNKNOWN` fail-closed.

Toda combinación que no encaje inequívocamente ⇒ `unknown`/`mixed_schema` y
`migrable=False`. Nunca se elige la clase «más cercana» y nunca se usa `mtime`,
`Sesion.ultima`, orden de directorio o nombre como autoridad.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from dm_agent.esquemas.estado import CAMPOS_FRONTERA_V2, EstadoPartida
from dm_agent.estado.backup import NOMBRE_MANIFEST, SUBDIR_BACKUPS
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    FICHERO_TURNO_PENDIENTE,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
    _hay_entrada_autoritativa,
    campaña_de_apertura,
    clase_sesion,
    es_storage_nuevo_bootstrapeable,
)
from dm_agent.estado.seleccion import (
    ErrorSeleccionInvalida,
    cargar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.nucleo import arranque
from dm_agent.nucleo.arranque import EstadoAdmision

#: La firma del migrador `001` es que **los siete** campos de frontera de `M` v2
#: (`CAMPOS_FRONTERA_V2`, autoridad del schema) queden a `null`. No se replica la lista
#: a mano: una copia parcial clasificaría como L5 un `M` con una frontera ya poblada.


class ClaseStorage(StrEnum):
    """Clase L0-L8 del estado de campaña (L6/L7 son flags ortogonales; L9 provisional)."""

    L0_FRESH = "L0"
    L1_CURRENT_CLEAN = "L1"
    L2_CURRENT_U = "L2"
    L3_LEGACY_SIN_META = "L3"
    L4_M_V1 = "L4"
    L5_M_V2_LEGACY = "L5"
    L8_HISTORIA_CORRUPTA = "L8"


class EstadoSelector(StrEnum):
    """State machine del selector global (PLAN §5.3): S0/S1/S2/S3."""

    AUSENTE = "S0_AUSENTE"
    CURRENT = "S1_CURRENT"
    CORRUPTO = "S2_CORRUPTO"
    DANGLING = "S3_DANGLING"


@dataclass(frozen=True)
class DiagnosticoStorage:
    """Resultado estructurado y read-only de la clasificación de una campaña."""

    campana_id: str
    clase: ClaseStorage | None
    tiene_m: bool
    version_m: int | None
    tiene_registro: bool
    registro_corrupto: bool
    tiene_selector: bool
    selector_estado: EstadoSelector
    tiene_u: bool
    historia: bool
    migrable: bool
    mixed_schema: bool
    interrupted: bool
    unknown: bool
    corrupto: bool
    sesion_sin_cabecera: bool
    motivos: tuple[str, ...]
    campaña_activa_legacy: str | None = None


class ErrorDeteccion(Exception):
    """Error de entrada de la detección (identidad/root), no resultado de clasificación."""


class ErrorCampanaIdInvalido(ErrorDeteccion):
    """`campana_id` no es un nombre simple de componente de ruta."""


class ErrorCampanaInexistente(ErrorDeteccion):
    """No existe el directorio de campaña bajo `storage/campañas/`."""


# -- validación de entrada (read-only) -------------------------------------- #


def _validar_campana_id(campana_id: object) -> str:
    if (
        not isinstance(campana_id, str)
        or not campana_id.strip()
        or campana_id in {".", ".."}
        or "/" in campana_id
        or "\\" in campana_id
    ):
        raise ErrorCampanaIdInvalido(
            f"`campana_id` debe ser un nombre simple de componente de ruta y viene {campana_id!r}"
        )
    return campana_id


def _raiz_campana(raiz_storage: Path | str, campana_id: str) -> Path:
    raiz = Path(raiz_storage)
    return raiz / SUBDIR_CAMPAÑAS / campana_id


def _hay_symlink_en_evidencia(dir_campana: Path) -> bool:
    """¿Algún artefacto bajo la campaña es un symlink? (path policy, read-only).

    Un symlink no es evidencia válida: puede apuntar fuera de `campañas/<id>` y
    contaminar la clasificación con artefactos de otra campaña. No se sigue nunca.
    """
    for base, dirs, ficheros in os.walk(dir_campana, followlinks=False):
        for nombre in (*dirs, *ficheros):
            if os.path.islink(os.path.join(base, nombre)):
                return True
    return False


def _es_fichero_regular(ruta: Path) -> bool:
    """Fichero real (no symlink) que puede usarse como evidencia."""
    return ruta.is_file() and not ruta.is_symlink()


# -- lectores read-only ----------------------------------------------------- #


def _leer_blog_bytes(ruta: Path) -> int:
    # Un symlink no es evidencia válida (podría apuntar fuera de la campaña): no se sigue.
    if ruta.is_symlink():
        return 0
    try:
        return ruta.stat().st_size if ruta.is_file() else 0
    except OSError:
        return 0


def _leer_registro(raiz: Path, campana_id: str) -> tuple[bool, bool]:
    """`(tiene_registro, registro_corrupto)` leyendo `meta.json` sin escribirlo."""
    ruta = _raiz_campana(raiz, campana_id) / "meta.json"
    if ruta.is_symlink():
        return False, True
    if not ruta.is_file():
        return False, False
    try:
        from dm_agent.esquemas.campana import Campaña

        crudo = json.loads(ruta.read_text(encoding="utf-8"))
        campana = Campaña.model_validate(crudo)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return False, True
    if campana.id != campana_id:
        return False, True
    return True, False


def _leer_m_cruda(dir_campana: Path) -> tuple[bool, int | None, bool, EstadoPartida | None]:
    """`(tiene_m, version_m, corrupto, modelo)` sin transformar ni escribir."""
    ruta = dir_campana / FICHERO_ESTADO
    if ruta.is_symlink():
        return True, None, True, None
    if not ruta.is_file():
        return False, None, False, None
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return True, None, True, None
    if not isinstance(crudo, dict):
        return True, None, True, None
    version = crudo.get("version_schema")
    if version == 1:
        return True, 1, False, None
    if version == 2:
        # R2 W6: un `M` v2 es legado migrable; se representa como v3 con `capitulo_id=""`
        # (UNKNOWN) para poder clasificarlo/admitirlo sin fabricar capítulo (M1.7/M1.12).
        try:
            return (
                True,
                2,
                False,
                EstadoPartida.model_validate({**crudo, "version_schema": 3, "capitulo_id": ""}),
            )
        except ValueError:
            return True, 2, True, None
    if version != 3:
        return True, version if isinstance(version, int) else None, True, None
    try:
        return True, 3, False, EstadoPartida.model_validate(crudo)
    except ValueError:
        return True, 3, True, None


def _fronteras_todas_null(m: EstadoPartida) -> bool:
    """Firma del migrador `001`: las **siete** fronteras de `M` v2 a `null`.

    Se comprueba `CAMPOS_FRONTERA_V2` (autoridad del schema), no una lista parcial:
    `eventos_byte_offset` y los `*_prefix_sha256` cuentan tanto como sus parejas.
    """
    return all(getattr(m, campo) is None for campo in CAMPOS_FRONTERA_V2)


def _estado_selector(raiz: Path) -> tuple[EstadoSelector, bool]:
    """`(estado, tiene_selector)`: S0-S3 del selector global, read-only.

    S1 exige, además de selector válido y target existente, que la campaña destino esté
    **registrada** (`meta.json` válido, PLAN §5.3). Un target legacy sin registro es S3
    (dangling), no current. No hay rescate heurístico.
    """
    if ruta_seleccion(raiz).is_symlink():
        return EstadoSelector.CORRUPTO, True
    try:
        seleccion = cargar_seleccion_de_campaña(raiz)
    except ErrorSeleccionInvalida:
        return EstadoSelector.CORRUPTO, True
    if seleccion is None:
        return EstadoSelector.AUSENTE, False
    destino = raiz / SUBDIR_CAMPAÑAS / seleccion.campaña_id
    if destino.is_symlink() or not destino.is_dir():
        return EstadoSelector.DANGLING, True
    registrado, _ = _leer_registro(raiz, seleccion.campaña_id)
    if not registrado:
        return EstadoSelector.DANGLING, True
    return EstadoSelector.CURRENT, True


def _hay_sesion_sin_cabecera(raiz: Path) -> bool:
    """L7: al menos una sesión con historia y sin cabecera de apertura (read-only)."""
    dir_sesiones = raiz / SUBDIR_SESIONES
    if not dir_sesiones.is_dir():
        return False
    for ruta in dir_sesiones.iterdir():
        if ruta.is_symlink() or not ruta.is_file() or ruta.suffix != ".jsonl":
            continue
        sid = ruta.name[: -len(".jsonl")]
        if clase_sesion(raiz, sid) == "HISTORIA" and campaña_de_apertura(raiz, sid) is None:
            return True
    return False


def _hay_historia(raiz: Path, dir_campana: Path, campana_id: str) -> bool:
    """Evidencia de juego previo, sin `mtime`: inventario, streams o sesiones."""
    if _hay_entrada_autoritativa(dir_campana):
        return True
    if _leer_blog_bytes(dir_campana / FICHERO_EVENTOS) > 0:
        return True
    if _leer_blog_bytes(dir_campana / "narrativa" / "entradas.jsonl") > 0:
        return True
    dir_sesiones = raiz / SUBDIR_SESIONES
    if dir_sesiones.is_dir():
        for ruta in dir_sesiones.iterdir():
            if ruta.is_symlink() or not ruta.is_file() or ruta.suffix != ".jsonl":
                continue
            sid = ruta.name[: -len(".jsonl")]
            clase = clase_sesion(raiz, sid)
            if clase == "INDETERMINADA":
                return True
            if clase == "HISTORIA":
                apertura = campaña_de_apertura(raiz, sid)
                if apertura is None or apertura == campana_id:
                    return True
    return False


def _hay_backup_de_campana(raiz: Path, campana_id: str) -> bool:
    """¿Existe un manifest de backup de esta campaña? (evidencia parcial L9)."""
    base = raiz / SUBDIR_BACKUPS / campana_id
    if base.is_symlink() or not base.is_dir():
        return False
    for entrada in base.iterdir():
        if entrada.is_symlink():
            continue
        manifest = entrada / NOMBRE_MANIFEST
        if entrada.is_dir() and manifest.is_file() and not manifest.is_symlink():
            return True
    return False


# -- clasificación ---------------------------------------------------------- #


def diagnosticar_storage(
    raiz_storage: Path | str,
    campana_id: str,
    *,
    campaña_activa: object = None,
) -> DiagnosticoStorage:
    """Clasifica una campaña **sin escribir**. Ver docstring del módulo.

    `campaña_activa` es la evidencia L6 opcional (valor legacy observado en
    `config/proyecto.json`). Se **surfacea** en `campaña_activa_legacy`, nunca es
    autoridad: no elige target, no cambia `clase`, no rescata el selector.
    """
    _validar_campana_id(campana_id)
    raiz = Path(raiz_storage)
    dir_campana = _raiz_campana(raiz, campana_id)
    if dir_campana.is_symlink() or not dir_campana.is_dir():
        raise ErrorCampanaInexistente(
            f"no existe el directorio de campaña: {dir_campana} (read-only, sin crear nada)"
        )

    motivos: list[str] = []
    campaña_activa_legacy = (
        campaña_activa if isinstance(campaña_activa, str) and campaña_activa.strip() else None
    )
    symlink_evidencia = _hay_symlink_en_evidencia(dir_campana)
    tiene_registro, registro_corrupto = _leer_registro(raiz, campana_id)
    tiene_m, version_m, m_corrupto, m = _leer_m_cruda(dir_campana)
    tiene_u = _es_fichero_regular(dir_campana / FICHERO_TURNO_PENDIENTE)
    selector_estado, tiene_selector = _estado_selector(raiz)
    sesion_sin_cabecera = _hay_sesion_sin_cabecera(raiz)
    # No se consultan predicados que siguen symlinks si ya hay evidencia contaminada.
    clase_a = False if symlink_evidencia else es_storage_nuevo_bootstrapeable(raiz, campana_id)
    historia = False if symlink_evidencia else _hay_historia(raiz, dir_campana, campana_id)

    clase: ClaseStorage | None = None
    migrable = False
    mixed_schema = False
    unknown = False
    corrupto = False
    interrupted = False

    # 0) Path policy: un symlink dentro de la campaña no es evidencia válida.
    if symlink_evidencia:
        clase, corrupto = ClaseStorage.L8_HISTORIA_CORRUPTA, True
        motivos.append(
            "symlink en la evidencia de la campaña: no se sigue fuera de `campañas/<id>` "
            "(fail-closed)"
        )
    # 1) Corrupción observable: `meta.json` o `M` ilegibles/incoherentes.
    elif registro_corrupto:
        clase, corrupto = ClaseStorage.L8_HISTORIA_CORRUPTA, True
        motivos.append("meta.json presente pero inválido/ilegible")
    elif m_corrupto:
        clase, corrupto = ClaseStorage.L8_HISTORIA_CORRUPTA, True
        motivos.append("estado_partida.json presente pero inválido/ilegible o versión desconocida")
    elif tiene_u and not tiene_m:
        # `U` sin `M`: recuperación/bootstrap R1-05, no es una clase L0-L9 de migración.
        unknown = True
        motivos.append("M ausente con U presente: recovery R1-05, fuera de L0-L9")
    elif version_m == 1:
        clase, migrable = ClaseStorage.L4_M_V1, True
        motivos.append("M v1: forma legacy; migra por 001 (R1-06 W3)")
    elif version_m == 2 and m is not None:
        # R2 W6: un `M` v2 es legado migrable por 002. La firma `001` (7 fronteras null)
        # es L5; un v2 current con registro también migra (deriva capítulo). Sin registro
        # sigue siendo mixto (fail-closed, R1-06).
        if _fronteras_todas_null(m):
            clase, migrable = ClaseStorage.L5_M_V2_LEGACY, True
            motivos.append("M v2 con fronteras null: firma del migrador 001 (L5)")
        elif not tiene_registro:
            mixed_schema = True
            motivos.append("M v2 current sin registro de campaña: estado mixto (fail-closed)")
        else:
            clase, migrable = ClaseStorage.L5_M_V2_LEGACY, True
            motivos.append("M v2 current: migra por 002 (capítulo derivado si inequívoco)")
    elif version_m == 3 and m is not None:
        if _fronteras_todas_null(m):
            clase, migrable = ClaseStorage.L5_M_V2_LEGACY, True
            motivos.append("M v3 con fronteras null: no current (L5)")
        elif not tiene_registro:
            mixed_schema = True
            motivos.append("M current sin registro de campaña: estado mixto (fail-closed)")
        else:
            admision = arranque.admitir_unidad(raiz, campana_id)
            if admision.estado is EstadoAdmision.ADMITIDO:
                clase = ClaseStorage.L1_CURRENT_CLEAN
            elif admision.estado is EstadoAdmision.RECUPERAR:
                clase = ClaseStorage.L2_CURRENT_U
            else:
                clase, corrupto = ClaseStorage.L8_HISTORIA_CORRUPTA, True
                motivos.append(f"M v{version_m} no admitido: {admision.motivo}")
    elif version_m == 2:
        # v2 sin modelo parseable: corrupción
        clase, corrupto = ClaseStorage.L8_HISTORIA_CORRUPTA, True
        motivos.append("M v2 presente pero inválido/ilegible")
    elif not tiene_m:
        if not tiene_u and clase_a:
            clase = ClaseStorage.L0_FRESH
            motivos.append("storage demostrablemente vacío (clase A R1-05)")
        elif not tiene_u and historia and not tiene_registro:
            clase, migrable = ClaseStorage.L3_LEGACY_SIN_META, True
            motivos.append("legacy L3: sin meta.json, sin M, con historia")
        elif not tiene_u and historia and tiene_registro:
            unknown = True
            motivos.append(
                "M ausente con registro current: estado intermedio W2/W3, fuera de L0-L9"
            )
        else:
            unknown = True
            motivos.append("M ausente sin clase A ni historia demostrable: no clasificable")

    # 2) Candidato a migración interrumpida (L9): evidencia parcial + backup.
    #    W1 NO la clasifica de forma autoritativa (el journal es W5): fail-closed.
    if clase is None and not corrupto and _hay_backup_de_campana(raiz, campana_id):
        interrupted = True
        mixed_schema = True
        migrable = False
        motivos.append(
            "posible migración interrumpida: backup presente + estado parcial; W5 adjudica"
        )

    # 3) Higiene de selector corrupto/dangling: no eleva a current clean.
    if (
        selector_estado in (EstadoSelector.CORRUPTO, EstadoSelector.DANGLING)
        and clase is ClaseStorage.L1_CURRENT_CLEAN
    ):
        clase = None
        unknown = True
        motivos.append(f"selector {selector_estado.value} impide clasificar current clean")

    if clase is None and not corrupto and not mixed_schema and not unknown:
        # No alcanzable por construcción, pero se deja explícito el fail-closed.
        unknown = True
        motivos.append("estado no clasificable")

    return DiagnosticoStorage(
        campana_id=campana_id,
        clase=clase,
        tiene_m=tiene_m,
        version_m=version_m,
        tiene_registro=tiene_registro,
        registro_corrupto=registro_corrupto,
        tiene_selector=tiene_selector,
        selector_estado=selector_estado,
        tiene_u=tiene_u,
        historia=historia,
        migrable=migrable,
        mixed_schema=mixed_schema,
        interrupted=interrupted,
        unknown=unknown,
        corrupto=corrupto,
        sesion_sin_cabecera=sesion_sin_cabecera,
        motivos=tuple(motivos),
        campaña_activa_legacy=campaña_activa_legacy,
    )


__all__ = [
    "ClaseStorage",
    "DiagnosticoStorage",
    "EstadoSelector",
    "ErrorDeteccion",
    "ErrorCampanaIdInvalido",
    "ErrorCampanaInexistente",
    "diagnosticar_storage",
]
