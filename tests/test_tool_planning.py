"""Planificación durable de tool calls (W7) — `LLMToolBatch` + `ToolInvocationPlan`.

Cubre: identidad determinista del batch y de la invocación, orden y cardinalidad,
publicación append-only/idempotente, fail-closed ante contenido divergente, ausencia
de ejecución accidental (PLAN ≠ APPLY) y el boundary de prefijo futuro de W6.

Autoridad: kernel R1-05 NK4.7-bis/NK4.7-ter/NK4.7-quater; PLAN §W7.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.esquemas.unidad import LLMToolBatch
from dm_agent.estado.planificacion import (
    ErrorPlanificacionUnidad,
    LlamadaLLM,
    PlanInvocacion,
    construir_llm_tool_batch,
)
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
SID = w6.SID
TS = w6.TIMESTAMP


def _setup(tmp_path: Path):
    w6.montar_campaña(tmp_path)
    return w6.abrir(tmp_path)


def _plan(
    tool: str = "demo.tool",
    *,
    args: dict | None = None,
    resultado: dict | None = None,
    con_dominio: bool = True,
    entrada_id: str = "n-fija",
    contenido: str = "una nota",
) -> PlanInvocacion:
    entradas = ()
    if con_dominio:
        entradas = (
            crear_entrada(
                CAMPAÑA,
                "nota",
                contenido,
                id=entrada_id,
                timestamp=TS,
                sesion_id=SID,
            ),
        )
    return PlanInvocacion(
        tool=tool,
        args_canonicos=dict(args or {"x": 1}),
        ok=True,
        tool_result_canonico=dict(resultado or {"r": 1}),
        timestamp=TS,
        entradas_n=entradas,
    )


def _publicar_batch(co, llamadas, response_identity="r0"):
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity=response_identity,
        llamadas=llamadas,
    )
    return co.publicar_tool_batch(batch), batch


# --------------------------------------------------------------------------- #
# Identidad y orden del batch
# --------------------------------------------------------------------------- #


def test_batch_identidad_determinista() -> None:
    """Mismo `(campaña, tx, response_identity, orden)` ⇒ mismos ids (NK4.7-ter)."""
    a = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[LlamadaLLM("t.a", {"x": 1}, "call_1")],
    )
    b = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[LlamadaLLM("t.a", {"x": 1}, "call_1")],
    )
    assert a.batch_id == b.batch_id
    assert [i.invocation_id for i in a.invocaciones] == [i.invocation_id for i in b.invocaciones]


def test_batch_identidad_depende_de_response_identity() -> None:
    """Distinta respuesta ⇒ distinto `batch_id` (identidad estable, no accidental)."""
    a = construir_llm_tool_batch(
        campaña_id="c", turno_tx_id="tx", response_identity="r0", llamadas=[LlamadaLLM("t.a", {})]
    )
    b = construir_llm_tool_batch(
        campaña_id="c", turno_tx_id="tx", response_identity="r1", llamadas=[LlamadaLLM("t.a", {})]
    )
    assert a.batch_id != b.batch_id


def test_batch_preserva_orden_emitido() -> None:
    """A,B,C permanece A,B,C y NO se ordena por nombre/id/timestamp (NK4.7-bis)."""
    b = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[
            LlamadaLLM("z.tool", {"a": 1}, "c1"),
            LlamadaLLM("a.tool", {"a": 2}, "c2"),
            LlamadaLLM("m.tool", {"a": 3}, "c3"),
        ],
    )
    assert [i.ordinal for i in b.invocaciones] == [0, 1, 2]
    assert [i.tool_name for i in b.invocaciones] == ["z.tool", "a.tool", "m.tool"]


def test_batch_invertido_no_es_equivalente() -> None:
    """C,B,A no es equivalente a A,B,C: la identidad por ordinal lo refleja."""
    a = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[LlamadaLLM("t.a", {}), LlamadaLLM("t.b", {})],
    )
    b = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[LlamadaLLM("t.b", {}), LlamadaLLM("t.a", {})],
    )
    assert [i.tool_name for i in a.invocaciones] != [i.tool_name for i in b.invocaciones]
    assert a.model_dump() != b.model_dump()


def test_batch_vacio_rechazado() -> None:
    """Una respuesta sin `tool_calls` no construye batch (deja `tool_batches=[]`)."""
    with pytest.raises(ErrorPlanificacionUnidad):
        construir_llm_tool_batch(
            campaña_id="c", turno_tx_id="tx", response_identity="r", llamadas=[]
        )


def test_duplicate_model_tool_call_id_se_preserva() -> None:
    """Dos calls con el MISMO `model_tool_call_id` no se colapsan: ids propios."""
    b = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[LlamadaLLM("t.a", {"x": 1}, "dup"), LlamadaLLM("t.b", {"x": 2}, "dup")],
    )
    assert [i.model_tool_call_id for i in b.invocaciones] == ["dup", "dup"]
    assert b.invocaciones[0].invocation_id != b.invocaciones[1].invocation_id


def test_same_content_distintos_ids_conserva_cardinalidad() -> None:
    """Dos calls idénticas salvo el id del modelo: se conservan ambas (NK4.7-bis)."""
    b = construir_llm_tool_batch(
        campaña_id="c",
        turno_tx_id="tx",
        response_identity="r",
        llamadas=[LlamadaLLM("t.a", {"x": 1}, "a"), LlamadaLLM("t.a", {"x": 1}, "b")],
    )
    assert len(b.invocaciones) == 2


# --------------------------------------------------------------------------- #
# Batch durable
# --------------------------------------------------------------------------- #


def test_publicar_batch_durable_y_cardinalidad(tmp_path: Path) -> None:
    """El batch queda durable con los 3 ordinales en orden (NK4.7-bis regla 1)."""
    co = _setup(tmp_path)
    u, batch = _publicar_batch(
        co,
        [LlamadaLLM("t.a", {"i": 0}), LlamadaLLM("t.b", {"i": 1}), LlamadaLLM("t.c", {"i": 2})],
    )
    assert u.tool_batches
    assert u.tool_batches[0].batch_id == batch.batch_id
    assert [i.tool_name for i in u.tool_batches[0].invocaciones] == ["t.a", "t.b", "t.c"]
    # Durable: el pending en disco lleva el mismo batch (round-trip canónico).
    assert w6.leer_pending(tmp_path).tool_batches[0] == u.tool_batches[0]


def test_publicar_batch_es_idempotente(tmp_path: Path) -> None:
    """Repetir el mismo batch no cambia `U` (retry idempotente)."""
    co = _setup(tmp_path)
    u1, batch = _publicar_batch(co, [LlamadaLLM("t.a", {"i": 0})])
    u2 = co.publicar_tool_batch(batch)
    assert u2.tool_batches[0] == u1.tool_batches[0]
    assert u2.effects_enrolled == u1.effects_enrolled == 0


def test_publicar_batch_divergente_failclosed(tmp_path: Path) -> None:
    """Mismo `batch_id` con invocaciones distintas ⇒ fail-closed, sin sobrescribir."""
    co = _setup(tmp_path)
    _publicar_batch(co, [LlamadaLLM("t.a", {"i": 0})])
    u = co.leer_unidad()
    original = u.tool_batches[0]
    otro = original.model_copy(deep=True)
    otro.invocaciones[0].tool_name = "t.otra"
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(otro)
    assert co.leer_unidad().tool_batches[0] == original


def test_batch_identidad_no_determinista_failclosed(tmp_path: Path) -> None:
    """Un `batch_id` que no deriva del namespace canónico ⇒ fail-closed (NK4.7-ter)."""
    co = _setup(tmp_path)
    u, batch = _publicar_batch(co, [LlamadaLLM("t.a", {})])
    malo = batch.model_copy(deep=True)
    malo.batch_id = "0" * 32
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(malo)


# --------------------------------------------------------------------------- #
# ToolInvocationPlan: append-only, ordinales, idempotencia
# --------------------------------------------------------------------------- #


def test_plan_publicado_antes_de_efectos_y_no_ejecuta(tmp_path: Path) -> None:
    """Plan + INTENT de `S.tool_call`/`N`; el `S.tool_result` NO se ejecuta (PLAN≠APPLY)."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    s_antes = w6.ruta_s(tmp_path).read_bytes()
    n_antes = w6.ruta_n(tmp_path).read_bytes()

    u2 = co.contexto.publicar_invocacion_planificada(inv, _plan())
    assert len(u2.tool_plans) == 1
    plan = u2.tool_plans[0]
    # Los efectos del plan: `S.tool_call` (base) y un dominio N.
    assert plan.effect_seq_base == 0
    assert plan.efectos_previstos == [1]
    assert plan.tool_result_effect_seq == 2
    # Planning NO escribe: ni `S` ni `N` cambian (0 side effects).
    assert w6.ruta_s(tmp_path).read_bytes() == s_antes
    assert w6.ruta_n(tmp_path).read_bytes() == n_antes
    # Los efectos inscritos están en INTENT (no APPLIED).
    efectos = [o.efecto for o in u2.operaciones if o.efecto] + [s.efecto for s in u2.suboperaciones]
    assert {e.effect_seq for e in efectos} == {0, 1}
    assert all(str(e.estado) == "INTENT" for e in efectos)
    # El `S.tool_result` NO está inscrito todavía (receta, no INTENT): NO PREFIX FUTURE.
    assert all(e.effect_seq != 2 for e in efectos)


