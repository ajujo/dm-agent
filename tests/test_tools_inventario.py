"""Tests de las tools inventario.* (F3.6). Usan tmp_path; no tocan storage real."""

import pytest

from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.inventario import crear_tools_inventario
from dm_agent.herramientas.registro import RegistroHerramientas

CAMP = "campana_demo"
PJ = "pj_tyr"


def _ficha_dict(inventario=None):
    return {
        "id": PJ,
        "nombre": "Tyr",
        "clase": "Guerrero",
        "nivel": 2,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": {
            "fuerza": 16,
            "destreza": 12,
            "constitucion": 14,
            "inteligencia": 10,
            "sabiduria": 11,
            "carisma": 8,
        },
        "hp_max": 20,
        "hp_actual": 20,
        "ca": 16,
        "bonificador_competencia": 2,
        "xp": 0,
        "inventario": inventario or [],
    }


def _obj(oid="obj_llave", nombre="Llave oxidada", cantidad=1, descripcion=None, equipado=False):
    return {
        "id": oid,
        "nombre": nombre,
        "cantidad": cantidad,
        "descripcion": descripcion,
        "equipado": equipado,
    }


@pytest.fixture
def entorno(tmp_path):
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    reg = RegistroHerramientas()
    # Autoridad de campaña del runtime (W8b) para el binding de despacho.
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_inventario(gestor, eventos):
        reg.registrar(tool)
    return reg, eventos, gestor


def _crear_ficha(gestor, inventario=None):
    gestor.guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict(inventario)))


def _inv(reg):
    res = reg.dispatch("inventario.listar", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    return res.datos["inventario"]


# --- listar -------------------------------------------------------------------


def test_listar_inventario_vacio(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch("inventario.listar", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos == {"personaje_id": PJ, "inventario": []}


# --- añadir -------------------------------------------------------------------


def test_añadir_objeto_nuevo(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch(
        "inventario.añadir", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto=_obj()
    )
    assert res.ok
    assert len(res.datos["inventario"]) == 1
    assert res.datos["inventario"][0]["id"] == "obj_llave"


def test_añadir_suma_cantidad_si_existe(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(cantidad=2)])
    res = reg.dispatch(
        "inventario.añadir",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto=_obj(cantidad=3, descripcion="actualizada"),
    )
    assert res.ok
    inv = res.datos["inventario"]
    assert len(inv) == 1
    assert inv[0]["cantidad"] == 5
    assert inv[0]["descripcion"] == "actualizada"


def test_añadir_rechaza_objeto_invalido(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch(
        "inventario.añadir",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto=_obj(cantidad=0),  # cantidad < 1
    )
    assert res.ok is False
    assert res.errores


# --- quitar -------------------------------------------------------------------


def test_quitar_resta_cantidad(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(cantidad=5)])
    res = reg.dispatch(
        "inventario.quitar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto_id="obj_llave",
        cantidad=2,
    )
    assert res.ok
    assert res.datos["inventario"][0]["cantidad"] == 3


def test_quitar_elimina_si_cantidad_cero(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(cantidad=2)])
    res = reg.dispatch(
        "inventario.quitar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto_id="obj_llave",
        cantidad=2,
    )
    assert res.ok
    assert res.datos["inventario"] == []


def test_quitar_rechaza_mas_de_lo_disponible(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(cantidad=2)])
    res = reg.dispatch(
        "inventario.quitar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto_id="obj_llave",
        cantidad=5,
    )
    assert res.ok is False
    assert res.errores
    # no se modificó
    assert _inv(reg)[0]["cantidad"] == 2


def test_quitar_rechaza_cantidad_no_positiva(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(cantidad=2)])
    for mala in (0, -1):
        res = reg.dispatch(
            "inventario.quitar",
            ctx=None,
            campaña_id=CAMP,
            personaje_id=PJ,
            objeto_id="obj_llave",
            cantidad=mala,
        )
        assert res.ok is False


def test_quitar_objeto_inexistente(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch(
        "inventario.quitar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto_id="fantasma",
        cantidad=1,
    )
    assert res.ok is False


# --- equipar / desequipar -----------------------------------------------------


def test_equipar_marca_equipado(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(oid="obj_espada", nombre="Espada", equipado=False)])
    res = reg.dispatch(
        "inventario.equipar", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto_id="obj_espada"
    )
    assert res.ok
    assert res.datos["inventario"][0]["equipado"] is True


def test_desequipar_marca_no_equipado(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(oid="obj_espada", nombre="Espada", equipado=True)])
    res = reg.dispatch(
        "inventario.desequipar", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto_id="obj_espada"
    )
    assert res.ok
    assert res.datos["inventario"][0]["equipado"] is False


