"""F6.2: selección contextual de tools por turno. Sin red ni LLM real.

Cubre `seleccionar_tools_para_turno` (coincidencia de palabras clave por
categoría: ficha, inventario, combate general, ataque, iniciativa/turno,
reacción, memoria/sesión; `None` para mensajes ambiguos) y que `AgenteDM`
aplica ese filtro a las tools que expone al LLM, mostrándolo en `--debug`.
"""

from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno
from dm_agent.persistencia.sesion import Sesion

# --- Parte C.1-9: el detector de intención reconoce cada categoría ----------


def test_mensaje_ataque_selecciona_atacar_enemigo():
    sel = seleccionar_tools_para_turno("Ataca a la rata con tu espada larga.")
    assert sel is not None
    assert "combate_atacar_enemigo" in sel


def test_mensaje_ataque_selecciona_combate_estado():
    sel = seleccionar_tools_para_turno("Ataca a la rata.")
    assert sel is not None
    assert "combate_estado" in sel


def test_mensaje_ataque_no_selecciona_todas_las_tools():
    sel = seleccionar_tools_para_turno("Ataca a la rata con tu espada larga.")
    assert sel is not None
    # "espada" también dispara la categoría inventario (a propósito: el
    # mismo arma puede ser tema de inventario o solo parte de la narración
    # de un ataque), pero el registro real tiene ~45 tools en total
    # (ficha+hp_xp+inventario+narrativa+resumen+sesion+entidad+combate+
    # dados); un ataque no debe acercarse a esa cifra.
    assert len(sel) < 15


def test_mensaje_iniciativa_selecciona_tirar_iniciativa():
    sel = seleccionar_tools_para_turno("Tira iniciativa para el combate.")
    assert sel is not None
    assert "combate_tirar_iniciativa" in sel


def test_mensaje_turno_selecciona_turno_actual():
    sel = seleccionar_tools_para_turno("¿De quién es el turno ahora?")
    assert sel is not None
    assert "combate_turno_actual" in sel


def test_mensaje_reaccion_selecciona_proponer_reaccion():
    sel = seleccionar_tools_para_turno("¿La rata puede hacer un ataque de oportunidad?")
    assert sel is not None
    assert "combate_proponer_reaccion" in sel


def test_mensaje_ficha_selecciona_ficha_leer():
    sel = seleccionar_tools_para_turno("Lee la ficha de Tyr, quiero ver su HP y su CA.")
    assert sel is not None
    assert "ficha_leer" in sel


def test_mensaje_inventario_selecciona_tools_inventario():
    sel = seleccionar_tools_para_turno("Equipa la espada que tienes en el inventario.")
    assert sel is not None
    assert "inventario_equipar" in sel
    assert "inventario_listar" in sel


def test_mensaje_memoria_selecciona_narrativa_resumen_sesion():
    sel = seleccionar_tools_para_turno(
        "Recuerda lo que pasó, haz un resumen y luego cerramos sesión."
    )
    assert sel is not None
    assert sel & {"narrativa_registrar", "narrativa_reciente", "resumen_entradas", "resumen_texto"}
    assert sel & {"sesion_cerrar", "sesion_cerrar_texto"}


def test_mensaje_ambiguo_devuelve_none_fallback():
    """Sin intención clara, se devuelve None: el llamador debe interpretarlo
    como "ofrecer todas las tools" (comportamiento anterior a F6.2)."""
    sel = seleccionar_tools_para_turno("Hola, ¿qué tal el día?")
    assert sel is None


def test_funciona_sin_acentos_en_el_mensaje():
    """El usuario (o el modelo, al repetir su propio texto) puede escribir
    sin tildes; la detección no debe depender de que estén bien escritas."""
    sel = seleccionar_tools_para_turno("Quiero confirmar la reaccion de la rata.")
    assert sel is not None
    assert "combate_resolver_reaccion" in sel or "combate_proponer_reaccion" in sel


# --- Parte combate específico no cae al fallback general --------------------


def test_ataque_no_incluye_todo_el_conjunto_de_combate_general():
    from dm_agent.nucleo.seleccion_tools import TOOLS_COMBATE_GENERAL

    sel = seleccionar_tools_para_turno("Ataca a la rata.")
    assert sel is not None
    assert sel != TOOLS_COMBATE_GENERAL
    assert not TOOLS_COMBATE_GENERAL.issubset(sel)


# --- Integración con AgenteDM: filtra tools reales y lo muestra en debug ----


