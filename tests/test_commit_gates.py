"""Gates del COMMIT pre-fix ausentes: cobertura contigua (K-C1) y `validar_U` (K-C2).

Cubre las regresiones que el review exigió: un evento VÁLIDO no reclamado en el prefijo
`E[0:O]` bloquea el COMMIT (NK9.2 paso 4-bis/NK7.2), y una `U` cuya forma `validar_U`
rechaza (NK6.4 C/N2, p.ej. `NORMAL COMPLETA` sin el cierre `S.assistant`, NK12.2 e-ter)
no puede confirmarse ni reconciliarse. Todo fail-closed con **cero escrituras**.

Autoridad: kernel R1-05 NK6.4/NK9.2/NK9.3/NK12.2/NK7.2/N2; corrección del review W5.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.estado.commit import (
    ErrorPrepareIlegal,
    cobertura_contigua_eventos,
    gate_completitud,
    medir_prefijo_precommit,
    validar_u_gate,
)
from dm_agent.estado.reconciliacion import (
    DesenlaceReconciliacion,
    reconciliar_unidad_existente,
)
from dm_agent.estado.validador_u import ContextoValidacion, validar_U
from tests._r1_05_harness import w5


def _turno(raiz: Path) -> int:
    return json.loads(w5.ruta_m(raiz).read_text(encoding="utf-8"))["turno"]


def _n_eventos(raiz: Path) -> int:
    return len(w5.eventos_de(w5.ruta_e(raiz)))


# --------------------------------------------------------------------------- #
# K-C1 — COBERTURA CONTIGUA (NK9.2 paso 4-bis / NK7.2)
# --------------------------------------------------------------------------- #


def test_c1_a_evento_ajeno_al_principio_bloquea(tmp_path: Path) -> None:
    """C1-A: evento VÁLIDO no reclamado al principio de `[0:O]` ⇒ COMMIT BLOQUEADO."""
    m = w5.unidad_lista_para_commit(tmp_path)
    w5.escribir_evento_ajeno_en_e(tmp_path)
    u = m.coordinador.leer_unidad()
    o = medir_prefijo_precommit(w5.ruta_e(tmp_path)).offset
    assert cobertura_contigua_eventos(u, tmp_path, o=o)[0] is False
    with pytest.raises(ErrorPrepareIlegal):
        m.coordinador.commit_unidad(u, timestamp="t")
    # Cero escrituras: `M` predecesor, `C` no apendado, `U` intacta.
    assert _turno(tmp_path) == 0
    assert _n_eventos(tmp_path) == 1  # sólo el evento ajeno, ningún commit event
    assert w5.ruta_pending(tmp_path).is_file()


def test_c1_b_evento_ajeno_entre_reclamados_bloquea(tmp_path: Path) -> None:
    """C1-B: un evento ajeno ENTRE dos reclamados también bloquea (no sólo el primero)."""
    tmp_path.mkdir(exist_ok=True)
    w5.campaña_con_predecesor_confirmado(tmp_path)  # `prev` reclamado por M
    # El cobertor debe aceptar el prefijo con `prev`; añadimos un ajeno después y ANTES del C.
    co = w5.unidad_normal_canonica_sobre_predecesor(tmp_path)
    u = co.leer_unidad()
    o_antes = medir_prefijo_precommit(w5.ruta_e(tmp_path)).offset
    assert cobertura_contigua_eventos(u, tmp_path, o=o_antes)[0] is True  # `prev` reclamado
    w5.escribir_evento_ajeno_en_e(tmp_path, evento_id="ajeno-medio")
    o_despues = medir_prefijo_precommit(w5.ruta_e(tmp_path)).offset
    assert cobertura_contigua_eventos(u, tmp_path, o=o_despues)[0] is False
    with pytest.raises(ErrorPrepareIlegal):
        co.commit_unidad(u, timestamp="t")
    assert w5.ruta_pending(tmp_path).is_file()


def test_c1_c_evento_ajeno_al_final_de_prefijo_bloquea(tmp_path: Path) -> None:
    """C1-C: evento ajeno al FINAL de `[0:O]` ⇒ bloqueado, y retry sigue bloqueado (0 writes)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    w5.escribir_evento_ajeno_en_e(tmp_path, evento_id="ajeno-final")
    u = m.coordinador.leer_unidad()
    with pytest.raises(ErrorPrepareIlegal):
        m.coordinador.commit_unidad(u, timestamp="t")
    # Retry con el mismo disco: sigue bloqueado, cero escrituras.
    u2 = m.coordinador.leer_unidad()
    with pytest.raises(ErrorPrepareIlegal):
        m.coordinador.commit_unidad(u2, timestamp="t2")
    assert _turno(tmp_path) == 0
    assert _n_eventos(tmp_path) == 1
    assert w5.ruta_pending(tmp_path).is_file()


