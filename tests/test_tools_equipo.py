"""Tests de tools de equipo/economía y cierre de D-COMBATE-08 (DM-08)."""

from __future__ import annotations

from typing import Any

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha, ObjetoInventario
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion
from dm_agent.estado.transicion import GestorTransiciones
from dm_agent.herramientas.combate import crear_tools_combate
from dm_agent.herramientas.equipo import (
    crear_planificadores_equipo,
    crear_tools_equipo,
)
from dm_agent.herramientas.registro import RegistroHerramientas

CAMP = "camp_dm08"


def _ficha(
    personaje_id: str = "pj_aria",
    *,
    oro: int = 100,
    hp_actual: int = 12,
    hp_max: int = 12,
    inventario: list[ObjetoInventario] | None = None,
    fuerza: int = 16,
    destreza: int = 14,
) -> Ficha:
    return Ficha(
        id=personaje_id,
        nombre="Aria",
        clase="fighter",
        clase_id="fighter",
        nivel=1,
        raza="Humana",
        atributos=Atributos(
            fuerza=fuerza,
            destreza=destreza,
            constitucion=14,
            inteligencia=10,
            sabiduria=10,
            carisma=10,
        ),
        hp_max=hp_max,
        hp_actual=hp_actual,
        ca=16,
        bonificador_competencia=2,
        oro=oro,
        inventario=inventario or [],
    )


@pytest.fixture
def entorno(tmp_path):
    gestor = GestorEstado(tmp_path)
    combate_gestor = GestorCombateNarrativo(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos, combate_gestor=combate_gestor)
    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_equipo(gestor, eventos, transiciones):
        reg.registrar(tool)
    for tool in crear_tools_combate(combate_gestor, eventos, gestor, transiciones):
        reg.registrar(tool)
    return reg, gestor, combate_gestor, eventos, transiciones


def _arma_espada_corta(*, equipada: bool = True) -> ObjetoInventario:
    return ObjetoInventario(
        id="espada_corta",
        nombre="Espada corta",
        cantidad=1,
        equipado=equipada,
        categoria="arma",
        dano="1d6",
        tipo_dano="perforante",
        propiedades=["sutil", "ligera"],
        valor_oro=10,
        catalogo_id="espada_corta",
    )


def _arma_maza(*, equipada: bool = False) -> ObjetoInventario:
    return ObjetoInventario(
        id="maza",
        nombre="Maza",
        cantidad=1,
        equipado=equipada,
        categoria="arma",
        dano="1d6",
        tipo_dano="contundente",
        propiedades=[],
        valor_oro=5,
        catalogo_id="maza",
    )


def _pocion(cantidad: int = 1) -> ObjetoInventario:
    return ObjetoInventario(
        id="pocion_de_curacion",
        nombre="Poción de curación",
        cantidad=cantidad,
        categoria="consumible",
        valor_oro=50,
        catalogo_id="pocion_de_curacion",
    )


# --------------------------------------------------------------------------- #
# equipo.comprar / equipo.vender / equipo.otorgar_oro
# --------------------------------------------------------------------------- #


def test_comprar_objeto_srd_descuenta_oro_y_emite_evento(entorno):
    reg, gestor, _cg, eventos, _tr = entorno
    gestor.guardar_ficha(CAMP, _ficha(oro=60))

    res = reg.dispatch(
        "equipo.comprar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="espada_corta",
        cantidad=2,
        motivo="armería",
    )
    assert res.ok, res.errores
    assert res.datos["gasto"] == 20
    assert res.datos["oro_antes"] == 60
    assert res.datos["oro_despues"] == 40

    ficha = gestor.cargar_ficha(CAMP, "pj_aria")
    assert ficha.oro == 40
    assert len(ficha.inventario) == 1
    assert ficha.inventario[0].id == "espada_corta"
    assert ficha.inventario[0].cantidad == 2

    ev = eventos.listar(CAMP)[-1]
    assert ev.tipo == "objeto_comprado"
    assert ev.datos["gasto"] == 20


