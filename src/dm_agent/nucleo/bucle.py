"""REPL mínima y cableado del agente (F2.2).

Mantiene `cli.py` fino: aquí viven el factory del agente, el controlador de la
sesión interactiva y el bucle de lectura/escritura. El bucle recibe `leer`/
`escribir` inyectables para poder testearse sin terminal ni red.

F6.4: además del flujo normal (usuario → LLM → tool calls), el comando
`/tool <nombre_tool_api> <json_argumentos>` ejecuta una tool real
directamente desde el REPL, sin pasar por el LLM. Es una vía de depuración/
recuperación manual para cuando un modelo local no emite una tool call real
aunque la tool esté disponible (ver F6.1-F6.3): el usuario puede forzar la
ejecución él mismo. No se añade al historial conversacional del LLM (no
pasa por `Sesion.registrar_usuario`/`registrar_asistente`).

F6.5-C: `/tool` es potente pero incómodo para operaciones frecuentes (hay
que escribir el JSON entero a mano). `/combate`, `/turno`, `/reacciones`,
`/ficha` y `/estado` son atajos sobre el mismo mecanismo (`dispatch_api`
directo, sin LLM): resuelven `campaña_id`/`combate_id`/`personaje_id` solos
a partir del combate activo de la campaña (mismo origen que el contexto
operativo de F6.5-B), así que no hace falta escribir esos IDs cada vez.
"""

from __future__ import annotations

import importlib
import inspect
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.resolucion_campana import resolver_campaña
from dm_agent.estado.seleccion import ErrorResolucionCampaña, guardar_seleccion_de_campaña
from dm_agent.estado.transicion import (
    GestorTransiciones,
)
from dm_agent.herramientas.aventura import crear_tools_aventura
from dm_agent.herramientas.base import CAPACIDAD_INTERNAL, capacidad_de
from dm_agent.herramientas.combate import crear_tools_combate
from dm_agent.herramientas.condiciones import crear_tools_condiciones
from dm_agent.herramientas.conjuros import crear_tools_conjuros
from dm_agent.herramientas.consecuencia import crear_tool_consecuencia
from dm_agent.herramientas.dados import crear_tool_dados
from dm_agent.herramientas.entidades import crear_tools_entidades
from dm_agent.herramientas.equipo import crear_tools_equipo
from dm_agent.herramientas.escena import crear_tool_transicionar
from dm_agent.herramientas.exploracion import crear_tool_exploracion, crear_tool_tirada_habilidad
from dm_agent.herramientas.ficha import crear_tools_ficha
from dm_agent.herramientas.hp_xp import crear_tools_hp_xp, estado_vital
from dm_agent.herramientas.inventario import crear_tools_inventario
from dm_agent.herramientas.narrativa import crear_tools_narrativa
from dm_agent.herramientas.personaje import crear_tools_personaje
from dm_agent.herramientas.progresion import crear_tools_progresion
from dm_agent.herramientas.registro import HerramientaNoRegistrada, RegistroHerramientas
from dm_agent.herramientas.reglas import crear_tools_reglas
from dm_agent.herramientas.resumen import crear_tools_resumen
from dm_agent.herramientas.sesion import crear_tools_sesion
from dm_agent.herramientas.turno import TurnoConfirmar
from dm_agent.llm.cliente import ClienteLLM, ErrorLLM, ErrorRespuestaLLM, RespuestaLLM
from dm_agent.llm.streaming import ChunkTexto, FinRespuesta, FragmentoToolCall
from dm_agent.memoria.cierre_sesion import CierreSesionNarrativa, ErrorCierre
from dm_agent.memoria.contexto import ConstructorContextoMemoria
from dm_agent.memoria.contexto_guion import ConstructorContextoGuion
from dm_agent.memoria.entidades import GestorEntidadesNarrativas
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.memoria.resumen import ResumidorNarrativo
from dm_agent.nucleo.agente import AgenteDM, _contiene_tool_call_simulada
from dm_agent.nucleo.barrera_stream import BarreraStream
from dm_agent.nucleo.binding_campana import (
    MOTIVO_RECHAZO_IDENTIDAD,
    _es_id_canonico,
    validar_binding_de_despacho,
)
from dm_agent.nucleo.guarda_ataque import TOOLS_ACCION_COMBATE_JUGADOR, ObjetivoAmbiguo
from dm_agent.nucleo.mutaciones import transiciones_de_bucle
from dm_agent.nucleo.runtime_combate import ErrorRuntimeCombate, RuntimeCombate
from dm_agent.nucleo.runtime_escena import RuntimeEscena
from dm_agent.nucleo.turno_durable import ErrorTurnoDurable, TurnoDurable
from dm_agent.persistencia.sesion import ErrorSesionInvalida, Sesion
from dm_agent.prompts import SYSTEM_DM_MINIMO, cargar_prompt

_RAIZ = Path(__file__).resolve().parents[3]
_CONFIG_POR_DEFECTO = _RAIZ / "config"

COMANDOS = {
    "/ayuda": "muestra esta ayuda",
    "/salir": "termina la sesión",
    "/guardar": "fuerza el guardado de la sesión",
    "/continuar": "muestra la sesión activa (id y nº de registros)",
    "/nueva": "crea una sesión nueva",
    "/cerrar": "cierra la sesión: resumen + preparación de la próxima",
    "/debug": "activa/desactiva la traza de depuración",
    "/tool": "ejecuta una tool real sin pasar por el LLM: /tool <nombre_tool_api> <json>",
    "/combate": "estado del combate activo (sin LLM)",
    "/turno": "turno actual del combate activo (sin LLM)",
    "/reacciones": "reacciones del combate activo (sin LLM)",
    "/ficha": "ficha del personaje activo (sin LLM)",
    "/estado": "resumen compacto: ficha, combate, turno, enemigos, reacciones (sin LLM)",
    "/inventario": "oro, objetos equipados y mochila del personaje activo (sin LLM)",
    "/equipo": "alias de /inventario",
}


def _linea_objeto(objeto: dict[str, Any]) -> str:
    cantidad = objeto.get("cantidad", 1)
    nombre = objeto.get("nombre") or objeto.get("id") or "objeto"
    texto = f"{nombre} x{cantidad}" if cantidad and cantidad > 1 else str(nombre)
    detalles = [d for d in (objeto.get("dano"), objeto.get("categoria")) if d]
    return f"  - {texto}" + (f" ({', '.join(str(d) for d in detalles)})" if detalles else "")


def formatear_inventario(ficha: dict[str, Any], personaje_id: str) -> str:
    """Vista legible del inventario: oro, objetos equipados y mochila."""
    nombre = ficha.get("nombre", personaje_id)
    objetos = [o for o in ficha.get("inventario", []) if isinstance(o, dict)]
    equipados = [o for o in objetos if o.get("equipado")]
    mochila = [o for o in objetos if not o.get("equipado")]
    lineas = [f"Inventario de {nombre} ({personaje_id})", f"Oro: {ficha.get('oro', 0)}"]
    lineas.append("Equipado:")
    lineas += [_linea_objeto(o) for o in equipados] or ["  (nada equipado)"]
    lineas.append("Mochila:")
    lineas += [_linea_objeto(o) for o in mochila] or ["  (vacía)"]
    return "\n".join(lineas)


def _habilitar_readline() -> None:
    """Edición de línea (flechas, historial) en el REPL interactivo; no-op sin `readline`."""
    try:
        importlib.import_module("readline")
    except ImportError:
        return


def _invalidar_cache_sesion(obj: Any) -> None:
    """Refresca la vista de `Sesion` tras una escritura por el camino durable.

    El coordinador apenda `S` directamente en disco (W6); la caché en memoria de
    `Sesion` quedaría stale. No toca el estado durable: sólo invalida la lectura.
    """
    sesion = getattr(obj, "sesion", None)
    if sesion is not None:
        sesion.invalidar_cache()


class ErrorComandoTool(ValueError):
    """Línea de `/tool` mal formada (nombre o JSON de argumentos)."""


def parsear_comando_tool(linea: str) -> tuple[str, dict[str, Any]]:
    """Parsea el cuerpo de `/tool <nombre_tool_api> <json_argumentos>` (F6.4).

    `linea` es el texto **después** de `/tool` (puede incluir o no el espacio
    inicial). Lanza `ErrorComandoTool` con un mensaje legible si falta el
    nombre, falta el JSON, o el JSON no decodifica a un objeto."""
    texto = linea.strip()
    if not texto:
        raise ErrorComandoTool("uso: /tool <nombre_tool_api> <json_argumentos>")

    partes = texto.split(maxsplit=1)
    nombre_api = partes[0]
    json_texto = partes[1].strip() if len(partes) > 1 else ""
    if not json_texto:
        raise ErrorComandoTool(
            "faltan los argumentos JSON: /tool <nombre_tool_api> <json_argumentos>"
        )

    try:
        argumentos = json.loads(json_texto)
    except json.JSONDecodeError as e:
        raise ErrorComandoTool(f"JSON de argumentos inválido: {e}") from e
    if not isinstance(argumentos, dict):
        raise ErrorComandoTool('los argumentos deben ser un objeto JSON, p. ej. {"clave": ...}')
    return nombre_api, argumentos


def _texto_ayuda() -> str:
    lineas = ["Comandos disponibles:"]
    lineas += [f"  {cmd:<11} {desc}" for cmd, desc in COMANDOS.items()]
    lineas.append("Cualquier otra cosa que escribas se envía al Director de Juego.")
    return "\n".join(lineas)


