"""Lógica PURA de fronteras confirmadas y del fold objetivo (W3, NK1.3/NK7.3/NK7.4).

Este módulo implementa, **sin escribir nada**:

- `verificar_prefijo_confirmado`: la comprobación por **huella** de un prefijo
  confirmado (`sha256(bytes[0:offset]) == prefix_sha256`), nunca por longitud (N30);
- `frontier_objetivo_esperado(U)`: el **fold** de los efectos `APPLIED` sobre el
  stream objetivo (NK7.4), con su rama de rotación **ejecutable**;
- `construir_snapshot_aplicado(U, efecto, evidencia)`: la construcción **en
  memoria** del snapshot coherente de `PUBLICAR_EFECTO_APLICADO` (NK7.3 paso 3):
  `efecto.estado := APPLIED` **junto** con la frontera del fold, en el mismo objeto.

**Atomicidad no pertenece a W3.** `construir_snapshot_aplicado` devuelve el `U`
coherente; la escritura atómica (`fsync` + `replace` + `fsync(dir)`) la hará W4
(NK7.3 paso 4). Aquí **no** se abre, escribe ni publica ningún artefacto.

Todo es determinista: mismas entradas ⇒ misma salida.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum

from dm_agent.esquemas.unidad import (
    EfectoPersistido,
    PruebaAppendReplayable,
    PruebaCreate,
    SessionFrontier,
    TurnoPendiente,
)
from dm_agent.estado.clasificadores import Clasificacion

#: Tipos de unidad que **rotan** sesión (NK7.4 CASO 1). El objetivo nace con la
#: `CREATE_BACKED`; antes de ella la frontera objetivo es legalmente `None`.
TIPOS_CON_ROTACION: frozenset[str] = frozenset({"CONTROL_NUEVA", "CONTROL_BOOTSTRAP"})


class ResultadoPrefijo(StrEnum):
    """Veredicto de `verificar_prefijo_confirmado` (NK1.3).

    - `OK`: la huella coincide y `offset <= len`;
    - `OFFSET_FUERA_DE_RANGO`: `offset > len` (fail-closed);
    - `HUELLA_NO_COINCIDE`: `sha256(bytes[0:offset]) != prefix_sha256` (fail-closed).
    """

    OK = "OK"
    OFFSET_FUERA_DE_RANGO = "OFFSET_FUERA_DE_RANGO"
    HUELLA_NO_COINCIDE = "HUELLA_NO_COINCIDE"


def verificar_prefijo_confirmado(
    artifact: bytes, byte_offset: int, prefix_sha256: str
) -> ResultadoPrefijo:
    """Verifica un prefijo confirmado por **huella**, no por longitud (NK1.3, N30).

    `prefix_sha256` es, por definición, `sha256(bytes[0:byte_offset])` del stream
    nombrado. Si `byte_offset > len(artifact)` ⇒ fail-closed; si la huella no
    coincide ⇒ fail-closed (aunque la longitud sea la misma: un mismo tamaño con el
    prefijo cambiado **no** es el mismo contexto).

    Args:
        artifact: los bytes **físicos** observados del stream.
        byte_offset: `F`, la frontera confirmada en bytes.
        prefix_sha256: la huella esperada del prefijo.

    Returns:
        `ResultadoPrefijo`. No repara ni escribe.
    """
    if byte_offset < 0:
        return ResultadoPrefijo.OFFSET_FUERA_DE_RANGO
    if byte_offset > len(artifact):
        return ResultadoPrefijo.OFFSET_FUERA_DE_RANGO
    if hashlib.sha256(artifact[:byte_offset]).hexdigest() != prefix_sha256:
        return ResultadoPrefijo.HUELLA_NO_COINCIDE
    return ResultadoPrefijo.OK


class ErrorFrontera(Exception):
    """El fold no puede producir una frontera verificable (fail-closed, NK7.4).

    Se lanza cuando el fold debe avanzar por un `APPEND_BACKED` y no dispone ni de
    los bytes del objetivo (`bytes_objetivo`) ni de la huella sellada en el
    `after_state_esperado` del efecto. Producir una frontera con huella inventada o
    stale sería un falso `APPLIED` con frontera obsoleta (C-8): se falla cerrado.
    """


@dataclass(frozen=True)
class _BaseFold:
    """Frontera base del fold (previa a los `APPEND_BACKED` `APPLIED`)."""

    frontier: SessionFrontier


def _efecto_create_del_objetivo(u: TurnoPendiente) -> EfectoPersistido | None:
    """`CREATE_BACKED` del stream objetivo dentro de `U`, o `None` (NK7.4 CASO 1).

    Busca en `Operacion.efecto` y `Suboperacion.efecto` un efecto `CREATE_BACKED`
    cuya `PruebaCreate.id_esperado == U.sesion_objetivo_id`.
    """
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        efecto = dueno.efecto
        if efecto is None or efecto.clase != "CREATE_BACKED":
            continue
        if not isinstance(efecto.prueba, PruebaCreate):
            continue
        if u.sesion_objetivo_id is not None and efecto.prueba.id_esperado == u.sesion_objetivo_id:
            return efecto
    return None


def _borde_del_fold(e: EfectoPersistido, ruta_objetivo: str | None) -> bool:
    """¿El efecto `APPLIED` avanza el fold del stream objetivo? (NK7.4 paso común).

    Sólo `APPEND_BACKED` REPLAYABLE `APPLIED` sobre el stream objetivo avanza el
    fold. `CREATE_BACKED` fija la base en su propio momento; `EVENT_BACKED` no toca
    `S`; el residuo 104 no demuestra frontera (regla dura 3). El stream objetivo se
    identifica por su **ruta canónica relativa**, no por el `session_id`.
    """
    if e.estado != Clasificacion.APPLIED.value:
        return False
    if e.clase != "APPEND_BACKED":
        return False
    if not isinstance(e.prueba, PruebaAppendReplayable):
        return False
    return ruta_objetivo is None or e.prueba.artefacto == ruta_objetivo


def frontier_objetivo_esperado(
    u: TurnoPendiente, *, bytes_objetivo: bytes | None = None
) -> SessionFrontier | None:
    """Fold de los efectos `APPLIED` sobre el stream objetivo (NK7.4).

    Es una **función del `U` observado, no del disco** (NK7.4 regla 1): no mide
    `longitud_fisica` de nadie; recorre efectos `APPLIED` y suma sus fronteras
    **demostradas**, en orden `effect_seq`.

    - **CASO 1 (rotación, `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`)**: el objetivo nace con
      la `CREATE_BACKED`; sin ella `APPLIED` ⇒ `None` (ausencia legal). Con ella, la
      base es el `ConfirmedPrefix` **derivado del CREATE** (byte_offset =
      `len(bytes(cabecera_bytes_hex))`, `prefix_sha256 = sha256(...)`,
      `sha256_cabecera = sha256(...)`).
    - **CASO 2 (sin rotación)**: la base es `U.sesion_predecesora_frontier`; si es
      `None` ⇒ `None` (imposible sin rotación; `INVALID`, NK7.1 regla 1).
    - **PASO COMÚN**: se avanza con cada `APPEND_BACKED` REPLAYABLE `APPLIED` sobre el
      stream objetivo, en `effect_seq`. La frontera demostrada por el efecto es
      `offset_final_esperado`; su `prefix_sha256` se toma de la huella sellada en el
      `after_state_esperado` del efecto, o se computa de `bytes_objetivo` si se
      aporta. El residuo 104 **no** participa.

    Args:
        u: la unidad pendiente.
        bytes_objetivo: bytes físicos del stream objetivo **hasta** la frontera final
            (opcional). Si se aporta, la huella se **recomputa** de los bytes reales.

    Returns:
        La `SessionFrontier` del fold, o `None` si la ausencia es legal.

    Raises:
        ErrorFrontera: el fold debe avanzar y no puede producir una huella
            verificable (ni `after_state_esperado` sellado ni `bytes_objetivo`).
    """
    if str(u.tipo_unidad) in TIPOS_CON_ROTACION:
        create = _efecto_create_del_objetivo(u)
        if create is None or create.estado != Clasificacion.APPLIED.value:
            return None  # antes de la creación: ausencia LEGAL (NK7.1)
        prueba = create.prueba
        assert isinstance(prueba, PruebaCreate)  # por construcción del buscador
        cabecera = bytes.fromhex(prueba.cabecera_bytes_hex)
        huella = hashlib.sha256(cabecera).hexdigest()
        objetivo: SessionFrontier = SessionFrontier(
            session_id=u.sesion_objetivo_id or prueba.id_esperado,
            ruta_relativa=prueba.ruta,
            byte_offset=len(cabecera),
            prefix_sha256=huella,
            sha256_cabecera=huella,
            identidad=u.sesion_objetivo_id or prueba.id_esperado,
            rol="sesion_objetivo",
        )
    else:
        base = u.sesion_predecesora_frontier
        if base is None:
            return None
        objetivo = base

    ruta_objetivo = objetivo.ruta_relativa
    duenos = list(u.operaciones) + list(u.suboperaciones)
    efectos = [d.efecto for d in duenos if d.efecto is not None]
    efectos.sort(key=lambda e: e.effect_seq)
    for e in efectos:
        if not _borde_del_fold(e, ruta_objetivo):
            continue
        prueba = e.prueba
        assert isinstance(prueba, PruebaAppendReplayable)
        nuevo_offset = prueba.offset_final_esperado
        nueva_huella = _huella_del_fold(e, nuevo_offset, bytes_objetivo)
        objetivo = SessionFrontier(
            session_id=objetivo.session_id,
            ruta_relativa=objetivo.ruta_relativa,
            byte_offset=nuevo_offset,
            prefix_sha256=nueva_huella,
            sha256_cabecera=objetivo.sha256_cabecera,
            identidad=objetivo.identidad,
            rol="sesion_objetivo",
        )
    return objetivo


def _huella_del_fold(
    e: EfectoPersistido,
    nuevo_offset: int,
    bytes_objetivo: bytes | None,
) -> str:
    """Huella del prefijo `[0:nuevo_offset]` tras aplicar `e` al fold (NK7.4, N20/N10).

    **Una sola semántica de frontera.** La autoridad es el **estado sellado** en el
    `after_state_esperado` (SESSION_PREFIX): es lo que el productor selló al escribir.
    `bytes_objetivo`, cuando se aporta, sólo **corrobora**: se recomputa la huella de
    los bytes reales y se exige que **coincida** con la sellada. Una contradicción
    (mismo `byte_offset`, huella distinta; o `nuevo_offset > len(bytes)`) ⇒ `ErrorFrontera`
    (fail-closed). **Nunca** se devuelve silenciosamente una frontera distinta según el
    argumento pasado (la misma `U` ⇒ la misma frontera).
    """
    sellada = _huella_sellada(e, nuevo_offset)
    if sellada is None:
        # La autoridad es el estado sellado. Un efecto `APPEND_BACKED` REPLAYABLE
        # canónico SIEMPRE lo tiene (NK1.7); sin él el fold no tiene UNA semántica ⇒
        # fail-closed, con o sin `bytes_objetivo` (no puede depender del argumento).
        raise ErrorFrontera(
            f"el fold debe avanzar a offset {nuevo_offset} y el efecto no tiene huella sellada "
            "en after_state_esperado (fail-closed, NK7.4)"
        )

    if bytes_objetivo is not None:
        if nuevo_offset > len(bytes_objetivo):
            raise ErrorFrontera(
                f"bytes_objetivo={len(bytes_objetivo)} < offset_final={nuevo_offset} (NK7.4)"
            )
        recomputada = hashlib.sha256(bytes_objetivo[:nuevo_offset]).hexdigest()
        if recomputada != sellada:
            raise ErrorFrontera(
                "bytes_objetivo contradicen el after_state sellado del efecto: "
                f"recomputada={recomputada[:12]}… != sellada={sellada[:12]}… (fail-closed, NK7.4)"
            )
    return sellada


def _huella_sellada(e: EfectoPersistido, nuevo_offset: int) -> str | None:
    """Huella del `after_state_esperado` (SESSION_PREFIX) del efecto, o `None` (NK7.4).

    Es la autoridad normativa de la frontera esperada del efecto: el productor la selló
    al escribir. Sólo se considera si su `byte_offset` casa con el del fold.
    """
    after = e.replay_envelope.after_state_esperado
    if after is not None and getattr(after, "discriminator", None) == "SESSION_PREFIX":
        frontera = getattr(after, "frontera_esperada", None)
        if isinstance(frontera, SessionFrontier) and frontera.byte_offset == nuevo_offset:
            return frontera.prefix_sha256
    return None


def _efectivo_por_seq(u: TurnoPendiente) -> dict[int, EfectoPersistido]:
    """Mapa `effect_seq -> EfectoPersistido` de todos los efectos de `U`."""
    mapa: dict[int, EfectoPersistido] = {}
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        if dueno.efecto is not None:
            mapa[dueno.efecto.effect_seq] = dueno.efecto
    return mapa


def construir_snapshot_aplicado(
    u: TurnoPendiente, effect_seq: int, evidencia: Clasificacion
) -> TurnoPendiente:
    """Construye EN MEMORIA el snapshot coherente de `PUBLICAR_EFECTO_APLICADO` (NK7.3).

    La **clasificación decide, no el llamador**: si `evidencia != APPLIED`, **no** se
    publica `APPLIED` (se devuelve el `U` sin cambios). Si es `APPLIED`, se devuelve
    un `U` **nuevo** en memoria con, JUNTAS:

    - el efecto `effect_seq` con `estado := APPLIED`;
    - si el efecto toca el stream objetivo, `sesion_objetivo_frontier :=
      frontier_objetivo_esperado(U con el efecto ya APPLIED)`.

    **Nunca** un `APPLIED` aislado con frontera stale (C-8). La escritura atómica la
    hace W4; aquí no se toca disco.

    Args:
        u: la unidad antes de publicar.
        effect_seq: el `effect_seq` del efecto adjudicado.
        evidencia: la clasificación del efecto (NK5/NK6).

    Returns:
        El `U` con el snapshot coherente (o el mismo `U` si no es `APPLIED`).
    """
    if evidencia != Clasificacion.APPLIED:
        return u

    nuevo = u.model_copy(deep=True)

    # Marcar el efecto APPLIED en su dueño (operación o suboperación).
    marcado = False
    for dueno in list(nuevo.operaciones) + list(nuevo.suboperaciones):
        if dueno.efecto is not None and dueno.efecto.effect_seq == effect_seq:
            dueno.efecto.estado = Clasificacion.APPLIED.value  # type: ignore[assignment]
            marcado = True
            break
    if not marcado:  # pragma: no cover - contrato del llamador
        raise ValueError(f"no existe efecto con effect_seq={effect_seq} en U (NK7.3)")

    # Frontera objetivo avanzada por el fold recalculado con el efecto ya APPLIED.
    objetivo = frontier_objetivo_esperado(nuevo)
    if objetivo is not None:
        nuevo.sesion_objetivo_frontier = objetivo

    return nuevo
