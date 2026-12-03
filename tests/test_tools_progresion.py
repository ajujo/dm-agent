"""Tests de tools de progresión (`progresion.estado`, `progresion.subir_nivel`) (DM-09)."""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.campana import Campaña
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.planificacion import ContextoPlanificacion
from dm_agent.herramientas.progresion import crear_tools_progresion, planificar_subir_nivel
from dm_agent.herramientas.registro import RegistroHerramientas

CAMP = "camp_prog"
PJ = "pj_mago"
GUERRERO = "pj_guerrero"


def _setup(tmp_path: Path):
    gestor = GestorEstado(tmp_path)
    gestor.crear_campaña_si_no_existe(CAMP)
    gestor.escribir_meta_por_texto(CAMP, texto_meta_persistido(Campaña(id=CAMP, nombre=CAMP)))
    eventos = RegistroEventosEstado(tmp_path)
    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_progresion(gestor, eventos):
        reg.registrar(tool)
    return reg, gestor, eventos


def _seed_mago(gestor: GestorEstado, **overrides) -> Ficha:
    datos = {
        "id": PJ,
        "nombre": "Elara",
        "clase": "Mago",
        "clase_id": "wizard",
        "nivel": 1,
        "raza": "Elfo",
        "trasfondo": "Sabio",
        "atributos": Atributos(
            fuerza=8,
            destreza=14,
            constitucion=14,
            inteligencia=16,
            sabiduria=12,
            carisma=10,
        ),
        "hp_max": 8,
        "hp_actual": 8,
        "ca": 12,
        "bonificador_competencia": 2,
        "xp": 300,
        "conjuros_conocidos": ["descarga_de_fuego", "proyectil_magico"],
        "huecos_conjuro_max": 3,
        "huecos_conjuro_actual": 3,
    }
    datos.update(overrides)
    ficha = Ficha(**datos)
    gestor.escribir_ficha_por_texto(CAMP, ficha.id, ficha.model_dump_json(indent=2))
    return ficha


def _seed_guerrero(gestor: GestorEstado, **overrides) -> Ficha:
    datos = {
        "id": GUERRERO,
        "nombre": "Tyr",
        "clase": "Guerrero",
        "clase_id": "fighter",
        "nivel": 2,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": Atributos(
            fuerza=16,
            destreza=12,
            constitucion=14,
            inteligencia=8,
            sabiduria=10,
            carisma=10,
        ),
        "hp_max": 20,
        "hp_actual": 20,
        "ca": 16,
        "bonificador_competencia": 2,
        "xp": 750,
    }
    datos.update(overrides)
    ficha = Ficha(**datos)
    gestor.escribir_ficha_por_texto(CAMP, ficha.id, ficha.model_dump_json(indent=2))
    return ficha


def _seed_aventura(gestor: GestorEstado, estado: AventuraEstado) -> None:
    aventura = Aventura(
        id="av_1",
        campaña_id=CAMP,
        nombre="Cripta",
        estado=estado,
    )
    ruta = gestor.ruta_meta_aventura(CAMP, aventura.id)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(aventura.model_dump_json(indent=2), encoding="utf-8")


def test_progresion_estado_y_bloqueo_aventura_activa(tmp_path: Path) -> None:
    reg, gestor, _ = _setup(tmp_path)
    _seed_mago(gestor, xp=900)
    _seed_aventura(gestor, AventuraEstado.ACTIVA)

    estado = reg.dispatch("progresion.estado", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert estado.ok, estado.errores
    assert estado.datos["puede_subir"] is False
    assert estado.datos["aventura_activa"] is True
    assert "activa" in estado.datos["motivo"].lower()

    subida = reg.dispatch(
        "progresion.subir_nivel",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="armadura_de_mago",
    )
    assert not subida.ok
    assert gestor.cargar_ficha(CAMP, PJ).nivel == 1


def test_progresion_subir_nivel_entre_aventuras_avanza_uno_y_conserva_xp(tmp_path: Path) -> None:
    reg, gestor, eventos = _setup(tmp_path)
    _seed_mago(gestor, xp=900)
    _seed_aventura(gestor, AventuraEstado.PAUSADA)

    res = reg.dispatch(
        "progresion.subir_nivel",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="srd:conjuro:armadura_de_mago",
    )
    assert res.ok, res.errores
    assert res.datos["nivel_anterior"] == 1
    assert res.datos["nivel_nuevo"] == 2
    assert res.datos["hp_ganados"] == 6  # (6 // 2 + 1) + mod_CON(+2)

    ficha_post = gestor.cargar_ficha(CAMP, PJ)
    assert ficha_post.nivel == 2
    assert ficha_post.xp == 900
    assert ficha_post.hp_max == 14
    assert ficha_post.huecos_conjuro_max == 4
    assert "armadura_de_mago" in ficha_post.conjuros_conocidos
    assert len(eventos.listar(CAMP)) == 1
    assert eventos.listar(CAMP)[0].tipo == "nivel_subido"


def test_progresion_subir_nivel_3_exige_rasgo_y_planificador_es_puro(tmp_path: Path) -> None:
    reg, gestor, _ = _setup(tmp_path)
    _seed_guerrero(gestor, nivel=2, xp=750)

    sin_rasgo = reg.dispatch(
        "progresion.subir_nivel", ctx=None, campaña_id=CAMP, personaje_id=GUERRERO
    )
    assert not sin_rasgo.ok
    assert gestor.cargar_ficha(CAMP, GUERRERO).nivel == 2

    # Planificador puro: sella transición sin escribir en disco
    inv = Invocacion(
        invocation_id="inv_prog",
        ordinal=0,
        tool_name="progresion.subir_nivel",
        args_canonicos={"campaña_id": CAMP, "personaje_id": GUERRERO, "rasgo_id": "tomar_aliento"},
    )
    plan = planificar_subir_nivel(
        gestor,
        ContextoPlanificacion(
            campaña_id=CAMP, turno_tx_id="tx_1", timestamp="2026-12-03T00:00:00Z"
        ),
        inv,
    )
    assert plan.ok is True
    assert len(plan.dominios) == 1
    assert gestor.cargar_ficha(CAMP, GUERRERO).nivel == 2

    con_rasgo = reg.dispatch(
        "progresion.subir_nivel",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=GUERRERO,
        rasgo_id="tomar_aliento",
    )
    assert con_rasgo.ok, con_rasgo.errores
    ficha_post = gestor.cargar_ficha(CAMP, GUERRERO)
    assert ficha_post.nivel == 3
    assert "tomar_aliento" in ficha_post.rasgos
