"""F-08 — multi-batch durable en una `U NORMAL` (0..N respuestas LLM con tool_calls).

Autoridad: kernel R1-05 NK1.4 (`tool_batches`), NK3-ter (ciclo `*`), NK4.7-bis/ter,
NK8.4, NK12.2 f-quater; PLAN §W7/§W9 (F-08). El repair convierte `U.tool_batch` singular
en `U.tool_batches` **append-only**; cada respuesta del LLM con `tool_calls` aporta **un**
`LLMToolBatch`; el ordinal de invocación es **local** al batch; `effect_seq` es **global**.

Sin `coordinator`: los casos usan el coordinador real sobre `tmp_path`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.planificacion import (
    ErrorPlanificacionUnidad,
    LlamadaLLM,
    PlanInvocacion,
    construir_llm_tool_batch,
)
from dm_agent.estado.validador_u import ContextoValidacion, validar_U
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID
TS = w6.TIMESTAMP


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    return w6.abrir(tmp_path)


def _plan(*, args: dict | None = None, entrada_id: str = "n-fija", contenido: str = "nota"):
    return PlanInvocacion(
        tool="demo.tool",
        args_canonicos=dict(args or {"x": 1}),
        ok=True,
        tool_result_canonico={"r": 1},
        timestamp=TS,
        entradas_n=(
            crear_entrada(CAMPAÑA, "nota", contenido, id=entrada_id, timestamp=TS, sesion_id=SID),
        ),
    )


def _publicar(co, llamadas, response_identity):
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity=response_identity,
        llamadas=llamadas,
    )
    return co.publicar_tool_batch(batch), batch


def _efectos(u):
    out = [o.efecto for o in u.operaciones if o.efecto is not None]
    out += [s.efecto for s in u.suboperaciones]
    return out


def test_tool_batches_vacio_por_defecto(tmp_path: Path) -> None:
    """Sin respuesta con tool_calls, `tool_batches == []` (no `null`, F-08)."""
    co = _setup(tmp_path)
    assert co.leer_unidad().tool_batches == []
    assert w6.leer_pending(tmp_path).tool_batches == []


def test_dos_batches_append_only_y_effect_seq_global(tmp_path: Path) -> None:
    """Dos respuestas con tool_calls ⇒ 2 batches append-only; `effect_seq` global."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    co.ejecutar_invocacion(inv0)

    u1 = co.leer_unidad()
    assert len(u1.tool_batches) == 1
    batch2 = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u1.turno_tx_id,
        response_identity="r1",
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )
    u2 = co.publicar_tool_batch(batch2)
    assert len(u2.tool_batches) == 2
    assert [b.batch_id for b in u2.tool_batches] == [u1.tool_batches[0].batch_id, batch2.batch_id]

    inv2 = u2.tool_batches[1].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(
        inv2, _plan(args={"x": 2}, entrada_id="n1", contenido="nota2")
    )
    u3 = co.ejecutar_invocacion(inv2)
    seqs = sorted(e.effect_seq for e in _efectos(u3))
    # 3 efectos por invocación (tool_call, dominio N, tool_result), GLOBALES a la U.
    assert seqs == [0, 1, 2, 3, 4, 5]
    assert all(str(e.estado) == "APPLIED" for e in _efectos(u3))
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 2
    assert s.count(b'"tool_result"') == 2


def test_ordinal_local_distinta_identidad_entre_batches(tmp_path: Path) -> None:
    """`ordinal=0` en batch #1 y batch #2 ⇒ ordinales locales y `invocation_id` distintos."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    co.ejecutar_invocacion(inv0)
    u1 = co.leer_unidad()
    batch2 = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u1.turno_tx_id,
        response_identity="r1",
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )
    u2 = co.publicar_tool_batch(batch2)
    inv_b1 = u2.tool_batches[0].invocaciones[0]
    inv_b2 = u2.tool_batches[1].invocaciones[0]
    assert inv_b1.ordinal == inv_b2.ordinal == 0
    assert inv_b1.invocation_id != inv_b2.invocation_id


def test_batch2_antes_de_planear_batch1_failclosed(tmp_path: Path) -> None:
    """No se apenda batch #2 si batch #1 tiene invocaciones sin plan (append-only)."""
    co = _setup(tmp_path)
    _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    u1 = co.leer_unidad()
    batch2 = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u1.turno_tx_id,
        response_identity="r1",
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(batch2)
    assert len(co.leer_unidad().tool_batches) == 1


