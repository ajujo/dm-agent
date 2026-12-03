"""Tests de tools de conjuros (`conjuros.listar`, `conjuros.lanzar`), descanso ampliado y Markdown (DM-09)."""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.campana import Campaña
from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.planificacion import ContextoPlanificacion
from dm_agent.herramientas.conjuros import crear_tools_conjuros, planificar_lanzar_conjuro
from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.personaje.markdown import render_ficha_markdown

CAMP = "camp_conjuros"
PJ = "pj_mago"
CLERIGO = "pj_clerigo"
COMB = "comb_1"


def _atributos_mago() -> Atributos:
    return Atributos(
        fuerza=8,
        destreza=14,
        constitucion=14,
        inteligencia=16,
        sabiduria=12,
        carisma=10,
    )


def _setup(tmp_path: Path):
    gestor = GestorEstado(tmp_path)
    gestor.crear_campaña_si_no_existe(CAMP)
    gestor.escribir_meta_por_texto(CAMP, texto_meta_persistido(Campaña(id=CAMP, nombre=CAMP)))
    eventos = RegistroEventosEstado(tmp_path)
    gestor_combate = GestorCombateNarrativo(tmp_path)
    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_conjuros(gestor, eventos, gestor_combate=gestor_combate):
        reg.registrar(tool)
    for tool in crear_tools_hp_xp(gestor, eventos):
        reg.registrar(tool)
    return reg, gestor, gestor_combate, eventos


def _seed_mago(gestor: GestorEstado, **overrides) -> Ficha:
    datos = {
        "id": PJ,
        "nombre": "Elara",
        "clase": "Mago",
        "clase_id": "wizard",
        "nivel": 3,
        "raza": "Elfo",
        "trasfondo": "Sabio",
        "atributos": _atributos_mago(),
        "hp_max": 18,
        "hp_actual": 10,
        "ca": 12,
        "bonificador_competencia": 2,
        "conjuros_conocidos": [
            "descarga_de_fuego",
            "proyectil_magico",
            "armadura_de_mago",
            "manos_ardientes",
            "inmovilizar_persona",
        ],
        "huecos_conjuro_max": 6,
        "huecos_conjuro_actual": 4,
        "rasgos": ["recuperacion_arcana"],
    }
    datos.update(overrides)
    ficha = Ficha(**datos)
    gestor.escribir_ficha_por_texto(CAMP, ficha.id, ficha.model_dump_json(indent=2))
    return ficha


def _seed_clerigo(gestor: GestorEstado, **overrides) -> Ficha:
    datos = {
        "id": CLERIGO,
        "nombre": "Aldous",
        "clase": "Clérigo",
        "clase_id": "cleric",
        "nivel": 3,
        "raza": "Humano",
        "trasfondo": "Acólito",
        "atributos": Atributos(
            fuerza=12,
            destreza=10,
            constitucion=14,
            inteligencia=10,
            sabiduria=16,
            carisma=12,
        ),
        "hp_max": 24,
        "hp_actual": 10,
        "ca": 16,
        "bonificador_competencia": 2,
        "conjuros_conocidos": ["llama_sagrada", "curar_heridas", "restablecimiento_menor"],
        "huecos_conjuro_max": 6,
        "huecos_conjuro_actual": 4,
    }
    datos.update(overrides)
    ficha = Ficha(**datos)
    gestor.escribir_ficha_por_texto(CAMP, ficha.id, ficha.model_dump_json(indent=2))
    return ficha


def _seed_combate(gestor_combate: GestorCombateNarrativo, *enemigos: EnemigoCombate) -> None:
    combate = CombateNarrativo(
        id=COMB,
        campaña_id=CAMP,
        personaje_id=PJ,
        enemigos=list(enemigos),
    )
    gestor_combate.guardar(combate)