def test_plan_ordinales_contiguos_failclosed(tmp_path: Path) -> None:
    """Publicar el plan del ordinal 1 sin el 0 ⇒ fail-closed (append-only contiguo)."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(
        co, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 2})]
    )
    inv1 = u.tool_batches[0].invocaciones[1]
    with pytest.raises(ErrorPlanificacionUnidad):
        co.contexto.publicar_invocacion_planificada(inv1, _plan(args={"x": 2}))


def test_plan_retry_no_duplica(tmp_path: Path) -> None:
    """Retry 3× del mismo plan: 1 batch, N planes exactos, sin duplicados."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(
        co, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 2})]
    )
    plan0 = _plan(args={"x": 1}, entrada_id="n0", contenido="n0")
    inv0 = u.tool_batches[0].invocaciones[0]
    for _ in range(3):
        co.contexto.publicar_invocacion_planificada(inv0, plan0)
    final = co.leer_unidad()
    assert len(final.tool_plans) == 1
    assert final.effects_enrolled == 2
    assert len(final.tool_batches[0].invocaciones) == 2


def test_plan_mismo_id_contenido_distinto_failclosed(tmp_path: Path) -> None:
    """Mismo `invocation_id` con resultado distinto ⇒ fail-closed, sin overwrite."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan(resultado={"r": 1}))
    with pytest.raises(ErrorPlanificacionUnidad):
        co.contexto.publicar_invocacion_planificada(inv, _plan(resultado={"r": 999}))
    assert co.leer_unidad().tool_plans[0].tool_result_canonico["resultado"] == {"r": 1}


def test_plan_sin_batch_failclosed(tmp_path: Path) -> None:
    """No se publica un plan huérfano sin `tool_batches` (NK4.7-bis)."""
    co = _setup(tmp_path)
    # Construir una Invocacion a mano (fuera de todo batch durable).
    from dm_agent.esquemas.unidad import Invocacion

    inv = Invocacion(ordinal=0, invocation_id="x", tool_name="demo.tool", args_canonicos={})
    with pytest.raises(ErrorPlanificacionUnidad):
        co.contexto.publicar_invocacion_planificada(inv, _plan())


def test_plan_invocacion_ajena_al_batch_failclosed(tmp_path: Path) -> None:
    """Un plan de una invocación que no está en el batch ⇒ fail-closed."""
    co = _setup(tmp_path)
    u, batch = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    from dm_agent.esquemas.unidad import Invocacion

    inv = Invocacion(
        ordinal=0, invocation_id="no-existe", tool_name="demo.tool", args_canonicos={"x": 1}
    )
    with pytest.raises(ErrorPlanificacionUnidad):
        co.contexto.publicar_invocacion_planificada(inv, _plan())


def test_plan_publicado_valida_u(tmp_path: Path) -> None:
    """`validar_U` acepta `tool_batches`/`tool_plans` coherentes (f-quater, NK12.2)."""
    from dm_agent.estado.validador_u import ContextoValidacion, validar_U

    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    u2 = co.contexto.publicar_invocacion_planificada(inv, _plan())
    res = validar_U(ContextoValidacion(campaña_id=CAMPAÑA), u2)
    assert res.ok


# --------------------------------------------------------------------------- #
# NO ejecución accidental y boundary W6
# --------------------------------------------------------------------------- #


def test_planificar_no_produce_tool_result_ni_side_effects(tmp_path: Path) -> None:
    """Planificar una invocación mutante NO produce `S.tool_result` ni toca `N`."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan())
    assert w6.ruta_n(tmp_path).read_bytes() == b""
    s = w6.ruta_s(tmp_path).read_bytes()
    assert b"tool_result" not in s
    assert b"tool_call" not in s  # tampoco el tool_call físico: sólo INTENT en U


