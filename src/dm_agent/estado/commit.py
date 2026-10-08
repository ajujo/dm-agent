"""COMMIT de la unidad `U` — PREPARE, TARGET, commit event, preflight y recovery (W5).

Este módulo implementa la parte **pura** (sin escritura) del COMMIT normativo
(NK9.2/NK9.3/NK9.4/NK9.5/NK9.6/NK9.7). La **orquestación durable** (publicar la
`U` `CLASE-B`, despachar `turno.confirmar`, verificar, `unlink U`) vive en
``estado/coordinador.py`` (W5, ampliación) y reutiliza estas funciones.

Qué **no** decide W5 (autoridades ya congeladas):

- **W3** ``validar_U``, ``frontier_objetivo_esperado``, ``verificar_commit_event_confirmado``,
  ``commit_event_id``.
- **W4** autoridad CURRENT pending (``leer_unidad``/``_cargar_actual_exigiendo``),
  ``clasificar_efecto``, ``publicar_efecto_aplicado``.
- **R0-03** la transición atómica de dominio de `M` (estado **antes** del evento).

**Anti-autorreferencia (NK1.3 r.1-bis).** ``O`` es el offset de **inicio** del
commit event `C` (``len(E)`` medido ANTES de construir `C`), y
``H = sha256(bytes(E)[0:O])`` cubre **sólo** el prefijo pre-commit. ``C.datos``
contiene el `TARGET` (= `M`); la relación `C ↔ M` es por **igualdad de contenido**,
nunca por una huella de `C` (que sería autorreferencial).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.estado import EstadoPartida, FaseActual
from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import (
    CLAVES_PREPARACION,
    TIPO_COMMIT_POR_CLASE,
    EfectoPersistido,
    FaseEjecucion,
    PruebaEvento,
    TurnoPendiente,
)
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
)
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.fronteras import frontier_objetivo_esperado
from dm_agent.estado.io import ErrorLongitudFisica, longitud_fisica
from dm_agent.nucleo.identidad import commit_event_id, manifest_bootstrap_id

#: Ruta canónica de `N` dentro de la campaña (layout real, NK1.5-ter).
_RUTA_NARRATIVA = "narrativa/entradas.jsonl"

#: Nombre de la tool canónica del commit (NK1.10). Literal único.
TOOL_COMMIT = "turno.confirmar"


class ErrorCommit(Exception):
    """Error base del COMMIT (W5). Ninguna rama muta disco antes de decidir."""


class ErrorPrepareIlegal(ErrorCommit):
    """`PREPARE_LEGAL(U)` es falso: no hay `TARGET`, ni commit event, ni escritura (NK6.4)."""


class ErrorCoberturaNoContigua(ErrorCommit):
    """Byte no explicado o evento válido no reclamado ⇒ COMMIT BLOQUEADO (NK7.2)."""


class ErrorTargetIncoherente(ErrorCommit):
    """El `TARGET` no casa por construcción con sus huellas físicas (NK9.5/C-2)."""


class Preflight(StrEnum):
    """Clasificación de `preflight_commit` (NK9.4).

    - `PREDECESSOR`: `M` es el predecesor y `C.id ∉ E` ⇒ un despacho.
    - `COMMIT_PENDIENTE`: `M == TARGET` y `C.id ∉ E` y `E` termina en `O` ⇒ completar el
      append del MISMO evento persistido.
    - `TARGET`: el commit físico YA está demostrado ⇒ cero despacho.
    - `INVALID`: fail-closed (`RECOVERY_REQUIRED`), cero escrituras.
    """

    PREDECESSOR = "PREDECESSOR"
    COMMIT_PENDIENTE = "COMMIT_PENDIENTE"
    TARGET = "TARGET"
    INVALID = "INVALID"


@dataclass(frozen=True)
class MedidaPrefijo:
    """`O` (offset de inicio del commit) y `H` (huella del prefijo pre-commit)."""

    offset: int
    sha256: str


@dataclass(frozen=True)
class TargetRecompuesto:
    """`TARGET` (EstadoPartida v2 completo) + su huella canónica (NK9.5)."""

    estado: EstadoPartida
    sha256: str
    eventos_byte_offset: int
    eventos_prefix_sha256: str


def _ruta_campaña(raiz: Path, campaña_id: str) -> Path:
    return raiz / SUBDIR_CAMPAÑAS / campaña_id


def _ruta_eventos(raiz: Path, campaña_id: str) -> Path:
    return _ruta_campaña(raiz, campaña_id) / FICHERO_EVENTOS


def _ruta_narrativa(raiz: Path, campaña_id: str) -> Path:
    return _ruta_campaña(raiz, campaña_id) / _RUTA_NARRATIVA


def _ruta_sesion(raiz: Path, sesion_id: str) -> Path:
    return raiz / SUBDIR_SESIONES / f"{sesion_id}.jsonl"


def efectos_de(u: TurnoPendiente) -> list[EfectoPersistido]:
    """Todos los `EfectoPersistido` de `U`, en orden `effect_seq` (NK1.5-bis-2)."""
    efectos = [op.efecto for op in u.operaciones if op.efecto is not None]
    efectos += [sub.efecto for sub in u.suboperaciones]
    efectos.sort(key=lambda e: e.effect_seq)
    return efectos


# --------------------------------------------------------------------------- #
# NK9.2 paso 4 — medida física del prefijo PRE-COMMIT (O/H)
# --------------------------------------------------------------------------- #


def medir_prefijo_precommit(ruta_e: Path) -> MedidaPrefijo:
    """Mide `O := len(bytes(E))` y `H := sha256(bytes(E)[0:O])` (NK9.2 paso 4).

    La medida se hace **ANTES** de construir/apendar el commit event: `O` es el
    offset de **inicio** de `C`, y `H` cubre sólo el prefijo pre-commit
    (anti-autorreferencia, NK1.3 r.1-bis).

    La unidad física es el **byte** (nunca `len(str)`, ni líneas, ni nº de JSON):
    ``longitud_fisica`` es la única primitiva de medida (W2a/NK1.8), y la huella se
    computa de los **bytes reales** del fichero, no de objetos reserializados.
    """
    try:
        offset = longitud_fisica(ruta_e, ausencia_es_vacio=True)
    except ErrorLongitudFisica as exc:  # pragma: no cover - contrato de E
        raise ErrorTargetIncoherente(f"no se puede medir la longitud de E: {exc}") from exc
    datos = ruta_e.read_bytes() if ruta_e.exists() else b""
    if offset > len(datos):  # pragma: no cover - carrera imposible (monoproceso S1)
        raise ErrorTargetIncoherente(
            f"longitud medida ({offset}) > bytes leídos ({len(datos)}) en {ruta_e}"
        )
    return MedidaPrefijo(offset=offset, sha256=hashlib.sha256(datos[:offset]).hexdigest())


# --------------------------------------------------------------------------- #
# NK7.2 — cobertura contigua de `E` (bloquea el COMMIT si hay bytes sin explicar)
# --------------------------------------------------------------------------- #


def _lineas_fisicas_e(datos: bytes) -> list[bytes]:
    """Divide `E` en registros físicos terminados en `\\n`; la cola sin `\\n` es un fragmento."""
    if not datos:
        return []
    partes = datos.split(b"\n")
    # La última parte tras el split final es "" si el fichero termina en \n.
    registros = [p + b"\n" for p in partes[:-1]]
    return registros


def ids_eventos_fisicos(ruta_e: Path) -> tuple[list[str], bool]:
    """Devuelve `(ids en orden físico, framing_sano)` de `E`.

    ``framing_sano`` es `False` si existe un fragmento final sin `\\n` (append
    interrumpido): el COMMIT debe bloquearse (NK7.2/NK14), nunca reescribir encima.
    """
    if not ruta_e.exists():
        return [], True
    datos = ruta_e.read_bytes()
    registros = _lineas_fisicas_e(datos)
    ids: list[str] = []
    for linea in registros:
        try:
            crudo = json.loads(linea.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            ids.append("")
            continue
        ids.append(str(crudo.get("id")) if isinstance(crudo, dict) else "")
    framing_sano = datos.endswith(b"\n") or not datos
    return ids, framing_sano


def cobertura_contigua_eventos(u: TurnoPendiente, raiz: Path, *, o: int) -> tuple[bool, str]:
    """Cobertura contigua de la cola NUEVA de `E` hasta `O` (NK7.2).

    El prefijo confirmado del predecesor `E[0:confirmed_history_end]` —el
    `ConfirmedEventAnchor` (`H` verificado **más** el commit event `C` que empieza en
    `O_pred`)— ya está demostrado por `M`: **no** se vuelve a reclamar por la unidad
    actual. La cobertura analiza SÓLO la cola `E[confirmed_history_end:O]`, que debe
    quedar enteramente explicada por:

    - un `EVENT_BACKED` `APPLIED` de ESTA unidad (sus `prueba.eventos`), o
    - nada (cola vacía).

    Un evento VÁLIDO no reclamado en esa cola nueva, un registro con framing roto, o
    un ancla de predecesor rota ⇒ NO CUBIERTO (COMMIT bloqueado, cero escrituras).
    El commit event `C2` (aún no construido) queda fuera de `[0:O]`.

    La frontera `confirmed_history_end` se **deriva** del `ConfirmedEventAnchor` del
    predecesor (nunca se persiste un offset nuevo) mediante
    ``_confirmed_history_end``, que reutiliza la autoridad ``verificar_commit_event_confirmado``.
    """
    ruta_e = _ruta_eventos(raiz, u.campaña_id)
    datos = ruta_e.read_bytes() if ruta_e.exists() else b""
    if o > len(datos):
        return False, f"O={o} > len(E)={len(datos)} (E ausente o truncado, NK7.2)"
    desde, motivo_historia = _confirmed_history_end(u, datos)
    if desde is None:
        return False, motivo_historia
    if o < desde:
        return False, (
            f"O={o} < fin de la historia confirmada={desde}: truncación del tramo "
            "confirmado (NK7.2, fail-closed)"
        )
    # El tramo confirmado [0:desde] es historia: no se re-analiza. La cola nueva
    # empieza en `desde` (boundary por construcción) y termina en `o` (pre-commit end).
    if o > 0 and datos[o - 1 : o] != b"\n":
        return False, "el prefijo pre-commit no termina en el separador JSONL (NK7.2)"
    prefijo = datos[desde:o]
    if not prefijo:
        return True, ""
    reclamados = _ids_reclamados_actual(u)
    for linea in _lineas_fisicas_e(prefijo):
        try:
            crudo = json.loads(linea.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return False, "registro no decodificable en el prefijo pre-commit (NK7.2)"
        if not isinstance(crudo, dict):
            return False, "registro no-objeto en el prefijo pre-commit (NK7.2)"
        evento_id = crudo.get("id")
        if evento_id not in reclamados:
            return False, f"evento {evento_id!r} no reclamado por la unidad (NK7.2)"
    return True, ""


def _representacion_a_estado(rep: Any) -> EstadoPartida:
    """`EstadoPartida` reconstruido de la copia canónica de `M` en `U.prueba_manifest`.

    `RepresentacionManifest` porta los 15 campos de `EstadoPartida` v2 (NK1.2); se
    reconstruye el manifest para reutilizar la autoridad ``verificar_commit_event_confirmado``
    sin duplicar el validador del ancla.
    """
    return EstadoPartida(**rep.model_dump())


def _confirmed_history_end(u: TurnoPendiente, e_bytes: bytes) -> tuple[int | None, str]:
    """Frontera DERIVADA del inicio de la cola nueva de `E` para ESTA unidad (NK7.2).

    Devuelve el offset del primer byte posterior al `ConfirmedEventAnchor` del
    predecesor, o `0` si no hay predecesor confirmado (bootstrap / primer COMMIT).
    `None` ⇒ fail-closed (ancla rota o truncada).

    No persiste ningún offset: se deriva de `U.prueba_manifest` (`O`/`H`/`CID`) + `E`
    (verificación del prefijo y decodificación del commit event `C`). Un predecesor
    con `O`/`H`/`CID` presentes pero cuyo ancla no verifica ⇒ `(None, motivo)`; nunca
    se degrada a `0` (no se oculta la historia confirmada).
    """
    pm = u.prueba_manifest
    if not pm.existia or pm.representacion is None:
        return 0, ""
    rep = pm.representacion
    o = rep.eventos_byte_offset
    h = rep.eventos_prefix_sha256
    cid = rep.evento_confirmado_id
    if o is None and h is None and cid is None:
        # `M` existe pero aún no tiene ancla de commit (primer COMMIT sobre bootstrap).
        return 0, ""
    if o is None or h is None:
        return None, (
            "ancla de eventos del predecesor incompleta: "
            "eventos_byte_offset/eventos_prefix_sha256 no están ambos presentes "
            "(NK1.3 r.1-bis, fail-closed)"
        )
    if cid is None:
        # Prefijo de eventos confirmado SIN commit event: sólo es legítimo si el prefijo
        # es VACÍO (nada histórico que excluir); con `O > 0` el ancla está rota.
        if o == 0:
            return 0, ""
        return None, (
            "prefijo de eventos confirmado sin `evento_confirmado_id` (ancla incompleta, "
            "fail-closed, NK1.3)"
        )
    if o > len(e_bytes):
        return None, f"O del predecesor={o} > len(E)={len(e_bytes)} (fail-closed, NK7.2)"
    if o > 0 and e_bytes[o - 1 : o] != b"\n":
        return None, "O del predecesor no es un boundary de registro (fail-closed, NK7.2)"
    if hashlib.sha256(e_bytes[:o]).hexdigest() != h:
        return None, (
            "prefijo pre-commit del predecesor alterado: sha256(E[0:O]) != "
            "eventos_prefix_sha256 (H mismatch, fail-closed, NK1.3)"
        )
    fin = e_bytes.find(b"\n", o)
    if fin == -1:
        # No hay registro en O. Si `CID` está DENTRO del prefijo `[0:O]` es el ancla
        # sintética de W5 (`CID` = último evento del prefijo, sin `C` en O): la
        # historia confirmada es exactamente `[0:O]`. Si no, el commit event del
        # predecesor falta: fail-closed (no se degrada a `[0:O]`).
        if _id_esta_en_prefijo(e_bytes[:o], cid):
            return o, ""
        return None, "el commit event del predecesor no está en O (falta C, fail-closed)"
    linea = e_bytes[o : fin + 1]
    try:
        crudo = json.loads(linea.decode("utf-8"))
        evento = Evento.model_validate(crudo)
    except (json.JSONDecodeError, UnicodeDecodeError, ValidationError):
        return None, "el registro en O del predecesor no valida como Evento (fail-closed)"
    if evento.id != cid:
        # El registro en O no es el commit del predecesor. Si `CID` vive en el prefijo
        # es el ancla sintética de W5: la cola nueva empieza en O. Si no, el commit
        # event fue sustituido/falta: fail-closed.
        if _id_esta_en_prefijo(e_bytes[:o], cid):
            return o, ""
        return None, (
            "el registro en O no es el commit event del predecesor (CID ausente en el "
            "prefijo; fail-closed, NK1.3)"
        )
    from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado

    resultado = verificar_commit_event_confirmado(_representacion_a_estado(rep), e_bytes)
    if not resultado.ok or resultado.commit_end is None:
        return None, (
            f"ancla de commit del predecesor ROTA: {resultado.motivo} (fail-closed, NK1.3)"
        )
    return resultado.commit_end, ""


def _id_esta_en_prefijo(prefijo: bytes, cid: str) -> bool:
    """¿El evento `cid` vive DENTRO del prefijo pre-commit `[0:O]`? (sólo test/sintético)."""
    for linea in _lineas_fisicas_e(prefijo):
        try:
            crudo = json.loads(linea.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(crudo, dict) and str(crudo.get("id")) == cid:
            return True
    return False


def _ids_reclamados_actual(u: TurnoPendiente) -> set[str]:
    """`id`s de evento reclamados por ESTA unidad: sus `EVENT_BACKED` `APPLIED`.

    La historia confirmada por el predecesor NO se reclama aquí: queda excluida del
    tramo analizado por ``_confirmed_history_end`` (NK7.2). Mezclarla contaminaría el
    ownership de la unidad actual.
    """
    reclamados: set[str] = set()
    for efecto in efectos_de(u):
        if efecto.clase != "EVENT_BACKED":
            continue
        if efecto.estado != Clasificacion.APPLIED.value:
            continue
        prueba = efecto.prueba
        if not isinstance(prueba, PruebaEvento):
            continue
        for ev in prueba.eventos:
            reclamados.add(ev.id)
    return reclamados


# --------------------------------------------------------------------------- #
# NK9.5 — recomposición determinista del TARGET
# --------------------------------------------------------------------------- #


def _leer_m_predecesor(raiz: Path, campaña_id: str) -> EstadoPartida | None:
    ruta = _ruta_campaña(raiz, campaña_id) / FICHERO_ESTADO
    if not ruta.is_file():
        return None
    return EstadoPartida.model_validate_json(ruta.read_text(encoding="utf-8"))


def derivar_ejes_vivos(
    u: TurnoPendiente,
    raiz: Path,
    *,
    personaje_seleccionado: str | None = None,
    combate_activo_personaje: str | None = None,
    fichas: list[str] | None = None,
) -> tuple[FaseActual, str | None]:
    """Deriva `(fase_actual, personaje_activo_id)` (NK9.6; R3 W7) — determinista.

    `fase_actual` ∈ `{COMBATE, EXPLORACION}` (R1-05 no materializa el resto).
    `personaje_activo_id` por precedencia: (1) `personaje_seleccionado` explícito de la
    operación APPLIED de la unidad — **máxima precedencia** (R3 W7); (2) combate activo;
    (3) copia probada del predecesor (`U.prueba_manifest.representacion`); (4) única
    ficha; (5) `None`. **Nunca** se lee el `M` vivo ni heurísticas de `mtime`.

    La selección explícita solo se acepta si pertenece a `fichas` de la campaña cuando la
    lista se aporta; si no, `ErrorTargetIncoherente` (fail-closed, R3-A4). El llamador
    aporta los observables (selección, combate activo, fichas) porque W5 **no** lee dominio
    vivo por caminos no enumerados; los tests y el coordinador los pasan.
    """
    fase = FaseActual.COMBATE if combate_activo_personaje is not None else FaseActual.EXPLORACION
    if personaje_seleccionado is not None:
        if fichas is not None and personaje_seleccionado not in fichas:
            raise ErrorTargetIncoherente(
                f"personaje_seleccionado {personaje_seleccionado!r} no pertenece a las fichas "
                f"de la campaña (fail-closed, R3-A4)"
            )
        return fase, personaje_seleccionado
    if combate_activo_personaje is not None:
        return fase, combate_activo_personaje
    pm = u.prueba_manifest
    if pm.existia and pm.representacion is not None:
        previo = pm.representacion.personaje_activo_id
        if previo is not None and (fichas is None or previo in fichas):
            return fase, previo
    if fichas is not None and len(fichas) == 1:
        return fase, fichas[0]
    return fase, None


def escena_target(u: TurnoPendiente, *, escena_predecesora: str) -> str:
    """`escena_target` (NK9.5): la subop `escena.transicionar` APPLIED de MAYOR `effect_seq`.

    Sin subops APPLIED ⇒ escena del predecesor. Una subop trailing `NOT_APPLIED` **no**
    cambia la escena; una `UNDECIDABLE` relevante bloquea el commit (la bloquea
    `PREPARE_LEGAL` antes de llegar aquí).
    """
    aplicadas = _subops_escena_applied(u)
    if not aplicadas:
        return escena_predecesora
    mayor = max(aplicadas, key=lambda s: s.efecto.effect_seq if s.efecto else 0)
    return str(mayor.efecto.escena_destino_normalizada) if mayor.efecto else escena_predecesora


def _subops_escena_applied(u: TurnoPendiente) -> list[Any]:
    """Subops `escena.transicionar` APPLIED con destino normalizado (orden único)."""
    return [
        s
        for s in u.suboperaciones
        if s.nombre == "escena.transicionar"
        and s.efecto is not None
        and s.efecto.estado == Clasificacion.APPLIED.value
        and s.efecto.escena_destino_normalizada is not None
    ]


def capitulo_target(u: TurnoPendiente, *, capitulo_predecesor: str) -> str:
    """`capitulo_target` (M1.2): capítulo del **MISMO** efecto APPLIED elegido para escena.

    Deriva de `_subops_escena_applied` (mismo orden que `escena_target`), nunca de una
    resolución independiente. Sin subops APPLIED ⇒ capítulo del predecesor.
    """
    aplicadas = _subops_escena_applied(u)
    if not aplicadas:
        return capitulo_predecesor
    mayor = max(aplicadas, key=lambda s: s.efecto.effect_seq if s.efecto else 0)
    if mayor.efecto is None or mayor.efecto.capitulo_destino_normalizada is None:
        # Efecto sin capítulo: no se fabrica; M1.6 lo tratará como UNKNOWN/no-current.
        return ""
    return str(mayor.efecto.capitulo_destino_normalizada)


def recomponer_target(
    u: TurnoPendiente,
    raiz: Path,
    *,
    commit_id: str,
    eventos_byte_offset: int | None = None,
    eventos_prefix_sha256: str | None = None,
    personaje_seleccionado: str | None = None,
    combate_activo_personaje: str | None = None,
    fichas: list[str] | None = None,
) -> TargetRecompuesto:
    """Recompone el `TARGET` = `EstadoPartida` v2 COMPLETO (NK9.5), UNA vez.

    Los 15 campos del esquema se fijan deterministamente:

    - `id`: `M.id` si `M` existe (no cambia de unidad en unidad); si no,
      `manifest_bootstrap_id(c, tx)`.
    - `turno`: `turno_base + (1 si NORMAL else 0)`.
    - `sesion_bytes_confirmados`/`sesion_prefix_sha256`: la frontera OBJETIVO del fold
      (NK7.4), dueño único.
    - `narrativa_bytes_confirmados`/`narrativa_prefix_sha256`: frontera física **final**
      de `N` (recomputada del prefijo real, C-2).
    - `eventos_byte_offset`/`eventos_prefix_sha256`: **prefijo PRE-COMMIT** (C-1). El
      llamador puede aportarlos ya medidos (`eventos_byte_offset`) —por ejemplo,
      recomputando el `TARGET` **después** del commit, cuando el prefijo pre-commit
      ya no es `len(E)`—; si no, se miden de `E` (situación normal de PREPARE).
    - `evento_confirmado_id`: `commit_id` (derivado ANTES de recomponer, SK-15).
    - `escena_actual`: `escena_target`.
    - `fase_actual`/`personaje_activo_id`: ejes vivos (NK9.6).

    **Coherencia offset/huella OBLIGATORIA (C-2).** Toda posición load-bearing que haya
    avanzado lleva **su** huella final, recomputada del prefijo físico; nunca la heredada
    del predecesor.

    Raises:
        ErrorTargetIncoherente: el offset y la huella no casan por construcción.
    """
    m_previo = _leer_m_predecesor(raiz, u.campaña_id)
    if m_previo is None:
        m_id = manifest_bootstrap_id(u.campaña_id, u.turno_tx_id)
        escena_previa = ""
        capitulo_previo = ""
        turno_previo = 0
    else:
        m_id = m_previo.id
        escena_previa = m_previo.escena_actual
        capitulo_previo = m_previo.capitulo_id
        turno_previo = m_previo.turno
    del turno_previo  # el turno destino es función de (turno_base, tipo), no del M vivo

    # `S` objetivo: dueño único = fold de los APPLIED (NK7.4).
    objetivo = frontier_objetivo_esperado(u)
    if objetivo is None:
        raise ErrorTargetIncoherente(
            "el fold objetivo es None en el COMMIT: frontera objetivo no materializada "
            "(NK7.4/NK7.1)"
        )
    sesion_id = objetivo.session_id
    sesion_bytes = objetivo.byte_offset
    sesion_sha = _huella_fisica_sesion(raiz, sesion_id, sesion_bytes)

    # `N`: frontera física FINAL (C-2), recomputada del prefijo real.
    ruta_n = _ruta_narrativa(raiz, u.campaña_id)
    narrativa_bytes = _longitud_o_vacio(ruta_n)
    narrativa_sha = hashlib.sha256(_bytes_o_vacio(ruta_n)[:narrativa_bytes]).hexdigest()

    # `E`: prefijo PRE-COMMIT (C-1). Si el llamador trae la medida (recomputación
    # POSTERIOR al commit, cuando el prefijo pre-commit ya no es `len(E)`), se respeta;
    # si no, se mide AHORA (PREPARE).
    ruta_e = _ruta_eventos(raiz, u.campaña_id)
    if eventos_byte_offset is None or eventos_prefix_sha256 is None:
        medida = medir_prefijo_precommit(ruta_e)
        o_final = medida.offset
        h_final = medida.sha256
    else:
        o_final = eventos_byte_offset
        h_final = eventos_prefix_sha256
        datos_e = _bytes_o_vacio(ruta_e)
        if o_final > len(datos_e) or hashlib.sha256(datos_e[:o_final]).hexdigest() != h_final:
            raise ErrorTargetIncoherente(
                "el offset/huella pre-commit aportados no casan con los bytes físicos de E (C-1)"
            )

    fase, personaje = derivar_ejes_vivos(
        u,
        raiz,
        personaje_seleccionado=personaje_seleccionado,
        combate_activo_personaje=combate_activo_personaje,
        fichas=fichas,
    )
    turno_destino = u.turno_base + (1 if str(u.tipo_unidad) == "NORMAL" else 0)
    # M1.2: escena y capítulo del MISMO efecto APPLIED; M1.6: nunca escena≠"" con
    # capítulo UNKNOWN.
    escena_nueva = escena_target(u, escena_predecesora=escena_previa)
    capitulo_nuevo = capitulo_target(u, capitulo_predecesor=capitulo_previo)
    if escena_nueva != "" and capitulo_nuevo == "":
        raise ErrorTargetIncoherente(
            "el TARGET tendría escena destino y capítulo UNKNOWN: par incoherente (M1.6)"
        )
    estado = EstadoPartida(
        id=m_id,
        campaña_id=u.campaña_id,
        personaje_activo_id=personaje,
        fase_actual=fase,
        escena_actual=escena_nueva,
        capitulo_id=capitulo_nuevo,
        turno=turno_destino,
        sesion_id=sesion_id,
        sesion_bytes_confirmados=sesion_bytes,
        sesion_prefix_sha256=sesion_sha,
        evento_confirmado_id=commit_id,
        eventos_byte_offset=o_final,
        eventos_prefix_sha256=h_final,
        narrativa_bytes_confirmados=narrativa_bytes,
        narrativa_prefix_sha256=narrativa_sha,
        version_schema=3,
    )
    sha = hashlib.sha256(_serializar_estado(estado).encode("utf-8")).hexdigest()
    return TargetRecompuesto(
        estado=estado,
        sha256=sha,
        eventos_byte_offset=o_final,
        eventos_prefix_sha256=h_final,
    )


def _huella_fisica_sesion(raiz: Path, sesion_id: str, byte_offset: int) -> str:
    """`sha256(bytes(S)[0:byte_offset])` del stream objetivo (C-2).

    El offset viene del fold (W3); la huella se recomputa del **prefijo físico real**.
    Si el stream no tiene esos bytes ⇒ `ErrorTargetIncoherente` (no se sella un `M` que
    viole su propio validador).
    """
    ruta = _ruta_sesion(raiz, sesion_id)
    datos = _bytes_o_vacio(ruta)
    if byte_offset > len(datos):
        raise ErrorTargetIncoherente(
            f"sesion_bytes_confirmados={byte_offset} > len(S)={len(datos)} para {sesion_id!r} (C-2)"
        )
    return hashlib.sha256(datos[:byte_offset]).hexdigest()


def _bytes_o_vacio(ruta: Path) -> bytes:
    return ruta.read_bytes() if ruta.exists() else b""


def _longitud_o_vacio(ruta: Path) -> int:
    try:
        return longitud_fisica(ruta, ausencia_es_vacio=True)
    except ErrorLongitudFisica as exc:  # pragma: no cover - contrato de N
        raise ErrorTargetIncoherente(f"no se puede medir N: {exc}") from exc


def _serializar_estado(estado: EstadoPartida) -> str:
    """Serializador canónico de `M` = el del conmutador (`model_dump_json(indent=2)`)."""
    return estado.model_dump_json(indent=2)


# --------------------------------------------------------------------------- #
# NK9.3 — commit event canónico (construcción UNA SOLA VEZ)
# --------------------------------------------------------------------------- #


def construir_commit_event(
    u: TurnoPendiente,
    target: EstadoPartida,
    *,
    timestamp: str,
) -> Evento:
    """Construye el `commit_event` canónico (NK9.3 paso 2), con `id`/`timestamp` sellados.

    - `id := commit_event_id(campaña_id, turno_tx_id)` (función pura, NK1.10).
    - `tipo` = tabla de NK1.10 según `U.tipo_unidad`.
    - `tool == "turno.confirmar"` exactamente.
    - `datos` = el `TARGET` canónico completo (todos los campos del `EstadoPartida` v2)
      **más** `campaña_id`/`turno_tx_id` (liga el `id` al `datos`) y las fronteras portantes.
    - `version_schema == 1` (el del esquema `Evento`).

    El `timestamp` se **recibe** sellado (nunca se genera aquí con `now()`): el reintento
    lee el evento persistido en `U.commit_event`, no lo reconstruye (NK9.3).
    """
    datos: dict[str, Any] = json.loads(target.model_dump_json())
    datos["campaña_id"] = u.campaña_id
    datos["turno_tx_id"] = u.turno_tx_id
    datos["fronteras"] = {
        "sesion": {
            "byte_offset": target.sesion_bytes_confirmados,
            "prefix_sha256": target.sesion_prefix_sha256,
        },
        "eventos": {
            "byte_offset": target.eventos_byte_offset,
            "prefix_sha256": target.eventos_prefix_sha256,
        },
        "narrativa": {
            "byte_offset": target.narrativa_bytes_confirmados,
            "prefix_sha256": target.narrativa_prefix_sha256,
        },
    }
    return Evento(
        id=commit_event_id(u.campaña_id, u.turno_tx_id),
        timestamp=timestamp,
        tipo=TIPO_COMMIT_POR_CLASE[str(u.tipo_unidad)],
        actor="coordinador",
        objetivo=None,
        tool=TOOL_COMMIT,
        datos=datos,
        motivo="commit de la unidad (R1-05)",
        version_schema=1,
    )


def sha256_target(target: EstadoPartida) -> str:
    """`sha256(TARGET_json)` con el serializador canónico del conmutador (NK9.3 paso 3)."""
    return hashlib.sha256(_serializar_estado(target).encode("utf-8")).hexdigest()


def commit_event_orden(u: TurnoPendiente) -> int:
    """`commit_event_orden := len(suboperaciones) - 1` si hay subops, else `0` (NK1.4)."""
    if u.suboperaciones:
        return len(u.suboperaciones) - 1
    return 0


# --------------------------------------------------------------------------- #
# NK9.4 — preflight (clasificación pura)
# --------------------------------------------------------------------------- #


def es_clase_b(u: TurnoPendiente) -> bool:
    """`U` es `CLASE-B` ⇔ las tres claves de preparación están presentes (K1.3)."""
    return all(clave in u.model_fields_set for clave in CLAVES_PREPARACION)


def commit_event_de(u: TurnoPendiente) -> Evento:
    """El `commit_event` persistido en `U`, decodificado (o error si no hay)."""
    if u.commit_event is None:
        raise ErrorCommit("U.commit_event ausente: no es CLASE-B (NK9.4)")
    return Evento.model_validate(u.commit_event)


def _ids_en_e(ruta_e: Path) -> set[str]:
    ids, _ = ids_eventos_fisicos(ruta_e)
    return {i for i in ids if i}


def _m_igual_a_target(m: EstadoPartida | None, target: EstadoPartida) -> bool:
    """Igualdad de CAMPOS (TODOS los campos canónicos) entre `M` y `TARGET` (NK9.4)."""
    if m is None:
        return False
    return m.model_dump() == target.model_dump()


def _m_es_predecesor(u: TurnoPendiente, m: EstadoPartida | None, raiz: Path) -> bool:
    """`M == predecesor` decidido por `U.prueba_manifest` (NK9.4).

    `prueba_manifest.existia == false` ⇒ `M` NO existe (sólo bootstrap). Si existe, se
    exige `sha256(M) == prueba.sha256`, los campos de `representacion` y los bindings
    de campaña/turno/frontera de sesión.
    """
    pm = u.prueba_manifest
    if not pm.existia:
        return m is None
    if m is None or pm.representacion is None:
        return False
    ruta_m = _ruta_campaña(raiz, u.campaña_id) / FICHERO_ESTADO
    sha_actual = hashlib.sha256(ruta_m.read_bytes()).hexdigest()
    if sha_actual != pm.sha256:
        return False
    rep = pm.representacion
    if rep.campaña_id != u.campaña_id or rep.turno != u.turno_base:
        return False
    campos = (
        (m.id, rep.id),
        (m.campaña_id, rep.campaña_id),
        (m.turno, rep.turno),
        (m.sesion_id, rep.sesion_id),
        (m.escena_actual, rep.escena_actual),
        (str(m.fase_actual), rep.fase_actual),
        (m.personaje_activo_id, rep.personaje_activo_id),
        (m.sesion_bytes_confirmados, rep.sesion_bytes_confirmados),
        (m.sesion_prefix_sha256, rep.sesion_prefix_sha256),
        (m.narrativa_bytes_confirmados, rep.narrativa_bytes_confirmados),
        (m.narrativa_prefix_sha256, rep.narrativa_prefix_sha256),
        (m.evento_confirmado_id, rep.evento_confirmado_id),
        (m.eventos_byte_offset, rep.eventos_byte_offset),
        (m.eventos_prefix_sha256, rep.eventos_prefix_sha256),
        (m.version_schema, rep.version_schema),
    )
    if any(a != b for a, b in campos):
        return False
    pre = u.sesion_predecesora_frontier
    return not (
        pre is not None
        and rep.sesion_bytes_confirmados is not None
        and pre.byte_offset != rep.sesion_bytes_confirmados
    )


def preflight_commit(
    u: TurnoPendiente,
    raiz: Path,
    *,
    target: EstadoPartida,
    commit_event: Evento,
) -> Preflight:
    """`preflight_commit` (NK9.4): `PREDECESSOR | COMMIT_PENDIENTE | TARGET | INVALID`.

    **Precondición:** `U` es `CLASE-B` (una `CLASE-A` no entra: se recupera por NK8.3).
    La decisión es **pura** sobre `U` + `M` + bytes físicos de `E`:

    - `PREDECESSOR`: `M == predecesor` (por `prueba_manifest`) ∧ `C.id ∉ E`.
    - `COMMIT_PENDIENTE`: `M == TARGET` (campos) ∧ `C.id ∉ E` ∧ `E` termina EXACTAMENTE en
      `O` ∧ `sha256(E[0:O]) == H`.
    - `TARGET`: `M == TARGET` (campos) ∧ `sha256(TARGET) == commit_target_sha256` ∧
      `verificar_commit_event_confirmado(M, E)` ∧ `E[C.id] === U.commit_event` (byte a
      byte) ∧ fronteras físicas confirmadas.
    - `INVALID`: ninguna de las anteriores, o cualquier comprobación de integridad falla.

    **`len(E)` NO se compara con `O`** salvo en `COMMIT_PENDIENTE`: tras el commit,
    `len(E) >= O + len(C)` más, si existe, la cola legítima de una `U` posterior.
    """
    if not es_clase_b(u):
        return Preflight.INVALID

    # Carga canónica del commit (g-bis): un CLASE-B con evento aleatorio NO pasa.
    if u.commit_event is None or u.commit_target_sha256 is None:
        return Preflight.INVALID
    try:
        evento = commit_event_de(u)
    except Exception:
        return Preflight.INVALID
    if not _carga_canonica(u, evento, target):
        return Preflight.INVALID

    ruta_e = _ruta_eventos(raiz, u.campaña_id)
    ids = _ids_en_e(ruta_e)
    o = target.eventos_byte_offset
    h = target.eventos_prefix_sha256
    m = _leer_m_predecesor(raiz, u.campaña_id)

    if _m_igual_a_target(m, target) and evento.id in ids:
        # TARGET: el commit físico YA está demostrado.
        if sha256_target(target) != u.commit_target_sha256:
            return Preflight.INVALID
        if not _ancla_ok(m, ruta_e):
            return Preflight.INVALID
        if not _evento_byte_a_byte(u, ruta_e, evento):
            return Preflight.INVALID
        if not _fronteras_fisicas_ok(u, target, raiz):
            return Preflight.INVALID
        if u.commit_event_orden != commit_event_orden(u):
            return Preflight.INVALID
        return Preflight.TARGET

    if evento.id not in ids:
        # El commit event aún no está en E.
        if _m_es_predecesor(u, m, raiz):
            return Preflight.PREDECESSOR
        if _m_igual_a_target(m, target):
            datos = _bytes_o_vacio(ruta_e)
            if len(datos) != o:
                return Preflight.INVALID
            if hashlib.sha256(datos[:o]).hexdigest() != h:
                return Preflight.INVALID
            return Preflight.COMMIT_PENDIENTE
        return Preflight.INVALID

    # `C.id ∈ E` pero `M` no es TARGET ⇒ integridad (NK9.7).
    return Preflight.INVALID


def _carga_canonica(u: TurnoPendiente, evento: Evento, target: EstadoPartida) -> bool:
    """Carga canónica del commit persistido (NK9.4 «carga canónica», g-bis).

    Comprueba `id` (UUID5), `tipo` (tabla NK1.10), `tool`, `version_schema`, que `datos`
    contenga el `TARGET` canónico completo y los bindings de campaña/`turno_tx_id`.
    """
    if evento.id != commit_event_id(u.campaña_id, u.turno_tx_id):
        return False
    if evento.tipo != TIPO_COMMIT_POR_CLASE[str(u.tipo_unidad)]:
        return False
    if evento.tool != TOOL_COMMIT:
        return False
    if evento.version_schema != 1:
        return False
    datos = evento.datos
    if datos.get("campaña_id") != u.campaña_id:
        return False
    if datos.get("turno_tx_id") != u.turno_tx_id:
        return False
    return _datos_iguales_a_target(datos, target)


def _datos_iguales_a_target(datos: dict[str, Any], target: EstadoPartida) -> bool:
    """`datos` contiene un `EstadoPartida` v2 igual campo a campo al `TARGET` (paso 7)."""
    from dm_agent.estado.ancla_commit import CAMPOS_ESTADO_PARTIDA

    m_dump = target.model_dump()
    for campo in CAMPOS_ESTADO_PARTIDA:
        if campo not in datos or datos[campo] != m_dump[campo]:
            return False
    return True


def _ancla_ok(m: EstadoPartida | None, ruta_e: Path) -> bool:
    """`verificar_commit_event_confirmado(M, E)` (W3) sobre bytes físicos."""
    if m is None:
        return False
    from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado

    return verificar_commit_event_confirmado(m, _bytes_o_vacio(ruta_e)).ok


def _evento_byte_a_byte(u: TurnoPendiente, ruta_e: Path, evento: Evento) -> bool:
    """`E[C.id] === U.commit_event` byte a byte (binding fuerte mientras `U` existe)."""
    if u.commit_event is None:
        return False
    datos = _bytes_o_vacio(ruta_e)
    # La representación canónica de `E` es `model_dump_json()` de `Evento`.
    esperado = Evento.model_validate(u.commit_event).model_dump_json().encode("utf-8")
    for linea in _lineas_fisicas_e(datos):
        try:
            crudo = json.loads(linea.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(crudo, dict) and crudo.get("id") == evento.id:
            return linea.rstrip(b"\n") == esperado
    return False


def _fronteras_fisicas_ok(u: TurnoPendiente, target: EstadoPartida, raiz: Path) -> bool:
    """Fronteras físicas confirmadas del `TARGET` (NK9.4 rama TARGET).

    - `len(S) == sesion_bytes_confirmados` y su huella;
    - `len(N) == narrativa_bytes_confirmados` y su huella;
    - `sha256(E[0:eventos_byte_offset]) == eventos_prefix_sha256`;
    - `U.sesion_objetivo_frontier == frontier_objetivo_esperado(U)` (N20).
    """
    if target.sesion_id is None:
        return False
    ruta_s = _ruta_sesion(raiz, target.sesion_id)
    datos_s = _bytes_o_vacio(ruta_s)
    if target.sesion_bytes_confirmados is None or len(datos_s) != target.sesion_bytes_confirmados:
        return False
    if hashlib.sha256(datos_s[: target.sesion_bytes_confirmados]).hexdigest() != (
        target.sesion_prefix_sha256
    ):
        return False
    ruta_n = _ruta_narrativa(raiz, u.campaña_id)
    datos_n = _bytes_o_vacio(ruta_n)
    if target.narrativa_bytes_confirmados is None or len(datos_n) != (
        target.narrativa_bytes_confirmados
    ):
        return False
    if hashlib.sha256(datos_n[: target.narrativa_bytes_confirmados]).hexdigest() != (
        target.narrativa_prefix_sha256
    ):
        return False
    ruta_e = _ruta_eventos(raiz, u.campaña_id)
    datos_e = _bytes_o_vacio(ruta_e)
    if target.eventos_byte_offset is None or target.eventos_byte_offset > len(datos_e):
        return False
    if hashlib.sha256(datos_e[: target.eventos_byte_offset]).hexdigest() != (
        target.eventos_prefix_sha256
    ):
        return False
    esperado = frontier_objetivo_esperado(u)
    actual = u.sesion_objetivo_frontier
    if esperado is None or actual is None:
        return False
    return (
        actual.session_id == esperado.session_id
        and actual.byte_offset == esperado.byte_offset
        and actual.sha256_cabecera == esperado.sha256_cabecera
    )


# --------------------------------------------------------------------------- #
# NK9.2 — gate de completitud (PREPARE_LEGAL)
# --------------------------------------------------------------------------- #


def gate_completitud(u: TurnoPendiente) -> tuple[bool, str]:
    """`PREPARE_LEGAL(U)` — condiciones (A) y (B) (NK6.4).

    (A) `fase_ejecucion == COMPLETA` (condición DURA e independiente).
    (B) TODOS los efectos inscritos están `APPLIED` (la re-adjudicación física la hace
    el orquestador con W3 antes de llegar aquí; aquí se comprueba el estado durable).

    La completitud **no** se infiere de `len(efectos)` ni de `effects_enrolled`.

    **Nota (K-C2):** este gate NO comprueba la condición **(C)** `validar_U` de NK6.4;
    esa la aplica ``validar_u_gate`` / ``verificar_gates_precommit``. ``PREPARE_LEGAL``
    completo es (A)∧(B)∧(C)∧(D) — ver ``verificar_gates_precommit``.
    """
    if str(u.fase_ejecucion) != FaseEjecucion.COMPLETA.value:
        return False, f"fase_ejecucion={u.fase_ejecucion} != COMPLETA (NK6.4 A)"
    for efecto in efectos_de(u):
        if efecto.estado != Clasificacion.APPLIED.value:
            return False, (
                f"efecto effect_seq={efecto.effect_seq} en estado {efecto.estado!r} != "
                "APPLIED (NK6.4 B)"
            )
    return True, ""


def validar_u_gate(u: TurnoPendiente, campaña_id: str) -> tuple[bool, str]:
    """Condición **(C)** de `PREPARE_LEGAL` (NK6.4): `validar_U` ⇒ VÁLIDO/CLASE_A (K-C2).

    Delega en la autoridad **W3** ``validar_U`` (no se reimplementa ningún check: ni
    e-ter, ni roles de sesión, ni binding prueba↔sobre). Un resultado que no sea
    `CLASE_A`/`CLASE_B` ⇒ fail-closed: el COMMIT no se prepara (cero escrituras).

    Es la condición que cierra el defecto K-C2: un `U` cuya **forma** `validar_U`
    rechaza (p. ej. `NORMAL` `COMPLETA` sin el efecto de cierre `S.assistant`, NK12.2
    e-ter) no puede confirmarse, aunque `gate_completitud` dé `True` vacuamente.

    Args:
        u: la unidad pendiente (autoridad W4 vigente).
        campaña_id: la campaña resuelta (binding `U.campaña_id`).

    Returns:
        `(ok, motivo)`. `ok == False` ⇒ NO hay COMMIT (fail-closed).
    """
    from dm_agent.estado.validador_u import ContextoValidacion, validar_U

    resultado = validar_U(ContextoValidacion(campaña_id=campaña_id), u)
    if not resultado.ok:
        motivos = "; ".join(resultado.motivos[:3]) if resultado.motivos else "sin motivo"
        return False, f"validar_U INVALID (NK6.4 C/N2): {motivos}"
    return True, ""


def verificar_gates_precommit(
    u: TurnoPendiente, raiz: Path, *, campaña_id: str, o: int
) -> tuple[bool, str]:
    """Gates del COMMIT antes de cualquier despacho/mutación (NK6.4 C + NK9.2 4-bis).

    **Una sola autoridad del preflight W5**: la usan `preparar_commit` (camino nuevo) y
    `commit_unidad` (camino de recovery) para que recovery NO pueda llegar al mismo
    efecto final saltándose las condiciones.

    1. **(C)** `validar_U` (NK6.4 C/N2, K-C2) — la forma de `U` debe pasar la autoridad W3.
    2. **4-bis** `cobertura_contigua_eventos(U, raiz, o=O)` (NK9.2 4-bis/NK7.2, K-C1) —
       ninguna byte ni evento VÁLIDO no reclamado en el prefijo físico `E[0:O]`.

    Se ejecutan **en ese orden** (la forma de `U` gatea antes que la cobertura del disco,
    NK9.2 1-bis/2 antes de 4-bis). El fallo de cualquiera ⇒ `(False, motivo)` y el
    llamador debe abortar con **cero escrituras**.

    Args:
        u: la unidad pendiente.
        raiz: raíz del storage.
        campaña_id: la campaña resuelta.
        o: el offset `O` (inicio del commit event), ya medido.

    Returns:
        `(ok, motivo)`.
    """
    ok, motivo = validar_u_gate(u, campaña_id)
    if not ok:
        return False, motivo
    ok, motivo = cobertura_contigua_eventos(u, raiz, o=o)
    if not ok:
        return False, "COMMIT BLOQUEADO: " + motivo
    return True, ""


def resolver_target_para_preflight(
    u: TurnoPendiente,
    raiz: Path,
    *,
    commit_id: str,
    personaje_seleccionado: str | None = None,
    combate_activo_personaje: str | None = None,
    fichas: list[str] | None = None,
) -> TargetRecompuesto:
    """Resuelve el `TARGET` a clasificar en `preflight_commit` (NK9.4/NK9.5).

    El `TARGET` es **recomputable**, pero `eventos_byte_offset` es el offset de INICIO
    del commit event: tras el commit, `len(E)` incluye `C` y **no** es `O`. Por eso:

    - si `M` existe y `M.evento_confirmado_id == commit_id` (el commit YA ocurrió), el
      `TARGET` autoritativo **es `M`** (su `O`/`H` son los persistidos, y el ancla lo
      demuestra): se devuelve `M` tal cual;
    - si no (PREDECESSOR / COMMIT_PENDIENTE), se **recompone** el `TARGET` con
      `O := len(E)` medido ahora (pre-commit).
    """
    from dm_agent.esquemas.estado import EstadoPartida as _EP

    m = _leer_m_predecesor(raiz, u.campaña_id)
    if m is not None and m.evento_confirmado_id == commit_id:
        sha = hashlib.sha256(_serializar_estado(m).encode("utf-8")).hexdigest()
        return TargetRecompuesto(
            estado=m,
            sha256=sha,
            eventos_byte_offset=m.eventos_byte_offset or 0,
            eventos_prefix_sha256=m.eventos_prefix_sha256 or "",
        )
    del _EP
    return recomponer_target(
        u,
        raiz,
        commit_id=commit_id,
        personaje_seleccionado=personaje_seleccionado,
        combate_activo_personaje=combate_activo_personaje,
        fichas=fichas,
    )


__all__ = [
    "TOOL_COMMIT",
    "ErrorCoberturaNoContigua",
    "ErrorCommit",
    "ErrorPrepareIlegal",
    "ErrorTargetIncoherente",
    "MedidaPrefijo",
    "Preflight",
    "TargetRecompuesto",
    "cobertura_contigua_eventos",
    "commit_event_de",
    "commit_event_orden",
    "construir_commit_event",
    "derivar_ejes_vivos",
    "efectos_de",
    "es_clase_b",
    "escena_target",
    "gate_completitud",
    "ids_eventos_fisicos",
    "medir_prefijo_precommit",
    "preflight_commit",
    "recomponer_target",
    "resolver_target_para_preflight",
    "sha256_target",
    "validar_u_gate",
    "verificar_gates_precommit",
]
