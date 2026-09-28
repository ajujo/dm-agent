"""Tests de las tools hp_xp.* (F3.4). Usan tmp_path; no tocan storage real."""

import pytest

from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.ficha import crear_tools_ficha
from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
from dm_agent.herramientas.registro import RegistroHerramientas

CAMP = "campana_demo"
PJ = "pj_tyr"


def _ficha_dict(
    hp_actual=20,
    hp_max=20,
    xp=100,
    salvaciones_muerte_exitos=0,
    salvaciones_muerte_fallos=0,
    estabilizado=False,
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
        "xp": xp,
        "salvaciones_muerte_exitos": salvaciones_muerte_exitos,
        "salvaciones_muerte_fallos": salvaciones_muerte_fallos,
        "estabilizado": estabilizado,
    }


@pytest.fixture
def entorno(tmp_path):
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    reg = RegistroHerramientas()
    # Autoridad de campaña del runtime (W8b) para el binding de despacho.
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_ficha(gestor, eventos):
        reg.registrar(tool)
    for tool in crear_tools_hp_xp(gestor, eventos):
        reg.registrar(tool)
    # El gestor viaja en la tupla: el montaje de escenario tiene que escribir una ficha
    # sin abrir auditoria, y `ficha.guardar` ya no es montaje —es una accion medida que
    # ademas deja su hecho (ver `GestorEstado.guardar_ficha`).
    return reg, eventos, gestor


def _montar_ficha_sin_auditoria(gestor, campaña_id, **overrides) -> None:
    """Escribe una ficha sin abrir auditoria: montaje de escenario, no accion medida.

    `ficha.guardar` y `ficha.actualizar` hoy emiten su hecho (es lo que pide I-2), así
    que montar el escenario de un test con ellos escribe un `ficha_guardada` que no
    provino de la accion que el test esta midiendo. El montaje tiene su via desde antes
    de R0-03: `GestorEstado.guardar_ficha`, el escritor que no audita porque no ejecuta
    ninguna accion. La regla esta fija en
    `tests/test_auditoria_rutas_mutacion.py::test_el_unicato_permiso…`.
    """
    gestor.guardar_ficha(campaña_id, Ficha.model_validate(_ficha_dict(**overrides)))


def _crear_ficha(reg, **kw):
    res = reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict(**kw))
    assert res.ok


# --- daño ---------------------------------------------------------------------


def test_aplicar_daño_reduce_hp(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=18)
    res = reg.dispatch(
        "hp_xp.aplicar_daño",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=7,
        tipo_daño="cortante",
        motivo="ataque de goblin",
    )
    assert res.ok
    assert res.datos["hp_antes"] == 18
    assert res.datos["hp_despues"] == 11
    assert res.datos["hp_max"] == 20
    assert res.datos["estado_vital"] == "herido"


def test_aplicar_daño_no_baja_de_cero(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=5)
    res = reg.dispatch(
        "hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=999
    )
    assert res.ok
    assert res.datos["hp_despues"] == 0
    assert res.datos["estado_vital"] == "caido"


def test_aplicar_daño_resetea_salvaciones_muerte(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=5, salvaciones_muerte_exitos=2, salvaciones_muerte_fallos=1
    )
    res = reg.dispatch(
        "hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=10
    )
    assert res.ok
    assert res.datos["hp_despues"] == 0
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0


def test_aplicar_daño_rechaza_cantidad_no_positiva(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg)
    for mala in (0, -3):
        res = reg.dispatch(
            "hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=mala
        )
        assert res.ok is False
        assert res.errores


# --- curación -----------------------------------------------------------------


def test_aplicar_curacion_sube_hp(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=6)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=5,
        motivo="poción menor",
    )
    assert res.ok
    assert res.datos["hp_antes"] == 6
    assert res.datos["hp_despues"] == 11
    assert res.datos["curacion_solicitada"] == 5
    assert res.datos["curacion_aplicada"] == 5


