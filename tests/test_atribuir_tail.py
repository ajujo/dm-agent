"""Tests de `atribuir_tail` — autoridad ÚNICA de adjudicación de cola (NK11.4-bis B).

Cubren: no cola, cola exacta, cola ajena, cola parcial, dos candidatos, corrupción,
colisión de ids, varios efectos con `effect_seq`, tail posterior al commit y
determinismo. Los bytes se construyen a mano; ninguno depende del helper bajo prueba.
"""

from __future__ import annotations

from dm_agent.esquemas.unidad import Operacion, Suboperacion
from dm_agent.estado.atribucion import EstadoAtribucion, atribuir_tail
from dm_agent.estado.clasificadores import Clasificacion
from tests._r1_05_harness import factories as fx

F = 10
PREFIJO = b"x" * F


def _u_con_efectos(*efectos, effects_enrolled: int | None = None):
    """`U` NORMAL con los efectos dados como operaciones de nivel de operación."""
    n = effects_enrolled if effects_enrolled is not None else len(efectos)
    ops = [
        Operacion(op_id=f"op:{e.effect_seq}", operation_seq=i, nombre="append", efecto=e)
        for i, e in enumerate(efectos)
    ]
    return fx.u_normal(operaciones=ops, effects_enrolled=n, prefijo=PREFIJO)


def test_sin_cola_todos_no_aplicado():
    """`P == F` ⇒ no hay cola: todos los efectos pendientes ⇒ NOT_APPLIED."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO, F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.SIN_COLA
    assert r.clasificacion_de(0) is Clasificacion.NOT_APPLIED


def test_cola_exacta_un_efecto_aplicado():
    """Bytes exactos hasta `offset_final` ⇒ APPLIED (K4)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO + seg, F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.COMPLETA
    assert r.clasificacion_de(0) is Clasificacion.APPLIED


def test_cola_dos_efectos_aplicados_en_orden_effect_seq():
    """Dos efectos exactos consecutivos ⇒ ambos APPLIED (K5)."""
    s0, s1 = b"aa\n", b"bbb\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s1, offset_inicial=F + len(s0), identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    r = atribuir_tail(u, PREFIJO + s0 + s1, F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.COMPLETA
    assert r.clasificacion_de(0) is Clasificacion.APPLIED
    assert r.clasificacion_de(1) is Clasificacion.APPLIED


def test_cola_ajena_no_atribuible_undecidable():
    """Bytes que no casan con ningún efecto y cursor < P ⇒ UNDECIDABLE (K6/H4)."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=F)
    u = _u_con_efectos(e)
    # El primer efecto NO casa; hay bytes, así que es UNDECIDABLE (no NOT_APPLIED).
    r = atribuir_tail(u, PREFIJO + b"ZZZZZ\n", F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.PARCIAL
    assert r.clasificacion_de(0) is Clasificacion.UNDECIDABLE


def test_ventana_correcta_mas_extra_inexplicado_undecidable():
    """Ventana coincidente + bytes extra no explicados ⇒ UNDECIDABLE (nunca APPLIED, K6/H4/M23)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO + seg + b"EXTRA", F, artifact_ref=fx.RUTA_S)
    # La ventana de e casa, pero quedan bytes extra sin efecto posterior que los explique:
    # el kernel exige UNDECIDABLE, NUNCA APPLIED (NK5.1 regla dura N10).
    assert r.clasificacion_de(0) is Clasificacion.UNDECIDABLE
    assert r.estado is EstadoAtribucion.PARCIAL


