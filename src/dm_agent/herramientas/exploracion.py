"""Exploración básica fuera de combate (F5.9.1).

Tool determinista que resuelve acciones de exploración: escuchar, buscar
rastros, inspeccionar zona, buscar salida, investigar objetos, moverse con
cautela y explorar direcciones.

No usa LLM, no cambia HP, no consume inventario, no inicia combate
automáticamente, no resuelve trampas complejas ni genera tesoros.
Registra la acción en la bitácora narrativa.
"""

from __future__ import annotations

import hashlib
from typing import Any

from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.estado.gestor import ErrorEstado, GestorEstado
from dm_agent.herramientas.base import Herramienta, ResultadoHerramienta
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

# -- Acciones soportadas -------------------------------------------------------

ACCIONES = frozenset({
    "escuchar",
    "buscar_rastros",
    "inspeccionar_zona",
    "buscar_salida",
    "investigar_objeto",
    "moverse",
    "explorar_direccion",
})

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


def _seleccionar_plantilla(
    accion: str, personaje_id: str, enfoque: str
) -> dict[str, Any]:
    """Selecciona una plantilla determinísticamente según acción, personaje y enfoque."""
    plantillas = PLANTILLAS.get(accion, PLANTILLAS_INSPECCIONAR_ZONA)
    semilla = f"{personaje_id}:{accion}:{enfoque}"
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
                "description": (
                    f"Acción de exploración. Opciones: {', '.join(sorted(ACCIONES))}."
                ),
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
        campaña_id = args.get("campaña_id")
        personaje_id = args.get("personaje_id")
        accion = args.get("accion")

        if not campaña_id or not personaje_id or not accion:
            return ResultadoHerramienta(
                ok=False,
                errores=["campaña_id, personaje_id y accion son obligatorios"],
            )

        # Validar acción
        if accion not in ACCIONES:
            return ResultadoHerramienta(
                ok=False,
                errores=[
                    f"acción no reconocida: {accion!r}. "
                    f"Opciones: {', '.join(sorted(ACCIONES))}"
                ],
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
            ficha: Ficha = self.gestor_estado.cargar_ficha(campaña_id, personaje_id)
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
                return ResultadoHerramienta(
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
            f"**Información nueva:**\n"
            + "\n".join(f"- {i}" for i in nueva_informacion)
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
        self.gestor_memoria.registrar_entrada(entrada)

        return ResultadoHerramienta(ok=True, datos=datos, avisos=avisos)


def crear_tool_exploracion(
    gestor_memoria: GestorMemoriaNarrativa,
    gestor_estado: GestorEstado,
) -> Herramienta:
    """Crea la tool exploracion_resolver_accion."""
    return _ToolResolverExploracion(gestor_memoria, gestor_estado)
