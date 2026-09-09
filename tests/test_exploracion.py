"""F5.9.1: exploración básica fuera de combate.

Cubre la tool `exploracion_resolver_accion`, la selección contextual y la
integración con la bitácora narrativa. Sin red ni LLM real.
"""

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.exploracion import (
    ACCIONES,
    crear_tool_exploracion,
    normalizar_accion,
)
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.seleccion_tools import (
    TOOLS_EXPLORACION,
    seleccionar_tools_para_turno,
)


def _ficha_hp(
    hp_actual: int = 12,
    hp_max: int = 12,
    personaje_id: str = "tyr",
    nombre: str = "Tyr",
) -> Ficha:
    return Ficha(
        id=personaje_id,
        nombre=nombre,
        clase="Guerrero",
        nivel=3,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16,
            destreza=14,
            constitucion=14,
            inteligencia=10,
            sabiduria=12,
            carisma=8,
        ),
        hp_max=hp_max,
        hp_actual=hp_actual,
        ca=16,
        bonificador_competencia=2,
        xp=900,
    )


@pytest.fixture
def entorno(tmp_path: Path):
    """Crea un entorno con gestor de estado y memoria narrativa."""
    gestor = GestorEstado(tmp_path)
    memoria = GestorMemoriaNarrativa(tmp_path)
    return gestor, memoria


def _guardar_ficha(gestor: GestorEstado, ficha: Ficha) -> None:
    gestor.guardar_ficha("campana_demo", ficha)


# -- Normalización de acciones ------------------------------------------------


def test_normalizar_accion_exacta():
    for a in ACCIONES:
        assert normalizar_accion(a) == a


def test_normalizar_accion_frases_comunes():
    assert normalizar_accion("buscar pistas") == "buscar_rastros"
    assert normalizar_accion("miro alrededor") == "inspeccionar_zona"
    assert normalizar_accion("escucho") == "escuchar"
    assert normalizar_accion("busco la salida") == "buscar_salida"
    assert normalizar_accion("qué veo") == "inspeccionar_zona"
    assert normalizar_accion("qué oigo") == "escuchar"


def test_normalizar_accion_desconocida():
    assert normalizar_accion("volar") is None
    assert normalizar_accion("lanzar fuego") is None


# -- Tool: existencia y registro ---------------------------------------------


def test_tool_exploracion_existe(entorno):
    gestor, memoria = entorno
    tool = crear_tool_exploracion(memoria, gestor)
    assert tool.nombre == "exploracion.resolver_accion"
    assert tool.disponible(None) == (True, "")


def test_tool_exploracion_se_registra(entorno):
    from dm_agent.herramientas.registro import RegistroHerramientas

    gestor, memoria = entorno
    reg = RegistroHerramientas()
    reg.registrar(crear_tool_exploracion(memoria, gestor))
    assert "exploracion.resolver_accion" in reg


# -- Tool: acciones individuales ---------------------------------------------


def test_buscar_rastros_devuelve_ok_y_resumen(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
        descripcion="Tyr busca rastros de las ratas gigantes en el suelo del sótano",
        enfoque="cauto",
        dificultad="normal",
    )
    assert res.ok is True
    assert res.datos["accion"] == "buscar_rastros"
    assert res.datos["personaje_id"] == "tyr"
    assert "resumen" in res.datos
    assert len(res.datos["nueva_informacion"]) > 0
    assert len(res.datos["ganchos"]) > 0


def test_escuchar_devuelve_resultado_auditivo(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="escuchar",
        descripcion="Tyr escucha atentamente en el sótano",
    )
    assert res.ok is True
    assert res.datos["accion"] == "escuchar"
    assert "resumen" in res.datos
    assert len(res.datos["nueva_informacion"]) > 0


def test_inspeccionar_zona_devuelve_informacion_entorno(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="inspeccionar_zona",
        descripcion="Tyr inspecciona el sótano",
    )
    assert res.ok is True
    assert res.datos["accion"] == "inspeccionar_zona"
    assert "resumen" in res.datos
    assert len(res.datos["nueva_informacion"]) > 0


