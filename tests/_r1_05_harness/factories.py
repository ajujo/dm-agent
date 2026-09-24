"""Fábricas de fixtures durables para los tests de W3 (sin productores, in-process).

Construyen objetos **válidos** (`TurnoPendiente`, efectos, pruebas, sobres) con la
menor forma que satisface los validadores de esquema de W1b, para que los tests de
W3 ejerciten la **lógica semántica** sin arrastrar ruido estructural.

No escribe en disco. Cada helper devuelve objetos pydantic independientes (no
comparte mutables entre casos).
"""

from __future__ import annotations

import hashlib
from typing import Any

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import (
    AfterStateEventSet,
    AfterStateSessionPrefix,
    DueñoEscritor,
    EfectoPersistido,
    FaseEjecucion,
    FronterasConfirmadasTestigo,
    FronterasIniciales,
    MedidaEnBegin,
    Operacion,
    PruebaAppendReplayable,
    PruebaAppendResiduo104,
    PruebaCreate,
    PruebaEvento,
    PruebaManifest,
    ReplayEnvelope,
    RepresentacionManifest,
    SessionFrontier,
    Suboperacion,
    TestigoStorage,
    TurnoPendiente,
)

CAMPAÑA = "campana_w3"
SID = "sesion_w3"
RUTA_S = f"sesiones/{SID}.jsonl"
RUTA_N = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"


def sha256(datos: bytes) -> str:
    """`sha256` independiente para los `expected` (nunca el helper bajo prueba)."""
    return hashlib.sha256(datos).hexdigest()


def frontera(
    *,
    session_id: str = SID,
    ruta_relativa: str = RUTA_S,
    byte_offset: int = 10,
    prefijo: bytes = b"x" * 10,
    rol: str = "sesion_objetivo",
    sha256_cabecera: str | None = None,
) -> SessionFrontier:
    """`SessionFrontier` con su `prefix_sha256` derivado de los bytes dados."""
    return SessionFrontier(
        session_id=session_id,
        ruta_relativa=ruta_relativa,
        byte_offset=byte_offset,
        prefix_sha256=sha256(prefijo),
        sha256_cabecera=sha256_cabecera,
        identidad=session_id,
        rol=rol,  # type: ignore[arg-type]
    )


def _after_state_sesion(fr: SessionFrontier, identidad: str) -> AfterStateSessionPrefix:
    return AfterStateSessionPrefix(
        writer_family="Sesion", identidad=identidad, frontera_esperada=fr
    )


def sobre(
    *,
    clase: str,
    identidad: str,
    target_fisico: str | None,
    modo_replay: str = "REPLAYABLE",
    evento_id: str | None = None,
    payload_destino: str | None = None,
    after_state: Any | None = None,
    effect_kind: str = "operacion",
    transition_kind: str = "x",
) -> ReplayEnvelope:
    """Sobre `REPLAYABLE` (o residuo) mínimo pero coherente (NK1.7)."""
    return ReplayEnvelope(
        modo_replay=modo_replay,  # type: ignore[arg-type]
        dueño_escritor=DueñoEscritor(writer_family=_familia_para(clase), schema_version=1),
        effect_kind=effect_kind,  # type: ignore[arg-type]
        transition_kind=transition_kind,
        clase=clase,  # type: ignore[arg-type]
        campaña_id=CAMPAÑA,
        turno_tx_id="tx_w3",
        identidad=identidad,
        target_logico="pj:heroe",
        target_fisico=target_fisico,
        evento_id=evento_id,
        payload_destino=payload_destino,
        after_state_esperado=after_state,
    )


def _familia_para(clase: str) -> str:
    return {
        "EVENT_BACKED": "RegistroEventosEstado",
        "APPEND_BACKED": "Sesion",
        "CREATE_BACKED": "crear_sesion_estricta",
    }[clase]


def evento(*, id: str, tipo: str = "daño_aplicado", datos: dict[str, Any] | None = None) -> Evento:
    """`Evento` mínimo válido."""
    return Evento(id=id, tipo=tipo, tool="x", datos=datos or {})


def efecto_event(*, effect_seq: int, evs: list[Evento], estado: str = "INTENT") -> EfectoPersistido:
    """Efecto `EVENT_BACKED` con su `PruebaEvento` y su sobre."""
    return EfectoPersistido(
        clase="EVENT_BACKED",
        estado=estado,  # type: ignore[arg-type]
        effect_seq=effect_seq,
        prueba=PruebaEvento(eventos=evs),
        replay_envelope=sobre(
            clase="EVENT_BACKED",
            identidad="op:event",
            target_fisico=None,
            evento_id=evs[0].id,
            after_state=AfterStateEventSet(
                writer_family="RegistroEventosEstado",
                identidad="op:event",
                eventos_esperados=[e.model_dump_json() for e in evs],
            ),
        ),
    )


