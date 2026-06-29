"""Transición básica de escena (F5.10.1).

Tool mínima para registrar y resolver transiciones de escena cuando el jugador
elige explícitamente una ruta o entra en una nueva zona.

No implementa mapa completo, navegación compleja, encuentros aleatorios,
trampas mecánicas ni daño automático. Solo continuidad mínima.

No cambia HP, no consume inventario, no inicia combate automáticamente.
Registra la transición en la bitácora narrativa.
"""

from __future__ import annotations

import hashlib
from typing import Any

from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.narrativa import crear_entrada
from dm_agent.estado.gestor import ErrorEstado, GestorEstado
from dm_agent.herramientas.base import Herramienta, ResultadoHerramienta
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

# -- Escenas definidas ---------------------------------------------------------

ESCENAS: dict[str, dict[str, Any]] = {
    "sotano": {
        "id": "sotano",
        "nombre": "Sótano",
        "descripcion": (
            "Un sótano húmedo y oscuro, con paredes de piedra y una puerta pesada "
            "que da hacia un pasillo. El aire es denso y el suelo está cubierto de "
            "polvo y escombros."
        ),
        "opciones": [
            "Inspeccionar el sótano con más detalle.",
            "Cruzar la puerta pesada.",
            "Buscar una salida alternativa.",
            "Escuchar si hay algo al otro lado de la puerta.",
        ],
        "riesgos": [
            "El sótano podría contener trampas o criaturas acechando en la oscuridad.",
        ],
    },
    "pasillo_humedo": {
        "id": "pasillo_humedo",
        "nombre": "Pasillo húmedo",
        "descripcion": (
            "Un pasillo de piedra húmeda desciende ligeramente desde la puerta abierta. "
            "El agua gotea de las paredes y el suelo está resbaladizo. Al fondo, una "
            "luz amarillenta ilumina un cruce."
        ),
        "opciones": [
            "Avanzar hacia la luz amarillenta.",
            "Escuchar antes de seguir.",
            "Examinar las paredes húmedas.",
            "Volver al sótano.",
        ],
        "riesgos": [
            "El sonido puede propagarse por el pasillo.",
            "La luz del fondo podría delatar presencia de criaturas.",
        ],
    },
    "tunel_estrecho": {
        "id": "tunel_estrecho",
        "nombre": "Túnel estrecho",
        "descripcion": (
            "Un túnel angosto que apenas permite gatear. Las paredes de piedra están "
            "tan cerca que rozan los hombros. El aire es viciado y el camino es oscuro."
        ),
        "opciones": [
            "Gatear por el túnel con cuidado.",
            "Escuchar si hay algo al otro lado.",
            "Examinar las paredes del túnel.",
            "Retroceder.",
        ],
        "riesgos": [
            "El túnel podría terminar en un abismo o una trampa.",
            "Algo podría estar acechando en la oscuridad del túnel.",
        ],
    },
    "escalera_mohosa": {
        "id": "escalera_mohosa",
        "nombre": "Escalera mohosa",
        "descripcion": (
            "Una escalera de piedra cubierta de moho que conduce hacia arriba. Los "
            "peldaños están resbaladizos y algunos parecen inestables. El aire mejora "
            "ligeramente a medida que se asciende."
        ),
        "opciones": [
            "Subir la escalera con precaución.",
            "Examinar los peldaños antes de subir.",
            "Buscar una ruta alternativa.",
            "Bajar de nuevo.",
        ],
        "riesgos": [
            "Los peldaños mohosos podrían ceder bajo el peso.",
            "La escalera podría conducir a una zona custodiada.",
        ],
    },
    "cruce_iluminado": {
        "id": "cruce_iluminado",
        "nombre": "Cruce iluminado",
        "descripcion": (
            "Un cruce amplio iluminado por una luz amarillenta que parece provenir de "
            "una fuente natural. Tres pasillos convergen aquí: uno hacia la izquierda, "
            "otro hacia la derecha y un tercero que desciende en espiral."
        ),
        "opciones": [
            "Tomar el pasillo de la izquierda.",
            "Tomar el pasillo de la derecha.",
            "Descender por la espiral.",
            "Volver al pasillo húmedo.",
        ],
        "riesgos": [
            "La luz podría atraer criaturas fototrópicas.",
            "Uno de los pasillos podría ser una trampa.",
        ],
    },
}

# -- Aliases de destino --------------------------------------------------------

