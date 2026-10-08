"""F6.2: selección contextual de tools por turno. Sin red ni LLM real.

Cubre `seleccionar_tools_para_turno` (coincidencia de palabras clave por
categoría: ficha, inventario, combate general, ataque, iniciativa/turno,
reacción, memoria/sesión; `None` para mensajes ambiguos) y que `AgenteDM`
aplica ese filtro a las tools que expone al LLM, mostrándolo en `--debug`.
"""

import pytest

from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.seleccion_tools import (
    TOOLS_CONDICIONES,
    TOOLS_PERSONAJE,
    seleccionar_tools_para_turno,
)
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
    como "ofrecer todas las tools" (comportamiento anterior a F6.2).
    Excepción G1: en AgenteDM ese fallback expone todas las tools registradas
    salvo TOOLS_CONDICIONES, que requieren selección explícita del router."""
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
    agente = AgenteDM(cliente, _registro_combate_y_ficha(), sesion, system_prompt="SYSTEM-BASE-DM")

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


def test_agente_mensaje_ambiguo_expone_todas_las_tools_no_condicion_registradas(tmp_path):
    """G1: mensaje no reconocido (router → None) expone todas las tools
    registradas **salvo** TOOLS_CONDICIONES. El fixture de este test no tiene
    tools de condiciones, así que aquí equivale a exponerlas todas; el caso
    con tools de condiciones está cubierto por `test_g1_agente_mensaje_no_
    reconocido_no_expone_condiciones`."""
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
        "Tyr ataca a rata_1 con su espada larga. Usa la herramienta correspondiente. "
        "No avances turno automáticamente."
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
    sel = seleccionar_tools_para_turno("Tyr ataca a rata_1 con su espada larga. No avances turno.")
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


# --- F3-04: selección contextual conservadora de condiciones -----------------

_NOMBRES_API_CONDICIONES = {
    "condiciones_aplicar_condicion",
    "condiciones_retirar_condicion",
    "condiciones_listar_condiciones",
}


def test_f304_tools_condiciones_contiene_los_tres_nombres_api():
    assert TOOLS_CONDICIONES == _NOMBRES_API_CONDICIONES


# --- Intenciones mecánicas positivas -----------------------------------------


def test_f304_aplicar_condicion_expone_exactamente_tools_condiciones():
    sel = seleccionar_tools_para_turno("Aplica la condición de aturdido.")
    assert sel == TOOLS_CONDICIONES


def test_f304_imponer_condicion_con_tilde_expone_tools_condiciones():
    """F3-04: 'Impón' (con tilde) también debe detectarse."""
    sel = seleccionar_tools_para_turno("Impón la condición de envenenado.")
    assert sel == TOOLS_CONDICIONES


def test_f304_retirar_condicion_expone_tools_condiciones():
    sel = seleccionar_tools_para_turno("Retira la condición de aturdido.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


def test_f304_terminar_condicion_expone_tools_condiciones():
    sel = seleccionar_tools_para_turno("Termina la condición de fatiga.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


def test_f304_eliminar_condicion_expone_tools_condiciones():
    sel = seleccionar_tools_para_turno("Elimina la condición de ceguera.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


def test_f304_listar_condiciones_expone_exactamente_tools_condiciones():
    sel = seleccionar_tools_para_turno("Lista las condiciones actuales.")
    assert sel == TOOLS_CONDICIONES


def test_f304_consultar_condiciones_de_personaje_expone_tools_condiciones():
    """F3-04: '¿Qué condiciones tiene el personaje?' expone conditions además de ficha."""
    sel = seleccionar_tools_para_turno("¿Qué condiciones tiene el personaje?")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


# --- Contextos negativos acordados --------------------------------------------


def test_f304_condiciones_de_acceso_conserva_escena_sin_condiciones():
    """F3-04: 'transiciona si cumple las condiciones de acceso' conserva las
    tools de escena y excluye siempre TOOLS_CONDICIONES."""
    sel = seleccionar_tools_para_turno("Transiciona si cumple las condiciones de acceso.")
    assert sel is not None
    assert "escena_transicionar" in sel
    assert TOOLS_CONDICIONES.isdisjoint(sel)


def test_f304_en_que_condiciones_esta_la_puerta_devuelve_vacio():
    """F3-04: '¿en qué condiciones está la puerta?' no deja otra intención:
    debe devolver frozenset() (no None) para evitar exposición total."""
    sel = seleccionar_tools_para_turno("¿En qué condiciones está la puerta?")
    assert sel == frozenset()


def test_f304_condiciones_del_lugar_devuelve_vacio():
    sel = seleccionar_tools_para_turno("El sótano tiene condiciones del lugar hostiles.")
    assert sel == frozenset()


def test_f304_condiciones_del_acuerdo_devuelve_vacio():
    sel = seleccionar_tools_para_turno("Los mercaderes aceptan las condiciones del acuerdo.")
    assert sel == frozenset()


def test_f304_negativo_con_otra_intencion_conserva_toolset_independiente():
    """F3-04: el veto de condiciones no borra toolsets seleccionados por una
    intención independiente (aquí, transición + ataque)."""
    sel = seleccionar_tools_para_turno(
        "Transiciona si cumple las condiciones de acceso y luego ataca a la rata."
    )
    assert sel is not None
    assert "escena_transicionar" in sel
    assert "combate_atacar_enemigo" in sel
    assert TOOLS_CONDICIONES.isdisjoint(sel)


def test_f304_transicion_generica_no_expone_escena():
    """F1 F3-04: 'transición'/'transicionar' sueltos no activan la tool de
    escena; solo el verbo exacto 'transiciona' (frase acordada) lo hace."""
    sel = seleccionar_tools_para_turno(
        "Lee la ficha de Tyr y describe la transición de luz en el pasillo."
    )
    assert sel is not None
    assert "ficha_leer" in sel
    assert "escena_transicionar" not in sel

    sel2 = seleccionar_tools_para_turno(
        "Quiero transicionar más adelante; por ahora lee la ficha de Tyr."
    )
    assert sel2 is not None
    assert "ficha_leer" in sel2
    assert "escena_transicionar" not in sel2


# --- Exposición efectiva en AgenteDM ------------------------------------------


def _registro_condiciones_y_escena() -> RegistroHerramientas:
    registro = RegistroHerramientas()
    for nombre in [
        "condiciones.aplicar_condicion",
        "condiciones.retirar_condicion",
        "condiciones.listar_condiciones",
        "escena.transicionar",
        "ficha.leer",
    ]:
        registro.registrar(_ToolFake(nombre))
    return registro


def _nombres_recibidos(cliente: _ClienteCapturaTools) -> set[str]:
    recibidas = cliente.tools_recibidas[0]
    if recibidas is None:
        return set()
    return {t["function"]["name"] for t in recibidas}


def test_f304_agente_expone_tools_condiciones_para_aplicar(tmp_path):
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Tyr queda aturdido."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-f304-1")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Aplica la condición de aturdido.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)
    assert "ficha_leer" not in nombres


def test_f304_agente_puerta_no_expone_tools_condiciones(tmp_path):
    cliente = _ClienteCapturaTools(RespuestaLLM(content="La puerta está cerrada."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-f304-2")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("¿En qué condiciones está la puerta?")

    assert _NOMBRES_API_CONDICIONES.isdisjoint(_nombres_recibidos(cliente))


# --- G1: exposición conservadora de condiciones_* ----------------------------


def _registro_condiciones_y_otros() -> RegistroHerramientas:
    """Registro con tools de condiciones Y otras tools, para verificar que el
    fallback genérico excluye solo las de condiciones (G1)."""
    registro = RegistroHerramientas()
    for nombre in [
        "condiciones.aplicar_condicion",
        "condiciones.retirar_condicion",
        "condiciones.listar_condiciones",
        "ficha.leer",
        "combate.estado",
    ]:
        registro.registrar(_ToolFake(nombre))
    return registro


def test_g1_selector_meteorologia_no_expone_tools_condiciones():
    """G1: 'Lista las condiciones meteorológicas' es un falso positivo del
    patrón positivo (lista + condiciones): el selector debe vetarlo y no
    exponer TOOLS_CONDICIONES."""
    sel = seleccionar_tools_para_turno("Lista las condiciones meteorológicas.")
    assert sel is not None  # frozenset(), no None: no convertirlo en fallback total
    assert TOOLS_CONDICIONES.isdisjoint(sel)


def test_g1_selector_meteorologia_singular_no_expone_tools_condiciones():
    """G1 (F1): la forma singular 'Lista la condición meteorológica' también es
    un falso positivo del patrón positivo: el veto debe cubrirla y no exponer
    TOOLS_CONDICIONES."""
    sel = seleccionar_tools_para_turno("Lista la condición meteorológica.")
    assert sel is not None  # frozenset(), no None: no convertirlo en fallback total
    assert TOOLS_CONDICIONES.isdisjoint(sel)


def test_g1_agente_meteorologia_no_expone_condiciones(tmp_path):
    """G1: vía AgenteDM real, 'Lista las condiciones meteorológicas' no expone
    ninguna tool condiciones_*."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Lluvia ligera y viento suave."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g1-1")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Lista las condiciones meteorológicas.")

    assert _NOMBRES_API_CONDICIONES.isdisjoint(_nombres_recibidos(cliente))


