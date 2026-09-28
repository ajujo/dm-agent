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
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {},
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
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {},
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
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {},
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
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {},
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
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {},
    },
    "camara_sellada": {
        "id": "camara_sellada",
        "nombre": "Cámara sellada",
        "descripcion": (
            "Una cámara cerrada tras una puerta de hierro que exige una llave para abrirse. "
            "El aire dentro parece quieto y el suelo está cubierto de polvo."
        ),
        "opciones": [
            "Abrir la puerta con la llave.",
            "Examinar la cerradura antes de intentar nada.",
            "Escuchar si hay algo dentro.",
            "Retroceder.",
        ],
        "riesgos": [
            "La cámara podría contener algo que aguarda en silencio.",
        ],
        "condiciones_de_acceso": [
            {
                "tipo": "objeto",
                "objeto": "llave",
                "descripcion": "La puerta de hierro exige una llave.",
            },
        ],
        "efectos_de_entrada": {"cambia_hp": False, "requiere_llave": True},
    },
    "pozo_seco": {
        "id": "pozo_seco",
        "nombre": "Pozo seco",
        "descripcion": (
            "Un pozo seco y profundo en el suelo de piedra, con una escalera de hierro "
            "que desciende hacia la oscuridad. No hay agua y el fondo no se ve."
        ),
        "opciones": [
            "Descender por la escalera de hierro.",
            "Examinar el brocal del pozo.",
            "Escuchar si algo suena en el fondo.",
            "Alejarse del pozo.",
        ],
        "riesgos": [
            "El descenso puede consumir un tiempo apreciable.",
        ],
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {"cambia_hp": False, "pierde_tiempo": True},
    },
    "biblioteca_derruida": {
        "id": "biblioteca_derruida",
        "nombre": "Biblioteca derruida",
        "descripcion": (
            "Una biblioteca en ruinas con estanterías derruidas y papeles dispersos. "
            "El polvo cubre los volúmenes y el silencio es denso."
        ),
        "opciones": [
            "Revisar las estanterías derruidas.",
            "Examinar los volúmenes dispersos.",
            "Escuchar si hay algo entre las ruinas.",
            "Retroceder.",
        ],
        "riesgos": [
            "Entre las ruinas podría haber algo agazapado.",
        ],
        "condiciones_de_acceso": [
            {
                "tipo": "condicion",
                "condicion": "atado",
                "descripcion": "No se puede entrar estando atado.",
            },
        ],
        "efectos_de_entrada": {"cambia_hp": False, "revela_peligro": True},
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
    # Cámara / pozo / biblioteca
    "camara": "camara_sellada",
    "camara sellada": "camara_sellada",
    "cámara": "camara_sellada",
    "cámara sellada": "camara_sellada",
    "pozo": "pozo_seco",
    "pozo seco": "pozo_seco",
    "biblioteca": "biblioteca_derruida",
    "biblioteca derruida": "biblioteca_derruida",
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
        "condiciones_de_acceso": [],
        "efectos_de_entrada": {},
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


def _evaluar_condiciones_acceso(
    escena: dict[str, Any], ficha: Ficha | None
) -> tuple[list[str], list[str]]:
    """Evalúa condiciones_de_acceso de una escena contra la ficha (read-only).

    Devuelve (errores, avisos). Si ficha es None (no verificable), las condiciones
    no bloquean y solo se reportan como informativas.
    """
    errores: list[str] = []
    avisos: list[str] = []
    for cond in escena.get("condiciones_de_acceso", []):
        tipo = cond.get("tipo")
        if ficha is None:
            avisos.append(cond.get("descripcion", "Condición de acceso no verificada (sin ficha)."))
            continue
        if tipo == "hp":
            if ficha.hp_actual < 1:
                errores.append(cond.get("descripcion", "Se requiere HP mínimo para entrar."))
        elif tipo == "objeto":
            nombre = str(cond.get("objeto", "")).lower()
            tiene = any(nombre in str(item.nombre).lower() for item in ficha.inventario)
            if not tiene:
                errores.append(
                    cond.get("descripcion", f"Falta el objeto requerido: {cond.get('objeto', '')}.")
                )
                avisos.append(
                    f"Usa inventario.listar o inventario.añadir para obtener '{cond.get('objeto', '')}'."
                )
        elif tipo == "condicion":
            nombre = cond.get("condicion", "")
            if nombre in ficha.condiciones:
                errores.append(
                    cond.get("descripcion", f"La condición '{nombre}' impide la entrada.")
                )
                avisos.append(f"Resuelve la condición '{nombre}' antes de transicionar.")
        else:
            avisos.append(cond.get("descripcion", "Condición informativa no verificada."))
    return errores, avisos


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
                    "cruce_iluminado, camara_sellada, pozo_seco, biblioteca_derruida) "
                    "o una descripción natural (puerta, túnel, escalera, luz, sótano)."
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
        resultado, entrada = _calcular_transicionar(self.gestor_estado, args)
        if entrada is not None:
            self.gestor_memoria.registrar_entrada(entrada)
        return resultado


def _resultado_con_entrada(
    **kwargs: Any,
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Helper puro: un resultado de error no produce entrada narrativa."""
    return ResultadoHerramienta(**kwargs), None


def _calcular_transicionar(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO (PLAN; NO escribe) de una tool real (W7)."""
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
        return _resultado_con_entrada(ok=False, errores=["falta campaña_id"])
    if not personaje_id:
        return _resultado_con_entrada(ok=False, errores=["falta personaje_id"])
    if not destino:
        return _resultado_con_entrada(ok=False, errores=["falta destino"])

    # Normalizar enfoque
    if enfoque not in ENFOQUES:
        enfoque = "normal"

    # Normalizar destino
    destino_normalizado = normalizar_destino(destino)

    # Cargar la ficha para verificar estado vital y obtener nombre
    ficha: Ficha | None = None
    ficha_ok = False
    try:
        _cargada = gestor_estado.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstado:
        nombre = personaje_id
        avisos: list[str] = [
            f"No se encontró ficha para {personaje_id}; transición sin verificación de estado."
        ]
    else:
        ficha = _cargada
        ficha_ok = True
        nombre = _cargada.nombre
        # Verificar estado vital
        if _cargada.hp_actual == 0:
            return _resultado_con_entrada(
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
        avisos = []

    # Obtener escena de destino
    escena = _seleccionar_escena(destino_normalizado)
    opciones = _seleccionar_opciones_escena(escena, personaje_id)

    # Evaluar condiciones de acceso (read-only contra la Ficha)
    if ficha_ok:
        cond_errores, cond_avisos = _evaluar_condiciones_acceso(escena, ficha)
        if cond_errores:
            return _resultado_con_entrada(
                ok=False,
                errores=cond_errores,
                avisos=cond_avisos,
            )
        avisos.extend(cond_avisos)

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
            "condiciones_de_acceso": escena.get("condiciones_de_acceso", []),
            "efectos_de_entrada": escena.get("efectos_de_entrada", {}),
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
        f"**Opciones:**\n" + "\n".join(f"- {o}" for o in opciones)
    )
    if escena.get("riesgos"):
        contenido += "\n\n**Riesgos:**\n" + "\n".join(f"- {r}" for r in escena["riesgos"])

    # Narrativa de efectos de entrada (solo en la bitácora, no en el resumen)
    efectos = escena.get("efectos_de_entrada", {})
    if efectos:
        contenido += "\n\n**Efectos de entrada:**\n"
        if efectos.get("requiere_llave"):
            contenido += "- La entrada estaba sellada y exigió una llave.\n"
        if efectos.get("pierde_tiempo"):
            contenido += "- La entrada consume un tiempo apreciable.\n"
        if efectos.get("revela_peligro"):
            contenido += "- Algo en la zona parece acechar en silencio.\n"

    entrada = crear_entrada(
        campaña_id=campaña_id,
        tipo="transicion_escena",
        contenido=contenido,
        titulo=f"Transición: {nombre} — {origen_display} → {escena['nombre']}",
        tags=["transicion", destino_normalizado, enfoque, personaje_id],
        importancia=3,
        origen="sistema",
    )

    return ResultadoHerramienta(ok=True, datos=datos, avisos=avisos), entrada


def planificar_escena(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `escena.transicionar` (W7; no ejecuta APPLY)."""
    resultado, entrada = _calcular_transicionar(gestor_estado, inv.args_canonicos)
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


def crear_planificador_escena(gestor_estado: GestorEstado) -> PlanificadorTool:
    """Devuelve el planificador puro registrable (W7) para `escena.transicionar`."""
    return lambda ctx, inv: planificar_escena(gestor_estado, ctx, inv)


def crear_tool_transicionar(
    gestor_memoria: GestorMemoriaNarrativa,
    gestor_estado: GestorEstado,
) -> Herramienta:
    """Crea la tool escena.transicionar."""
    return _ToolTransicionarEscena(gestor_memoria, gestor_estado)