# Mapeo de frases comunes a IDs de escena canónicos.
ALIAS_DESTINO: dict[str, str] = {
    # Puerta / umbral / luz → pasillo_humedo
    "puerta": "pasillo_humedo",
    "cruzo la puerta": "pasillo_humedo",
    "cruzo el umbral": "pasillo_humedo",
    "umbral": "pasillo_humedo",
    "luz": "pasillo_humedo",
    "avanzo hacia la luz": "pasillo_humedo",
    "voy hacia la luz": "pasillo_humedo",
    "hacia la luz": "pasillo_humedo",
    "pasillo húmedo": "pasillo_humedo",
    "pasillo_humedo": "pasillo_humedo",
    # Cruce / bifurcación → cruce_iluminado
    "cruce": "cruce_iluminado",
    "bifurcación": "cruce_iluminado",
    "cruce_iluminado": "cruce_iluminado",
    "cruce iluminado": "cruce_iluminado",
    # Túnel → tunel_estrecho
    "túnel": "tunel_estrecho",
    "tunel": "tunel_estrecho",
    "túnel estrecho": "tunel_estrecho",
    "tunel_estrecho": "tunel_estrecho",
    "tunel estrecho": "tunel_estrecho",
    "gateo por el túnel": "tunel_estrecho",
    "gateo por el tunel": "tunel_estrecho",
    # Escalera → escalera_mohosa
    "escalera": "escalera_mohosa",
    "escalera mohosa": "escalera_mohosa",
    "escalera_mohosa": "escalera_mohosa",
    "subo la escalera": "escalera_mohosa",
    "bajo la escalera": "escalera_mohosa",
    # Sótano → sotano
    "sótano": "sotano",
    "sotano": "sotano",
    "vuelvo al sótano": "sotano",
    "regreso al sótano": "sotano",
    "vuelvo al sotano": "sotano",
    "regreso al sotano": "sotano",
    # Pasillos
    "pasillo de la izquierda": "cruce_iluminado",
    "pasillo de la derecha": "cruce_iluminado",
    "pasillo izquierdo": "cruce_iluminado",
    "pasillo derecho": "cruce_iluminado",
}

# -- Enfoques válidos ----------------------------------------------------------

ENFOQUES = frozenset({"cauto", "rapido", "sigiloso", "normal"})


def normalizar_destino(destino: str) -> str:
    """Normaliza un destino a su ID canónico usando alias."""
    baja = destino.strip().lower()
    # Coincidencia exacta primero
    if baja in ESCENAS:
        return baja
    # Alias
    if baja in ALIAS_DESTINO:
        return ALIAS_DESTINO[baja]
    # Si no se reconoce, devolver como está (la tool manejará destinos desconocidos)
    return baja


def _seleccionar_escena(destino: str) -> dict[str, Any]:
    """Selecciona la escena para un destino. Si no existe, devuelve una escena genérica."""
    if destino in ESCENAS:
        return ESCENAS[destino]
    # Escena genérica para destinos desconocidos
    nombre = destino.replace("_", " ").title()
    return {
        "id": destino,
        "nombre": nombre,
        "descripcion": f"Una zona desconocida llamada {nombre}. El entorno es incierto.",
        "opciones": [
            "Explorar la zona con cuidado.",
            "Escuchar si hay algo cerca.",
            "Examinar el entorno.",
            "Retroceder.",
        ],
        "riesgos": [
            "La zona es desconocida y podría contener peligros.",
        ],
    }


def _seleccionar_opciones_escena(escena: dict[str, Any], personaje_id: str) -> list[str]:
    """Selecciona opciones de la escena de forma determinista para variedad."""
    opciones = escena.get("opciones", [])
    if not opciones:
        return []
    # Usar hash para selección determinista
    semilla = f"{personaje_id}:{escena['id']}"
    idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(opciones)
    # Rotar opciones para variedad
    return opciones[idx:] + opciones[:idx]