def test_c1_d_todos_reclamados_pasa(tmp_path: Path) -> None:
    """C1-D: si TODOS los eventos del prefijo están reclamados, el gate pasa y commitea."""
    w5.campaña_con_predecesor_confirmado(tmp_path)
    co = w5.unidad_normal_canonica_sobre_predecesor(tmp_path)
    resultado = co.commit_unidad(co.leer_unidad(), timestamp="t")
    assert resultado.preflight.value == "PREDECESSOR"
    assert _turno(tmp_path) == 1
    assert not w5.ruta_pending(tmp_path).exists()


def test_c1_e_reconciliation_tambien_bloquea(tmp_path: Path) -> None:
    """C1-E: `reconciliar_unidad_existente` NO salta la cobertura (una autoridad del gate)."""
    m = w5.unidad_lista_para_commit(tmp_path)
    w5.escribir_evento_ajeno_en_e(tmp_path)
    r = reconciliar_unidad_existente(m.coordinador, m.coordinador.leer_unidad(), timestamp="t")
    assert r.desenlace is DesenlaceReconciliacion.RECHAZADO
    assert _turno(tmp_path) == 0
    assert w5.ruta_pending(tmp_path).is_file()


def test_c1_cobertura_es_prefijo_0_o_no_eof(tmp_path: Path) -> None:
    """La cobertura evalúa `E[0:O]`, no el EOF: el commit event del propio commit no cuenta."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    o = medir_prefijo_precommit(w5.ruta_e(tmp_path)).offset  # E aún sin C
    assert cobertura_contigua_eventos(u, tmp_path, o=o)[0] is True
    m.coordinador.commit_unidad(u, timestamp="t")
    # Tras el commit, `[0:O]` sigue cubierto (el `C` vive más allá de O).
    assert cobertura_contigua_eventos(u, tmp_path, o=o)[0] is True


# --------------------------------------------------------------------------- #
# W9-FINAL-C1 — historia confirmada REAL del predecesor (`ConfirmedEventAnchor`)
# --------------------------------------------------------------------------- #
#
# El predecesor real (commit efectivo) deja `M` con `(O, H, CID, C)` verificable. La
# unidad siguiente NO vuelve a reclamar la historia ya confirmada, pero la cola nueva
# `E[O+len(C):O_precommit]` debe quedar enteramente reclamada (K-C1 preservado).


def test_c1_f_historia_real_no_se_reclama(tmp_path: Path) -> None:
    """Con un ancla REAL, la unidad siguiente NO reclama el commit histórico (C1)."""
    e_bytes = w5.campaña_con_commit_real(tmp_path)
    assert w5.leer_m(tmp_path).evento_confirmado_id is not None
    co = w5.abrir_unidad_normal_sobre(tmp_path)
    u = co.leer_unidad()
    assert cobertura_contigua_eventos(u, tmp_path, o=len(e_bytes))[0] is True


def test_c1_g_rogue_tras_commit_real_bloquea(tmp_path: Path) -> None:
    """Un rogue DESPUÉS del commit real y ANTES del próximo `C` bloquea (no se ignora)."""
    w5.campaña_con_commit_real(tmp_path)
    co = w5.abrir_unidad_normal_sobre(tmp_path)
    w5.escribir_evento_ajeno_en_e(tmp_path, evento_id="rogue-post-C")
    u = co.leer_unidad()
    o = len(w5.ruta_e(tmp_path).read_bytes())
    ok, motivo = cobertura_contigua_eventos(u, tmp_path, o=o)
    assert ok is False and "rogue-post-C" in motivo


def test_c1_h_prefijo_confirmado_alterado_falla_cerrado(tmp_path: Path) -> None:
    """H mismatch: un byte del prefijo confirmado cambia a igual longitud ⇒ fail-closed.

    Se muta `"x"`→`"y"` (JSON sigue válido y el `id` del evento se conserva), de modo
    que el ÚNICO detector posible es la huella `H`: sin comprobarla, la cobertura
    aceptaría el prefijo alterado.
    """
    w5.campaña_con_predecesor_confirmado(tmp_path)
    co = w5.unidad_normal_canonica_sobre_predecesor(tmp_path)
    u = co.leer_unidad()
    ruta = w5.ruta_e(tmp_path)
    datos = ruta.read_bytes()
    assert b'"x"' in datos
    ruta.write_bytes(datos.replace(b'"x"', b'"y"', 1))
    ok, motivo = cobertura_contigua_eventos(u, tmp_path, o=len(datos))
    assert ok is False and ("alterado" in motivo or "H mismatch" in motivo)


def test_c1_i_commit_event_ausente_falla_cerrado(tmp_path: Path) -> None:
    """El commit event real desaparece (`E` truncado en `O`) ⇒ fail-closed."""
    w5.campaña_con_commit_real(tmp_path)
    co = w5.abrir_unidad_normal_sobre(tmp_path)
    m = w5.leer_m(tmp_path)
    o = m.eventos_byte_offset or 0
    w5.ruta_e(tmp_path).write_bytes(w5.ruta_e(tmp_path).read_bytes()[:o])
    ok, motivo = cobertura_contigua_eventos(co.leer_unidad(), tmp_path, o=o)
    assert ok is False


def test_c1_j_commit_event_parcial_falla_cerrado(tmp_path: Path) -> None:
    """El commit event real queda partido (sin `\\n` final) ⇒ fail-closed."""
    e_bytes = w5.campaña_con_commit_real(tmp_path)
    co = w5.abrir_unidad_normal_sobre(tmp_path)
    m = w5.leer_m(tmp_path)
    o = m.eventos_byte_offset or 0
    w5.ruta_e(tmp_path).write_bytes(e_bytes[: o + max(1, (len(e_bytes) - o) // 2)])
    ok, _motivo = cobertura_contigua_eventos(co.leer_unidad(), tmp_path, o=o)
    assert ok is False


def test_c1_k_commit_event_sustituido_falla_cerrado(tmp_path: Path) -> None:
    """El registro en `O` deja de ser el commit del predecesor (CID no está en el prefijo)
    ⇒ fail-closed (no se traga como cola nueva)."""
    w5.campaña_con_commit_real(tmp_path)
    co = w5.abrir_unidad_normal_sobre(tmp_path)
    m = w5.leer_m(tmp_path)
    o = m.eventos_byte_offset or 0
    ruta = w5.ruta_e(tmp_path)
    datos = bytearray(ruta.read_bytes())
    cid = (m.evento_confirmado_id or "").encode()
    pos = bytes(datos).find(cid, o)
    assert pos >= 0
    datos[pos : pos + len(cid)] = b"x" * len(cid)
    ruta.write_bytes(bytes(datos))
    ok, _motivo = cobertura_contigua_eventos(co.leer_unidad(), tmp_path, o=len(datos))
    assert ok is False


def test_c1_l_commit_event_datos_divergentes_falla_cerrado(tmp_path: Path) -> None:
    """`C.datos` load-bearing divergente de `M` (mismo `id`, prefijo intacto) ⇒ fail-closed:
    sólo la verificación canónica del ancla lo detecta."""
    w5.campaña_con_commit_real(tmp_path)
    co = w5.abrir_unidad_normal_sobre(tmp_path)
    ruta = w5.ruta_e(tmp_path)
    datos = ruta.read_bytes()
    assert b'"turno":1' in datos
    ruta.write_bytes(datos.replace(b'"turno":1', b'"turno":2', 1))
    ok, _motivo = cobertura_contigua_eventos(co.leer_unidad(), tmp_path, o=len(datos))
    assert ok is False


# --------------------------------------------------------------------------- #
# K-C2 — `validar_U` (NK6.4 C / N2)
# --------------------------------------------------------------------------- #


def test_c2_a_normal_sin_cierre_no_commitea(tmp_path: Path) -> None:
    """C2-A: `NORMAL COMPLETA` sin `S.assistant` ⇒ `validar_U` false ⇒ COMMIT bloqueado."""
    w5.montar_campaña(tmp_path)
    co = w5.unidad_normal_sin_cierre(tmp_path)
    u = co.leer_unidad()
    # `gate_completitud` es vacuamente True, pero `validar_U` la rechaza (e-ter).
    assert gate_completitud(u)[0] is True
    assert validar_U(ContextoValidacion(campaña_id=w5.CAMPAÑA), u).ok is False
    ok, motivo = validar_u_gate(u, w5.CAMPAÑA)
    assert ok is False and "validar_U" in motivo
    with pytest.raises(ErrorPrepareIlegal):
        co.commit_unidad(u, timestamp="t")
    assert _turno(tmp_path) == 0
    assert w5.ruta_pending(tmp_path).is_file()


def test_c2_b_reconciliation_sin_cierre_no_reconcilia(tmp_path: Path) -> None:
    """C2-B: la misma `U` por reconciliación ⇒ NO `RECONCILIADO`."""
    w5.montar_campaña(tmp_path)
    co = w5.unidad_normal_sin_cierre(tmp_path)
    r = reconciliar_unidad_existente(co, co.leer_unidad(), timestamp="t")
    assert r.desenlace is DesenlaceReconciliacion.RECHAZADO
    assert _turno(tmp_path) == 0


def test_c2_c_normal_canonico_commitea(tmp_path: Path) -> None:
    """C2-C: `NORMAL` canónico con cierre `S.assistant` ⇒ gate pasa y commitea."""
    m = w5.unidad_lista_para_commit(tmp_path)
    u = m.coordinador.leer_unidad()
    assert validar_u_gate(u, w5.CAMPAÑA)[0] is True
    resultado = m.coordinador.commit_unidad(u, timestamp="t")
    assert resultado.preflight.value == "PREDECESSOR"
    assert _turno(tmp_path) == 1


def test_c2_d_normal_rol_erroneo_no_commitea(tmp_path: Path) -> None:
    """C2-D: `NORMAL COMPLETA` con rol `user` (no `assistant`) ⇒ bloqueado (e-ter)."""
    w5.montar_campaña(tmp_path)
    co = w5.unidad_normal_rol_erroneo(tmp_path)
    with pytest.raises(ErrorPrepareIlegal):
        co.commit_unidad(co.leer_unidad(), timestamp="t")
    assert _turno(tmp_path) == 0


def test_c2_e_preparar_commit_publico_tambien_bloquea(tmp_path: Path) -> None:
    """C2-E: `preparar_commit` (entrada pública) aplica `validar_U` antes de TARGET."""
    w5.montar_campaña(tmp_path)
    co = w5.unidad_normal_sin_cierre(tmp_path)
    with pytest.raises(ErrorPrepareIlegal):
        co.preparar_commit(co.leer_unidad(), timestamp="t")
    # Cero escrituras de preparación: la `U` sigue CLASE-A.
    u = co.leer_unidad()
    assert "commit_event" not in u.model_fields_set


# --------------------------------------------------------------------------- #
# Cross-gate: ambos fallan ⇒ cero escrituras
# --------------------------------------------------------------------------- #


def test_cross_gate_ambos_fallan_cero_escrituras(tmp_path: Path) -> None:
    """`validar_U` false + cobertura false ⇒ 0 escrituras (el primer gate corta)."""
    w5.montar_campaña(tmp_path)
    co = w5.unidad_normal_sin_cierre(tmp_path)  # validar_U false
    w5.escribir_evento_ajeno_en_e(tmp_path)  # cobertura false
    u = co.leer_unidad()
    with pytest.raises(ErrorPrepareIlegal):
        co.commit_unidad(u, timestamp="t")
    assert _turno(tmp_path) == 0
    assert w5.ruta_pending(tmp_path).is_file()


# --------------------------------------------------------------------------- #
# Success non-regression a través de los gates
# --------------------------------------------------------------------------- #


def test_success_path_completo_con_gates(tmp_path: Path) -> None:
    """El caso canónico (validar_U ok + cobertura ok + frontier ok) sigue commiteando."""
    from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado

    m = w5.unidad_lista_para_commit(tmp_path)
    resultado = m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t")
    assert resultado.preflight.value == "PREDECESSOR"
    assert resultado.despachos == 1
    M = w5.leer_m(tmp_path)
    e_bytes = w5.ruta_e(tmp_path).read_bytes()
    assert verificar_commit_event_confirmado(M, e_bytes).ok
    assert not w5.ruta_pending(tmp_path).exists()


# --------------------------------------------------------------------------- #
# K-M1 — boundary W5/W11: strict EOF (0.b) es de W11; W5 confirma el ancla
# --------------------------------------------------------------------------- #


def test_km1_w5_confirma_ancla_con_tail_corrupto_boundary(tmp_path: Path) -> None:
    """Boundary K-M1: `M` + `C` correcto en `O` + cola CORRUPTA ⇒ W5 clasifica `TARGET`.

    El ancla (`ConfirmedEventAnchor`, NK1.3 r.1-bis) identifica `C` en `O` y su integridad
    **no** depende de la cola: NK9.4 prohíbe exigir `len(E)==O`. La validez física a EOF
    (gate 0.b, NK8.3) pertenece a `RECUPERAR_UNIDAD` (**W11**), que fail-closed antes de
    recuperar. Este test congela el reparto de responsabilidades: W5 cierra el commit
    físico demostrado; W11 rechaza el storage estructuralmente corrupto en el arranque.

    `validar_eventos_estricto` (W2b) SÍ marca la cola corrupta como no-válida: se aserta
    para documentar que la autoridad física lo ve, aunque W5 no sea su consumidor.
    """
    from dm_agent.estado.commit import Preflight
    from dm_agent.estado.validacion_estricta import validar_eventos_estricto

    m = w5.unidad_lista_para_commit(tmp_path)
    m.coordinador.preparar_commit(m.coordinador.leer_unidad(), timestamp="t")
    u = m.coordinador.leer_unidad()
    from dm_agent.estado.commit import recomponer_target

    target = recomponer_target(u, tmp_path, commit_id=u.commit_event["id"])
    w5.ruta_m(tmp_path).write_text(target.estado.model_dump_json(indent=2), encoding="utf-8")
    from dm_agent.esquemas.evento import Evento

    ev = Evento.model_validate(u.commit_event)
    w5.ruta_e(tmp_path).write_bytes(ev.model_dump_json().encode() + b"\n")
    # Cola corrupta tras `C`.
    w5.ruta_e(tmp_path).write_bytes(w5.ruta_e(tmp_path).read_bytes() + b"\x00basura")

    # (B) W2b ve el storage como NO válido a EOF.
    assert validar_eventos_estricto(w5.ruta_e(tmp_path), E_campaña=w5.CAMPAÑA).veredicto != "OK"
    # (A) El ancla W3 identifica `C` en `O` (independiente de la cola).
    assert m.coordinador.preflight_commit(m.coordinador.leer_unidad()) is Preflight.TARGET
    # (C) W5 cierra el commit físico demostrado; W11 es el dueño del gate 0.b.
    resultado = m.coordinador.commit_unidad(m.coordinador.leer_unidad(), timestamp="t2")
    assert resultado.preflight is Preflight.TARGET
    assert resultado.despachos == 0
    assert not w5.ruta_pending(tmp_path).exists()
