"""Recovery de planes de tool calls (W7) — continuación sin re-ejecutar ni LLM.

Cubre: dominio `APPLIED` + resultado pendiente ⇒ se persiste el `S.tool_result` **desde
el plan**, cero rerun; dos tool calls con crash antes del plan de la segunda ⇒ se reanuda
desde el batch durable sin volver a llamar al LLM; idempotencia de la recuperación.

Autoridad: kernel R1-05 NK4.7-bis (recovery), A51/A59/A60, H5-H7; PLAN §W7.
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    PlanInvocacion,
    RegistroPlanificadores,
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
    *,
    entrada_id: str = "n-fija",
    contenido: str = "nota",
    resultado: dict | None = None,
    args: dict | None = None,
):
    return PlanInvocacion(
        tool="demo.tool",
        args_canonicos=dict(args or {"x": 1}),
        ok=True,
        tool_result_canonico=dict(resultado or {"r": 1}),
        timestamp=TS,
        entradas_n=(
            crear_entrada(CAMPAÑA, "nota", contenido, id=entrada_id, timestamp=TS, sesion_id=SID),
        ),
    )


def _publicar(co, llamadas, response_identity="r0"):
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity=response_identity,
        llamadas=llamadas,
    )
    return co.publicar_tool_batch(batch)


def _aplicar_hasta_dominio(co, plan) -> None:
    """Simula el crash tras aplicar `S.tool_call` y el dominio, antes del resultado."""
    co._producir_por_seq(plan.append_tool_call.effect_seq)
    for seq in plan.efectos_previstos:
        co._producir_por_seq(seq)


def test_recovery_persiste_tool_result_desde_el_plan(tmp_path: Path) -> None:
    """Dominio `APPLIED` + crash antes del resultado ⇒ recovery lo persiste (A51/H7)."""
    co = _setup(tmp_path)
    u = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    plan_espec = _plan()
    co.contexto.publicar_invocacion_planificada(inv, plan_espec)
    plan = co.leer_unidad().tool_plans[0]
    _aplicar_hasta_dominio(co, plan)

    s_antes = w6.ruta_s(tmp_path).read_bytes()
    assert b"tool_result" not in s_antes
    n_antes = w6.ruta_n(tmp_path).read_bytes()

    final = co.reanudar_invocaciones()
    s_final = w6.ruta_s(tmp_path).read_bytes()
    assert s_final.count(b"tool_result") == 1
    assert b'"ok": true' in s_final
    # Cero rerun de la mutación de dominio: `N` no crece.
    assert w6.ruta_n(tmp_path).read_bytes() == n_antes
    # Todos los efectos APPLIED.
    efectos = [o.efecto for o in final.operaciones if o.efecto] + [
        s.efecto for s in final.suboperaciones
    ]
    assert all(str(e.estado) == "APPLIED" for e in efectos)


def test_recovery_es_idempotente(tmp_path: Path) -> None:
    """Reanudar dos veces no duplica `S.tool_result` (NK4.7-bis)."""
    co = _setup(tmp_path)
    u = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    co.contexto.publicar_invocacion_planificada(inv, _plan())
    plan = co.leer_unidad().tool_plans[0]
    _aplicar_hasta_dominio(co, plan)

    co.reanudar_invocaciones()
    primero = w6.ruta_s(tmp_path).read_bytes()
    co.reanudar_invocaciones()
    segundo = w6.ruta_s(tmp_path).read_bytes()
    assert primero == segundo
    assert segundo.count(b"tool_result") == 1


def test_recovery_sin_llm_ni_planificador(tmp_path: Path) -> None:
    """La reanudación no necesita ningún planificador/LLM: sale del plan durable."""
    co = _setup(tmp_path)
    u = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1})])
    inv = u.tool_batches[0].invocaciones[0]
    # Plan construido con una entrada de contenido distinto al que un planificador
    # obtendría: la recuperación usa EXACTAMENTE la receta del plan.
    plan_espec = _plan(entrada_id="n-fija", contenido="contenido sellado en el plan")
    co.contexto.publicar_invocacion_planificada(inv, plan_espec)
    plan = co.leer_unidad().tool_plans[0]
    _aplicar_hasta_dominio(co, plan)
    co.reanudar_invocaciones()
    assert b"contenido sellado en el plan" in w6.ruta_n(tmp_path).read_bytes()


def test_batch_durable_permite_reanudar_segunda_tool(tmp_path: Path) -> None:
    """Dos calls; crash antes del plan de la 2.ª ⇒ el batch durable prueba cuáles eran."""
    co = _setup(tmp_path)
    u = _publicar(co, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 2})])
    inv0, inv1 = u.tool_batches[0].invocaciones
    co.contexto.publicar_invocacion_planificada(inv0, _plan(entrada_id="n0", contenido="n0"))
    co.ejecutar_invocacion(inv0)
    # Crash antes del plan de la segunda: la lista/orden sigue siendo conocida.
    u2 = co.leer_unidad()
    assert len(u2.tool_plans) == 1
    assert [i.tool_name for i in u2.tool_batches[0].invocaciones] == ["demo.tool", "demo.tool"]
    # Reanudar el batch: se puede publicar el plan de inv1 sin LLM.
    co.contexto.publicar_invocacion_planificada(
        inv1, _plan(entrada_id="n1", contenido="n1", resultado={"r": 2}, args={"x": 2})
    )
    planes = co.leer_unidad().tool_plans
    assert [p.ordinal for p in planes] == [0, 1]
    assert [p.invocation_id for p in planes] == [inv0.invocation_id, inv1.invocation_id]


def test_crash_matrix_p0_p4(tmp_path: Path) -> None:
    """Matriz P0-P4 determinista y sin duplicados (W7)."""
    import tempfile

    def montar():
        raiz = Path(tempfile.mkdtemp(dir=tmp_path))
        w6.montar_campaña(raiz)
        return raiz, w6.abrir(raiz)

    # P0: antes de batch durable ⇒ nada.
    raiz0, co0 = montar()
    assert co0.leer_unidad().tool_batches == []
    assert co0.leer_unidad().effects_enrolled == 0
    assert w6.ruta_s(raiz0).read_bytes() == w6.CABECERA

    # P1: batch durable, crash antes de la primera invocation ⇒ 0 planes, 0 efectos.
    raiz1, co1 = montar()
    _publicar(co1, [LlamadaLLM("demo.tool", {"x": 1})])
    u1 = co1.leer_unidad()
    assert u1.tool_batches and len(u1.tool_plans) == 0
    assert u1.effects_enrolled == 0
    assert w6.ruta_s(raiz1).read_bytes() == w6.CABECERA

    # P2: invocation 1 durable (plan + INTENT), crash antes de la 2.ª.
    raiz2, co2 = montar()
    u2 = _publicar(co2, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 2})])
    co2.contexto.publicar_invocacion_planificada(
        u2.tool_batches[0].invocaciones[0], _plan(entrada_id="n0", contenido="n0")
    )
    assert len(co2.leer_unidad().tool_plans) == 1
    assert co2.leer_unidad().effects_enrolled == 2

    # P3: todas las invocations durables (plan + INTENT), crash antes de aplicar.
    raiz3, co3 = montar()
    u3 = _publicar(co3, [LlamadaLLM("demo.tool", {"x": 1})])
    co3.contexto.publicar_invocacion_planificada(u3.tool_batches[0].invocaciones[0], _plan())
    # reanudar sin efecto físico previo: replay de INTENT y persistencia del resultado.
    co3.reanudar_invocaciones()
    assert w6.ruta_s(raiz3).read_bytes().count(b"tool_result") == 1
    assert w6.ruta_s(raiz3).read_bytes().count(b"tool_call") == 1

    # P4: retry completo idempotente.
    co3.reanudar_invocaciones()
    assert w6.ruta_s(raiz3).read_bytes().count(b"tool_result") == 1


def test_reanudar_con_planificadores_continua_batch(tmp_path: Path) -> None:
    """`reanudar_invocaciones(reg)` continúa las invocaciones sin plan, sin LLM (F-W7-03)."""
    co = _setup(tmp_path)
    _publicar(
        co,
        [
            LlamadaLLM("demo.tool", {"x": 1}),
            LlamadaLLM("demo.tool", {"x": 2}),
            LlamadaLLM("demo.tool", {"x": 3}),
        ],
    )

    def _planificador(ctx: ContextoPlanificacion, inv) -> PlanInvocacion:
        valor = inv.args_canonicos["x"]
        return PlanInvocacion(
            tool=inv.tool_name,
            args_canonicos=dict(inv.args_canonicos),
            ok=True,
            tool_result_canonico={"x": valor},
            timestamp=TS,
            entradas_n=(
                crear_entrada(
                    ctx.campaña_id,
                    "nota",
                    f"n-{valor}",
                    id=f"n{inv.ordinal}",
                    timestamp=TS,
                    sesion_id=ctx.sesion_objetivo_id,
                ),
            ),
        )

    reg = RegistroPlanificadores()
    reg.registrar("demo.tool", _planificador)
    final = co.reanudar_invocaciones(reg)
    assert [p.ordinal for p in final.tool_plans] == [0, 1, 2]
    s = w6.ruta_s(tmp_path).read_bytes()
    assert s.count(b"tool_call") == 3
    assert s.count(b"tool_result") == 3
    assert w6.ruta_n(tmp_path).read_bytes().count(b"nota") == 3
    # Idempotente: repetir no escribe ni añade planes.
    co.reanudar_invocaciones(reg)
    assert w6.ruta_s(tmp_path).read_bytes() == s
    assert [p.ordinal for p in co.leer_unidad().tool_plans] == [0, 1, 2]


def test_reanudar_sin_planificadores_no_continua(tmp_path: Path) -> None:
    """Sin registro, `reanudar_invocaciones` no inventa planes; el batch queda durable."""
    co = _setup(tmp_path)
    _publicar(co, [LlamadaLLM("demo.tool", {"x": 1}), LlamadaLLM("demo.tool", {"x": 2})])
    final = co.reanudar_invocaciones()
    assert final.tool_plans == []
    assert [i.ordinal for i in final.tool_batches[0].invocaciones] == [0, 1]
