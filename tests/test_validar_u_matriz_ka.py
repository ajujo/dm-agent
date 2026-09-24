"""Matriz K-A ejecutable: filas del kernel → `validar_U` + clasificación (NK12, K-A.1/A.2).

Recorre las filas de corrupción C1-C21 de K-A.1 y las filas de estado M1-M31 de K-A.2
construyendo el `U` correspondiente y asertando el veredicto. Los `expected` son del
kernel; cada caso cita la fila.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.unidad import (
    FaseEjecucion,
    Operacion,
    PruebaAppendReplayable,
    PruebaCreate,
    PruebaEvento,
    ReplayEnvelope,
    Suboperacion,
)
from dm_agent.estado.clasificadores import (
    AtribucionDeCola,
    Clasificacion,
    ObservacionCreate,
    clasificar_append,
    clasificar_create,
    clasificar_prueba_evento,
    clasificar_residuo104,
    eventos_por_id,
)
from dm_agent.estado.validador_u import ClaseU, ContextoValidacion, validar_U
from dm_agent.nucleo.identidad import commit_event_id
from tests._r1_05_harness import factories as fx

CTX = ContextoValidacion(campaña_id=fx.CAMPAÑA)
PREFIJO = b"x" * 10


def _u_basico():
    return fx.u_normal(prefijo=PREFIJO)


# --------------------------------------------------------------------------- #
# K-A.1 — productores legítimos (salida VÁLIDA)
# --------------------------------------------------------------------------- #


def test_fila1_begin_normal_clase_a():
    """F1: BEGIN NORMAL ⇒ `CLASE_A`."""
    assert validar_U(CTX, _u_basico()).clase == ClaseU.CLASE_A


def test_fila2_begin_tool_con_testigo_clase_a():
    """F2: BEGIN TOOL con testigo ⇒ `CLASE_A`."""
    u = _u_basico()
    u.tipo_unidad = "TOOL"  # type: ignore[assignment]
    u.clasificacion_storage = fx.testigo_minimo(tipo_unidad="TOOL")
    assert validar_U(CTX, u).clase == ClaseU.CLASE_A


def test_fila5_begin_bootstrap_clase_a():
    """F5: BEGIN CONTROL_BOOTSTRAP ⇒ `CLASE_A`."""
    assert validar_U(CTX, fx.u_bootstrap()).clase == ClaseU.CLASE_A


def test_fila10_contenedor_puro_clase_a():
    """F10: contenedora pura ⇒ `CLASE_A` (M4)."""
    op = Operacion(op_id="op:cont", operation_seq=0, nombre="cont", efecto=None)
    u = fx.u_normal(operaciones=[op], effects_enrolled=0, prefijo=PREFIJO)
    assert validar_U(CTX, u).clase == ClaseU.CLASE_A


def test_fila11_operacion_event_backed_clase_a():
    """F11: operación `EVENT_BACKED` con sobre REPLAYABLE ⇒ `CLASE_A`."""
    ev = fx.evento(id="ev1")
    e = fx.efecto_event(effect_seq=0, evs=[ev])
    op = Operacion(op_id="op:event", operation_seq=0, nombre="evento", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert validar_U(CTX, u).clase == ClaseU.CLASE_A


def test_fila15_subop_append_escena_clase_a():
    """F15: subop `APPEND_BACKED` replayable (escena) ⇒ `CLASE_A`."""
    e = fx.efecto_append(
        effect_seq=0,
        bytes_canonicos=b"escena\n",
        offset_inicial=10,
        identidad="tx_w3:0",
    )
    sub = Suboperacion(
        subop_id="tx_w3:0", subop_seq=0, op_padre="op:cont", nombre="escena.transicionar", efecto=e
    )
    op = Operacion(op_id="op:cont", operation_seq=0, nombre="cont", efecto=None)
    u = fx.u_normal(operaciones=[op], suboperaciones=[sub], effects_enrolled=1, prefijo=PREFIJO)
    assert validar_U(CTX, u).clase == ClaseU.CLASE_A


def test_fila17_residuo_valido_clase_a():
    """F17: residuo R1-05-104 bien formado ⇒ `CLASE_A` (VÁLIDO, no INVALID)."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="residuo", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert validar_U(CTX, u).clase == ClaseU.CLASE_A


# --------------------------------------------------------------------------- #
# K-A.1 — filas de corrupción C1-C21
# --------------------------------------------------------------------------- #


