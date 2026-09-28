"""Consecuencias narrativas tras caída/estabilización (F5.7b.1).

Tool determinista que genera una consecuencia narrativa estructurada
cuando un personaje queda a 0 HP (caído, estable o moribundo).

No usa LLM, no cura, no mata definitivamente, no toca inventario.
Registra la consecuencia en la bitácora narrativa y en eventos JSONL.
"""

from __future__ import annotations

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
from dm_agent.herramientas.hp_xp import estado_vital as _estado_vital
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

# -- Tipos de consecuencia -----------------------------------------------------

TIPOS_CONSECUENCIA = frozenset(
    {
        "despertar_malherido",
        "captura",
        "rescate_improbable",
        "retirada_enemigos",
        "perdida_tiempo",
        "despertar_en_otro_lugar",
        "amenaza_pendiente",
    }
)

SEVERIDADES = frozenset({"leve", "moderada", "grave"})

# -- Plantillas deterministas por tipo ----------------------------------------

# Cada tipo tiene: resumen, nueva_escena, ganchos, efectos, advertencias
# Los placeholders {nombre} se reemplazan con el nombre del personaje.

PLANTILLAS: dict[str, dict[str, Any]] = {
    "despertar_malherido": {
        "resumen": "{nombre} sobrevive, pero despierta malherido y debilitado.",
        "nueva_escena": "{nombre} despierta entre dolores sordos, el cuerpo agotado pero con vida. El entorno parece haber cambiado ligeramente desde que perdió el conocimiento.",
        "ganchos": [
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
            "Las heridas requieren atención antes de cualquier acción arriesgada.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": False,
            "muerte_definitiva": False,
        },
        "advertencias": [],
    },
    "captura": {
        "resumen": "{nombre} es capturado mientras está inconsciente.",
        "nueva_escena": "{nombre} recupera la consciencia atado y custodiado. Sus captores parecen organizados, pero distraídos por otros asuntos.",
        "ganchos": [
            "{nombre} está prisionero pero sus captores no están en máxima alerta.",
            "La situación permite intentar una fuga o negociación.",
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": False,
            "muerte_definitiva": False,
        },
        "advertencias": [
            "{nombre} está en manos del enemigo, pero no ha muerto.",
        ],
    },
    "rescate_improbable": {
        "resumen": "{nombre} es rescatado por una fuerza inesperada.",
        "nueva_escena": "{nombre} despierta en un lugar seguro, gracias a alguien que lo encontró entre los restos del enfrentamiento. El rescatante tiene sus propios motivos y no parece estar dispuesto a explicarlos.",
        "ganchos": [
            "El rescatante podría ser aliado, mercenario o tener una deuda pendiente.",
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
            "La situación que trajo al rescatante podría tener consecuencias mayores.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": False,
            "muerte_definitiva": False,
        },
        "advertencias": [],
    },
    "retirada_enemigos": {
        "resumen": "{nombre} sobrevive; los enemigos se retiran, dejando un rastro de incertidumbre.",
        "nueva_escena": "{nombre} despierta en el campo de batalla. Los enemigos han desaparecido, pero sus huellas y el silencio que dejaron sugieren que la amenaza no ha terminado.",
        "ganchos": [
            "Los enemigos se retiraron, pero podrían regresar mejor preparados.",
            "El campo de batalla podría contener pistas sobre sus intenciones.",
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": False,
            "muerte_definitiva": False,
        },
        "advertencias": [],
    },
    "perdida_tiempo": {
        "resumen": "{nombre} sobrevive, pero pierde tiempo inconsciente y despierta vulnerable.",
        "nueva_escena": "{nombre} despierta en el suelo frío, estable pero sin fuerzas. Ha pasado tiempo suficiente para que la situación cambie a su alrededor.",
        "ganchos": [
            "Ha pasado tiempo suficiente para que la situación de la zona haya cambiado.",
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
            "Las oportunidades que existían antes de la caída pueden haberse perdido.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": True,
            "muerte_definitiva": False,
        },
        "advertencias": [],
    },
    "despertar_en_otro_lugar": {
        "resumen": "{nombre} despierta en un lugar desconocido, lejos del enfrentamiento.",
        "nueva_escena": "{nombre} recupera la consciencia en un lugar que no reconoce. Alguien o algo lo trasladó mientras estaba inconsciente. Las intenciones de su benefactor son desconocidas.",
        "ganchos": [
            "El lugar desconocido podría ser un refugio, una trampa o algo intermedio.",
            "Quien trasladó a {nombre} podría aparecer en busca de explicaciones.",
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": True,
            "muerte_definitiva": False,
        },
        "advertencias": [
            "{nombre} está en territorio desconocido.",
        ],
    },
    "amenaza_pendiente": {
        "resumen": "{nombre} sobrevive, pero una amenaza mayor se cierne sobre la zona.",
        "nueva_escena": "{nombre} despierta entre los restos del enfrentamiento. Algo más grande acecha en las sombras, algo que espantó a los enemigos originales. La calma actual es solo una pausa.",
        "ganchos": [
            "Una amenaza mayor se acerca o ya está en la zona.",
            "Los enemigos originales huyeron por una razón que podría ser compartida.",
            "{nombre} sigue a 0 HP y necesita curación para actuar con normalidad.",
        ],
        "efectos": {
            "cambia_hp": False,
            "requiere_curacion_para_actuar": True,
            "perdida_tiempo": False,
            "muerte_definitiva": False,
        },
        "advertencias": [
            "Una amenaza mayor acecha en la zona.",
        ],
    },
}