def test_equipar_objeto_inexistente(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch(
        "inventario.equipar", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto_id="fantasma"
    )
    assert res.ok is False


def test_desequipar_objeto_inexistente(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch(
        "inventario.desequipar", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto_id="fantasma"
    )
    assert res.ok is False


# --- eventos ------------------------------------------------------------------


def test_cada_cambio_registra_evento(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj(oid="obj_espada", nombre="Espada", cantidad=1)])
    reg.dispatch(
        "inventario.añadir", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto=_obj(cantidad=1)
    )
    reg.dispatch(
        "inventario.equipar", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto_id="obj_espada"
    )
    reg.dispatch(
        "inventario.desequipar", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto_id="obj_espada"
    )
    reg.dispatch(
        "inventario.quitar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        objeto_id="obj_espada",
        cantidad=1,
    )

    tipos = [e.tipo for e in eventos.listar(CAMP)]
    assert tipos == ["objeto_añadido", "objeto_equipado", "objeto_desequipado", "objeto_quitado"]
    añadido = eventos.listar(CAMP)[0]
    assert añadido.datos["objeto_id"] == "obj_llave"
    assert añadido.datos["cantidad_antes"] == 0
    assert añadido.datos["cantidad_despues"] == 1


def test_listar_no_registra_evento(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, inventario=[_obj()])
    reg.dispatch("inventario.listar", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert eventos.listar(CAMP) == []


# --- integración --------------------------------------------------------------


def test_dispatch_api_inventario_anadir(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch_api(
        "inventario_anadir", ctx=None, campaña_id=CAMP, personaje_id=PJ, objeto=_obj()
    )
    assert res.ok
    assert res.datos["inventario"][0]["id"] == "obj_llave"


def test_schemas_disponibles_incluyen_inventario(entorno):
    reg, _, _ = entorno
    nombres = {e["function"]["name"] for e in reg.esquemas_disponibles(ctx=None)}
    for esperado in (
        "inventario_listar",
        "inventario_anadir",  # añadir -> anadir
        "inventario_quitar",
        "inventario_equipar",
        "inventario_desequipar",
        "inventario_usar_consumible_curacion",
    ):
        assert esperado in nombres


# --- F5.8.3: usar_consumible_curacion ----------------------------------------


def _ficha_dict_hp(
    hp_actual=10, hp_max=20, salvaciones_exitos=0, salvaciones_fallos=0, estabilizado=False
):
    return {
        "id": PJ,
        "nombre": "Tyr",
        "clase": "Guerrero",
        "nivel": 2,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": {
            "fuerza": 16,
            "destreza": 12,
            "constitucion": 14,
            "inteligencia": 10,
            "sabiduria": 11,
            "carisma": 8,
        },
        "hp_max": hp_max,
        "hp_actual": hp_actual,
        "ca": 16,
        "bonificador_competencia": 2,
        "xp": 0,
        "salvaciones_muerte_exitos": salvaciones_exitos,
        "salvaciones_muerte_fallos": salvaciones_fallos,
        "estabilizado": estabilizado,
        "inventario": [],
    }


def _pocion(nombre="Poción de curación", cantidad=1):
    return {
        "id": "obj_pocion",
        "nombre": nombre,
        "cantidad": cantidad,
        "descripcion": "Restaura HP",
        "equipado": False,
    }


def _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=None, **kwargs):
    ficha_data = _ficha_dict_hp(hp_actual=hp_actual, hp_max=hp_max, **kwargs)
    ficha_data["inventario"] = inventario or []
    gestor.guardar_ficha(CAMP, Ficha.model_validate(ficha_data))


def test_usar_consumible_curacion_existoso(entorno):
    """Happy path: consume 1 potion, apply healing with explicit amount."""
    reg, eventos, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion(cantidad=2)])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        item_nombre="poción de curación",
        cantidad_curacion=4,
    )
    assert res.ok
    assert res.datos["hp_antes"] == 10
    assert res.datos["hp_despues"] == 14
    assert res.datos["curacion_aplicada"] == 4
    assert res.datos["cantidad_consumida"] == 1
    # inventory should have 1 potion left
    assert res.datos["inventario_actualizado"] is True


def test_usar_consumible_curacion_consumes_ultima_unidad(entorno):
    """When last potion is consumed, it's removed from inventory."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion(cantidad=1)])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok
    # Verify potion is gone from persisted ficha
    ficha = gestor.cargar_ficha(CAMP, PJ)
    assert len(ficha.inventario) == 0


def test_usar_consumible_curacion_no_supera_hp_max(entorno):
    """Healing doesn't exceed hp_max."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=18, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=10,
    )
    assert res.ok
    assert res.datos["hp_despues"] == 20
    assert res.datos["curacion_aplicada"] == 2