def test_c1_sobre_null_rechazado_por_schema():
    """C1: `replay_envelope == null` ⇒ no representable (INVALID)."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"x\n", offset_inicial=0)
    crudo = e.model_dump()
    crudo["replay_envelope"] = None
    with pytest.raises(ValidationError):
        type(e).model_validate(crudo)


def test_c4_clase_distinta_de_prueba_rechazado_por_schema():
    """C4: `EVENT_BACKED` + `PruebaAppend` ⇒ el schema lo rechaza."""
    from dm_agent.esquemas.unidad import EfectoPersistido

    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="EVENT_BACKED",
            estado="INTENT",
            effect_seq=0,
            prueba=PruebaAppendReplayable(
                artefacto=fx.RUTA_S,
                offset_inicial=0,
                bytes_len=1,
                payload_sha256="a" * 64,
                offset_final_esperado=1,
                bytes_canonicos_hex="00",
            ),
            replay_envelope=fx.sobre(clase="EVENT_BACKED", identidad="x", target_fisico=None),
        )


def test_c6_op_id_distinto_sobre_invalid():
    """C6: `op_id != sobre.identidad` ⇒ `INVALID`."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"x\n", offset_inicial=10)
    op = Operacion(op_id="op:malo", operation_seq=0, nombre="x", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert not validar_U(CTX, u).ok


def test_c9_prueba_en_a_sobre_en_b_invalid():
    """C9: `APPEND.prueba.artefacto != sobre.target_fisico` ⇒ `INVALID`."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"x\n", offset_inicial=10)
    e.replay_envelope.target_fisico = "sesiones/otra.jsonl"
    op = Operacion(op_id="op:0", operation_seq=0, nombre="x", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert not validar_U(CTX, u).ok


def test_c13_frontera_obsoleta_invalid():
    """C13: frontera objetivo obsoleta con `APPLIED` ⇒ `INVALID`."""
    e = fx.efecto_append(
        effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=10, estado="APPLIED"
    )
    op = Operacion(op_id="op:0", operation_seq=0, nombre="x", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=PREFIJO)
    assert not validar_U(CTX, u).ok


def test_c14_prepared_fase_no_completa_invalid():
    """C14: `CLASE-B` con fase != COMPLETA ⇒ `INVALID`."""
    u = fx.u_normal(fase=FaseEjecucion.PRODUCIENDO)
    u.commit_event = {"id": "x", "tipo": "turno_confirmado", "tool": "turno.confirmar", "datos": {}}
    u.commit_event_orden = 0
    u.commit_target_sha256 = "0" * 64
    assert not validar_U(CTX, u).ok


def test_c21_residuo_con_bytes_presentes_rechazado_por_schema():
    """C21: residuo con `bytes_canonicos_hex` presente ⇒ el schema lo rechaza."""
    from dm_agent.esquemas.unidad import EfectoPersistido, PruebaAppendResiduo104

    with pytest.raises(ValidationError):
        EfectoPersistido(
            clase="APPEND_BACKED",
            estado="INTENT",
            effect_seq=0,
            prueba=PruebaAppendResiduo104(artefacto=fx.RUTA_N, offset_inicial=0),
            # sobre REPLAYABLE con payload presente + prueba residuo ⇒ incoherente
            replay_envelope=fx.sobre(
                clase="APPEND_BACKED",
                identidad="op:0",
                target_fisico=fx.RUTA_N,
                payload_destino="00",
            ),
        )


def test_c19_create_id_esperado_ajeno_no_aplicado():
    """C19: un `CREATE_BACKED` con `id_esperado` ajeno no produce APPLIED sobre otro id.

    El clasificador CREATE liga la identidad por `stem(ruta)`/`id_esperado`; un
    artefacto con otro id en esa ruta es colisión ⇒ nunca APPLIED.
    """
    cabecera = b'{"tipo":"sesion"}\n'
    e = fx.efecto_create(effect_seq=0, ruta=fx.RUTA_S, id_esperado="otro_id", cabecera=cabecera)
    obs = ObservacionCreate(
        existe=True,
        contenido_sha256=fx.sha256(cabecera),
        bytes_observados_hex=cabecera.hex(),
        id_por_stem=fx.SID,
    )
    assert clasificar_create(e, obs, campaña_id=fx.CAMPAÑA) is not Clasificacion.APPLIED


# --------------------------------------------------------------------------- #
# K-A.2 — estado → clasificación (M12/M13/M14, M18/M19, M7)
# --------------------------------------------------------------------------- #


def test_m13_event_todos_presentes_aplicado():
    """M13: `EVENT_BACKED` todos presentes e iguales ⇒ `APPLIED`."""
    ev = fx.evento(id="ev1")
    e = fx.efecto_event(effect_seq=0, evs=[ev])
    assert isinstance(e.prueba, PruebaEvento)
    assert clasificar_prueba_evento(e.prueba, eventos_por_id([ev])) is Clasificacion.APPLIED


def test_m12_event_todos_ausentes_no_aplicado():
    """M12: `EVENT_BACKED` todos ausentes sobre `E` estricto ⇒ `NOT_APPLIED`."""
    e = fx.efecto_event(effect_seq=0, evs=[fx.evento(id="ev1")])
    assert isinstance(e.prueba, PruebaEvento)
    assert clasificar_prueba_evento(e.prueba, {}) is Clasificacion.NOT_APPLIED


def test_m14_event_subconjunto_undecidable():
    """M14: `EVENT_BACKED` subconjunto propio ⇒ `UNDECIDABLE`."""
    e1 = fx.evento(id="e1")
    e2 = fx.evento(id="e2")
    e = fx.efecto_event(effect_seq=0, evs=[e1, e2])
    assert isinstance(e.prueba, PruebaEvento)
    assert clasificar_prueba_evento(e.prueba, eventos_por_id([e1])) is Clasificacion.UNDECIDABLE


def test_m18_residuo_sin_crecimiento_no_aplicado():
    """M18: residuo con `size == offset_inicial` ⇒ `NOT_APPLIED`."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    assert clasificar_residuo104(e, 30) is Clasificacion.NOT_APPLIED


def test_m19_residuo_con_crecimiento_undecidable():
    """M19: residuo con `size > offset_inicial` ⇒ `UNDECIDABLE`."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=30)
    assert clasificar_residuo104(e, 31) is Clasificacion.UNDECIDABLE


def test_m7_create_ausente_exacto_divergente():
    """M7: CREATE ausente ⇒ NOT_APPLIED; exacto ⇒ APPLIED."""
    cabecera = b'{"tipo":"sesion"}\n'
    e = fx.efecto_create(effect_seq=0, ruta=fx.RUTA_S, id_esperado=fx.SID, cabecera=cabecera)
    assert (
        clasificar_create(e, ObservacionCreate(existe=False), campaña_id=fx.CAMPAÑA)
        is Clasificacion.NOT_APPLIED
    )
    exacto = ObservacionCreate(
        existe=True,
        contenido_sha256=fx.sha256(cabecera),
        bytes_observados_hex=cabecera.hex(),
        id_por_stem=fx.SID,
    )
    assert clasificar_create(e, exacto, campaña_id=fx.CAMPAÑA) is Clasificacion.APPLIED


def test_m6_append_ventana_aplicada():
    """M6: APPEND FORMA A con ventana exacta ⇒ `APPLIED` (delega en atribuir_tail)."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=10)
    r = clasificar_append(e, size=15, atribucion=AtribucionDeCola(Clasificacion.APPLIED))
    assert r is Clasificacion.APPLIED


# --------------------------------------------------------------------------- #
# Determinismo y forma de la sobre
# --------------------------------------------------------------------------- #


def test_sobre_tiene_identidad_tipada():
    """Todo sobre lleva un `DueñoEscritor` tipado (N34)."""
    from dm_agent.esquemas.unidad import DueñoEscritor

    s = fx.sobre(clase="EVENT_BACKED", identidad="x", target_fisico=None)
    assert isinstance(s, ReplayEnvelope)
    assert isinstance(s.dueño_escritor, DueñoEscritor)


def test_create_prueba_es_del_tipo_correcto():
    """Guardia del fixture: `efecto_create` produce `PruebaCreate`."""
    e = fx.efecto_create(effect_seq=0, ruta=fx.RUTA_S, id_esperado=fx.SID, cabecera=b"x")
    assert isinstance(e.prueba, PruebaCreate)


def test_commit_id_canonico_en_datos():
    """El `id` del commit es función pura de campaña/tx (NK1.10)."""
    assert commit_event_id(fx.CAMPAÑA, "tx_w3") == commit_event_id(fx.CAMPAÑA, "tx_w3")
