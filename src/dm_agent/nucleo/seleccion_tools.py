"""Selección contextual de tools por turno (F6.2, F6.5.2b).

Algunos modelos locales, con muchas tools y schemas complejos a la vez,
fallan en emitir una tool call real incluso después de la disciplina de
F6.1/F6.1.1 (prompt + detector de pseudo-calls JSON/XML): en vez de eso
escriben texto que *parece* una llamada a herramienta. Reducir el número de
tools ofrecidas en cada turno, según la intención del mensaje del usuario,
mejora la probabilidad de que el modelo elija y llame una tool real.

Esta capa es una simple coincidencia de palabras clave, **determinista y sin
LLM**: no decide mecánica, no ejecuta nada, solo decide qué subconjunto de
esquemas de tools se expone a `ClienteLLM.chat(tools=...)`. Si no se
reconoce ninguna categoría con señal clara, `seleccionar_tools_para_turno`
devuelve `None`, que el llamador debe interpretar como "mantener el
comportamiento anterior" (ofrecer todas las tools disponibles) — es el
fallback seguro para mensajes ambiguos. Excepción G1: en `AgenteDM` ese
fallback de `None` expone todas las tools registradas **salvo**
`TOOLS_CONDICIONES`, que solo se exponen cuando el router las selecciona
explícitamente.

F6.5.2b: cuando hay intención específica de ataque, no se añaden bloques
completos de ficha o inventario solo por palabras ambiguas (nombre del
personaje, nombre de arma). Se añaden solo si hay una acción explícita
("lee la ficha", "equipa el arma"). Esto reduce el ruido de ~18 tools a
~9 para frases típicas de ataque.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum

# -- Tools por categoría (nombres API, ya transliterados a ASCII) -----------

TOOLS_FICHA = frozenset(
    {
        "ficha_leer",
        "ficha_guardar",
        "ficha_validar",
        "ficha_actualizar",
        "ficha_listar",
        "hp_xp_consultar_estado_vital",
    }
)

# R3-02 (W6): creación contextual de personaje. Nombres API de las cinco tools
# `personaje.*` (W5 + W6). No incluye `personaje.seleccionar`: es W7.
TOOLS_PERSONAJE = frozenset(
    {
        "personaje_catalogo",
        "personaje_proponer",
        "personaje_validar",
        "personaje_crear",
        "personaje_obtener_activo",
        "personaje_seleccionar",
    }
)

TOOLS_INVENTARIO = frozenset(
    {
        "inventario_listar",
        "inventario_anadir",
        "inventario_quitar",
        "inventario_equipar",
        "inventario_desequipar",
        "inventario_usar_consumible_curacion",
        "ficha_leer",
    }
)

# F5.8.3: herramientas de consumible curativo desde inventario.
TOOLS_CONSUMIBLE_CURACION = frozenset(
    {
        "inventario_usar_consumible_curacion",
        "inventario_listar",
        "equipo_usar_consumible",
    }
)

TOOLS_COMBATE_GENERAL = frozenset(
    {
        "combate_iniciar",
        "combate_estado",
        "combate_anadir_enemigo",
        "combate_dano_enemigo",
        "combate_terminar",
        "combate_tirar_iniciativa",
        "combate_turno_actual",
        "combate_avanzar_turno",
        "combate_atacar_enemigo",
        "combate_atacar_personaje",
        "combate_registrar_accion_turno",
        "combate_proponer_reaccion",
        "combate_resolver_reaccion",
        "combate_listar_reacciones",
    }
)

TOOLS_ATAQUE = frozenset(
    {
        "combate_estado",
        "combate_turno_actual",
        "combate_atacar_enemigo",
        "combate_atacar_personaje",
        "combate_registrar_accion_turno",
    }
)

TOOLS_INICIATIVA = frozenset(
    {
        "combate_estado",
        "combate_tirar_iniciativa",
        "combate_turno_actual",
        "combate_avanzar_turno",
    }
)

TOOLS_REACCION = frozenset(
    {
        "combate_estado",
        "combate_proponer_reaccion",
        "combate_resolver_reaccion",
        "combate_listar_reacciones",
        "combate_atacar_enemigo",
        "combate_atacar_personaje",
    }
)

TOOLS_MEMORIA = frozenset(
    {
        "narrativa_registrar",
        "narrativa_reciente",
        "resumen_entradas",
        "resumen_texto",
        "sesion_cerrar",
        "sesion_cerrar_texto",
    }
)

TOOLS_SALVACIONES_MUERTE = frozenset(
    {
        "hp_xp_consultar_estado_vital",
        "hp_xp_tirar_salvacion_muerte",
        "hp_xp_estabilizar_personaje",
    }
)

TOOLS_CONSECUENCIA = frozenset(
    {
        "consecuencia_resolver_caida",
        "hp_xp_consultar_estado_vital",
    }
)

# F5.8.1: herramientas de curación básica.
TOOLS_CURACION = frozenset(
    {
        "hp_xp_aplicar_curacion",
        "hp_xp_consultar_estado_vital",
    }
)

# F5.8.2: herramientas de descanso básico.
TOOLS_DESCANSO = frozenset(
    {
        "hp_xp_aplicar_descanso",
        "hp_xp_consultar_estado_vital",
    }
)

# F5.9.1: herramientas de exploración básica fuera de combate.
TOOLS_EXPLORACION = frozenset(
    {
        "exploracion_resolver_accion",
    }
)

# F5.9.2: herramientas de tirada de habilidad para exploración.
TOOLS_EXPLORACION_TIRADA = frozenset(
    {
        "exploracion_tirada_habilidad",
    }
)

# F5.10.1: herramientas de transición de escena.
TOOLS_TRANSICION = frozenset(
    {
        "escena_transicionar",
    }
)

# F3-04: herramientas de condiciones de personaje.
TOOLS_CONDICIONES = frozenset(
    {
        "condiciones_aplicar_condicion",
        "condiciones_retirar_condicion",
        "condiciones_listar_condiciones",
    }
)


# DM-18d: router por fase de estado real con guion activo. El núcleo jugable de cada
# fase se expone SIEMPRE, sin depender de adivinar verbos ("Cojo la llave", "le ataco").
class FaseRouter(StrEnum):
    EXPLORACION = "exploracion"
    COMBATE = "combate"


TOOLS_FASE_EXPLORACION = frozenset(
    {
        "reglas_prueba_habilidad",
        "reglas_salvacion_atributo",
        "exploracion_resolver_accion",
        "escena_transicionar",
        "inventario_anadir",
        "inventario_quitar",
        "inventario_equipar",
        "equipo_usar_consumible",
        "combate_iniciar",
        "combate_tirar_iniciativa",
        "combate_estado",
        "combate_atacar_enemigo",
        "combate_terminar",
        "hp_xp_aplicar_descanso",
        "narrativa_registrar",
        "dados_tirar",
        "ficha_leer",
    }
)

# DM-18f: los turnos enemigos los resuelve `RuntimeCombate`; si el LLM además los tira,
# ignora la acción del jugador o desincroniza el orden de turnos.
TOOLS_RESERVADAS_AL_MOTOR = frozenset({"combate_atacar_personaje"})

TOOLS_FASE_COMBATE = (
    TOOLS_COMBATE_GENERAL - {"combate_iniciar"} - TOOLS_RESERVADAS_AL_MOTOR
) | frozenset(
    {
        "inventario_anadir",
        "inventario_equipar",
        "inventario_usar_consumible_curacion",
        "equipo_usar_consumible",
        "reglas_salvacion_atributo",
        "hp_xp_tirar_salvacion_muerte",
        "dados_tirar",
        "ficha_leer",
        "narrativa_registrar",
    }
)

# R1-03: la biblioteca de aventuras.
TOOLS_AVENTURA = frozenset(
    {
        "aventura_crear",
        "aventura_listar",
        "aventura_seleccionar",
        "aventura_pausar",
        "aventura_archivar",
    }
)

# R4 (DM-10): herramientas de reglas, equipo/economía, conjuros y progresión.
TOOLS_REGLAS = frozenset(
    {
        "reglas_prueba_habilidad",
        "reglas_salvacion_atributo",
        "reglas_prueba_generica",
    }
)

TOOLS_EQUIPO = frozenset(
    {
        "equipo_comprar",
        "equipo_vender",
        "equipo_otorgar_oro",
        "equipo_usar_consumible",
    }
)

TOOLS_CONJUROS = frozenset(
    {
        "conjuros_listar",
        "conjuros_lanzar",
    }
)

TOOLS_PROGRESION = frozenset(
    {
        "progresion_estado",
        "progresion_subir_nivel",
    }
)

# -- Palabras clave por categoría --------------------------------------------

_PALABRAS_FICHA = {
    "ficha",
    "personaje",
    "tyr",
    "puntos de golpe",
    "cuántos hp",
    "cuantos hp",
    "hp actual",
    "hp máximo",
    "hp maximo",
    "clase armadura",
    "atributos",
    "destreza",
    "fuerza",
    "constitución",
    "nivel",
    "clase",
    "raza",
}

# Patrón específico para "HP" como palabra aislada (evita falsos positivos
# con "shampoo", "chimpancé", etc.)
_PATRON_HP_ISOLADO = re.compile(r"\bhp\b", re.IGNORECASE)

_PALABRAS_INVENTARIO = {
    "inventario",
    "objeto",
    "arma",
    "espada",
    "escudo",
    "poción",
    "equipo",
    "equipar",
    "desequipar",
}

_PALABRAS_COMBATE_GENERAL = {
    "combate",
    "enemigo",
    "rata",
    "iniciativa",
    "turno",
    "ronda",
    "ataque",
    "ataca",
    "daño",
    "ca",
    "ventaja",
    "desventaja",
    "reacción",
    "oportunidad",
}

_PALABRAS_ATAQUE = {
    "ataca",
    "atacar",
    "ataque",
    "golpea",
    "dispara",
    "muerde",
    "daño",
    "espada",
    "arco",
    "mordisco",
}

_PALABRAS_INICIATIVA = {
    "iniciativa",
    "turno",
    "ronda",
    "orden",
    "avanza",
    "avanzar",
}

_PALABRAS_REACCION = {
    "reacción",
    "ataque de oportunidad",
    "oportunidad",
    "confirmar",
    "rechazar",
    "caducar",
}

_PALABRAS_MEMORIA = {
    "recuerda",
    "memoria",
    "bitácora",
    "resumen",
    "cerrar sesión",
    "cerrar",
    "continuar",
    "próxima sesión",
}

_PALABRAS_SALVACIONES_MUERTE = {
    "salvación de muerte",
    "salvacion de muerte",
    "salvaciones de muerte",
    "tirada de muerte",
    "tirar muerte",
    "0 hp",
    "cero hp",
    "caído",
    "caido",
    "inconsciente",
    "moribundo",
    "estabilizar",
    "estabiliza",
    "estado crítico",
    "estado critico",
}

# F5.7b.1: palabras clave para consecuencia de caída.
# Se activan cuando el usuario pregunta qué ocurre después de una caída,
# pide resolver la derrota, o menciona que un personaje está estable/inconsciente.
_PALABRAS_CONSECUENCIA = {
    "qué ocurre después",
    "que ocurre despues",
    "continúa la escena",
    "continua la escena",
    "seguir después de caer",
    "resolver caída",
    "resolver caida",
    "consecuencia",
    "consecuencias",
    "está estable",
    "esta estable",
    "está inconsciente",
    "esta inconsciente",
    "despierta",
    "despertar",
    "capturado",
    "captura",
    "lo dan por muerto",
    "derrota",
    "resuelve la derrota",
}

# F5.8.1: palabras clave para curación básica.
# Se activan cuando el usuario menciona curar, sanar, poción, magia curativa,
# o quiere recuperarse/levantarse desde 0 HP.
_PALABRAS_CURACION = {
    "curar",
    "curación",
    "curacion",
    "sanar",
    "sana",
    "recuperar hp",
    "recuperar salud",
    "poción",
    "pocion",
    "magia curativa",
    "hechizo de curación",
    "hechizo de curacion",
    "aplicar curación",
    "aplicar curacion",
    "usar poción",
    "usar pocion",
    "dar poción",
    "dar pocion",
    "quiero levantarme",
    "quiero recuperarme",
    "cómo recupero",
    "como recupero",
    "cómo se levanta",
    "como se levanta",
}

# F5.8.2: palabras clave para descanso básico.
# Se activan cuando el usuario menciona descansar, dormir, reposar,
# buscar refugio para descansar, o recuperar fuerzas.
_PALABRAS_DESCANSO = {
    "descansar",
    "descanso",
    "descanso corto",
    "descanso largo",
    "dormir",
    "duerme",
    "pasar la noche",
    "reposar",
    "recuperar fuerzas",
    "buscar refugio para descansar",
    "refugio para descansar",
}

# F5.9.1: palabras clave para exploración básica fuera de combate.
# Se activan cuando el usuario menciona explorar, escuchar, buscar rastros,
# inspeccionar, buscar salida, investigar, avanzar con cuidado, examinar.
_PALABRAS_EXPLORACION = {
    "exploro",
    "explorar",
    "miro alrededor",
    "inspecciono",
    "inspeccionar",
    "busco rastros",
    "busco pistas",
    "busco la salida",
    "busco una salida",
    "buscar salida",
    "buscar una salida",
    "escucho",
    "escuchar",
    "avanzo con cuidado",
    "sigo las huellas",
    "examino el suelo",
    "investigo la zona",
    "reviso la habitación",
    "reviso la sala",
    "qué veo",
    "que veo",
    "qué oigo",
    "que oigo",
    "por dónde puedo salir",
    "por donde puedo salir",
    "encuentro alguna salida",
    "busco salidas",
}

# F5.9.2: palabras clave para tiradas de habilidad en exploración.
# Se activan cuando el usuario menciona acciones con incertidumbre clara:
# forzar puerta, gatear por túnel, subir escalera peligrosa, moverse en silencio,
# investigar mecanismos, buscar trampas, rastrear huellas.
_PALABRAS_EXPLORACION_TIRADA = {
    "fuerzo la puerta",
    "forzar la puerta",
    "forzar puerta",
    "rompo la puerta",
    "romper la puerta",
    "gateo por el túnel",
    "gateo por el tunel",
    "gatear por el túnel",
    "gatear por el tunel",
    "subo la escalera",
    "subir la escalera",
    "escalo la pared",
    "escalar la pared",
    "me muevo en silencio",
    "moverse en silencio",
    "moverme en silencio",
    "me acerco en silencio",
    "me acerco sigilosamente",
    "me aproximo en silencio",
    "me aproximo sigilosamente",
    "voy en silencio hacia",
    "me acerco al túnel en silencio",
    "investigo la pared",
    "investigar la pared",
    "busco trampas",
    "buscar trampas",
    "rastreo las huellas",
    "rastrear las huellas",
    "rastreo los pasos",
    "rastrear los pasos",
    "pruebo la cerradura",
    "probar la cerradura",
    "busco mecanismos",
    "buscar mecanismos",
    "reviso el suelo",
    "revisar el suelo",
    "busco algo oculto",
    "buscar algo oculto",
    "tirada de habilidad",
    "tirada de percepción",
    "tirada de percepcion",
    "tirada de sigilo",
    "tirada de atletismo",
    "tirada de acrobacias",
    "tirada de supervivencia",
    "tirada de investigación",
    "tirada de investigacion",
}

# F5.10.1: palabras clave para transición de escena.
# Se activan cuando el usuario declara movimiento explícito hacia una nueva zona:
# cruzar puerta, entrar en túnel, subir/bajar escalera, avanzar hacia luz,
# tomar pasillo, volver a zona anterior.
_PALABRAS_TRANSICION = {
    "cruzo la puerta",
    "cruzo el umbral",
    "cruzo por la puerta",
    "entro por la puerta",
    "entro en el túnel",
    "entro en el tunel",
    "me meto en el túnel",
    "me meto en el tunel",
    "gateo por el túnel",
    "gateo por el tunel",
    "subo la escalera",
    "subo por la escalera",
    "bajo la escalera",
    "bajo por la escalera",
    "avanzo hacia la luz",
    "voy hacia la luz",
    "avanzo por el pasillo",
    "tomo el pasillo de la izquierda",
    "tomo el pasillo de la derecha",
    "tomo el pasillo izquierdo",
    "tomo el pasillo derecho",
    "vuelvo al sótano",
    "vuelvo al sotano",
    "regreso al sótano",
    "regreso al sotano",
    "vuelvo atrás",
    "regreso atrás",
    # F3-04: verbo exacto 'transiciona' (frase acordada
    # "transiciona si cumple las condiciones de acceso"), necesario para
    # conservar la tool de escena en los negativos acordados. Sin variantes
    # genéricas ('transición'/'transicionar'): sobre-expondrían
    # `escena_transicionar` en mensajes no relacionados.
    "transiciona",
    # F5.10.2: zonas nuevas (cámara sellada, pozo seco, biblioteca derruida) —
    # nombres completos multi-palabra, patrón de precisión de F5.10.1. Sin
    # palabras sueltas (`camara`/`pozo`/`biblioteca`): sobre-expondrían
    # `escena_transicionar` en frases exploratorias puras.
    "camara sellada",
    "pozo seco",
    "biblioteca derruida",
}

# R1-03: palabras clave para la biblioteca de aventuras.
# Frases en contexto, nunca la palabra suelta "aventura" (SPEC §7.3):
# los tres precedentes del repo (F5.8.1b, F6.5.2b, G3) son falsos positivos
# de palabra suelta. Cada elemento es fijo bajo `_sin_acentos(x.lower())`.
_PALABRAS_AVENTURA = {
    "la aventura",
    "esta aventura",
    "nueva aventura",
    "otra aventura",
    "que aventura",
    "que aventuras",
    "aventuras",
    "cargar la aventura",
    "continuar la aventura",
    "pausar la aventura",
    "archivar la aventura",
    "elegir aventura",
    "cual aventura",
}

# R4 (DM-10): reglas deterministas, equipo/comercio, conjuros y progresión.
_PALABRAS_REGLAS = {
    "prueba de habilidad",
    "prueba de atributo",
    "prueba generica",
    "tirada de habilidad",
    "tirada de atributo",
    "tiro de salvacion",
    "salvacion de fuerza",
    "salvacion de destreza",
    "salvacion de constitucion",
    "salvacion de inteligencia",
    "salvacion de sabiduria",
    "salvacion de carisma",
    "prueba de historia",
    "tirada de historia",
    "prueba de naturaleza",
    "tirada de naturaleza",
    "habilidad srd",
    "acrobacias",
    "atletismo",
    "conocimiento arcano",
    "c_arcano",
    "engano",
    "intimidacion",
    "investigacion",
    "juego de manos",
    "medicina",
    "percepcion",
    "perspicacia",
    "persuasion",
    "religion",
    "sigilo",
    "supervivencia",
    "trato con animales",
    "interpretacion",
    "reglas_prueba_habilidad",
    "reglas_salvacion_atributo",
    "reglas_prueba_generica",
}

_PALABRAS_EQUIPO = {
    "comprar",
    "compro",
    "compra",
    "compramos",
    "vender",
    "vendo",
    "vendemos",
    "venta",
    "comerciar",
    "comercio",
    "tienda",
    "oro",
    "monedas de oro",
    "otorgar oro",
    "otorga oro",
    "recompensa de oro",
    "botin de oro",
    "consumible",
    "usar consumible",
    "beber pocion",
    "bebo pocion",
    "bebo una pocion",
    "equipo_comprar",
    "equipo_vender",
    "equipo_otorgar_oro",
    "equipo_usar_consumible",
}

_PALABRAS_CONJUROS = {
    "conjuro",
    "conjuros",
    "hechizo",
    "hechizos",
    "cantrip",
    "cantrips",
    "truco",
    "trucos",
    "hueco de conjuro",
    "huecos de conjuro",
    "huecos diarios",
    "lanzar conjuro",
    "lanzo conjuro",
    "lanza conjuro",
    "lanzar hechizo",
    "lanzo hechizo",
    "lanza hechizo",
    "libro de conjuros",
    "conjuro de escudo",
    "hechizo de escudo",
    "conjuro de luz",
    "hechizo de luz",
    "descarga de fuego",
    "rayo de escarcha",
    "llama sagrada",
    "proyectil magico",
    "manos ardientes",
    "armadura de mago",
    "curar heridas",
    "saeta guiada",
    "bendicion",
    "paso brumoso",
    "inmovilizar persona",
    "restablecimiento menor",
    "bola de fuego",
    "espiritus guardianes",
    "conjuros_listar",
    "conjuros_lanzar",
}

_PALABRAS_PROGRESION = {
    "subir de nivel",
    "subir nivel",
    "subo de nivel",
    "sube de nivel",
    "subida de nivel",
    "siguiente nivel",
    "proximo nivel",
    "progresion",
    "experiencia",
    "puntos de experiencia",
    "cuanta xp",
    "cuanto xp",
    "elegir rasgo",
    "rasgos de clase",
    "rasgo de clase",
    "progresion_estado",
    "progresion_subir_nivel",
}

_PATRON_XP_ISOLADO = re.compile(r"\bxp\b", re.IGNORECASE)

# F6.5.2b: patrones de acción explícita para ficha e inventario.
# Permiten distinguir "lee la ficha de Tyr" (explícito) de "Tyr ataca" (nombre).
# Y "equipa la espada" (explícito) de "ataca con espada" (arma como objeto).

_PATRON_ACCION_FICHA_EXPLICITA = re.compile(
    r"\b(?:lee|leer|leye|actualiza|actualizar|valida|validar|guarda|guardar"
    r"|lista|listar|muestra|mostrar|consulta|consultar"
    r"|ficha|hoja de personaje|características|stats|atributos)\b"
)

_PATRON_ACCION_INVENTARIO_EXPLICITA = re.compile(
    r"\b(?:añade|añadir|quita|quitar|equipa|equipar|desequipa|desequipar"
    r"|inventario|objeto|botín|lootea|looteo|item|recoge|recoger|saca|meter"
    r"|mochila|bolsa|comprueba|busca|tengo|tenemos|consumir|gasto|gasta)\b"
)

# F5.8.3: patrones para distinguir consumible inventariado de curación declarativa.
# "uso una poción de mi inventario" → consumible inventariado.
# "uso una poción de curación sobre Tyr y recupera 4 HP" → curación declarativa.

_PATRON_CONSUMIBLE_INVENTARIADO = re.compile(
    r"\b(?:de mi inventario|de la mochila|de mi bolsa|del inventario"
    r"|consume una|gasto una|gasta una|bebo una|beber una|consumir una"
    r"|usar.*de mi|usar.*de la mochila|usar.*del inventario)\b"
)


def _sin_acentos(texto: str) -> str:
    """Translitera a ASCII quitando diacríticos, para que la detección de
    palabras clave no dependa de que el usuario (o el modelo) escriba los
    acentos correctos."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _compilar_patron(palabras: set[str]) -> re.Pattern[str]:
    normalizadas = sorted({_sin_acentos(p.lower()) for p in palabras}, key=len, reverse=True)
    alternativas = "|".join(re.escape(p) for p in normalizadas)
    return re.compile(rf"\b(?:{alternativas})\b")