def test_comprar_rechaza_oro_insuficiente_capacidad_y_objeto_desconocido(entorno):
    reg, gestor, _cg, _ev, _tr = entorno
    gestor.guardar_ficha(CAMP, _ficha(oro=5))

    sin_oro = reg.dispatch(
        "equipo.comprar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="pocion_de_curacion",
    )
    assert not sin_oro.ok
    assert any("ORO_INSUFICIENTE" in e for e in sin_oro.errores)

    desconocido = reg.dispatch(
        "equipo.comprar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="espada_legendaria_inventada",
    )
    assert not desconocido.ok

    # Capacidad máxima (20 objetos)
    gestor.guardar_ficha(
        CAMP,
        _ficha(
            oro=500,
            inventario=[
                ObjetoInventario(id="flecha", nombre="Flecha", cantidad=20, categoria="utilidad")
            ],
        ),
    )
    sin_espacio = reg.dispatch(
        "equipo.comprar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="daga",
    )
    assert not sin_espacio.ok
    assert any("CAPACIDAD_EXCEDIDA" in e for e in sin_espacio.errores)


def test_vender_objeto_parcial_y_total_actualiza_oro(entorno):
    reg, gestor, _cg, eventos, _tr = entorno
    gestor.guardar_ficha(
        CAMP,
        _ficha(oro=10, inventario=[_pocion(cantidad=2)]),
    )

    res = reg.dispatch(
        "equipo.vender",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="pocion_de_curacion",
        cantidad=1,
    )
    assert res.ok, res.errores
    assert res.datos["ingreso"] == 25
    assert res.datos["oro_despues"] == 35

    ficha = gestor.cargar_ficha(CAMP, "pj_aria")
    assert ficha.oro == 35
    assert ficha.inventario[0].cantidad == 1
    assert eventos.listar(CAMP)[-1].tipo == "objeto_vendido"

    exceso = reg.dispatch(
        "equipo.vender",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="pocion_de_curacion",
        cantidad=3,
    )
    assert not exceso.ok
    assert any("STOCK_INSUFICIENTE" in e for e in exceso.errores)


def test_otorgar_oro_incrementa_y_valida(entorno):
    reg, gestor, _cg, eventos, _tr = entorno
    gestor.guardar_ficha(CAMP, _ficha(oro=15))

    res = reg.dispatch(
        "equipo.otorgar_oro",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        cantidad=35,
        motivo="recompensa",
    )
    assert res.ok, res.errores
    assert res.datos["oro_antes"] == 15
    assert res.datos["oro_despues"] == 50
    assert gestor.cargar_ficha(CAMP, "pj_aria").oro == 50
    assert eventos.listar(CAMP)[-1].tipo == "oro_otorgado"

    invalido = reg.dispatch(
        "equipo.otorgar_oro",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        cantidad=0,
    )
    assert not invalido.ok


# --------------------------------------------------------------------------- #
# equipo.usar_consumible
# --------------------------------------------------------------------------- #


def test_usar_consumible_pocion_cura_con_formula_catalogo_y_resetea_muerte(entorno):
    reg, gestor, _cg, eventos, _tr = entorno
    ficha_caida = _ficha(hp_actual=0, hp_max=20, inventario=[_pocion(cantidad=2)]).model_copy(
        update={
            "salvaciones_muerte_exitos": 1,
            "salvaciones_muerte_fallos": 2,
            "estabilizado": True,
        }
    )
    gestor.guardar_ficha(CAMP, ficha_caida)

    res = reg.dispatch(
        "equipo.usar_consumible",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="pocion_de_curacion",
        semilla=42,
    )
    assert res.ok, res.errores
    assert res.datos["curacion_formula"] == "2d4+2"
    assert res.datos["curacion_aplicada"] > 0
    assert res.datos["cantidad_despues"] == 1

    ficha = gestor.cargar_ficha(CAMP, "pj_aria")
    assert ficha.hp_actual == res.datos["hp_despues"]
    assert ficha.salvaciones_muerte_exitos == 0
    assert ficha.salvaciones_muerte_fallos == 0
    assert ficha.estabilizado is False
    assert ficha.inventario[0].cantidad == 1

    tipos = [e.tipo for e in eventos.listar(CAMP)]
    assert tipos[-2:] == ["consumible_usado", "curacion_aplicada"]