def test_g1_agente_meteorologia_singular_no_expone_condiciones(tmp_path):
    """G1 (F1): vía AgenteDM real, la forma singular 'Lista la condición
    meteorológica' no expone ninguna tool condiciones_*."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Nublado con chubascos."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g1-3")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Lista la condición meteorológica.")

    assert _NOMBRES_API_CONDICIONES.isdisjoint(_nombres_recibidos(cliente))


def test_g1_agente_mensaje_no_reconocido_no_expone_condiciones(tmp_path):
    """G1: mensaje totalmente no reconocido (router → None) no expone ninguna
    tool condiciones_* vía el fallback genérico de AgenteDM, pero conserva la
    exposición de las demás tools registradas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="..."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g1-2")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Zorp blorf quix.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.isdisjoint(nombres)
    # Fallback conservado para el resto de tools registradas.
    assert "ficha_leer" in nombres
    assert "combate_estado" in nombres


# --- G1 (round 2): peticiones por nombre API exacto -------------------------


def test_g1_selector_nombre_api_exacto_aplicar_expone_tools_condiciones():
    """G1: 'condiciones_aplicar_condicion' escrito literalmente es intención
    explícita de condiciones, aunque los guiones bajos rompan el patrón
    verbo+condición (el '_' es carácter de palabra y bloquea los '\\b')."""
    sel = seleccionar_tools_para_turno("Usa condiciones_aplicar_condicion para aturdido.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


def test_g1_selector_nombre_api_exacto_retirar_expone_tools_condiciones():
    """G1: 'condiciones_retirar_condicion' literal expone las tools de condiciones."""
    sel = seleccionar_tools_para_turno("Usa condiciones_retirar_condicion para aturdido.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


def test_g1_selector_nombre_api_exacto_listar_expone_tools_condiciones():
    """G1: 'condiciones_listar_condiciones' literal expone las tools de condiciones."""
    sel = seleccionar_tools_para_turno("Usa condiciones_listar_condiciones.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


@pytest.mark.parametrize(
    "nombre_api",
    [
        "condiciones_aplicar_condicion",
        "condiciones_retirar_condicion",
        "condiciones_listar_condiciones",
    ],
)
def test_g1_agente_nombre_api_exacto_expone_tools_condiciones(tmp_path, nombre_api):
    """G1: vía AgenteDM real, una petición que cita el nombre API exacto
    (aplicar/retirar/listar) expone las tools de condiciones registradas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Hecho."))
    sesion = Sesion.crear(tmp_path / "sesiones", id=f"sesion-g1-api-{nombre_api}")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder(f"Usa {nombre_api}.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)


def test_g3_agente_nombre_api_exacto_con_contexto_meteorologico_expone_condiciones(tmp_path):
    """G3 (round 2): un nombre API canónico exacto es intención explícita, en
    línea con las condiciones homebrew arbitrarias: aunque la frase incluya
    contexto meteorológico ('condiciones meteorológicas'), expone las tools de
    condiciones. El veto meteorológico es contextual y solo cubre falsos
    positivos de consulta, no peticiones explícitas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Hecho."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g3-api-meteo")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Usa condiciones_listar_condiciones para las condiciones meteorológicas.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)


# --- G3 (final): prioridad nombre API exacto vs. veto meteorológico --------


def test_g3_final_selector_nombre_api_prevalece_sobre_veto_meteorologico():
    """G3 (final): un nombre API canónico exacto es intención explícita y
    prevalece sobre el veto de consulta meteorológica, incluso cuando el
    mismo texto contiene verbo de consulta + 'condiciones meteorológicas'."""
    sel = seleccionar_tools_para_turno(
        "Consulta condiciones_listar_condiciones para las condiciones meteorológicas."
    )
    assert sel == TOOLS_CONDICIONES


def test_g3_final_selector_consulta_meteorologica_sin_nombre_api_sigue_vetada():
    """G3 (final): la misma frase SIN nombre API exacto sigue siendo el falso
    positivo de consulta vetado: frozenset() (no None) y sin TOOLS_CONDICIONES."""
    sel = seleccionar_tools_para_turno("Consulta las condiciones meteorológicas.")
    assert sel is not None  # frozenset(), no None: no convertirlo en fallback total
    assert TOOLS_CONDICIONES.isdisjoint(sel)


def test_g3_final_agente_nombre_api_prevalece_sobre_veto_meteorologico(tmp_path):
    """G3 (final): vía AgenteDM real, nombre API exacto + contexto meteorológico
    expone las tools de condiciones registradas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Hecho."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g3-final-api-meteo")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Consulta condiciones_listar_condiciones para las condiciones meteorológicas.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)


def test_g3_final_agente_consulta_meteorologica_sin_nombre_api_no_expone_condiciones(tmp_path):
    """G3 (final): vía AgenteDM real, la consulta meteorológica sin nombre API
    exacto no expone ninguna tool condiciones_* (mitad negativa del par)."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Lluvia ligera y viento suave."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g3-final-meteo-solo")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Consulta las condiciones meteorológicas.")

    assert _NOMBRES_API_CONDICIONES.isdisjoint(_nombres_recibidos(cliente))