_PATRON_FICHA = _compilar_patron(_PALABRAS_FICHA)
_PATRON_INVENTARIO = _compilar_patron(_PALABRAS_INVENTARIO)
_PATRON_COMBATE_GENERAL = _compilar_patron(_PALABRAS_COMBATE_GENERAL)
_PATRON_ATAQUE = _compilar_patron(_PALABRAS_ATAQUE)
_PATRON_INICIATIVA = _compilar_patron(_PALABRAS_INICIATIVA)
_PATRON_REACCION = _compilar_patron(_PALABRAS_REACCION)
_PATRON_MEMORIA = _compilar_patron(_PALABRAS_MEMORIA)
_PATRON_SALVACIONES_MUERTE = _compilar_patron(_PALABRAS_SALVACIONES_MUERTE)
_PATRON_CONSECUENCIA = _compilar_patron(_PALABRAS_CONSECUENCIA)
_PATRON_CURACION = _compilar_patron(_PALABRAS_CURACION)
_PATRON_DESCANSO = _compilar_patron(_PALABRAS_DESCANSO)
_PATRON_EXPLORACION = _compilar_patron(_PALABRAS_EXPLORACION)
_PATRON_EXPLORACION_TIRADA = _compilar_patron(_PALABRAS_EXPLORACION_TIRADA)
_PATRON_TRANSICION = _compilar_patron(_PALABRAS_TRANSICION)
_PATRON_AVENTURA = _compilar_patron(_PALABRAS_AVENTURA)
_PATRON_REGLAS = _compilar_patron(_PALABRAS_REGLAS)
_PATRON_EQUIPO = _compilar_patron(_PALABRAS_EQUIPO)
_PATRON_CONJUROS = _compilar_patron(_PALABRAS_CONJUROS)
_PATRON_PROGRESION = _compilar_patron(_PALABRAS_PROGRESION)