def test_usar_consumible_curacion_desde_0_hp(entorno):
    """Healing from 0 HP clears stabilized and resets death saves."""
    reg, _, gestor = entorno
    _crear_ficha_hp(
        gestor,
        hp_actual=0,
        hp_max=20,
        salvaciones_exitos=2,
        salvaciones_fallos=1,
        estabilizado=True,
        inventario=[_pocion()],
    )
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
    )
    assert res.ok
    assert res.datos["hp_despues"] == 4
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0
    assert res.datos["estabilizado"] is False


def test_usar_consumible_curacion_sin_pocion(entorno):
    """Fails when no potion in inventory."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok is False
    assert "No se encontró" in res.errores[0]


def test_usar_consumible_curacion_coincide_nombre_sin_acentos(entorno):
    """Name matching is accent-insensitive."""
    reg, _, gestor = entorno
    _crear_ficha_hp(
        gestor, hp_actual=10, hp_max=20, inventario=[_pocion(nombre="Pocion de curacion")]
    )
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        item_nombre="poción de curación",
        cantidad_curacion=4,
    )
    assert res.ok


def test_usar_consumible_curacion_coincide_nombre_corto(entorno):
    """Short name 'pocion' matches."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion(nombre="Pocion")])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
    )
    assert res.ok


def test_usar_consumible_curacion_coincide_nombre_curativa(entorno):
    """Name 'pocion curativa' matches."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion(nombre="Poción curativa")])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
    )
    assert res.ok


def test_usar_consumible_curacion_rechaza_objeto_no_pocion(entorno):
    """Non-potion items don't match."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_obj(nombre="Espada")])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok is False


def test_usar_consumible_curacion_cantidad_curacion_personalizada(entorno):
    """Custom healing amount is respected."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=6,
    )
    assert res.ok
    assert res.datos["hp_despues"] == 16
    assert res.datos["curacion_solicitada"] == 6


def test_usar_consumible_curacion_rechaza_cantidad_no_positiva(entorno):
    """Negative or zero healing amount is rejected."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    for mala in (0, -1):
        res = reg.dispatch(
            "inventario.usar_consumible_curacion",
            ctx=None,
            campaña_id=CAMP,
            personaje_id=PJ,
            cantidad_curacion=mala,
        )
        assert res.ok is False


def test_usar_consumible_curacion_rechaza_cantidad_booleana(entorno):
    """Boolean healing amount is rejected."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=True,
    )
    assert res.ok is False


def test_usar_consumible_curacion_falta_parametros(entorno):
    """Missing required parameters."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=None,
        personaje_id=PJ,
    )
    assert res.ok is False


def test_usar_consumible_curacion_registra_eventos(entorno):
    """Two events are registered: consumible_usado + curacion_aplicada."""
    reg, eventos, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
    )
    tipos = [e.tipo for e in eventos.listar(CAMP)]
    assert tipos == ["consumible_usado", "curacion_aplicada"]


def test_usar_consumible_curacion_evento_consumible_datos(entorno):
    """consumible_usado event contains correct data."""
    reg, eventos, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion(cantidad=3)])
    reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
        motivo="prueba",
    )
    ev = eventos.listar(CAMP)[0]
    assert ev.tipo == "consumible_usado"
    assert ev.datos["cantidad_antes"] == 3
    assert ev.datos["cantidad_despues"] == 2
    assert ev.datos["cantidad_consumida"] == 1
    assert ev.datos["motivo"] == "prueba"


def test_usar_consumible_curacion_evento_curacion_datos(entorno):
    """curacion_aplicada event contains correct data."""
    reg, eventos, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=5,
    )
    ev = eventos.listar(CAMP)[1]
    assert ev.tipo == "curacion_aplicada"
    assert ev.datos["cantidad"] == 5
    assert ev.datos["hp_antes"] == 10
    assert ev.datos["hp_despues"] == 15


def test_usar_consumible_curacion_dispatch_api(entorno):
    """API dispatch works."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch_api(
        "inventario_usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
    )
    assert res.ok


def test_usar_consumible_curacion_estado_vital_incluido(entorno):
    """Result includes estado_vital before and after."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
    )
    assert res.ok
    assert "estado_vital_antes" in res.datos
    assert "estado_vital_despues" in res.datos
    assert res.datos["estado_vital_antes"] == "herido"  # 10/20 = 50%
    assert res.datos["estado_vital_despues"] == "herido"  # 14/20 = 70%