def test_boundary_w6_solo_un_intent_append_por_stream(tmp_path: Path) -> None:
    """Tras planificar, NO hay dos INTENT APPEND sobre `S` (NO PREFIX FUTURE, W6-m-02)."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    u2 = co.contexto.publicar_invocacion_planificada(inv, _plan())
    intents_s = [
        o.efecto
        for o in u2.operaciones
        if o.efecto is not None
        and o.efecto.prueba.artefacto.endswith(".jsonl")
        and str(o.efecto.estado) == "INTENT"
    ]
    assert len(intents_s) == 1  # sólo el S.tool_call; el tool_result es receta


def test_no_segundo_intent_s_antes_de_applied(tmp_path: Path) -> None:
    """Planificar la 2.ª invocación con el `S.tool_call` de la 1.ª sin `APPLIED` ⇒ fail-closed.

    Es la frontera de W6-m-02 aplicada a W7: no se prepara un segundo `INTENT` APPEND
    sobre `S` mientras el primero no está materializado (NO PREFIX FUTURE).
    """
    from dm_agent.estado.commit import ErrorPrepareIlegal

    co = _setup(tmp_path)
    u, _ = _publicar_batch(
        co, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 2})]
    )
    inv0, inv1 = u.tool_batches[0].invocaciones
    co.contexto.publicar_invocacion_planificada(inv0, _plan(args={"x": 1}))
    # La 1.ª no está aplicada: publicar la 2.ª intentaría un segundo INTENT sobre `S`.
    with pytest.raises(ErrorPrepareIlegal):
        co.contexto.publicar_invocacion_planificada(
            inv1, _plan(args={"x": 2}, entrada_id="n1", contenido="n1")
        )
    # Cero escrituras: no apareció el plan de la 2.ª.
    assert len(co.leer_unidad().tool_plans) == 1


def test_ejecutar_invocacion_aplica_en_orden(tmp_path: Path) -> None:
    """Ejecutar la invocación aplica tool_call → dominio → tool_result, en orden."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan())
    u2 = co.ejecutar_invocacion(inv)
    efectos = sorted(
        [o.efecto for o in u2.operaciones if o.efecto] + [s.efecto for s in u2.suboperaciones],
        key=lambda e: e.effect_seq,
    )
    assert [e.effect_seq for e in efectos] == [0, 1, 2]
    assert all(str(e.estado) == "APPLIED" for e in efectos)
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b"tool_call") == 1
    assert s.count(b"tool_result") == 1
    assert w6.ruta_n(tmp_path).read_bytes().count(b"una nota") == 1