def test_conjuros_listar_devuelve_conocidos_cd_y_bono(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    _seed_mago(gestor)

    res = reg.dispatch("conjuros.listar", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok, res.errores
    assert res.datos["huecos_actual"] == 4
    assert res.datos["huecos_max"] == 6
    assert res.datos["cd_conjuro"] == 13  # 8 + 2 + 3
    assert res.datos["bono_ataque_conjuro"] == 5  # 2 + 3
    ids = {c["id"] for c in res.datos["conjuros"]}
    assert {"descarga_de_fuego", "proyectil_magico", "inmovilizar_persona"} <= ids

    res_trucos = reg.dispatch(
        "conjuros.listar", ctx=None, campaña_id=CAMP, personaje_id=PJ, nivel=0
    )
    assert res_trucos.ok
    assert [c["id"] for c in res_trucos.datos["conjuros"]] == ["descarga_de_fuego"]


def test_conjuros_lanzar_truco_no_gasta_hueco_y_dana_enemigo(tmp_path: Path) -> None:
    reg, gestor, gestor_combate, eventos = _setup(tmp_path)
    _seed_mago(gestor)
    _seed_combate(
        gestor_combate,
        EnemigoCombate(id="gob_1", nombre="Goblin", hp_max=30, hp_actual=30, ca=5),
    )

    res = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="descarga_de_fuego",
        combate_id=COMB,
        objetivo_id="gob_1",
        semilla=42,
    )
    assert res.ok, res.errores
    assert res.datos["huecos_antes"] == 4
    assert res.datos["huecos_despues"] == 4
    assert res.datos["impacta"] is True
    assert res.datos["dano"] > 0

    combate_post = gestor_combate.cargar(CAMP, COMB)
    assert combate_post.enemigos[0].hp_actual < 30
    assert len(eventos.listar(CAMP)) == 1
    assert eventos.listar(CAMP)[0].tipo == "conjuro_lanzado"


def test_conjuros_lanzar_proyectil_magico_impacto_auto_y_derrota(tmp_path: Path) -> None:
    reg, gestor, gestor_combate, eventos = _setup(tmp_path)
    _seed_mago(gestor)
    _seed_combate(
        gestor_combate,
        EnemigoCombate(id="gob_1", nombre="Goblin", hp_max=5, hp_actual=5, ca=20),
    )

    res = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="srd:conjuro:proyectil_magico",
        combate_id=COMB,
        objetivo_id="gob_1",
        semilla=7,
    )
    assert res.ok, res.errores
    assert res.datos["impacta"] is True
    assert res.datos["huecos_despues"] == 3

    ficha_post = gestor.cargar_ficha(CAMP, PJ)
    assert ficha_post.huecos_conjuro_actual == 3
    combate_post = gestor_combate.cargar(CAMP, COMB)
    assert combate_post.enemigos[0].hp_actual == 0
    assert combate_post.enemigos[0].estado == "derrotado"
    assert len(eventos.listar(CAMP)) == 1


def test_conjuros_lanzar_salvacion_area_y_condicion(tmp_path: Path) -> None:
    reg, gestor, gestor_combate, _ = _setup(tmp_path)
    _seed_mago(gestor)
    _seed_combate(
        gestor_combate,
        EnemigoCombate(id="gob_1", nombre="Goblin 1", hp_max=30, hp_actual=30, ca=13),
        EnemigoCombate(id="gob_2", nombre="Goblin 2", hp_max=30, hp_actual=30, ca=13),
    )

    res_aoe = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="manos_ardientes",
        combate_id=COMB,
        semilla=10,
    )
    assert res_aoe.ok, res_aoe.errores
    assert len(res_aoe.datos["resultados_objetivos"]) == 2
    assert gestor.cargar_ficha(CAMP, PJ).huecos_conjuro_actual == 3

    # Inmovilizar persona con modificador negativo para forzar fallo de salvación
    res_hold = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="inmovilizar_persona",
        combate_id=COMB,
        objetivo_id="gob_1",
        objetivo_salvacion_mod=-20,
        semilla=1,
    )
    assert res_hold.ok, res_hold.errores
    assert res_hold.datos["resultados_objetivos"][0]["condicion_aplicada"] == "paralizado"
    combate_post = gestor_combate.cargar(CAMP, COMB)
    assert "paralizado" in combate_post.enemigos[0].tags