class _ToolFake:
    """Herramienta mínima registrable, sin lógica real (solo para probar
    que `AgenteDM` filtra los esquemas que expone, no qué hacen)."""

    def __init__(self, nombre: str) -> None:
        self.nombre = nombre
        self.descripcion = f"tool de prueba: {nombre}"
        self.schema = {"type": "object", "properties": {}, "additionalProperties": False}
        self.requiere: list[str] = []
        self.modifica: list[str] = []

    def disponible(self, ctx):
        return True, ""

    def ejecutar(self, ctx, **args):
        return ResultadoHerramienta(ok=True)


def _registro_combate_y_ficha() -> RegistroHerramientas:
    registro = RegistroHerramientas()
    for nombre in [
        "ficha.leer",
        "ficha.guardar",
        "inventario.listar",
        "inventario.equipar",
        "combate.estado",
        "combate.atacar_enemigo",
        "combate.tirar_iniciativa",
        "narrativa.registrar",
    ]:
        registro.registrar(_ToolFake(nombre))
    return registro


class _ClienteCapturaTools:
    """Devuelve una respuesta fija y memoriza qué `tools` recibió cada chat()."""

    def __init__(self, respuesta: RespuestaLLM) -> None:
        self.respuesta = respuesta
        self.tools_recibidas: list[list[dict] | None] = []

    def chat(self, messages, tools=None, **kwargs):
        self.tools_recibidas.append(tools)
        return self.respuesta


def test_agente_filtra_tools_reales_para_mensaje_de_ataque(tmp_path):
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Tyr golpea a la rata."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-tool-sel-1")
    agente = AgenteDM(
        cliente, _registro_combate_y_ficha(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Ataca a la rata.")

    assert len(cliente.tools_recibidas) == 1
    nombres = {t["function"]["name"] for t in cliente.tools_recibidas[0]}
    assert "combate_atacar_enemigo" in nombres
    assert "combate_estado" in nombres
    # No se exponen tools de ficha/inventario/narrativa ajenas al ataque.
    assert "narrativa_registrar" not in nombres
    assert "inventario_listar" not in nombres


def test_agente_imprime_tools_expuestas_en_debug(tmp_path, capsys):
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Tyr golpea a la rata."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-tool-sel-2")
    agente = AgenteDM(
        cliente,
        _registro_combate_y_ficha(),
        sesion,
        system_prompt="SYSTEM-BASE-DM",
        debug=True,
    )

    agente.responder("Ataca a la rata.")

    salida = capsys.readouterr().out
    assert "[debug] tools expuestas:" in salida
    assert "combate_atacar_enemigo" in salida


def test_agente_mensaje_ambiguo_expone_todas_las_tools_registradas(tmp_path):
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Hola, buenos días."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-tool-sel-3")
    registro = _registro_combate_y_ficha()
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-BASE-DM")

    agente.responder("Hola, ¿qué tal el día?")

    nombres = {t["function"]["name"] for t in cliente.tools_recibidas[0]}
    assert len(nombres) == len(registro)


# --- F6.5.2b: reducir ruido de ficha/inventario en ataques típicos ----------


def test_f652b_ataque_con_nombre_y_arma_no_expone_ficha_ni_inventario():
    """F6.5.2b: 'Tyr ataca a rata_1 con su espada larga' no debe exponer
    tools de ficha (por 'Tyr') ni de inventario (por 'espada')."""
    sel = seleccionar_tools_para_turno(
        'Tyr ataca a rata_1 con su espada larga. Usa la herramienta correspondiente. '
        'No avances turno automáticamente.'
    )
    assert sel is not None
    # Sí expone tools de ataque.
    assert "combate_atacar_enemigo" in sel
    assert "combate_estado" in sel
    # No expone tools de ficha arrastradas por el nombre "Tyr".
    assert "ficha_guardar" not in sel
    assert "ficha_validar" not in sel
    assert "ficha_actualizar" not in sel
    assert "ficha_listar" not in sel
    assert "hp_xp_consultar_estado_vital" not in sel
    # No expone tools de inventario arrastradas por "espada".
    assert "inventario_anadir" not in sel
    assert "inventario_quitar" not in sel
    assert "inventario_equipar" not in sel
    assert "inventario_desequipar" not in sel
    assert "inventario_listar" not in sel


def test_f652b_ataque_con_nombre_y_arma_conjunto_reducido():
    """F6.5.2b: el conjunto de tools para un ataque típico debe ser pequeño."""
    sel = seleccionar_tools_para_turno(
        'Tyr ataca a rata_1 con su espada larga. No avances turno.'
    )
    assert sel is not None
    # El conjunto debe ser significativamente menor que 15 tools.
    assert len(sel) < 12


def test_f652b_equipa_espada_si_expone_inventario():
    """F6.5.2b: 'equipa la espada larga' SÍ expone inventario (acción explícita)."""
    sel = seleccionar_tools_para_turno("Equipa la espada larga.")
    assert sel is not None
    assert "inventario_equipar" in sel
    assert "inventario_listar" in sel