# --------------------------------------------------------------------------- #
# CURRENT W4 y bindings equivocados
# --------------------------------------------------------------------------- #


def test_publicacion_stale_no_escribe(tmp_path: Path) -> None:
    """Un snapshot stale no publica sobre el durable vigente (CURRENT, NK7.3): 0 writes."""
    from dm_agent.estado.coordinador import ErrorUnidadDesincronizada

    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    stale = co.leer_unidad()
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan())
    antes = w6.ruta_pending(tmp_path).read_bytes()
    with pytest.raises(ErrorUnidadDesincronizada):
        co._publicar_unidad(stale, base_esperada=stale)
    assert w6.ruta_pending(tmp_path).read_bytes() == antes


def test_batch_wrong_tx_failclosed(tmp_path: Path) -> None:
    """Un batch con otro `turno_tx_id` no casa con la `U` vigente ⇒ 0 writes."""
    co = _setup(tmp_path)
    otro = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id="otra-tx",
        response_identity="r0",
        llamadas=[LlamadaLLM("t.a", {})],
    )
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(otro)
    assert co.leer_unidad().tool_batches == []


def test_wrong_campaign_failclosed(tmp_path: Path) -> None:
    """Un coordinador de otra campaña no publica sobre `U` ajena ⇒ fail-closed, 0 writes."""
    from dm_agent.estado.coordinador import CoordinadorUnidad, ErrorUnidadDesincronizada

    co = _setup(tmp_path)
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="r0",
        llamadas=[LlamadaLLM("t.a", {})],
    )
    # Otra campaña resuelve a OTRA ruta de pending: no hay autoridad cruzada.
    co_otra = CoordinadorUnidad(tmp_path, "otra_campaña")
    with pytest.raises((FileNotFoundError, ErrorUnidadDesincronizada)):
        co_otra.publicar_tool_batch(batch)
    # El `U` de la campaña original sigue sin batch: cero escrituras cruzadas.
    assert co.leer_unidad().tool_batches == []


def test_plan_dominio_divergente_fail_closed(tmp_path: Path) -> None:
    """Mismo `invocation_id`/args/resultado con dominio distinto ⇒ fail-closed (F-W7-04)."""
    co = _setup(tmp_path)
    u, _ = _publicar_batch(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan(entrada_id="n1", contenido="primera"))
    with pytest.raises(ErrorPlanificacionUnidad):
        co.contexto.publicar_invocacion_planificada(
            inv, _plan(entrada_id="n2", contenido="DIVERGENTE")
        )
    assert len(co.leer_unidad().tool_plans) == 1
    assert b"DIVERGENTE" not in w6.ruta_n(tmp_path).read_bytes()


def test_batch_vacio_fail_closed(tmp_path: Path) -> None:
    """Un `LLMToolBatch` sin invocaciones no se publica (NK4.7-bis)."""
    from dm_agent.nucleo.identidad import batch_id as _bid

    co = _setup(tmp_path)
    tx = co.leer_unidad().turno_tx_id
    vacio = LLMToolBatch(batch_id=_bid(CAMPAÑA, tx, "r0"), response_identity="r0", invocaciones=[])
    with pytest.raises(ErrorPlanificacionUnidad):
        co.publicar_tool_batch(vacio)
    assert co.leer_unidad().tool_batches == []
