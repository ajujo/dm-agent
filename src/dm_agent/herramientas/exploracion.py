"""Exploración fuera de combate (F5.9.1 + F5.9.2).

F5.9.1 — Tool determinista que resuelve acciones de exploración: escuchar,
buscar rastros, inspeccionar zona, buscar salida, investigar objetos, moverse
con cautela y explorar direcciones.

F5.9.2 — Tiradas simples de habilidad (d20 + modificador + competencia vs DC)
para acciones con incertidumbre clara: forzar puerta, gatear por túnel,
subir escalera peligrosa, moverse en silencio, investigar mecanismos.

No usa LLM, no cambia HP, no consume inventario, no inicia combate
automáticamente, no resuelve trampas complejas ni genera tesoros.
Registra la acción en la bitácora narrativa.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.narrativa import EntradaNarrativa, crear_entrada
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.gestor import ErrorEstado, GestorEstado
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    PlanificadorTool,
    PlanInvocacion,
    plan_desde_calculo,
)
from dm_agent.herramientas.base import Herramienta, ResultadoHerramienta
from dm_agent.herramientas.dados import tirar, tirar_desventaja, tirar_ventaja
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.reglas.habilidades import (
    Modo,
    modificador_atributo,
    resolver_prueba_habilidad,
)
from dm_agent.reglas.habilidades import (
    normalizar_habilidad as _normalizar_habilidad_srd,
)

# -- Acciones soportadas -------------------------------------------------------

ACCIONES = frozenset(
    {
        "escuchar",
        "buscar_rastros",
        "inspeccionar_zona",
        "buscar_salida",
        "investigar_objeto",
        "moverse",
        "explorar_direccion",
    }
)

ENFOQUES = frozenset({"cauto", "rapido", "detallado", "sigiloso"})

DIFICULTADES = frozenset({"facil", "normal", "dificil", "desconocida"})

# -- Normalización de acciones -------------------------------------------------

# Mapeo de frases comunes a acciones canónicas.
NORMAS_ACCION: dict[str, str] = {
    "buscar pistas": "buscar_rastros",
    "miro alrededor": "inspeccionar_zona",
    "mirar alrededor": "inspeccionar_zona",
    "escucho": "escuchar",
    "busco la salida": "buscar_salida",
    "avanzo con cuidado": "moverse",
    "sigo las huellas": "buscar_rastros",
    "examino el suelo": "inspeccionar_zona",
    "investigo la zona": "inspeccionar_zona",
    "reviso la habitación": "inspeccionar_zona",
    "reviso la sala": "inspeccionar_zona",
    "qué veo": "inspeccionar_zona",
    "que veo": "inspeccionar_zona",
    "qué oigo": "escuchar",
    "que oigo": "escuchar",
    "por dónde puedo salir": "buscar_salida",
    "por donde puedo salir": "buscar_salida",
}


def normalizar_accion(accion: str) -> str | None:
    """Normaliza una acción a su forma canónica, o devuelve `None` si no es
    reconocida."""
    baja = accion.strip().lower()
    # Coincidencia exacta primero
    if baja in ACCIONES:
        return baja
    # Mapeo de frases comunes
    if baja in NORMAS_ACCION:
        return NORMAS_ACCION[baja]
    return None


# -- Plantillas deterministas por acción --------------------------------------

# Cada acción tiene varias plantillas para variedad. Se seleccionan con un hash
# simple del personaje_id + acción + enfoque para consistencia determinista.

PLANTILLAS_ESCuchar: list[dict[str, Any]] = [
    {
        "resultado": "sonido_lejano",
        "resumen": "{nombre} escucha atentamente y percibe un sonido tenue en la distancia.",
        "nueva_informacion": [
            "Un zumbido bajo proviene de una dirección concreta, como si hubiera una corriente de aire.",
            "El sonido es rítmico, casi como respiración pesada o algo arrastrándose.",
        ],
        "ganchos": [
            "Seguir el sonido con cautela.",
            "Intentar identificar si es mecánico u orgánico.",
            "Escuchar desde otra posición para triangular la fuente.",
        ],
        "riesgos": [
            "El sonido podría pertenecer a algo que no quiere ser encontrado.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "silencio_absoluto",
        "resumen": "{nombre} escucha en silencio, pero solo hay quietud.",
        "nueva_informacion": [
            "El silencio es total, sin corrientes de aire ni sonidos de animales.",
            "La ausencia de ruido sugiere que el lugar está sellado o muy aislado.",
        ],
        "ganchos": [
            "Buscar la fuente del aislamiento acústico.",
            "Inspeccionar la zona en busca de salidas o grietas.",
            "Intentar hacer ruido para provocar una respuesta.",
        ],
        "riesgos": [
            "El silencio podría significar que algo acecha sin hacer ruido.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "ruido_cercano",
        "resumen": "{nombre} escucha y detecta un ruido cercano e inconfundible.",
        "nueva_informacion": [
            "Goteo constante de agua en una dirección cercana.",
            "El eco sugiere una cavidad grande detrás de una pared o puerta.",
        ],
        "ganchos": [
            "Seguir el goteo hasta su fuente.",
            "Investigar la cavidad que produce el eco.",
            "Buscar si el agua marca un camino hacia abajo.",
        ],
        "riesgos": [
            "El agua podría esconder un abismo o una trampa.",
        ],
        "cambia_escena": False,
    },
]

PLANTILLAS_BUSCAR_RASTROS: list[dict[str, Any]] = [
    {
        "resultado": "pista_encontrada",
        "resumen": "{nombre} encuentra huellas recientes que se alejan en una dirección concreta.",
        "nueva_informacion": [
            "Las huellas son frescas, no más de unas horas de antigüedad.",
            "Hay marcas de arrastre junto a las huellas, como si llevaran algo pesado.",
            "El rastro se dirige hacia un túnel lateral o pasaje estrecho.",
        ],
        "ganchos": [
            "Seguir las huellas hacia el túnel lateral.",
            "Examinar las marcas de arrastre para identificar qué llevan.",
            "Buscar otra salida menos peligrosa.",
        ],
        "riesgos": [
            "Los que dejaron las huellas podrían haber ido a buscar refuerzos.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "rastro_antiguo",
        "resumen": "{nombre} encuentra rastros antiguos, cubiertos de polvo.",
        "nueva_informacion": [
            "Huellas viejas que sugieren tráfico regular por esta zona.",
            "Marcas de herramientas en las paredes, como si alguien trabajara aquí hace tiempo.",
            "El polvo indica que nadie ha pasado por aquí en días o semanas.",
        ],
        "ganchos": [
            "Investigar quién trabajaba aquí antes.",
            "Buscar herramientas abandonadas o materiales útiles.",
            "Explorar si las marcas conducen a una zona habitada.",
        ],
        "riesgos": [
            "Los que dejaron las marcas podrían regresar.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "sin_rastro",
        "resumen": "{nombre} busca rastros pero no encuentra nada concluyente.",
        "nueva_informacion": [
            "El suelo está demasiado uniforme o limpio para dejar marcas visibles.",
            "Si alguien pasó por aquí, lo hizo con cuidado de no dejar rastro.",
        ],
        "ganchos": [
            "Inspeccionar la zona en busca de otras pistas.",
            "Buscar salidas o cambios en la estructura del lugar.",
            "Escuchar atentamente para detectar movimiento.",
        ],
        "riesgos": [
            "La ausencia de rastros podría significar que algo limpio el área deliberadamente.",
        ],
        "cambia_escena": False,
    },
]

PLANTILLAS_INSPECCIONAR_ZONA: list[dict[str, Any]] = [
    {
        "resultado": "detalle_importante",
        "resumen": "{nombre} inspecciona la zona y nota un detalle que pasa desapercibido.",
        "nueva_informacion": [
            "Una grieta en la pared revela una cavidad pequeña con restos de algo orgánico.",
            "Las paredes muestran marcas de fuego reciente, como si alguien usara antorchas hace poco.",
            "El suelo tiene un patrón irregular que sugiere una losa móvil o un pasadizo oculto.",
        ],
        "ganchos": [
            "Investigar la grieta en la pared con más detalle.",
            "Buscar la fuente del fuego reciente.",
            "Intentar activar la losa sospechosa con precaución.",
        ],
        "riesgos": [
            "La losa podría activar una trampa si se presiona sin cuidado.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "zona_segura",
        "resumen": "{nombre} inspecciona la zona y parece segura por ahora.",
        "nueva_informacion": [
            "No hay trampas visibles ni señales de peligro inmediato.",
            "El lugar parece abandonado, pero bien conservado.",
            "Hay restos de provisiones viejas, posiblemente comestibles si se revisan.",
        ],
        "ganchos": [
            "Buscar provisiones o recursos útiles.",
            "Explorar las salidas disponibles.",
            "Hacer un descanso breve si la zona es segura.",
        ],
        "riesgos": [],
        "cambia_escena": False,
    },
    {
        "resultado": "senal_peligro",
        "resumen": "{nombre} inspecciona la zona y detecta señales de peligro.",
        "nueva_informacion": [
            "Heces frescas en una esquina, de algo grande y carnívoro.",
            "El olor a humedad y carroña es más fuerte en una dirección.",
            "Las paredes tienen marcas de garras recientes.",
        ],
        "ganchos": [
            "Evitar la zona con heces y buscar otra ruta.",
            "Investigar la fuente del olor con extrema cautela.",
            "Prepararse para un posible encuentro.",
        ],
        "riesgos": [
            "Algo grande y carnívoro habita cerca.",
            "Las marcas de garras sugieren que el peligro es reciente.",
        ],
        "cambia_escena": False,
    },
]

PLANTILLAS_BUSCAR_SALIDA: list[dict[str, Any]] = [
    {
        "resultado": "salida_parcial",
        "resumen": "{nombre} encuentra una posible salida, pero está bloqueada o difícil.",
        "nueva_informacion": [
            "Una puerta pesada bloquea el pasaje principal, pero hay una rendija de luz.",
            "Un túnel estrecho conduce hacia arriba, pero requiere gatear.",
            "Una escalera de piedra conduce a un nivel superior, pero está cubierta de moho.",
        ],
        "ganchos": [
            "Intentar forzar la puerta con cuidado.",
            "Gatear por el túnel estrecho.",
            "Subir la escalera con precaución.",
        ],
        "riesgos": [
            "La puerta podría estar custodiada al otro lado.",
            "El túnel estrecho podría ser una trampa.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "sin_salida_clara",
        "resumen": "{nombre} busca una salida pero no encuentra ninguna obvia.",
        "nueva_informacion": [
            "Las paredes parecen sólidas en todas direcciones.",
            "No hay ventanas ni aberturas visibles.",
            "El lugar parece diseñado para retener a quien entra.",
        ],
        "ganchos": [
            "Buscar pasadizos ocultos o puertas secretas.",
            "Inspeccionar el suelo y el techo con más detalle.",
            "Escuchar si hay corrientes de aire que indiquen una salida.",
        ],
        "riesgos": [
            "Si no hay salida obvia, el lugar podría ser una trampa.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "salida_clara",
        "resumen": "{nombre} encuentra una salida clara y accesible.",
        "nueva_informacion": [
            "Un pasillo ancho conduce hacia la luz, con aire fresco.",
            "Una escalera bien mantenida sube hacia una salida natural.",
            "Una puerta entreabierta revela un corredor iluminado.",
        ],
        "ganchos": [
            "Tomar la salida con precaución.",
            "Explorar el pasillo antes de comprometerse.",
            "Marcar el camino por si hay que regresar.",
        ],
        "riesgos": [
            "La salida podría conducir a un área igualmente peligrosa.",
        ],
        "cambia_escena": False,
    },
]

PLANTILLAS_INVESTIGAR_OBJETO: list[dict[str, Any]] = [
    {
        "resultado": "objeto_util",
        "resumen": "{nombre} investiga el objeto y descubre que es útil.",
        "nueva_informacion": [
            "El objeto parece ser una herramienta abandonada, aún funcional.",
            "Tiene marcas de uso pero está en buen estado.",
            "Podría servir para abrir cerraduras o como arma improvisada.",
        ],
        "ganchos": [
            "Recoger el objeto para usarlo más tarde.",
            "Investigar quién lo dejó aquí.",
            "Buscar otros objetos similares en la zona.",
        ],
        "riesgos": [],
        "cambia_escena": False,
    },
    {
        "resultado": "objeto_sospechoso",
        "resumen": "{nombre} investiga el objeto y nota algo inusual.",
        "nueva_informacion": [
            "El objeto tiene inscripciones extrañas o símbolos desconocidos.",
            "Parece estar encantado o maldito, emitiendo una energía tenue.",
            "Tiene marcas de sangre seca o residuos orgánicos.",
        ],
        "ganchos": [
            "Investigar las inscripciones con más detalle.",
            "Evitar tocar el objeto directamente.",
            "Buscar información sobre los símbolos en otro lugar.",
        ],
        "riesgos": [
            "El objeto podría estar maldito o ser una trampa.",
            "Tocarlo sin precaución podría tener consecuencias.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "objeto_inofensivo",
        "resumen": "{nombre} investiga el objeto y resulta ser inofensivo.",
        "nueva_informacion": [
            "Es un objeto común, sin valor especial ni peligro.",
            "Parece haber sido dejado aquí hace mucho tiempo.",
            "No tiene utilidad inmediata pero podría servir como referencia.",
        ],
        "ganchos": [
            "Continuar explorando la zona.",
            "Buscar otros objetos más interesantes.",
            "Usar el objeto como punto de referencia para orientarse.",
        ],
        "riesgos": [],
        "cambia_escena": False,
    },
]

PLANTILLAS_MOVERSE: list[dict[str, Any]] = [
    {
        "resultado": "avance_seguro",
        "resumen": "{nombre} avanza con cautela por el pasaje sin incidentes.",
        "nueva_informacion": [
            "El pasaje es estrecho pero estable, con paredes de piedra sólida.",
            "La iluminación es tenue pero suficiente para ver el camino.",
            "No hay señales de peligro inmediato en esta sección.",
        ],
        "ganchos": [
            "Continuar avanzando por el pasaje.",
            "Buscar bifurcaciones o puertas a los lados.",
            "Escuchar si hay sonidos al final del pasaje.",
        ],
        "riesgos": [],
        "cambia_escena": False,
    },
    {
        "resultado": "obstaculo",
        "resumen": "{nombre} avanza pero encuentra un obstáculo en el camino.",
        "nueva_informacion": [
            "El pasaje está parcialmente bloqueado por escombros o rocas caídas.",
            "Hay una grieta en el suelo que cruza el camino.",
            "El suelo se vuelve inestable, con piedras sueltas.",
        ],
        "ganchos": [
            "Intentar sortear el obstáculo con cuidado.",
            "Buscar un camino alternativo.",
            "Evaluar si el obstáculo es natural o deliberado.",
        ],
        "riesgos": [
            "Los escombros podrían ser inestables.",
            "La grieta podría ser más profunda de lo que parece.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "nueva_area",
        "resumen": "{nombre} avanza y llega a una nueva área.",
        "nueva_informacion": [
            "El pasaje se abre en una cámara más grande.",
            "Hay múltiples direcciones posibles desde este punto.",
            "La atmósfera cambia, con un olor o temperatura diferente.",
        ],
        "ganchos": [
            "Explorar la cámara con más detalle.",
            "Elegir una dirección y avanzar.",
            "Marcar el camino por si hay que regresar.",
        ],
        "riesgos": [
            "La nueva área podría contener peligros desconocidos.",
        ],
        "cambia_escena": True,
    },
]

PLANTILLAS_EXPLORAR_DIRECCION: list[dict[str, Any]] = [
    {
        "resultado": "descubrimiento",
        "resumen": "{nombre} explora la dirección elegida y hace un descubrimiento.",
        "nueva_informacion": [
            "Un nicho en la pared contiene restos de provisiones.",
            "Una inscripción en la pared describe un aviso o una advertencia.",
            "Un pasaje lateral conduce a una cámara pequeña.",
        ],
        "ganchos": [
            "Investigar el nicho con más detalle.",
            "Leer la inscripción completa.",
            "Explorar la cámara lateral.",
        ],
        "riesgos": [
            "Las provisiones podrían estar envenenadas.",
            "La advertencia podría referirse a algo peligroso.",
        ],
        "cambia_escena": False,
    },
    {
        "resultado": "callejon_sin_salida",
        "resumen": "{nombre} explora la dirección pero llega a un callejón sin salida.",
        "nueva_informacion": [
            "El pasaje termina en una pared sólida.",
            "No hay puertas ni aberturas visibles.",
            "El lugar parece haber sido sellado deliberadamente.",
        ],
        "ganchos": [
            "Regresar por el mismo camino.",
            "Inspeccionar la pared final en busca de secretos.",
            "Buscar otra dirección desde el último cruce.",
        ],
        "riesgos": [],
        "cambia_escena": False,
    },
    {
        "resultado": "encuentro_cercano",
        "resumen": "{nombre} explora y detecta algo moviéndose cerca.",
        "nueva_informacion": [
            "Un sonido de movimiento proviene de una cavidad cercana.",
            "Huellas frescas cruzan el pasaje en dirección opuesta.",
            "El olor a algo vivo y reciente es inconfundible.",
        ],
        "ganchos": [
            "Esconderse y observar con sigilo.",
            "Avanzar con precaución hacia la fuente del movimiento.",
            "Regresar y buscar otro camino.",
        ],
        "riesgos": [
            "El movimiento podría pertenecer a un enemigo.",
            "Avanzar hacia la fuente podría provocar un encuentro.",
        ],
        "cambia_escena": False,
    },
]

# Diccionario de plantillas por acción
PLANTILLAS: dict[str, list[dict[str, Any]]] = {
    "escuchar": PLANTILLAS_ESCuchar,
    "buscar_rastros": PLANTILLAS_BUSCAR_RASTROS,
    "inspeccionar_zona": PLANTILLAS_INSPECCIONAR_ZONA,
    "buscar_salida": PLANTILLAS_BUSCAR_SALIDA,
    "investigar_objeto": PLANTILLAS_INVESTIGAR_OBJETO,
    "moverse": PLANTILLAS_MOVERSE,
    "explorar_direccion": PLANTILLAS_EXPLORAR_DIRECCION,
}


def _seleccionar_plantilla(accion: str, personaje_id: str, enfoque: str) -> dict[str, Any]:
    """Selecciona una plantilla determinísticamente según acción, personaje y enfoque."""
    plantillas = PLANTILLAS.get(accion, PLANTILLAS_INSPECCIONAR_ZONA)
    semilla = f"{personaje_id}:{accion}:{enfoque}"
    idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(plantillas)
    return plantillas[idx]


# -- F5.9.2: Tiradas simples de habilidad --------------------------------------

HABILIDADES = frozenset(
    {"percepcion", "investigacion", "supervivencia", "sigilo", "atletismo", "acrobacias"}
)

HABILIDAD_A_ATRIBUTO: dict[str, str] = {
    "percepcion": "sabiduria",
    "investigacion": "inteligencia",
    "supervivencia": "sabiduria",
    "sigilo": "destreza",
    "acrobacias": "destreza",
    "atletismo": "fuerza",
}

DC_MAP: dict[str, int] = {
    "facil": 10,
    "normal": 15,
    "dificil": 20,
    "muy_dificil": 25,
}

# Aliases de habilidades (normalización de nombres)
_ALIAS_HABILIDAD: dict[str, str] = {
    "percepción": "percepcion",
    "investigación": "investigacion",
    "investigar": "investigacion",
    "acrobacia": "acrobacias",
}

# Plantillas narrativas para resultados de tirada de habilidad (F5.9.2a)
# Estructura: {habilidad: {resultado: [plantillas]}}
# Cada habilidad tiene textos específicos que reflejan su naturaleza.
PLANTILLAS_TIRADA_HABILIDAD: dict[str, dict[str, list[dict[str, Any]]]] = {
    "atletismo": {
        "exito_critico": [
            {
                "resumen": "¡Impresionante! {nombre} logra {accion} con una exhibición de fuerza bruta.",
                "detalles": [
                    "Los músculos de {nombre} se tensan y la resistencia cede sin oposición.",
                    "Fuerza pura y controlado; el resultado supera cualquier expectativa.",
                ],
            },
        ],
        "exito": [
            {
                "resumen": "{nombre} empuja con el hombro, tensando piernas y espalda hasta que la resistencia cede.",
                "detalles": [
                    "Venas marcadas y respiración entrecortada, pero {nombre} lo logra con pura fuerza.",
                    "Cada fibra muscular se esfuerza; la madera cruje pero finalmente cede.",
                ],
            },
        ],
        "fallo": [
            {
                "resumen": "{nombre} empuja con todas sus fuerzas, pero la resistencia no cede.",
                "detalles": [
                    "Los músculos arden y el sudor cae, pero el obstáculo permanece firme.",
                    "{nombre} se queda sin aliento; la fuerza no fue suficiente esta vez.",
                ],
            },
        ],
        "fallo_critico": [
            {
                "resumen": "¡Desastre! {nombre} pierde el apoyo y cae de rodillas con estruendo, delatando su posición.",
                "detalles": [
                    "El esfuerzo se convierte en desastre; {nombre} pierde el equilibrio y cae con ruido, sin sufrir daño mecánico.",
                    "No solo falla, sino que el estruendo atrae la atención de todo lo que haya cerca.",
                ],
            },
        ],
    },
    "sigilo": {
        "exito_critico": [
            {
                "resumen": "¡Impresionante! {nombre} se desliza como una sombra, completamente indetectable.",
                "detalles": [
                    "Cada paso es calculado; ni una piedra suelta traiciona su presencia.",
                    "El silencio es su aliado; {nombre} se mueve como si no existiera.",
                ],
            },
        ],
        "exito": [
            {
                "resumen": "{nombre} avanza conteniendo la respiración, evitando piedras sueltas y apoyando el peso en las zonas más firmes.",
                "detalles": [
                    "Cada paso es medido; {nombre} controla el ritmo de su respiración para no delatar su presencia.",
                    "El peso se distribuye con cuidado; el suelo no cruje bajo sus pies.",
                ],
            },
        ],
        "fallo": [
            {
                "resumen": "{nombre} intenta avanzar en silencio, pero un crujido traiciona su posición.",
                "detalles": [
                    "Una piedra suelta o un paso mal calculado delatan a {nombre}.",
                    "El silencio se rompe; {nombre} se queda inmóvil, esperando que nadie haya oído.",
                ],
            },
        ],
        "fallo_critico": [
            {
                "resumen": "¡Desastre! {nombre} pisa algo que cruja con fuerza, delatando su posición por completo.",
                "detalles": [
                    "Un crujido estruendoso resuena en el silencio; {nombre} se queda paralizado.",
                    "No solo hace ruido, sino que el eco delatara su presencia a kilómetros de distancia.",
                ],
            },
        ],
    },
    "acrobacias": {
        "exito_critico": [
            {
                "resumen": "¡Impresionante! {nombre} se mueve con una agilidad sobrenatural, como si la gravedad no existiera.",
                "detalles": [
                    "Cada movimiento es fluido y preciso; {nombre} parece bailar sobre el obstáculo.",
                    "Equilibrio perfecto y coordinación impecable; el resultado es digno de un artista.",
                ],
            },
        ],
        "exito": [
            {
                "resumen": "{nombre} distribuye el peso con cuidado, tanteando cada apoyo antes de avanzar.",
                "detalles": [
                    "Brazos extendidos y mirada fija, {nombre} encuentra el equilibrio justo para superar el obstáculo.",
                    "Coordinación y reflejos rápidos; cada movimiento es preciso y controlado.",
                ],
            },
        ],
        "fallo": [
            {
                "resumen": "{nombre} pierde el equilibrio al intentar {accion} y se agarra por poco.",
                "detalles": [
                    "Un apoyo cede bajo su peso; {nombre} se recupera a duras penas.",
                    "La coordinación falla en el momento clave; {nombre} se queda colgado, sin avanzar.",
                ],
            },
        ],
        "fallo_critico": [
            {
                "resumen": "¡Desastre! {nombre} calcula mal el apoyo y debe retroceder, perdiendo la oportunidad de avanzar.",
                "detalles": [
                    "Los brazos se agitan en el aire; {nombre} no encuentra ningún apoyo y se ve obligado a retroceder con prisas.",
                    "No solo pierde el avance, sino que el movimiento brusco hace ruido y llama la atención.",
                ],
            },
        ],
    },
    "percepcion": {
        "exito_critico": [
            {
                "resumen": "¡Impresionante! {nombre} capta cada detalle del entorno, desde el más tenue sonido hasta la más leve corriente de aire.",
                "detalles": [
                    "Los sentidos de {nombre} están afilados como cuchillas; nada escapa a su atención.",
                    "Observación extraordinaria; {nombre} percibe lo que otros pasarían por alto.",
                ],
            },
        ],
        "exito": [
            {
                "resumen": "{nombre} se queda inmóvil, filtrando el ruido del entorno y buscando señales fuera de lugar.",
                "detalles": [
                    "Con los sentidos alerta, {nombre} detecta detalles que pasan desapercibidos para la mayoría.",
                    "Escucha con atención y observa cada rincón; la paciencia da sus frutos.",
                ],
            },
        ],
        "fallo": [
            {
                "resumen": "{nombre} escucha y observa con atención, pero no detecta nada fuera de lo común.",
                "detalles": [
                    "El entorno parece normal; {nombre} no logra distinguir ninguna señal oculta.",
                    "Los sentidos están alerta, pero el secreto permanece escondido.",
                ],
            },
        ],
        "fallo_critico": [
            {
                "resumen": "¡Desastre! {nombre} se distrae con un sonido falso y pierde por completo la noción del entorno.",
                "detalles": [
                    "Un eco o una sombra engañan a {nombre}; los sentidos fallan en el momento equivocado.",
                    "No solo pasa por alto la señal, sino que se fija en algo irrelevante y pierde el rastro.",
                ],
            },
        ],
    },
    "investigacion": {
        "exito_critico": [
            {
                "resumen": "¡Impresionante! {nombre} descubre conexiones y detalles que nadie habría imaginado.",
                "detalles": [
                    "La mente analítica de {nombre} encaja las piezas del rompecabezas con precisión quirúrgica.",
                    "Cada detalle examinado revela una nueva pista; la deducción es impecable.",
                ],
            },
        ],
        "exito": [
            {
                "resumen": "{nombre} examina la superficie, las juntas y los pequeños detalles que no encajan a simple vista.",
                "detalles": [
                    "Con paciencia y método, {nombre} descubre patrones ocultos tras una inspección minuciosa.",
                    "Las marcas, los rasguños y las irregularidades cuentan una historia que {nombre} sabe leer.",
                ],
            },
        ],
        "fallo": [
            {
                "resumen": "{nombre} examina con detalle, pero no encuentra nada concluyente.",
                "detalles": [
                    "Las marcas y los detalles parecen aleatorios; {nombre} no logra descifrar el patrón.",
                    "La investigación es minuciosa, pero el secreto permanece oculto tras capas de confusión.",
                ],
            },
        ],
        "fallo_critico": [
            {
                "resumen": "¡Desastre! {nombre} interpreta mal las señales y llega a una conclusión completamente errónea.",
                "detalles": [
                    "Las pistas parecen claras, pero {nombre} las encaja mal; la deducción lleva por mal camino.",
                    "No solo falla, sino que la interpretación equivocada podría tener consecuencias graves.",
                ],
            },
        ],
    },
    "supervivencia": {
        "exito_critico": [
            {
                "resumen": "¡Impresionante! {nombre} lee el terreno como un libro abierto, interpretando cada señal con maestría.",
                "detalles": [
                    "Humedad, olores, marcas y viento; {nombre} combina todas las señales en un cuadro completo.",
                    "La experiencia en el terreno se hace evidente; cada detalle cuenta una historia.",
                ],
            },
        ],
        "exito": [
            {
                "resumen": "{nombre} interpreta marcas, humedad, olor y señales del terreno para deducir qué ocurrió.",
                "detalles": [
                    "Las huellas, la vegetación y el viento cuentan una historia que {nombre} sabe leer.",
                    "Con experiencia y paciencia, {nombre} reconstruye los eventos a partir de las señales naturales.",
                ],
            },
        ],
        "fallo": [
            {
                "resumen": "{nombre} examina el terreno, pero las señales son ambiguas o contradictorias.",
                "detalles": [
                    "Las marcas del terreno son confusas; {nombre} no logra distinguir un patrón claro.",
                    "El viento, la humedad y las huellas se mezclan; la lectura del terreno no da resultados concluyentes.",
                ],
            },
        ],
        "fallo_critico": [
            {
                "resumen": "¡Desastre! {nombre} interpreta mal las señales del terreno y se dirige en la dirección equivocada.",
                "detalles": [
                    "Las marcas parecen claras, pero {nombre} las lee al revés; el rastro lleva por mal camino.",
                    "No solo falla, sino que la interpretación errónea podría alejar a {nombre} de su objetivo.",
                ],
            },
        ],
    },
}


def _normalizar_habilidad(habilidad: str) -> str:
    """Normaliza el nombre de la habilidad delegando en ``reglas.habilidades``."""
    try:
        return _normalizar_habilidad_srd(habilidad)
    except ValueError:
        h = habilidad.lower().strip()
        h = (
            h.replace("á", "a")
            .replace("é", "e")
            .replace("í", "i")
            .replace("ó", "o")
            .replace("ú", "u")
        )
        return _ALIAS_HABILIDAD.get(h, h)


def _calcular_modificador(valor: int) -> int:
    """Calcula el modificador de característica delegando en ``reglas.habilidades``."""
    return modificador_atributo(valor)


def _tirar_d20_con_modificador(
    modificador: int,
    ventaja: bool = False,
    desventaja: bool = False,
    semilla: int | None = None,
) -> dict[str, Any]:
    """Tira 1d20 con modificador y devuelve los resultados."""
    # Construir expresión: 1d20+3, 1d20, 1d20-2
    if modificador >= 0:
        expr = f"1d20+{modificador}" if modificador != 0 else "1d20"
    else:
        expr = f"1d20{modificador}"  # modificador ya es negativo: "1d20-2"

    if ventaja and desventaja:
        # Se cancelan
        r = tirar(expr, semilla=semilla)
    elif ventaja:
        r = tirar_ventaja(expr, semilla=semilla)
    elif desventaja:
        r = tirar_desventaja(expr, semilla=semilla)
    else:
        r = tirar(expr, semilla=semilla)

    dado_base = r.dados[0]
    total = dado_base + modificador

    return {
        "dado_base": dado_base,
        "modificador": modificador,
        "total": total,
        "ventaja": ventaja and not desventaja,
        "desventaja": desventaja and not ventaja,
        "critico": r.critico,
        "pifia": r.pifia,
    }


def _calcular_resultado(tirada: dict[str, Any], dc: int) -> str:
    """Determina el resultado de la tirada según el dado base y el DC."""
    dado_base = tirada["dado_base"]
    total = tirada["total"]

    if dado_base == 20:
        return "exito_critico"
    if dado_base == 1:
        return "fallo_critico"
    if total >= dc:
        return "exito"
    return "fallo"


def _es_competente(ficha: Ficha, habilidad: str) -> bool:
    """Verifica si la ficha es competente en la habilidad."""
    competencias = getattr(ficha, "competencias", None)
    if competencias is None:
        return False
    if isinstance(competencias, list):
        return habilidad in competencias
    if isinstance(competencias, dict):
        return habilidad in competencias
    return False


def _seleccionar_plantilla_tirada(habilidad: str, resultado: str) -> dict[str, Any]:
    """Selecciona una plantilla narrativa específica por habilidad y resultado."""
    habilidad_templates = PLANTILLAS_TIRADA_HABILIDAD.get(
        habilidad, PLANTILLAS_TIRADA_HABILIDAD["atletismo"]
    )
    plantillas = habilidad_templates.get(resultado, habilidad_templates["fallo"])
    semilla = f"{habilidad}:{resultado}"
    idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(plantillas)
    return plantillas[idx]


class _ToolResolverExploracion:
    """Tool: exploracion_resolver_accion.

    Resuelve acciones de exploración fuera de combate de forma determinista.
    No cambia HP, no consume inventario, no inicia combate automáticamente.
    Registra la acción en la bitácora narrativa.
    """

    nombre = "exploracion.resolver_accion"
    descripcion = (
        "Resuelve una acción de exploración fuera de combate: escuchar, buscar_rastros, "
        "inspeccionar_zona, buscar_salida, investigar_objeto, moverse, explorar_direccion. "
        "No cambia HP, no consume inventario, no inicia combate automáticamente. "
        "Registra la acción en la bitácora narrativa."
    )
    schema = {
        "type": "object",
        "properties": {
            "campaña_id": {
                "type": "string",
                "description": "ID de la campaña activa.",
            },
            "personaje_id": {
                "type": "string",
                "description": "ID del personaje que explora.",
            },
            "accion": {
                "type": "string",
                "enum": list(ACCIONES),
                "description": (f"Acción de exploración. Opciones: {', '.join(sorted(ACCIONES))}."),
            },
            "descripcion": {
                "type": "string",
                "description": "Descripción narrativa de la acción del jugador.",
            },
            "enfoque": {
                "type": "string",
                "enum": list(ENFOQUES),
                "default": "cauto",
                "description": (
                    f"Enfoque de la exploración. Opciones: {', '.join(sorted(ENFOQUES))}. "
                    "Default: cauto."
                ),
            },
            "dificultad": {
                "type": "string",
                "enum": list(DIFICULTADES),
                "default": "normal",
                "description": (
                    f"Dificultad del entorno. Opciones: {', '.join(sorted(DIFICULTADES))}. "
                    "Default: normal."
                ),
            },
        },
        "required": ["campaña_id", "personaje_id", "accion"],
    }
    requiere: list[str] = []
    modifica: list[str] = []

    def __init__(
        self,
        gestor_memoria: GestorMemoriaNarrativa,
        gestor_estado: GestorEstado,
    ) -> None:
        self.gestor_memoria = gestor_memoria
        self.gestor_estado = gestor_estado

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entrada = _calcular_resolver_accion(self.gestor_estado, args)
        if entrada is not None:
            self.gestor_memoria.registrar_entrada(entrada)
        return resultado


def _calcular_resolver_accion(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO (PLAN; NO escribe) de una tool real (W7)."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    accion = args.get("accion")

    if not campaña_id or not personaje_id or not accion:
        return _resultado_con_entrada(
            ok=False,
            errores=["campaña_id, personaje_id y accion son obligatorios"],
        )

    # Validar acción
    if accion not in ACCIONES:
        return _resultado_con_entrada(
            ok=False,
            errores=[f"acción no reconocida: {accion!r}. Opciones: {', '.join(sorted(ACCIONES))}"],
        )

    enfoque = args.get("enfoque", "cauto")
    if enfoque not in ENFOQUES:
        enfoque = "cauto"

    dificultad = args.get("dificultad", "normal")
    if dificultad not in DIFICULTADES:
        dificultad = "normal"

    descripcion = args.get("descripcion", "")

    # Cargar la ficha para verificar estado vital
    try:
        ficha: Ficha = gestor_estado.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstado:
        # Si no hay ficha, permitimos la exploración con advertencia
        nombre = personaje_id
        avisos: list[str] = [
            f"No se encontró ficha para {personaje_id}; exploración sin verificación de estado."
        ]
    else:
        nombre = ficha.nombre
        avisos = []
        # Verificar estado vital
        if ficha.hp_actual == 0:
            return _resultado_con_entrada(
                ok=False,
                errores=[
                    f"{nombre} está a 0 HP y no puede explorar con normalidad. "
                    "Necesita curación antes de realizar acciones de exploración."
                ],
                avisos=[
                    "Usa hp_xp_aplicar_curacion para recuperar HP.",
                    "Si el personaje está estabilizado, usa consecuencia_resolver_caida primero.",
                ],
            )

    # Seleccionar plantilla determinísticamente
    plantilla = _seleccionar_plantilla(accion, personaje_id, enfoque)

    # Renderizar plantillas con nombre del personaje
    resumen = plantilla["resumen"].format(nombre=nombre)
    nueva_informacion = list(plantilla["nueva_informacion"])
    ganchos = list(plantilla["ganchos"])
    riesgos = list(plantilla.get("riesgos", []))
    cambia_escena = plantilla.get("cambia_escena", False)
    resultado = plantilla["resultado"]

    # Construir resultado
    datos: dict[str, Any] = {
        "ok": True,
        "personaje_id": personaje_id,
        "accion": accion,
        "enfoque": enfoque,
        "dificultad": dificultad,
        "resultado": resultado,
        "resumen": resumen,
        "nueva_informacion": nueva_informacion,
        "ganchos": ganchos,
        "riesgos": riesgos,
        "cambia_escena": cambia_escena,
    }

    # Registrar en bitácora narrativa
    contenido = (
        f"**Exploración** ({accion}, {enfoque})\n\n"
        f"{descripcion}\n\n"
        f"{resumen}\n\n"
        f"**Información nueva:**\n" + "\n".join(f"- {i}" for i in nueva_informacion)
    )
    if ganchos:
        contenido += "\n\n**Ganchos:**\n" + "\n".join(f"- {g}" for g in ganchos)
    if riesgos:
        contenido += "\n\n**Riesgos:**\n" + "\n".join(f"- {r}" for r in riesgos)

    entrada = crear_entrada(
        campaña_id=campaña_id,
        tipo="exploracion",
        contenido=contenido,
        titulo=f"Exploración: {nombre} — {accion}",
        tags=[accion, enfoque, "exploracion", personaje_id],
        importancia=3,
        origen="sistema",
    )

    return ResultadoHerramienta(ok=True, datos=datos, avisos=avisos), entrada


def planificar_exploracion(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `exploracion.resolver_accion` (W7; no ejecuta APPLY)."""
    resultado, entrada = _calcular_resolver_accion(gestor_estado, inv.args_canonicos)
    return plan_desde_calculo(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=resultado.ok,
        datos=resultado.datos,
        errores=resultado.errores,
        entrada=entrada,
        invocation_id=inv.invocation_id,
    )