# -- Selección determinista por estado vital -----------------------------------

# Para tipo_preferido="auto", elegir según estado vital.
# El índice se basa en un hash simple del motivo para variedad determinista.

OPCIONES_ESTABLE = [
    "perdida_tiempo",
    "retirada_enemigos",
    "despertar_malherido",
    "amenaza_pendiente",
]

OPCIONES_CAIDO = [
    "amenaza_pendiente",
    "perdida_tiempo",
]

OPCIONES_MORIBUNDO = [
    "captura",
    "rescate_improbable",
    "despertar_en_otro_lugar",
]


def _seleccionar_tipo_auto(estado_vital: str, motivo: str) -> str:
    """Elige un tipo de consecuencia determinísticamente según estado vital.

    Usa un hash simple del motivo para rotar entre opciones del mismo estado,
    dando variedad sin aleatoriedad pura.
    """
    if estado_vital == "estable":
        opciones = OPCIONES_ESTABLE
    elif estado_vital == "moribundo":
        opciones = OPCIONES_MORIBUNDO
    else:
        opciones = OPCIONES_CAIDO

    idx = hash(motivo) % len(opciones)
    return opciones[idx]


def _seleccionar_severidad(estado_vital: str, severidad: str) -> str:
    """Ajusta la severidad según el estado vital si no se especifica."""
    if severidad != "moderada":
        return severidad
    # Auto-ajuste: moribundo → grave, estable → leve
    if estado_vital == "moribundo":
        return "grave"
    if estado_vital == "estable":
        return "leve"
    return "moderada"


class _ToolResolverCaida:
    """Tool: consecuencia_resolver_caida.

    Genera una consecuencia narrativa determinista tras caída/estabilización.
    No cura, no mata, no toca inventario. Registra en bitácora narrativa.
    """

    nombre = "consecuencia.resolver_caida"
    descripcion = (
        "Genera una consecuencia narrativa tras la caída de un personaje a 0 HP. "
        "Elige entre: despertar_malherido, captura, rescate_improbable, "
        "retirada_enemigos, perdida_tiempo, despertar_en_otro_lugar, "
        "amenaza_pendiente. Si tipo_preferido='auto', elige según el estado vital. "
        "No cura al personaje, no lo mata definitivamente, no toca inventario. "
        "Registra la consecuencia en la bitácora narrativa."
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
                "description": "ID del personaje que cayó.",
            },
            "severidad": {
                "type": "string",
                "enum": ["leve", "moderada", "grave"],
                "default": "moderada",
                "description": "Severidad de la consecuencia. Default: moderada.",
            },
            "tipo_preferido": {
                "type": "string",
                "enum": list(TIPOS_CONSECUENCIA) + ["auto"],
                "default": "auto",
                "description": (
                    "Tipo de consecuencia. 'auto' elige según estado vital. "
                    f"Opciones: {', '.join(sorted(TIPOS_CONSECUENCIA))}."
                ),
            },
            "motivo": {
                "type": "string",
                "description": "Breve descripción de por qué cayó el personaje.",
            },
        },
        "required": ["campaña_id", "personaje_id"],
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
        resultado, entrada = _calcular_resolver_caida(self.gestor_estado, args)
        if entrada is not None:
            self.gestor_memoria.registrar_entrada(entrada)
        return resultado