def test_aplicar_curacion_no_supera_hp_max(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=18, hp_max=20)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=999
    )
    assert res.ok
    assert res.datos["hp_despues"] == 20
    assert res.datos["estado_vital_despues"] == "sano"
    assert res.datos["curacion_aplicada"] == 2


def test_aplicar_curacion_rechaza_cantidad_no_positiva(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=0
    )
    assert res.ok is False


# --- F5.8.1: curación desde 0 HP ------------------------------------------------


def test_curar_desde_cero_hp_limpiado_estabilizado(entorno):
    """F5.8.1: curar desde 0 HP limpia estabilizado."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
        fuente="poción de curación",
        motivo="Tyr recibe curación tras quedar estable a 0 HP",
    )
    assert res.ok
    assert res.datos["hp_antes"] == 0
    assert res.datos["hp_despues"] == 4
    assert res.datos["hp_max"] == 12
    assert res.datos["curacion_solicitada"] == 4
    assert res.datos["curacion_aplicada"] == 4
    assert res.datos["estabilizado"] is False
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0
    assert res.datos["estado_vital_antes"] == "estable"
    assert res.datos["estado_vital_despues"] == "herido"


def test_curar_desde_cero_hp_resetea_salvaciones(entorno):
    """F5.8.1: curar desde 0 HP resetea salvaciones de muerte a 0/0."""
    reg, _, _ = entorno
    _crear_ficha(
        reg,
        hp_actual=0,
        hp_max=12,
        salvaciones_muerte_exitos=2,
        salvaciones_muerte_fallos=1,
        estabilizado=False,
    )
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=3,
        fuente="magia curativa",
    )
    assert res.ok
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0


def test_curar_desde_cero_hp_cambia_estado_vital(entorno):
    """F5.8.1: curar desde 0 HP hace que estado_vital deje de ser estable/caído/moribundo."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
    )
    assert res.ok
    assert res.datos["estado_vital_despues"] not in ("estable", "caido", "moribundo")
    assert res.datos["estado_vital_despues"] in ("sano", "herido", "critico")


def test_curar_no_supera_hp_max_desde_cero(entorno):
    """F5.8.1: curar con cantidad superior a HP máximo no supera hp_max."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=999,
    )
    assert res.ok
    assert res.datos["hp_despues"] == 12
    assert res.datos["curacion_aplicada"] == 12


def test_curar_personaje_herido_suma_hasta_maximo(entorno):
    """F5.8.1: curar a personaje ya herido suma hasta máximo."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=6, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=10,
    )
    assert res.ok
    assert res.datos["hp_despues"] == 12
    assert res.datos["curacion_aplicada"] == 6


def test_curar_personaje_a_maximo_no_rompe(entorno):
    """F5.8.1: curar a personaje con HP máximo no rompe nada."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=12, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=5,
    )
    assert res.ok
    assert res.datos["hp_despues"] == 12
    assert res.datos["curacion_aplicada"] == 0
    assert len(res.avisos) > 0


def test_curacion_registra_evento(entorno):
    """F5.8.1: se registra evento auditable de curación."""
    reg, eventos, gestor = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
        fuente="poción de curación",
        motivo="Tyr recibe curación",
    )
    registrados = eventos.listar(CAMP)
    assert any(e.tipo == "curacion_aplicada" for e in registrados)
    evento = [e for e in registrados if e.tipo == "curacion_aplicada"][0]
    assert evento.tool == "hp_xp.aplicar_curacion"
    assert evento.datos["hp_antes"] == 0
    assert evento.datos["hp_despues"] == 4
    assert evento.datos["fuente"] == "poción de curación"


def test_curacion_incluye_fuente_y_motivo(entorno):
    """F5.8.1: la tool acepta fuente y motivo y los incluye en el resultado."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=6, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
        fuente="poción de curación",
        motivo="Tyr bebe una poción tras la pelea",
    )
    assert res.ok
    assert res.datos["fuente"] == "poción de curación"
    assert res.datos["motivo"] == "Tyr bebe una poción tras la pelea"


# --- xp -----------------------------------------------------------------------