def test_usar_consumible_rechaza_no_consumible_o_ausente(entorno):
    reg, gestor, _cg, _ev, _tr = entorno
    gestor.guardar_ficha(CAMP, _ficha(inventario=[_arma_espada_corta()]))

    no_consumible = reg.dispatch(
        "equipo.usar_consumible",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="espada_corta",
    )
    assert not no_consumible.ok

    ausente = reg.dispatch(
        "equipo.usar_consumible",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        objeto_id="pocion_de_curacion",
    )
    assert not ausente.ok


# --------------------------------------------------------------------------- #
# Planificadores puros (R1-05 / DM-10)
# --------------------------------------------------------------------------- #


def test_planificadores_equipo_son_puros_y_sellan_transicion(tmp_path):
    gestor = GestorEstado(tmp_path)
    gestor.guardar_ficha(CAMP, _ficha(oro=100))
    planificadores = crear_planificadores_equipo(gestor)
    ctx = ContextoPlanificacion(campaña_id=CAMP, turno_tx_id="t1")
    inv = Invocacion(
        ordinal=0,
        invocation_id="inv_1",
        tool_name="equipo.comprar",
        args_canonicos={
            "campaña_id": CAMP,
            "personaje_id": "pj_aria",
            "objeto_id": "espada_corta",
            "cantidad": 1,
        },
    )
    plan = planificadores["equipo.comprar"](ctx, inv)
    assert plan.ok
    assert len(plan.dominios) == 1
    assert plan.dominios[0].operacion == "ficha"
    # El planificador NO escribe en disco: la ficha sigue intacta
    assert gestor.cargar_ficha(CAMP, "pj_aria").oro == 100
    assert gestor.cargar_ficha(CAMP, "pj_aria").inventario == []


# --------------------------------------------------------------------------- #
# D-COMBATE-08: combate.atacar_enemigo deriva arma equipada
# --------------------------------------------------------------------------- #


def _iniciar_combate(reg: RegistroHerramientas) -> str:
    res = reg.dispatch(
        "combate.iniciar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_aria",
        enemigos=[{"id": "goblin_1", "nombre": "Goblin", "hp_max": 12, "hp_actual": 12, "ca": 10}],
    )
    assert res.ok, res.errores
    return str(res.datos["combate"]["id"])


def test_atacar_enemigo_deriva_dano_y_tipo_desde_arma_equipada(entorno, monkeypatch):
    reg, gestor, _cg, eventos, _tr = entorno
    gestor.guardar_ficha(
        CAMP,
        _ficha(fuerza=16, destreza=14, inventario=[_arma_espada_corta(equipada=True)]),
    )
    combate_id = _iniciar_combate(reg)

    monkeypatch.setattr("dm_agent.herramientas.combate._tirar_tiradas_ataque", lambda m, s: [15])
    capturado: dict[str, Any] = {}

    def _fake_dano(expr: str, semilla: int | None) -> int:
        capturado["expr"] = expr
        return 5

    monkeypatch.setattr("dm_agent.herramientas.combate._tirar_dano", _fake_dano)

    # Sin pasar dano, tipo_dano ni modificador_ataque: se derivan de espada_corta (+2 DES +2 comp = +4, 1d6+2 perforante)
    res = reg.dispatch(
        "combate.atacar_enemigo",
        ctx=None,
        campaña_id=CAMP,
        combate_id=combate_id,
        atacante_id="pj_aria",
        enemigo_id="goblin_1",
    )
    assert res.ok, res.errores
    assert capturado["expr"] == "1d6+2"
    assert res.datos["modificador_ataque"] == 4
    assert res.datos["tipo_dano"] == "perforante"
    assert res.datos["arma_id"] == "espada_corta"
    assert eventos.listar(CAMP)[-1].datos["tipo_dano"] == "perforante"


