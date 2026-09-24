"""Tests del fold objetivo y del prefijo confirmado (NK7.3/NK7.4/NK1.3).

Cubren: prefijo por huella (offset 0/exacto/EOF/>EOF/hash malo/Unicode), fold sin
rotación (base, tras append F+n, obsoleta ⇒ inválido), rotación (base derivada del
CREATE), residuo que no avanza el fold, y `construir_snapshot_aplicado`.
"""

from __future__ import annotations

import hashlib

from dm_agent.esquemas.unidad import FaseEjecucion, Operacion
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.fronteras import (
    ResultadoPrefijo,
    construir_snapshot_aplicado,
    frontier_objetivo_esperado,
    verificar_prefijo_confirmado,
)
from tests._r1_05_harness import factories as fx


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


# --------------------------------------------------------------------------- #
# Prefijo confirmado (NK1.3, N30)
# --------------------------------------------------------------------------- #


def test_prefijo_offset_cero_ok():
    """Offset 0: `sha256(b"")` es el prefijo (vacío confirmado)."""
    assert verificar_prefijo_confirmado(b"abc", 0, _sha(b"")) is ResultadoPrefijo.OK


def test_prefijo_offset_exacto_ok():
    """Prefijo con los bytes exactos ⇒ OK."""
    assert verificar_prefijo_confirmado(b"abcdef", 3, _sha(b"abc")) is ResultadoPrefijo.OK


def test_prefijo_offset_eof_ok():
    """Offset == EOF ⇒ OK (todo el stream confirmado)."""
    assert verificar_prefijo_confirmado(b"abcdef", 6, _sha(b"abcdef")) is ResultadoPrefijo.OK


def test_prefijo_offset_mayor_que_eof_fail_closed():
    """Offset > longitud ⇒ fail-closed."""
    assert (
        verificar_prefijo_confirmado(b"abc", 5, _sha(b"abc"))
        is ResultadoPrefijo.OFFSET_FUERA_DE_RANGO
    )


def test_prefijo_hash_incorrecto_fail_closed():
    """Misma longitud, hash distinto ⇒ fail-closed (la huella es el juez)."""
    assert (
        verificar_prefijo_confirmado(b"abcdef", 3, _sha(b"xyz"))
        is ResultadoPrefijo.HUELLA_NO_COINCIDE
    )


def test_prefijo_misma_longitud_bytes_distintos_fail_closed():
    """Sustitución de igual longitud dentro del prefijo ⇒ fail-closed (NK1.3 regla 1)."""
    assert (
        verificar_prefijo_confirmado(b"abd", 3, _sha(b"abc")) is ResultadoPrefijo.HUELLA_NO_COINCIDE
    )


def test_prefijo_unicode_multibyte():
    """Offsets en BYTES sobre UTF-8 multibyte (no en caracteres)."""
    datos = "ñá\n".encode()
    assert verificar_prefijo_confirmado(datos, len(datos), _sha(datos)) is ResultadoPrefijo.OK


# --------------------------------------------------------------------------- #
# Fold objetivo sin rotación (NK7.4 CASO 2)
# --------------------------------------------------------------------------- #


def test_fold_sin_efectos_es_la_frontera_predecesora():
    """Sin efectos `APPLIED`, el fold == frontera predecesora (al BEGIN)."""
    u = fx.u_normal(prefijo=b"x" * 10)
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == 10
    assert fold.session_id == fx.SID


def test_fold_avanza_con_append_aplicado():
    """Un `APPEND_BACKED` REPLAYABLE `APPLIED` ⇒ fold == F+n (NK7.4)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="APPLIED")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == 10 + len(seg)


def test_fold_no_incluye_efecto_intent():
    """Un efecto `INTENT` no avanza el fold."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="INTENT")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == 10


def test_fold_no_incluye_residuo_aplicado():
    """El residuo 104 no demuestra frontera: no participa del fold (regla dura 3)."""
    e = fx.efecto_residuo(effect_seq=0, offset_inicial=10)
    e.estado = "APPLIED"
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == 10


def test_fold_orden_effect_seq():
    """El fold recorre en `effect_seq`, no en orden de lista."""
    seg0, seg1 = b"aa\n", b"bbb\n"
    e1 = fx.efecto_append(
        effect_seq=1,
        bytes_canonicos=seg1,
        offset_inicial=10 + len(seg0),
        identidad="op:1",
        estado="APPLIED",
    )
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=seg0, offset_inicial=10, estado="APPLIED")
    ops = [
        Operacion(op_id="op:1", operation_seq=0, nombre="a", efecto=e1),
        Operacion(op_id="op:0", operation_seq=1, nombre="a", efecto=e0),
    ]
    u = fx.u_normal(operaciones=ops, effects_enrolled=2, prefijo=b"x" * 10)
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == 10 + len(seg0) + len(seg1)