def test_g3_selector_nombre_api_exacto_con_contexto_negativo_global_no_expone_tools_condiciones():
    """G3 (round 2): los cuatro contextos negativos acordados conservan
    prioridad GLOBAL sobre peticiones explícitas: 'condiciones de acceso' +
    nombre API exacto sigue vetando TOOLS_CONDICIONES (a diferencia del veto
    meteorológico, que es solo contextual de consulta)."""
    sel = seleccionar_tools_para_turno(
        "Usa condiciones_aplicar_condicion si cumple las condiciones de acceso."
    )
    assert sel is not None  # frozenset(), no None: no convertirlo en fallback total
    assert TOOLS_CONDICIONES.isdisjoint(sel)


def test_f304_agente_transicion_acceso_expone_escena_sin_condiciones(tmp_path):
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Cumple las condiciones y entra."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-f304-3")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Transiciona si cumple las condiciones de acceso.")

    nombres = _nombres_recibidos(cliente)
    assert "escena_transicionar" in nombres
    assert _NOMBRES_API_CONDICIONES.isdisjoint(nombres)


# --- G2: matriz completa de exposición vía AgenteDM real ---------------------
# El router directo ya cubre las tres intenciones positivas y los cuatro
# negativos; aquí se verifica la misma matriz a través de `AgenteDM` para que
# la exposición efectiva al LLM quede probada en cada celda (spec Pruebas).
# Positivo aplicar, negativo acceso/transición, negativo puerta y fallback no
# reconocido ya estaban cubiertos arriba; G2 añade retirar/listar y los dos
# negativos restantes (lugar/acuerdo).