def crear_planificador_exploracion(gestor_estado: GestorEstado) -> PlanificadorTool:
    """Devuelve el planificador puro registrable (W7) para `exploracion.resolver_accion`."""
    return lambda ctx, inv: planificar_exploracion(gestor_estado, ctx, inv)


def crear_tool_exploracion(
    gestor_memoria: GestorMemoriaNarrativa,
    gestor_estado: GestorEstado,
) -> Herramienta:
    """Crea la tool exploracion_resolver_accion."""
    return _ToolResolverExploracion(gestor_memoria, gestor_estado)


# -- F5.9.2: Tool de tirada de habilidad --------------------------------------


class _ToolTiradaHabilidad:
    """Tool: exploracion.tirada_habilidad.

    Resuelve tiradas simples de habilidad para exploración: d20 + modificador
    de característica + bonificador de competencia (si aplica) vs DC.

    Soporta 6 habilidades: percepcion, investigacion, supervivencia, sigilo,
    atletismo, acrobacias.

    No cambia HP, no consume inventario, no inicia combate automáticamente.
    Registra el resultado en la bitácora narrativa.
    """

    nombre = "exploracion.tirada_habilidad"
    descripcion = (
        "Resuelve una tirada simple de habilidad para exploración. "
        "Habilidades: percepcion, investigacion, supervivencia, sigilo, atletismo, acrobacias. "
        "Dificultad: facil (DC 10), normal (DC 15), dificil (DC 20), muy_dificil (DC 25). "
        "Soporta ventaja y desventaja. No cambia HP ni consume inventario."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {
                "type": "string",
                "description": "ID de la campaña activa.",
            },
            "personaje_id": {
                "type": "string",
                "description": "ID del personaje que realiza la tirada.",
            },
            "habilidad": {
                "type": "string",
                "enum": [
                    "percepcion",
                    "investigacion",
                    "supervivencia",
                    "sigilo",
                    "atletismo",
                    "acrobacias",
                ],
                "description": (
                    "Habilidad a usar. Aliases soportados: percepción→percepcion, "
                    "investigación→investigacion, investigar→investigacion, acrobacia→acrobacias."
                ),
            },
            "dificultad": {
                "type": "string",
                "enum": ["facil", "normal", "dificil", "muy_dificil"],
                "default": "normal",
                "description": "Dificultad de la prueba (DC: facil=10, normal=15, dificil=20, muy_dificil=25).",
            },
            "ventaja": {
                "type": "boolean",
                "default": False,
                "description": "¿Tiene ventaja? (tira 2d20, toma el mayor).",
            },
            "desventaja": {
                "type": "boolean",
                "default": False,
                "description": "¿Tiene desventaja? (tira 2d20, toma el menor).",
            },
            "accion": {
                "type": "string",
                "description": "Descripción de la acción (ej. 'forzar la puerta', 'buscar trampas').",
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para reproducibilidad.",
            },
        },
        "required": ["campaña_id", "personaje_id", "habilidad", "accion"],
        "additionalProperties": False,
    }
    requiere: list[str] = []
    modifica: list[str] = ["log_eventos"]

    def __init__(
        self,
        gestor_memoria: GestorMemoriaNarrativa,
        gestor_estado: GestorEstado,
    ) -> None:
        self.gestor_memoria = gestor_memoria
        self.gestor_estado = gestor_estado

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, entrada = _calcular_tirada_habilidad(self.gestor_estado, args)
        if entrada is not None:
            self.gestor_memoria.registrar_entrada(entrada)
        return resultado


