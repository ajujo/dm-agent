"""R3 W7 — selección de personaje activo vía COMMIT/coordinador.

`personaje.seleccionar` sella la intención en el plan; el COMMIT deriva
`personaje_seleccionado` de la operación APPLIED de `U` y lo publica en
`M.personaje_activo_id` por `turno.confirmar`. `M` es la única autoridad durable.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import FaseEjecucion, Invocacion
from dm_agent.estado.clasificacion_storage import SUBDIR_SESIONES
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.commit import (
    ErrorTargetIncoherente,
    derivar_ejes_vivos,
    recomponer_target,
)
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    PlanInvocacion,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.personaje import planificar_personaje_seleccionar
from tests._r1_05_harness import w5, w6

CAMPAÑA = w6.CAMPAÑA
TS = "2026-01-01T00:00:00+00:00"


def _ficha(pid: str) -> Ficha:
    return Ficha(
        id=pid,
        nombre="T",
        clase="Guerrero",
        nivel=1,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=15, destreza=14, constitucion=13, inteligencia=8, sabiduria=10, carisma=12
        ),
        hp_max=11,
        hp_actual=11,
        ca=16,
        bonificador_competencia=2,
    )


def _montar(tmp_path: Path, fichas: tuple[str, ...] = ("pj_a", "pj_b")) -> GestorEstado:
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    for pid in fichas:
        gestor.guardar_ficha(CAMPAÑA, _ficha(pid))
    return gestor


def _publicar_seleccion(co: Any, personaje_id: str, resp: str, *, ejecutar: bool) -> Invocacion:
    """Publica (y opcionalmente aplica) una invocación `personaje.seleccionar`."""
    u = co.leer_unidad()
    batch = construir_llm_tool_batch(
        campaña_id=CAMPAÑA,
        turno_tx_id=u.turno_tx_id,
        response_identity=resp,
        llamadas=[
            LlamadaLLM(
                "personaje.seleccionar",
                {"campaña_id": CAMPAÑA, "personaje_id": personaje_id},
                "c0",
            )
        ],
    )
    u2 = co.publicar_tool_batch(batch)
    inv = u2.tool_batches[-1].invocaciones[0]
    plan = PlanInvocacion(
        tool=inv.tool_name,
        args_canonicos=dict(inv.args_canonicos),
        ok=True,
        tool_result_canonico={"campaña_id": CAMPAÑA, "personaje_id": personaje_id},
        timestamp="t",
    )
    co.contexto.publicar_invocacion_planificada(inv, plan)
    if ejecutar:
        co.ejecutar_invocacion(inv)
    return inv


def _seleccionar_plan(co: Any, personaje_id: str) -> Invocacion:
    """Publica **y aplica** una invocación `personaje.seleccionar`."""
    return _publicar_seleccion(co, personaje_id, "r0", ejecutar=True)


def _cerrar_unidad(co: Any, tmp_path: Path) -> None:
    """Cierra el `NORMAL` (append assistant + COMPLETA), sin comitear."""
    ruta_s = tmp_path / SUBDIR_SESIONES / f"{w6.SID}.jsonl"
    actual = ruta_s.read_bytes()
    seg = w5.SEGMENTO_ASSISTANT
    ctx = co.contexto
    op = ctx.preparar_operacion_contenedora("lote", artefactos=[])
    sub = ctx.preparar_suboperacion_append(
        op,
        nombre="S.assistant",
        artefacto=f"{SUBDIR_SESIONES}/{w6.SID}.jsonl",
        bytes_canonicos=seg,
        offset_inicial=len(actual),
        prefijo_sellado=actual + seg,
        session_id=w6.SID,
    )
    u = co.leer_unidad()
    seq = next(s.efecto.effect_seq for s in u.suboperaciones if s.subop_id == sub)
    ruta_s.write_bytes(actual + seg)
    co.publicar_efecto_aplicado(u, seq, Clasificacion.APPLIED)
    base = co.leer_unidad()
    nuevo = base.model_copy(deep=True)
    nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
    co._publicar_unidad(nuevo, base_esperada=base)


def _cerrar_y_commit(co: Any, tmp_path: Path) -> Any:
    """Cierra el `NORMAL` y comitea la unidad."""
    _cerrar_unidad(co, tmp_path)
    return co.commit_unidad(co.leer_unidad(), timestamp=TS)


# -- precedencia de `derivar_ejes_vivos` (máxima: selección) ------------------


def test_precedencia_seleccion_gana_a_combate(tmp_path: Path) -> None:
    m = w5.unidad_lista_para_commit(tmp_path)
    fase, activo = derivar_ejes_vivos(
        m.coordinador.leer_unidad(),
        tmp_path,
        personaje_seleccionado="pj_s",
        combate_activo_personaje="pj_c",
        fichas=["pj_s", "pj_c"],
    )
    assert activo == "pj_s"


def test_precedencia_combate_sin_seleccion(tmp_path: Path) -> None:
    m = w5.unidad_lista_para_commit(tmp_path)
    _fase, activo = derivar_ejes_vivos(
        m.coordinador.leer_unidad(), tmp_path, combate_activo_personaje="pj_c", fichas=["pj_c"]
    )
    assert activo == "pj_c"


def test_precedencia_ninguna_fuente_es_none(tmp_path: Path) -> None:
    m = w5.unidad_lista_para_commit(tmp_path)
    _fase, activo = derivar_ejes_vivos(m.coordinador.leer_unidad(), tmp_path, fichas=["a", "b"])
    assert activo is None


def test_seleccion_fuera_de_fichas_falla_cerrado(tmp_path: Path) -> None:
    m = w5.unidad_lista_para_commit(tmp_path)
    try:
        derivar_ejes_vivos(
            m.coordinador.leer_unidad(),
            tmp_path,
            personaje_seleccionado="pj_x",
            fichas=["pj_a"],
        )
    except ErrorTargetIncoherente:
        return
    raise AssertionError("una selección fuera de fichas debe fallar cerrado")


def test_recomponer_target_con_seleccion_preserva_m_v3(tmp_path: Path) -> None:
    m = w5.unidad_lista_para_commit(tmp_path)
    rec = recomponer_target(
        m.coordinador.leer_unidad(),
        tmp_path,
        commit_id="cid",
        personaje_seleccionado="pj_b",
        fichas=["pj_a", "pj_b"],
    )
    assert rec.estado.personaje_activo_id == "pj_b"
    assert rec.estado.version_schema == 3
    assert rec.estado.escena_actual == ""
    assert rec.estado.capitulo_id == ""


# -- planner / tool: validación same-campaign --------------------------------


def _ctx(turno_tx_id: str = "tx") -> ContextoPlanificacion:
    return ContextoPlanificacion(CAMPAÑA, turno_tx_id, w6.SID, timestamp=TS)


def _inv(personaje_id: str, campaña_id: str = CAMPAÑA) -> Invocacion:
    return Invocacion(
        ordinal=0,
        invocation_id="inv0",
        tool_name="personaje.seleccionar",
        args_canonicos={"campaña_id": campaña_id, "personaje_id": personaje_id},
    )


def test_planner_seleccion_valida_y_es_puro(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    plan = planificar_personaje_seleccionar(gestor, _ctx(), _inv("pj_a"))
    assert plan.ok is True
    assert plan.mutante is False  # sin efectos de dominio: la selección la aplica el COMMIT


def test_planner_seleccion_ajena_falla(tmp_path: Path) -> None:
    gestor = _montar(tmp_path, fichas=("pj_a",))
    plan = planificar_personaje_seleccionar(gestor, _ctx(), _inv("pj_z"))
    assert plan.ok is False
    assert any("no existe" in e for e in plan.tool_result_canonico["errores"])


def test_planner_seleccion_campaña_inexistente_falla(tmp_path: Path) -> None:
    gestor = _montar(tmp_path, fichas=("pj_a",))
    plan = planificar_personaje_seleccionar(gestor, _ctx(), _inv("pj_a", campaña_id="otra"))
    assert plan.ok is False


# -- COMMIT real: M.personaje_activo_id --------------------------------------


def test_commit_selecciona_personaje_en_m(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_b")
    # ANTES del COMMIT: M no cambia.
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id is None
    res = _cerrar_y_commit(co, tmp_path)
    assert res.despachos == 1
    m = gestor.cargar_estado_partida(CAMPAÑA)
    assert m.personaje_activo_id == "pj_b"
    assert m.version_schema == 3


def test_seleccion_a_luego_b_reinicio(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_a")
    _cerrar_y_commit(co, tmp_path)
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id == "pj_a"

    co2 = w6.abrir(tmp_path)
    _seleccionar_plan(co2, "pj_b")
    _cerrar_y_commit(co2, tmp_path)
    # "Reinicio": se relee `M` de disco.
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id == "pj_b"


def test_seleccion_ajena_no_muta_m(tmp_path: Path) -> None:
    gestor = _montar(tmp_path, fichas=("pj_a",))
    antes = (tmp_path / "campañas" / CAMPAÑA / "estado_partida.json").read_bytes()
    plan = planificar_personaje_seleccionar(gestor, _ctx(), _inv("pj_z"))
    assert plan.ok is False
    despues = (tmp_path / "campañas" / CAMPAÑA / "estado_partida.json").read_bytes()
    assert antes == despues
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id is None


def test_creacion_no_selecciona_y_seleccion_explicita_si(tmp_path: Path) -> None:
    """Crear no selecciona; seleccionar es la única vía de fijar el activo."""
    gestor = _montar(tmp_path, fichas=("pj_a",))
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id is None
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_a")
    _cerrar_y_commit(co, tmp_path)
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id == "pj_a"


# -- M v3, ficha intacta, lectura W5 y COMMIT idempotente ---------------------


def test_seleccion_preserva_escena_y_capitulo_m_v3(tmp_path: Path) -> None:
    import json

    w6.montar_campaña(tmp_path)
    ruta_m = tmp_path / "campañas" / CAMPAÑA / "estado_partida.json"
    m = json.loads(ruta_m.read_text())
    m["escena_actual"] = "e1"
    m["capitulo_id"] = "c1"
    ruta_m.write_text(json.dumps(m), encoding="utf-8")
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMPAÑA, _ficha("pj_a"))
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_a")
    _cerrar_y_commit(co, tmp_path)
    estado = gestor.cargar_estado_partida(CAMPAÑA)
    assert estado.personaje_activo_id == "pj_a"
    assert estado.escena_actual == "e1"
    assert estado.capitulo_id == "c1"
    assert estado.version_schema == 3


def test_seleccion_no_muta_la_ficha(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_a")
    _cerrar_y_commit(co, tmp_path)
    # La ficha queda byte-idéntica (la selección no edita la ficha).
    assert gestor.cargar_ficha(CAMPAÑA, "pj_a").id == "pj_a"
    ruta = tmp_path / "campañas" / CAMPAÑA / "fichas" / "pj_a.json"
    assert ruta.is_file()


def test_obtener_activo_tras_commit_devuelve_seleccionado(tmp_path: Path) -> None:
    from dm_agent.herramientas.personaje import crear_herramientas_personaje_lectura
    from dm_agent.herramientas.registro import RegistroHerramientas

    gestor = _montar(tmp_path)
    reg = RegistroHerramientas()
    for tool in crear_herramientas_personaje_lectura(gestor):
        reg.registrar(tool)
    assert (
        reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMPAÑA).datos["activo"]
        is None
    )
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_b")
    _cerrar_y_commit(co, tmp_path)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMPAÑA)
    assert res.ok and res.datos["activo"]["id"] == "pj_b"


def test_commit_limpia_pendiente_y_conserva_m(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _seleccionar_plan(co, "pj_a")
    _cerrar_y_commit(co, tmp_path)
    assert not (tmp_path / "campañas" / CAMPAÑA / "turno_pendiente.json").exists()
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id == "pj_a"


def _montar_con_predecesor(tmp_path: Path, predecesor: str = "pj_p") -> Any:
    """Monta la campaña con `M.personaje_activo_id` fijado ANTES del BEGIN."""
    import json

    w6.montar_campaña(tmp_path)
    ruta_m = tmp_path / "campañas" / CAMPAÑA / "estado_partida.json"
    m = json.loads(ruta_m.read_text())
    m["personaje_activo_id"] = predecesor
    ruta_m.write_text(json.dumps(m), encoding="utf-8")
    gestor = GestorEstado(tmp_path)
    for pid in (predecesor, "pj_x"):
        gestor.guardar_ficha(CAMPAÑA, _ficha(pid))
    return w6.abrir(tmp_path)


def test_precedencia_predecesor_sobre_ausencia_de_fuentes(tmp_path: Path) -> None:
    """Predecesor válido gana cuando no hay selección ni combate (aunque haya varias fichas)."""
    co = _montar_con_predecesor(tmp_path, "pj_p")
    _fase, activo = derivar_ejes_vivos(co.leer_unidad(), tmp_path, fichas=["pj_p", "pj_x"])
    assert activo == "pj_p"


# -- R3-W7 F1: elegibilidad APPLIED-only -------------------------------------


def test_helper_plan_intent_no_es_elegible(tmp_path: Path) -> None:
    from dm_agent.estado.coordinador import personaje_seleccionado_aplicado

    _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_new", "r0", ejecutar=False)
    assert personaje_seleccionado_aplicado(co.leer_unidad()) is None


def test_helper_applied_anterior_gana_a_intent_nueva(tmp_path: Path) -> None:
    from dm_agent.estado.coordinador import personaje_seleccionado_aplicado

    _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_a", "r0", ejecutar=True)
    _publicar_seleccion(co, "pj_b", "r1", ejecutar=False)
    assert personaje_seleccionado_aplicado(co.leer_unidad()) == "pj_a"


def test_helper_applied_nueva_gana(tmp_path: Path) -> None:
    from dm_agent.estado.coordinador import personaje_seleccionado_aplicado

    _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_a", "r0", ejecutar=True)
    _publicar_seleccion(co, "pj_b", "r1", ejecutar=True)
    assert personaje_seleccionado_aplicado(co.leer_unidad()) == "pj_b"


def test_commit_ignora_plan_intent(tmp_path: Path) -> None:
    from dm_agent.estado.commit import ErrorPrepareIlegal

    gestor = _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_new", "r0", ejecutar=False)
    try:
        co.preparar_commit(co.leer_unidad(), timestamp="t")
    except ErrorPrepareIlegal:
        pass
    else:
        raise AssertionError("un plan INTENT no debe permitir PREPARE")
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id is None


def _registro_lectura(gestor):
    from dm_agent.herramientas.personaje import crear_herramientas_personaje_lectura
    from dm_agent.herramientas.registro import RegistroHerramientas

    reg = RegistroHerramientas()
    for tool in crear_herramientas_personaje_lectura(gestor):
        reg.registrar(tool)
    return reg


def test_obtener_activo_no_ve_seleccion_pendiente(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    reg = _registro_lectura(gestor)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_new", "r0", ejecutar=False)  # INTENT
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMPAÑA)
    assert res.ok and res.datos["activo"] is None


def test_obtener_activo_no_ve_seleccion_applied_sin_commit(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    reg = _registro_lectura(gestor)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_b", "r0", ejecutar=True)  # APPLIED, sin COMMIT
    assert (
        reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMPAÑA).datos["activo"]
        is None
    )
    _cerrar_y_commit(co, tmp_path)
    assert (
        reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMPAÑA).datos["activo"]["id"]
        == "pj_b"
    )


def test_recuperacion_seleccion_converge_una_vez(tmp_path: Path) -> None:
    gestor = _montar(tmp_path)
    co = w6.abrir(tmp_path)
    _publicar_seleccion(co, "pj_a", "r0", ejecutar=True)
    _cerrar_unidad(co, tmp_path)
    co.preparar_commit(co.leer_unidad(), timestamp="t")  # CLASE-B, sin confirmar
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id is None
    # Recovery: completa el COMMIT con la selección APPLIED.
    co.commit_unidad(co.leer_unidad(), timestamp="t2")
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id == "pj_a"
    # Segunda recuperación: no-op idempotente.
    co.reparar_r0_03()
    assert gestor.cargar_estado_partida(CAMPAÑA).personaje_activo_id == "pj_a"
    # El evento de COMMIT aparece exactamente una vez (no se reaplica).
    import json

    ruta_e = tmp_path / "campañas" / CAMPAÑA / "eventos.jsonl"
    eventos = [json.loads(ln) for ln in ruta_e.read_text().splitlines() if ln.strip()]
    assert len([e for e in eventos if e.get("tool") == "turno.confirmar"]) == 1