def test_fold_sin_bytes_usa_huella_sellada():
    """A: sin `bytes_objetivo`, la frontera es la huella sellada del after_state."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="APPLIED")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == 10 + len(seg)
    assert (
        fold.prefix_sha256 == e.replay_envelope.after_state_esperado.frontera_esperada.prefix_sha256
    )


def test_fold_bytes_coherentes_misma_frontera():
    """B: `bytes_objetivo` coherentes con el after_state ⇒ exactamente la misma frontera."""
    seg = b"hola\n"
    bytes_obj = b"x" * 10 + seg
    e = fx.efecto_append(
        effect_seq=0,
        bytes_canonicos=seg,
        offset_inicial=10,
        estado="APPLIED",
        prefijo_sellado=bytes_obj,
    )
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    sin = frontier_objetivo_esperado(u)
    con = frontier_objetivo_esperado(u, bytes_objetivo=bytes_obj)
    assert sin == con
    assert con is not None and con.prefix_sha256 == _sha(bytes_obj)


def test_fold_bytes_contradictorios_mismo_length_fail_closed():
    """C: bytes con igual longitud pero hash distinto al sellado ⇒ fail-closed."""
    import pytest

    from dm_agent.estado.fronteras import ErrorFrontera

    seg = b"hola\n"
    bytes_sellados = b"x" * 10 + seg
    e = fx.efecto_append(
        effect_seq=0,
        bytes_canonicos=seg,
        offset_inicial=10,
        estado="APPLIED",
        prefijo_sellado=bytes_sellados,
    )
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    # Mismo length, contenido distinto (sustitución de igual tamaño).
    contradictorios = b"y" * 10 + seg
    with pytest.raises(ErrorFrontera):
        frontier_objetivo_esperado(u, bytes_objetivo=contradictorios)


def test_fold_bytes_longitud_menor_fail_closed():
    """D: bytes con longitud menor que el offset final ⇒ fail-closed."""
    import pytest

    from dm_agent.estado.fronteras import ErrorFrontera

    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10, estado="APPLIED")
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    with pytest.raises(ErrorFrontera):
        frontier_objetivo_esperado(u, bytes_objetivo=b"short")


def test_fold_una_sola_semantica_entre_llamadas():
    """E: llamadas equivalentes (sin bytes) ⇒ misma frontera; el argumento no la cambia solo."""
    seg = b"hola\n"
    bytes_obj = b"x" * 10 + seg
    e = fx.efecto_append(
        effect_seq=0,
        bytes_canonicos=seg,
        offset_inicial=10,
        estado="APPLIED",
        prefijo_sellado=bytes_obj,
    )
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    f1 = frontier_objetivo_esperado(u)
    f2 = frontier_objetivo_esperado(u)
    f3 = frontier_objetivo_esperado(u, bytes_objetivo=bytes_obj)
    assert f1 == f2 == f3


# --------------------------------------------------------------------------- #
# Fold con rotación (NK7.4 CASO 1)
# --------------------------------------------------------------------------- #


def test_fold_rotacion_sin_create_es_none():
    """CONTROL_NUEVA sin `CREATE_BACKED APPLIED` ⇒ `None` (ausencia legal)."""
    u = fx.u_bootstrap()
    # Convertir a la forma de rotación sin create aplicado: usar el bootstrap tal cual
    # (su CREATE está INTENT) ⇒ None.
    assert frontier_objetivo_esperado(u) is None


def test_fold_rotacion_create_aplicado_deriva_base_de_la_cabecera():
    """`CREATE_BACKED APPLIED` ⇒ base == ConfirmedPrefix de la cabecera (NK7.4/G-2)."""
    cabecera = b'{"tipo":"sesion"}\n'
    u = fx.u_bootstrap(cabecera=cabecera)
    u.operaciones[0].efecto.estado = "APPLIED"
    fold = frontier_objetivo_esperado(u)
    assert fold is not None
    assert fold.byte_offset == len(cabecera)
    assert fold.prefix_sha256 == _sha(cabecera)
    assert fold.session_id == fx.SID


# --------------------------------------------------------------------------- #
# construir_snapshot_aplicado (NK7.3 paso 3)
# --------------------------------------------------------------------------- #


def test_snapshot_no_aplicado_no_publica():
    """Si la evidencia no es `APPLIED`, el snapshot devuelve el mismo `U`."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    resultado = construir_snapshot_aplicado(u, 0, Clasificacion.UNDECIDABLE)
    assert resultado is u


def test_snapshot_aplicado_marca_estado_y_avanza_frontera():
    """`APPLIED` ⇒ estado APPLIED y frontera del fold, juntas (C-8)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    snap = construir_snapshot_aplicado(u, 0, Clasificacion.APPLIED)
    assert snap.operaciones[0].efecto is not None
    assert snap.operaciones[0].efecto.estado == "APPLIED"
    assert snap.sesion_objetivo_frontier is not None
    assert snap.sesion_objetivo_frontier.byte_offset == 10 + len(seg)
    # El original no se muta.
    assert u.operaciones[0].efecto is not None
    assert u.operaciones[0].efecto.estado == "INTENT"


def test_snapshot_nunca_aplicado_con_frontera_stale():
    """No se publica APPLIED sin avanzar la frontera (fail-closed C-8)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10)
    snap = construir_snapshot_aplicado(u, 0, Clasificacion.APPLIED)
    assert snap.sesion_objetivo_frontier is not None
    assert snap.sesion_objetivo_frontier.byte_offset != 10  # avanzó


def test_snapshot_fase_no_cambia_por_el_snapshot():
    """El snapshot no publica `COMPLETA` (eso es del productor de cierre, NK3-bis)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=10)
    op = Operacion(op_id="op:0", operation_seq=0, nombre="append", efecto=e)
    u = fx.u_normal(
        operaciones=[op], effects_enrolled=1, prefijo=b"x" * 10, fase=FaseEjecucion.PRODUCIENDO
    )
    snap = construir_snapshot_aplicado(u, 0, Clasificacion.APPLIED)
    assert snap.fase_ejecucion == FaseEjecucion.PRODUCIENDO