def _crear_registro(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    memoria_narrativa: GestorMemoriaNarrativa,
    resumidor: ResumidorNarrativo,
    cierre: CierreSesionNarrativa,
    dir_sesiones: Path,
    entidades_narrativas: GestorEntidadesNarrativas,
    combate: GestorCombateNarrativo,
    transiciones: GestorTransiciones | None = None,
) -> RegistroHerramientas:
    """Registro de tools del bucle.

    `transiciones` es el conmutador que se reparte a las ocho familias que mutan
    estado. Se recibe ya construido y no se crea aquí: lo construye el `AgenteDM`,
    que es quien además lo deja cableado en el `GestorEstado`. Dos conmutadores
    distintos (uno para el gestor, otro para las tools) escribirían pendientes que el
    otro no sabe recuperar.
    """
    registro = RegistroHerramientas()
    registro.registrar(crear_tool_dados())
    for tool in crear_tools_ficha(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_personaje(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_hp_xp(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_inventario(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_condiciones(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_narrativa(memoria_narrativa):
        registro.registrar(tool)
    for tool in crear_tools_resumen(resumidor):
        registro.registrar(tool)
    for tool in crear_tools_sesion(cierre, dir_sesiones):
        registro.registrar(tool)
    for tool in crear_tools_entidades(
        entidades_narrativas, registro_eventos, transiciones=transiciones
    ):
        registro.registrar(tool)
    for tool in crear_tools_combate(combate, registro_eventos, gestor, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_aventura(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    registro.registrar(crear_tool_consecuencia(memoria_narrativa, gestor))
    registro.registrar(crear_tool_exploracion(memoria_narrativa, gestor))
    registro.registrar(crear_tool_tirada_habilidad(memoria_narrativa, gestor))
    registro.registrar(crear_tool_transicionar(memoria_narrativa, gestor))
    for tool in crear_tools_reglas(gestor):
        registro.registrar(tool)
    for tool in crear_tools_equipo(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    for tool in crear_tools_conjuros(
        gestor, registro_eventos, gestor_combate=combate, transiciones=transiciones
    ):
        registro.registrar(tool)
    for tool in crear_tools_progresion(gestor, registro_eventos, transiciones=transiciones):
        registro.registrar(tool)
    if transiciones is not None:
        # NK11.8/I-W13: la ÚNICA tool INTERNAL de R1-05 se registra en W8b, ya con el gate
        # presente (`dispatch_api` EXTERNAL la rechaza y `esquemas_disponibles` la omite).
        # Su USO programático desde el bucle es W9; aquí sólo se registra.
        registro.registrar(TurnoConfirmar(transiciones))
    return registro


def _raiz_storage(proyecto: dict[str, Any], config_dir: Path) -> Path:
    storage = proyecto.get("rutas", {}).get("storage", "./storage")
    raiz = config_dir.resolve().parent
    return (raiz / storage).resolve()


def _dir_sesiones(proyecto: dict[str, Any], config_dir: Path) -> Path:
    return _raiz_storage(proyecto, config_dir) / "sesiones"


_TEXTO_ACTIVIDAD = "… resolviendo acción"


def _acepta_on_actividad(fn: Any) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "on_actividad" in params or any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()
    )


def _soporta_streaming_cliente(cliente: Any) -> bool:
    return callable(getattr(cliente, "chat_stream", None))


def _soporta_streaming_agente(agente: Any) -> bool:
    if not callable(getattr(agente, "responder_stream", None)):
        return False
    cliente = getattr(agente, "cliente", None)
    return not (cliente is not None and not _soporta_streaming_cliente(cliente))


class _AdaptadorClienteStreamDurable:
    """Adapta `ClienteLLM.chat_stream` al contrato `chat()` de `TurnoDurable` con barrera mecánica."""

    def __init__(
        self,
        cliente: Any,
        *,
        on_chunk: Callable[[str], None] | None,
        on_actividad: Callable[[], None] | None = None,
    ) -> None:
        self._cliente = cliente
        self._on_chunk = on_chunk
        self._on_actividad = on_actividad
        self.emitido = False
        self._emitidos_turno: list[str] = []
        self._retener = False

    def __getattr__(self, nombre: str) -> Any:
        return getattr(self._cliente, nombre)

    def retener_texto(self, activo: bool) -> None:
        """DM-18h: mientras falte la mecánica exigida, ningún texto llega al jugador."""
        self._retener = activo

    def _emitir(self, texto: str) -> None:
        if self._on_chunk is not None and texto:
            self._on_chunk(texto)
            self.emitido = True

    def chat(
        self,
        messages: Sequence[Any],
        *,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        stream: bool = False,
    ) -> RespuestaLLM:
        del stream  # El adaptador consume siempre SSE vía `chat_stream`.
        barrera = BarreraStream(
            en_vivo=tools is None,
            es_pseudo_call=_contiene_tool_call_simulada,
            previos=self._emitidos_turno,
        )
        resp: RespuestaLLM | None = None

        for evento in self._cliente.chat_stream(
            messages,
            tools=tools,
            tool_choice=tool_choice,
            temperature=temperature,
            max_tokens=max_tokens,
        ):
            if isinstance(evento, ChunkTexto):
                if not self._retener:
                    self._emitir(barrera.texto(evento.delta))
            elif isinstance(evento, FragmentoToolCall):
                barrera.bloquear()
            elif isinstance(evento, FinRespuesta):
                resp = evento.respuesta

        if barrera.texto_emitido:
            self._emitidos_turno.append(barrera.texto_emitido)

        if resp is None:
            raise ErrorRespuestaLLM("el flujo SSE terminó sin evento FinRespuesta")

        if resp.tiene_tool_calls or resp.finish_reason == "tool_calls":
            if self._on_actividad is not None:
                self._on_actividad()
            return resp

        contenido = resp.content or ""
        if self._retener or not contenido.strip() or _contiene_tool_call_simulada(contenido):
            return resp

        pendientes = barrera.cierre(contenido)
        for pendiente in pendientes:
            self._emitir(pendiente)
        if pendientes:
            self._emitidos_turno.append("".join(pendientes))

        return resp


class SesionInteractiva:
    """Tiene todo lo necesario para procesar turnos y gestionar la sesión."""

    def __init__(
        self,
        *,
        perfil: str | None = None,
        config_dir: Path | None = None,
        debug: bool = False,
        http_client: Any | None = None,
        storage_dir: Path | None = None,
        campaña: str | None = None,
        stream: bool = True,
    ) -> None:
        """`storage_dir` es para tests y campañas fuera del proyecto.

        Sin ese parametro la raiz se deriva de `config_dir` (`_raiz_storage`), o sea
        que cualquier test que quisiera ejercitar el bucle tendria que escribir en
        `./storage` del repo. Se pasa explicitamente en pruebas de reparacion y
        auditoria; en produccion se omite y el comportamiento es el de siempre.

        `campaña` es la campaña **explícita** (`--campaña`), o `None`. No es una segunda
        fuente de verdad: es la entrada del paso 1 del resolver (§5.2). Aquí se resuelve,
        se persiste (solo si ganó la vía explícita) y se fija `self.campaña_id`; el resto
        de la clase consume ese valor (§7, I-R1-04-1).
        """
        self.config_dir = (config_dir or _CONFIG_POR_DEFECTO).resolve()
        proyecto_path = self.config_dir / "proyecto.json"
        try:
            self.proyecto = json.loads(proyecto_path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise ErrorLLM(f"no se encuentra {proyecto_path}") from e

        self.perfil = perfil or self.proyecto.get("perfil_por_defecto", "rapido")
        self.max_iter = int(self.proyecto.get("max_iter_turno", 8))
        self.debug = debug
        self.stream = bool(stream)
        self._http_client = http_client

        # Cliente y registro (desde_config NO hace red; solo valida config).
        self.cliente = ClienteLLM.desde_config(
            self.perfil, config_dir=self.config_dir, http_client=http_client
        )
        raiz_storage = (
            storage_dir
            if storage_dir is not None
            else _raiz_storage(self.proyecto, self.config_dir)
        )
        self.dir_sesiones = (
            storage_dir / "sesiones"
            if storage_dir is not None
            else _dir_sesiones(self.proyecto, self.config_dir)
        )
        self.gestor = GestorEstado(raiz_storage)
        self.registro_eventos = RegistroEventosEstado(raiz_storage)
        self.memoria_narrativa = GestorMemoriaNarrativa(raiz_storage)
        self.entidades_narrativas = GestorEntidadesNarrativas(raiz_storage)
        self.combate = GestorCombateNarrativo(raiz_storage)
        self.resumidor = ResumidorNarrativo(self.cliente, self.memoria_narrativa)
        self.cierre = CierreSesionNarrativa(self.cliente, self.memoria_narrativa)

        # Mutación validada (R0-03). Un solo conmutador para todo el proceso: se
        # cablea como escritor autorizado del gestor y se reparte a las tools.
        # Se construye aquí y no dentro de `_crear_registro` porque `reparar` tiene
        # que poder invocar el MISMO objeto que usaron las tools: si el bucle usara
        # uno y la reparación otro, dos lectores del mismo `transicion_pendiente.json`
        # podrían decidir cosas distintas sobre la misma caída.
        self.transiciones = transiciones_de_bucle(
            self.gestor,
            self.registro_eventos,
            combate_gestor=self.combate,
            entidades_gestor=self.entidades_narrativas,
        )
        self.registro = _crear_registro(
            self.gestor,
            self.registro_eventos,
            self.memoria_narrativa,
            self.resumidor,
            self.cierre,
            self.dir_sesiones,
            self.entidades_narrativas,
            self.combate,
            transiciones=self.transiciones,
        )
        # NK4.8 (W12): el borde productivo construye **siempre** el conmutador y lo
        # reparte **una vez**. La aserción es load-bearing —no decorativa—: si un cambio
        # futuro dejara de pasar `transiciones`, `_crear_registro` no registraría
        # `turno.confirmar` y estas aserciones fallan en el arranque, antes de aceptar un
        # turno, en vez de dejar activo el camino directo (`transiciones=None`) que escribe
        # estado sin `P`. El guard estructural de W12 (`test_auditoria_rutas_mutacion.py`,
        # regla R9) impide además que un módulo de `nucleo/` construya el registro sin él.
        self._verificar_cableado_conmutador()
        self.system_prompt = cargar_prompt(SYSTEM_DM_MINIMO)

        # Memoria narrativa inyectable (F4.3).
        mem_cfg = self.proyecto.get("memoria", {})

        # Resolución de la campaña activa (R1-04 §5.2/§5.4.1, W4). La línea legacy
        # `self.campaña_id = self.proyecto.get("campaña_activa", "campana_demo")` desaparece:
        # el default silencioso se retira aquí (§6.3) y la campaña la decide **el resolver**
        # (único sitio de resolución, §5.2.1), que además persiste la selección cuando ganó la
        # vía explícita. Va después de construir el gestor (lo necesita) y antes de
        # `_reparar_arranque`, que ya consume `self.campaña_id` (§7).
        #
        # D-6: sin explícita, sin persistida y sin legacy, el resolver devuelve `"ninguna"`; el
        # **llamador** es quien convierte ese estado en error accionable (§5.2.1), no el resolver.
        resultado = resolver_campaña(self.gestor, raiz_storage, campaña_explicita=campaña)
        if resultado.via == "ninguna":
            # R1-06 W6: retirado el fallback `campaña_activa`. Sin `--campaña` ni selección
            # persistida no hay autoridad de selección: error accionable, sin default.
            raise ErrorResolucionCampaña(
                "no hay campaña seleccionada: usa `--campaña <id>` para elegir una campaña "
                "registrada (no hay `--campaña` ni selección persistida en "
                "seleccion_campana.json)"
            )
        # §5.4.1 paso 2: solo la vía explícita **persiste**, y solo tras resolver con éxito. Una
        # explícita inválida ya habría levantado en el resolver (paso 1), así que aquí el id es
        # válido por construcción. Si la escritura falla, el arranque **falla** (D-11): no se
        # arranca una sesión que no pudo dejar constancia de la selección.
        if resultado.via == "explicita":
            assert resultado.campaña_id is not None
            try:
                guardar_seleccion_de_campaña(
                    raiz_storage, CampañaSeleccionada(campaña_id=resultado.campaña_id)
                )
            except OSError as e:
                raise ErrorResolucionCampaña(
                    f"no se pudo persistir la selección de campaña {resultado.campaña_id!r}: {e}"
                ) from e
        # `"ninguna"` ya levantó arriba, así que aquí el id está fijado. La anotación `: str` es
        # lo que permite a mypy tratar `self.campaña_id` como no-opcional en los 18 consumidores
        # (todos piden `str`); sin ella, cada lectura posterior sería `str | None`.
        assert resultado.campaña_id is not None
        self.campaña_id: str = resultado.campaña_id
        # Autoridad de campaña del runtime para el binding de despacho (NK11.6/W8b): la
        # fija el borde desde código de confianza, nunca del payload. Los call-sites del
        # bucle que despachan con `ctx=None` quedan así ligados a esta campaña.
        self.registro.campaña_autoridad = self.campaña_id

        # Reparación al arranque (I-4). Una caída entre escribir el estado y appender su
        # evento deja `transicion_pendiente.json`; si nadie lo mira, la campaña queda con
        # un hecho que no está en `eventos.jsonl` y el siguiente arranque lo ignora para
        # siempre. Se repara aquí, con el **mismo** conmutador que van a usar las tools:
        # otro objeto leería el mismo fichero y decidiría sin el estado interno con el que
        # se abrió. Va después de `_crear_registro` y no antes porque la reparación
        # escribe por los escritores del gestor, que ya existen desde que se construyó.
        #
        # El resultado se escribe por stderr y no por el log de sesión: la sesión aún no
        # existe (`self.sesion` se crea por turno), y un hecho recuperado antes de entrar
        # Arranque normativo W11 (NK11.2-bis): R0-03 (escalón 1) + admisión/bootstrap
        # (escalones 2-4) + proyección derivada (escalón 8). El recovery de una `U`
        # pendiente (escalones 4-7) se ejecuta antes del primer trabajo en `TurnoDurable`.
        self._arranque_normativo()
        if mem_cfg.get("inyectar_narrativa", True):
            gestor_entidades = (
                self.entidades_narrativas if mem_cfg.get("inyectar_entidades", True) else None
            )
            self.constructor_memoria: ConstructorContextoMemoria | None = (
                ConstructorContextoMemoria(
                    self.memoria_narrativa,
                    limite_entradas=int(mem_cfg.get("limite_entradas_contexto", 8)),
                    incluir_resumenes=bool(mem_cfg.get("incluir_resumenes", True)),
                    gestor_entidades=gestor_entidades,
                    limite_entidades=int(mem_cfg.get("limite_entidades_contexto", 8)),
                )
            )
        else:
            self.constructor_memoria = None

        self.sesion: Sesion | None = None
        self.agente: AgenteDM | None = None
        self.runtime_escena = RuntimeEscena(self.gestor, self.campaña_id)
        self.runtime_combate = RuntimeCombate(
            campaña_id=self.campaña_id,
            gestor_estado=self.gestor,
            gestor_combate=self.combate,
            despachar_tool=self.ejecutar_tool_runtime,
        )

    # -- Reparación de arranque -------------------------------------------------

    def _verificar_cableado_conmutador(self) -> None:
        """Aserta el cableado único del conmutador en el borde productivo (NK4.8).

        `_crear_registro` sólo registra `turno.confirmar` —la única tool INTERNAL,
        escritor normativo de `M` (NK11.8)— cuando recibe un conmutador no nulo, y lo
        reparte a las familias mutantes (ficha, hp_xp, inventario, condiciones, entidades,
        combate, aventura). Un registro sin esa tool sería un borde
        con el camino directo activo: escribe estado sin `P` y sin recovery. Estas
        aserciones convierten ese cambio en un fallo de arranque (cero REPL) en vez de
        una degradación silenciosa.
        """
        assert self.transiciones is not None, (
            "NK4.8: el borde productivo construyó el registro sin conmutador; el camino "
            "directo (`transiciones=None`) está prohibido en producción"
        )
        assert "turno.confirmar" in self.registro, (
            "NK4.8/NK11.8: el registro productivo no tiene `turno.confirmar`; el "
            "conmutador no se repartió a las factories"
        )
        conmutador_de_la_tool = getattr(
            self.registro.obtener("turno.confirmar"), "_transiciones", None
        )
        assert conmutador_de_la_tool is self.transiciones, (
            "NK4.8: el registro productivo no comparte el conmutador del borde; dos "
            "conmutadores escribirían pendientes que `reparar` no vería"
        )

    def _reparar_arranque(self, campaña_id: str) -> None:
        """Cierra el pendiente de la campaña activa y lo informa por stderr.

        `ausente` (lo normal) no imprime nada: un aviso en cada arranque entrenaría a
        quien lee a ignorar los avisos que sí importan.

        `TransicionPendienteNoResolvible` **no** se captura: un pendiente ilegible no se
        puede interpretar y por tanto no se puede borrar «por si acaso». Que el arranque
        falle con el camino del fichero en el mensaje es el comportamiento pedido (I-4):
        mejor no arrancar con una campaña cuya última mutación no se sabe si se aplicó.
        """
        resultado = self.transiciones.reparar(campaña_id)
        if resultado.estado == "ausente":
            return
        recuperados = ", ".join(resultado.eventos) or "ninguno"
        print(
            f"[reparación] campaña {campaña_id!r}: {resultado.estado} "
            f"(eventos recuperados: {recuperados}; "
            f"referencia: {resultado.referencia})",
            file=sys.stderr,
        )
        for descarte in resultado.descartes:
            print(f"[reparación] pendiente descartado: {descarte}", file=sys.stderr)

    def _arranque_normativo(self) -> None:
        """Precedencia única de arranque W11 (NK11.2-bis), en el borde productivo.

        Escalón 1: R0-03 (`_reparar_arranque`). Escalones 2-4: `admitir_unidad`, que puede
        exigir bootstrap (clase A) o delegar R1-06 (clase B). Escalón 8: reparar la
        proyección `bitacora.md` **sólo** cuando la recuperación ya convergió (sin `U`
        pendiente).

        Para una `U` pendiente (escalones 4-7): con `M` v2 el recovery corre antes del
        primer turno en `TurnoDurable` y la proyección se regenera allí; con `M` ausente,
        un `CONTROL_BOOTSTRAP` interrumpido se recupera aquí mismo (owner único, es quien
        crea `M`) antes de READY, y cualquier otra `U` con `M` ausente es fatal de arranque
        (no se difiere a un camino que exige `M`). Nunca se proyecta desde un estado sin
        reconciliar (NK11.2-bis regla 3).
        """
        from datetime import UTC, datetime

        from dm_agent.estado.commit import ErrorCommit
        from dm_agent.estado.coordinador import ErrorBootstrap, ErrorUnidad
        from dm_agent.nucleo import arranque
        from dm_agent.nucleo.turno_durable import (
            bootstrap_campaña,
            recuperar_bootstrap_campaña,
        )

        self._reparar_arranque(self.campaña_id)
        raiz = self.gestor.raiz
        admision = arranque.admitir_unidad(raiz, self.campaña_id)

        if admision.estado is arranque.EstadoAdmision.BOOTSTRAP_REQUERIDO:
            # Bootstrap POR CAMPAÑA OBJETIVO (NK11.3/SK-8/F-12): la elegibilidad ya la
            # decidió `admitir_unidad` con `es_storage_nuevo_bootstrapeable(campaña_id)`,
            # que evalúa solo el storage/artefactos planificados de ESTA campaña. Otras
            # campañas y otras sesiones del directorio compartido `sesiones/` NO bloquean
            # el bootstrap. Prohibido usar `Sesion.ultima` (mtime global) como proxy de
            # «esta campaña ya tiene sesión»: ese fallback vive en la selección legacy y su
            # retirada global es de R1-06, no de W11.
            try:
                bootstrap_campaña(
                    raiz_storage=raiz,
                    campaña_id=self.campaña_id,
                    registro=self.registro,
                    timestamp=datetime.now(UTC).isoformat(),
                )
            except (ErrorBootstrap, ErrorUnidad, ErrorCommit, OSError) as exc:
                raise ErrorResolucionCampaña(
                    f"no se pudo bootstrapear la campaña {self.campaña_id!r}: {exc}"
                ) from exc
        elif admision.estado is arranque.EstadoAdmision.DELEGADO_R1_06:
            # R1-06 W4 (W4-A1=A): FB-2/`campaña_activa` sigue resolviendo el target (W6 owner),
            # pero la ADMISIÓN del storage resuelto es de W4. El gate corre aquí, dentro del
            # constructor y antes de cualquier `Sesion.crear`/`continuar_ultima`. Sólo un `M`
            # current re-admitido (`READY`) continúa; `MIGRATION_REQUIRED` (clase B/L3 sin
            # campos load-bearing) y el resto de no-admisiones son fatales accionables, con
            # cero escritura de gameplay.
            reconciliacion = arranque.reconciliar_arranque(raiz, self.campaña_id, admision)
            if reconciliacion.estado is not arranque.EstadoReconciliacion.READY:
                raise ErrorResolucionCampaña(
                    f"el storage de la campaña {self.campaña_id!r} no puede arrancar "
                    f"({reconciliacion.estado.value}): {reconciliacion.motivo}"
                )
            admision = reconciliacion.admision
        elif admision.estado is arranque.EstadoAdmision.RECOVERY_REQUIRED:
            # R1-06 W4: `M` legacy migrable. `admitir_unidad` ya decidió; el gate confirma la
            # clase (L4/L5) y **no muta**. Un `RECOVERY_REQUIRED` que no sea reconciliable en
            # W4 conserva el fatal de arranque de R1-05 (cero REPL, sin traza).
            reconciliacion = arranque.reconciliar_arranque(raiz, self.campaña_id, admision)
            if reconciliacion.estado is not arranque.EstadoReconciliacion.READY:
                raise ErrorResolucionCampaña(
                    f"el storage de la campaña {self.campaña_id!r} no puede arrancar "
                    f"({reconciliacion.estado.value}): {reconciliacion.motivo}"
                )
            admision = reconciliacion.admision
        elif admision.estado is arranque.EstadoAdmision.RECUPERAR:
            # Escalones 4-7. Con `M` v2 confirmado, el recovery del turno lo ejecuta
            # `TurnoDurable` antes del primer trabajo (y repara allí la proyección); el
            # prefijo confirmado ya se validó en la admisión (NK11.2-bis escalón 3).
            m_actual, _ = arranque.leer_m(raiz, self.campaña_id)
            if m_actual is not None:
                return
            # `M` ausente: `TurnoDurable.disponible()` es False, así que el recovery **no**
            # puede diferirse (nunca se alcanzaría `_recuperar_pendiente`). El único caso
            # legal con `M` ausente y `U` presente es un `CONTROL_BOOTSTRAP` interrumpido
            # (NK11.3 O4: el bootstrap es quien aún debe crear `M`); se recupera con el
            # **owner único** `recuperar_bootstrap_clase_a`, antes de aceptar el REPL.
            if admision.tipo_unidad == "CONTROL_BOOTSTRAP":
                try:
                    recuperar_bootstrap_campaña(
                        raiz_storage=raiz,
                        campaña_id=self.campaña_id,
                        registro=self.registro,
                        timestamp=datetime.now(UTC).isoformat(),
                    )
                except (ErrorBootstrap, ErrorUnidad, ErrorCommit, OSError) as exc:
                    raise ErrorResolucionCampaña(
                        f"no se pudo recuperar el bootstrap de {self.campaña_id!r}: {exc}"
                    ) from exc
                try:
                    arranque.reparar_proyeccion(raiz, self.campaña_id)
                except arranque.ErrorArranque as exc:
                    raise ErrorResolucionCampaña(
                        f"proyección de arranque no regenerable para {self.campaña_id!r}: {exc}"
                    ) from exc
                return
            # `M` ausente con una `U` que no es bootstrap: no hay autoridad de recovery sin
            # ancla (`NORMAL`/`TOOL`/`CONTROL_CIERRE` requieren `M` predecesor). Fatal de
            # arranque: cero REPL, cero escrituras, cero main loop (NK11.2/NK11.9).
            raise ErrorResolucionCampaña(
                f"U {admision.tipo_unidad!r} pendiente con M ausente para "
                f"{self.campaña_id!r}: fail-closed (NK11.2, NK11.3)"
            )

        try:
            arranque.reparar_proyeccion(raiz, self.campaña_id)
        except arranque.ErrorArranque as exc:
            raise ErrorResolucionCampaña(
                f"proyección de arranque no regenerable para {self.campaña_id!r}: {exc}"
            ) from exc

    # -- Gestión de sesión -----------------------------------------------------

    def _construir_agente(self) -> None:
        assert self.sesion is not None
        self.agente = AgenteDM(
            self.cliente,
            self.registro,
            self.sesion,
            system_prompt=self.system_prompt,
            max_iter_turno=self.max_iter,
            debug=self.debug,
            constructor_memoria=self.constructor_memoria,
            constructor_guion=ConstructorContextoGuion(self.gestor),
            campaña_id=self.campaña_id,
            gestor_combate=self.combate,
            gestor_estado=self.gestor,
        )
        self.agente.on_mecanica = self._emitir_mecanica
        # El turno durable (W9) está atado a la sesión/agente vigentes: se reconstruye.
        self._turno_durable_cache: TurnoDurable | None = None

    salida_mecanica: Callable[[str], None] | None = None

    def _emitir_mecanica(self, linea: str) -> None:
        """Telemetría `[mecánica]` de una tool real; la salida la fija el REPL por turno."""
        if self.salida_mecanica is not None:
            self.salida_mecanica(linea)

    def _turno_durable(self) -> TurnoDurable | None:
        """Turno durable W9 para la campaña/sesión actuales, o `None` sin agente.

        Enlaza las capas cerradas (W4-W8b) al bucle: FASE 0 → BEGIN → ctx.tx → batch/plan →
        APPLY → cierre → COMMIT. Sólo se usa cuando `M` v2 existe (`disponible()`); sin `M`
        el arranque/bootstrap es de W11 y el bucle conserva el camino previo.
        """
        if getattr(self, "agente", None) is None:
            return None
        caché = getattr(self, "_turno_durable_cache", None)
        if caché is None:
            caché = TurnoDurable(
                raiz_storage=self.gestor.raiz,
                campaña_id=self.campaña_id,
                gestor=self.gestor,
                agente=self.agente,
                entidades=self.entidades_narrativas,
                combate=self.combate,
                resumidor=self.resumidor,
                cierre=self.cierre,
                dir_sesiones=self.dir_sesiones,
            )
            self._turno_durable_cache = caché
        return caché

    def nueva_sesion(self) -> str:
        # W9 (D-W9-02): con `M` v2 y agente (sesión vigente) `/nueva` abre una unidad
        # `CONTROL_NUEVA` durable (CREATE_BACKED de la sesión objetivo + COMMIT). Sin
        # agente/M el arranque es de W11 y se conserva el camino previo.
        turno = self._turno_durable()
        if turno is not None and turno.disponible():
            try:
                sesion_nueva = turno.ejecutar_control_nueva()
            except ErrorTurnoDurable as e:
                raise ErrorResolucionCampaña(f"no se pudo crear la sesión nueva: {e}") from e
            self.sesion = Sesion(self.dir_sesiones / f"{sesion_nueva}.jsonl")
            self._construir_agente()
            return f"Sesión nueva: {self.sesion.id}"
        # D-13: la sesión nueva *nace* vinculada a la campaña resuelta. `self.campaña_id` nunca es
        # `None` en el camino productivo (lo garantiza el resolver, §7), así que la primera línea
        # del `.jsonl` es siempre el registro de apertura.
        #
        # N1 (W8c): `Sesion.crear` puede levantar `ErrorSesionInvalida` cuando el id por defecto
        # colisiona con un `.jsonl` cuya cabecera quedó **incompleta** (un creador que murió entre
        # `os.open` y el contenido). Ese error es de la capa de persistencia y **no** está en la
        # tupla del `except` de `cli.py`, así que sin traducirlo saldría como **traceback**, contra
        # C-15. Se traduce aquí, en el borde, igual que ya hace `continuar_ultima` con la misma
        # clase: la persistencia lanza su error, `SesionInteractiva` lo traduce al error de arranque
        # y `cli.py` lo presenta como mensaje + `return 2`. **No** se añade `ErrorSesionInvalida` a
        # la tupla de `cli.py` (eso acoplaría la CLI a la persistencia) ni se usa `except Exception`.
        try:
            self.sesion = Sesion.crear(self.dir_sesiones, campaña_id=self.campaña_id)
        except ErrorSesionInvalida as e:
            # Sin segunda tentativa silenciosa: se denuncia y se aborta el arranque. El mensaje
            # conserva el contexto (la sesión implicada) y el encadenamiento (`from e`) para
            # diagnóstico; el usuario solo ve el mensaje de `cli.py`.
            raise ErrorResolucionCampaña(
                f"no se pudo crear la sesión nueva: el identificador de sesión choca con un "
                f"fichero existente que no se puede usar ({e}); reintenta el arranque (el "
                "identificador se deriva del instante) o revisa `storage/sesiones/`"
            ) from e
        self._construir_agente()
        return f"Sesión nueva: {self.sesion.id}"

    def continuar_ultima(self) -> str:
        """Retoma la sesión **autoritativa** de la campaña resuelta (R1-05 §14.4 / R1-06 W6).

        La autoridad de sesión es `M.sesion_id` (§14.4): con `M` válido, `Sesion.ultima`
        (mtime) **no se consulta**. El `.jsonl` de esa sesión se abre y se compara su registro de
        apertura con `self.campaña_id`:

        * **misma** campaña ⇒ continúa normal;
        * campaña **distinta** ⇒ `ErrorResolucionCampaña` accionable, sin abrir ni tocar la sesión;
        * sesión **sin** registro de apertura (pre-R1-04) ⇒ **aviso por stderr** y se continúa;
        * registro de apertura **corrupto** (afirma ser de R1-04 sin `campaña_id` válido) ⇒
          `ErrorResolucionCampaña`: no se reinterpreta como histórica.

        **R1-06 W6 (retirada de FB-1).** Sin `M` autoritativo (`M` ausente, `sesion_id` nulo o
        fichero de sesión inexistente) es fail-closed accionable: **no** se usa `Sesion.ultima`
        ni se inventa otra sesión ni se delega en `nueva_sesion`. `--nueva` / el arranque por
        defecto son quienes crean sesión nueva y no pasan por aquí.

        La comprobación ocurre **antes** de asignar `self.sesion` y de construir el agente, así que
        ninguna rama de fallo deja la sesión abierta ni la muta.
        """
        from dm_agent.nucleo import arranque

        m, motivo = arranque.leer_m(self.gestor.raiz, self.campaña_id)
        if m is None:
            raise ErrorResolucionCampaña(
                f"no hay sesión autoritativa para {self.campaña_id!r}: no se puede continuar "
                f"({motivo or 'M ausente'}); el arranque exige un M current (W4/W5). Usa "
                "`--nueva` para abrir una sesión nueva o resuelve la migración (R1-06)."
            )
        if m.sesion_id is None:
            raise ErrorResolucionCampaña(
                f"la campaña {self.campaña_id!r} no tiene sesión autoritativa (sesion_id=null); "
                "no se continúa por mtime. Usa `--nueva`."
            )
        ruta_sesion = self.dir_sesiones / f"{m.sesion_id}.jsonl"
        if not ruta_sesion.is_file():
            raise ErrorResolucionCampaña(
                f"la sesión autoritativa {m.sesion_id!r} de {self.campaña_id!r} no existe "
                f"({ruta_sesion}); no se busca otra sesión. Usa `--nueva` o repara el storage."
            )
        sesion = Sesion(ruta_sesion)
        try:
            campaña_sesion = sesion.campaña_de_apertura()
        except ErrorSesionInvalida as e:
            # La sesión declara ser de R1-04 y trae el vínculo corrupto: **no** se abre bajo otra
            # campaña. Se traduce al error de resolución para que `cli.py` lo muestre como mensaje +
            # `return 2` sin traza (§5.4.3), igual que el desajuste.
            raise ErrorResolucionCampaña(
                f"no se puede continuar la sesión {sesion.id!r}: su registro de apertura está "
                f"corrupto ({e}); usa una sesión nueva con `--nueva`"
            ) from e
        if campaña_sesion is None:
            # Sesión pre-R1-04: no hay vínculo que contradecir. Se avisa por stderr (no un error) y
            # se continúa; el fichero **no** gana cabecera (append-only, §5.6.1).
            print(
                f"aviso: la sesión {sesion.id!r} no registra campaña (pre-R1-04); se continúa con "
                f"la campaña resuelta {self.campaña_id!r}",
                file=sys.stderr,
            )
        elif campaña_sesion != self.campaña_id:
            raise ErrorResolucionCampaña(
                f"la sesión {sesion.id!r} pertenece a la campaña {campaña_sesion!r} y se está "
                f"arrancando {self.campaña_id!r}; usa `--campaña {campaña_sesion}` o una sesión "
                "nueva"
            )
        self.sesion = sesion
        self._construir_agente()
        return f"Continuando sesión: {self.sesion.id} ({len(self.sesion)} registros)"

    def info_sesion(self) -> str:
        if self.sesion is None:
            return "No hay sesión activa."
        return (
            f"Sesión activa: {self.sesion.id} ({len(self.sesion)} registros) en {self.sesion.ruta}"
        )

    def guardar(self) -> str:
        # JSONL es append-only: cada turno ya está en disco. Es informativo.
        if self.sesion is None:
            return "No hay sesión activa que guardar."
        return f"Sesión {self.sesion.id} al día (JSONL append-only, ya persistido)."

    def alternar_debug(self) -> str:
        self.debug = not self.debug
        if self.agente is not None:
            self.agente.debug = self.debug
        return f"debug = {'on' if self.debug else 'off'}"

    def ejecutar_tool_runtime(self, nombre_api: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        """Ejecuta una tool interna del thin runtime respetando `TurnoDurable` si está activo."""
        turno = self._turno_durable()
        if turno is not None and turno.disponible():
            error_fase0 = self._fase0_tool(nombre_api, argumentos)
            if error_fase0 is not None:
                return {"error": error_fase0}
            try:
                return turno.ejecutar_tool(nombre_api, argumentos)
            except ErrorTurnoDurable as exc:
                return {"error": str(exc)}
            finally:
                _invalidar_cache_sesion(self)
        resultado = self.registro.dispatch_api(nombre_api, ctx=None, **argumentos)
        if not resultado.ok:
            return {"errores": resultado.errores, "error": "; ".join(resultado.errores)}
        return dict(resultado.datos)

    def marcar_aventura_generada(self, aventura_id: str) -> dict[str, Any]:
        """Transiciona durablemente `BORRADOR -> GENERADA` tras validar el guion."""
        turno = self._turno_durable()
        if turno is not None and turno.disponible():
            try:
                return turno.marcar_aventura_generada(aventura_id)
            except ErrorTurnoDurable as exc:
                return {"error": str(exc)}
            finally:
                _invalidar_cache_sesion(self)
        return {"error": "TurnoDurable no disponible para marcar aventura generada"}

    def _validar_accion_pre_turno(self, texto: str) -> str | None:
        # DM-18h: ataque sin objetivo único ⇒ se pregunta antes de gastar el turno.
        turno_fn = getattr(self, "_turno_durable", None)
        turno = turno_fn() if callable(turno_fn) else None
        if turno is not None and turno.disponible():
            guarda = turno.evaluar_guarda(texto)
            if isinstance(guarda, ObjetivoAmbiguo):
                return guarda.pregunta
        runtime = getattr(self, "runtime_escena", None)
        if runtime is None:
            return None
        validacion = runtime.validar_turno(texto, personaje_id=self._inferir_personaje_id())
        if validacion.ok:
            return None
        return runtime.formatear_rechazo(validacion)

    def _post_turno_combate_autonomo(self, n_hist_antes: int) -> str:
        runtime = getattr(self, "runtime_combate", None)
        if runtime is None:
            return ""
        combate = self._combate_activo()
        if combate is None:
            return ""
        tools_ok: set[str] = set()
        if self.sesion is not None:
            for ev in self.sesion.historial()[n_hist_antes:]:
                if ev.get("tipo") == "tool_result" and ev.get("ok") is True:
                    nombre = ev.get("nombre_api")
                    if isinstance(nombre, str):
                        tools_ok.add(nombre)
        try:
            if not combate.orden_iniciativa:
                return runtime.asegurar_iniciativa(combate.id).resumen_visible
            enemigos_fuera = bool(combate.enemigos) and all(
                e.hp_actual <= 0 or e.estado.strip().lower() in {"derrotado", "huido", "inactivo"}
                for e in combate.enemigos
            )
            if enemigos_fuera:
                return runtime.encadenar_turnos_enemigos(combate.id).resumen_visible
            entrada = combate.orden_iniciativa[
                combate.indice_turno_actual % len(combate.orden_iniciativa)
            ]
            if not entrada.es_personaje:
                return runtime.encadenar_turnos_enemigos(
                    combate.id, avanzar_desde_jugador=False
                ).resumen_visible
            if bool(tools_ok & TOOLS_ACCION_COMBATE_JUGADOR):
                return runtime.encadenar_turnos_enemigos(
                    combate.id, avanzar_desde_jugador=True
                ).resumen_visible
        except ErrorRuntimeCombate as exc:
            return f"[combate] {exc}"
        return ""

    def _post_turno_cierre_aventura(self, n_hist_antes: int) -> str:
        runtime = getattr(self, "runtime_escena", None)
        if runtime is None or self.sesion is None:
            return ""
        guion = runtime.guion_activo()
        if guion is None or not guion.finales:
            return ""
        ids_final: set[str] = {f.id for f in guion.finales if f.id}
        for hito in guion.timeline:
            if getattr(hito, "tipo", "") == "final":
                if hito.id:
                    ids_final.add(hito.id)
                if getattr(hito, "referencia_id", None):
                    ids_final.add(str(hito.referencia_id))
        if not ids_final:
            return ""

        nuevos = self.sesion.historial()[n_hist_antes:]
        tools_ok: set[str] = {
            str(ev["nombre_api"])
            for ev in nuevos
            if ev.get("tipo") == "tool_result"
            and ev.get("ok") is True
            and isinstance(ev.get("nombre_api"), str)
        }
        cierre_disparado = False
        for ev in nuevos:
            if ev.get("tipo") != "tool_call":
                continue
            nombre = ev.get("nombre_api")
            if (
                nombre
                not in {
                    "hp_xp_otorgar_xp",
                    "narrativa_registrar_hito",
                    "narrativa_registrar_entrada",
                }
                or nombre not in tools_ok
            ):
                continue
            args = ev.get("argumentos")
            if not isinstance(args, dict):
                continue
            for campo in ("motivo", "hito_id", "referencia_id", "contenido", "titulo"):
                valor = args.get(campo)
                if valor is not None and any(ref in str(valor) for ref in ids_final):
                    cierre_disparado = True
                    break
            if cierre_disparado:
                break

        if not cierre_disparado:
            return ""
        av = self.gestor.cargar_aventura(self.campaña_id, guion.aventura_id)
        if av is None or av.estado is not AventuraEstado.ACTIVA:
            return ""
        res = self.ejecutar_tool_runtime(
            "aventura_archivar",
            {"campaña_id": self.campaña_id, "aventura_id": guion.aventura_id},
        )
        if res.get("error") or res.get("errores"):
            return ""
        return f"Aventura '{guion.titulo}' completada y archivada."

    def _extras_post_turno(self, n_hist_antes: int) -> str:
        partes = [
            bloque
            for bloque in (
                self._post_turno_combate_autonomo(n_hist_antes),
                self._post_turno_cierre_aventura(n_hist_antes),
            )
            if bloque
        ]
        return "\n\n".join(partes)

    def procesar(self, texto: str, *, on_chunk: Callable[[str], None] | None = None) -> str:
        if getattr(self, "stream", False):
            return self.procesar_stream(texto, on_chunk=on_chunk)
        validar = getattr(self, "_validar_accion_pre_turno", None)
        rechazo = validar(texto) if callable(validar) else None
        if rechazo is not None:
            return rechazo
        if self.agente is None:
            self.nueva_sesion()
        sesion = getattr(self, "sesion", None)
        n_hist_antes = len(sesion.historial()) if sesion is not None else 0
        # W9: el turno productivo pasa por la unidad durable cuando hay `M` v2 confirmado
        # (FASE 0 + gate INTERNAL ya en vigor). Sin `M`, el arranque es de W11.
        turno = self._turno_durable()
        respuesta: str
        if turno is not None and turno.disponible():
            try:
                respuesta = turno.ejecutar_normal(texto)
            except ErrorTurnoDurable as e:
                # NK11.9: un error RECUPERABLE de unidad no tumba la sesión; se informa y
                # el estado durable queda intacto (sin escrituras atribuibles nuevas).
                return f"[error de unidad recuperable] {e}"
            finally:
                _invalidar_cache_sesion(self)
        else:
            assert self.agente is not None
            respuesta = self.agente.responder(texto)
        extras_fn = getattr(self, "_extras_post_turno", None)
        extra = extras_fn(n_hist_antes) if callable(extras_fn) else ""
        if extra:
            return f"{respuesta}\n\n{extra}"
        return respuesta

    def procesar_stream(
        self,
        texto: str,
        *,
        on_chunk: Callable[[str], None] | None = None,
        on_actividad: Callable[[], None] | None = None,
    ) -> str:
        """Procesa un turno en streaming SSE respetando `TurnoDurable` y la barrera mecánica."""
        validar = getattr(self, "_validar_accion_pre_turno", None)
        rechazo = validar(texto) if callable(validar) else None
        if rechazo is not None:
            if on_chunk is not None:
                on_chunk(rechazo)
            return rechazo
        if self.agente is None:
            self.nueva_sesion()
        sesion = getattr(self, "sesion", None)
        n_hist_antes = len(sesion.historial()) if sesion is not None else 0
        turno = self._turno_durable()
        se_emitio_stream = False
        respuesta: str
        if turno is not None and turno.disponible():
            assert self.agente is not None
            cliente_real = self.agente.cliente
            adaptador: _AdaptadorClienteStreamDurable | None = None
            if _soporta_streaming_cliente(cliente_real):
                adaptador = _AdaptadorClienteStreamDurable(
                    cliente_real, on_chunk=on_chunk, on_actividad=on_actividad
                )
                self.agente.cliente = cast(ClienteLLM, adaptador)
            try:
                respuesta = turno.ejecutar_normal(texto)
            except ErrorTurnoDurable as e:
                return f"[error de unidad recuperable] {e}"
            finally:
                se_emitio_stream = adaptador.emitido if adaptador is not None else False
                self.agente.cliente = cliente_real
                _invalidar_cache_sesion(self)
        else:
            assert self.agente is not None
            if _soporta_streaming_agente(self.agente):

                def _on_chunk_track(delta: str) -> None:
                    nonlocal se_emitio_stream
                    if on_chunk is not None and delta:
                        on_chunk(delta)
                        se_emitio_stream = True

                respuesta = self.agente.responder_stream(
                    texto,
                    on_chunk=_on_chunk_track if on_chunk is not None else None,
                    on_actividad=on_actividad,
                )
            else:
                respuesta = self.agente.responder(texto)

        extras_fn = getattr(self, "_extras_post_turno", None)
        extra = extras_fn(n_hist_antes) if callable(extras_fn) else ""
        if extra:
            bloque = f"\n\n{extra}"
            if on_chunk is not None and se_emitio_stream:
                on_chunk(bloque)
            return f"{respuesta}{bloque}"
        return respuesta

    def cerrar_sesion(self) -> str:
        """Cierra la sesión activa: genera resumen + preparación con el LLM.

        Recopila contexto mecánico (ficha, combate, estado) y lo inyecta en el
        material que se envía al LLM. Si el LLM falla, muestra el estado
        estructurado como fallback — la sesión queda cerrada de todos modos
        porque se registra un cierre mínimo en la bitácora.
        """
        if self.sesion is None:
            return "No hay sesión activa que cerrar."
        texto = self.sesion.texto_para_resumen()
        if not texto.strip():
            return "La sesión activa no tiene contenido que cerrar todavía."

        # Recopilar contexto mecánico adicional
        contexto_mecanico = self._recopilar_contexto_cierre()
        material = f"{texto}\n\n---\n{contexto_mecanico}"

        # W9 (D-W9-02): con `M` v2 y sesión vigente `/cerrar` abre una unidad
        # `CONTROL_CIERRE` durable: las DOS entradas narrativas se inscriben por el
        # coordinador (no por el writer directo del resumidor). El cálculo (llamada LLM)
        # es puro respecto a `N`.
        turno = self._turno_durable()
        if turno is not None and turno.disponible():
            try:
                entradas = self.cierre.calcular_entradas_cierre(
                    self.campaña_id, self.sesion.id, material
                )
            except ErrorCierre as e:
                return self._cerrar_fallback(contexto_mecanico, str(e))
            except ErrorLLM as e:
                return self._cerrar_fallback(contexto_mecanico, f"[error del modelo/endpoint] {e}")
            try:
                turno.ejecutar_control_cierre([entradas["resumen"], entradas["preparacion"]])
            except ErrorTurnoDurable as e:
                return f"[cierre] error de unidad recuperable: {e}"
            return self._formatear_cierre_ok(entradas, contexto_mecanico)

        try:
            entradas = self.cierre.cerrar_sesion(self.campaña_id, self.sesion.id, material)
        except ErrorCierre as e:
            return self._cerrar_fallback(contexto_mecanico, str(e))
        except ErrorLLM as e:
            return self._cerrar_fallback(contexto_mecanico, f"[error del modelo/endpoint] {e}")

        return self._formatear_cierre_ok(entradas, contexto_mecanico)

    def _recopilar_contexto_cierre(self) -> str:
        """Recopila estado mecánico actual para inyectar en el cierre."""
        lineas = ["## Estado mecánico actual"]

        # Ficha del personaje (F4.4.1: usa inferencia unificada)
        combate = self._combate_activo()
        personaje_id = self._inferir_personaje_id()

        if personaje_id:
            try:
                resultado = self.registro.dispatch_api(
                    "ficha_leer",
                    ctx=None,
                    campaña_id=self.campaña_id,
                    personaje_id=personaje_id,
                )
                if resultado.ok:
                    ficha = resultado.datos.get("ficha", {})
                    nombre = ficha.get("nombre", personaje_id)
                    hp_actual = ficha.get("hp_actual", "?")
                    hp_max = ficha.get("hp_max", "?")
                    ca = ficha.get("ca", "?")
                    condiciones = ficha.get("condiciones", [])
                    cond_text = ", ".join(condiciones) if condiciones else "ninguna"
                    linea_cierre = (
                        f"- Personaje: {nombre} ({personaje_id}) — "
                        f"HP {hp_actual}/{hp_max}, CA {ca}, "
                        f"Condiciones: {cond_text}"
                    )
                    if hp_actual == 0:
                        exitos = ficha.get("salvaciones_muerte_exitos", 0)
                        fallos = ficha.get("salvaciones_muerte_fallos", 0)
                        estabilizado = ficha.get("estabilizado", False)
                        ev = estado_vital(0, hp_max, exitos, fallos, estabilizado)
                        linea_cierre += (
                            f", Estado vital: {ev} | Salv. muerte: {exitos}✓ / {fallos}✗"
                        )
                    lineas.append(linea_cierre)
                else:
                    lineas.append(f"- Personaje: {personaje_id} (no se pudo leer la ficha)")
            except Exception:
                lineas.append(f"- Personaje: {personaje_id} (no se pudo leer la ficha)")
        else:
            lineas.append("- Personaje: desconocido")

        # Combate activo
        if combate is not None:
            lineas.append(f"- Combate activo: sí ({combate.id}, {combate.estado})")
            lineas.append(f"  Ronda: {combate.ronda}")
            if combate.enemigos:
                for enemigo in combate.enemigos:
                    lineas.append(
                        f"  Enemigo: {enemigo.nombre} — "
                        f"{enemigo.estado}, {enemigo.hp_actual}/{enemigo.hp_max} HP"
                    )
            pendientes = sum(1 for p in combate.propuestas_reaccion if p.estado == "pendiente")
            if pendientes:
                lineas.append(f"  Reacciones pendientes: {pendientes}")
        else:
            lineas.append("- Combate activo: no")

        return "\n".join(lineas)

    def _formatear_cierre_ok(self, entradas: dict[str, Any], contexto_mecanico: str) -> str:
        """Formatea el resultado de un cierre exitoso con estado estructurado."""
        assert self.sesion is not None  # garantizado por cerrar_sesion
        return (
            f"[cierre de sesión]\n\n"
            f"Campaña: {self.campaña_id}\n"
            f"Sesión: {self.sesion.id}\n\n"
            f"Resumen:\n{entradas['resumen'].contenido}\n\n"
            f"{contexto_mecanico}\n\n"
            f"Preparación próxima sesión:\n{entradas['preparacion'].contenido}"
        )

    def _cerrar_fallback(self, contexto_mecanico: str, error: str) -> str:
        """Fallback cuando el LLM falla: registra cierre mínimo y muestra
        estado estructurado. La sesión queda registrada aunque el resumen
        narrativo no se generó."""
        assert self.sesion is not None  # garantizado por cerrar_sesion
        # Registrar cierre mínimo en la bitácora para que la sesión no quede
        # sin rastro de cierre.
        try:
            from dm_agent.esquemas.narrativa import crear_entrada

            entrada = crear_entrada(
                self.campaña_id,
                "resumen",
                f"[Cierre automático — el modelo no pudo generar resumen: {error}]",
                titulo="Resumen de cierre (fallback)",
                tags=["resumen", "cierre", "fallback"],
                importancia=3,
                origen="sistema",
                sesion_id=self.sesion.id,
            )
            self.memoria_narrativa.registrar_entrada(entrada)
        except Exception:
            pass  # Si ni siquiera esto funciona, no romper el cierre

        return (
            f"[cierre de sesión — fallback]\n\n"
            f"No se pudo generar resumen LLM, pero se conserva el estado estructurado.\n"
            f"Motivo: {error}\n\n"
            f"Campaña: {self.campaña_id}\n"
            f"Sesión: {self.sesion.id}\n\n"
            f"{contexto_mecanico}\n\n"
            f"Puedes continuar con /estado, /ficha o iniciar una nueva escena cuando quieras."
        )

    def _dispatch_y_formatear(
        self, nombre_api: str, argumentos: dict[str, Any], *, prefijo: str = "tool"
    ) -> str:
        """Despacha una tool real (`dispatch_api`) y formatea el resultado de
        forma legible. Compartido por `/tool` (F6.4) y los comandos cómodos
        `/combate`/`/turno`/`/reacciones`/`/ficha` (F6.5-C). Registra
        `tool_call`/`tool_result` en `Sesion` para auditoría, pero **no**
        como turno `user`/`assistant`: no entra en el historial conversacional
        que `AgenteDM` reinyecta al LLM."""
        try:
            self.registro.nombre_api_a_interno(nombre_api)
        except HerramientaNoRegistrada:
            return f"[{prefijo}] {nombre_api} -> error: herramienta desconocida"

        try:
            resultado = self.registro.dispatch_api(nombre_api, ctx=None, **argumentos)
        except TypeError as e:
            return f"[{prefijo}] {nombre_api} -> error: argumentos inválidos: {e}"
        except Exception as e:  # noqa: BLE001 - la entrada /tool no debe tumbar el bucle
            # Mismo contrato que `AgenteDM._ejecutar_tool_call` [v3:F1]: el comando
            # `/tool` y los comandos cómodos comparten este `dispatch`, así que la
            # supervivencia de sesión tiene que aplicarse en los dos sitios o entrar por
            # `/tool` seguiría matando el proceso.
            return f"[{prefijo}] {nombre_api} -> error: {e} (mutación posiblemente aplicada)"

        datos = resultado.datos if resultado.ok else {"error": "; ".join(resultado.errores)}
        if self.sesion is not None:
            self.sesion.registrar_tool_call(nombre_api, argumentos)
            self.sesion.registrar_tool_result(nombre_api, datos, ok=resultado.ok)
        cuerpo = json.dumps(datos, ensure_ascii=False, indent=2)
        return f"[{prefijo}] {nombre_api} -> ok={resultado.ok}\n{cuerpo}"

    def ejecutar_tool_manual(self, linea: str) -> str:
        """Comando `/tool` (F6.4): ejecuta una tool real directamente, sin
        pasar por el LLM. Depuración/recuperación manual cuando el modelo no
        emite una tool call real aunque la tool exista.

        W9: con `M` v2 confirmado, `/tool` abre **siempre** una unidad `TOOL` (mute o no,
        NK8.4) tras la **FASE 0 completa** (bloques A/B/C/D) validada *antes* del BEGIN
        (cero escrituras si falla). Sin `M`, conserva el camino previo."""
        try:
            nombre_api, argumentos = parsear_comando_tool(linea)
        except ErrorComandoTool as e:
            return f"[tool] error: {e}"
        obtener_durable = getattr(self, "_turno_durable", None)
        turno = obtener_durable() if obtener_durable is not None else None
        if turno is not None and turno.disponible():
            error_fase0 = self._fase0_tool(nombre_api, argumentos)
            if error_fase0 is not None:
                return f"[tool] {nombre_api} -> error: {error_fase0}"
            try:
                resultado = turno.ejecutar_tool(nombre_api, argumentos)
            except ErrorTurnoDurable as e:
                return f"[tool] {nombre_api} -> error: {e}"
            finally:
                _invalidar_cache_sesion(self)
            cuerpo = json.dumps(resultado, ensure_ascii=False, indent=2)
            return f"[tool] {nombre_api} -> ok=True\n{cuerpo}"
        return self._dispatch_y_formatear(nombre_api, argumentos, prefijo="tool")

    def _fase0_tool(self, nombre_api: str, argumentos: dict[str, Any]) -> str | None:
        """FASE 0 read-only de `/tool` (NK11.1), **antes** del BEGIN.

        Bloques: lookup → capacidad (B) → schema (A, validador W8a) → binding (C).
        Devuelve el motivo del rechazo, o `None` si la petición es admisible. **No**
        escribe nada, no abre unidad y no llama al modelo."""
        try:
            h = self.registro.resolver(nombre_api)
        except HerramientaNoRegistrada:
            return f"herramienta desconocida: {nombre_api}"
        if capacidad_de(h) == CAPACIDAD_INTERNAL:
            return f"herramienta no accesible: {nombre_api} (capacidad INTERNAL)"
        validacion = self.registro.validar_argumentos(nombre_api, argumentos)
        if not validacion.ok:
            return validacion.mensaje()
        gestor = getattr(self, "gestor", None)
        dir_sesiones = getattr(self, "dir_sesiones", None)
        campaña_id = getattr(self, "campaña_id", None)
        ctx_binding = (
            SimpleNamespace(
                campaña_id=campaña_id,
                raiz_storage=getattr(gestor, "raiz", None),
                dir_sesiones=dir_sesiones,
            )
            if gestor is not None or dir_sesiones is not None or campaña_id is not None
            else None
        )
        args_binding = argumentos
        if h.nombre == "aventura.crear":
            aventura_id = argumentos.get("aventura_id")
            if not _es_id_canonico("aventura_id", aventura_id):
                return (
                    f"{MOTIVO_RECHAZO_IDENTIDAD}: aventura_id {aventura_id!r} "
                    "no es un nombre simple canónico"
                )
            args_binding = {k: v for k, v in argumentos.items() if k != "aventura_id"}
        binding = validar_binding_de_despacho(
            args_binding,
            ctx=ctx_binding,
            requiere_autoridad=(h.nombre == "aventura.crear"),
            autoridad_registro=self.registro.campaña_autoridad,
        )
        if not binding.ok:
            return binding.mensaje()
        return None

    def _combate_activo(self) -> CombateNarrativo | None:
        """Combate activo de la campaña activa, o `None` si no hay ninguno
        (F6.5-B/C): mismo origen que el contexto operativo inyectado al LLM."""
        return self.combate.cargar_activo(self.campaña_id)

    def _inferir_personaje_id(self) -> str | None:
        """Infiera el personaje_id de forma segura (F4.4.1).

        Prioridad:
        1. Combate activo → personaje_id
        2. EstadoPartida → personaje_activo_id
        3. Último combate de la campaña (aunque terminado) → personaje_id
        4. Si la campaña tiene una sola ficha → esa ficha
        5. Múltiples fichas sin forma de decidir → None
        """
        # 1. Combate activo
        combate = self._combate_activo()
        if combate is not None and combate.personaje_id:
            return combate.personaje_id

        # 2. EstadoPartida
        try:
            estado = self.gestor.cargar_estado_partida(self.campaña_id)
            if estado.personaje_activo_id:
                return estado.personaje_activo_id
        except Exception:
            pass

        # 3. Último combate de la campaña (aunque terminado)
        try:
            combates = self.combate.listar(self.campaña_id)
            if combates:
                ultimo = combates[-1]
                if ultimo.personaje_id:
                    return ultimo.personaje_id
        except Exception:
            pass

        # 4. Una sola ficha
        try:
            fichas = self.gestor.listar_fichas(self.campaña_id)
            if len(fichas) == 1:
                return fichas[0]
        except Exception:
            pass

        # 5. Múltiples fichas o ninguna → no se puede inferir
        if self.debug:
            print(
                f"[debug] _inferir_personaje_id: no se pudo inferir personaje_id "
                f"para campaña {self.campaña_id!r} — se agotaron todas las fuentes",
                file=__import__("sys").stderr,
            )
        return None

    def _despachar_comando(
        self, nombre_api: str, argumentos: dict[str, Any], *, prefijo: str
    ) -> str:
        """Comandos cómodos (NK3: punto de entrada `TOOL`) sobre el camino durable.

        Con `M` v2 confirmado, el comando abre una unidad `TOOL` por `TurnoDurable`
        (FASE 0 → BEGIN → batch/plan → APPLY → COMMIT); **ningún** writer legacy de
        `Sesion` (F-06). Sin `M`, conserva el camino previo.
        """
        obtener_durable = getattr(self, "_turno_durable", None)
        turno = obtener_durable() if obtener_durable is not None else None
        if turno is not None and turno.disponible():
            error_fase0 = self._fase0_tool(nombre_api, argumentos)
            if error_fase0 is not None:
                return f"[{prefijo}] {nombre_api} -> error: {error_fase0}"
            try:
                resultado = turno.ejecutar_tool(nombre_api, argumentos)
            except ErrorTurnoDurable as e:
                return f"[{prefijo}] {nombre_api} -> error: {e}"
            finally:
                _invalidar_cache_sesion(self)
            cuerpo = json.dumps(resultado, ensure_ascii=False, indent=2)
            return f"[{prefijo}] {nombre_api} -> ok=True\n{cuerpo}"
        return self._dispatch_y_formatear(nombre_api, argumentos, prefijo=prefijo)

    def comando_combate(self) -> str:
        """Comando `/combate` (F6.5-C): estado del combate activo, sin
        necesidad de escribir `campaña_id`/`combate_id` a mano."""
        combate = self._combate_activo()
        if combate is None:
            return "[comando] No hay combate activo detectado."
        return self._despachar_comando(
            "combate_estado",
            {"campaña_id": self.campaña_id, "combate_id": combate.id},
            prefijo="comando",
        )

    def comando_turno(self) -> str:
        """Comando `/turno` (F6.5-C): turno actual del combate activo."""
        combate = self._combate_activo()
        if combate is None:
            return "[comando] No hay combate activo detectado."
        return self._despachar_comando(
            "combate_turno_actual",
            {"campaña_id": self.campaña_id, "combate_id": combate.id},
            prefijo="comando",
        )

    def comando_reacciones(self) -> str:
        """Comando `/reacciones` (F6.5-C): reacciones del combate activo."""
        combate = self._combate_activo()
        if combate is None:
            return "[comando] No hay combate activo detectado."
        return self._despachar_comando(
            "combate_listar_reacciones",
            {"campaña_id": self.campaña_id, "combate_id": combate.id},
            prefijo="comando",
        )

    def comando_ficha(self) -> str:
        """Comando `/ficha` (F6.5-C): ficha del personaje activo.

        Usa `_inferir_personaje_id()` para resolver el personaje: combate
        activo → EstadoPartida → último combate → única ficha (F4.4.1)."""
        personaje_id = self._inferir_personaje_id()
        if not personaje_id:
            return "[comando] No se conoce personaje activo. Usa /tool ficha_leer {...}"
        return self._despachar_comando(
            "ficha_leer",
            {"campaña_id": self.campaña_id, "personaje_id": personaje_id},
            prefijo="comando",
        )

    def comando_inventario(self) -> str:
        """Comando `/inventario` (`/equipo`): oro, equipado y mochila del personaje activo.

        Solo lectura y sin LLM; no pasa por JSON bruto."""
        personaje_id = self._inferir_personaje_id()
        if not personaje_id:
            return "[inventario] No se conoce personaje activo. Usa /tool ficha_listar {...}"
        try:
            resultado = self.registro.dispatch_api(
                "ficha_leer", ctx=None, campaña_id=self.campaña_id, personaje_id=personaje_id
            )
        except HerramientaNoRegistrada:
            return "[inventario] La tool ficha_leer no está disponible."
        if not resultado.ok:
            return "[inventario] " + ("; ".join(resultado.errores) or "no se pudo leer la ficha")
        return formatear_inventario(resultado.datos.get("ficha", {}), personaje_id)

    def comando_estado(self) -> str:
        """Comando `/estado` (F6.5-C): resumen compacto y legible (no JSON
        bruto) combinando ficha, combate, turno, enemigos y reacciones
        pendientes. No llama al LLM.

        Usa `_inferir_personaje_id()` para resolver el personaje aunque no
        haya combate activo (F4.4.1)."""
        combate = self._combate_activo()
        lineas = [f"Campaña: {self.campaña_id}"]

        personaje_id = self._inferir_personaje_id()
        if personaje_id:
            try:
                resultado = self.registro.dispatch_api(
                    "ficha_leer", ctx=None, campaña_id=self.campaña_id, personaje_id=personaje_id
                )
            except HerramientaNoRegistrada:
                lineas.append(f"Personaje: {personaje_id} (tool ficha_leer no disponible)")
            else:
                if resultado.ok:
                    ficha = resultado.datos.get("ficha", {})
                    nombre = ficha.get("nombre", personaje_id)
                    hp_actual = ficha.get("hp_actual", "?")
                    hp_max = ficha.get("hp_max", "?")
                    linea = (
                        f"Personaje: {nombre} ({personaje_id}) — "
                        f"HP {hp_actual}/{hp_max}, CA {ficha.get('ca', '?')}"
                    )
                    if hp_actual == 0:
                        exitos = ficha.get("salvaciones_muerte_exitos", 0)
                        fallos = ficha.get("salvaciones_muerte_fallos", 0)
                        estabilizado = ficha.get("estabilizado", False)
                        ev = estado_vital(0, hp_max, exitos, fallos, estabilizado)
                        linea += f" — {ev} | Salv. muerte: {exitos}✓ / {fallos}✗"
                    lineas.append(linea)
                else:
                    lineas.append(f"Personaje: {personaje_id} (no se pudo leer la ficha)")
        else:
            lineas.append("Personaje: desconocido (usa /ficha o /tool ficha_listar)")

        if combate is None:
            lineas.append("Combate: sin combate activo detectado")
            return "[estado]\n" + "\n".join(lineas)

        lineas.append(f"Combate: {combate.id} — {combate.estado}")
        lineas.append(f"Ronda: {combate.ronda}")
        if combate.enemigos:
            lineas.append("Enemigos:")
            for enemigo in combate.enemigos:
                lineas.append(
                    f"- {enemigo.id}: {enemigo.estado}, {enemigo.hp_actual}/{enemigo.hp_max} HP"
                )
        pendientes = sum(1 for p in combate.propuestas_reaccion if p.estado == "pendiente")
        lineas.append(f"Reacciones pendientes: {pendientes}")
        return "[estado]\n" + "\n".join(lineas)


def repl(
    ctx: Any,
    *,
    leer: Callable[[str], str] | None = None,
    escribir: Callable[[str], None] | None = None,
    escribir_chunk: Callable[[str], None] | None = None,
) -> int:
    """Bucle REPL. `ctx` debe exponer procesar/info_sesion/guardar/
    nueva_sesion/alternar_debug/ejecutar_tool_manual/comando_combate/
    comando_turno/comando_reacciones/comando_ficha/comando_estado (ver
    `SesionInteractiva`).

    `leer`/`escribir`/`escribir_chunk` se resuelven en tiempo de llamada (no como
    defaults capturados) para que sean inyectables y monkeypatcheables en tests."""
    usar_stdout_stream = escribir is None and escribir_chunk is None
    if leer is None:
        _habilitar_readline()
    leer = leer or input
    escribir_linea = escribir or print
    escribir_linea("dm-agent — escribe /ayuda para ver los comandos. /salir para terminar.")
    while True:
        try:
            entrada = leer("> ")
        except (EOFError, KeyboardInterrupt):
            escribir_linea("\nHasta la próxima.")
            return 0

        # F6.4.1: strip() (no solo lstrip()) antes de comparar contra comandos,
        # para que espacios iniciales/finales accidentales (p. ej. " /tool ...")
        # no hagan que la línea se trate como texto narrativo para el LLM.
        texto = entrada.strip()
        if not texto:
            continue

        if texto in ("/salir", "/exit", "/quit"):
            escribir_linea("Hasta la próxima.")
            return 0
        if texto == "/ayuda":
            escribir_linea(_texto_ayuda())
            continue
        if texto == "/guardar":
            escribir_linea(ctx.guardar())
            continue
        if texto == "/continuar":
            escribir_linea(ctx.info_sesion())
            continue
        if texto == "/nueva":
            escribir_linea(ctx.nueva_sesion())
            continue
        if texto == "/cerrar":
            escribir_linea(ctx.cerrar_sesion())
            continue
        if texto == "/debug":
            escribir_linea(ctx.alternar_debug())
            continue
        if texto == "/tool" or texto.startswith("/tool "):
            escribir_linea(ctx.ejecutar_tool_manual(texto[len("/tool") :]))
            continue
        if texto == "/combate":
            escribir_linea(ctx.comando_combate())
            continue
        if texto == "/turno":
            escribir_linea(ctx.comando_turno())
            continue
        if texto == "/reacciones":
            escribir_linea(ctx.comando_reacciones())
            continue
        if texto == "/ficha":
            escribir_linea(ctx.comando_ficha())
            continue
        if texto == "/estado":
            escribir_linea(ctx.comando_estado())
            continue
        if texto in ("/inventario", "/equipo"):
            escribir_linea(ctx.comando_inventario())
            continue
        if texto.startswith("/"):
            escribir_linea(f"Comando desconocido: {texto}. Usa /ayuda.")
            continue

        stream_activo = bool(getattr(ctx, "stream", False)) and callable(
            getattr(ctx, "procesar_stream", None)
        )
        if not stream_activo:
            ctx.salida_mecanica = escribir_linea
            try:
                escribir_linea(ctx.procesar(texto))
            except ErrorLLM as e:
                escribir_linea(f"[error del modelo/endpoint] {e}")
            finally:
                ctx.salida_mecanica = None
            continue

        emitido = False
        en_linea = False
        estado_indicador = "libre"

        def _limpiar_indicador(*, cerrar: bool = False) -> None:
            nonlocal estado_indicador
            if estado_indicador == "visible":
                sys.stderr.write("\r" + " " * len(_TEXTO_ACTIVIDAD) + "\r")
                sys.stderr.flush()
            if cerrar or estado_indicador == "visible":
                estado_indicador = "cerrado" if cerrar else "libre"

        def _on_actividad_stderr() -> None:
            nonlocal estado_indicador
            if estado_indicador != "libre":
                return
            sys.stderr.write(_TEXTO_ACTIVIDAD)
            sys.stderr.flush()
            estado_indicador = "visible"

        def _on_chunk_custom(delta: str) -> None:
            nonlocal emitido
            if delta and escribir_chunk is not None:
                escribir_chunk(delta)
                emitido = True

        def _on_chunk_stdout(delta: str) -> None:
            nonlocal emitido, en_linea
            if delta:
                en_linea = True
                _limpiar_indicador(cerrar=True)
                sys.stdout.write(delta)
                sys.stdout.flush()
                emitido = True

        on_chunk_cb: Callable[[str], None] | None
        if escribir_chunk is not None:
            on_chunk_cb = _on_chunk_custom
        elif usar_stdout_stream:
            on_chunk_cb = _on_chunk_stdout
        else:
            on_chunk_cb = None

        def _salida_mecanica(linea: str) -> None:
            nonlocal en_linea
            _limpiar_indicador()
            if usar_stdout_stream:
                prefijo = "\n" if en_linea else ""
                sys.stdout.write(f"{prefijo}{linea}\n")
                sys.stdout.flush()
                en_linea = False
            elif escribir_chunk is not None:
                escribir_chunk(f"{linea}\n")
            else:
                escribir_linea(linea)

        ctx.salida_mecanica = _salida_mecanica
        kwargs_stream: dict[str, Any] = {"on_chunk": on_chunk_cb}
        if usar_stdout_stream and _acepta_on_actividad(ctx.procesar_stream):
            kwargs_stream["on_actividad"] = _on_actividad_stderr

        try:
            respuesta = ctx.procesar_stream(texto, **kwargs_stream)
        except ErrorLLM as e:
            ctx.salida_mecanica = None
            _limpiar_indicador()
            if emitido and usar_stdout_stream:
                sys.stdout.write("\n")
                sys.stdout.flush()
            escribir_linea(f"[error del modelo/endpoint] {e}")
            continue

        ctx.salida_mecanica = None
        _limpiar_indicador()
        if emitido:
            if usar_stdout_stream and en_linea:
                sys.stdout.write("\n")
                sys.stdout.flush()
            if respuesta.startswith("[error de unidad recuperable]"):
                escribir_linea(respuesta)
        else:
            escribir_linea(respuesta)