def test_retry_batch_idempotente_no_reañade(tmp_path: Path) -> None:
    """Retry del MISMO batch no re-apenda: cardinidad estable (F-08)."""
    co = _setup(tmp_path)
    _, b1 = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    assert len(u.tool_batches) == 1
    u2 = co.publicar_tool_batch(b1)
    assert len(u2.tool_batches) == 1
    assert u2.tool_batches[0].batch_id == b1.batch_id


def test_validar_u_acepta_dos_batches(tmp_path: Path) -> None:
    """`validar_U` acepta `tool_batches` con varios batches y sus planes (f-quater, F-08)."""
    from dm_agent.estado.validador_u import ContextoValidacion, validar_U

    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    co.ejecutar_invocacion(inv0)
    u1 = co.leer_unidad()
    batch2 = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u1.turno_tx_id,
        response_identity="r1",
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )
    u2 = co.publicar_tool_batch(batch2)
    inv2 = u2.tool_batches[1].invocaciones[0]
    u3 = co.contexto.publicar_invocacion_planificada(
        inv2, _plan(args={"x": 2}, entrada_id="n1", contenido="nota2")
    )
    res = validar_U(ContextoValidacion(campaña_id=CAMPAÑA), u3)
    assert res.ok, res.motivos


def test_plan_huerfano_entre_batches_failclosed(tmp_path: Path) -> None:
    """Un plan cuya invocación no está en NINGÚN batch ⇒ fail-closed (sin plan huérfano)."""
    from dm_agent.esquemas.unidad import Invocacion

    co = _setup(tmp_path)
    _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv = Invocacion(ordinal=0, invocation_id="no-existe", tool_name="demo.tool", args_canonicos={})
    with pytest.raises(ErrorPlanificacionUnidad):
        co.contexto.publicar_invocacion_planificada(inv, _plan())


def test_recovery_cruzada_entre_batches_sin_llm(tmp_path: Path) -> None:
    """Batch #1 completo y batch #2 con plan pero sin resultado ⇒ recovery cierra sin LLM."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    co.ejecutar_invocacion(inv0)
    u1 = co.leer_unidad()
    batch2 = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u1.turno_tx_id,
        response_identity="r1",
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )
    u2 = co.publicar_tool_batch(batch2)
    inv2 = u2.tool_batches[1].invocaciones[0]
    # Plan publicado pero SIN ejecutar: dominio/resultado pendientes (crash tras el plan).
    co.contexto.publicar_invocacion_planificada(
        inv2, _plan(args={"x": 2}, entrada_id="n1", contenido="nota2")
    )
    final = co.reanudar_invocaciones()  # sin RegistroPlanificadores: no toca el LLM
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b'"tool_call"') == 2
    assert s.count(b'"tool_result"') == 2
    assert all(str(e.estado) == "APPLIED" for e in _efectos(final))
    # Idempotente: un segundo recovery no duplica.
    final2 = co.reanudar_invocaciones()
    assert w6.ruta_s(tmp_path).read_bytes() == s
    assert len(final2.tool_batches) == 2


# =========================================================================== #
# F-08 post-review — F1 (batch previo COMPLETO), F2/F5 (validar_U), F6 (versión)
# =========================================================================== #


def _pending_bytes(tmp_path: Path) -> bytes:
    return w6.ruta_pending(tmp_path).read_bytes()


def _batch_b2(co, ident: str = "r1"):
    return construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity=ident,
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )


def _plan_y_parcial(co, inv, *, hasta: str):
    """Publica el plan de `inv` y aplica efectos hasta `hasta` (`tool_call`|`dominio`)."""
    co.contexto.publicar_invocacion_planificada(inv, _plan(args=inv.args_canonicos))
    plan = next(p for p in co.leer_unidad().tool_plans if p.invocation_id == inv.invocation_id)
    co._producir_por_seq(plan.append_tool_call.effect_seq)
    if hasta == "dominio":
        for seq in plan.efectos_previstos:
            co._producir_por_seq(seq)
    return plan


def _u_dos_batches(co):
    """`U` válida con B1 completo (aplicado) y B2 planificado (resultado pendiente)."""
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    co.ejecutar_invocacion(inv0)
    u2 = co.publicar_tool_batch(_batch_b2(co))
    inv2 = u2.tool_batches[1].invocaciones[0]
    return co.contexto.publicar_invocacion_planificada(
        inv2, _plan(args={"x": 2}, entrada_id="n1", contenido="n2")
    )


# --- F1: el batch previo debe estar COMPLETO --------------------------------- #


def test_f1_p1_batch_sin_planes_bloquea_b2(tmp_path: Path) -> None:
    """P1: B1 publicado SIN planes ⇒ B2 reject y 0 writes."""
    co = _setup(tmp_path)
    _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    antes = _pending_bytes(tmp_path)
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(_batch_b2(co))
    assert _pending_bytes(tmp_path) == antes
    assert len(co.leer_unidad().tool_batches) == 1


def test_f1_p2_batch_planificado_sin_aplicar_bloquea_b2(tmp_path: Path) -> None:
    """P2: B1 completamente planificado, efectos `INTENT` ⇒ B2 reject (F-08 residual)."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    co.contexto.publicar_invocacion_planificada(
        u.tool_batches[0].invocaciones[0], _plan(args={"x": 1})
    )
    assert all(str(e.estado) == "INTENT" for e in _efectos(co.leer_unidad()))
    antes = _pending_bytes(tmp_path)
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(_batch_b2(co))
    assert _pending_bytes(tmp_path) == antes