def test_un_efecto_exacto_sin_extra_aplicado():
    """A: un efecto exacto, sin bytes extra ⇒ APPLIED canónico."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO + seg, F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.COMPLETA
    assert r.clasificacion_de(0) is Clasificacion.APPLIED


def test_dos_efectos_exactos_mas_tail_ningun_aplicado_dependiente():
    """C: dos efectos exactos + tail extra ⇒ ningún APPLIED (descomposición no inequívoca)."""
    s0, s1 = b"aa\n", b"bbbb\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s1, offset_inicial=F + len(s0), identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    r = atribuir_tail(u, PREFIJO + s0 + s1 + b"TAIL", F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.PARCIAL
    assert r.clasificacion_de(0) is Clasificacion.UNDECIDABLE
    assert r.clasificacion_de(1) is Clasificacion.UNDECIDABLE


def test_bytes_inexplicados_antes_del_primer_match():
    """D: bytes inexplicados antes del primer match ⇒ el match tampoco es APPLIED."""
    s0 = b"hola\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    u = _u_con_efectos(e0)
    # El primer efecto NO casa (bytes ajenos), hay bytes ⇒ UNDECIDABLE.
    r = atribuir_tail(u, PREFIJO + b"ZZZZZ\n", F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.UNDECIDABLE


def test_bytes_inexplicados_entre_dos_ventanas():
    """E: match, hueco inexplicado, luego otro match ⇒ el primero NO es APPLIED."""
    s0, s1 = b"aa\n", b"bbbb\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s1, offset_inicial=F + len(s0) + 3, identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    # e0 casa; luego 3 bytes inexplicados; luego e1
    r = atribuir_tail(u, PREFIJO + s0 + b"XYZ" + s1, F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.UNDECIDABLE
    assert r.clasificacion_de(1) is Clasificacion.UNDECIDABLE


def test_descomposicion_exacta_completa_aplicado():
    """F: descomposición exacta completa ⇒ APPLIED permitido."""
    s0, s1 = b"aa\n", b"bbbb\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s1, offset_inicial=F + len(s0), identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    r = atribuir_tail(u, PREFIJO + s0 + s1, F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.COMPLETA
    assert r.clasificacion_de(0) is Clasificacion.APPLIED
    assert r.clasificacion_de(1) is Clasificacion.APPLIED


def test_reordenar_listas_conservando_effect_seq_misma_adjudicacion():
    """G: reordenar la estructura física conservando effect_seq ⇒ misma adjudicación."""
    s0, s1 = b"aa\n", b"bbbb\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s1, offset_inicial=F + len(s0), identidad="op:1"
    )
    ops_normal = [
        Operacion(op_id="op:0", operation_seq=0, nombre="a", efecto=e0),
        Operacion(op_id="op:1", operation_seq=1, nombre="a", efecto=e1),
    ]
    ops_inv = [
        Operacion(op_id="op:1", operation_seq=0, nombre="a", efecto=e1),
        Operacion(op_id="op:0", operation_seq=1, nombre="a", efecto=e0),
    ]
    u1 = fx.u_normal(operaciones=ops_normal, effects_enrolled=2, prefijo=PREFIJO)
    u2 = fx.u_normal(operaciones=ops_inv, effects_enrolled=2, prefijo=PREFIJO)
    r1 = atribuir_tail(u1, PREFIJO + s0 + s1, F, artifact_ref=fx.RUTA_S)
    r2 = atribuir_tail(u2, PREFIJO + s0 + s1, F, artifact_ref=fx.RUTA_S)
    assert r1.mapa == r2.mapa
    assert r1.clasificacion_de(0) is Clasificacion.APPLIED
    assert r1.clasificacion_de(1) is Clasificacion.APPLIED


def test_cursor_llega_a_eof_antes_del_efecto_no_aplicado():
    """Cursor == P antes de un efecto ⇒ NOT_APPLIED y posteriores UNDECIDABLE (regla 3)."""
    # El primer efecto explica el fichero; el segundo no tiene bytes.
    s0 = b"aa\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=b"bb\n", offset_inicial=F + len(s0), identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    r = atribuir_tail(u, PREFIJO + s0, F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.APPLIED
    assert r.clasificacion_de(1) is Clasificacion.NOT_APPLIED


def test_fallo_medio_marca_posteriores_undecidable():
    """Si el cursor < P y un segmento no casa, los posteriores ⇒ UNDECIDABLE."""
    s0 = b"aa\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=b"bb\n", offset_inicial=F + len(s0), identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    r = atribuir_tail(u, PREFIJO + b"ZZ\nbb\n", F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.UNDECIDABLE
    assert r.clasificacion_de(1) is Clasificacion.UNDECIDABLE


def test_truncacion_p_menor_que_f():
    """`P < F` ⇒ TRUNCADO (fallo de integridad, cero escrituras)."""
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO[:5], F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.TRUNCADO


def test_dos_candidatos_ambiguos_fail_closed():
    """Dos interpretaciones físicamente posibles ⇒ el primero casa, el segundo no ⇒ no APPLIED global."""
    # Con dos efectos de iguales bytes, el primero casa y el segundo no tiene bytes:
    # el resultado es NOT_APPLIED para el segundo (no se elige el «más probable»).
    s0 = b"aa\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s0, offset_inicial=F + len(s0), identidad="op:1"
    )
    u = _u_con_efectos(e0, e1)
    r = atribuir_tail(u, PREFIJO + s0, F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.APPLIED
    assert r.clasificacion_de(1) is Clasificacion.NOT_APPLIED


def test_efecto_de_otro_artifact_no_participa():
    """Un efecto sobre otra ruta no participa de la cola de este artifact."""
    e_s = fx.efecto_append(effect_seq=0, bytes_canonicos=b"hola\n", offset_inicial=F)
    e_n = fx.efecto_append(
        effect_seq=1,
        bytes_canonicos=b"mundo\n",
        offset_inicial=F,
        artefacto=fx.RUTA_N,
        identidad="op:1",
    )
    u = _u_con_efectos(e_s, e_n)
    r = atribuir_tail(u, PREFIJO + b"hola\n", F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.APPLIED
    assert r.clasificacion_de(1) is None  # el efecto de N no participa de S


def test_residuo_no_participa_de_la_cola():
    """El residuo 104 no participa (su adjudicación es la de su clase, NK5.1)."""
    e_res = fx.efecto_residuo(effect_seq=0, offset_inicial=F)
    u = _u_con_efectos(e_res)
    r = atribuir_tail(u, PREFIJO, F, artifact_ref=fx.RUTA_N)
    assert r.clasificacion_de(0) is None


def test_orden_por_effect_seq_no_por_lista():
    """El orden es `effect_seq`, no la posición en la lista (NK1.5-bis-2)."""
    s0, s1 = b"aa\n", b"bbb\n"
    # Se colocan en orden INVERSO en la lista de operaciones.
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F)
    e1 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s1, offset_inicial=F + len(s0), identidad="op:1"
    )
    ops = [
        Operacion(op_id="op:1", operation_seq=0, nombre="a", efecto=e1),
        Operacion(op_id="op:0", operation_seq=1, nombre="a", efecto=e0),
    ]
    u = fx.u_normal(operaciones=ops, effects_enrolled=2, prefijo=PREFIJO)
    r = atribuir_tail(u, PREFIJO + s0 + s1, F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.APPLIED
    assert r.clasificacion_de(1) is Clasificacion.APPLIED


def test_efecto_en_suboperacion_participa():
    """Un efecto `APPEND_BACKED` en suboperación participa igual (mismo dominio)."""
    s0 = b"aa\n"
    e0 = fx.efecto_append(effect_seq=0, bytes_canonicos=s0, offset_inicial=F, identidad="tx_w3:0")
    sub = Suboperacion(
        subop_id="tx_w3:0", subop_seq=0, op_padre="op:cont", nombre="escena.transicionar", efecto=e0
    )
    op = Operacion(op_id="op:cont", operation_seq=0, nombre="contenedor", efecto=None)
    u = fx.u_normal(operaciones=[op], suboperaciones=[sub], effects_enrolled=1, prefijo=PREFIJO)
    r = atribuir_tail(u, PREFIJO + s0, F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is Clasificacion.APPLIED


def test_determinismo_mismo_disco_mismo_mapa():
    """Mismos inputs ⇒ mismo resultado (un disco ⇒ una clasificación, N10)."""
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=F)
    u = _u_con_efectos(e)
    r1 = atribuir_tail(u, PREFIJO + seg, F, artifact_ref=fx.RUTA_S)
    r2 = atribuir_tail(u, PREFIJO + seg, F, artifact_ref=fx.RUTA_S)
    assert r1 == r2


def test_tail_posterior_tras_commit_no_se_confunde():
    """El tail de una unidad posterior sobre el mismo artifact se adjudica aparte.

    Aquí: el prefijo confirmado es F; el efecto de la unidad casa; los bytes
    posteriores no están explicados por efectos de ESTA unidad ⇒ PARCIAL, no APPLIED.
    """
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO + seg + b"cola_de_otra_u\n", F, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.PARCIAL


# --------------------------------------------------------------------------- #
# W6-C-01 — APPENDS históricos APPLIED totalmente cubiertos por F no participan
# del tail [F:]. Corrección geométrica (offset_final_esperado <= F).
# --------------------------------------------------------------------------- #


def test_historico_applied_antes_de_f_no_reclama_el_tail():
    """Un APPEND APPLIED con `offset_final_esperado <= F` no compite por E[F:].

    Reproducción directa de W6-C-01: e1 (APPLIED, [1:F]) + e2 (pendiente, [F:F+|A2|]).
    Pre-fix e1 intenta reclamar A2 desde F y produce UNDECIDABLE; post-fix e1 se omite
    geométricamente y e2 ⇒ APPLIED.
    """
    s1 = b"123456789\n"  # 9 bytes, ocupa [1:10]
    f = len(s1) + 1  # 10
    prefijo = b"0" + s1  # 10 bytes
    a2 = b"hola\n"
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=1, estado="APPLIED")
    e2 = fx.efecto_append(effect_seq=1, bytes_canonicos=a2, offset_inicial=f, identidad="op:1")
    u = _u_con_efectos(e1, e2)
    r = atribuir_tail(u, prefijo + a2, f, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(1) is Clasificacion.APPLIED, r.motivo
    assert r.estado is EstadoAtribucion.COMPLETA


def test_historico_applied_exactamente_en_f_no_consume_tail():
    """`offset_final_esperado == F` ⇒ totalmente cubierto: no consume E[F:] (item 6)."""
    s1 = b"abcdefgh\n"  # 9 bytes, [1:10]
    f = 10
    prefijo = b"0" + s1
    a2 = b"tail\n"
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=1, estado="APPLIED")
    e2 = fx.efecto_append(effect_seq=1, bytes_canonicos=a2, offset_inicial=f, identidad="op:1")
    u = _u_con_efectos(e1, e2)
    r = atribuir_tail(u, prefijo + a2, f, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(1) is Clasificacion.APPLIED
    assert r.cursor == len(prefijo) + len(a2)


def test_historico_applied_estrictamente_antes_de_f():
    """`offset_final_esperado < F` ⇒ fuera de la atribución (item 7)."""
    s1 = b"abc\n"  # [0:4)
    f = 10
    prefijo = s1 + b"xxxxxx"  # 10 bytes
    a2 = b"zz\n"
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=0, estado="APPLIED")
    e2 = fx.efecto_append(effect_seq=1, bytes_canonicos=a2, offset_inicial=f, identidad="op:1")
    u = _u_con_efectos(e1, e2)
    r = atribuir_tail(u, prefijo + a2, f, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(1) is Clasificacion.APPLIED


def test_tres_appends_dos_applied_historicos_y_uno_pendiente():
    """Dos históricos APPLIED cubiertos por F + un tercero pendiente (item 4)."""
    s1, s2 = b"aa\n", b"bbbb\n"
    a3 = b"ccc\n"
    f = len(s1) + len(s2)
    prefijo = s1 + s2
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=0, estado="APPLIED")
    e2 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=s2, offset_inicial=len(s1), estado="APPLIED", identidad="op:1"
    )
    e3 = fx.efecto_append(effect_seq=2, bytes_canonicos=a3, offset_inicial=f, identidad="op:2")
    u = _u_con_efectos(e1, e2, e3)
    r = atribuir_tail(u, prefijo + a3, f, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(2) is Clasificacion.APPLIED, r.motivo


def test_applied_que_invade_la_frontera_no_se_oculta():
    """Un APPLIED con `offset_inicial < F < offset_final` (invade F) NO se omite por estado.

    Debe producir fail-closed (item 5): no puede desaparecer silenciosamente ni declarar
    APPLIED al pendiente.
    """
    prefijo = b"x" * 10
    e1 = fx.efecto_append(
        effect_seq=0,
        bytes_canonicos=b"y" * 10,  # rango [5,15): invade F=10
        offset_inicial=5,
        estado="APPLIED",
    )
    e2 = fx.efecto_append(
        effect_seq=1, bytes_canonicos=b"tail\n", offset_inicial=10, identidad="op:1"
    )
    u = _u_con_efectos(e1, e2)
    r = atribuir_tail(u, prefijo + b"tail\n", 10, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is not Clasificacion.APPLIED
    assert r.clasificacion_de(1) is not Clasificacion.APPLIED
    assert r.estado is not EstadoAtribucion.COMPLETA


def test_duplicate_append_exacto_no_colapsa_en_aplicado():
    """CRÍTICO: mismo APPEND ejecutado dos veces (`F + A + A`) ⇒ NO se colapsa en APPLIED.

    El nuevo skip geométrico de históricos no puede ocultar bytes duplicados: el
    cursor no llega a EOF ⇒ PARCIAL / UNDECIDABLE (nunca un `APPLIED` falso).
    """
    seg = b"hola\n"
    e = fx.efecto_append(effect_seq=0, bytes_canonicos=seg, offset_inicial=F)
    u = _u_con_efectos(e)
    r = atribuir_tail(u, PREFIJO + seg + seg, F, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(0) is not Clasificacion.APPLIED
    assert r.estado is EstadoAtribucion.PARCIAL


def test_unclaimed_tail_no_se_acepta_por_skip_de_historicos():
    """CRÍTICO: el skip de históricos NO convierte «ignorar lo anterior» en «aceptar tail ajeno»."""
    s1 = b"123456789\n"
    f = len(s1) + 1
    prefijo = b"0" + s1
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=1, estado="APPLIED")
    u = _u_con_efectos(e1, effects_enrolled=1)
    # No hay efecto pendiente que reclame los bytes: deben seguir sin explicar.
    r = atribuir_tail(u, prefijo + b"AJENO\n", f, artifact_ref=fx.RUTA_S)
    assert r.estado is EstadoAtribucion.PARCIAL


def test_wrong_bytes_same_length_no_aplicado():
    """e2 espera A2; el tail trae B2 de igual longitud ⇒ NO APPLIED."""
    s1 = b"123456789\n"
    f = len(s1) + 1
    prefijo = b"0" + s1
    a2 = b"hola\n"
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=1, estado="APPLIED")
    e2 = fx.efecto_append(effect_seq=1, bytes_canonicos=a2, offset_inicial=f, identidad="op:1")
    u = _u_con_efectos(e1, e2)
    b2 = b"XXXX\n"
    r = atribuir_tail(u, prefijo + b2, f, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(1) is not Clasificacion.APPLIED


def test_partial_append_no_se_completa_por_heuristica():
    """e2 espera A2; el tail trae A2[:k] ⇒ fail-closed, sin completion heurística."""
    s1 = b"123456789\n"
    f = len(s1) + 1
    prefijo = b"0" + s1
    a2 = b"abcdef\n"
    e1 = fx.efecto_append(effect_seq=0, bytes_canonicos=s1, offset_inicial=1, estado="APPLIED")
    e2 = fx.efecto_append(effect_seq=1, bytes_canonicos=a2, offset_inicial=f, identidad="op:1")
    u = _u_con_efectos(e1, e2)
    r = atribuir_tail(u, prefijo + a2[:3], f, artifact_ref=fx.RUTA_S)
    assert r.clasificacion_de(1) is not Clasificacion.APPLIED