def _resultado_con_entrada(
    **kwargs: Any,
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Helper puro: un resultado de error no produce entrada narrativa."""
    return ResultadoHerramienta(**kwargs), None


def _calcular_tirada_habilidad(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO (PLAN; NO escribe) de una tool real (W7)."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")
    habilidad = args.get("habilidad")
    dificultad = args.get("dificultad", "normal")
    ventaja = bool(args.get("ventaja", False))
    desventaja = bool(args.get("desventaja", False))
    accion = args.get("accion", "realizar la acción")
    semilla = args.get("semilla")

    # Validaciones
    if not campaña_id:
        return _resultado_con_entrada(ok=False, errores=["falta campaña_id"])
    if not personaje_id:
        return _resultado_con_entrada(ok=False, errores=["falta personaje_id"])
    if not habilidad:
        return _resultado_con_entrada(ok=False, errores=["falta habilidad"])
    if not accion:
        return _resultado_con_entrada(ok=False, errores=["falta accion"])

    # Normalizar habilidad
    habilidad = _normalizar_habilidad(habilidad)
    if habilidad not in HABILIDADES:
        return _resultado_con_entrada(
            ok=False,
            errores=[f"habilidad desconocida: {habilidad!r}. Opciones: {sorted(HABILIDADES)}"],
        )

    # Obtener ficha
    try:
        ficha: Ficha = gestor_estado.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstado as e:
        return _resultado_con_entrada(ok=False, errores=[str(e)])

    # Delegar cálculo mecánico en reglas.habilidades
    tiene_ventaja = ventaja and not desventaja
    tiene_desventaja = desventaja and not ventaja
    if tiene_ventaja:
        modo: Modo = "ventaja"
    elif tiene_desventaja:
        modo = "desventaja"
    else:
        modo = "normal"

    dc = DC_MAP.get(dificultad, 15)
    res_prueba = resolver_prueba_habilidad(
        ficha,
        habilidad,
        dc,
        modo=modo,
        semilla=semilla,
    )

    atributo = res_prueba.atributo
    valor_atributo = getattr(ficha.atributos, atributo)
    mod_atributo = res_prueba.modificador_atributo

    # Compatibilidad con fichas/mocks legacy que usan `competencias`.
    if res_prueba.bonificador_competencia > 0:
        competente = True
        mod_competencia = res_prueba.bonificador_competencia
        total = res_prueba.total
    elif _es_competente(ficha, habilidad):
        competente = True
        mod_competencia = ficha.bonificador_competencia
        total = res_prueba.total + mod_competencia
    else:
        competente = False
        mod_competencia = 0
        total = res_prueba.total

    modificador_total = mod_atributo + mod_competencia
    tirada = {
        "dado_base": res_prueba.tirada_elegida,
        "modificador": modificador_total,
        "total": total,
        "ventaja": tiene_ventaja,
        "desventaja": tiene_desventaja,
        "critico": res_prueba.critico,
        "pifia": res_prueba.pifia,
    }

    # Determinar resultado
    resultado = _calcular_resultado(tirada, dc)

    # Construir datos de respuesta
    datos = {
        "habilidad": habilidad,
        "atributo": atributo,
        "valor_atributo": valor_atributo,
        "mod_atributo": mod_atributo,
        "competente": competente,
        "mod_competencia": mod_competencia,
        "modificador_total": modificador_total,
        "dificultad": dificultad,
        "dc": dc,
        "dado_base": tirada["dado_base"],
        "total": tirada["total"],
        "ventaja": tirada["ventaja"],
        "desventaja": tirada["desventaja"],
        "resultado": resultado,
        "accion": accion,
        "personaje_id": personaje_id,
    }

    # Plantilla narrativa
    plantilla = _seleccionar_plantilla_tirada(habilidad, resultado)
    resumen = plantilla["resumen"].format(nombre=ficha.nombre, accion=accion)
    detalles = [d.format(nombre=ficha.nombre) for d in plantilla["detalles"]]

    datos["resumen"] = resumen
    datos["detalles"] = detalles

    # Registrar en bitácora
    contenido = (
        f"**Tirada de habilidad:** {habilidad} ({atributo})\n\n"
        f"{resumen}\n\n"
        f"**Detalles:**\n"
        + "\n".join(f"- {d}" for d in detalles)
        + f"\n\n**Tirada:** d20={tirada['dado_base']}, mod={modificador_total}, "
        f"total={tirada['total']}, DC={dc}, resultado={resultado}"
    )

    entrada = crear_entrada(
        campaña_id=campaña_id,
        tipo="tirada_habilidad",
        contenido=contenido,
        titulo=f"Tirada de {habilidad}: {ficha.nombre} — {accion}",
        tags=[habilidad, resultado, "exploracion", personaje_id],
        importancia=3,
        origen="sistema",
    )

    return ResultadoHerramienta(ok=True, datos=datos), entrada


def planificar_tirada_habilidad(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `exploracion.tirada_habilidad` (W7; no ejecuta APPLY)."""
    resultado, entrada = _calcular_tirada_habilidad(gestor_estado, inv.args_canonicos)
    return plan_desde_calculo(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=resultado.ok,
        datos=resultado.datos,
        errores=resultado.errores,
        entrada=entrada,
        invocation_id=inv.invocation_id,
    )


def crear_planificador_tirada_habilidad(gestor_estado: GestorEstado) -> PlanificadorTool:
    """Devuelve el planificador puro registrable (W7) para `exploracion.tirada_habilidad`."""
    return lambda ctx, inv: planificar_tirada_habilidad(gestor_estado, ctx, inv)


def crear_tool_tirada_habilidad(
    gestor_memoria: GestorMemoriaNarrativa,
    gestor_estado: GestorEstado,
) -> Herramienta:
    """Crea la tool exploracion.tirada_habilidad."""
    return _ToolTiradaHabilidad(gestor_memoria, gestor_estado)