def efecto_append(
    *,
    effect_seq: int,
    bytes_canonicos: bytes,
    offset_inicial: int,
    artefacto: str = RUTA_S,
    estado: str = "INTENT",
    identidad: str | None = None,
    con_after_state: bool = True,
    prefijo_sellado: bytes | None = None,
) -> EfectoPersistido:
    """Efecto `APPEND_BACKED` REPLAYABLE (FORMA A) con su prueba y su sobre.

    `prefix_sha256`/`offset_final` derivan de los bytes canónicos.

    `prefijo_sellado` es el prefijo **confirmado** que el `after_state_esperado` sella
    como frontera resultante (`sha256(prefijo_sellado)`). Por defecto, `b"\x00" *
    offset_final` (una huella local coherente con el offset, suficiente para el fold
    puro sin bytes). Pasar los bytes reales del objetivo permite construir fixtures con
    `after_state` coherente para probar la corroboración de F-W3-02.
    """
    ident = identidad or f"op:{effect_seq}"
    offset_final = offset_inicial + len(bytes_canonicos)
    prueba = PruebaAppendReplayable(
        artefacto=artefacto,
        offset_inicial=offset_inicial,
        bytes_len=len(bytes_canonicos),
        payload_sha256=sha256(bytes_canonicos),
        offset_final_esperado=offset_final,
        bytes_canonicos_hex=bytes_canonicos.hex(),
    )
    after = None
    if con_after_state:
        # La huella sellada del prefijo resultante: por defecto un prefijo local
        # coherente con el offset (no verificado); el llamador puede pasar
        # `prefijo_sellado` con los bytes reales para un after_state coherente.
        prefijo = prefijo_sellado if prefijo_sellado is not None else b"\x00" * offset_final
        fr = frontera(
            byte_offset=offset_final,
            prefijo=prefijo,
            ruta_relativa=artefacto,
            session_id=SID,
        )
        after = _after_state_sesion(fr, ident)
    return EfectoPersistido(
        clase="APPEND_BACKED",
        estado=estado,  # type: ignore[arg-type]
        effect_seq=effect_seq,
        prueba=prueba,
        replay_envelope=sobre(
            clase="APPEND_BACKED",
            identidad=ident,
            target_fisico=artefacto,
            payload_destino=bytes_canonicos.hex(),
            after_state=after,
        ),
    )


def efecto_residuo(
    *, effect_seq: int, offset_inicial: int, artefacto: str = RUTA_N
) -> EfectoPersistido:
    """Efecto `APPEND_BACKED` FORMA B (residuo 104) (NK1.6/NK1.11)."""
    return EfectoPersistido(
        clase="APPEND_BACKED",
        estado="INTENT",
        effect_seq=effect_seq,
        prueba=PruebaAppendResiduo104(artefacto=artefacto, offset_inicial=offset_inicial),
        replay_envelope=sobre(
            clase="APPEND_BACKED",
            identidad=f"op:{effect_seq}",
            target_fisico=artefacto,
            modo_replay="RESIDUO_NO_REPLAYABLE_R1_05_104",
        ),
    )


def efecto_create(
    *,
    effect_seq: int,
    ruta: str,
    id_esperado: str,
    cabecera: bytes,
    estado: str = "INTENT",
) -> EfectoPersistido:
    """Efecto `CREATE_BACKED` con `PruebaCreate` y sobre."""
    return EfectoPersistido(
        clase="CREATE_BACKED",
        estado=estado,  # type: ignore[arg-type]
        effect_seq=effect_seq,
        prueba=PruebaCreate(
            ruta=ruta,
            id_esperado=id_esperado,
            contenido_sha256=sha256(cabecera),
            cabecera_bytes_hex=cabecera.hex(),
        ),
        replay_envelope=sobre(
            clase="CREATE_BACKED",
            identidad=f"op:{effect_seq}",
            target_fisico=ruta,
            payload_destino=cabecera.hex(),
        ),
    )


def manifiesto(
    sesion: str | None = SID, *, prefijo: bytes = b"x" * 10, turno: int = 0
) -> PruebaManifest:
    """`PruebaManifest` que declara un `M` presente con las fronteras dadas."""
    rep = RepresentacionManifest(
        id="m1",
        campaña_id=CAMPAÑA,
        turno=turno,
        sesion_id=sesion,
        escena_actual="",
        fase_actual="exploracion",
        personaje_activo_id=None,
        sesion_bytes_confirmados=len(prefijo) if sesion is not None else None,
        sesion_prefix_sha256=sha256(prefijo) if sesion is not None else None,
        narrativa_bytes_confirmados=None,
        narrativa_prefix_sha256=None,
        evento_confirmado_id=None,
        eventos_byte_offset=None,
        eventos_prefix_sha256=None,
        version_schema=2,
    )
    return PruebaManifest(
        existia=True, sha256=sha256(rep.model_dump_json().encode()), representacion=rep
    )