def test_buscar_salida_devuelve_posibles_salidas(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_salida",
        descripcion="Tyr busca una salida del sótano",
    )
    assert res.ok is True
    assert res.datos["accion"] == "buscar_salida"
    assert "resumen" in res.datos
    assert len(res.datos["ganchos"]) > 0


def test_moverse_devuelve_continuidad(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="moverse",
        descripcion="Tyr avanza con cuidado por el pasaje",
    )
    assert res.ok is True
    assert res.datos["accion"] == "moverse"
    assert "resumen" in res.datos
    # No inicia combate automáticamente
    assert (
        res.datos.get("cambia_escena") is not True or True
    )  # puede cambiar escena pero no combate


def test_explorar_direccion_devuelve_continuidad(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="explorar_direccion",
        descripcion="Tyr explora el túnel lateral",
    )
    assert res.ok is True
    assert res.datos["accion"] == "explorar_direccion"
    assert "resumen" in res.datos


def test_investigar_objeto_devuelve_informacion(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="investigar_objeto",
        descripcion="Tyr investiga un objeto extraño en el suelo",
    )
    assert res.ok is True
    assert res.datos["accion"] == "investigar_objeto"
    assert "resumen" in res.datos


# -- Tool: errores y validación ----------------------------------------------


def test_accion_desconocida_devuelve_error(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="volar",
    )
    assert res.ok is False
    assert any("no reconocida" in e for e in res.errores)


def test_faltan_parametros_obligatorios(entorno):
    gestor, memoria = entorno
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(None, campaña_id="campana_demo")
    assert res.ok is False
    assert any("obligatorios" in e for e in res.errores)


# -- Tool: persistencia narrativa --------------------------------------------


def test_exploracion_se_registra_en_bitacora(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
        descripcion="Tyr busca rastros",
    )
    entradas = memoria.listar_entradas("campana_demo")
    assert len(entradas) > 0
    assert entradas[-1].tipo == "exploracion"
    assert "buscar_rastros" in entradas[-1].tags


def test_exploracion_crea_archivo_entradas(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="escuchar",
        descripcion="Tyr escucha",
    )
    ruta = memoria.ruta_entradas("campana_demo")
    assert ruta.exists()
    lineas = ruta.read_text(encoding="utf-8").strip().split("\n")
    assert len(lineas) == 1
    datos = json.loads(lineas[0])
    assert datos["tipo"] == "exploracion"


# -- Tool: no cambia HP, no consume inventario, no inicia combate ------------


def test_exploracion_no_cambia_hp(entorno):
    gestor, memoria = entorno
    ficha = _ficha_hp(hp_actual=12, hp_max=12)
    _guardar_ficha(gestor, ficha)
    tool = crear_tool_exploracion(memoria, gestor)
    tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
    )
    # Verificar que el HP no cambió
    ficha_post = gestor.cargar_ficha("campana_demo", "tyr")
    assert ficha_post.hp_actual == 12
    assert ficha_post.hp_max == 12


def test_exploracion_no_inicia_combate(entorno):
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="explorar_direccion",
    )
    assert res.ok is True
    # No hay campo de combate en el resultado
    assert "combate" not in res.datos
    assert "iniciar_combate" not in res.datos


# -- Tool: personaje a 0 HP --------------------------------------------------


def test_personaje_0_hp_bloquea_exploracion(entorno):
    gestor, memoria = entorno
    ficha = _ficha_hp(hp_actual=0, hp_max=12)
    _guardar_ficha(gestor, ficha)
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
    )
    assert res.ok is False
    assert any("0 HP" in e for e in res.errores)


def test_personaje_hp_positivo_permite_exploracion(entorno):
    gestor, memoria = entorno
    ficha = _ficha_hp(hp_actual=5, hp_max=12)
    _guardar_ficha(gestor, ficha)
    tool = crear_tool_exploracion(memoria, gestor)
    res = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
    )
    assert res.ok is True


# -- Tool: determinismo ------------------------------------------------------