def test_f1_p3_tool_call_aplicado_dominio_pendiente_bloquea_b2(tmp_path: Path) -> None:
    """P3: B1 con `S.tool_call` APPLIED pero dominio pendiente ⇒ B2 reject."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    _plan_y_parcial(co, u.tool_batches[0].invocaciones[0], hasta="tool_call")
    antes = _pending_bytes(tmp_path)
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(_batch_b2(co))
    assert _pending_bytes(tmp_path) == antes


def test_f1_p4_dominio_aplicado_result_pendiente_bloquea_b2(tmp_path: Path) -> None:
    """P4: B1 con dominio APPLIED pero `S.tool_result` pendiente ⇒ B2 reject."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    _plan_y_parcial(co, u.tool_batches[0].invocaciones[0], hasta="dominio")
    antes = _pending_bytes(tmp_path)
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(_batch_b2(co))
    assert _pending_bytes(tmp_path) == antes


def test_f1_p5_batch_completo_permite_b2(tmp_path: Path) -> None:
    """P5: B1 totalmente aplicado (result APPLIED) ⇒ B2 accept."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    co.ejecutar_invocacion(inv0)
    u2 = co.publicar_tool_batch(_batch_b2(co))
    assert len(u2.tool_batches) == 2


def test_f1_p6_retry_identico_idempotente_aunque_incompleto(tmp_path: Path) -> None:
    """P6: republicar B1 idéntico mientras B1 incompleto ⇒ idempotente, 0 writes."""
    co = _setup(tmp_path)
    _, b1 = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    antes = _pending_bytes(tmp_path)
    u2 = co.publicar_tool_batch(b1)
    assert _pending_bytes(tmp_path) == antes
    assert len(u2.tool_batches) == 1


def test_f1_recovery_de_estado_ilegal_tolerado(tmp_path: Path) -> None:
    """`validar_U` NO rechaza «B1 incompleto + B2» (el productor lo prohíbe; recovery lo lee)."""
    co = _setup(tmp_path)
    u, _ = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    inv0 = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    # B2 no se puede crear por API (guard); se fabrica por modelo (fixture) para el probe.
    u1 = co.leer_unidad()
    b2 = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u1.turno_tx_id,
        response_identity="r1",
        llamadas=[LlamadaLLM("demo.tool", {"x": 2})],
    )
    fabricada = u1.model_copy(deep=True)
    fabricada.tool_batches.append(b2)
    res = validar_U(ContextoValidacion(campaña_id=CAMPAÑA), fabricada)
    assert res.ok, res.motivos


# --- F2: plan ↔ invocación validado campo a campo ---------------------------- #


def test_f2_plan_tool_divergente_invalid(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    u = _u_dos_batches(co)
    assert validar_U(ContextoValidacion(campaña_id=CAMPAÑA), u).ok
    m = u.model_copy(deep=True)
    m.tool_plans[0].tool = "otra.tool"
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f2_plan_args_divergentes_invalid(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    u = _u_dos_batches(co)
    m = u.model_copy(deep=True)
    m.tool_plans[0].args_canonicos = {"z": 9}
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f2_plan_ordinal_divergente_invalid(tmp_path: Path) -> None:
    """Cambiar el `invocation_id` de los planes (ordinales [0,1] siguen contiguos) ⇒ INVALID."""
    co = _setup(tmp_path)
    u, _ = _publicar(
        co, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 1})], "r0"
    )
    inv0, inv1 = u.tool_batches[0].invocaciones
    co.contexto.publicar_invocacion_planificada(
        inv0, _plan(args={"x": 1}, entrada_id="a", contenido="a")
    )
    co.ejecutar_invocacion(inv0)
    inv1b = co.leer_unidad().tool_batches[0].invocaciones[1]
    u2 = co.contexto.publicar_invocacion_planificada(
        inv1b, _plan(args={"x": 1}, entrada_id="b", contenido="b")
    )
    assert validar_U(ContextoValidacion(campaña_id=CAMPAÑA), u2).ok
    m = u2.model_copy(deep=True)
    id0, id1 = m.tool_plans[0].invocation_id, m.tool_plans[1].invocation_id
    m.tool_plans[0].invocation_id = id1
    m.tool_plans[1].invocation_id = id0
    # tool/args idénticos: sólo el `ordinal` del plan diverge de su invocación.
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f2_batch_id_equivocado_invalid(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    u = _u_dos_batches(co)
    m = u.model_copy(deep=True)
    m.tool_batches[0].batch_id = "deadbeef"
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


# --- F5: validar_U recomputa batch_id --------------------------------------- #


def test_f5_response_identity_no_recomputable_invalid(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    u = _u_dos_batches(co)
    m = u.model_copy(deep=True)
    m.tool_batches[0].response_identity = "OTRA"
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f5_batch_id_no_recomputable_invalid(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    u = _u_dos_batches(co)
    m = u.model_copy(deep=True)
    m.tool_batches[1].batch_id = "deadbeef"
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f5_batch_id_recomputado_valido(tmp_path: Path) -> None:
    """Un batch con `batch_id` recomputable (coherente con su `response_identity`) es válido."""
    co = _setup(tmp_path)
    u = _u_dos_batches(co)
    from dm_agent.nucleo.identidad import batch_id as _bid

    b0 = u.tool_batches[0]
    assert b0.batch_id == _bid(CAMPAÑA, u.turno_tx_id, b0.response_identity)


# --- F6: versión de esquema ------------------------------------------------- #


def test_f6_version_actual_2(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    assert co.leer_unidad().version_schema == 2


def test_f6_version_1_rechazada(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    m = co.leer_unidad().model_copy(update={"version_schema": 1})
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f6_version_futura_rechazada(tmp_path: Path) -> None:
    co = _setup(tmp_path)
    m = co.leer_unidad().model_copy(update={"version_schema": 99})
    assert not validar_U(ContextoValidacion(campaña_id=CAMPAÑA), m).ok


def test_f6_legacy_tool_batch_singular_rechazado(tmp_path: Path) -> None:
    """Un durable v1 con `tool_batch` singular se rechaza explícitamente (fail-closed)."""
    co = _setup(tmp_path)
    _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})], "r0")
    data = json.loads(w6.ruta_pending(tmp_path).read_text(encoding="utf-8"))
    batch = data.pop("tool_batches")[0]
    data["tool_batch"] = batch
    with pytest.raises(ValidationError):
        TurnoPendiente.model_validate(data)


def test_happy_path_tres_batches(tmp_path: Path) -> None:
    """Happy path F-08: B1(2)+B2(1)+B3(2) — 3 batches, ordinal local, effect_seq global."""
    from dm_agent.nucleo.identidad import invocation_id as _iid

    co = _setup(tmp_path)
    formas = (2, 1, 2)
    for idx, (n, rid) in enumerate(zip(formas, ("r0", "r1", "r2"), strict=True)):
        llamadas = [LlamadaLLM("demo.tool", {"x": idx * 10 + j}) for j in range(n)]
        _, batch = _publicar(co, llamadas, rid)
        for inv in batch.invocaciones:
            co.contexto.publicar_invocacion_planificada(
                inv,
                _plan(
                    args=inv.args_canonicos,
                    entrada_id=f"n{idx}-{inv.ordinal}",
                    contenido=f"c{idx}-{inv.ordinal}",
                ),
            )
            co.ejecutar_invocacion(inv)

    u = co.leer_unidad()
    assert [len(b.invocaciones) for b in u.tool_batches] == list(formas)
    for b in u.tool_batches:
        # ordinal LOCAL por batch (no global).
        assert [i.ordinal for i in b.invocaciones] == list(range(len(b.invocaciones)))
        for inv in b.invocaciones:
            # identidad NK4.7-ter recomputable.
            assert inv.invocation_id == _iid(u.turno_tx_id, b.batch_id, inv.ordinal)
    # effect_seq GLOBAL y contiguo en toda la U.
    seqs = sorted(e.effect_seq for e in _efectos(u))
    assert seqs == list(range(len(seqs)))
    assert all(str(e.estado) == "APPLIED" for e in _efectos(u))
