"""`validar_U` — validación ejecutable de NK1-NK11 (W3, NK12).

`validar_U` **no es una autoridad**: no decide la recuperación, no prepara ni
despacha el commit, no fabrica pruebas ni fronteras. **Sólo rechaza** payloads no
conformes, devolviendo `CLASE_A`, `CLASE_B` o `INVALID(motivo)`.

**Regla núcleo (NK12.1):** toda salida de un productor durable canónico satisface
`validar_U`.

Es **puro**: recibe `U` (ya deserializado o su forma cruda) y un contexto de campaña
con hechos **ya resueltos** por W2b (la campaña de apertura de una sesión, los bytes
del objetivo si el llamador los aporta). No lee ni escribe disco.

La incompletitud **no** es `INVALID` (N25): `CLASE-A` con `fase_ejecucion != COMPLETA`
es un estado durable **válido y recuperable**. `INVALID` se reserva a las formas del
set CERRADO de NK12.5.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import (
    CLAVES_PREPARACION,
    TIPO_COMMIT_POR_CLASE,
    PruebaAppendReplayable,
    TurnoPendiente,
)
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.fronteras import (
    ErrorFrontera,
    frontier_objetivo_esperado,
)
from dm_agent.estado.rol_apendice import (
    ErrorRolApendice,
    RolApendice,
    tipo_registro_esperado,
)
from dm_agent.nucleo.identidad import NAMESPACE_R1_05, commit_event_id

#: Estados del enum productivo de efecto (NK1.5). Un valor fuera ⇒ INVALID.
ESTADOS_EFECTO_VALIDOS: frozenset[str] = frozenset(
    {"INTENT", "APPLIED", "NOT_APPLIED", "UNDECIDABLE"}
)

#: Tipos de commit admitidos por la tabla NK1.10 (g-bis).
_TIPOS_COMMIT = frozenset({"turno_confirmado", "sesion_activada", "estado_inicializado"})

#: Los tres tipos SIN rotación (NK7.1 regla 1).
_TIPOS_SIN_ROTACION = frozenset({"NORMAL", "TOOL", "CONTROL_CIERRE"})

#: `transition_kind` de un apéndice de sesión (observable estructural del rol).
#: El kernel no fija el literal exacto; se usa como señal de forma para el cierre
#: observable de NK3-ter, nunca como autoridad de contenido.
_MARCADORES_SESION = ("sesion", "user", "assistant", "tool_call", "tool_result")


class ClaseU:
    """Marcadores de clase de `U` (R1-05-K1.3)."""

    CLASE_A = "CLASE_A"
    CLASE_B = "CLASE_B"


@dataclass(frozen=True)
class ContextoValidacion:
    """Hechos **ya resueltos** que `validar_U` consume (W3 puro).

    - `campaña_id`: la campaña resuelta por el llamador (el directorio), contra la que
      se comprueba `U.campaña_id`.
    - `campañas_de_sesion`: mapa `sesion_id -> campaña de apertura` (`campaña_de_apertura`
      de W2b), para el binding de identidad de sesión (C20). Vacío ⇒ no se comprueba
      (el llamador debe aportarlo cuando aplique).
    - `bytes_objetivo`: bytes físicos del stream objetivo (opcional) para recomputar la
      huella del fold de forma independiente (NK7.4).
    """

    campaña_id: str
    campañas_de_sesion: Mapping[str, str | None] = field(default_factory=dict)
    bytes_objetivo: bytes | None = None


@dataclass(frozen=True)
class ResultadoU:
    """Veredicto de `validar_U` (NK12).

    `ok` ⇒ `clase` es `CLASE_A` o `CLASE_B`. `ok == False` ⇒ la lista `motivos` explica
    el primer fallo encontrado (fail-closed). No se usa una excepción genérica para
    representar `CLASE_A`/`CLASE_B`/`INVALID`: es un resultado con detalle.
    """

    ok: bool
    clase: str | None = None
    motivos: tuple[str, ...] = ()


def _efectos(u: TurnoPendiente) -> list[Any]:
    """Todos los `EfectoPersistido` de `U` (operaciones + suboperaciones)."""
    efectos = [op.efecto for op in u.operaciones if op.efecto is not None]
    efectos += [sub.efecto for sub in u.suboperaciones]
    return efectos


def _claves_presentes(u: TurnoPendiente) -> set[str]:
    """Claves de preparación presentes **explicitamente** en el payload (K1.3)."""
    return {clave for clave in CLAVES_PREPARACION if clave in u.model_fields_set}


def _create_backed_del_objetivo(u: TurnoPendiente) -> Any:
    """El `CREATE_BACKED` del objetivo dentro de `U`, o `None`."""
    for efecto in _efectos(u):
        if efecto.clase != "CREATE_BACKED":
            continue
        prueba = efecto.prueba
        if getattr(prueba, "id_esperado", None) == u.sesion_objetivo_id:
            return efecto
    return None


def _apéndices_replayable_sobre(u: TurnoPendiente, artefacto: str) -> list[Any]:
    """Efectos `APPEND_BACKED` REPLAYABLE inscritos sobre `artefacto`."""
    resultado = []
    for efecto in _efectos(u):
        if efecto.clase != "APPEND_BACKED":
            continue
        if not isinstance(efecto.prueba, PruebaAppendReplayable):
            continue
        if efecto.prueba.artefacto == artefacto:
            resultado.append(efecto)
    return resultado


def _validar_carga_commit(u: TurnoPendiente) -> list[str]:
    """g-bis: carga canónica del commit event persistido (NK12.2 g-bis).

    Sólo aplica si las tres claves están presentes (CLASE-B).
    """
    motivos: list[str] = []
    crudo = u.commit_event
    if not isinstance(crudo, dict):  # pragma: no cover - el schema lo garantiza
        return ["commit_event no es un objeto"]
    try:
        evento = Evento.model_validate(crudo)
    except ValidationError as exc:
        return [f"commit_event no valida como Evento: {exc}"]

    esperado = TIPO_COMMIT_POR_CLASE[str(u.tipo_unidad)]
    if evento.tipo != esperado:
        motivos.append(f"commit_event.tipo={evento.tipo!r} != {esperado!r} (NK1.10)")
    if evento.tool != "turno.confirmar":
        motivos.append(f"commit_event.tool={evento.tool!r} != 'turno.confirmar'")
    if evento.version_schema != 1:
        motivos.append(f"commit_event.version_schema={evento.version_schema} != 1")

    datos = evento.datos
    campaña = datos.get("campaña_id")
    turno_tx = datos.get("turno_tx_id")
    if not isinstance(campaña, str) or not isinstance(turno_tx, str):
        motivos.append("commit_event.datos sin campaña_id/turno_tx_id")
    else:
        if campaña != u.campaña_id:
            motivos.append("commit_event.datos.campaña_id != U.campaña_id")
        if turno_tx != u.turno_tx_id:
            motivos.append("commit_event.datos.turno_tx_id != U.turno_tx_id")
        if evento.id != commit_event_id(campaña, turno_tx):
            motivos.append("commit_event.id != uuid5(NAMESPACE_R1_05, ...:commit) (NK1.10)")
    if not isinstance(datos, dict):
        motivos.append("commit_event.datos no es un objeto")
    return motivos


def _validar_roles_sesion(u: TurnoPendiente, claves: set[str]) -> list[str]:
    """c-bis: roles de sesión por tipo × fase (NK7.1)."""
    motivos: list[str] = []
    tipo = str(u.tipo_unidad)
    pre_id = u.sesion_predecesora_id
    obj_id = u.sesion_objetivo_id
    pre_fr = u.sesion_predecesora_frontier
    obj_fr = u.sesion_objetivo_frontier

    if tipo in _TIPOS_SIN_ROTACION:
        if pre_id is None or obj_id is None:
            motivos.append("sin rotación exige predecesora y objetivo PRESENTES (NK7.1)")
        elif pre_id != obj_id:
            motivos.append("sin rotación exige sesion_objetivo_id == sesion_predecesora_id")
        if pre_fr is None or obj_fr is None:
            motivos.append("sin rotación exige ambas fronteras PRESENTES desde el BEGIN")
        elif pre_fr.session_id != obj_fr.session_id:
            motivos.append("sin rotación exige fronteras del MISMO stream")
        if pre_fr is not None and pre_fr.session_id != pre_id:
            motivos.append("sesion_predecesora_frontier.session_id != sesion_predecesora_id")
        if obj_fr is not None and obj_fr.session_id != obj_id:
            motivos.append("sesion_objetivo_frontier.session_id != sesion_objetivo_id")
        return motivos

    # Rotación: CONTROL_NUEVA / CONTROL_BOOTSTRAP
    if obj_id is None:
        motivos.append("rotación exige sesion_objetivo_id PRESENTE (planificado)")
    create = _create_backed_del_objetivo(u)
    create_aplicado = create is not None and create.estado == Clasificacion.APPLIED.value
    prepared = claves == set(CLAVES_PREPARACION)

    if tipo == "CONTROL_BOOTSTRAP":
        if pre_id is not None or pre_fr is not None:
            motivos.append("CONTROL_BOOTSTRAP exige predecesor AUSENTE/null (NK7.1 regla 5)")
    else:  # CONTROL_NUEVA
        if pre_id is None or pre_fr is None:
            motivos.append("CONTROL_NUEVA exige predecesora PRESENTE")
        if pre_id is not None and obj_id is not None and pre_id == obj_id:
            motivos.append("CONTROL_NUEVA exige predecesora != objetivo (rotación normal)")

    if not create_aplicado and obj_fr is not None:
        motivos.append(
            "frontera objetivo presente ANTES de la CREATE_BACKED APPLIED (NK7.1 regla 2)"
        )
    if create_aplicado:
        if obj_fr is None:
            motivos.append("desde la CREATE_BACKED APPLIED la frontera objetivo es OBLIGATORIA")
        elif obj_id is not None and obj_fr.session_id != obj_id:
            motivos.append("frontera objetivo no atada a sesion_objetivo_id")
    if prepared and obj_fr is None:
        motivos.append("PREPARED exige frontera objetivo OBLIGATORIA (NK7.1 regla 4)")
    return motivos


def _validar_ordinales_dominio(u: TurnoPendiente) -> list[str]:
    """f-bis: `operation_seq`/`subop_seq` contiguos, únicos y con `subop_id` derivado."""
    motivos: list[str] = []
    op_seqs = [op.operation_seq for op in u.operaciones]
    if op_seqs != list(range(len(op_seqs))):
        motivos.append(f"operation_seq no contiguo desde 0: {op_seqs}")
    sub_seqs = [sub.subop_seq for sub in u.suboperaciones]
    if sub_seqs != list(range(len(sub_seqs))):
        motivos.append(f"subop_seq no contiguo desde 0: {sub_seqs}")
    for sub in u.suboperaciones:
        esperado = f"{u.turno_tx_id}:{sub.subop_seq}"
        if sub.subop_id != esperado:
            motivos.append(f"subop_id={sub.subop_id!r} != '{esperado}'")
    return motivos


def _validar_binding_identidad(u: TurnoPendiente) -> list[str]:
    """f.4-bis: `subop_id`/`op_id` == `sobre.identidad` (N18)."""
    motivos: list[str] = []
    for sub in u.suboperaciones:
        if sub.efecto.replay_envelope.identidad != sub.subop_id:
            motivos.append(f"subop_id={sub.subop_id!r} != sobre.identidad (f.4-bis)")
    for op in u.operaciones:
        if op.efecto is not None and op.efecto.replay_envelope.identidad != op.op_id:
            motivos.append(f"op_id={op.op_id!r} != sobre.identidad (f.4-bis)")
    return motivos


def _validar_binding_prueba_sobre(u: TurnoPendiente) -> list[str]:
    """a-bis / f.3-bis: binding prueba↔sobre↔target (NK1.5-ter).

    Para `APPEND_BACKED` `REPLAYABLE` se comprueban las **igualdades por construcción**
    de NK1.6 (un solo autor de cada magnitud): `payload_destino == bytes_canonicos_hex`,
    `bytes_len == len(bytes)`, `payload_sha256 == sha256(bytes)` y
    `offset_final_esperado == offset_inicial + bytes_len`. Dos descripciones del mismo
    payload que discrepen ⇒ `INVALID` (nunca se elige una en silencio).
    """
    motivos: list[str] = []
    for efecto in _efectos(u):
        sobre = efecto.replay_envelope
        prueba = efecto.prueba
        if sobre.campaña_id != u.campaña_id:
            motivos.append("sobre.campaña_id != U.campaña_id (f.3-bis)")
        if sobre.turno_tx_id != u.turno_tx_id:
            motivos.append("sobre.turno_tx_id != U.turno_tx_id (f.3-bis)")
        if efecto.clase == "APPEND_BACKED":
            artefacto = getattr(prueba, "artefacto", None)
            if sobre.target_fisico != artefacto:
                motivos.append("APPEND: sobre.target_fisico != prueba.artefacto (C9)")
            if isinstance(prueba, PruebaAppendReplayable):
                motivos += _validar_bytes_append(prueba, sobre.payload_destino)
        elif efecto.clase == "CREATE_BACKED":
            if sobre.target_fisico != getattr(prueba, "ruta", None):
                motivos.append("CREATE: sobre.target_fisico != prueba.ruta (C10)")
    return motivos


def _validar_bytes_append(
    prueba: PruebaAppendReplayable,
    payload_destino: str | None,
) -> list[str]:
    """f.3-bis (FORMA A): las magnitudes derivadas de los bytes no pueden divergir (NK1.6).

    `bytes_canonicos_hex` es el ÚNICO autor de los bytes; `bytes_len`,
    `payload_sha256`, `offset_final_esperado` y `payload_destino` se derivan de él
    (NK1.5-ter regla 2: «prohibido persistir dos descripciones del mismo payload
    capaces de divergir»).
    """
    import hashlib

    motivos: list[str] = []
    try:
        bytes_canonicos = bytes.fromhex(prueba.bytes_canonicos_hex)
    except ValueError:
        return ["APPEND: bytes_canonicos_hex no es hex válido (NK1.6)"]
    if prueba.bytes_len != len(bytes_canonicos):
        motivos.append("APPEND: bytes_len != len(bytes_canonicos_hex) (f.3-bis)")
    if prueba.payload_sha256 != hashlib.sha256(bytes_canonicos).hexdigest():
        motivos.append("APPEND: payload_sha256 != sha256(bytes_canonicos_hex) (f.3-bis)")
    if payload_destino is None:
        motivos.append("APPEND REPLAYABLE sin payload_destino (NK1.7-bis)")
    else:
        try:
            bytes_payload = bytes.fromhex(payload_destino)
        except ValueError:
            motivos.append("APPEND: payload_destino no es hex válido (NK1.6)")
        else:
            if bytes_payload != bytes_canonicos:
                motivos.append(
                    "APPEND: payload_destino != bytes_canonicos_hex (dos autoridades de "
                    "bytes divergentes, f.3-bis)"
                )
    return motivos


def _validar_prepared(u: TurnoPendiente, claves: set[str]) -> list[str]:
    """e-bis.2: CLASE-B ⇒ fase COMPLETA y TODOS los efectos APPLIED (NK12.2 e-bis.2)."""
    if claves != set(CLAVES_PREPARACION):
        return []
    motivos: list[str] = []
    if str(u.fase_ejecucion) != "COMPLETA":
        motivos.append("CLASE-B con fase_ejecucion != COMPLETA (C14)")
    for efecto in _efectos(u):
        if efecto.estado != Clasificacion.APPLIED.value:
            motivos.append(f"CLASE-B con efecto en estado {efecto.estado!r} (C7)")
    return motivos


def _ruta_sesion(u: TurnoPendiente) -> str:
    """Ruta canónica de `S` para la unidad (layout real GLOBAL, NK1.5-ter).

    Una sesión resuelve a `sesiones/<sid>.jsonl`, hermana de `campañas/`, **nunca**
    anidada en la campaña. El `sid` objetivo es el de `U`.
    """
    sid = u.sesion_objetivo_id or u.sesion_predecesora_id or ""
    return f"sesiones/{sid}.jsonl"


def _roles_apéndices_sobre(u: TurnoPendiente, artefacto: str) -> list[RolApendice | None]:
    """Roles normativos (`tipo` de los bytes canónicos) de los appends sobre `artefacto`.

    Cada posición del resultado corresponde, en el ORDEN SEMÁNTICO `effect_seq`
    (NK1.5-bis-2, el único orden de efectos), a un `APPEND_BACKED` REPLAYABLE sobre
    el artefacto. Un rol no derivable queda como `None` (fail-closed: el llamador lo
    traduce a `INVALID`, nunca a un rol adivinado).
    """
    efectos = [e for e in _efectos(u) if e.clase == "APPEND_BACKED"]
    efectos.sort(key=lambda e: e.effect_seq)
    roles: list[RolApendice | None] = []
    for efecto in efectos:
        if not isinstance(efecto.prueba, PruebaAppendReplayable):
            continue
        if efecto.prueba.artefacto != artefacto:
            continue
        try:
            roles.append(tipo_registro_esperado(efecto))
        except ErrorRolApendice:
            roles.append(None)
    return roles


def _validar_cierre_observable(u: TurnoPendiente) -> list[str]:
    """e-ter: COMPLETA ⇒ el efecto de cierre exigido por NK3-ter está inscrito.

    Condiciones LITERALES de NK12.2 e-ter, por tipo:

    - `CONTROL_NUEVA`/`CONTROL_BOOTSTRAP`: la `CREATE_BACKED` del objetivo (clase de
      efecto distinta y `PruebaCreate.id_esperado == U.sesion_objetivo_id`);
    - `CONTROL_CIERRE`: al menos dos `APPEND_BACKED` sobre `N` (el kernel lo norma
      como condición de forma por ruta de artefacto);
    - `NORMAL`: existe un efecto `APPLIED` cuyo `prueba.artefacto`/`target` es `S` con
      `after_state_esperado` del rol **assistant**. El rol se deriva de los BYTES
      canónicos del append (`tipo == "assistant"`, NK11.4), **no** de una heurística
      de cardinalidad, del `writer_family`, del nombre de la operación ni de
      `transition_kind`;
    - `TOOL`: existe un efecto `APPLIED` cuyo append sobre `S` tiene rol
      **tool_result**.

    e-ter **no** exige un orden relativo ni el rol `user` para el cierre; NO se añaden
    requisitos que el kernel no escriba (p. ej. `assistant`+`assistant` no se rechaza
    por e-ter). Un append cuyo rol no es derivable (hex inválido, `payload_destino`
    contradictorio, registro no conforme, `tipo` fuera del vocabulario) ⇒ `INVALID`
    (fail-closed), nunca un rol adivinado.
    """
    if str(u.fase_ejecucion) != "COMPLETA":
        return []
    tipo = str(u.tipo_unidad)
    motivos: list[str] = []
    if tipo in ("CONTROL_NUEVA", "CONTROL_BOOTSTRAP"):
        if _create_backed_del_objetivo(u) is None:
            motivos.append(f"{tipo} COMPLETA sin la CREATE_BACKED del objetivo (e-ter)")
    elif tipo == "CONTROL_CIERRE":
        n_apends = len(_apéndices_replayable_sobre(u, _ruta_narrativa(u)))
        if n_apends < 2:
            motivos.append("CONTROL_CIERRE COMPLETA con menos de dos APPEND_BACKED sobre N (e-ter)")
    elif tipo in ("NORMAL", "TOOL"):
        rol_cierre: RolApendice = "assistant" if tipo == "NORMAL" else "tool_result"
        roles = _roles_apéndices_sobre(u, _ruta_sesion(u))
        if any(rol is None for rol in roles):
            motivos.append(
                f"{tipo} COMPLETA con un append sobre S cuyo rol no es derivable de sus "
                "bytes canónicos (e-ter, fail-closed)"
            )
        elif rol_cierre not in roles:
            motivos.append(
                f"{tipo} COMPLETA sin el efecto de cierre `{rol_cierre}` inscrito "
                "(ningún append sobre S con `tipo == "
                f"'{rol_cierre}'` en sus bytes canónicos; e-ter)"
            )
    return motivos


def _ruta_narrativa(u: TurnoPendiente) -> str:
    """Ruta canónica de `N` para la campaña (layout real, NK1.5-ter)."""
    return f"campañas/{u.campaña_id}/narrativa/entradas.jsonl"


def _validar_fold_objetivo(u: TurnoPendiente, ctx: ContextoValidacion) -> list[str]:
    """f-bis.2: `sesion_objetivo_frontier == frontier_objetivo_esperado(U)` (N20)."""
    try:
        esperado = frontier_objetivo_esperado(u, bytes_objetivo=ctx.bytes_objetivo)
    except ErrorFrontera as exc:
        return [f"fold objetivo no computable: {exc}"]
    actual = u.sesion_objetivo_frontier
    if esperado is None and actual is None:
        return []
    if esperado is None or actual is None:
        return ["sesion_objetivo_frontier no coincide con el fold (presencia, N20)"]
    motivos: list[str] = []
    if actual.session_id != esperado.session_id:
        motivos.append("fold objetivo: session_id divergente (N20)")
    if actual.ruta_relativa != esperado.ruta_relativa:
        motivos.append("fold objetivo: ruta_relativa divergente (N20)")
    if actual.byte_offset != esperado.byte_offset:
        motivos.append("fold objetivo: byte_offset obsoleto/divergente (C13)")
    if actual.sha256_cabecera != esperado.sha256_cabecera:
        motivos.append("fold objetivo: sha256_cabecera divergente (N20)")
    return motivos


def _validar_tool_plans(u: TurnoPendiente) -> list[str]:
    """f-quater: `tool_batch`/`tool_plans` coherentes (NK4.7-bis)."""
    motivos: list[str] = []
    batch = u.tool_batch
    invocaciones = {inv.invocation_id for inv in batch.invocaciones} if batch else set()
    if batch is not None:
        for inv in batch.invocaciones:
            esperado = _invocation_id(u.turno_tx_id, batch.batch_id, inv.ordinal)
            if inv.invocation_id != esperado:
                motivos.append(f"invocation_id={inv.invocation_id!r} != uuid5 esperado (f-quater)")
    planes_ord = [p.ordinal for p in u.tool_plans]
    if planes_ord != list(range(len(planes_ord))):
        motivos.append(f"tool_plans con ordinales no contiguos: {planes_ord}")
    vistos: set[str] = set()
    for plan in u.tool_plans:
        if plan.invocation_id in vistos:
            motivos.append(f"tool_plans con invocation_id duplicado: {plan.invocation_id!r}")
        vistos.add(plan.invocation_id)
        if batch is not None and plan.invocation_id not in invocaciones:
            motivos.append(f"plan referencia invocation_id inexistente: {plan.invocation_id!r}")
    return motivos


def _invocation_id(turno_tx_id: str, batch_id: str, ordinal: int) -> str:
    """`uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}")` (NK4.7-ter)."""
    import uuid

    return uuid.uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}").hex


def _validar_efectos_enum_y_contenedor(u: TurnoPendiente) -> list[str]:
    """f.1/f.2: contenedoras puras y estados del enum productivo (NK12.2 f)."""
    motivos: list[str] = []
    for op in u.operaciones:
        if op.efecto is None:
            continue
        if op.efecto.estado not in ESTADOS_EFECTO_VALIDOS:
            motivos.append(f"estado de efecto fuera del enum: {op.efecto.estado!r} (C5)")
    for sub in u.suboperaciones:
        if sub.efecto.estado not in ESTADOS_EFECTO_VALIDOS:
            motivos.append(f"estado de efecto fuera del enum: {sub.efecto.estado!r} (C5)")
    # Un mismo efecto (mismo effect_seq) en dos dueños ⇒ dos dueños (f.4/C8).
    seqs = [e.effect_seq for e in _efectos(u)]
    if len(seqs) != len(set(seqs)):
        motivos.append("efecto con dos dueños (effect_seq duplicado, C8)")
    return motivos


def _validar_version_y_campos(u: TurnoPendiente) -> list[str]:
    """a: versión, campos obligatorios y ausencia del booleano de completitud."""
    motivos: list[str] = []
    if u.version_schema != 1:
        motivos.append(f"version_schema={u.version_schema} no soportada (NK12.2 a)")
    return motivos


def _validar_campaña(u: TurnoPendiente, ctx: ContextoValidacion) -> list[str]:
    """c / f.3-bis: `campaña_id == campaña resuelta` y binding de sesión (C20)."""
    motivos: list[str] = []
    if u.campaña_id != ctx.campaña_id:
        motivos.append(f"U.campaña_id={u.campaña_id!r} != campaña resuelta {ctx.campaña_id!r}")
    for sid in (u.sesion_predecesora_id, u.sesion_objetivo_id):
        if sid is None:
            continue
        resuelta = ctx.campañas_de_sesion.get(sid)
        if sid in ctx.campañas_de_sesion and resuelta is not None and resuelta != u.campaña_id:
            motivos.append(f"sesión {sid!r} es de campaña {resuelta!r} != {u.campaña_id!r} (C20)")
    return motivos


def _validar_prueba_manifest_e_fronteras(u: TurnoPendiente) -> list[str]:
    """d / e / e-bis.1: coherencia prueba_manifest ↔ fronteras y offset⇔huella."""
    motivos: list[str] = []
    pm = u.prueba_manifest
    if pm.existia and pm.representacion is not None:
        rep = pm.representacion
        pre = u.sesion_predecesora_frontier
        if pre is not None:
            if pre.byte_offset != rep.sesion_bytes_confirmados:
                motivos.append("frontera predecesora no casa con prueba_manifest (e)")
            if pre.prefix_sha256 != rep.sesion_prefix_sha256:
                motivos.append("huella predecesora no casa con prueba_manifest (e)")
        ini = u.fronteras_iniciales
        if ini.narrativa_bytes != rep.narrativa_bytes_confirmados:
            motivos.append("narrativa_bytes no casa con prueba_manifest (e)")
    # fronteras_iniciales.sesion_predecesora == sesion_predecesora_frontier (K1.3-bis regla 2)
    ini_pre = u.fronteras_iniciales.sesion_predecesora
    pre = u.sesion_predecesora_frontier
    if (ini_pre is None) != (pre is None):
        motivos.append("fronteras_iniciales.sesion_predecesora no casa con su dueño (f-bis.2)")
    elif (
        ini_pre is not None
        and pre is not None
        and (ini_pre.session_id != pre.session_id or ini_pre.byte_offset != pre.byte_offset)
    ):
        motivos.append("fronteras_iniciales.sesion_predecesora divergente (f-bis.2)")
    # e-bis.1: offset⇔huella coherentes en la representación del manifest.
    if pm.existia and pm.representacion is not None:
        rep = pm.representacion
        pares = (
            (rep.sesion_bytes_confirmados, rep.sesion_prefix_sha256),
            (rep.narrativa_bytes_confirmados, rep.narrativa_prefix_sha256),
            (rep.eventos_byte_offset, rep.eventos_prefix_sha256),
        )
        for offset, huella in pares:
            if (offset is None) != (huella is None):
                motivos.append("prueba_manifest: offset entero ⇔ huella (e-bis.1)")
        if rep.evento_confirmado_id is not None and rep.eventos_byte_offset is None:
            motivos.append(
                "evento_confirmado_id sin eventos_byte_offset (ancla incompleta, e-bis.1)"
            )
    return motivos


def _validar_testigo(u: TurnoPendiente) -> list[str]:
    """NK1.4 / NK1.3-ter: `clasificacion_storage` obligatoria para las clases abortables.

    `TOOL`, `CONTROL_CIERRE` y `CONTROL_BOOTSTRAP` capturan el `TestigoStorage` en el
    BEGIN; su ausencia en esas clases ⇒ `INVALID`. Para `NORMAL`/`CONTROL_NUEVA` la
    ausencia es legal.
    """
    from dm_agent.esquemas.unidad import TIPOS_CON_TESTIGO

    if str(u.tipo_unidad) in TIPOS_CON_TESTIGO and u.clasificacion_storage is None:
        return [f"{u.tipo_unidad} exige TestigoStorage (NK1.4/NK1.3-ter), ausente"]
    return []


def validar_U(ctx: ContextoValidacion, u: TurnoPendiente | Mapping[str, Any]) -> ResultadoU:
    """Valida `U` contra los nueve checks de NK12.2 (NK12).

    Si `u` es un `Mapping` (payload crudo), se intenta deserializar a `TurnoPendiente`;
    un fallo de deserialización ⇒ `INVALID(motivo)` (schema corrupto, NK12.5). No se
    completan huecos desde la SPEC histórica ni se repara nada.

    Args:
        ctx: contexto con la campaña resuelta y hechos de sesión ya obtenidos por W2b.
        u: la unidad pendiente (deserializada o su forma cruda).

    Returns:
        `ResultadoU` con `CLASE_A`/`CLASE_B` o `INVALID(motivos)`.
    """
    if isinstance(u, Mapping):
        try:
            u = TurnoPendiente.model_validate(dict(u))
        except ValidationError as exc:
            return ResultadoU(False, None, (f"payload no deserializa como U: {exc}",))

    motivos: list[str] = []
    motivos += _validar_version_y_campos(u)
    motivos += _validar_campaña(u, ctx)
    if "ejecucion_completa" in u.model_fields_set:  # pragma: no cover - extra=forbid ya lo rechaza
        motivos.append("campo booleano de completitud presente (C16)")

    claves = _claves_presentes(u)
    motivos += _validar_roles_sesion(u, claves)
    motivos += _validar_prueba_manifest_e_fronteras(u)
    motivos += _validar_testigo(u)
    motivos += _validar_prepared(u, claves)
    motivos += _validar_cierre_observable(u)
    motivos += _validar_efectos_enum_y_contenedor(u)
    motivos += _validar_ordinales_dominio(u)
    motivos += _validar_binding_identidad(u)
    motivos += _validar_binding_prueba_sobre(u)
    motivos += _validar_fold_objetivo(u, ctx)
    motivos += _validar_tool_plans(u)

    if claves == set(CLAVES_PREPARACION):
        motivos += _validar_carga_commit(u)
        clase = ClaseU.CLASE_B
    else:
        clase = ClaseU.CLASE_A

    if motivos:
        return ResultadoU(False, None, tuple(motivos))
    return ResultadoU(True, clase)


def ejecucion_completa(u: TurnoPendiente) -> bool:
    """Completitud **derivada** de la unidad (NK3-bis): `fase_ejecucion == COMPLETA`.

    **No** se persiste un booleano; se deriva. Ningún consumidor lo lee de un campo.
    """
    return str(u.fase_ejecucion) == "COMPLETA"
