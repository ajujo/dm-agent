"""Transición de escena sobre el guion estructurado (F5.10.1; R2 W5).

Tool mínima para registrar y resolver transiciones de escena cuando el jugador elige
explícitamente una ruta o entra en una nueva zona.

R2 W5: la **autoridad** es el `GuionAventura` estructurado (H1). `ESCENAS`/`ALIAS_DESTINO`
hardcodeados se retiraron; la resolución de destino y la proyección de compatibilidad son
productivas y derivan del guion cargado vía `GestorEstado.cargar_guion` (aventura activa
única). Un destino desconocido **falla cerrado** (P-18, único cambio por autoridad).

No implementa mapa completo, navegación compleja, encuentros aleatorios, trampas mecánicas
ni daño automático. No cambia HP, no consume inventario, no inicia combate
automáticamente. Registra la transición en la bitácora narrativa.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.guion import Escena, GuionAventura, TipoRequisito
from dm_agent.esquemas.guion_validacion import ErrorGuion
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

# -- Enfoques válidos ----------------------------------------------------------

ENFOQUES = frozenset({"cauto", "rapido", "sigiloso", "normal"})


# -- Carga del guion estructurado (autoridad de runtime) -----------------------


def _guion_vigente(gestor_estado: GestorEstado, campaña_id: str) -> GuionAventura | None:
    """Carga el guion de la **única** aventura activa; `None` si no es resoluble.

    Fail-closed: sin aventura activa única o sin guion legible no hay autoridad de script.
    No hay fallback a `ESCENAS`, a la primera aventura ni al mtime.
    """
    try:
        activas = [
            a
            for a in gestor_estado.listar_aventuras(campaña_id)
            if a.estado is AventuraEstado.ACTIVA
        ]
        if len(activas) != 1:
            return None
        return gestor_estado.cargar_guion(campaña_id, activas[0].id)
    except (ErrorEstado, ErrorGuion):
        return None


def _escena_actual_id(gestor_estado: GestorEstado, campaña_id: str) -> str:
    """`M.escena_actual` (pre-W6) o `""` si no hay estado."""
    try:
        return gestor_estado.cargar_estado_partida(campaña_id).escena_actual
    except ErrorEstado:
        return ""


def _escena_por_id(guion: GuionAventura, escena_id: str) -> Escena | None:
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            if escena.id == escena_id:
                return escena
    return None


def _capitulo_de(guion: GuionAventura, escena_id: str) -> str:
    """Capítulo que contiene `escena_id`, o `""` si no se puede resolver (M1.7)."""
    for capitulo in guion.capitulos:
        for escena in capitulo.escenas:
            if escena.id == escena_id:
                return capitulo.id
    return ""


# -- Compatibilidad legacy (§4.7.1) --------------------------------------------


def _rotar_opciones_md5(base: list[str], personaje_id: str, escena_id: str) -> list[str]:
    """Rotación determinista **idéntica** a la legacy (no cambiar el algoritmo)."""
    if not base:
        return []
    semilla = f"{personaje_id}:{escena_id}"
    idx = int(hashlib.md5(semilla.encode()).hexdigest(), 16) % len(base)
    return base[idx:] + base[:idx]


def _proyectar_condiciones_legacy(escena: Escena) -> list[dict[str, str]]:
    """Reconstruye `condiciones_de_acceso` desde `Acceso.cerradura.requisito`."""
    condiciones: list[dict[str, str]] = []
    for acceso in escena.accesos:
        if acceso.cerradura is None:
            continue
        requisito = acceso.cerradura.requisito
        if requisito.tipo is TipoRequisito.OBJETO:
            condiciones.append(
                {
                    "tipo": "objeto",
                    "objeto": requisito.ref.removeprefix("obj:"),
                    "descripcion": requisito.descripcion,
                }
            )
        elif requisito.tipo is TipoRequisito.CONDICION:
            condiciones.append(
                {
                    "tipo": "condicion",
                    "condicion": requisito.ref,
                    "descripcion": requisito.descripcion,
                }
            )
    return condiciones


def proyectar_escena_compatibilidad(escena: Escena, personaje_id: str) -> dict[str, Any]:
    """Reproduce exactamente la forma legacy de `datos["escena"]` (pura, no persistida).

    Separada de `ContextoDM`/`ContextoJugador` (W4): es la proyección de compatibilidad de
    la salida de tool, no una superficie de disclosure.
    """
    opciones = _rotar_opciones_md5(escena.opciones_sugeridas, personaje_id, escena.id)
    return {
        "id": escena.id,
        "nombre": escena.titulo,
        "descripcion": escena.descripcion,
        "estado": "activa",
        "opciones": opciones,
        "riesgos": list(escena.riesgos),
        "condiciones_de_acceso": _proyectar_condiciones_legacy(escena),
        "efectos_de_entrada": escena.efectos_de_entrada.a_dict(),
    }


# -- Resolución de destino (§4.7.2) --------------------------------------------


def resolver_destino(guion: GuionAventura, destino: str, escena_actual_id: str = "") -> str | None:
    """Precedencia exacta: ID exacto → alias global → alias local → `None` (fail closed)."""
    baja = destino.strip().lower()
    if _escena_por_id(guion, baja) is not None:
        return baja
    if baja in guion.aliases_destino:
        return guion.aliases_destino[baja]
    if escena_actual_id:
        escena = _escena_por_id(guion, escena_actual_id)
        if escena is not None:
            for acceso in escena.accesos:
                if baja in {alias.lower() for alias in acceso.alias}:
                    return acceso.destino_escena_id
    return None


# -- Evaluación de requisitos (condiciones de entrada del destino) -------------


def _evaluar_requisitos(escena: Escena, ficha: Ficha) -> tuple[list[str], list[str]]:
    """Evalúa las cerraduras de la escena **destino** contra la ficha (read-only).

    Ruta fijada (L-02): la condición de entrada pertenece a la escena destino y vive en
    `Acceso.cerradura.requisito`. Nunca se evalúa la cerradura de la escena actual.

    Devuelve `(errores, avisos)`. `OBJETO` y `CONDICION` bloquean como en el legacy;
    `ESCENA_VISITADA`/`FLAG` (sin contexto runtime en R2) son informativos.
    """
    errores: list[str] = []
    avisos: list[str] = []
    objetos_por_id = {objeto.id: objeto for objeto in escena.objetos}
    for acceso in escena.accesos:
        if acceso.cerradura is None:
            continue
        requisito = acceso.cerradura.requisito
        if requisito.tipo is TipoRequisito.OBJETO:
            objeto = objetos_por_id.get(requisito.ref)
            nombre = (
                objeto.nombre.lower()
                if objeto is not None
                else requisito.ref.removeprefix("obj:").lower()
            )
            tiene = any(nombre in str(item.nombre).lower() for item in ficha.inventario)
            if not tiene:
                errores.append(
                    requisito.descripcion or f"Falta el objeto requerido: {requisito.ref}."
                )
                avisos.append(f"Usa inventario.listar o inventario.añadir para obtener '{nombre}'.")
        elif requisito.tipo is TipoRequisito.CONDICION:
            if requisito.ref in ficha.condiciones:
                errores.append(
                    requisito.descripcion or f"La condición '{requisito.ref}' impide la entrada."
                )
                avisos.append(f"Resuelve la condición '{requisito.ref}' antes de transicionar.")
        else:
            avisos.append(requisito.descripcion or "Condición informativa no verificada.")
    return errores, avisos


class _ToolTransicionarEscena:
    """Tool: escena.transicionar.

    Registra y resuelve transiciones de escena cuando el jugador elige explícitamente una
    ruta o entra en una nueva zona.

    No cambia HP, no consume inventario, no inicia combate automáticamente. Registra la
    transición en la bitácora narrativa.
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
                    "Destino de la transición. Puede ser un ID de escena del guion "
                    "o una descripción natural presente en el guion (alias global/local)."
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

    # Cargar la ficha para verificar estado vital y obtener nombre
    ficha: Ficha | None = None
    try:
        _cargada = gestor_estado.cargar_ficha(campaña_id, personaje_id)
    except ErrorEstado:
        nombre = personaje_id
        avisos: list[str] = [
            f"No se encontró ficha para {personaje_id}; transición sin verificación de estado."
        ]
    else:
        ficha = _cargada
        nombre = _cargada.nombre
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

    # Autoridad de script: guion de la aventura activa única (fail closed sin él).
    guion = _guion_vigente(gestor_estado, campaña_id)
    if guion is None:
        return _resultado_con_entrada(
            ok=False,
            errores=[
                f"no hay guion estructurado resoluble para la campaña {campaña_id!r}: "
                "se requiere una única aventura activa con guion canónico"
            ],
        )

    escena_actual_id = _escena_actual_id(gestor_estado, campaña_id)
    destino_normalizado = resolver_destino(guion, destino, escena_actual_id=escena_actual_id)
    if destino_normalizado is None:
        return _resultado_con_entrada(
            ok=False,
            errores=[f"destino desconocido: {destino!r} no resuelve a ninguna escena del guion"],
        )
    escena = _escena_por_id(guion, destino_normalizado)
    if escena is None:
        return _resultado_con_entrada(
            ok=False,
            errores=[
                f"destino desconocido: {destino!r} resuelve a {destino_normalizado!r}, "
                "que no es una escena del guion"
            ],
        )

    # Proyección de compatibilidad (forma legacy exacta de datos["escena"]).
    escena_compat = proyectar_escena_compatibilidad(escena, personaje_id)
    opciones = escena_compat["opciones"]

    # Evaluar requisitos de entrada de la ESCENA DESTINO (read-only contra la Ficha).
    if ficha is not None:
        req_errores, req_avisos = _evaluar_requisitos(escena, ficha)
        if req_errores:
            return _resultado_con_entrada(
                ok=False,
                errores=req_errores,
                avisos=req_avisos,
            )
        avisos.extend(req_avisos)

    # Construir resumen
    if not origen:
        origen_display = "la zona actual"
    else:
        escena_origen = _escena_por_id(guion, origen)
        origen_display = escena_origen.titulo if escena_origen is not None else origen

    if ruta:
        ruta_display = ruta.replace("_", " ")
        resumen = f"{nombre} cruza por {ruta_display} y llega a {escena.titulo}."
    else:
        resumen = f"{nombre} se traslada a {escena.titulo}."

    datos: dict[str, Any] = {
        "ok": True,
        "personaje_id": personaje_id,
        "origen": origen if origen else "zona_actual",
        "destino": destino_normalizado,
        "ruta": ruta if ruta else "",
        "enfoque": enfoque,
        "cambia_escena": cambia_escena,
        "escena": escena_compat,
        "resumen": resumen,
        "ganchos": opciones[:3],
    }

    # Registrar en bitácora narrativa
    contenido = (
        f"**Transición de escena** ({enfoque})\n\n"
        f"{resumen}\n\n"
        f"**Origen:** {origen_display}\n"
        f"**Destino:** {escena.titulo}\n"
        f"**Descripción:** {escena.descripcion}\n\n"
        f"**Opciones:**\n" + "\n".join(f"- {o}" for o in opciones)
    )
    if escena.riesgos:
        contenido += "\n\n**Riesgos:**\n" + "\n".join(f"- {r}" for r in escena.riesgos)

    efectos = escena.efectos_de_entrada.a_dict()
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
        titulo=f"Transición: {nombre} — {origen_display} → {escena.titulo}",
        tags=[
            "transicion",
            destino_normalizado,
            enfoque,
            personaje_id,
            _capitulo_de(guion, escena.id),
        ],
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