def test_otorgar_xp_suma(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, xp=100)
    res = reg.dispatch(
        "hp_xp.otorgar_xp",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=50,
        motivo="encuentro social",
    )
    assert res.ok
    assert res.datos["xp_antes"] == 100
    assert res.datos["xp_despues"] == 150
    assert res.datos["subida_nivel_pendiente"] is None


def test_otorgar_xp_rechaza_cantidad_no_positiva(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg)
    res = reg.dispatch("hp_xp.otorgar_xp", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=-10)
    assert res.ok is False


# --- estado vital -------------------------------------------------------------


@pytest.mark.parametrize(
    "hp_actual,esperado",
    [(20, "sano"), (10, "herido"), (5, "critico"), (0, "caido")],
)
def test_consultar_estado_vital(entorno, hp_actual, esperado):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=hp_actual, hp_max=20)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == esperado
    assert res.datos["hp_actual"] == hp_actual
    assert res.datos["hp_max"] == 20


def test_porcentaje_hp(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=10, hp_max=20)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.datos["porcentaje_hp"] == 50.0


# --- eventos auditables -------------------------------------------------------


def test_cada_cambio_registra_evento(entorno):
    reg, eventos, gestor = entorno
    _montar_ficha_sin_auditoria(gestor, CAMP, hp_actual=18, xp=100)
    reg.dispatch("hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=7)
    reg.dispatch("hp_xp.aplicar_curacion", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=3)
    reg.dispatch("hp_xp.otorgar_xp", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=50)

    registrados = eventos.listar(CAMP)
    tipos = [e.tipo for e in registrados]
    assert tipos == ["daño_aplicado", "curacion_aplicada", "xp_otorgada"]
    # el evento de daño guarda hp_antes/hp_despues
    dano = registrados[0]
    assert dano.objetivo == PJ
    assert dano.tool == "hp_xp.aplicar_daño"
    assert dano.datos["hp_antes"] == 18
    assert dano.datos["hp_despues"] == 11


def test_consultar_estado_vital_no_registra_evento(entorno):
    reg, eventos, gestor = entorno
    _montar_ficha_sin_auditoria(gestor, CAMP)
    reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert eventos.listar(CAMP) == []


# --- errores e integración ----------------------------------------------------


def test_error_si_ficha_no_existe(entorno):
    reg, _, _ = entorno
    res = reg.dispatch(
        "hp_xp.aplicar_daño", ctx=None, campaña_id="nope", personaje_id=PJ, cantidad=5
    )
    assert res.ok is False
    assert res.errores


def test_dispatch_api_aplicar_dano(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=20)
    # El nombre API translitera la ñ a ASCII: hp_xp_aplicar_dano.
    res = reg.dispatch_api(
        "hp_xp_aplicar_dano", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=4
    )
    assert res.ok
    assert res.datos["hp_despues"] == 16


def test_schemas_disponibles_incluyen_hp_xp(entorno):
    reg, _, _ = entorno
    nombres = {e["function"]["name"] for e in reg.esquemas_disponibles(ctx=None)}
    for esperado in (
        "hp_xp_aplicar_dano",  # ñ -> n
        "hp_xp_aplicar_curacion",
        "hp_xp_otorgar_xp",
        "hp_xp_consultar_estado_vital",
        "hp_xp_tirar_salvacion_muerte",
        "hp_xp_estabilizar_personaje",
    ):
        assert esperado in nombres


# --- salvaciones de muerte ----------------------------------------------------


def _crear_ficha_con_campos(reg, **kw):
    """Crea una ficha con campos de salvación de muerte."""
    sm_exitos = kw.pop("salvaciones_muerte_exitos", 0)
    sm_fallos = kw.pop("salvaciones_muerte_fallos", 0)
    d = _ficha_dict(**kw)
    d["salvaciones_muerte_exitos"] = sm_exitos
    d["salvaciones_muerte_fallos"] = sm_fallos
    res = reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=d)
    assert res.ok