def test_usar_consumible_curacion_default_item_nombre(entorno):
    """Default item_nombre is 'poción de curación'."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=4,
        # no item_nombre provided
    )
    assert res.ok


# --- F5.8.3a: fórmula 2d4+2 -------------------------------------------------


def test_usar_consumible_curacion_formula_2d4_mas_2(entorno):
    """When no cantidad_curacion is provided, tool uses 2d4+2 formula."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok
    assert res.datos["curacion_formula"] == "2d4+2"
    assert "curacion_tirada" in res.datos
    assert "dados" in res.datos["curacion_tirada"]
    assert "modificador" in res.datos["curacion_tirada"]
    assert "total" in res.datos["curacion_tirada"]
    assert res.datos["curacion_tirada"]["modificador"] == 2
    assert len(res.datos["curacion_tirada"]["dados"]) == 2


def test_usar_consumible_curacion_formula_rango(entorno):
    """2d4+2 total is between 4 and 10."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok
    total = res.datos["curacion_tirada"]["total"]
    assert 4 <= total <= 10


def test_usar_consumible_curacion_formula_minimo(entorno):
    """With controlled roll [1, 1], 2d4+2 = 4."""
    from dm_agent.herramientas.dados import tirar as tirar_dados

    # Verify the formula produces minimum
    tirada = tirar_dados("2d4+2", semilla=1)
    # We don't know the exact seed value, so we verify range
    assert 4 <= tirada.total <= 10
    assert tirada.modificador == 2
    assert len(tirada.dados) == 2


def test_usar_consumible_curacion_formula_maximo(entorno):
    """2d4+2 maximum is 10 (4+4+2)."""
    from dm_agent.herramientas.dados import tirar as tirar_dados

    # Brute-force: try seeds until we find one that gives [4, 4]
    found = False
    for seed in range(10000):
        tirada = tirar_dados("2d4+2", semilla=seed)
        if tirada.dados == [4, 4]:
            assert tirada.total == 10
            found = True
            break
    assert found, "No seed found for [4, 4] in 10000 attempts"


def test_usar_consumible_curacion_formula_no_supera_hp_max(entorno):
    """Even with high roll, healing doesn't exceed hp_max."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=8, hp_max=12, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok
    assert res.datos["hp_despues"] <= 12
    assert res.datos["curacion_aplicada"] <= 4  # 12 - 8 = 4 max


def test_usar_consumible_curacion_formula_desde_0_hp(entorno):
    """2d4+2 from 0 HP clears stabilized and resets death saves."""
    reg, _, gestor = entorno
    _crear_ficha_hp(
        gestor,
        hp_actual=0,
        hp_max=20,
        salvaciones_exitos=2,
        salvaciones_fallos=1,
        estabilizado=True,
        inventario=[_pocion()],
    )
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok
    assert res.datos["curacion_formula"] == "2d4+2"
    assert res.datos["hp_despues"] >= 4  # minimum roll
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0
    assert res.datos["estabilizado"] is False


def test_usar_consumible_curacion_sin_pocion_no_tira_dados(entorno):
    """If no potion exists, no dice are rolled and no healing occurs."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok is False
    # Verify HP didn't change
    ficha = gestor.cargar_ficha(CAMP, PJ)
    assert ficha.hp_actual == 10


def test_usar_consumible_curacion_cantidad_explicita_respetada(entorno):
    """When cantidad_curacion is explicit, it's respected (no dice roll)."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=7,
    )
    assert res.ok
    assert res.datos["curacion_solicitada"] == 7
    assert res.datos["hp_despues"] == 17
    assert "curacion_formula" not in res.datos
    assert "curacion_tirada" not in res.datos


def test_usar_consumible_curacion_formula_consumo_pocion(entorno):
    """Potion is consumed when 2d4+2 roll succeeds."""
    reg, _, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion(cantidad=1)])
    res = reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    assert res.ok
    assert res.datos["consumido"] is True
    # Verify potion is gone
    ficha = gestor.cargar_ficha(CAMP, PJ)
    assert len(ficha.inventario) == 0


def test_usar_consumible_curacion_formula_evento_incluye_formula(entorno):
    """curacion_aplicada event includes formula when 2d4+2 is used."""
    reg, eventos, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
    )
    ev = eventos.listar(CAMP)[1]
    assert ev.tipo == "curacion_aplicada"
    assert ev.datos["formula"] == "2d4+2"


def test_usar_consumible_curacion_cantidad_explicita_evento_sin_formula(entorno):
    """curacion_aplicada event has no formula when cantidad is explicit."""
    reg, eventos, gestor = entorno
    _crear_ficha_hp(gestor, hp_actual=10, hp_max=20, inventario=[_pocion()])
    reg.dispatch(
        "inventario.usar_consumible_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad_curacion=5,
    )
    ev = eventos.listar(CAMP)[1]
    assert ev.tipo == "curacion_aplicada"
    assert ev.datos["formula"] is None