# R3-02 (W6): intención explícita de **crear** un personaje. Exige un verbo de
# creación a distancia corta de "personaje" (o la forma nominal exacta
# "creación de personaje"); nunca la palabra suelta. Así "mi personaje ataca",
# "lee mi personaje" o "el personaje está en la taberna" no encienden la
# categoría. El texto ya está normalizado (`_sin_acentos` + `lower`).
_PATRON_PERSONAJE = re.compile(
    r"\b(?:crear|crea|creo|creamos|creare|generar|genera|genero|generamos)\b"
    r".{0,40}\bpersonaje\b"
    r"|\bcreacion de personaje\b"
)

# R3-02 (W7): intención explícita de **seleccionar** el personaje activo. Exige verbo de
# selección cerca de `personaje`/`pj_`, o la forma «usa a X como personaje activo».
_PATRON_SELECCION = re.compile(
    r"\b(?:selecciona|seleccionar|elige|elegir|activa|activar)\s+a\s+[a-z0-9_]+"
    r"|\b(?:selecciona|seleccionar|elige|elegir|activa|activar)\b.{0,50}(?:personaje|pj_)"
    r"|\busa a\b.{0,40}\bcomo personaje activo\b"
    r"|\bpersonaje activo\b"
)

# F3-04: intención mecánica explícita sobre condiciones de personaje.
# Conservadora a propósito: verbo de acción + "condición/condiciones" en
# proximidad (o consulta directa), nunca la palabra suelta. El texto ya está
# normalizado por `_sin_acentos` + `lower()` antes de aplicar los patrones.
# G3: el límite se pone en el patrón POSITIVO, no en una blacklist negativa:
# - mutación (aplicar/retirar): exige la forma SINGULAR 'condición', como la
#   operación singular del spec y los nombres API `..._condicion`; la plural
#   ('elimina las condiciones del contrato') no es intención mecánica.
# - consulta: exige además un marcador explícito de personaje/mecánica tras
#   'condición(es)' ('actuales', 'del personaje', ...), para que consultas
#   genéricas ('condiciones climáticas', 'de pago', 'del contrato') no
#   coincidan y caigan al fallback (None) sin exponer TOOLS_CONDICIONES.
# G3 (round 2): el marcador mecánico 'actuales' solo cuenta cuando la frase
# termina ahí (blancos/puntuación hasta el fin del texto); con un calificador
# posterior no mecánico ('... actuales de pago/del contrato') deja de ser una
# consulta de condiciones. Y la forma desnuda 'que condiciones tiene/tienen'
# exige un marcador explícito de personaje ('personaje'/'pj'), conservando el
# positivo exacto '¿Qué condiciones tiene el personaje?'.
_PATRON_FIN_FRASE = r"(?=[\s.,;:!?'\"()\[\]{}<>«»¿¡\-–—…·]*$)"
_PATRON_CONDICIONES_APLICAR = re.compile(
    r"\b(?:aplicar|aplica|aplico|imponer|impon)\b.{0,60}\bcondicion\b"
)
_PATRON_CONDICIONES_RETIRAR = re.compile(
    r"\b(?:retirar|retira|retiro|eliminar|elimina|terminar|termina|quitar|quita)\b"
    r".{0,60}\bcondicion\b"
)
_PATRON_CONDICIONES_CONSULTAR = re.compile(
    r"\b(?:listar|lista|consultar|consulta|muestra|mostrar)\b.{0,60}\bcondicion(?:es)?\b"
    rf"(?:\s+actuales{_PATRON_FIN_FRASE}"
    r"|\s+(?:del personaje|de tu personaje|del pj))"
    r"|\bque condiciones (?:tiene|tienen)\b.{0,30}?\b(?:personaje|pj)\b"
    r"|\bcuales son las condiciones\b"
    rf"(?:\s+actuales{_PATRON_FIN_FRASE}|\s+del personaje)"
)