def _resultado_con_entrada(
    **kwargs: Any,
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Helper puro: un resultado de error no produce entrada narrativa."""
    return ResultadoHerramienta(**kwargs), None


def _calcular_resolver_caida(
    gestor_estado: GestorEstado, args: Mapping[str, Any]
) -> tuple[ResultadoHerramienta, EntradaNarrativa | None]:
    """Cálculo PURO de `consecuencia.resolver_caida` (PLAN; NO escribe)."""
    campaña_id = args.get("campaña_id")
    personaje_id = args.get("personaje_id")

    if not campaña_id or not personaje_id:
        return _resultado_con_entrada(
            ok=False,
            errores=["campaña_id y personaje_id son obligatorios"],
        )

    motivo = args.get("motivo", "caída en combate")
    severidad_raw = args.get("severidad", "moderada")
    tipo_preferido = args.get("tipo_preferido", "auto")

    # Validar severidad
    if severidad_raw not in SEVERIDADES:
        return _resultado_con_entrada(
            ok=False,
            errores=[
                f"severidad inválida: {severidad_raw!r}. Opciones: {', '.join(sorted(SEVERIDADES))}"
            ],
        )

    # Validar tipo_preferido
    if tipo_preferido not in TIPOS_CONSECUENCIA and tipo_preferido != "auto":
        return _resultado_con_entrada(
            ok=False,
            errores=[
                f"tipo_preferido inválido: {tipo_preferido!r}. "
                f"Opciones: auto, {', '.join(sorted(TIPOS_CONSECUENCIA))}"
            ],
        )

    # Cargar la ficha para determinar el estado vital real (F5.7b.1a)
    try:
        ficha: Ficha = gestor_estado.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstado as e:
        return _resultado_con_entrada(
            ok=False,
            errores=[f"No se pudo cargar la ficha de {personaje_id}: {e}"],
        )

    # Calcular estado_vital desde la ficha persistida (F5.7b.1a)
    ev_real = _estado_vital(
        ficha.hp_actual,
        ficha.hp_max,
        ficha.salvaciones_muerte_exitos,
        ficha.salvaciones_muerte_fallos,
        ficha.estabilizado,
    )

    # Consultar estado vital del personaje (override solo para tests manuales)
    hp_actual = args.get("hp_actual", ficha.hp_actual)
    estado_vital = args.get("estado_vital", ev_real)
    nombre = args.get("nombre", ficha.nombre)

    # Determinar tipo final
    if tipo_preferido == "auto":
        tipo = _seleccionar_tipo_auto(estado_vital, motivo)
    else:
        tipo = tipo_preferido

    # Ajustar severidad según estado vital si es moderada
    severidad = _seleccionar_severidad(estado_vital, severidad_raw)

    # Obtener plantilla
    plantilla = PLANTILLAS[tipo]

    # Renderizar plantillas con nombre del personaje
    resumen = plantilla["resumen"].format(nombre=nombre)
    nueva_escena = plantilla["nueva_escena"].format(nombre=nombre)
    ganchos = [g.format(nombre=nombre) for g in plantilla["ganchos"]]
    efectos = dict(plantilla["efectos"])
    efectos["hp_actual"] = hp_actual
    advertencias = list(plantilla["advertencias"])

    # Advertencias adicionales según estado vital
    if estado_vital == "caido":
        advertencias.append("El personaje está caído y aún puede requerir salvaciones de muerte.")
    elif estado_vital == "moribundo":
        advertencias.append("El personaje está moribundo (estado crítico). La situación es grave.")

    # Construir resultado
    datos: dict[str, Any] = {
        "ok": True,
        "personaje_id": personaje_id,
        "estado_vital": estado_vital,
        "hp_actual": hp_actual,
        "tipo": tipo,
        "severidad": severidad,
        "resumen": resumen,
        "nueva_escena": nueva_escena,
        "ganchos": ganchos,
        "efectos": efectos,
        "advertencias": advertencias,
    }

    # Registrar en bitácora narrativa
    contenido = (
        f"**Consecuencia de caída** ({tipo}, {severidad})\n\n"
        f"{resumen}\n\n"
        f"**Nueva escena:** {nueva_escena}\n\n"
        f"**Ganchos:**\n" + "\n".join(f"- {g}" for g in ganchos)
    )
    if advertencias:
        contenido += "\n\n**Advertencias:**\n" + "\n".join(f"- {a}" for a in advertencias)

    entrada = crear_entrada(
        campaña_id=campaña_id,
        tipo="consecuencia",
        contenido=contenido,
        titulo=f"Consecuencia: {nombre} — {tipo}",
        tags=[tipo, severidad, "caida", personaje_id],
        importancia=4,
        origen="sistema",
    )

    return ResultadoHerramienta(ok=True, datos=datos), entrada


def planificar_consecuencia(
    gestor_estado: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `consecuencia.resolver_caida` (W7; no ejecuta APPLY)."""
    resultado, entrada = _calcular_resolver_caida(gestor_estado, inv.args_canonicos)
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


def crear_planificador_consecuencia(gestor_estado: GestorEstado) -> PlanificadorTool:
    """Devuelve el planificador puro registrable (W7) para `consecuencia.resolver_caida`."""
    return lambda ctx, inv: planificar_consecuencia(gestor_estado, ctx, inv)


def crear_tool_consecuencia(
    gestor_memoria: GestorMemoriaNarrativa,
    gestor_estado: GestorEstado,
) -> Herramienta:
    """Crea la tool consecuencia_resolver_caida."""
    return _ToolResolverCaida(gestor_memoria, gestor_estado)
