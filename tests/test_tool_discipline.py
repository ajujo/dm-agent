"""F6.1/F6.1.1: disciplina de uso de tools (prompt + detector + reintento). Sin red.

Cubre: el prompt del DM prohíbe tool calls simuladas en texto (JSON y
XML/pseudo-call) y exige tools reales para cambios de estado mecánico; el
detector de tool calls simuladas (`_contiene_tool_call_simulada`) distingue
una llamada falsa (JSON, `<call:name=...>`, `<call:param=...>`, `<tool_call>`)
de texto narrativo normal; el agent loop reintenta como máximo una vez por
turno cuando detecta una tool call simulada, sin parsearla ni ejecutarla.
"""

from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.agente import (
    _MENSAJE_CORRECTIVO_TOOL_SIMULADA,
    AgenteDM,
    _contiene_tool_call_simulada,
)
from dm_agent.persistencia.sesion import Sesion
from dm_agent.prompts import SYSTEM_DM_MINIMO, cargar_prompt

_PROMPT = cargar_prompt(SYSTEM_DM_MINIMO).lower()


class FakeClienteSecuencia:
    """Devuelve una RespuestaLLM distinta por cada llamada, en orden."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []

    def chat(self, messages, **kwargs):
        self.llamadas.append([dict(m) for m in messages])
        return self.respuestas.pop(0)


def _resp(content):
    return RespuestaLLM(content=content)


# --- Parte F.1-3: el prompt prohíbe tool calls simuladas / exige tools reales --------------


def test_prompt_prohibe_tool_calls_simuladas():
    assert "prohibido" in _PROMPT
    assert "tool" in _PROMPT and "herramienta" in _PROMPT
    assert '"name"' in _PROMPT and '"arguments"' in _PROMPT


def test_prompt_exige_tool_real_para_cambios_mecanicos():
    assert "requieren tool real" in _PROMPT or "tool real" in _PROMPT
    for palabra in ["ficha", "hp", "inventario", "combate", "iniciativa", "turno"]:
        assert palabra in _PROMPT


def test_prompt_prohibe_afirmar_acciones_sin_tool_real():
    assert "no digas que has" in _PROMPT
    for verbo in ["leído", "guardado", "tirado", "atacado", "dañado", "cerrado"]:
        assert verbo in _PROMPT
    assert "no simules" in _PROMPT


def test_prompt_incluye_campaña_por_defecto_y_no_duplicar_combate():
    assert "campaña activa" in _PROMPT
    assert "no inventes" in _PROMPT
    assert "combate_estado" in _PROMPT
    assert "no inicies otro combate" in _PROMPT


def test_prompt_incluye_ambos_ejemplos_prohibidos():
    """F6.1.1: el prompt debe mostrar tanto el ejemplo JSON como el XML."""
    assert '"name"' in _PROMPT and '"arguments"' in _PROMPT
    assert '<call:name="ficha_leer">' in _PROMPT
    assert "texto falso" in _PROMPT


# --- Parte F5.7b.2: reglas de narración tras consecuencia de caída -------------------------


def test_prompt_prohibe_curacion_automatica_tras_caida():
    """F5.7b.2: el prompt prohíbe curar automáticamente al personaje tras caída."""
    assert "no cures automáticamente" in _PROMPT


def test_prompt_prohibe_prometer_recuperacion_por_descanso():
    """F5.7b.2: el prompt prohíbe prometer recuperación de HP por descansar sin tools."""
    assert "no prometas recuperación de hp por descansar" in _PROMPT


def test_prompt_indica_cero_hp_significa_no_actuar_normalmente():
    """F5.7b.2: el prompt indica que 0 HP implica incapacidad para actuar con normalidad."""
    assert "si `hp_actual` es 0" in _PROMPT
    assert "no puedes luchar" in _PROMPT


def test_prompt_exige_usar_campos_de_tool_tras_caida():
    """F5.7b.2: el prompt exige usar explícitamente los campos de la tool."""
    for campo in [
        "tipo",
        "severidad",
        "resumen",
        "nueva_escena",
        "ganchos",
        "efectos",
        "advertencias",
    ]:
        assert campo in _PROMPT


def test_prompt_sugiere_opciones_seguras_tras_caida():
    """F5.7b.2: el prompt sugiere opciones seguras tras caída."""
    assert "opciones seguras correctas" in _PROMPT
    for opcion in ["buscar refugio", "pedir ayuda"]:
        assert opcion in _PROMPT


def test_prompt_prohibe_matar_definitivamente_tras_caida():
    """F5.7b.2: el prompt prohíbe matar definitivamente al personaje tras caída."""
    assert "no mates definitivamente" in _PROMPT


def test_prompt_prohibe_perdida_de_objetos_tras_caida():
    """F5.7b.2: el prompt prohíbe pérdida real de objetos tras caída."""
    assert "no apliques pérdida real de objetos" in _PROMPT


def test_prompt_formula_inventario_como_comprobacion():
    """F5.7b.2: el prompt indica formular inventario como comprobación, no como hecho."""
    assert "comprueba si tienes" in _PROMPT
    assert "nunca" in _PROMPT and "bebe tu poción" in _PROMPT


def test_prompt_menciona_consecuencia_resolver_caida():
    """F5.7b.2: el prompt menciona la herramienta consecuencia_resolver_caida."""
    assert "consecuencia_resolver_caida" in _PROMPT


def test_prompt_menciona_despertar_malherido():
    """F5.7b.2: el prompt menciona despertar_malherido como tipo de consecuencia."""
    assert "despertar_malherido" in _PROMPT


def test_prompt_menciona_requiere_curacion_para_actuar():
    """F5.7b.2: el prompt menciona requiere_curacion_para_actuar."""
    assert "requiere_curacion_para_actuar" in _PROMPT


# --- Parte F5.7b.2a: prohibir sugerir "descansar para recuperar salud" ---------------------


def test_prompt_prohibe_descansar_para_recuperar_salud():
    """F5.7b.2a/F5.8.2: el prompt prohíbe descansar para recuperar salud sin tool."""
    assert "hp_xp_aplicar_descanso" in _PROMPT
    assert "no inventes recuperación por descanso" in _PROMPT or (
        "no inventes" in _PROMPT and "descanso" in _PROMPT
    )


def test_prompt_prohibe_recuperar_hp_descansando():
    """F5.7b.2a/F5.8.2: el prompt prohíbe 'recuperar HP' asociado a descanso sin tool."""
    assert "hp_xp_aplicar_descanso" in _PROMPT
    assert "descanso corto" in _PROMPT
    assert "no recupera" in _PROMPT and "hp" in _PROMPT


def test_prompt_indica_descanso_solo_refugio_narrativo():
    """F5.7b.2a/F5.8.2: el descanso requiere lugar seguro y tool."""
    assert "lugar_seguro" in _PROMPT or "lugar seguro" in _PROMPT
    assert "hp_xp_aplicar_descanso" in _PROMPT


def test_prompt_contiene_alternativas_seguras_f57b2a():
    """F5.7b.2a: el prompt contiene alternativas seguras concretas."""
    assert "arrastrarte hacia una zona más segura" in _PROMPT
    assert "evaluar el entorno" in _PROMPT
    assert "comprobar si hay recursos de curación" in _PROMPT
    assert "pedir ayuda" in _PROMPT


def test_prompt_mantiene_no_curar_automaticamente_f57b2a():
    """F5.7b.2a: el prompt mantiene la regla de no curar automáticamente."""
    assert "no cures automáticamente" in _PROMPT


def test_prompt_mantiene_no_matar_definitivamente_f57b2a():
    """F5.7b.2a: el prompt mantiene la regla de no matar definitivamente."""
    assert "no mates definitivamente" in _PROMPT


def test_prompt_prohibe_descanso_largo_corto_para_curarte():
    """F5.7b.2a/F5.8.2: el prompt documenta descanso largo/corto con tool, no como curación automática."""
    assert "descanso largo" in _PROMPT
    assert "descanso corto" in _PROMPT
    assert "hp_xp_aplicar_descanso" in _PROMPT


def test_prompt_mantiene_salvaciones_de_muerte():
    """F5.7b.2a: el prompt sigue mencionando salvaciones de muerte (no rompe F5.7a)."""
    assert "salvaciones de muerte" in _PROMPT
    assert "hp_xp_tirar_salvacion_muerte" in _PROMPT


def test_prompt_mantiene_consecuencia_resolver_caida():
    """F5.7b.2a: el prompt sigue mencionando consecuencia_resolver_caida."""
    assert "consecuencia_resolver_caida" in _PROMPT


# --- Parte F5.8.1: curación básica en el prompt -------------------------------------------


def test_prompt_menciona_hp_xp_aplicar_curacion():
    """F5.8.1: el prompt menciona la herramienta hp_xp_aplicar_curacion."""
    assert "hp_xp_aplicar_curacion" in _PROMPT


def test_prompt_prohibe_inventar_curacion():
    """F5.8.1: el prompt prohíbe inventar curación."""
    assert "no inventes curación" in _PROMPT or "no inventes curacion" in _PROMPT


def test_prompt_indica_curacion_no_supera_hp_max():
    """F5.8.1: el prompt indica que la curación no supera hp_max."""
    assert "no supera" in _PROMPT and "hp_max" in _PROMPT


def test_prompt_indica_curacion_limpiado_estabilizado():
    """F5.8.1: el prompt indica que la curación desde 0 HP limpia estabilizado."""
    assert "limpia" in _PROMPT and "estabilizado" in _PROMPT


def test_prompt_ejemplo_correcto_comprueba_pocion():
    """F5.8.1: el prompt contiene ejemplo correcto de comprobar poción."""
    assert "comprueba si tienes una poción" in _PROMPT


def test_prompt_ejemplo_incorrecto_recuperas_solo():
    """F5.8.1: el prompt contiene ejemplo incorrecto de recuperación automática."""
    assert "te recuperas solo por descansar" in _PROMPT


# --- Parte F5.8.1b: política de curación declarativa vs inventario -----------


def test_prompt_contiene_politica_curacion_declarativa():
    """F5.8.1b: el prompt contiene la política de curación declarativa vs inventario."""
    assert "curación directa" in _PROMPT or "curacion directa" in _PROMPT
    assert "declarativa" in _PROMPT


def test_prompt_indica_fuente_cantidad_usar_hp_xp_aplicar_curacion():
    """F5.8.1b: el prompt indica que fuente + cantidad concreta deben usar hp_xp_aplicar_curacion."""
    assert "cantidad concreta" in _PROMPT or ("cantidad" in _PROMPT and "fuente" in _PROMPT)
    assert "hp_xp_aplicar_curacion" in _PROMPT


def test_prompt_prohibe_bloquear_curacion_por_inventario_vacio():
    """F5.8.1b: el prompt prohíbe bloquear curación declarada por inventario vacío."""
    assert "bloquees por inventario vacío" in _PROMPT or (
        "bloquear" in _PROMPT and "inventario vacío" in _PROMPT
    )


def test_prompt_indica_inventario_solo_si_usuario_lo_pide():
    """F5.8.1b: el prompt indica que inventario solo se consulta si el usuario lo pide explícitamente."""
    assert "solo consulta inventario" in _PROMPT or "consulta inventario" in _PROMPT
    assert "explícitamente" in _PROMPT or "explicitamente" in _PROMPT


def test_prompt_documenta_consumo_real_pendiente():
    """F5.8.3: el prompt documenta consumibles curativos desde inventario."""
    assert "consumible" in _PROMPT
    assert "inventario_usar_consumible_curacion" in _PROMPT


def test_prompt_contiene_formula_2d4_mas_2():
    """F5.8.3a: el prompt contiene la fórmula 2d4+2 para pociones básicas."""
    assert "2d4+2" in _PROMPT


def test_prompt_no_contiene_formula_2d4_mas_1():
    """F5.8.3a: el prompt no contiene 2d4+1 como regla de poción básica."""
    assert "2d4+1" not in _PROMPT


def test_prompt_mantiene_prohibicion_descanso_como_recuperacion_f581b():
    """F5.8.1b/F5.8.2: el prompt mantiene la prohibición de descanso como recuperación de salud sin tool."""
    assert "hp_xp_aplicar_descanso" in _PROMPT
    assert "no inventes" in _PROMPT and "descanso" in _PROMPT


# --- Parte F5.8.2: descanso básico en el prompt -------------------------------------------


def test_prompt_contiene_seccion_descanso_basico():
    """F5.8.2: el prompt contiene sección de descanso básico."""
    assert "descanso básico" in _PROMPT or "descanso basico" in _PROMPT


def test_prompt_menciona_hp_xp_aplicar_descanso():
    """F5.8.2: el prompt menciona la herramienta hp_xp_aplicar_descanso."""
    assert "hp_xp_aplicar_descanso" in _PROMPT


def test_prompt_contiene_regla_descanso_corto_no_recupera_hp():
    """F5.8.2: el prompt indica que descanso corto no recupera HP automáticamente."""
    assert "descanso corto" in _PROMPT
    assert "no recupera" in _PROMPT and "hp" in _PROMPT


def test_prompt_contiene_regla_descanso_largo_recupera_hp_maximo():
    """F5.8.2: el prompt indica que descanso largo puede recuperar HP al máximo."""
    assert "descanso largo" in _PROMPT
    assert "máximo" in _PROMPT or "maximo" in _PROMPT


def test_prompt_prohibe_inventar_recuperacion_por_descanso():
    """F5.8.2: el prompt prohíbe inventar recuperación por descanso sin tool."""
    assert "no inventes recuperación por descanso" in _PROMPT or (
        "no inventes" in _PROMPT and "descanso" in _PROMPT
    )


def test_prompt_contiene_ejemplo_descanso_largo():
    """F5.8.2: el prompt contiene ejemplo de descanso largo."""
    assert "descanso largo" in _PROMPT


def test_prompt_contiene_ejemplo_descanso_corto():
    """F5.8.2: el prompt contiene ejemplo de descanso corto."""
    assert "descanso corto" in _PROMPT


# --- Parte F.4-5: el detector reconoce tool calls simuladas, no JSON narrativo normal -------


def test_detecta_tool_call_simulada_en_lista():
    texto = '[{"name": "ficha_leer", "arguments": {"campaña_id": "campana_demo"}}]'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_tool_call_simulada_en_bloque_multilinea():
    texto = (
        "Voy a usar la tool:\n"
        "{\n"
        '  "name": "combate_iniciar",\n'
        '  "arguments": {"campaña_id": "campana_demo"}\n'
        "}\n"
    )
    assert _contiene_tool_call_simulada(texto)


def test_detecta_tool_call_simulada_en_xml_call_name():
    texto = (
        '<call:name="ficha_leer"><call:param="campaña_id">campana_tyr'
        '</call:param><call:param="personaje_id">tyr</call:param></call:>'
    )
    assert _contiene_tool_call_simulada(texto)


def test_detecta_tool_call_simulada_en_xml_call_param():
    texto = '<call:param="campaña_id">campana_tyr</call:param>'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_tool_call_simulada_en_tool_call_tag():
    texto = '<tool_call>{"name": "ficha_leer"}</tool_call>'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion():
    """F6.5.2a: combate_atacar(campaña_id="campana_demo", personaje_id="tyr")"""
    texto = 'combate_atacar(campaña_id="campana_demo", personaje_id="tyr")'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_combate_atacar_enemigo():
    """F6.5.2a: combate_atacar_enemigo(campaña_id="campana_demo", combate_id="combate_x")"""
    texto = 'combate_atacar_enemigo(campaña_id="campana_demo", combate_id="combate_x")'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_ficha_leer():
    """F6.5.2a: ficha_leer(campaña_id="campana_demo", personaje_id="tyr")"""
    texto = 'ficha_leer(campaña_id="campana_demo", personaje_id="tyr")'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_genérico():
    """F6.5.2a: ficha_leer(campaña_id="campana_demo") — requiere prefijo conocido"""
    texto = 'ficha_leer(campaña_id="campana_demo")'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_con_valores_no_cotados():
    """F6.5.2a: nombre_funcion(clave=valor_sin_comillas)"""
    texto = "ficha_actualizar(personaje_id=tyr, nivel=5)"
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_con_comillas_simples():
    """F6.5.2a: nombre_funcion(clave='valor')"""
    texto = "ficha_leer(campaña_id='campana_demo', personaje_id='tyr')"
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_envuelta_en_backticks():
    """F6.5.2a: `combate_atacar(campaña_id="campana_demo", personaje_id="tyr")`"""
    texto = '`combate_atacar(campaña_id="campana_demo", personaje_id="tyr")`'
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_estilo_funcion_en_bloque_multilinea():
    """F6.5.2a: pseudo-call estilo función dentro de un bloque de texto más largo."""
    texto = (
        "Voy a atacar a la rata:\n"
        'combate_atacar(campaña_id="campana_demo", personaje_id="tyr", combate_id="combate_1", objetivo_id="rata_1")\n'
        "Espero el resultado."
    )
    assert _contiene_tool_call_simulada(texto)


def test_no_marca_json_narrativo_normal():
    casos = [
        "Tyr entra en la taberna y pide una cerveza.",
        '{"escena": "sotano", "enemigos": 2}',
        "El personaje se llama Tyr; tiene un arguments de pelea complicado con el tabernero.",
        "Tyr saca su herramienta favorita: una palanca de hierro.",
        # F6.5.2a: narrativa normal sin patrón clave=valor no debe disparar.
        "Tyr gira sobre sí mismo y ataca con la espada larga.",
        "El guerrero desenvaina su espada y carga contra el orco.",
        "La rata huye por el pasillo oscuro.",
        "Tyr usa su habilidad de concentración para mantener el hechizo.",
    ]
    for texto in casos:
        assert not _contiene_tool_call_simulada(texto), texto


def test_no_marca_funcion_narrativa_sin_prefijo_conocido():
    """C-1: texto narrativo con función sin prefijo de tool no debe disparar."""
    casos = [
        "El mago lanzó congelación (nivel=3) sobre el orco.",
        "La trampa activó un mecanismo (daño=2d6) que hizo caer la losa.",
        "El NPC ofreció un contrato (recompensa=100 monedas de oro).",
        "El hechizo de curación (HP=5) restauró parte de su salud.",
        "La poción tenía un efecto (duración=1 hora) muy peculiar.",
        "El guardián pronunció una fórmula (clave=abrir) para desbloquear la puerta.",
    ]
    for texto in casos:
        assert not _contiene_tool_call_simulada(texto), f"falso positivo: {texto}"


def test_detecta_pseudo_call_con_prefijo_sesion():
    """C-1: sesion_cerrar(campaña_id='...') tiene prefijo conocido."""
    texto = "sesion_cerrar(campaña_id='campana_demo')"
    assert _contiene_tool_call_simulada(texto)


def test_detecta_pseudo_call_con_prefijo_consecuencia():
    """C-1: consecuencia_resolver_caida(campaña_id='...') tiene prefijo conocido."""
    texto = 'consecuencia_resolver_caida(campaña_id="campana_demo", personaje_id="tyr")'
    assert _contiene_tool_call_simulada(texto)


def test_mensaje_correctivo_prohibe_json_y_xml():
    """F6.1.1: el reprompt debe nombrar explícitamente ambos formatos prohibidos."""
    mensaje = _MENSAJE_CORRECTIVO_TOOL_SIMULADA.lower()
    assert "json" in mensaje
    assert '<call:name="...">' in mensaje
    assert "<tool_call>" in mensaje


def test_mensaje_correctivo_prohibe_estilo_funcion():
    """F6.5.2a: el reprompt debe mencionar llamadas estilo función."""
    mensaje = _MENSAJE_CORRECTIVO_TOOL_SIMULADA
    assert "nombre_funcion(clave=" in mensaje


# --- Parte F.6: el reintento automático ocurre como máximo una vez por turno ---------------


def test_reintenta_una_vez_y_luego_devuelve_respuesta_real(tmp_path):
    simulada = '[{"name": "ficha_leer", "arguments": {"personaje_id": "pj_tyr"}}]'
    cliente = FakeClienteSecuencia([_resp(simulada), _resp("Tyr abre la puerta del sótano.")])
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-tool-disc-1")
    agente = AgenteDM(
        cliente,
        RegistroHerramientas(),
        sesion,
        system_prompt="SYSTEM-BASE-DM",
    )

    salida = agente.responder("Lee la ficha de Tyr.")

    assert salida == "Tyr abre la puerta del sótano."
    assert len(cliente.llamadas) == 2
    # el mensaje correctivo se inyectó como turno intermedio antes del segundo chat().
    segunda_llamada = cliente.llamadas[1]
    assert any(m["role"] == "user" and "prohibido" in m["content"].lower() for m in segunda_llamada)


def test_no_reintenta_mas_de_una_vez_por_turno(tmp_path):
    simulada_1 = '[{"name": "ficha_leer", "arguments": {}}]'
    simulada_2 = '[{"name": "combate_iniciar", "arguments": {}}]'
    cliente = FakeClienteSecuencia([_resp(simulada_1), _resp(simulada_2)])
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-tool-disc-2")
    agente = AgenteDM(
        cliente,
        RegistroHerramientas(),
        sesion,
        system_prompt="SYSTEM-BASE-DM",
    )

    salida = agente.responder("Lee la ficha de Tyr.")

    # tras un único reintento, si sigue mal, se devuelve tal cual (no hay tercera llamada).
    assert salida == simulada_2
    assert len(cliente.llamadas) == 2


def test_respuesta_limpia_no_dispara_reintento(tmp_path):
    cliente = FakeClienteSecuencia([_resp("Tyr entra en la taberna bajo la lluvia.")])
    sesion = Sesion.crear(tmp_path / "sesiones", id="sesion-tool-disc-3")
    agente = AgenteDM(
        cliente,
        RegistroHerramientas(),
        sesion,
        system_prompt="SYSTEM-BASE-DM",
    )

    salida = agente.responder("Describe la escena.")

    assert salida == "Tyr entra en la taberna bajo la lluvia."
    assert len(cliente.llamadas) == 1