# G1 (round 2): una petición que cita el nombre API exacto de una tool de
# condiciones (p. ej. "condiciones_aplicar_condicion") no pasa por los
# patrones verbo+condición: el guion bajo es carácter de palabra y rompe la
# intención de los límites '\\b'. Se reconoce cada nombre exacto de
# TOOLS_CONDICIONES como intención explícita de condiciones — sin alias ni
# patrones amplios. Derivado del frozenset para no mantener dos listas.
_PATRON_NOMBRE_API_CONDICIONES = re.compile(
    r"\b(?:" + "|".join(re.escape(n) for n in sorted(TOOLS_CONDICIONES)) + r")\b"
)

# F3-04: contextos negativos acordados — "condiciones" en otro sentido
# (acceso, lugar, acuerdo, estado de un objeto). Ante cualquiera de ellos el
# selector excluye siempre TOOLS_CONDICIONES (veto global con prioridad sobre
# cualquier intención positiva, incluso nombre API exacto).
_PATRON_CONDICIONES_NEGATIVAS = re.compile(
    r"\bcondiciones de acceso\b"
    r"|\bcondiciones del lugar\b"
    r"|\bcondiciones del acuerdo\b"
    r"|\ben que condiciones esta la puerta\b"
)

# G1 / G3 (round 2): detección contextual del falso positivo meteorológico de
# CONSULTA ("lista las condiciones meteorológicas" / "lista la condición
# meteorológica": verbo de consulta + 'condición(es) meteorológica(s)',
# singular/plural). A diferencia de los cuatro contextos negativos anteriores,
# este veto NO es global: solo anula la intención positiva de condiciones, por
# lo que no bloquea mutaciones singulares explícitas ("aplica/elimina la
# condición meteorológica") ni peticiones por nombre API exacto — ambas son
# intención explícita, en línea con las condiciones homebrew arbitrarias.
_PATRON_CONSULTA_METEOROLOGICA = re.compile(
    r"\b(?:listar|lista|consultar|consulta|muestra|mostrar)\b"
    r".{0,60}\bcondicion(?:es)?\s+meteorologica(?:s)?\b"
)