def test_conjuros_lanzar_curacion_buff_y_restablecimiento(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    _seed_mago(gestor)
    _seed_clerigo(gestor, condiciones=["envenenado"])

    res_armadura = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="armadura_de_mago",
    )
    assert res_armadura.ok, res_armadura.errores
    assert gestor.cargar_ficha(CAMP, PJ).ca == 15  # 13 + mod_DES(+2)

    res_cura = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=CLERIGO,
        conjuro_id="curar_heridas",
        semilla=5,
    )
    assert res_cura.ok, res_cura.errores
    assert gestor.cargar_ficha(CAMP, CLERIGO).hp_actual > 10
    assert gestor.cargar_ficha(CAMP, CLERIGO).huecos_conjuro_actual == 3

    res_rest = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=CLERIGO,
        conjuro_id="restablecimiento_menor",
    )
    assert res_rest.ok, res_rest.errores
    assert res_rest.datos["condicion_retirada"] == "envenenado"
    assert gestor.cargar_ficha(CAMP, CLERIGO).condiciones == []
    assert gestor.cargar_ficha(CAMP, CLERIGO).huecos_conjuro_actual == 1


def test_conjuros_lanzar_rechaza_sin_huecos_y_planificador_es_puro(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    _seed_mago(gestor, huecos_conjuro_actual=0)

    res = reg.dispatch(
        "conjuros.lanzar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        conjuro_id="proyectil_magico",
    )
    assert not res.ok
    assert "huecos" in res.errores[0].lower()

    # Planificador puro: no escribe en disco
    _seed_mago(gestor, huecos_conjuro_actual=3)
    inv = Invocacion(
        invocation_id="inv_1",
        ordinal=0,
        tool_name="conjuros.lanzar",
        args_canonicos={"campaña_id": CAMP, "personaje_id": PJ, "conjuro_id": "armadura_de_mago"},
    )
    plan = planificar_lanzar_conjuro(
        gestor,
        ContextoPlanificacion(
            campaña_id=CAMP, turno_tx_id="tx_1", timestamp="2026-12-03T00:00:00Z"
        ),
        inv,
    )
    assert plan.ok is True
    assert len(plan.dominios) == 1
    assert gestor.cargar_ficha(CAMP, PJ).huecos_conjuro_actual == 3


def test_descanso_ampliado_y_markdown_r4(tmp_path: Path) -> None:
    reg, gestor, _, _ = _setup(tmp_path)
    _seed_mago(gestor, hp_actual=6, hp_max=18, huecos_conjuro_actual=1, huecos_conjuro_max=6)

    # Descanso corto con recuperacion_arcana + usar_dado_golpe=True
    res_corto = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="corto",
        usar_dado_golpe=True,
        semilla=11,
    )
    assert res_corto.ok, res_corto.errores
    ficha_corto = gestor.cargar_ficha(CAMP, PJ)
    assert ficha_corto.hp_actual > 6
    assert ficha_corto.huecos_conjuro_actual == 2  # 1 + max(1, 3 // 2)

    # Descanso largo restaura HP y huecos al máximo
    res_largo = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res_largo.ok, res_largo.errores
    ficha_largo = gestor.cargar_ficha(CAMP, PJ)
    assert ficha_largo.hp_actual == 18
    assert ficha_largo.huecos_conjuro_actual == 6

    # Proyección Markdown incluye oro, huecos y rasgos cuando están presentes
    ficha_md = ficha_largo.model_copy(update={"oro": 45})
    md = render_ficha_markdown(ficha_md)
    assert "**Oro**: 45 po" in md
    assert "**Huecos de conjuro**: 6 / 6" in md
    assert "## Rasgos" in md
    assert "- recuperacion\\_arcana" in md