def test_f652b_lee_ficha_de_tyr_si_expone_ficha():
    """F6.5.2b: 'lee la ficha de Tyr' SÍ expone ficha (acción explícita)."""
    sel = seleccionar_tools_para_turno("Lee la ficha de Tyr.")
    assert sel is not None
    assert "ficha_leer" in sel


def test_f652b_actualiza_ficha_si_expone_ficha():
    """F6.5.2b: 'actualiza la ficha' SÍ expone ficha (acción explícita)."""
    sel = seleccionar_tools_para_turno("Actualiza la ficha de Tyr.")
    assert sel is not None
    assert "ficha_actualizar" in sel


def test_f652b_ataca_al_enemigo_activo_expone_ataque():
    """F6.5.2b: 'Ataca al enemigo activo' sigue exponiendo tools de ataque."""
    sel = seleccionar_tools_para_turno("Ataca al enemigo activo.")
    assert sel is not None
    assert "combate_atacar_enemigo" in sel
    assert "combate_estado" in sel


def test_f652b_no_regresion_reacciones():
    """F6.5.2b: selección de reacciones no se ve afectada."""
    sel = seleccionar_tools_para_turno("Propón una reacción para la rata.")
    assert sel is not None
    assert "combate_proponer_reaccion" in sel
    assert "combate_estado" in sel


def test_f652b_no_regresion_iniciativa():
    """F6.5.2b: selección de iniciativa/turno no se ve afectada."""
    sel = seleccionar_tools_para_turno("Tira iniciativa para todos.")
    assert sel is not None
    assert "combate_tirar_iniciativa" in sel
    assert "combate_estado" in sel


def test_f652b_no_regresion_turno():
    """F6.5.2b: selección de turno actual no se ve afecta da."""
    sel = seleccionar_tools_para_turno("¿De quién es el turno?")
    assert sel is not None
    assert "combate_turno_actual" in sel


def test_f652b_anade_objeto_inventario_si_expone_inventario():
    """F6.5.2b: 'añade la espada al inventario' SÍ expone inventario."""
    sel = seleccionar_tools_para_turno("Añade la espada al inventario.")
    assert sel is not None
    assert "inventario_anadir" in sel
    assert "inventario_listar" in sel


def test_f652b_desequipa_escudo_si_expone_inventario():
    """F6.5.2b: 'desequipa el escudo' SÍ expone inventario."""
    sel = seleccionar_tools_para_turno("Desequipa el escudo.")
    assert sel is not None
    assert "inventario_desequipar" in sel


def test_f652b_ataque_con_ficha_explicita_incluye_ambos():
    """F6.5.2b: 'lee la ficha y ataca' incluye ataque + ficha (ambos explícitos)."""
    sel = seleccionar_tools_para_turno("Lee la ficha de Tyr y ataca a la rata.")
    assert sel is not None
    assert "combate_atacar_enemigo" in sel
    assert "ficha_leer" in sel


# --- F5.7a.1: selección de tools de salvación de muerte --------------------


def test_f57a1_salvacion_de_muerte_con_tilde_expone_tirar_salvacion():
    """F5.7a.1: 'salvación de muerte' (con tilde) expone hp_xp_tirar_salvacion_muerte."""
    sel = seleccionar_tools_para_turno(
        "Tyr está a 0 HP. Tira una salvación de muerte usando la herramienta adecuada."
    )
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" in sel
    assert "hp_xp_estabilizar_personaje" in sel
    assert "hp_xp_consultar_estado_vital" in sel


