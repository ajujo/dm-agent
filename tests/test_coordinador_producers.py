"""Productores NK4 del coordinador — inscripción durable de efectos (W4).

Verifica la disciplina de productor: identidad del dueño PRIMERO, ordinales
derivados (`subop_seq`/`effect_seq`), contenedora pura sin incrementar
`effects_enrolled`, y **una** escritura atómica por inscripción.

Autoridad: kernel R1-05 NK4.1-NK4.6/NK1.5/NK1.5-bis-2; PLAN W4.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import PruebaCreate, TurnoPendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    ErrorProductorUnidad,
    Llamador,
)

CAMPAÑA = "campana_w4"
SID = "sesion-w4"


def _nuevo_co(tmp_path: Path, tipo: str = "NORMAL") -> CoordinadorUnidad:
    dir_campaña = tmp_path / "campañas" / CAMPAÑA
    dir_campaña.mkdir(parents=True, exist_ok=True)
    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    if tipo == "CONTROL_NUEVA":
        co.begin_unidad(
            tipo,
            sesion_predecesora_id=SID,
            sesion_objetivo_id="sesion-2",
            llamador=Llamador.EXTERNO,
        )
    elif tipo == "CONTROL_BOOTSTRAP":
        co.begin_unidad(
            tipo,
            sesion_predecesora_id=None,
            sesion_objetivo_id="sesion-2",
            llamador=Llamador.EXTERNO,
        )
    else:
        co.begin_unidad(
            tipo,
            sesion_predecesora_id=SID,
            sesion_objetivo_id=SID,
            llamador=Llamador.EXTERNO,
        )
    return co


def _pending(tmp_path: Path) -> TurnoPendiente:
    ruta = tmp_path / "campañas" / CAMPAÑA / FICHERO_TURNO_PENDIENTE
    return TurnoPendiente.model_validate_json(ruta.read_text(encoding="utf-8"))


def test_contenedora_pura_no_incrementa_effects_enrolled(tmp_path: Path) -> None:
    """La contenedora pura NO es efecto: `effects_enrolled` no cambia (NK4.4)."""
    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    op_id = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    u = _pending(tmp_path)
    assert u.effects_enrolled == 0
    assert [op.op_id for op in u.operaciones] == [op_id]
    assert u.operaciones[0].efecto is None
    assert u.operaciones[0].operation_seq == 0


def test_operacion_efecto_publica_intent_y_effect_seq(tmp_path: Path) -> None:
    """`preparar_operacion_efecto` publica INTENT con `effect_seq` 0 y sube el contador."""
    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    evento_ = Evento(id="e1", tipo="daño_aplicado", tool="x", datos={})
    op_id = ctx.preparar_operacion_efecto(
        "evt", clase="EVENT_BACKED", eventos=[evento_], artefactos=[]
    )
    u = _pending(tmp_path)
    assert u.effects_enrolled == 1
    op = next(o for o in u.operaciones if o.op_id == op_id)
    assert op.efecto is not None
    assert op.efecto.estado == "INTENT"
    assert op.efecto.clase == "EVENT_BACKED"
    assert op.efecto.effect_seq == 0
    assert op.efecto.replay_envelope.identidad == op_id


def test_subop_deriva_identidad_y_effect_seq(tmp_path: Path) -> None:
    """`preparar_suboperacion` deriva `subop_id == f"{tx}:{seq}"` (NK4.2/N18)."""
    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    op_id = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    evento_ = Evento(id="e1", tipo="daño_aplicado", tool="x", datos={})
    sub_id = ctx.preparar_transicion(op_id, nombre="tr", eventos=[evento_], artefactos=[])
    u = _pending(tmp_path)
    assert sub_id == f"{ctx.turno_tx_id}:0"
    sub = u.suboperaciones[0]
    assert sub.subop_id == sub_id
    assert sub.subop_seq == 0
    assert sub.op_padre == op_id
    assert sub.efecto.effect_seq == 0
    assert sub.efecto.replay_envelope.identidad == sub_id
    assert u.effects_enrolled == 1


def test_effect_seq_contiguo_entre_varias_inscripciones(tmp_path: Path) -> None:
    """Varias inscripciones producen `effect_seq` contiguos 0,1,2 (NK1.5-bis-2)."""
    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    op_id = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    for i in range(3):
        ctx.preparar_transicion(
            op_id,
            nombre=f"t{i}",
            eventos=[Evento(id=f"e{i}", tipo="daño_aplicado", tool="x", datos={})],
            artefactos=[],
        )
    u = _pending(tmp_path)
    assert [s.efecto.effect_seq for s in u.suboperaciones] == [0, 1, 2]
    assert u.effects_enrolled == 3


def test_subop_con_op_id_inexistente_no_escribe(tmp_path: Path) -> None:
    """`op_id` no presente en `U.operaciones` ⇒ error ANTES de escribir (NK4.6 regla 2)."""
    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    antes = _pending(tmp_path)
    with pytest.raises(ErrorProductorUnidad):
        ctx.preparar_transicion(
            "op_inexistente",
            nombre="t",
            eventos=[Evento(id="e", tipo="daño_aplicado", tool="x", datos={})],
            artefactos=[],
        )
    assert _pending(tmp_path) == antes


def test_preparar_transicion_create_es_create_backed(tmp_path: Path) -> None:
    """`preparar_transicion_create` inscribe `CREATE_BACKED` (NK4.2 azúcar)."""
    co = _nuevo_co(tmp_path, tipo="CONTROL_NUEVA")
    ctx = co.contexto
    assert ctx is not None
    op_id = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    prueba = PruebaCreate(
        ruta=f"sesiones/{ctx.sesion_objetivo_id}.jsonl",
        id_esperado=ctx.sesion_objetivo_id or "",
        contenido_sha256="a" * 64,
        cabecera_bytes_hex="7b7d0a",
    )
    sub_id = ctx.preparar_transicion_create(
        op_id, nombre="sesion.crear", prueba=prueba, artefactos=[]
    )
    u = _pending(tmp_path)
    sub = next(s for s in u.suboperaciones if s.subop_id == sub_id)
    assert sub.efecto.clase == "CREATE_BACKED"
    assert isinstance(sub.efecto.prueba, PruebaCreate)


def test_producer_no_acepta_identidad_del_llamador(tmp_path: Path) -> None:
    """Las firmas no reciben `EfectoPersistido` con identidad: la deriva el productor."""
    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    for nombre in ("preparar_suboperacion", "preparar_transicion", "preparar_transicion_create"):
        firma = inspect.signature(getattr(ctx, nombre))
        for parametro in firma.parameters.values():
            assert parametro.name not in ("subop_id", "efecto", "identidad"), (
                f"{nombre} no debe recibir la identidad del dueño como parámetro (SG-1)"
            )


def test_ctx_no_es_global_ni_atributo_de_clase(tmp_path: Path) -> None:
    """`ContextoUnidad` no vive en un global mutable de módulo (NK4.6 regla 6)."""
    import dm_agent.estado.coordinador as mod

    for nombre in dir(mod):
        if nombre.isupper():
            valor = getattr(mod, nombre)
            assert not isinstance(valor, mod.ContextoUnidad), f"global mutable {nombre} prohibido"


def test_inscripcion_no_deja_tmp_residual(tmp_path: Path) -> None:
    """Cada inscripción es UNA `replace` atómica (sin `.tmp` residual, NK4.2 paso 9)."""
    from tests._r1_05_harness.storage import residuos_tmp

    co = _nuevo_co(tmp_path)
    ctx = co.contexto
    assert ctx is not None
    op_id = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    ctx.preparar_transicion(
        op_id,
        nombre="t",
        eventos=[Evento(id="e", tipo="daño_aplicado", tool="x", datos={})],
        artefactos=[],
    )
    assert residuos_tmp(tmp_path / "campañas" / CAMPAÑA) == []