def seleccionar_tools_para_turno(
    mensaje_usuario: str,
    historial: Sequence[str] | None = None,
    estado_opcional: object | None = None,
) -> frozenset[str] | None:
    """Devuelve el conjunto de nombres API de tools relevantes para el turno,
    o `None` si no se reconoce ninguna categoría con señal clara (el
    llamador debe interpretarlo como "ofrecer todas las tools disponibles",
    el comportamiento anterior a F6.2). Excepción G1: en `AgenteDM`, ese
    fallback de `None` expone todas las tools registradas salvo
    `TOOLS_CONDICIONES`, que requieren selección explícita del router.

    `historial` y `estado_opcional` existen para dejar la firma abierta a
    señal adicional de la conversación, pero la versión actual decide solo a
    partir de `mensaje_usuario`: añadir más señal sin evidencia de que haga
    falta sería sobre-ingeniería.
    """
    del estado_opcional  # reservado para señal futura; no usado todavía.
    texto = mensaje_usuario or ""
    if historial:
        texto = " ".join([*historial, texto])
    texto_norm = _sin_acentos(texto.lower())

    coincide_ficha = bool(_PATRON_FICHA.search(texto_norm)) or bool(
        _PATRON_HP_ISOLADO.search(texto_norm)
    )
    coincide_inventario = bool(_PATRON_INVENTARIO.search(texto_norm))
    coincide_combate_general = bool(_PATRON_COMBATE_GENERAL.search(texto_norm))
    coincide_ataque = bool(_PATRON_ATAQUE.search(texto_norm))
    coincide_iniciativa = bool(_PATRON_INICIATIVA.search(texto_norm))
    coincide_reaccion = bool(_PATRON_REACCION.search(texto_norm))
    coincide_memoria = bool(_PATRON_MEMORIA.search(texto_norm))
    coincide_salvaciones_muerte = bool(_PATRON_SALVACIONES_MUERTE.search(texto_norm))
    coincide_consecuencia = bool(_PATRON_CONSECUENCIA.search(texto_norm))
    coincide_curacion = bool(_PATRON_CURACION.search(texto_norm))
    coincide_descanso = bool(_PATRON_DESCANSO.search(texto_norm))
    coincide_exploracion = bool(_PATRON_EXPLORACION.search(texto_norm))
    coincide_exploracion_tirada = bool(_PATRON_EXPLORACION_TIRADA.search(texto_norm))
    coincide_transicion = bool(_PATRON_TRANSICION.search(texto_norm))
    coincide_aventura = bool(_PATRON_AVENTURA.search(texto_norm))
    coincide_reglas = bool(_PATRON_REGLAS.search(texto_norm))
    coincide_equipo = bool(_PATRON_EQUIPO.search(texto_norm))
    coincide_conjuros = bool(_PATRON_CONJUROS.search(texto_norm))
    coincide_progresion = bool(_PATRON_PROGRESION.search(texto_norm)) or bool(
        _PATRON_XP_ISOLADO.search(texto_norm)
    )
    coincide_personaje = bool(_PATRON_PERSONAJE.search(texto_norm))
    coincide_seleccion = bool(_PATRON_SELECCION.search(texto_norm))
    # F3-04: el veto contextual tiene prioridad sobre la intención positiva.
    # Los cuatro contextos negativos acordados son globales; el falso positivo
    # meteorológico (G3 round 2) es solo de consulta y no bloquea mutaciones
    # singulares explícitas ni nombres API exactos.
    condicion_negativa = bool(_PATRON_CONDICIONES_NEGATIVAS.search(texto_norm))
    nombre_api_exacto = bool(_PATRON_NOMBRE_API_CONDICIONES.search(texto_norm))
    consulta_meteorologica = not condicion_negativa and bool(
        _PATRON_CONSULTA_METEOROLOGICA.search(texto_norm)
    )
    intencion_verbo_condiciones = bool(
        _PATRON_CONDICIONES_APLICAR.search(texto_norm)
        or _PATRON_CONDICIONES_RETIRAR.search(texto_norm)
        or _PATRON_CONDICIONES_CONSULTAR.search(texto_norm)
    )
    # G3 (final): el nombre API canónico exacto prevalece sobre el veto de
    # consulta meteorológica (intención explícita, como las condiciones
    # homebrew arbitrarias); los cuatro contextos negativos globales
    # conservan prioridad absoluta.
    coincide_condiciones = not condicion_negativa and (
        nombre_api_exacto or (not consulta_meteorologica and intencion_verbo_condiciones)
    )

    # F6.5.2b: detección de acción explícita para ficha e inventario.
    # "lee la ficha de Tyr" → acción explícita de ficha.
    # "equipa la espada" → acción explícita de inventario.
    # "Tyr ataca con espada" → sin acción explícita de ficha/inventario.
    accion_ficha_explicita = bool(_PATRON_ACCION_FICHA_EXPLICITA.search(texto_norm))
    accion_inventario_explicita = bool(_PATRON_ACCION_INVENTARIO_EXPLICITA.search(texto_norm))

    if not any(
        (
            coincide_ficha,
            coincide_inventario,
            coincide_combate_general,
            coincide_ataque,
            coincide_iniciativa,
            coincide_reaccion,
            coincide_memoria,
            coincide_salvaciones_muerte,
            coincide_consecuencia,
            coincide_curacion,
            coincide_descanso,
            coincide_exploracion,
            coincide_exploracion_tirada,
            coincide_transicion,
            coincide_aventura,
            coincide_reglas,
            coincide_equipo,
            coincide_conjuros,
            coincide_progresion,
            coincide_personaje,
            coincide_seleccion,
            coincide_condiciones,
        )
    ):
        if condicion_negativa or consulta_meteorologica:
            # F3-04: contexto negativo (o falso positivo meteorológico de
            # consulta) sin otra intención reconocida → selección vacía (no
            # None): el agente no debe convertirlo en exposición total de tools.
            return frozenset()
        return None

    seleccion: set[str] = set()

    # F6.5.2b: si hay intención de ataque, no añadir ficha/inventario
    # por palabras ambiguas (nombre de personaje, nombre de arma).
    # Sí añadir si hay acción explícita ("lee la ficha", "equipa el arma").
    if coincide_ficha:
        if coincide_ataque and not accion_ficha_explicita:
            pass  # ataque activo, sin petición explícita de ficha → se omite
        else:
            seleccion |= TOOLS_FICHA
    # R3-02 (W6): la creación explícita expone la familia `personaje.*` aunque
    # el genérico "personaje" también haya añadido `TOOLS_FICHA` (unión).
    if coincide_personaje:
        seleccion |= TOOLS_PERSONAJE
    # R3-02 (W7): la selección explícita expone la familia `personaje.*` (incluye
    # `personaje_seleccionar`); no depende de la mención genérica.
    if coincide_seleccion:
        seleccion |= TOOLS_PERSONAJE
    if coincide_inventario:
        if coincide_ataque and not accion_inventario_explicita:
            pass  # ataque activo, sin petición explícita de inventario → se omite
        elif coincide_curacion and not accion_inventario_explicita:
            # F5.8.1b: curación declarativa ("uso una poción... recupera 4 HP")
            # no debe exponer inventario; el usuario está autorizando curación
            # narrativa, no consultando recursos inventariados.
            pass
        else:
            seleccion |= TOOLS_INVENTARIO
    if coincide_memoria:
        seleccion |= TOOLS_MEMORIA
    if coincide_salvaciones_muerte:
        seleccion |= TOOLS_SALVACIONES_MUERTE
    if coincide_consecuencia:
        seleccion |= TOOLS_CONSECUENCIA
    if coincide_curacion:
        # F5.8.3: distinguir consumible inventariado de curación declarativa.
        # "uso una poción de mi inventario" → consumible (exponer tool de inventario).
        # "uso una poción de curación sobre Tyr y recupera 4 HP" → declarativa.
        coincide_consumible = bool(_PATRON_CONSUMIBLE_INVENTARIADO.search(texto_norm))
        if coincide_consumible:
            seleccion |= TOOLS_CONSUMIBLE_CURACION
        else:
            seleccion |= TOOLS_CURACION
    if coincide_descanso:
        seleccion |= TOOLS_DESCANSO
    if coincide_exploracion:
        seleccion |= TOOLS_EXPLORACION
    if coincide_exploracion_tirada:
        seleccion |= TOOLS_EXPLORACION_TIRADA
    if coincide_transicion:
        seleccion |= TOOLS_TRANSICION
    # R1-03: la biblioteca de aventuras. Rama acumulativa: no toca ninguna de
    # las condiciones existentes; el único cruce relevante es "continuar la
    # aventura" vs _PALABRAS_MEMORIA ("continuar"): los dos conjuntos se suman.
    if coincide_aventura:
        seleccion |= TOOLS_AVENTURA
    if coincide_reglas:
        seleccion |= TOOLS_REGLAS
    if coincide_equipo:
        seleccion |= TOOLS_EQUIPO
    if coincide_conjuros:
        seleccion |= TOOLS_CONJUROS
    if coincide_progresion:
        seleccion |= TOOLS_PROGRESION
    if coincide_condiciones:
        seleccion |= TOOLS_CONDICIONES

    # Las categorías de combate específicas (ataque/iniciativa/reacción) son
    # subconjuntos deliberadamente pequeños: si alguna coincide, no se cae al
    # conjunto completo de las 14 tools de combate ("salvo que sea
    # necesario", según F6.2) aunque también coincidan palabras genéricas de
    # combate (p. ej. "ataca a la rata" coincide con "combate"/"enemigo").
    especifica_combate = coincide_ataque or coincide_iniciativa or coincide_reaccion
    if coincide_ataque:
        seleccion |= TOOLS_ATAQUE
    if coincide_iniciativa:
        seleccion |= TOOLS_INICIATIVA
    if coincide_reaccion:
        seleccion |= TOOLS_REACCION
    if coincide_combate_general and not especifica_combate:
        seleccion |= TOOLS_COMBATE_GENERAL

    return frozenset(seleccion)


def seleccionar_tools_por_fase(
    fase: FaseRouter,
    mensaje_usuario: str,
    *,
    lanza_conjuros: bool = False,
) -> frozenset[str]:
    """Núcleo jugable de la fase (DM-18d) más los extras explícitos del router por palabras.

    El núcleo nunca se recorta por el texto del jugador; las palabras clave solo AÑADEN
    tools fuera del núcleo (p. ej. condiciones, progresión, compra/venta), salvo las
    `TOOLS_RESERVADAS_AL_MOTOR`, que no se exponen en ninguna fase.
    """
    nucleo = TOOLS_FASE_COMBATE if fase is FaseRouter.COMBATE else TOOLS_FASE_EXPLORACION
    if fase is FaseRouter.COMBATE and lanza_conjuros:
        nucleo = nucleo | TOOLS_CONJUROS
    extras = seleccionar_tools_para_turno(mensaje_usuario) or frozenset()
    return (nucleo | extras) - TOOLS_RESERVADAS_AL_MOTOR