def u_normal(
    *,
    operaciones: list[Operacion] | None = None,
    suboperaciones: list[Suboperacion] | None = None,
    effects_enrolled: int = 0,
    fase: FaseEjecucion = FaseEjecucion.PREPARANDO,
    prefijo: bytes = b"x" * 10,
) -> TurnoPendiente:
    """`U` NORMAL `CLASE-A` válida: predecesora == objetivo, ambas fronteras presentes."""
    fr = frontera(byte_offset=len(prefijo), prefijo=prefijo, rol="sesion_predecesora")
    fr_obj = frontera(byte_offset=len(prefijo), prefijo=prefijo, rol="sesion_objetivo")
    return TurnoPendiente(
        turno_tx_id="tx_w3",
        tipo_unidad="NORMAL",
        campaña_id=CAMPAÑA,
        sesion_predecesora_id=SID,
        sesion_objetivo_id=SID,
        turno_base=0,
        prueba_manifest=manifiesto(SID, prefijo=prefijo),
        fronteras_iniciales=FronterasIniciales(
            evento_tail=None, sesion_predecesora=fr, narrativa_bytes=None
        ),
        sesion_predecesora_frontier=fr,
        sesion_objetivo_frontier=fr_obj,
        fase_ejecucion=fase,
        operaciones=operaciones or [],
        suboperaciones=suboperaciones or [],
        effects_enrolled=effects_enrolled,
    )


def testigo_minimo(*, tipo_unidad: str, campaña_id: str = CAMPAÑA) -> TestigoStorage:
    """`TestigoStorage` mínimo válido para las clases que lo exigen (NK8.5)."""
    return TestigoStorage(
        campaña_id=campaña_id,
        tipo_unidad=tipo_unidad,  # type: ignore[arg-type]
        medida_en_begin=MedidaEnBegin(
            M_path=f"campañas/{campaña_id}/estado_partida.json",
            M_ausente=tipo_unidad == "CONTROL_BOOTSTRAP",
            inventario=[],
            fronteras_confirmadas=FronterasConfirmadasTestigo(),
        ),
        layout={
            "M_path": f"campañas/{campaña_id}/estado_partida.json",
            "E_path": f"campañas/{campaña_id}/eventos.jsonl",
            "S_path": RUTA_S,
            "N_path": RUTA_N,
        },
        operacion={"tool": "turno.confirmar", "tipo_evento": "estado_inicializado"},
    )


def u_bootstrap(*, cabecera: bytes = b'{"tipo":"sesion"}\n') -> TurnoPendiente:
    """`U` CONTROL_BOOTSTRAP `CLASE-A` válida (sin predecesor)."""
    return TurnoPendiente(
        turno_tx_id="tx_w3",
        tipo_unidad="CONTROL_BOOTSTRAP",
        campaña_id=CAMPAÑA,
        sesion_predecesora_id=None,
        sesion_objetivo_id=SID,
        turno_base=0,
        prueba_manifest=PruebaManifest(existia=False, sha256=sha256(b"")),
        fronteras_iniciales=FronterasIniciales(
            evento_tail=None, sesion_predecesora=None, narrativa_bytes=None
        ),
        sesion_predecesora_frontier=None,
        sesion_objetivo_frontier=None,
        fase_ejecucion=FaseEjecucion.CREANDO_OBJETIVO,
        clasificacion_storage=testigo_minimo(tipo_unidad="CONTROL_BOOTSTRAP"),
        operaciones=[
            Operacion(
                op_id="op:0",
                operation_seq=0,
                nombre="sesion.crear",
                efecto=efecto_create(
                    effect_seq=0,
                    ruta=RUTA_S,
                    id_esperado=SID,
                    cabecera=cabecera,
                    estado="INTENT",
                ),
            )
        ],
        effects_enrolled=1,
    )


def estado_partida(**over: Any) -> EstadoPartida:
    """`EstadoPartida` v2 mínimo válido, con overrides."""
    base: dict[str, Any] = {
        "id": "m1",
        "campaña_id": CAMPAÑA,
        "turno": 0,
        "version_schema": 2,
    }
    base.update(over)
    return EstadoPartida(**base)


__all__ = [
    "CAMPAÑA",
    "RUTA_N",
    "RUTA_S",
    "SID",
    "efecto_append",
    "efecto_create",
    "efecto_event",
    "efecto_residuo",
    "estado_partida",
    "evento",
    "frontera",
    "manifiesto",
    "sha256",
    "sobre",
    "testigo_minimo",
    "u_bootstrap",
    "u_normal",
]
