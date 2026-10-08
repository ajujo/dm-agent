"""Transforms + reconciliación por evidencia de `EstadoPartida` v2 (R1-06 W3).

**No fabrica historia.** Este módulo:

1. extrae **evidencia física read-only** de una campaña adoptada (W2);
2. adjudica **campo a campo** los 15 campos reales de `EstadoPartida` v2 contra la
   matriz §5.7 del PLAN congelado (autoridad load-bearing);
3. aplica el gate **all-or-nothing**: si cualquier campo requerido no es publicable
   (`UNKNOWN`/`CONFLICT`/`INVALID`) ⇒ **no se publica `M`**;
4. construye y **valida** el candidato en memoria;
5. publica de forma durable por el **writer único** `escribir_estado_partida_por_texto`
   (`tmp + fsync(fichero) + replace + fsync_dir(parent)`), sólo con backup verificado y
   sin apendar eventos; **revalida físicamente** la ausencia de `U` antes de mutar (D6),
   sin confiar en `DiagnosticoStorage.tiene_u` (stale/forjado).

No crea journal (W5), no integra arranque (W4), no retira fallbacks (W6). No consulta
`mtime`/`ctime`/`Sesion.ultima`/selector/`campaña_activa`: el target es explícito.

Fuente `M` v1 (form, §8 W3): los 7 campos conservados se leen **verbatim** del payload
crudo; las 7 fronteras las introduce a `null` el form autorizado por `001`
(`FORMA_V2_NULL`), sin afirmar historia. Fuente L3 (sin `M`): `id` y el resto son
`UNKNOWN` por §5.7 ⇒ `RECOVERY_REQUIRED`; nunca se crea `M`.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from dm_agent.esquemas.backup import ManifestBackup
from dm_agent.esquemas.estado import (
    CAMPOS_FRONTERA_V2,
    VERSION_ESQUEMA_ESTADO,
    EstadoPartida,
    FaseActual,
)
from dm_agent.estado.adopcion_legacy import _exigir_backup_verificado
from dm_agent.estado.backup import crear_backup
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.migracion_deteccion import (
    ClaseStorage,
    DiagnosticoStorage,
    ErrorDeteccion,
    _leer_registro,
    diagnosticar_storage,
)
from dm_agent.estado.migracion_v3 import (
    derivar_capitulo,
    migrar_payload_v2_a_v3,
)
from dm_agent.estado.resolucion_campana import (
    ErrorResolucionCampaña,
    validar_registrada,
)
from dm_agent.nucleo.arranque import ruta_u

SUBDIR_CAMPANAS = "campañas"
FICHERO_ESTADO = "estado_partida.json"
_NARRATIVA = ("narrativa", "entradas.jsonl")
_EVENTOS = "eventos.jsonl"

#: Los 15 campos reales del schema `EstadoPartida` v2, derivados del modelo (no de una
#: lista copiada): el test de paridad 15/15 falla si el schema añade/quita un campo.
CAMPOS_ESTADO_PARTIDA: tuple[str, ...] = tuple(EstadoPartida.model_fields)

#: Campos que el migrador de forma v1→v2 **conserva** (NK14.1 / `001`).
CAMPOS_CONSERVADOS_V1: tuple[str, ...] = (
    "id",
    "campaña_id",
    "personaje_activo_id",
    "fase_actual",
    "escena_actual",
    "turno",
    "sesion_id",
)

#: Fronteras v2 cuya autoridad es el schema (`CAMPOS_FRONTERA_V2`); no se duplica la lista.
CAMPOS_FRONTERA: tuple[str, ...] = tuple(CAMPOS_FRONTERA_V2)


class ClaseEvidencia(StrEnum):
    """Clase de evidencia de un campo (vocabulario §5.7 + `PROVEN_NULL`/`FORMA_V2_NULL`).

    `PROVEN_NULL` es un **hecho** físico `null`, no `UNKNOWN`. `FORMA_V2_NULL` es la
    frontera que el form v2 autorizado introduce a `null`; tampoco es `UNKNOWN`.
    """

    DIRECTLY_PRESENT = "DIRECTLY_PRESENT"
    DERIVABLE = "DERIVABLE"
    DERIVABLE_LOWER_BOUND = "DERIVABLE_LOWER_BOUND"
    PROVEN_BY_PHYSICAL_HISTORY = "PROVEN_BY_PHYSICAL_HISTORY"
    PROVEN_NULL = "PROVEN_NULL"
    FORMA_V2_NULL = "FORMA_V2_NULL"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"
    INVALID = "INVALID"


#: Clases que autorizan publicación. `UNKNOWN`/`CONFLICT`/`INVALID` **no**.
CLASES_PUBLICABLES: frozenset[ClaseEvidencia] = frozenset(
    {
        ClaseEvidencia.DIRECTLY_PRESENT,
        ClaseEvidencia.DERIVABLE,
        ClaseEvidencia.DERIVABLE_LOWER_BOUND,
        ClaseEvidencia.PROVEN_BY_PHYSICAL_HISTORY,
        ClaseEvidencia.PROVEN_NULL,
        ClaseEvidencia.FORMA_V2_NULL,
    }
)


class OutcomeTransformacion(StrEnum):
    """Resultado estructurado de W3 (consumible por W4)."""

    PUBLICADO = "PUBLICADO"
    YA_ACTUAL = "YA_ACTUAL"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    UNDECIDABLE = "UNDECIDABLE"


@dataclass(frozen=True)
class AdjudicacionCampo:
    """Adjudicación de un campo: clase, valor crudo, provenance y publicabilidad."""

    campo: str
    clase: ClaseEvidencia
    valor: Any
    fuente: tuple[str, ...]
    publicable: bool
    motivo: str


@dataclass(frozen=True)
class EvidenciaEstado:
    """Evidencia física extraída (read-only) antes de adjudicar."""

    campana_id: str
    clase_origen: ClaseStorage | None
    payload_m: dict[str, Any] | None
    version_m: int | None
    m_corrupto: bool
    meta_valida: bool
    narrativa_campana_ids: tuple[str, ...]
    fuentes: tuple[str, ...]
    fingerprint: str


@dataclass(frozen=True)
class ResultadoTransformacion:
    """Resultado de una transformación/verificación W3."""

    campana_id: str
    outcome: OutcomeTransformacion
    campos: tuple[AdjudicacionCampo, ...]
    campos_bloqueantes: tuple[str, ...]
    m_path: Path | None
    publicado: bool
    motivo: str


class ErrorTransformacion(Exception):
    """Fallo administrativo de transformación (entrada/precondición/TOCTOU)."""


class ErrorMetaNoAdoptada(ErrorTransformacion):
    """`M` exige `meta.json` de W2 válido y de la misma campaña (precondición)."""


class ErrorPendienteU(ErrorTransformacion):
    """`U` pendiente: recovery R1-05 primero (D6); W3 no migra por debajo."""


class ErrorToctou(ErrorTransformacion):
    """Las fuentes cambiaron entre extracción y publicación (S1, fail-closed)."""


class ErrorCandidatoInvalido(ErrorTransformacion):
    """El candidato no valida contra `EstadoPartida` v2 pese a 15/15 publicable."""


class _Ausente:
    """Sentinel de «clave ausente»: distinto de `None` (PROVEN_NULL)."""

    def __repr__(self) -> str:  # pragma: no cover - solo trazas
        return "<AUSENTE>"


AUSENTE = _Ausente()


# -- extracción read-only --------------------------------------------------- #


def _leer_json_crudo(ruta: Path) -> tuple[dict[str, Any] | None, bool]:
    """`(dict|None, corrupto)`: lee el JSON sin parsear v2 con defaults. No sigue symlinks."""
    if ruta.is_symlink():
        return None, True
    if not ruta.is_file():
        return None, False
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, True
    if not isinstance(crudo, dict):
        return None, True
    return crudo, False


def _campana_ids_narrativa(ruta: Path) -> tuple[str, ...]:
    """Cabeceras `campaña_id` de `narrativa/entradas.jsonl` (read-only, sin symlinks)."""
    if ruta.is_symlink() or not ruta.is_file():
        return ()
    hallados: list[str] = []
    try:
        contenido = ruta.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ()
    for linea in contenido.splitlines():
        texto = linea.strip()
        if not texto:
            continue
        try:
            crudo = json.loads(texto)
        except json.JSONDecodeError:
            continue
        if isinstance(crudo, dict) and isinstance(crudo.get("campaña_id"), str):
            hallados.append(crudo["campaña_id"])
    return tuple(hallados)


def _fuentes_evidencia(dir_campana: Path) -> tuple[str, ...]:
    """Rutas (relativas a la campaña) que participan en la evidencia."""
    return ("meta.json", FICHERO_ESTADO, "narrativa/entradas.jsonl", _EVENTOS)


def _huella_fuentes(dir_campana: Path) -> str:
    """Fingerprint determinista de las fuentes de evidencia (para TOCTOU/S1)."""
    digest = hashlib.sha256()
    for rel in _fuentes_evidencia(dir_campana):
        ruta = dir_campana / rel
        if ruta.is_symlink():
            digest.update(rel.encode("utf-8"))
            digest.update(b"<symlink>")
            continue
        if ruta.is_file():
            digest.update(rel.encode("utf-8"))
            digest.update(b"\0")
            digest.update(ruta.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def _meta_valida(raiz: Path, campaign_id: str) -> bool:
    """`meta.json` de W2 válido y de la misma campaña (read-only).

    Reutiliza la lectura del clasificador W1 (`_leer_registro`), que ya traduce
    cualquier fallo de forma/IO a `(tiene_registro, corrupto)` sin duplicar política.
    """
    return _leer_registro(raiz, campaign_id) == (True, False)


def extraer_evidencia(
    raiz_storage: Path | str,
    campaign_id: str,
    diagnostico: DiagnosticoStorage | None = None,
) -> EvidenciaEstado:
    """Extrae evidencia física **sin escribir**. `/` puro y testeable en aislamiento."""
    raiz = Path(raiz_storage)
    dir_campana = raiz / SUBDIR_CAMPANAS / campaign_id
    meta_valida = _meta_valida(raiz, campaign_id)

    payload_m, m_corrupto = _leer_json_crudo(dir_campana / FICHERO_ESTADO)
    version_m: int | None = None
    if payload_m is not None:
        version = payload_m.get("version_schema")
        version_m = version if isinstance(version, int) and not isinstance(version, bool) else None

    if diagnostico is None:
        try:
            diagnostico = diagnosticar_storage(raiz, campaign_id)
        except ErrorDeteccion:
            diagnostico = None

    return EvidenciaEstado(
        campana_id=campaign_id,
        clase_origen=diagnostico.clase if diagnostico is not None else None,
        payload_m=payload_m,
        version_m=version_m,
        m_corrupto=m_corrupto,
        meta_valida=meta_valida,
        narrativa_campana_ids=_campana_ids_narrativa(dir_campana / "narrativa" / "entradas.jsonl"),
        fuentes=_fuentes_evidencia(dir_campana),
        fingerprint=_huella_fuentes(dir_campana),
    )


# -- adjudicación 15/15 ----------------------------------------------------- #


def _adj(
    campo: str,
    clase: ClaseEvidencia,
    valor: Any,
    fuente: tuple[str, ...],
    motivo: str = "",
) -> AdjudicacionCampo:
    return AdjudicacionCampo(
        campo=campo,
        clase=clase,
        valor=valor,
        fuente=fuente,
        publicable=clase in CLASES_PUBLICABLES,
        motivo=motivo,
    )


def _adjudicar_campana_id(ev: EvidenciaEstado) -> AdjudicacionCampo:
    """`campaña_id` = target explícito; el payload/narrativa deben casar o hay CONFLICT."""
    target = ev.campana_id
    if ev.payload_m is not None:
        en_payload = ev.payload_m.get("campaña_id")
        if isinstance(en_payload, str) and en_payload != target:
            return _adj(
                "campaña_id",
                ClaseEvidencia.CONFLICT,
                AUSENTE,
                ("payload", "target"),
                f"el payload declara campaña_id={en_payload!r} y el target es {target!r}",
            )
    ajenas = tuple(cid for cid in ev.narrativa_campana_ids if cid != target)
    if ajenas:
        return _adj(
            "campaña_id",
            ClaseEvidencia.CONFLICT,
            AUSENTE,
            ("narrativa/entradas.jsonl", "target"),
            f"narrativa declara campañas ajenas al target: {sorted(set(ajenas))!r}",
        )
    return _adj("campaña_id", ClaseEvidencia.DIRECTLY_PRESENT, target, ("target",))


def _adjudicar_conservado_v1(campo: str, payload: dict[str, Any]) -> AdjudicacionCampo:
    """Adjudica un campo conservado de un `M` v1 en crudo (verbatim)."""
    if campo not in payload:
        return _adj(campo, ClaseEvidencia.UNKNOWN, AUSENTE, ("M v1",), "clave ausente en v1")
    valor = payload[campo]
    if valor is None:
        # Hecho físico `null` ≠ UNKNOWN (salvo `id`/`fase_actual`, que no admiten null).
        if campo in {"id", "fase_actual"}:
            return _adj(campo, ClaseEvidencia.INVALID, AUSENTE, ("M v1",), "v1 no admite null")
        return _adj(campo, ClaseEvidencia.PROVEN_NULL, None, ("M v1",), "null demostrado")
    if campo == "id" and (not isinstance(valor, str) or not valor):
        return _adj(campo, ClaseEvidencia.INVALID, AUSENTE, ("M v1",), "id vacío/no textual")
    if campo == "fase_actual":
        try:
            FaseActual(valor)
        except ValueError:
            return _adj(
                campo, ClaseEvidencia.INVALID, AUSENTE, ("M v1",), f"fase inválida {valor!r}"
            )
    if campo == "turno" and (isinstance(valor, bool) or not isinstance(valor, int) or valor < 0):
        return _adj(campo, ClaseEvidencia.INVALID, AUSENTE, ("M v1",), f"turno inválido {valor!r}")
    if campo in {"personaje_activo_id", "sesion_id"} and not isinstance(valor, str):
        return _adj(campo, ClaseEvidencia.INVALID, AUSENTE, ("M v1",), "no textual y no null")
    if campo == "escena_actual" and not isinstance(valor, str):
        return _adj(campo, ClaseEvidencia.INVALID, AUSENTE, ("M v1",), "escena no textual")
    return _adj(campo, ClaseEvidencia.DIRECTLY_PRESENT, valor, ("M v1",))


def adjudicar_campos(ev: EvidenciaEstado) -> tuple[AdjudicacionCampo, ...]:
    """Adjudica los 15 campos. Devuelve exactamente `CAMPOS_ESTADO_PARTIDA` filas."""
    origen_v1 = ev.payload_m is not None and ev.version_m == 1

    adjuntos: dict[str, AdjudicacionCampo] = {}
    adjuntos["campaña_id"] = _adjudicar_campana_id(ev)

    for campo in CAMPOS_CONSERVADOS_V1:
        if campo == "campaña_id":
            continue
        if origen_v1:
            adjuntos[campo] = _adjudicar_conservado_v1(campo, ev.payload_m or {})
        else:
            adjuntos[campo] = _adj(
                campo,
                ClaseEvidencia.UNKNOWN,
                AUSENTE,
                ("legacy L3",),
                "§5.7: sin M no hay fuente autoritativa (nunca default/heurística)",
            )

    for campo in CAMPOS_FRONTERA:
        if origen_v1:
            adjuntos[campo] = _adj(
                campo,
                ClaseEvidencia.FORMA_V2_NULL,
                None,
                ("form 001 v1→v2",),
                "frontera introducida a null por el form v2 autorizado; no se afirma historia",
            )
        else:
            adjuntos[campo] = _adj(
                campo,
                ClaseEvidencia.UNKNOWN,
                AUSENTE,
                ("legacy L3",),
                "§5.7: frontera sin fuente legacy pública",
            )

    adjuntos["version_schema"] = _adj(
        "version_schema",
        ClaseEvidencia.DIRECTLY_PRESENT,
        VERSION_ESQUEMA_ESTADO,
        ("schema actual",),
    )

    # R2 W6: el transform legacy no consulta el guion; introduce el capítulo vacío
    # (UNKNOWN). `002` lo deriva si es inequívoco o lo deja "" preservando el veredicto
    # de recovery (M1.7/M1.12).
    adjuntos["capitulo_id"] = _adj(
        "capitulo_id",
        ClaseEvidencia.FORMA_V2_NULL,
        "",
        ("form legacy → M v3",),
        "capítulo introducido vacío (UNKNOWN); no se fabrica en el transform",
    )

    # Orden estable = orden real del schema.
    return tuple(adjuntos[campo] for campo in CAMPOS_ESTADO_PARTIDA)


def campos_bloqueantes(campos: tuple[AdjudicacionCampo, ...]) -> tuple[str, ...]:
    """Campos requeridos no publicables (bloquean `M`)."""
    return tuple(c.campo for c in campos if not c.publicable)


def construir_candidato(campos: tuple[AdjudicacionCampo, ...]) -> EstadoPartida | None:
    """Construye el candidato **sólo** si 15/15 son publicables; valida con el schema.

    No usa defaults: cada valor viene de la adjudicación. Si algún requerido bloquea,
    devuelve `None` (no hay `M` parcial).
    """
    if campos_bloqueantes(campos):
        return None
    kwargs = {c.campo: c.valor for c in campos if c.valor is not AUSENTE}
    try:
        return EstadoPartida.model_validate(kwargs)
    except ValueError as exc:  # pragma: no cover - defensa: gate ya exige forma
        raise ErrorCandidatoInvalido(f"candidato no valida contra EstadoPartida v2: {exc}") from exc


# -- publicación ------------------------------------------------------------ #


def _serializar(candidato: EstadoPartida) -> str:
    """Serialización canónica del owner (`indent=2`)."""
    return candidato.model_dump_json(indent=2)


def _exigir_meta(raiz: Path, campaign_id: str) -> None:
    """Precondición W2: `meta.json` válido y registrado para la campaña."""
    gestor = GestorEstado(raiz)
    try:
        validar_registrada(gestor, campaign_id)
    except ErrorResolucionCampaña as exc:
        raise ErrorMetaNoAdoptada(
            f"la campaña {campaign_id!r} no tiene meta.json adoptado por W2: "
            "W3 no publica M sin la precondición de registro (fail-closed)"
        ) from exc


def _exigir_sin_u_pendiente(raiz: Path, campaign_id: str) -> None:
    """Revalida **físicamente** que no hay `U` que impida migrar (D6).

    No confía en `DiagnosticoStorage.tiene_u` (stale o forjado): la autoridad es el
    disco en el momento de la mutación. Reusa el resolutor canónico de ruta de R1-05
    (`arranque.ruta_u`) y **no** parsea, recupera, borra ni modifica `U`. Cualquier
    presencia física (fichero o symlink) bloquea, sea válida o corrupta: una `U`
    inválida es fail-closed, nunca «no hay U».  No redefine qué es `U` pending/admissible;
    W3 sólo pregunta si existe estado que impide la migración.
    """
    ruta = ruta_u(raiz, campaign_id)
    if not (ruta.exists() or ruta.is_symlink()):
        return
    raise ErrorPendienteU(
        f"la campaña {campaign_id!r} tiene una U pendiente en disco ({ruta}): "
        "recovery R1-05 primero (D6); W3 no migra por debajo"
    )


def _leer_m_v2_valido(dir_campana: Path) -> EstadoPartida | None:
    """`M` ya "actual" (v3, o v2 con las 7 fronteras `null` = L5): no-op idempotente.

    Un `M` v2 **current-shaped** (alguna frontera no nula) devuelve `None`: debe migrarse
    a v3 derivando el capítulo (M1.7/M1.12), no quedarse como v2.
    """
    payload, corrupto = _leer_json_crudo(dir_campana / FICHERO_ESTADO)
    if corrupto or payload is None:
        return None
    version = payload.get("version_schema")
    if version == 3:
        try:
            return EstadoPartida.model_validate(payload)
        except ValueError:
            return None
    if version == 2:
        if not all(payload.get(campo) is None for campo in CAMPOS_FRONTERA_V2):
            return None  # v2 current-shaped: migrar
        payload = {**payload, "version_schema": 3, "capitulo_id": ""}
        try:
            return EstadoPartida.model_validate(payload)
        except ValueError:
            return None
    return None


def _publicar_v3_desde_v2(
    raiz: Path,
    campaign_id: str,
    payload: dict[str, Any],
    diagnostico: DiagnosticoStorage,
    manifest: ManifestBackup | None,
) -> ResultadoTransformacion:
    """Migra un `M` v2 current-shaped a v3 derivando el capítulo autoritativo (M1.7)."""
    escena = str(payload.get("escena_actual") or "")
    capitulo = derivar_capitulo(GestorEstado(raiz), campaign_id, escena) if escena else ""
    try:
        candidato = EstadoPartida.model_validate(
            migrar_payload_v2_a_v3(payload, capitulo_id=capitulo)
        )
    except ValueError as exc:
        raise ErrorCandidatoInvalido(f"v3 desde v2 no valida: {exc}") from exc

    if manifest is None:
        manifest = crear_backup(
            raiz,
            campaign_id,
            migracion_id=uuid.uuid4().hex,
            clase_origen=str(diagnostico.clase or ClaseStorage.L5_M_V2_LEGACY),
        )
    else:
        manifest = _exigir_backup_verificado(raiz, campaign_id, manifest)

    # Revalidación física final antes del punto de no retorno (autoridad = disco).
    _exigir_sin_u_pendiente(raiz, campaign_id)
    texto = _serializar(candidato)
    ruta_m = GestorEstado(raiz).escribir_estado_partida_por_texto(campaign_id, texto)
    if ruta_m.read_text(encoding="utf-8") != texto:
        raise ErrorTransformacion(f"la verificación física de {ruta_m} no casa con el texto")
    return ResultadoTransformacion(
        campana_id=campaign_id,
        outcome=OutcomeTransformacion.PUBLICADO,
        campos=(),
        campos_bloqueantes=(),
        m_path=ruta_m,
        publicado=True,
        motivo=(
            f"M v3 desde v2 (escena={escena!r}, capitulo_id={capitulo!r}) con backup "
            f"VERIFIED {manifest.migracion_id}"
        ),
    )


def transformar_estado_legacy(
    raiz_storage: Path | str,
    campaign_id: str,
    diagnostico: DiagnosticoStorage | None = None,
    *,
    manifest: ManifestBackup | None = None,
) -> ResultadoTransformacion:
    """Pipeline W3: extracción → adjudicación 15/15 → gate → publicación durable.

    Orden load-bearing: precondición meta → gate `U` (D6) → no-op si `M` v2 válido →
    extracción+fingerprint → adjudicación → gate → (si publicable) backup verificado →
    re-fingerprint (TOCTOU) → candidato validado → writer único.
    """
    raiz = Path(raiz_storage)
    _exigir_meta(raiz, campaign_id)
    if diagnostico is None:
        diagnostico = diagnosticar_storage(raiz, campaign_id)

    # M-1: la autoridad es el disco, no el `DiagnosticoStorage` inyectable. Se revalida
    # físicamente aquí y de nuevo antes de publicar (ver más abajo).
    _exigir_sin_u_pendiente(raiz, campaign_id)

    dir_campana = raiz / SUBDIR_CAMPANAS / campaign_id

    # Idempotencia: un `M` v2 válido no se reescribe (ni se «normaliza»).
    existente = _leer_m_v2_valido(dir_campana)
    if existente is not None:
        return ResultadoTransformacion(
            campana_id=campaign_id,
            outcome=OutcomeTransformacion.YA_ACTUAL,
            campos=(),
            campos_bloqueantes=(),
            m_path=dir_campana / FICHERO_ESTADO,
            publicado=False,
            motivo="M v2 ya existe y valida: no-op idempotente (no se reescribe)",
        )

    # R2 W6/M1.7/M1.12: un `M` v2 **current-shaped** (no cubierto por `YA_ACTUAL`) se
    # migra a v3 derivando el capítulo autoritativo. Si el capítulo no es inequívoco,
    # publica `capitulo_id=""` (UNKNOWN) y la admisión posterior lo tratará como no-current.
    payload_v2, corrupto_v2 = _leer_json_crudo(dir_campana / FICHERO_ESTADO)
    if payload_v2 is not None and not corrupto_v2 and payload_v2.get("version_schema") == 2:
        return _publicar_v3_desde_v2(raiz, campaign_id, payload_v2, diagnostico, manifest)

    ev = extraer_evidencia(raiz, campaign_id, diagnostico)

    if ev.m_corrupto or diagnostico.corrupto:
        return ResultadoTransformacion(
            campana_id=campaign_id,
            outcome=OutcomeTransformacion.UNDECIDABLE,
            campos=(),
            campos_bloqueantes=(),
            m_path=None,
            publicado=False,
            motivo="estado_partida.json corrupto o ilegible: no se sobrescribe (fail-closed)",
        )

    # Nota: W1 clasifica el handoff W2→W3 («meta.json adoptado + backup + sin M») como
    # `mixed_schema`/`interrupted` (W2 L-1, owner W5). Ese NO es un blocker de W3: la
    # ausencia de M con meta válida es la entrada normal de W3 y se adjudica por campo. Un
    # M v2 válido ya se habría resuelto como `YA_ACTUAL`; un v2 incoherente lo marca
    # `diagnostico.corrupto`/`m_corrupto`. No se publica nunca un M parcial.
    campos = adjudicar_campos(ev)
    bloqueantes = campos_bloqueantes(campos)
    if bloqueantes:
        return ResultadoTransformacion(
            campana_id=campaign_id,
            outcome=OutcomeTransformacion.RECOVERY_REQUIRED,
            campos=campos,
            campos_bloqueantes=bloqueantes,
            m_path=None,
            publicado=False,
            motivo=(
                "campos requeridos sin evidencia publicable: "
                + ", ".join(bloqueantes)
                + " (§5.7 all-or-nothing; UNKNOWN ≠ default)"
            ),
        )

    candidato = construir_candidato(campos)
    if candidato is None:  # pragma: no cover - coherencia con el gate
        raise ErrorCandidatoInvalido("15/15 publicables pero candidato no construible")

    # Backup ANTES de mutar: se exige VERIFIED de la misma campaña, re-verificado.
    if manifest is None:
        manifest = crear_backup(
            raiz,
            campaign_id,
            migracion_id=uuid.uuid4().hex,
            clase_origen=str(diagnostico.clase or ClaseStorage.L4_M_V1),
        )
    else:
        manifest = _exigir_backup_verificado(raiz, campaign_id, manifest)

    # TOCTOU/S1: si las fuentes cambiaron desde la extracción, no se publica candidato stale.
    if _huella_fuentes(dir_campana) != ev.fingerprint:
        raise ErrorToctou(
            f"las fuentes de {campaign_id!r} cambiaron durante la transformación: "
            "candidato stale ⇒ fail-closed (no se publica)"
        )

    # Revalidación física final, junto a backup/TOCTOU y antes del punto de no retorno: la
    # autoridad es el disco en el momento de mutar. Cierra M-1 (diagnóstico stale/forjado).
    _exigir_sin_u_pendiente(raiz, campaign_id)

    texto = _serializar(candidato)
    ruta_m = GestorEstado(raiz).escribir_estado_partida_por_texto(campaign_id, texto)
    releido = ruta_m.read_text(encoding="utf-8")
    if releido != texto:
        raise ErrorTransformacion(f"la verificación física de {ruta_m} no casa con el texto")

    return ResultadoTransformacion(
        campana_id=campaign_id,
        outcome=OutcomeTransformacion.PUBLICADO,
        campos=campos,
        campos_bloqueantes=(),
        m_path=ruta_m,
        publicado=True,
        motivo=(
            f"M v2 de forma publicado con backup VERIFIED {manifest.migracion_id} "
            f"(fronteras FORMA_V2_NULL; admisión posterior = RECOVERY_REQUIRED)"
        ),
    )


__all__ = [
    "AUSENTE",
    "CAMPOS_CONSERVADOS_V1",
    "CAMPOS_ESTADO_PARTIDA",
    "CAMPOS_FRONTERA",
    "CLASES_PUBLICABLES",
    "AdjudicacionCampo",
    "ClaseEvidencia",
    "ErrorCandidatoInvalido",
    "ErrorMetaNoAdoptada",
    "ErrorPendienteU",
    "ErrorToctou",
    "ErrorTransformacion",
    "EvidenciaEstado",
    "OutcomeTransformacion",
    "ResultadoTransformacion",
    "adjudicar_campos",
    "campos_bloqueantes",
    "construir_candidato",
    "extraer_evidencia",
    "transformar_estado_legacy",
]