def test_g2_agente_retirar_condicion_expone_tools_condiciones(tmp_path):
    """G2: vía AgenteDM real, 'Retira la condición de aturdido.' expone las
    tools de condiciones registradas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="La condición de aturdido se retira."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g2-1")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Retira la condición de aturdido.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)
    assert "ficha_leer" not in nombres


def test_g2_agente_listar_condiciones_expone_tools_condiciones(tmp_path):
    """G2: vía AgenteDM real, 'Lista las condiciones actuales.' expone las
    tools de condiciones registradas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Tyr tiene aturdido y fatiga."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g2-2")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Lista las condiciones actuales.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)
    assert "ficha_leer" not in nombres


def test_g2_agente_condiciones_del_lugar_no_expone_tools_condiciones(tmp_path):
    """G2: vía AgenteDM real, 'condiciones del lugar' es un contexto negativo:
    el router devuelve frozenset() y el agente no expone ninguna tool."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="El sótano está húmedo y frío."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g2-3")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("El sótano tiene condiciones del lugar hostiles.")

    assert _nombres_recibidos(cliente) == set()


def test_g2_agente_condiciones_del_acuerdo_no_expone_tools_condiciones(tmp_path):
    """G2: vía AgenteDM real, 'condiciones del acuerdo' es un contexto negativo:
    el router devuelve frozenset() y el agente no expone ninguna tool."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="Los mercaderes aceptan las cláusulas."))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g2-4")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_escena(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Los mercaderes aceptan las condiciones del acuerdo.")

    assert _nombres_recibidos(cliente) == set()


# --- G3: consultas genéricas no exponen condiciones (límite positivo) --------
# En vez de ampliar la blacklist de contextos negativos, el patrón positivo de
# consulta exige un marcador explícito de personaje/mecánica; las frases
# genéricas ('climáticas', 'de pago', 'del contrato') dejan de coincidir y el
# router devuelve None (fallback: AgenteDM expone todo salvo condiciones).

_FRASES_G3 = [
    ("Lista las condiciones climáticas.", "lista-climaticas"),
    ("Consulta las condiciones de pago.", "consulta-pago"),
    ("¿Cuáles son las condiciones del contrato?", "cuales-contrato"),
    # G3 (round 2): 'actuales' seguido de calificador no mecánico, y
    # 'que condiciones tiene/tienen' sin marcador explícito de personaje,
    # siguen siendo consultas genéricas → fallback, no TOOLS_CONDICIONES.
    ("Consulta las condiciones actuales de pago.", "actuales-pago"),
    ("Consulta las condiciones actuales del contrato.", "actuales-contrato"),
    ("¿Qué condiciones tiene el contrato?", "tiene-contrato"),
]


@pytest.mark.parametrize(("frase", "slug"), _FRASES_G3)
def test_g3_selector_consulta_generica_no_expone_tools_condiciones(frase, slug):
    """G3: consulta genérica de 'condiciones' (clima, pago, contrato) sin
    marcador explícito de personaje/mecánica no reconoce intención mecánica:
    el router devuelve None y, por tanto, no expone TOOLS_CONDICIONES."""
    sel = seleccionar_tools_para_turno(frase)
    assert sel is None


@pytest.mark.parametrize(("frase", "slug"), _FRASES_G3)
def test_g3_agente_consulta_generica_no_expone_condiciones_mantiene_fallback(tmp_path, frase, slug):
    """G3: vía AgenteDM real, las consultas genéricas no exponen ninguna tool
    condiciones_*; el fallback (router → None) conserva el resto de tools
    registradas."""
    cliente = _ClienteCapturaTools(RespuestaLLM(content="..."))
    sesion = Sesion.crear(tmp_path / "sesiones", id=f"sesion-g3-{slug}")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder(frase)

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.isdisjoint(nombres)
    # Fallback conservado para el resto de tools registradas.
    assert "ficha_leer" in nombres
    assert "combate_estado" in nombres


def test_g3_selector_aplicar_condicion_meteorologica_expone_tools_condiciones():
    """G3 (round 2): 'Aplica la condición meteorológica' es una mutación
    singular explícita sobre una condición homebrew, no un falso positivo de
    consulta: el veto meteorológico contextual no debe bloquearla."""
    sel = seleccionar_tools_para_turno("Aplica la condición meteorológica.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


def test_g3_agente_aplicar_condicion_meteorologica_expone_tools_condiciones(tmp_path):
    """G3 (round 2): vía AgenteDM real, 'Aplica la condición meteorológica'
    expone las tools de condiciones registradas."""
    cliente = _ClienteCapturaTools(
        RespuestaLLM(content="Tyr queda bajo la condición meteorológica.")
    )
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-g3-meteo-aplicar")
    agente = AgenteDM(
        cliente, _registro_condiciones_y_otros(), sesion, system_prompt="SYSTEM-BASE-DM"
    )

    agente.responder("Aplica la condición meteorológica.")

    nombres = _nombres_recibidos(cliente)
    assert _NOMBRES_API_CONDICIONES.issubset(nombres)


def test_g3_selector_mutacion_plural_generica_no_expone_tools_condiciones():
    """G3: la forma plural de mutación ('Elimina las condiciones del contrato.')
    no expone TOOLS_CONDICIONES: el spec opera sobre una condición singular
    (aplicar/retirar LA condición), como en los nombres API `..._condicion`."""
    sel = seleccionar_tools_para_turno("Elimina las condiciones del contrato.")
    assert sel is None


def test_g3_selector_consultar_condiciones_del_personaje_expone_tools_condiciones():
    """G3: con marcador explícito de personaje la consulta SÍ expone las tools
    de condiciones (control positivo del límite nuevo)."""
    sel = seleccionar_tools_para_turno("Consulta las condiciones del personaje.")
    assert sel is not None
    assert TOOLS_CONDICIONES.issubset(sel)


# --- R3-02 (W6): intención de creación expone la familia `personaje.*` -------

_POSITIVOS_CREACION = (
    "crea mi personaje",
    "quiero crear mi personaje nuevo",
    "confirma y crea este personaje",
    "genera un personaje para la partida",
)

_NEGATIVOS_CREACION = (
    "lee mi personaje",
    "muéstrame la ficha de mi personaje",
    "mi personaje ataca",
    "el personaje está en la taberna",
    "actualiza el nombre de mi personaje",
)


def _registro_personaje_y_ficha() -> RegistroHerramientas:
    registro = RegistroHerramientas()
    for nombre in [
        "ficha.leer",
        "ficha.guardar",
        "combate.estado",
        "combate.atacar_enemigo",
        "combate.atacar_personaje",
        "combate.turno_actual",
        "combate.registrar_accion_turno",
        "personaje.catalogo",
        "personaje.proponer",
        "personaje.validar",
        "personaje.crear",
        "personaje.obtener_activo",
        "personaje.seleccionar",
    ]:
        registro.registrar(_ToolFake(nombre))
    return registro


def test_tools_personaje_incluye_seleccionar_w7():
    """W7 añade `personaje.seleccionar` a la familia; no hay tool de desactivación."""
    assert set(TOOLS_PERSONAJE) == {
        "personaje_catalogo",
        "personaje_proponer",
        "personaje_validar",
        "personaje_crear",
        "personaje_obtener_activo",
        "personaje_seleccionar",
    }


def test_selector_creacion_expone_personaje_crear_y_familia():
    for frase in _POSITIVOS_CREACION:
        sel = seleccionar_tools_para_turno(frase)
        assert sel is not None, frase
        assert "personaje_crear" in sel, frase
        assert TOOLS_PERSONAJE.issubset(sel), frase


def test_selector_no_creacion_no_expone_personaje_crear():
    for frase in _NEGATIVOS_CREACION:
        sel = seleccionar_tools_para_turno(frase)
        assert sel is None or "personaje_crear" not in sel, frase


def test_agente_creacion_expone_personaje_crear_al_modelo(tmp_path):
    for i, frase in enumerate(_POSITIVOS_CREACION):
        cliente = _ClienteCapturaTools(RespuestaLLM(content="ok"))
        sesion = Sesion.crear(tmp_path / "sesiones", id=f"sesion-w6-pos-{i}")
        agente = AgenteDM(
            cliente, _registro_personaje_y_ficha(), sesion, system_prompt="SYSTEM-BASE-DM"
        )
        agente.responder(frase)
        nombres = {t["function"]["name"] for t in cliente.tools_recibidas[0]}
        assert "personaje_crear" in nombres, frase
        assert TOOLS_PERSONAJE.issubset(nombres), frase


def test_agente_creacion_no_depende_del_fallback(tmp_path):
    """La exposición viene del selector (conjunto no-None), no de exponer todas."""
    frase = "crea mi personaje"
    sel = seleccionar_tools_para_turno(frase)
    assert sel is not None
    assert "personaje_crear" in sel
    cliente = _ClienteCapturaTools(RespuestaLLM(content="ok"))
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-w6-reg")
    registro = _registro_personaje_y_ficha()
    agente = AgenteDM(cliente, registro, sesion, system_prompt="SYSTEM-BASE-DM")
    agente.responder(frase)
    nombres = {t["function"]["name"] for t in cliente.tools_recibidas[0]}
    assert "personaje_crear" in nombres
    # El turno expone un subconjunto selectivo, no todas las tools registradas.
    assert len(nombres) < len(registro)


def test_agente_no_creacion_no_expone_personaje_crear_al_modelo(tmp_path):
    for i, frase in enumerate(_NEGATIVOS_CREACION):
        cliente = _ClienteCapturaTools(RespuestaLLM(content="ok"))
        sesion = Sesion.crear(tmp_path / "sesiones", id=f"sesion-w6-neg-{i}")
        agente = AgenteDM(
            cliente, _registro_personaje_y_ficha(), sesion, system_prompt="SYSTEM-BASE-DM"
        )
        agente.responder(frase)
        nombres = {t["function"]["name"] for t in cliente.tools_recibidas[0]}
        assert "personaje_crear" not in nombres, frase


# --- R3-02 (W7): intención de selección expone `personaje_seleccionar` --------

_POSITIVOS_SELECCION = (
    "selecciona a pj_a",
    "usa a pj_a como personaje activo",
    "elige a pj_b como personaje activo",
)

_NEGATIVOS_SELECCION = (
    "lee mi personaje",
    "muéstrame la ficha de mi personaje",
    "mi personaje ataca",
    "el personaje está en la taberna",
    "actualiza el nombre de mi personaje",
)


def test_selector_seleccion_expone_personaje_seleccionar():
    for frase in _POSITIVOS_SELECCION:
        sel = seleccionar_tools_para_turno(frase)
        assert sel is not None, frase
        assert "personaje_seleccionar" in sel, frase


def test_selector_no_seleccion_no_expone_personaje_seleccionar():
    for frase in _NEGATIVOS_SELECCION:
        sel = seleccionar_tools_para_turno(frase)
        assert sel is None or "personaje_seleccionar" not in sel, frase


def test_creacion_sigue_exponiendo_personaje_crear():
    sel = seleccionar_tools_para_turno("crea mi personaje")
    assert sel is not None
    assert "personaje_crear" in sel


def test_agente_seleccion_expone_personaje_seleccionar(tmp_path):
    for i, frase in enumerate(_POSITIVOS_SELECCION):
        cliente = _ClienteCapturaTools(RespuestaLLM(content="ok"))
        sesion = Sesion.crear(tmp_path / "sesiones", id=f"sesion-w7-{i}")
        agente = AgenteDM(
            cliente, _registro_personaje_y_ficha(), sesion, system_prompt="SYSTEM-BASE-DM"
        )
        agente.responder(frase)
        nombres = {t["function"]["name"] for t in cliente.tools_recibidas[0]}
        assert "personaje_seleccionar" in nombres, frase