def test_atacar_enemigo_prioriza_arma_equipada_y_acepta_arma_id_explicito(entorno, monkeypatch):
    reg, gestor, _cg, _ev, _tr = entorno
    gestor.guardar_ficha(
        CAMP,
        _ficha(
            fuerza=16,
            destreza=14,
            inventario=[_arma_espada_corta(equipada=True), _arma_maza(equipada=False)],
        ),
    )
    combate_id = _iniciar_combate(reg)

    monkeypatch.setattr("dm_agent.herramientas.combate._tirar_tiradas_ataque", lambda m, s: [15])
    capturado: dict[str, Any] = {}

    def _fake_dano(expr: str, semilla: int | None) -> int:
        capturado["expr"] = expr
        return 6

    monkeypatch.setattr("dm_agent.herramientas.combate._tirar_dano", _fake_dano)

    # Aunque el LLM pase daño/tipo_dano distintos, prevalece el arma equipada (espada_corta)
    res_prio = reg.dispatch(
        "combate.atacar_enemigo",
        ctx=None,
        campaña_id=CAMP,
        combate_id=combate_id,
        atacante_id="pj_aria",
        enemigo_id="goblin_1",
        dano="3d10+9",
        tipo_dano="fuego",
    )
    assert res_prio.ok, res_prio.errores
    assert capturado["expr"] == "1d6+2"
    assert res_prio.datos["tipo_dano"] == "perforante"

    # arma_id explícito selecciona la maza (+3 FUE +2 comp = +5, 1d6+3 contundente)
    res_maza = reg.dispatch(
        "combate.atacar_enemigo",
        ctx=None,
        campaña_id=CAMP,
        combate_id=combate_id,
        atacante_id="pj_aria",
        enemigo_id="goblin_1",
        arma_id="maza",
    )
    assert res_maza.ok, res_maza.errores
    assert capturado["expr"] == "1d6+3"
    assert res_maza.datos["modificador_ataque"] == 5
    assert res_maza.datos["tipo_dano"] == "contundente"
    assert res_maza.datos["arma_id"] == "maza"

    # arma_id inexistente falla cerrado
    res_err = reg.dispatch(
        "combate.atacar_enemigo",
        ctx=None,
        campaña_id=CAMP,
        combate_id=combate_id,
        atacante_id="pj_aria",
        enemigo_id="goblin_1",
        arma_id="arco_inexistente",
    )
    assert not res_err.ok


def test_atacar_enemigo_mantiene_compatibilidad_legacy_sin_arma_equipada(entorno, monkeypatch):
    reg, gestor, _cg, _ev, _tr = entorno
    gestor.guardar_ficha(CAMP, _ficha(inventario=[]))
    combate_id = _iniciar_combate(reg)

    monkeypatch.setattr("dm_agent.herramientas.combate._tirar_tiradas_ataque", lambda m, s: [14])
    monkeypatch.setattr("dm_agent.herramientas.combate._tirar_dano", lambda expr, s: 4)

    res = reg.dispatch(
        "combate.atacar_enemigo",
        ctx=None,
        campaña_id=CAMP,
        combate_id=combate_id,
        atacante_id="pj_aria",
        enemigo_id="goblin_1",
        modificador_ataque=5,
        dano="1d8+3",
        tipo_dano="cortante",
    )
    assert res.ok, res.errores
    assert res.datos["dano"] == 4
    assert res.datos["tipo_dano"] == "cortante"
    assert "arma_id" not in res.datos