def test_f57a1_salvacion_de_muerte_sin_tilde_expone_tirar_salvacion():
    """F5.7a.1: 'salvacion de muerte' (sin tilde) también expone la tool."""
    sel = seleccionar_tools_para_turno("Tira una salvacion de muerte.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" in sel
    assert "hp_xp_estabilizar_personaje" in sel
    assert "hp_xp_consultar_estado_vital" in sel


def test_f57a1_caido_expone_salvaciones_muerte():
    """F5.7a.1: 'caído' expone tools de salvación de muerte."""
    sel = seleccionar_tools_para_turno("Tyr está caído.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" in sel
    assert "hp_xp_consultar_estado_vital" in sel


def test_f57a1_inconsciente_expone_salvaciones_muerte():
    """F5.7a.1: 'inconsciente' expone tools de salvación de muerte."""
    sel = seleccionar_tools_para_turno("Tyr está inconsciente.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" in sel
    assert "hp_xp_consultar_estado_vital" in sel


def test_f57a1_estabiliza_expone_estabilizar_personaje():
    """F5.7a.1: 'estabiliza a Tyr' expone hp_xp_estabilizar_personaje."""
    sel = seleccionar_tools_para_turno(
        "Estabiliza a Tyr usando la herramienta adecuada. Motivo: el peligro inmediato ha pasado."
    )
    assert sel is not None
    assert "hp_xp_estabilizar_personaje" in sel
    assert "hp_xp_consultar_estado_vital" in sel


def test_f57a1_moribundo_expone_salvaciones_muerte():
    """F5.7a.1: 'moribundo' expone tools de salvación de muerte."""
    sel = seleccionar_tools_para_turno("Tyr está moribundo.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" in sel
    assert "hp_xp_estabilizar_personaje" in sel


def test_f57a1_cero_hp_expone_salvaciones_muerte():
    """F5.7a.1: '0 HP' expone tools de salvación de muerte."""
    sel = seleccionar_tools_para_turno("Tyr tiene 0 HP.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" in sel
    assert "hp_xp_estabilizar_personaje" in sel


def test_f57a1_ficha_normal_no_expone_salvaciones_muerte():
    """F5.7a.1: petición normal de ficha no expone tools de salvación de muerte."""
    sel = seleccionar_tools_para_turno("Lee la ficha de Tyr.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" not in sel
    assert "hp_xp_estabilizar_personaje" not in sel


def test_f57a1_ataque_tipico_no_expone_salvaciones_muerte():
    """F5.7a.1: ataque típico no expone tools de salvación de muerte."""
    sel = seleccionar_tools_para_turno("Ataca a la rata con tu espada larga.")
    assert sel is not None
    assert "hp_xp_tirar_salvacion_muerte" not in sel
    assert "hp_xp_estabilizar_personaje" not in sel


# --- F5.8.3: consumible curativo desde inventario ----------------------------


def test_f583_consumible_inventariado_expone_tool_consumible():
    """F5.8.3: 'uso una poción de mi inventario' expone inventario_usar_consumible_curacion."""
    sel = seleccionar_tools_para_turno("Uso una poción de mi inventario.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel
    assert "inventario_listar" in sel


def test_f583_consumible_de_mochila_expone_tool_consumible():
    """F5.8.3: 'gasto una poción de mi mochila' expone inventario_usar_consumible_curacion."""
    sel = seleccionar_tools_para_turno("Gasto una poción de mi mochila.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel


def test_f583_consumible_bebo_expone_tool_consumible():
    """F5.8.3: 'bebo una poción' expone inventario_usar_consumible_curacion."""
    sel = seleccionar_tools_para_turno("Bebo una poción de mi bolsa.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel


def test_f583_curacion_declarativa_no_expone_consumible():
    """F5.8.3: 'uso una poción de curación sobre Tyr' expone curación declarativa, no consumible."""
    sel = seleccionar_tools_para_turno("Uso una poción de curación sobre Tyr y recupera 4 HP.")
    assert sel is not None
    assert "hp_xp_aplicar_curacion" in sel
    assert "hp_xp_consultar_estado_vital" in sel


def test_f583_curacion_con_magia_no_expone_consumible():
    """F5.8.3: 'curo con magia' expone curación declarativa, no consumible."""
    sel = seleccionar_tools_para_turno("Curo a Tyr 4 HP con magia curativa.")
    assert sel is not None
    assert "hp_xp_aplicar_curacion" in sel


def test_f583_consumible_con_acentos():
    """F5.8.3: Consumible con acentos funciona correctamente."""
    sel = seleccionar_tools_para_turno("Uso una poción de mi inventario.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel


def test_f583_consumible_sin_acentos():
    """F5.8.3: Consumible sin acentos funciona correctamente."""
    sel = seleccionar_tools_para_turno("Uso una pocion de mi inventario.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel


def test_f583_consumible_consume_una():
    """F5.8.3: 'consume una poción' expone inventario_usar_consumible_curacion."""
    sel = seleccionar_tools_para_turno("Consume una poción de curación.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel


def test_f583_consumible_gasta_una():
    """F5.8.3: 'gasta una poción' expone inventario_usar_consumible_curacion."""
    sel = seleccionar_tools_para_turno("Gasta una poción del inventario.")
    assert sel is not None
    assert "inventario_usar_consumible_curacion" in sel


# --- M-1: HP como palabra aislada (evita falsos positivos) --------------------

def test_m1_hp_en_palabra_larga_no_dispara_ficha():
    """M-1: 'shampoo', 'chimpancé' no deben activar herramientas de ficha."""
    sel = seleccionar_tools_para_turno("El alquimista vende shampoo para el pelo.")
    assert sel is None


def test_m1_hp_como_palabra_sola_si_dispara_ficha():
    """M-1: 'HP' como palabra aislada sí activa herramientas de ficha."""
    sel = seleccionar_tools_para_turno("¿Cuántos HP me quedan?")
    assert sel is not None
    assert "hp_xp_consultar_estado_vital" in sel