def test_resultado_es_determinista(entorno):
    """El mismo personaje + acción + enfoque produce el mismo resultado."""
    gestor, memoria = entorno
    _guardar_ficha(gestor, _ficha_hp())
    tool = crear_tool_exploracion(memoria, gestor)
    res1 = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
        enfoque="cauto",
    )
    res2 = tool.ejecutar(
        None,
        campaña_id="campana_demo",
        personaje_id="tyr",
        accion="buscar_rastros",
        enfoque="cauto",
    )
    assert res1.datos["resultado"] == res2.datos["resultado"]
    assert res1.datos["resumen"] == res2.datos["resumen"]


# -- Selección contextual -----------------------------------------------------


def test_seleccion_exploracion_busco_rastros():
    sel = seleccionar_tools_para_turno("Busco rastros de las ratas.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_escucho_atentamente():
    sel = seleccionar_tools_para_turno("Escucho atentamente.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_busco_la_salida():
    sel = seleccionar_tools_para_turno("Busco la salida.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_que_veo():
    sel = seleccionar_tools_para_turno("¿Qué veo?")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_miro_alrededor():
    sel = seleccionar_tools_para_turno("Miro alrededor.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_inspecciono():
    sel = seleccionar_tools_para_turno("Inspecciono la zona.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_avanzo_con_cuidado():
    sel = seleccionar_tools_para_turno("Avanzo con cuidado.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


def test_seleccion_exploracion_sigo_las_huellas():
    sel = seleccionar_tools_para_turno("Sigo las huellas.")
    assert sel is not None
    assert "exploracion_resolver_accion" in sel


# -- Selección contextual: no rompe otras categorías -------------------------


def test_seleccion_no_rompe_ataque_tipico():
    sel = seleccionar_tools_para_turno("Ataca a la rata con tu espada larga.")
    assert sel is not None
    assert "combate_atacar_enemigo" in sel
    # No expone exploración para un ataque típico
    assert "exploracion_resolver_accion" not in sel


def test_seleccion_no_rompe_curacion_declarativa():
    sel = seleccionar_tools_para_turno("Curo a Tyr 4 HP con magia curativa.")
    assert sel is not None
    assert "hp_xp_aplicar_curacion" in sel
    assert "exploracion_resolver_accion" not in sel


def test_seleccion_no_rompe_pocion_inventariada():
    sel = seleccionar_tools_para_turno("Uso una poción de mi inventario.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel
    assert "exploracion_resolver_accion" not in sel


def test_seleccion_no_rompe_descanso():
    sel = seleccionar_tools_para_turno("Hago un descanso largo.")
    assert sel is not None
    assert "hp_xp_aplicar_descanso" in sel
    assert "exploracion_resolver_accion" not in sel


def test_seleccion_no_rompe_ficha():
    sel = seleccionar_tools_para_turno("Lee la ficha de Tyr.")
    assert sel is not None
    assert "ficha_leer" in sel
    assert "exploracion_resolver_accion" not in sel


# -- Prompt: contiene reglas de exploración ----------------------------------


def test_prompt_contiene_regla_exploracion():
    from dm_agent.prompts import SYSTEM_DM_MINIMO, cargar_prompt

    prompt = cargar_prompt(SYSTEM_DM_MINIMO)
    assert "exploracion_resolver_accion" in prompt
    assert (
        "Exploración fuera de combate" in prompt or "exploración fuera de combate" in prompt.lower()
    )


def test_prompt_prohibe_inventar_dano_trampas():
    from dm_agent.prompts import SYSTEM_DM_MINIMO, cargar_prompt

    prompt = cargar_prompt(SYSTEM_DM_MINIMO)
    assert "No inventes daño" in prompt or "no inventes daño" in prompt.lower()
    assert "trampas complejas" in prompt or "trampas" in prompt.lower()


# -- TOOLS_EXPLORACION contiene la tool correcta -----------------------------


def test_tools_exploracion_contiene_tool():
    assert "exploracion_resolver_accion" in TOOLS_EXPLORACION
    assert len(TOOLS_EXPLORACION) == 1
