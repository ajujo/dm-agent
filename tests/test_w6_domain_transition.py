"""W6 HOTFIX — transiciones de dominio (`DOMAIN_TRANSITION_STATE`, D-W9-03).

Cubre el puente productivo que faltaba: una transición de dominio se sella como
`EfectoPersistido` `EVENT_BACKED` con `after_state` `DOMAIN_TRANSITION_STATE`, se
aplica físicamente delegando en `GestorTransiciones` (R0-03) y se clasifica con la
prueba de evento **más** el oráculo de integridad del estado.

Autoridad: kernel R1-05 NK0.5/NK0.6/NK1.7-bis/NK5.1/NK6.1/NK4.7-quater; review
`.scratch/r1-05-impl/w9/VERIFICACION-SOL-D-W9-03-…md`; HOTFIX dentro de W9.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import (
    EfectoPersistido,
    Invocacion,
)
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
    clasificar_efecto,
)
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    PlanInvocacion,
    TransicionDominio,
    construir_llm_tool_batch,
)
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA


def _ficha(hp: int = 10) -> Ficha:
    return Ficha(
        id="pj:tyr",
        nombre="Tyr",
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16, destreza=12, constitucion=14, inteligencia=10, sabiduria=12, carisma=10
        ),
        hp_max=20,
        hp_actual=hp,
        ca=16,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
    )


def _evento(id_: str = "ev-dano") -> Evento:
    return Evento(
        id=id_,
        tipo="daño_aplicado",
        actor="dm",
        objetivo="pj:tyr",
        tool="hp_xp.aplicar_daño",
        timestamp="2026-01-01T00:00:00+00:00",
        datos={"cantidad": 3, "hp_antes": 10, "hp_despues": 7},
    )


def _transicion_ficha(hp_nueva: int, evento: Evento) -> TransicionDominio:
    ficha = _ficha(hp_nueva)
    return TransicionDominio(
        nombre="hp_xp.aplicar_daño",
        operacion="ficha",
        ruta=f"campañas/{CAMPAÑA}/fichas/pj:tyr.json",
        target_logico="pj:tyr",
        transition_kind="ficha",
        eventos=(evento,),
        modelo_canonico=ficha.model_dump_json(indent=2),
        argumentos_normalizados={"personaje_id": "pj:tyr"},
    )


def _abrir_base(tmp_path: Path) -> CoordinadorUnidad:
    w6.montar_campaña(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha(10))
    co = CoordinadorUnidad(tmp_path, CAMPAÑA, ejecutor_replay=EjecutorReplayReal(tmp_path, CAMPAÑA))
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=w6.SID,
        sesion_objetivo_id=w6.SID,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp="t", session_id=w6.SID))
    return co


def _abrir(tmp_path: Path) -> tuple[CoordinadorUnidad, Invocacion]:
    co = _abrir_base(tmp_path)
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[LlamadaLLM("hp_xp.aplicar_daño", {"campaña_id": CAMPAÑA}, "c0")],
    )
    co.publicar_tool_batch(batch)
    return co, batch.invocaciones[0]


def _publicar(co: CoordinadorUnidad, inv: Invocacion, transicion: TransicionDominio) -> Any:
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"personaje_id": "pj:tyr", "hp_despues": 7},
        timestamp="t",
        dominios=(transicion,),
    )
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    return plan


def _efecto_dominio(u: Any) -> EfectoPersistido:
    for sub in u.suboperaciones:
        if sub.efecto.clase == "EVENT_BACKED" and (
            str(sub.efecto.replay_envelope.dueño_escritor.writer_family) == "GestorTransiciones"
        ):
            return sub.efecto
    raise AssertionError("no hay efecto de dominio")


def test_dominio_apply_fisico_una_vez(tmp_path: Path) -> None:
    """APPLY físico delega en R0-03: ficha nueva + evento, una sola vez."""
    co, inv = _abrir(tmp_path)
    _publicar(co, inv, _transicion_ficha(7, _evento()))
    # ANTES del APPLY: la ficha sigue en 10 y no hay eventos.
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 10
    ruta_e = w6.ruta_e(tmp_path)
    assert not ruta_e.exists() or ruta_e.read_bytes() == b""

    co.ejecutar_invocacion(inv)

    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 7
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 1
    # Retry idempotente: no duplica estado ni evento.
    co.ejecutar_invocacion(inv)
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 7
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 1
    # El plan durable inscribió el efecto de dominio en `efectos_previstos`.
    u = co.leer_unidad()
    durable = [p for p in u.tool_plans if p.invocation_id == inv.invocation_id][0]
    assert _efecto_dominio(u).effect_seq in durable.efectos_previstos


def test_dominio_classifier_after_state(tmp_path: Path) -> None:
    """Clasificación conjunta evento + after_state (APPLIED / INTEGRITY_ERROR)."""
    co, inv = _abrir(tmp_path)
    _publicar(co, inv, _transicion_ficha(7, _evento()))
    u0 = co.leer_unidad()
    efecto = _efecto_dominio(u0)
    # Antes de aplicar: evento ausente + estado viejo ⇒ NOT_APPLIED.
    assert clasificar_efecto(efecto, u0, raiz=tmp_path, campaña_id=CAMPAÑA) is (
        Clasificacion.NOT_APPLIED
    )
    co.ejecutar_invocacion(inv)
    u1 = co.leer_unidad()
    efecto = _efecto_dominio(u1)
    assert clasificar_efecto(efecto, u1, raiz=tmp_path, campaña_id=CAMPAÑA) is Clasificacion.APPLIED
    # Estado divergente + evento presente ⇒ INTEGRITY_ERROR (fail-closed).
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha(3))
    assert (
        clasificar_efecto(efecto, u1, raiz=tmp_path, campaña_id=CAMPAÑA)
        is Clasificacion.INTEGRITY_ERROR
    )


def test_dominio_sensibilidad_executor(tmp_path: Path) -> None:
    """S1: sin la rama de dominio en el executor, el APPLY no escribe la ficha."""
    from dm_agent.estado.coordinador import ejecutar_efecto_fisico

    co, inv = _abrir(tmp_path)
    _publicar(co, inv, _transicion_ficha(7, _evento()))
    u = co.leer_unidad()
    efecto = _efecto_dominio(u)
    # El executor delega en GestorTransiciones: la ficha queda escrita.
    ejecutar_efecto_fisico(efecto, tmp_path, CAMPAÑA)
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 7


@pytest.mark.parametrize("hp", [0, 7, 20])
def test_dominio_clamp_preservado(tmp_path: Path, hp: int) -> None:
    """El candidato sellado se escribe tal cual (sin recalcular clamps en APPLY)."""
    co, inv = _abrir(tmp_path)
    _publicar(co, inv, _transicion_ficha(hp, _evento(f"ev-{hp}")))
    co.ejecutar_invocacion(inv)
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == hp


def test_dominio_contexto_planificacion_no_escribe(tmp_path: Path) -> None:
    """PLAN puro: construir el `PlanInvocacion` no toca disco."""
    co, inv = _abrir(tmp_path)
    antes = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file() and ".jsonl" in str(p)}
    _publicar(co, inv, _transicion_ficha(7, _evento()))
    # Publicar sí escribe `U` (INTENT); el cálculo (TransicionDominio) no. Verificamos que
    # la ficha y los eventos siguen intactos tras publicar.
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 10
    for p, contenido in antes.items():
        assert p.read_bytes() == contenido


# --------------------------------------------------------------------------- #
# W7 generalización: 0..N efectos heterogéneos + multi-evento + referencia
# --------------------------------------------------------------------------- #


def _inv(co: CoordinadorUnidad, tool_name: str, args: dict[str, Any]) -> Invocacion:
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity=f"inv-{tool_name}",
        llamadas=[LlamadaLLM(tool_name, args, "c")],
    )
    co.publicar_tool_batch(batch)
    return batch.invocaciones[0]


def test_w7_plan_sin_efectos(tmp_path: Path) -> None:
    """0 efectos: el plan sólo sella S.tool_call + S.tool_result; `mutante=False`."""
    co, inv = _abrir(tmp_path)
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"resultado": 1},
        timestamp="t",
    )
    assert not plan.mutante
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    co.ejecutar_invocacion(inv)
    u = co.leer_unidad()
    plan_durable = [p for p in u.tool_plans if p.invocation_id == inv.invocation_id][0]
    assert plan_durable.efectos_previstos == []
    assert any(
        o.efecto is not None and o.efecto.effect_seq == plan_durable.tool_result_effect_seq
        for o in u.operaciones
    )


def test_w7_dos_transiciones_dominio(tmp_path: Path) -> None:
    """2 transiciones de dominio en una invocación: ambas se sellan y aplican."""
    co, inv = _abrir(tmp_path)
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"resultado": "ok"},
        timestamp="t",
        dominios=(
            _transicion_ficha(7, _evento("ev-a")),
            _transicion_ficha(4, _evento("ev-b")),
        ),
    )
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    u = co.leer_unidad()
    plan_durable = [p for p in u.tool_plans if p.invocation_id == inv.invocation_id][0]
    assert len(plan_durable.efectos_previstos) == 2
    co.ejecutar_invocacion(inv)
    # El último candidato escrito es el segundo (orden de effect_seq).
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 4
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2


def test_w6_multi_evento_una_transicion(tmp_path: Path) -> None:
    """Una transición de dominio con 2 eventos = UNA escritura de estado + 2 eventos."""
    co, inv = _abrir(tmp_path)
    transicion = TransicionDominio(
        nombre="inventario.usar_consumible_curacion",
        operacion="ficha",
        ruta=f"campañas/{CAMPAÑA}/fichas/pj:tyr.json",
        target_logico="pj:tyr",
        transition_kind="inventario.usar_consumible_curacion",
        eventos=(_evento("ev-consumo"), _evento("ev-cura")),
        modelo_canonico=_ficha(15).model_dump_json(indent=2),
    )
    _publicar(co, inv, transicion)
    co.ejecutar_invocacion(inv)
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 15
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2
    # Retry: ni un evento nuevo ni un estado nuevo.
    co.ejecutar_invocacion(inv)
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2


def test_w9_combate_iniciar_referencia_sellada(tmp_path: Path) -> None:
    """E2E combate: el planner sella la operación `marcar` de `activo.json` en la receta."""
    from dm_agent.estado.combate import GestorCombateNarrativo
    from dm_agent.herramientas.planificadores import crear_registro_planificadores

    co = _abrir_base(tmp_path)
    inv = _inv(
        co,
        "combate.iniciar",
        {
            "campaña_id": CAMPAÑA,
            "personaje_id": "pj:tyr",
            "enemigos": [{"id": "g1", "nombre": "Goblin", "hp_max": 7, "hp_actual": 7, "ca": 13}],
        },
    )
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    plan = reg.obtener("combate.iniciar")(ctx_plan, inv)
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    u = co.leer_unidad()
    efecto = _efecto_dominio(u)
    assert efecto.replay_envelope.argumentos_normalizados["referencia"]["accion"] == "marcar"
    co.ejecutar_invocacion(inv)
    activo = tmp_path / "campañas" / CAMPAÑA / "combates" / "activo.json"
    assert activo.exists()
    combate = GestorCombateNarrativo(tmp_path).cargar_activo(CAMPAÑA)
    assert combate is not None and combate.estado == "activo"
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 1
    co.ejecutar_invocacion(inv)
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 1


def test_w7_multi_n_diferido_sin_prefijo_virtual(tmp_path: Path) -> None:
    """2 appends a `N` en una invocación: el 2.º es receta diferida (NO PREFIX FUTURE).

    Sólo el primer `N` se inscribe como INTENT; el segundo se inscribe tras quedar
    APPLIED el primero, con su offset real. Ninguno fabrica un prefijo virtual.
    """
    from dm_agent.esquemas.narrativa import crear_entrada

    co, inv = _abrir(tmp_path)
    e1 = crear_entrada(CAMPAÑA, "resumen", "uno", titulo="uno", origen="sistema")
    e2 = crear_entrada(CAMPAÑA, "siguiente_sesion", "dos", titulo="dos", origen="sistema")
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"resultado": "ok"},
        timestamp="t",
        entradas_n=(e1, e2),
    )
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    u = co.leer_unidad()
    plan_durable = [p for p in u.tool_plans if p.invocation_id == inv.invocation_id][0]
    assert len(plan_durable.appends_diferidos) == 1
    # Sólo el primer N está inscrito como subop; el segundo no.
    inscritos = [
        s.efecto.effect_seq
        for s in u.suboperaciones
        if str(s.efecto.replay_envelope.dueño_escritor.writer_family)
        == "GestorMemoriaNarrativa.registrar_entrada"
    ]
    assert len(inscritos) == 1
    assert plan_durable.appends_diferidos[0].effect_seq not in inscritos

    co.ejecutar_invocacion(inv)
    lineas = [ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2
    # Retry: idempotente.
    co.ejecutar_invocacion(inv)
    lineas = [ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2


def test_w9_rng_sellado_no_reroll_en_apply(tmp_path: Path) -> None:
    """El RNG de `hp_xp.tirar_salvacion_muerte` se consume en PLAN y NO en APPLY.

    Tras publicar el plan, `ejecutar_invocacion`/recovery no vuelven a tirar: el valor
    sellado en el evento es el que se escribe.
    """
    from dm_agent.herramientas import dados as dados_mod
    from dm_agent.herramientas.planificadores import crear_registro_planificadores

    co = _abrir_base(tmp_path)
    GestorEstado(tmp_path).guardar_ficha(CAMPAÑA, _ficha(0))
    inv = _inv(
        co,
        "hp_xp.tirar_salvacion_muerte",
        {"campaña_id": CAMPAÑA, "personaje_id": "pj:tyr", "semilla": 7},
    )
    reg = crear_registro_planificadores(GestorEstado(tmp_path))
    ctx_plan = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    plan = reg.obtener("hp_xp.tirar_salvacion_muerte")(ctx_plan, inv)
    dado_sellado = plan.dominios[0].eventos[0].datos["dado"]
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)

    # Tras el PLAN, cualquier tirada nueva explota: APPLY/recovery no debe tirar.
    llamadas = {"n": 0}
    original = dados_mod.tirar

    def _prohibido(*a: Any, **k: Any) -> Any:
        llamadas["n"] += 1
        raise AssertionError("APPLY no debe volver a tirar (RNG sellado)")

    dados_mod.tirar = _prohibido  # type: ignore[assignment]
    try:
        co.ejecutar_invocacion(inv)
        # Retry idempotente: tampoco tira.
        co.ejecutar_invocacion(inv)
    finally:
        dados_mod.tirar = original  # type: ignore[assignment]
    assert llamadas["n"] == 0
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 1
    import json as _json

    assert _json.loads(lineas[0])["datos"]["dado"] == dado_sellado


def test_w7_retry_dominio_distinto_fail_closed(tmp_path: Path) -> None:
    """S4: mismo `invocation_id` con `after_state`/evento distinto ⇒ fail-closed."""
    import pytest

    from dm_agent.estado.planificacion import ErrorPlanificacionUnidad

    co, inv = _abrir(tmp_path)
    _publicar(co, inv, _transicion_ficha(7, _evento("ev-1")))
    # Mismo evento, MISMO result, pero `after_state` distinto: sólo el oráculo de estado
    # distingue el plan; si se ignora, el retry se aceptaría (fail-closed que se pierde).
    with pytest.raises(ErrorPlanificacionUnidad):
        _publicar(co, inv, _transicion_ficha(3, _evento("ev-1")))
    # Cero sobrescritura del plan durable.
    u = co.leer_unidad()
    planes = [p for p in u.tool_plans if p.invocation_id == inv.invocation_id]
    assert len(planes) == 1


def test_w6_recovery_repara_pendiente_y_clasifica_applied(tmp_path: Path) -> None:
    """§63/§66: ventana R0-03 (estado escrito, evento no) — `recover_effect` repara y
    clasifica APPLIED sin replay (el `P` es detalle del writer, no autoridad de `U`)."""
    co, inv = _abrir(tmp_path)
    _publicar(co, inv, _transicion_ficha(7, _evento("ev-pend")))
    # Simula el crash de R0-03: estado escrito, `_commit` (eventos + unlink) no corre.
    transiciones = co._transiciones()
    original_commit = transiciones._commit

    def _crash(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("crash inyectado antes de los eventos")

    transiciones._commit = _crash  # type: ignore[method-assign]
    try:
        transiciones.guardar_ficha(CAMPAÑA, _ficha(7), [_evento("ev-pend")])
    except RuntimeError:
        pass
    finally:
        transiciones._commit = original_commit  # type: ignore[method-assign]
    # El pendiente queda vivo; la ficha ya está en 7; el evento no.
    assert (tmp_path / "campañas" / CAMPAÑA / "transicion_pendiente.json").exists()
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 7
    assert not w6.ruta_e(tmp_path).exists() or w6.ruta_e(tmp_path).read_bytes() == b""

    u = co.leer_unidad()
    efecto = _efecto_dominio(u)
    from dm_agent.estado.coordinador import EstadoRecovery

    res = co.recover_effect(u, efecto.effect_seq)
    assert res.estado is EstadoRecovery.APPLIED
    # Tras la reparación: el evento está y no se replayó el estado (sigue 7).
    lineas = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 1
    assert GestorEstado(tmp_path).cargar_ficha(CAMPAÑA, "pj:tyr").hp_actual == 7