class _ToolTransicionarEscena:
    """Tool: escena.transicionar.

    Registra y resuelve transiciones de escena cuando el jugador elige
    explícitamente una ruta o entra en una nueva zona.

    No cambia HP, no consume inventario, no inicia combate automáticamente.
    Registra la transición en la bitácora narrativa.
    """

    nombre = "escena.transicionar"
    descripcion = (
        "Registra una transición de escena cuando el jugador cruza una puerta, "
        "entra en un túnel, sube/baja una escalera, avanza hacia una luz o toma un pasillo. "
        "No cambia HP, no consume inventario, no inicia combate automáticamente. "
        "Registra la transición en la bitácora narrativa."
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
                "description": "ID del personaje que se traslada.",
            },
            "destino": {
                "type": "string",
                "description": (
                    "Destino de la transición. Puede ser un ID de escena "
                    "(sotano, pasillo_humedo, tunel_estrecho, escalera_mohosa, "
                    "cruce_iluminado) o una descripción natural (puerta, túnel, "
                    "escalera, luz, sótano)."
                ),
            },
            "origen": {
                "type": "string",
                "description": "Escena de origen (opcional, se infiere si no se proporciona).",
            },
            "ruta": {
                "type": "string",
                "description": "Ruta tomada (opcional, ej. 'puerta_pesada', 'escalera').",
            },
            "descripcion": {
                "type": "string",
                "description": "Descripción narrativa de la transición.",
            },
            "enfoque": {
                "type": "string",
                "enum": sorted(ENFOQUES),
                "default": "normal",
                "description": f"Enfoque de la transición. Opciones: {', '.join(sorted(ENFOQUES))}. Default: normal.",
            },
            "cambia_escena": {
                "type": "boolean",
                "default": True,
                "description": "Si la transición cambia la escena activa. Default: true.",
            },
        },
        "required": ["campaña_id", "personaje_id", "destino"],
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
        campaña_id = args.get("campaña_id")
        personaje_id = args.get("personaje_id")
        destino = args.get("destino")
        origen = args.get("origen", "")
        ruta = args.get("ruta", "")
        args.get("descripcion", "")  # aceptado pero no usado en v1
        enfoque = args.get("enfoque", "normal")
        cambia_escena = args.get("cambia_escena", True)

        # Validaciones
        if not campaña_id:
            return ResultadoHerramienta(ok=False, errores=["falta campaña_id"])
        if not personaje_id:
            return ResultadoHerramienta(ok=False, errores=["falta personaje_id"])
        if not destino:
            return ResultadoHerramienta(ok=False, errores=["falta destino"])

        # Normalizar enfoque
        if enfoque not in ENFOQUES:
            enfoque = "normal"

        # Normalizar destino
        destino_normalizado = normalizar_destino(destino)

        # Cargar la ficha para verificar estado vital y obtener nombre
        try:
            ficha: Ficha = self.gestor_estado.cargar_ficha(campaña_id, personaje_id)
        except ErrorEstado:
            nombre = personaje_id
            avisos: list[str] = [
                f"No se encontró ficha para {personaje_id}; transición sin verificación de estado."
            ]
        else:
            nombre = ficha.nombre
            avisos = []
            # Verificar estado vital
            if ficha.hp_actual == 0:
                return ResultadoHerramienta(
                    ok=False,
                    errores=[
                        f"{nombre} está a 0 HP y no puede moverse con normalidad. "
                        "Necesita curación antes de realizar transiciones."
                    ],
                    avisos=[
                        "Usa hp_xp_aplicar_curacion para recuperar HP.",
                        "Si el personaje está estabilizado, usa consecuencia_resolver_caida primero.",
                    ],
                )

        # Obtener escena de destino
        escena = _seleccionar_escena(destino_normalizado)
        opciones = _seleccionar_opciones_escena(escena, personaje_id)

        # Construir resumen
        if not origen:
            origen_display = "la zona actual"
        else:
            origen_escena = _seleccionar_escena(origen)
            origen_display = origen_escena["nombre"]

        if ruta:
            ruta_display = ruta.replace("_", " ")
            resumen = f"{nombre} cruza por {ruta_display} y llega a {escena['nombre']}."
        else:
            resumen = f"{nombre} se traslada a {escena['nombre']}."

        # Construir datos de respuesta
        datos: dict[str, Any] = {
            "ok": True,
            "personaje_id": personaje_id,
            "origen": origen if origen else "zona_actual",
            "destino": destino_normalizado,
            "ruta": ruta if ruta else "",
            "enfoque": enfoque,
            "cambia_escena": cambia_escena,
            "escena": {
                "id": escena["id"],
                "nombre": escena["nombre"],
                "descripcion": escena["descripcion"],
                "estado": "activa",
                "opciones": opciones,
                "riesgos": escena.get("riesgos", []),
            },
            "resumen": resumen,
            "ganchos": opciones[:3],
        }

        # Registrar en bitácora narrativa
        contenido = (
            f"**Transición de escena** ({enfoque})\n\n"
            f"{resumen}\n\n"
            f"**Origen:** {origen_display}\n"
            f"**Destino:** {escena['nombre']}\n"
            f"**Descripción:** {escena['descripcion']}\n\n"
            f"**Opciones:**\n"
            + "\n".join(f"- {o}" for o in opciones)
        )
        if escena.get("riesgos"):
            contenido += "\n\n**Riesgos:**\n" + "\n".join(f"- {r}" for r in escena["riesgos"])

        entrada = crear_entrada(
            campaña_id=campaña_id,
            tipo="transicion_escena",
            contenido=contenido,
            titulo=f"Transición: {nombre} — {origen_display} → {escena['nombre']}",
            tags=["transicion", destino_normalizado, enfoque, personaje_id],
            importancia=3,
            origen="sistema",
        )
        self.gestor_memoria.registrar_entrada(entrada)

        return ResultadoHerramienta(ok=True, datos=datos, avisos=avisos)


def crear_tool_transicionar(
    gestor_memoria: GestorMemoriaNarrativa,
    gestor_estado: GestorEstado,
) -> Herramienta:
    """Crea la tool escena.transicionar."""
    return _ToolTransicionarEscena(gestor_memoria, gestor_estado)