def test_tirar_salvacion_muerte_rechaza_hp_positivo(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=10)
    res = reg.dispatch("hp_xp.tirar_salvacion_muerte", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok is False
    assert "tiene HP > 0" in res.errores[0]


def test_tirar_salvacion_muerte_rechaza_resultado_final(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_exitos=3)
    res = reg.dispatch("hp_xp.tirar_salvacion_muerte", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok is False
    assert "resultado final" in res.errores[0]


def test_tirar_salvacion_muerte_exito_con_semilla(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0)
    # semilla=6 → 1d20 = 19 (éxito)
    res = reg.dispatch(
        "hp_xp.tirar_salvacion_muerte",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        semilla=6,
    )
    assert res.ok
    assert res.datos["dado"] == 19
    assert res.datos["salvaciones_muerte"]["exitos"] == 1
    assert res.datos["salvaciones_muerte"]["fallos"] == 0
    assert res.datos["hp_actual"] == 0
    assert res.datos["hp_max"] == 20
    assert res.datos["resultado"] == "en_progreso"


def test_tirar_salvacion_muerte_fallo_con_semilla(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0)
    # semilla=1 → 1d20 = 5 (fallo)
    res = reg.dispatch(
        "hp_xp.tirar_salvacion_muerte",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        semilla=1,
    )
    assert res.ok
    assert res.datos["dado"] == 5
    assert res.datos["salvaciones_muerte"]["fallos"] == 1


def test_tirar_salvacion_muerte_natural_20(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0)
    # semilla=5 → 1d20 = 20 (natural 20)
    res = reg.dispatch(
        "hp_xp.tirar_salvacion_muerte",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        semilla=5,
    )
    assert res.ok
    assert res.datos["dado"] == 20
    assert res.datos["salvaciones_muerte"]["exitos"] == 1


def test_tirar_salvacion_muerte_natural_1_doble_fallo(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0)
    # semilla=31 → 1d20 = 1 (natural 1)
    res = reg.dispatch(
        "hp_xp.tirar_salvacion_muerte",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        semilla=31,
    )
    assert res.ok
    assert res.datos["dado"] == 1
    assert res.datos["salvaciones_muerte"]["fallos"] == 2


def test_tirar_salvacion_muerte_acumula_exitos(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_exitos=2)
    # semilla=6 → 1d20 = 19 (éxito) → 3 exitos total = estabilizado
    res = reg.dispatch(
        "hp_xp.tirar_salvacion_muerte",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        semilla=6,
    )
    assert res.ok
    assert res.datos["salvaciones_muerte"]["exitos"] == 3
    assert res.datos["resultado"] == "estabilizado"
    assert res.datos["estado_vital"] == "estable"


def test_tirar_salvacion_muerte_registra_evento(entorno):
    reg, eventos, gestor = entorno
    _montar_ficha_sin_auditoria(gestor, CAMP, hp_actual=0)
    reg.dispatch(
        "hp_xp.tirar_salvacion_muerte",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        semilla=6,
    )
    registrados = eventos.listar(CAMP)
    assert len(registrados) == 1
    assert registrados[0].tipo == "salvacion_muerte_tirada"
    assert registrados[0].datos["dado"] == 19


# --- estabilizar personaje ----------------------------------------------------


def test_estabilizar_personaje_rechaza_hp_positivo(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=10)
    res = reg.dispatch("hp_xp.estabilizar_personaje", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok is False
    assert "tiene HP > 0" in res.errores[0]


def test_estabilizar_personaje_rechaza_moribundo(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_fallos=3)
    res = reg.dispatch("hp_xp.estabilizar_personaje", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok is False
    assert "moribundo" in res.errores[0]


def test_estabilizar_personaje_rechaza_ya_estable(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_exitos=3)
    res = reg.dispatch("hp_xp.estabilizar_personaje", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok is False
    assert "ya está estable" in res.errores[0]


def test_estabilizar_personaje_reinicia_contadores(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    res = reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina exitosa",
    )
    assert res.ok
    assert res.datos["estado_vital"] == "estable"
    assert res.datos["exitos"] == 0
    assert res.datos["fallos"] == 0
    assert res.datos["motivo"] == "medicina exitosa"


def test_estabilizar_personaje_registra_evento(entorno):
    reg, eventos, gestor = entorno
    _montar_ficha_sin_auditoria(
        gestor, CAMP, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina",
    )
    registrados = eventos.listar(CAMP)
    assert len(registrados) == 1
    assert registrados[0].tipo == "personaje_estabilizado"
    assert registrados[0].datos["motivo"] == "medicina"


# --- consultar estado vital con salvaciones de muerte -------------------------


def test_consultar_estado_vital_incluye_salvaciones_muerte(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "caido"
    assert res.datos["puede_actuar_normalmente"] is False
    assert res.datos["requiere_salvaciones_muerte"] is True
    assert res.datos["salvaciones_muerte"]["exitos"] == 1
    assert res.datos["salvaciones_muerte"]["fallos"] == 1


def test_consultar_estado_vital_estable_no_requiere_salvaciones(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_exitos=3)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "estable"
    assert res.datos["requiere_salvaciones_muerte"] is False


def test_consultar_estado_vital_moribundo_no_requiere_salvaciones(entorno):
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_fallos=3)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "moribundo"
    assert res.datos["requiere_salvaciones_muerte"] is False


def test_consultar_estado_vital_hp_positivo_sin_salvaciones(entorno):
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=10)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["puede_actuar_normalmente"] is True
    assert "requiere_salvaciones_muerte" not in res.datos
    assert "salvaciones_muerte" not in res.datos


# --- F5.7a.3: persistencia de estado estable ---------------------------------


def test_estabilizar_personaje_persiste_estado_estable(entorno):
    """F5.7a.3: Después de estabilizar, consultar devuelve 'estable'."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina",
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "estable"
    assert res.datos["estabilizado"] is True


def test_estabilizar_requiere_salvaciones_muerte_false(entorno):
    """F5.7a.3: Personaje estabilizado no requiere salvaciones de muerte."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina",
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["requiere_salvaciones_muerte"] is False


def test_hp_0_sin_estabilizar_sigue_caido(entorno):
    """F5.7a.3: HP 0 sin estabilizado sigue siendo 'caido'."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "caido"


def test_tres_fallos_sigue_moribundo(entorno):
    """F5.7a.3: 3 fallos sigue mostrando 'moribundo'."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(reg, hp_actual=0, salvaciones_muerte_fallos=3)
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "moribundo"


def test_dano_a_0_hp_elimina_estabilizacion(entorno):
    """F5.7a.3: Daño a 0 HP elimina la estabilización."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina",
    )
    # Verificar que está estable
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.datos["estado_vital"] == "estable"
    # Aplicar daño (aunque ya está en 0 HP, el daño lo desestabiliza)
    reg.dispatch(
        "hp_xp.aplicar_daño",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=1,
        motivo="golpe de goblin",
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "caido"


def test_curacion_hp_positivo_elimina_estabilizacion(entorno):
    """F5.7a.3: Curación a HP > 0 elimina la estabilización y reinicia salvaciones."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina",
    )
    # Verificar que está estable
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.datos["estado_vital"] == "estable"
    # Aplicar curación
    reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=5,
        motivo="poción menor",
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["hp_actual"] == 5
    assert res.datos["estado_vital"] == "critico"
    assert "salvaciones_muerte" not in res.datos  # HP > 0, no muestra salvaciones


def test_backward_compat_ficha_sin_estabilizado(entorno):
    """F5.7a.3: Fichas antiguas sin el campo 'estabilizado' funcionan correctamente."""
    reg, _, _ = entorno
    # Crear ficha sin el campo estabilizado (simulando ficha antigua)
    d = _ficha_dict(hp_actual=0)
    d["salvaciones_muerte_exitos"] = 0
    d["salvaciones_muerte_fallos"] = 0
    # No incluimos "estabilizado" para simular ficha antigua
    res = reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=d)
    assert res.ok
    # Consultar debe funcionar y devolver "caido"
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["estado_vital"] == "caido"


def test_tirar_salvacion_rechaza_estabilizado(entorno):
    """F5.7a.3: Personaje estabilizado no puede tirar salvaciones de muerte."""
    reg, _, _ = entorno
    _crear_ficha_con_campos(
        reg, hp_actual=0, salvaciones_muerte_exitos=1, salvaciones_muerte_fallos=1
    )
    reg.dispatch(
        "hp_xp.estabilizar_personaje",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="medicina",
    )
    res = reg.dispatch("hp_xp.tirar_salvacion_muerte", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok is False
    assert "ya está estabilizado" in res.errores[0]


# --- F5.8.1: selección contextual de curación ---------------------------------


def test_seleccion_expone_curacion_uso_pocion():
    """F5.8.1: selección contextual expone curación para 'uso una poción de curación'."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("uso una poción de curación")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_seleccion_expone_curacion_quiero_curar():
    """F5.8.1: selección contextual expone curación para 'quiero curar a Tyr'."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("quiero curar a Tyr")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_seleccion_expone_curacion_recuperar_hp():
    """F5.8.1: selección contextual expone curación para 'recuperar HP'."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("cómo recupero HP")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_seleccion_expone_curacion_quiero_levantarme():
    """F5.8.1: selección contextual expone curación para 'quiero levantarme'."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("quiero levantarme")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_seleccion_no_expone_curacion_para_ataque():
    """F5.8.1: selección contextual no expone curación para ataque típico."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("Tyr ataca a la rata con su espada")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" not in seleccion


def test_seleccion_no_expone_curacion_para_ficha():
    """F5.8.1: selección contextual no expone curación para consulta de ficha."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("muéstrame la ficha de Tyr")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" not in seleccion


# --- F5.8.1b: selección contextual curación declarativa vs inventario ---------


def test_f581b_seleccion_expone_curacion_uso_pocion_recupera_4_hp():
    """F5.8.1b: 'Uso una poción de curación sobre Tyr y recupera 4 HP' expone curación."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno(
        "Uso una poción de curación sobre Tyr y recupera 4 HP."
    )
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_f581b_seleccion_expone_curacion_curo_con_magia():
    """F5.8.1b: 'Curo a Tyr 4 HP con magia curativa' expone curación."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("Curo a Tyr 4 HP con magia curativa.")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_f581b_seleccion_no_expone_inventario_para_curacion_declarativa():
    """F5.8.1b: 'Uso una poción de curación...' NO expone inventario (curación declarativa)."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno(
        "Uso una poción de curación sobre Tyr y recupera 4 HP."
    )
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion
    # No debe exponer inventario para curación declarativa
    assert "inventario_listar" not in seleccion


def test_f581b_seleccion_expone_inventario_consulta_pocion():
    """F5.8.1b: '¿Tengo alguna poción en el inventario?' expone inventario."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("¿Tengo alguna poción en el inventario?")
    assert seleccion is not None
    assert "inventario_listar" in seleccion


def test_f581b_seleccion_expone_inventario_comprueba_inventario():
    """F5.8.1b: 'Comprueba mi inventario' expone inventario."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("Comprueba mi inventario.")
    assert seleccion is not None
    assert "inventario_listar" in seleccion


def test_f581b_seleccion_no_rompe_ataque_tipico():
    """F5.8.1b: 'Tyr ataca a la rata con su espada' sigue funcionando."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("Tyr ataca a la rata con su espada.")
    assert seleccion is not None
    assert "combate_atacar_enemigo" in seleccion


def test_f581b_seleccion_no_rompe_consecuencia_resolver_caida():
    """F5.8.1b: 'resuelve la derrota' sigue exponiendo consecuencia_resolver_caida."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("resuelve la derrota")
    assert seleccion is not None
    assert "consecuencia_resolver_caida" in seleccion


# --- F5.8.1b: regresión de mecánicas de curación -----------------------------


def test_f581b_curar_desde_cero_hp_sigue_funcionando(entorno):
    """F5.8.1b: hp_xp_aplicar_curacion sigue curando desde 0 HP a Tyr estable."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
        fuente="poción de curación",
        motivo="Tyr recibe curación tras quedar estable a 0 HP",
    )
    assert res.ok
    assert res.datos["hp_antes"] == 0
    assert res.datos["hp_despues"] == 4
    assert res.datos["curacion_aplicada"] == 4


def test_f581b_curar_desde_cero_hp_sigue_limpiando_estabilizado(entorno):
    """F5.8.1b: curar desde 0 HP sigue limpiando estabilizado."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
    )
    assert res.ok
    assert res.datos["estabilizado"] is False


def test_f581b_curar_desde_cero_hp_sigue_reseteando_salvaciones(entorno):
    """F5.8.1b: curar desde 0 HP sigue reseteando salvaciones de muerte a 0/0."""
    reg, _, _ = entorno
    _crear_ficha(
        reg,
        hp_actual=0,
        hp_max=12,
        salvaciones_muerte_exitos=2,
        salvaciones_muerte_fallos=1,
        estabilizado=False,
    )
    res = reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=3,
    )
    assert res.ok
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0


def test_f581b_estado_tras_curacion_muestra_hp_positivo(entorno):
    """F5.8.1b: /estado tras curación muestra HP positivo y no estado estable."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    reg.dispatch(
        "hp_xp.aplicar_curacion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        cantidad=4,
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["hp_actual"] == 4
    assert res.datos["estado_vital"] not in ("estable", "caido", "moribundo")
    assert res.datos["puede_actuar_normalmente"] is True


# --- F5.8.2: descanso básico mínimo -----------------------------------------


def test_f582_descanso_existe_y_registrado(tmp_path):
    """F5.8.2: la tool hp_xp.aplicar_descanso existe y está registrada."""
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    reg = RegistroHerramientas()
    # Autoridad de campaña del runtime (W8b) para el binding de despacho.
    reg.campaña_autoridad = CAMP
    for tool in crear_tools_hp_xp(gestor, eventos):
        reg.registrar(tool)
    assert "hp_xp.aplicar_descanso" in reg._herramientas


def test_f582_descanso_corto_no_cambia_hp(entorno):
    """F5.8.2: descanso corto con Tyr HP 4/12 no cambia HP."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="corto",
        motivo="Tyr descansa tras el combate",
    )
    assert res.ok
    assert res.datos["hp_antes"] == 4
    assert res.datos["hp_despues"] == 4
    assert res.datos["curacion_aplicada"] == 0


def test_f582_descanso_corto_devuelve_aviso_dados_golpe(entorno):
    """F5.8.2: descanso corto devuelve aviso de dados de golpe pendientes."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="corto",
    )
    assert res.ok
    assert len(res.avisos) >= 1
    assert "dados de golpe" in res.avisos[0].lower() or "dados" in res.avisos[0].lower()


def test_f582_descanso_largo_recupera_hp_maximo(entorno):
    """F5.8.2: descanso largo con Tyr HP 4/12 recupera a HP máximo."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res.ok
    assert res.datos["hp_antes"] == 4
    assert res.datos["hp_despues"] == 12
    assert res.datos["curacion_aplicada"] == 8


def test_f582_descanso_largo_limpiado_estabilizado(entorno):
    """F5.8.2: descanso largo limpia estabilizado."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res.ok
    assert res.datos["estabilizado"] is False


def test_f582_descanso_largo_resetea_salvaciones(entorno):
    """F5.8.2: descanso largo resetea salvaciones de muerte a 0/0."""
    reg, _, _ = entorno
    _crear_ficha(
        reg,
        hp_actual=4,
        hp_max=12,
        salvaciones_muerte_exitos=2,
        salvaciones_muerte_fallos=1,
    )
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res.ok
    assert res.datos["salvaciones_muerte"]["exitos"] == 0
    assert res.datos["salvaciones_muerte"]["fallos"] == 0


def test_f582_descanso_largo_sin_lugar_seguro_devuelve_aviso(entorno):
    """F5.8.2: descanso largo con lugar_seguro=false devuelve aviso de riesgo."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=False,
    )
    assert res.ok
    assert len(res.avisos) >= 1
    assert any(
        "seguro" in a.lower() or "riesgo" in a.lower() or "interrumpido" in a.lower()
        for a in res.avisos
    )


def test_f582_descanso_largo_con_lugar_seguro_sin_aviso_riesgo(entorno):
    """F5.8.2: descanso largo con lugar_seguro=true no devuelve aviso de riesgo."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res.ok
    assert not any(
        "seguro" in a.lower() or "riesgo" in a.lower() or "interrumpido" in a.lower()
        for a in res.avisos
    )


def test_f582_tipo_invalido_devuelve_error(entorno):
    """F5.8.2: tipo inválido devuelve error."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="medio",
    )
    assert not res.ok
    assert any("corto" in e or "largo" in e for e in res.errores)


def test_f582_descanso_largo_desde_cero_estable(entorno):
    """F5.8.2: descanso largo desde HP 0 estable recupera HP máximo y deja de estar estable."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=0, hp_max=12, estabilizado=True)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res.ok
    assert res.datos["hp_antes"] == 0
    assert res.datos["hp_despues"] == 12
    assert res.datos["estabilizado"] is False
    assert res.datos["estado_vital_despues"] == "sano"


def test_f582_descanso_registra_evento(entorno):
    """F5.8.2: evento auditable de descanso se registra."""
    reg, eventos, gestor = entorno
    _montar_ficha_sin_auditoria(gestor, CAMP, hp_actual=4, hp_max=12)
    res = reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    assert res.ok
    registrados = eventos.listar(CAMP)
    assert len(registrados) == 1
    assert registrados[0].tipo == "descanso_aplicado"
    assert registrados[0].datos["tipo"] == "largo"


def test_f582_estado_tras_descanso_largo_muestra_hp_maximo(entorno):
    """F5.8.2: /estado tras descanso largo muestra HP máximo."""
    reg, _, _ = entorno
    _crear_ficha(reg, hp_actual=4, hp_max=12)
    reg.dispatch(
        "hp_xp.aplicar_descanso",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        tipo="largo",
        lugar_seguro=True,
    )
    res = reg.dispatch("hp_xp.consultar_estado_vital", ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos["hp_actual"] == 12
    assert res.datos["estado_vital"] == "sano"


# --- F5.8.2: selección contextual -------------------------------------------


def test_f582_seleccion_expone_descanso_para_descanso_corto():
    """F5.8.2: 'hago un descanso corto' expone hp_xp_aplicar_descanso."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("hago un descanso corto")
    assert seleccion is not None
    assert "hp_xp_aplicar_descanso" in seleccion


def test_f582_seleccion_expone_descanso_para_descanso_largo():
    """F5.8.2: 'hago un descanso largo' expone hp_xp_aplicar_descanso."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("hago un descanso largo")
    assert seleccion is not None
    assert "hp_xp_aplicar_descanso" in seleccion


def test_f582_seleccion_expone_descanso_para_quiero_descansar():
    """F5.8.2: 'quiero descansar para recuperar fuerzas' expone hp_xp_aplicar_descanso."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("quiero descansar para recuperar fuerzas")
    assert seleccion is not None
    assert "hp_xp_aplicar_descanso" in seleccion


def test_f582_seleccion_no_rompe_curacion_declarativa():
    """F5.8.2: 'Uso una poción y recupera 4 HP' sigue exponiendo curación."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("Uso una poción y recupera 4 HP.")
    assert seleccion is not None
    assert "hp_xp_aplicar_curacion" in seleccion


def test_f582_seleccion_no_rompe_inventario():
    """F5.8.2: '¿Tengo una poción?' sigue exponiendo inventario."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("¿Tengo una poción?")
    assert seleccion is not None
    assert "inventario_listar" in seleccion


def test_f582_seleccion_no_rompe_ataque():
    """F5.8.2: ataque típico sigue funcionando."""
    from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

    seleccion = seleccionar_tools_para_turno("Tyr ataca a la rata con su espada.")
    assert seleccion is not None
    assert "combate_atacar_enemigo" in seleccion
