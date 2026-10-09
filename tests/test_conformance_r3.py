"""R3 W9 — Casos integrados de conformidad (G6/G9/G10/G11/G12/G14).

Prueba el contrato congelado R3 sobre el borde productivo real: paridad rápido↔completo,
caso marcial sin competencias operativas, lanzador con identidad sin conjuros,
persistencia/reinicio, selección activa durable y reintento de creación.

Autoridad: `doc/plans/2026-10-06-r3-generador-personajes-asistido.md` Task 12;
`TEST-MAP-R3.md` G6/G9/G10/G11/G12/G14; `PLAN-VERIFICATION-R3.md §5`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.campana import Campaña
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import FaseEjecucion, Invocacion
from dm_agent.estado.clasificacion_storage import SUBDIR_SESIONES
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    LlamadaLLM,
    PlanInvocacion,
    construir_llm_tool_batch,
)
from dm_agent.estado.transicion import GestorTransiciones, TransicionInterrumpida
from dm_agent.herramientas.ficha import crear_tools_ficha
from dm_agent.herramientas.personaje import (
    crear_tools_personaje,
    planificar_personaje_seleccionar,
)
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.nucleo import arranque
from dm_agent.personaje.markdown import (
    detectar_ficha_md_divergente,
    render_ficha_markdown,
    ruta_ficha_md,
)
from tests._r1_05_harness import w5, w6

CAMP = w6.CAMPAÑA
OTRA = "campana_otra"
TS = "2026-01-01T00:00:00+00:00"


# -- harness ------------------------------------------------------------------- #


def _setup(tmp_path: Path):
    """Campaña R3 real: `M` v3 + sesión + meta + registro con la familia completa."""
    w6.montar_campaña(tmp_path)
    gestor = GestorEstado(tmp_path)
    gestor.escribir_meta_por_texto(CAMP, texto_meta_persistido(Campaña(id=CAMP, nombre=CAMP)))
    gestor.escribir_meta_por_texto(OTRA, texto_meta_persistido(Campaña(id=OTRA, nombre=OTRA)))
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos)
    gestor.transiciones = transiciones
    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_personaje(gestor, eventos, transiciones=transiciones):
        reg.registrar(tool)
    for tool in crear_tools_ficha(gestor, eventos, transiciones=transiciones):
        reg.registrar(tool)
    return reg, gestor, eventos, transiciones


def _elecciones(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "campaña_id": CAMP,
        "nombre": "Thalindra",
        "clase_id": "fighter",
        "especie_id": "human",
        "trasfondo_id": "soldier",
    }
    base.update(overrides)
    return base


def _crear(reg: RegistroHerramientas, **overrides: Any):
    return reg.dispatch(
        "personaje.crear", ctx=None, campaña_id=CAMP, elecciones=_elecciones(**overrides)
    )


def _md(tmp_path: Path, pid: str, campaña: str = CAMP) -> Path:
    return ruta_ficha_md(campaña, pid, raiz_storage=tmp_path)


def _seed_ficha(gestor: GestorEstado, pid: str, nombre: str = "T") -> None:
    """Ficha autoritativa sin evento (montaje del escenario de selección, patrón W7)."""
    ficha = Ficha(
        id=pid,
        nombre=nombre,
        clase="Guerrero",
        nivel=1,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=15,
            destreza=14,
            constitucion=13,
            inteligencia=8,
            sabiduria=10,
            carisma=12,
        ),
        hp_max=11,
        hp_actual=11,
        ca=16,
        bonificador_competencia=2,
    )
    gestor.escribir_ficha_por_texto(CAMP, pid, ficha.model_dump_json(indent=2))


def _asercion_md_current(tmp_path: Path, gestor: GestorEstado, pid: str) -> None:
    ruta = _md(tmp_path, pid)
    ficha = gestor.cargar_ficha(CAMP, pid)
    assert ruta.is_file()
    assert ruta.read_text(encoding="utf-8") == render_ficha_markdown(ficha)
    assert detectar_ficha_md_divergente(CAMP, pid, raiz_storage=tmp_path) is False


def _publicar_y_aplicar_seleccion(co: Any, personaje_id: str) -> None:
    u = co.leer_unidad()
    batch = construir_llm_tool_batch(
        campaña_id=CAMP,
        turno_tx_id=u.turno_tx_id,
        response_identity=f"sel-{personaje_id}",
        llamadas=[
            LlamadaLLM(
                "personaje.seleccionar",
                {"campaña_id": CAMP, "personaje_id": personaje_id},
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
        tool_result_canonico={"campaña_id": CAMP, "personaje_id": personaje_id},
        timestamp="t",
    )
    co.contexto.publicar_invocacion_planificada(inv, plan)
    co.ejecutar_invocacion(inv)


def _cerrar_unidad(co: Any, tmp_path: Path) -> None:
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


def _seleccionar_y_commit(tmp_path: Path, personaje_id: str) -> Any:
    co = w6.abrir(tmp_path)
    _publicar_y_aplicar_seleccion(co, personaje_id)
    _cerrar_unidad(co, tmp_path)
    return co.commit_unidad(co.leer_unidad(), timestamp=TS)


# -- G6: paridad rápido ↔ completo -------------------------------------------- #


def test_paridad_rapido_completo(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    # Flujo rápido: `proponer` rellena atributos + equipo; `crear` persiste el borrador.
    prop = reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones(nombre="Rapido"))
    assert prop.ok, prop.errores
    borrador = prop.datos["borrador"]
    assert borrador["valido"] is True
    rapido = reg.dispatch(
        "personaje.crear", ctx=None, campaña_id=CAMP, elecciones=borrador["elecciones"]
    )
    assert rapido.ok, rapido.errores
    # Flujo completo: las mismas elecciones, explícitas.
    completo = reg.dispatch(
        "personaje.crear",
        ctx=None,
        campaña_id=CAMP,
        elecciones=_elecciones(
            nombre="Completo",
            atributos=borrador["elecciones"]["atributos"],
            equipo_inicial=borrador["elecciones"]["equipo_inicial"],
        ),
    )
    assert completo.ok, completo.errores
    a = gestor.cargar_ficha(CAMP, "rapido")
    b = gestor.cargar_ficha(CAMP, "completo")
    for campo in (
        "clase_id",
        "especie_id",
        "trasfondo_id",
        "hp_max",
        "hp_actual",
        "ca",
        "bonificador_competencia",
        "nivel",
    ):
        assert getattr(a, campo) == getattr(b, campo)
    assert a.atributos == b.atributos
    assert [i.model_dump() for i in a.inventario] == [i.model_dump() for i in b.inventario]
    _asercion_md_current(tmp_path, gestor, "rapido")
    _asercion_md_current(tmp_path, gestor, "completo")


# -- G10: marcial sin competencias operativas ---------------------------------- #


def test_caso_marcial_fighter_rogue(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    assert "competencias" not in Ficha.model_fields
    for nombre, clase in (("Fighter", "fighter"), ("Rogue", "rogue")):
        res = _crear(reg, nombre=nombre, clase_id=clase)
        assert res.ok, res.errores
        pid = nombre.lower()
        ficha = gestor.cargar_ficha(CAMP, pid)
        assert ficha.clase_id == clase
        assert not hasattr(ficha, "competencias")
        # G14: la `Ficha` rechaza un `competencias` inerte (extra="forbid").
        with pytest.raises(ValidationError):
            Ficha(**{**ficha.model_dump(), "competencias": ["atletismo"]})
        _asercion_md_current(tmp_path, gestor, pid)


# -- G11: lanzador identidad sin conjuros -------------------------------------- #


def test_caso_lanzador_wizard_cleric(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    prohibidos = {
        "conjuros",
        "hechizos",
        "trucos",
        "espacios_conjuro",
        "spell_slots",
        "nivel_lanzador",
    }
    assert not (prohibidos & set(Ficha.model_fields))
    for nombre, clase in (("Wizard", "wizard"), ("Cleric", "cleric")):
        res = _crear(reg, nombre=nombre, clase_id=clase)
        assert res.ok, res.errores
        pid = nombre.lower()
        ficha = gestor.cargar_ficha(CAMP, pid)
        assert ficha.clase_id == clase
        assert not (prohibidos & set(ficha.model_dump().keys()))
        _asercion_md_current(tmp_path, gestor, pid)


# -- G12: persistencia + reinicio ---------------------------------------------- #


def test_persistencia_reinicio(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    assert _crear(reg).ok
    # "Reinicio": nueva instancia de gestor relee la `Ficha` de disco.
    gestor2 = GestorEstado(tmp_path)
    ficha = gestor2.cargar_ficha(CAMP, "thalindra")
    assert ficha.clase_id == "fighter" and ficha.especie_id == "human"
    _asercion_md_current(tmp_path, gestor2, "thalindra")


# -- G9: dos fichas → seleccionar → reinicio conserva el activo ---------------- #


def test_g9_dos_fichas_seleccion_reinicio(tmp_path: Path) -> None:
    _reg, gestor, _, _ = _setup(tmp_path)
    _seed_ficha(gestor, "alfa", nombre="Alfa")
    _seed_ficha(gestor, "beta", nombre="Beta")
    assert gestor.cargar_estado_partida(CAMP).personaje_activo_id is None

    res_a = _seleccionar_y_commit(tmp_path, "alfa")
    assert res_a.despachos == 1
    assert gestor.cargar_estado_partida(CAMP).personaje_activo_id == "alfa"

    # "Reinicio": nueva lectura de `M` desde disco.
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMP).personaje_activo_id == "alfa"

    res_b = _seleccionar_y_commit(tmp_path, "beta")
    assert res_b.despachos == 1
    assert gestor.cargar_estado_partida(CAMP).personaje_activo_id == "beta"
    assert GestorEstado(tmp_path).cargar_estado_partida(CAMP).personaje_activo_id == "beta"


def test_g9_seleccion_ajena_falla_sin_mutar_m(tmp_path: Path) -> None:
    _reg, gestor, _, _ = _setup(tmp_path)
    _seed_ficha(gestor, "alfa", nombre="Alfa")
    _seed_ficha(gestor, "beta", nombre="Beta")
    ruta_m = tmp_path / "campañas" / CAMP / "estado_partida.json"
    antes = ruta_m.read_bytes()
    plan = planificar_personaje_seleccionar(
        gestor,
        ContextoPlanificacion(CAMP, "tx", CAMP, timestamp=TS),
        Invocacion(
            ordinal=0,
            invocation_id="inv-sel",
            tool_name="personaje.seleccionar",
            args_canonicos={"campaña_id": CAMP, "personaje_id": "zeta"},
        ),
    )
    assert plan.ok is False
    assert ruta_m.read_bytes() == antes
    assert gestor.cargar_estado_partida(CAMP).personaje_activo_id is None


# -- G12: reintento de creación no duplica ------------------------------------- #


def test_creacion_retry_no_duplica(tmp_path: Path) -> None:
    reg, gestor, eventos, transiciones = _setup(tmp_path)
    original = type(transiciones)._append_evento

    def revienta(self: Any, campaña_id: str, ev: Any) -> None:
        raise TransicionInterrumpida("fallo simulado del append")

    type(transiciones)._append_evento = revienta
    try:
        with pytest.raises(TransicionInterrumpida):
            _crear(reg)
    finally:
        type(transiciones)._append_evento = original
    # Estado escrito, pendiente vivo, evento ausente.
    assert gestor.listar_fichas(CAMP) == ["thalindra"]
    assert [e.tipo for e in eventos.listar(CAMP)] == []
    rec = transiciones.reparar(CAMP)
    assert rec.estado == "recuperada"
    # El escalón 8 de arranque regenera la proyección derivada desde la autoridad R0-03.
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    assert gestor.listar_fichas(CAMP) == ["thalindra"]
    assert [e.tipo for e in eventos.listar(CAMP)].count("personaje_creado") == 1
    # Reintento de una creación ya completada: colisión tipada, sin duplicar.
    otro = _crear(reg)
    assert otro.ok is False
    assert any("personaje_id_ocupado" in e for e in otro.errores)
    assert gestor.listar_fichas(CAMP) == ["thalindra"]
    _asercion_md_current(tmp_path, gestor, "thalindra")


# -- ficha.leer válida --------------------------------------------------------- #


def test_ficha_leer_valida(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    assert _crear(reg).ok
    res = reg.dispatch("ficha.leer", ctx=None, campaña_id=CAMP, personaje_id="thalindra")
    assert res.ok, res.errores
    assert res.datos["ficha"]["id"] == "thalindra"
    assert res.datos["ficha"]["clase_id"] == "fighter"
    _asercion_md_current(tmp_path, gestor, "thalindra")
