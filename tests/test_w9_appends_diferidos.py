"""D-W9-03-F1 — `ToolInvocationPlan.appends_diferidos` (contrato durable v2).

Cierra el Moderate de la Closure Review Sol: las recetas de APPEND diferido (NO FUTURE
PREFIX) son representación durable de v2 y deben ser validadas por `validar_U`,
comparadas por `_mismo_plan_semantico`, no ignoradas por `_batch_completo` y consumadas
por recovery sin recomputar.

Autoridad: kernel NK4.7-bis regla 9 / NK12.2 f-quater; PLAN §W9.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.esquemas.unidad import Invocacion, TurnoPendiente
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
    _batch_completo,
    clasificar_efecto,
)
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    ErrorPlanificacionUnidad,
    LlamadaLLM,
    PlanInvocacion,
    TransicionDominio,
    construir_llm_tool_batch,
)
from dm_agent.estado.validador_u import ContextoValidacion, validar_U
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from tests._r1_05_harness import w6

CAMPAÑA = w6.CAMPAÑA
OTRA = "campana_otra"


# --------------------------------------------------------------------------- #
# Helpers (mismo patrón que test_w6_domain_transition)
# --------------------------------------------------------------------------- #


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


def _abrir(
    tmp_path: Path,
    tool: str = "hp_xp.aplicar_daño",
    args: dict[str, Any] | None = None,
) -> tuple[CoordinadorUnidad, Invocacion]:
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
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=co.leer_unidad().turno_tx_id,
        response_identity="iter-0",
        llamadas=[LlamadaLLM(tool, args or {"campaña_id": CAMPAÑA}, "c0")],
    )
    co.publicar_tool_batch(batch)
    return co, batch.invocaciones[0]


def _plan_2n(co: CoordinadorUnidad, inv: Invocacion, textos: tuple[str, str] = ("uno", "dos")):
    # `id` deterministas: el retry reutiliza los mismos ids (como el planner real, que los
    # sella a partir de la invocación), de modo que un cambio de CONTENIDO en el 2.º `N`
    # sólo pueda detectarse por la receta diferida, no por el uuid4 del primero.
    entradas = tuple(
        crear_entrada(
            CAMPAÑA,
            "resumen",
            t,
            titulo=t,
            origen="sistema",
            id=f"n:det:{i}",
            timestamp="2026-01-01T00:00:00+00:00",
        )
        for i, t in enumerate(textos)
    )
    return PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"resultado": "ok"},
        timestamp="t",
        entradas_n=entradas,
    )


def _publicar_2n(co: CoordinadorUnidad, inv: Invocacion, textos: tuple[str, str] = ("uno", "dos")):
    plan = _plan_2n(co, inv, textos)
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    return plan


def _plan_durable(co: CoordinadorUnidad, inv: Invocacion):
    u = co.leer_unidad()
    return next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)


def _validar(co: CoordinadorUnidad, u: TurnoPendiente | None = None):
    return validar_U(ContextoValidacion(campaña_id=CAMPAÑA), u or co.leer_unidad())


def _tamper_recipe(co: CoordinadorUnidad, inv: Invocacion, campo: str) -> None:
    """Corrompe UNA receta en el `U` DURABLE (a nivel JSON, como un disco corrupto)."""
    import json

    crudo = json.loads(co.ruta_pending.read_text(encoding="utf-8"))
    plan = next(p for p in crudo["tool_plans"] if p["invocation_id"] == inv.invocation_id)
    receta = plan["appends_diferidos"][0]
    if campo == "writer":
        receta["replay_envelope"]["dueño_escritor"]["writer_family"] = "Sesion"
    elif campo == "target":
        ruta = f"campañas/{CAMPAÑA}/narrativa/otra.jsonl"
        receta["replay_envelope"]["target_fisico"] = ruta
        receta["prueba"]["artefacto"] = ruta
    elif campo == "payload":
        receta["replay_envelope"]["payload_destino"] = "00"
    elif campo == "bytes":
        receta["prueba"]["bytes_canonicos_hex"] = "00"
    elif campo == "effect_seq":
        receta["effect_seq"] = 9999
    co.ruta_pending.write_text(json.dumps(crudo, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------- #
# 1. Schema roundtrip v2
# --------------------------------------------------------------------------- #


def test_schema_roundtrip_appends_diferidos(tmp_path: Path) -> None:
    """Serializar/deserializar `U` conserva seq/orden/bytes/target/proof/sobre."""
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    vuelto = TurnoPendiente.model_validate_json(co.ruta_pending.read_text(encoding="utf-8"))
    plan_a = _plan_durable(co, inv)
    plan_b = next(p for p in vuelto.tool_plans if p.invocation_id == inv.invocation_id)
    assert [r.effect_seq for r in plan_b.appends_diferidos] == [
        r.effect_seq for r in plan_a.appends_diferidos
    ]
    assert [r.model_dump(mode="json") for r in plan_b.appends_diferidos] == [
        r.model_dump(mode="json") for r in plan_a.appends_diferidos
    ]
    assert plan_b.efectos_previstos == plan_a.efectos_previstos


def test_plan_v2_sin_campo_equivale_a_lista_vacia(tmp_path: Path) -> None:
    """Un plan v2 sin `appends_diferidos` deserializa a `[]` (default), no infiere efectos."""
    import json

    co, inv = _abrir(tmp_path)
    crudo = json.loads(co.ruta_pending.read_text(encoding="utf-8"))
    for plan in crudo["tool_plans"]:
        plan.pop("appends_diferidos", None)
    vuelto = TurnoPendiente.model_validate(crudo)
    assert all(p.appends_diferidos == [] for p in vuelto.tool_plans)


# --------------------------------------------------------------------------- #
# 2. validar_U — probes de la Closure Review (deben ser INVALID)
# --------------------------------------------------------------------------- #


def test_validar_u_baseline_acepta_recetas_diferidas(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    assert len(_plan_durable(co, inv).appends_diferidos) == 1
    assert _validar(co).ok is True


def test_validar_u_rechaza_effect_seq_duplicado(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    plan.appends_diferidos.append(plan.appends_diferidos[0].model_copy(deep=True))
    res = _validar(co, u)
    assert res.ok is False
    assert any("duplicado" in m for m in res.motivos)


def test_validar_u_rechaza_effect_seq_fuera_de_rango(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    plan.appends_diferidos[0].effect_seq = 9999
    res = _validar(co, u)
    assert res.ok is False
    assert any("efectos_previstos" in m or "huérfano" in m for m in res.motivos)


def test_validar_u_rechaza_target_fuera_de_campana(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    receta = plan.appends_diferidos[0]
    # target y artefacto coinciden entre sí (evita la comprobación de binding) pero salen
    # de la campaña: sólo el binding de campaña debe rechazarlo.
    ruta_otra = f"campañas/{OTRA}/narrativa/entradas.jsonl"
    receta.replay_envelope.target_fisico = ruta_otra
    receta.prueba.artefacto = ruta_otra
    res = _validar(co, u)
    assert res.ok is False
    assert any("fuera de la campaña" in m for m in res.motivos)


def test_validar_u_rechaza_membership_ausente(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    seq = plan.appends_diferidos[0].effect_seq
    plan.efectos_previstos = [s for s in plan.efectos_previstos if s != seq]
    res = _validar(co, u)
    assert res.ok is False
    assert any("efectos_previstos" in m for m in res.motivos)


def test_validar_u_rechaza_colision_entre_invocaciones(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    otro = plan.model_copy(deep=True)
    otro.invocation_id = "inv-otro"
    u.tool_plans.append(otro)
    res = _validar(co, u)
    assert res.ok is False
    assert any("reclamado por dos invocaciones" in m for m in res.motivos)


def test_validar_u_rechaza_receta_materializada_divergente(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    co.ejecutar_invocacion(inv)  # materializa también el 2.º `N`
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    # El 2.º `N` ya está inscrito: mutar el payload de su receta debe ser INVALID.
    plan.appends_diferidos[0].replay_envelope.payload_destino = "00"
    res = _validar(co, u)
    assert res.ok is False


def test_validar_u_rechaza_recetas_desordenadas(tmp_path: Path) -> None:
    """Tres `N` (dos recetas): alterar el orden por `effect_seq` ⇒ INVALID."""
    co, inv = _abrir(tmp_path)
    entradas = tuple(
        crear_entrada(
            CAMPAÑA,
            "resumen",
            t,
            titulo=t,
            origen="sistema",
            id=f"n:det:{i}",
            timestamp="2026-01-01T00:00:00+00:00",
        )
        for i, t in enumerate(("uno", "dos", "tres"))
    )
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"resultado": "ok"},
        timestamp="t",
        entradas_n=entradas,
    )
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    u = co.leer_unidad()
    durable = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    assert len(durable.appends_diferidos) == 2
    durable.appends_diferidos.reverse()
    res = _validar(co, u)
    assert res.ok is False
    assert any("no ordenados" in m for m in res.motivos)


# --------------------------------------------------------------------------- #
# 3. _mismo_plan_semantico — mutaciones de la receta durable
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("campo", ["writer", "target", "payload", "bytes", "effect_seq"])
def test_retry_detecta_receta_durable_mutada(tmp_path: Path, campo: str) -> None:
    """Un retry con la MISMA invocación y receta durable mutada ⇒ fail-closed."""
    co, inv = _abrir(tmp_path)
    plan_original = _publicar_2n(co, inv)
    _tamper_recipe(co, inv, campo)
    with pytest.raises(ErrorPlanificacionUnidad):
        assert co.contexto is not None
        co.contexto.publicar_invocacion_planificada(inv, plan_original)


def test_retry_contenido_deferred_distinto_fail_closed(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv, ("uno", "dos"))
    with pytest.raises(ErrorPlanificacionUnidad):
        _publicar_2n(co, inv, ("uno", "DOS"))


# --------------------------------------------------------------------------- #
# 4. _batch_completo no ignora la receta diferida
# --------------------------------------------------------------------------- #


def test_batch_completo_no_ignora_recipe_pendiente(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    assert _batch_completo(u, u.tool_batches[0]) is False
    # Simula que TODOS los efectos inscritos están APPLIED (el 2.º `N` sigue como receta):
    marcado = u.model_copy(deep=True)
    for op in marcado.operaciones:
        if op.efecto is not None:
            op.efecto.estado = "APPLIED"
    for sub in marcado.suboperaciones:
        sub.efecto.estado = "APPLIED"
    # El seq diferido sigue en `efectos_previstos` y no tiene efecto APPLIED ⇒ NO completo.
    assert _batch_completo(marcado, marcado.tool_batches[0]) is False


def test_batch_completo_no_ignora_efecto_previsto_pendiente(tmp_path: Path) -> None:
    """S14: `_batch_completo` no puede declarar COMPLETO con un `efectos_previstos` pendiente.

    Se aísla el efecto de `efectos_previstos` reutilizando como `tool_result_effect_seq` un
    seq ya APPLIED, de modo que la única causa de incompletitud sea el `N` diferido.
    """
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    u = co.leer_unidad()
    plan = next(p for p in u.tool_plans if p.invocation_id == inv.invocation_id)
    # S.tool_call (effect_seq_base) ya está APPLIED tras publicar.
    plan.tool_result_effect_seq = plan.effect_seq_base
    for op in u.operaciones:
        if op.efecto is not None:
            op.efecto.estado = "APPLIED"
    for sub in u.suboperaciones:
        sub.efecto.estado = "APPLIED"
    assert _batch_completo(u, u.tool_batches[0]) is False


# --------------------------------------------------------------------------- #
# 5. E2E productivo: planner → receta diferida → materialización → APPLY → result
# --------------------------------------------------------------------------- #


class _ClienteFalso:
    def __init__(self, contenido: str) -> None:
        self.contenido = contenido
        self.llamadas = 0

    def chat(self, messages: Any, stream: bool = False, **kwargs: Any) -> Any:
        self.llamadas += 1
        return SimpleNamespace(content=self.contenido)


def test_e2e_sesion_cerrar_texto_dos_n(tmp_path: Path) -> None:
    """`sesion.cerrar_texto` real: 2 `N`, el 2.º diferido, recovery sin recomputar."""
    from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa
    from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

    co, inv = _abrir(
        tmp_path,
        "sesion.cerrar_texto",
        {"campaña_id": CAMPAÑA, "sesion_id": "s1", "texto": "fin"},
    )
    gestor_n = GestorMemoriaNarrativa(tmp_path)
    cliente = _ClienteFalso("resumen\n# Preparación de próxima sesión\ntodo listo")
    cierre = CierreSesionNarrativa(cliente, gestor_n)
    reg = crear_registro_planificadores(GestorEstado(tmp_path), cierre=cierre)
    ctx = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    plan = reg.obtener("sesion.cerrar_texto")(ctx, inv)
    assert len(plan.entradas_n) == 2
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    durable = _plan_durable(co, inv)
    assert len(durable.appends_diferidos) == 1
    assert cliente.llamadas == 1  # LLM en PLAN
    # El plan real de 2 `N` pasa `validar_U` (contrato v2).
    assert _validar(co).ok is True

    # Recovery sin planner ni LLM: consume las recetas y materializa los 2 `N`.
    co.reanudar_invocaciones()
    lineas = [ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2
    assert cliente.llamadas == 1  # recovery no re-invoca el LLM
    # Retry idempotente: sin duplicados.
    co.reanudar_invocaciones()
    assert len([ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]) == 2
    assert cliente.llamadas == 1


def test_e2e_normal_deferred_materializa_y_result(tmp_path: Path) -> None:
    """Camino NORMAL (no recovery): el APPLY del plan materializa el `N` diferido y el result."""
    from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa
    from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

    co, inv = _abrir(
        tmp_path,
        "sesion.cerrar_texto",
        {"campaña_id": CAMPAÑA, "sesion_id": "s1", "texto": "fin"},
    )
    gestor_n = GestorMemoriaNarrativa(tmp_path)
    cliente = _ClienteFalso("resumen\n# Preparación de próxima sesión\ntodo listo")
    cierre = CierreSesionNarrativa(cliente, gestor_n)
    reg = crear_registro_planificadores(GestorEstado(tmp_path), cierre=cierre)
    ctx = ContextoPlanificacion(CAMPAÑA, co.leer_unidad().turno_tx_id, w6.SID, timestamp="t")
    plan = reg.obtener("sesion.cerrar_texto")(ctx, inv)
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    co.ejecutar_invocacion(inv)
    lineas = [ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2
    durable = _plan_durable(co, inv)
    u = co.leer_unidad()
    assert any(
        d.efecto is not None and d.efecto.effect_seq == durable.tool_result_effect_seq
        for d in u.operaciones
    )
    assert cliente.llamadas == 1  # APPLY no re-invoca el LLM


def test_recovery_inscribe_deferred_tras_primer_aplicado(tmp_path: Path) -> None:
    """Ventana de crash: N1 APPLIED y N2 aún receta ⇒ recovery inscribe N2 sin recomputar."""
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    durable = _plan_durable(co, inv)
    primer_n = durable.efectos_previstos[0]
    seq_diferido = durable.appends_diferidos[0].effect_seq
    assert seq_diferido in durable.efectos_previstos
    # Aplica SÓLO el primer `N` (simula el crash antes de inscribir el diferido).
    co._producir_por_seq(primer_n)
    assert seq_diferido not in [
        d.efecto.effect_seq
        for d in list(co.leer_unidad().operaciones) + list(co.leer_unidad().suboperaciones)
        if d.efecto is not None
    ]
    # Recovery: inscribe y aplica el diferido; idempotente.
    co.reanudar_invocaciones()
    lineas = [ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]
    assert len(lineas) == 2
    co.reanudar_invocaciones()
    assert len([ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]) == 2


def test_recovery_deferred_intent_sin_fisico(tmp_path: Path) -> None:
    """Ventana de crash: N2 inscrito `INTENT` pero sin escritura física ⇒ recovery lo aplica una vez."""
    co, inv = _abrir(tmp_path)
    _publicar_2n(co, inv)
    durable = _plan_durable(co, inv)
    co._producir_por_seq(durable.efectos_previstos[0])  # N1 APPLIED
    assert co.contexto is not None
    co.contexto.inscribir_entrada_diferida(
        durable.appends_diferidos[0], op_padre=f"tool:{inv.invocation_id}"
    )
    # El 2.º `N` está INTENT: ningún byte físico todavía.
    assert len([ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]) == 1
    co.reanudar_invocaciones()
    assert len([ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]) == 2
    co.reanudar_invocaciones()
    assert len([ln for ln in w6.ruta_n(tmp_path).read_text().splitlines() if ln.strip()]) == 2


# --------------------------------------------------------------------------- #
# 6. Domain classifier: EVENT presente + estado ausente ⇒ UNDECIDABLE, 0 writes
# --------------------------------------------------------------------------- #


def test_dominio_undecidable_no_escribe(tmp_path: Path) -> None:
    co, inv = _abrir(tmp_path)
    transicion = TransicionDominio(
        nombre="hp_xp.aplicar_daño",
        operacion="ficha",
        ruta=f"campañas/{CAMPAÑA}/fichas/pj:tyr.json",
        target_logico="pj:tyr",
        transition_kind="ficha",
        eventos=(_evento("ev-und"),),
        modelo_canonico=_ficha(7).model_dump_json(indent=2),
    )
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ok=True,
        tool_result_canonico={"resultado": "ok"},
        timestamp="t",
        dominios=(transicion,),
    )
    assert co.contexto is not None
    co.contexto.publicar_invocacion_planificada(inv, plan)
    co.ejecutar_invocacion(inv)
    u = co.leer_unidad()
    efecto = next(
        s.efecto
        for s in u.suboperaciones
        if str(s.efecto.replay_envelope.dueño_escritor.writer_family) == "GestorTransiciones"
    )
    assert clasificar_efecto(efecto, u, raiz=tmp_path, campaña_id=CAMPAÑA) is Clasificacion.APPLIED

    # Destruye el estado dejando el evento: incompatible ⇒ UNDECIDABLE, 0 escrituras.
    (tmp_path / "campañas" / CAMPAÑA / "fichas" / "pj:tyr.json").unlink()
    assert (
        clasificar_efecto(efecto, u, raiz=tmp_path, campaña_id=CAMPAÑA) is Clasificacion.UNDECIDABLE
    )
    from dm_agent.estado.coordinador import EstadoRecovery

    lineas_antes = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    res = co.recover_effect(co.leer_unidad(), efecto.effect_seq)
    assert res.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert not (tmp_path / "campañas" / CAMPAÑA / "fichas" / "pj:tyr.json").exists()
    lineas_despues = [ln for ln in w6.ruta_e(tmp_path).read_text().splitlines() if ln.strip()]
    assert lineas_despues == lineas_antes
