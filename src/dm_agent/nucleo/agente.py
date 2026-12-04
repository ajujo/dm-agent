"""Agent loop mínimo del Director de Juego (F2.2; disciplina de tools en F6.1).

Flujo de un turno:

    usuario → registra en sesión → construye messages (system + historial)
    → ClienteLLM.chat(tools=[...])
      - si hay tool_calls: ejecuta cada una con RegistroHerramientas.dispatch_api,
        persiste call+result, reinyecta resultados y vuelve a llamar al LLM
      - si hay content normal sin tool_calls: si "parece" una tool call simulada
        en texto (F6.1), se reintenta una vez con un mensaje correctivo; si no,
        se devuelve y se persiste
    → protegido por max_iter_turno para no bucle-infinito

F6.1: algunos modelos, en vez de llamar a una tool real, escriben en el texto
un bloque tipo `[{"name": "ficha_leer", "arguments": {...}}]` que parece una
tool call pero no ejecuta nada. `_contiene_tool_call_simulada` detecta ese
patrón (sin intentar parsearlo ni ejecutarlo: sería peligroso) y dispara como
máximo un reintento corrector por turno.

F6.1.1: el mismo problema reaparece en formato XML/pseudo-call (por ejemplo
`<call:name="ficha_leer"><call:param="...">...</call:>`) o con etiquetas tipo
`<tool_call>`/`<tool>`. `_contiene_tool_call_simulada` se amplía para
reconocer también esos formatos, con la misma política: solo detectar y
avisar/reintentar, nunca parsear ni ejecutar.

F6.2: incluso con esa disciplina, modelos locales con muchas tools y schemas
complejos a la vez siguen fallando en emitir una tool call real. Antes de
cada turno, `_tools_para_turno` filtra las tools que se exponen al LLM según
la intención del mensaje (`seleccion_tools.seleccionar_tools_para_turno`):
menos tools por turno, más probabilidad de que el modelo elija una real. En
`--debug` siempre se imprime qué tools quedaron expuestas.

F6.3: tres fallos de robustez observados ya con tool calls reales (F6.2):
(a) el modelo repite la misma tool call (mismo nombre + mismos argumentos)
dos veces en el mismo turno → se ignora la repetición exacta sin volver a
ejecutar la tool; (b) el modelo termina el turno sin texto útil y sin
ninguna tool call → se devuelve un mensaje seguro en vez de un turno vacío;
(c) el usuario pide explícitamente una tool por su nombre API y el modelo no
la llama de verdad → un reintento corrector una vez, y si sigue sin
llamarla, un mensaje seguro que no afirma que se ejecutó.

F6.5.1: tras observar en pruebas reales que vLLM rechazaba la petición con
`ValueError: System message must be at the beginning.` (HTTP 400), se
confirmó por reproducción directa contra el endpoint que la plantilla de
chat de ese modelo rechaza **más de un mensaje `system`**, incluso si todos
van al principio. `system_prompt`, el bloque de memoria narrativa (F4.3) y
el bloque de contexto operativo (F6.5-B) ya no se envían como mensajes
`system` separados: `construir_mensajes_llm` los fusiona en un único
mensaje `system` inicial, y un assert centralizado (`_assert_system_al_principio`)
garantiza que nunca hay un `system` después del primer mensaje no-system.

F6.5.2a: QA post-F6.5.1 detectó un nuevo formato de pseudo-tool-call que no
estaba siendo detectado: llamadas estilo función con kwargs, por ejemplo
`combate_atacar(campaña_id="campana_demo", personaje_id="tyr")`.
`_contiene_tool_call_simulada` se amplía para reconocer también este patrón
(nombre + paréntesis + al menos un `clave=valor`), con la misma política:
solo detectar y avisar/reintentar, nunca parsear ni ejecutar.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.gestor import ErrorEstado
from dm_agent.herramientas.registro import HerramientaNoRegistrada, RegistroHerramientas
from dm_agent.llm.cliente import ClienteLLM, ErrorRespuestaLLM, RespuestaLLM, ToolCall
from dm_agent.llm.streaming import ChunkTexto, FinRespuesta, FragmentoToolCall
from dm_agent.memoria.contexto import ConstructorContextoMemoria
from dm_agent.memoria.contexto_guion import ConstructorContextoGuion
from dm_agent.nucleo.barrera_stream import BarreraStream
from dm_agent.nucleo.contexto_operativo import (
    cargar_ficha_activa,
    combate_en_curso,
    construir_bloque_contexto_operativo,
    construir_bloque_estado_actual,
    construir_bloque_personaje_activo,
)
from dm_agent.nucleo.contexto_prompt import (
    PlanContextoSystem,
    SkillsInput,
    construir_reglas_dm,
    validar_invariante_system_unico,
)
from dm_agent.nucleo.disclosure import ContextoGuion
from dm_agent.nucleo.seleccion_tools import (
    TOOLS_CONDICIONES,
    FaseRouter,
    seleccionar_tools_para_turno,
    seleccionar_tools_por_fase,
)
from dm_agent.nucleo.telemetria import formatear_mecanica
from dm_agent.persistencia.sesion import Sesion

_PATRON_TOOL_CALL_SIMULADA = re.compile(
    r'"name"\s*:\s*"[^"]+"\s*,\s*"arguments"\s*:'
    r'|"arguments"\s*:\s*\{.*?\}\s*,\s*"name"\s*:\s*"[^"]+"'
    r"|<call:name\s*="
    r"|<call:param\s*="
    r"|</call:>"
    r"|<tool_call\b"
    r"|<tool>"
    r"|(?:combate_|condiciones_|hp_xp_|dados_|ficha_|inventario_|narrativa_|resumen_|sesion_|consecuencia_)"
    r"\w*\([^)]*\b\w+\s*=\s*(?:\"[^\"]*\"|\'[^\']*\'|[^\s,)]+)",
    re.DOTALL,
)

_MENSAJE_CORRECTIVO_TOOL_SIMULADA = (
    "Has escrito una llamada a herramienta como texto. Eso está prohibido.\n\n"
    "No escribas JSON de tool calls.\n"
    'No escribas XML/pseudo-calls como <call:name="...">.\n'
    "No escribas <tool_call> ni formatos similares.\n"
    'No escribas llamadas estilo función como nombre_funcion(clave="valor").\n\n'
    "Si necesitas usar una herramienta, debes llamar a la tool real mediante el sistema "
    "de tools.\n"
    "Reintenta ahora usando una tool call real o responde que no puedes."
)


def _contiene_tool_call_simulada(texto: str) -> bool:
    """Detecta una tool call simulada como texto: JSON tipo {"name": ..., "arguments": ...},
    XML/pseudo-call tipo <call:name="...">, <call:param="...">, </call:>, <tool_call>, <tool>,
    o llamadas estilo función con prefijo conocido como combate_atacar(clave="valor").

    Las llamadas estilo función requieren un prefijo de tool conocido
    (combate_, condiciones_, hp_xp_, dados_, ficha_, inventario_, narrativa_,
    resumen_, sesion_, consecuencia_; solo prefijos canónicos, sin aliases)
    para evitar falsos positivos con texto narrativo como "el mago lanzó
    congelación (nivel=3)".

    Deliberadamente no intenta parsear ni ejecutar ese contenido: solo lo
    detecta para poder avisar/reintentar.
    """
    return bool(_PATRON_TOOL_CALL_SIMULADA.search(texto))


def _es_error_json_tool_call(err: ErrorRespuestaLLM) -> bool:
    msg = str(err).lower()
    return "tool_call" in msg and ("json" in msg or "objeto" in msg or "argument" in msg)


_MENSAJE_JSON_TOOL_INVALIDO = (
    "La llamada a herramienta anterior tenía argumentos JSON mal formados ({err}). "
    "Reenvía la llamada con un objeto JSON válido o narra la escena sin llamar a herramientas."
)

_MAX_RONDAS_SIN_PROGRESO = 2
_MENSAJE_SIN_PROGRESO_TOOLS = (
    "Las herramientas fallaron o se repitieron sin resultado. No vuelvas a llamarlas: "
    "narra la escena con la información disponible y propón al jugador cómo continuar."
)

_MENSAJE_TOOL_EXPLICITA_NO_EJECUTADA = (
    "El usuario ha pedido explícitamente usar la herramienta {nombre}, pero no la has "
    "llamado realmente. Debes llamar esa herramienta real mediante el sistema de tools. "
    "No escribas JSON, XML ni texto explicando la llamada. Si no puedes llamarla, responde "
    "claramente que no puedes."
)

_MENSAJE_RESPUESTA_VACIA = (
    "No he recibido una respuesta útil del modelo ni se ha ejecutado ninguna herramienta. "
    "Repite la instrucción de forma más directa o usa una sola herramienta."
)

# F6.5.3a: fallback enriquecido cuando una tool se ejecutó pero el modelo
# no generó narración posterior.
_MENSAJE_RESPUESTA_VACIA_CON_TOOL = (
    "La herramienta {tool} se ejecutó correctamente, pero el modelo no generó una "
    "narración posterior. Consulta el resultado anterior o usa /estado, /combate o "
    "/turno para continuar."
)


def _mensajes_desde_plan(
    plan: PlanContextoSystem,
    historial: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Construye `messages` desde `PlanContextoSystem` preservando F6.5.1."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": plan.render_system()}]
    messages.extend(dict(m) for m in historial)
    _assert_system_al_principio(messages)
    validar_invariante_system_unico(messages)
    return messages


def construir_mensajes_llm(
    system_prompt: str,
    bloque_memoria: str,
    bloque_contexto: str,
    historial: list[dict[str, Any]],
    *,
    bloque_guion: str = "",
    skills_activas: SkillsInput = (),
) -> list[dict[str, Any]]:
    """Construye la lista de `messages` a enviar al LLM con un único mensaje
    `system` al principio (F6.5.1) mediante `PlanContextoSystem` (DM-12).
    """
    plan = PlanContextoSystem.desde_partes(
        system_prompt,
        skills_activas=skills_activas,
        bloque_memoria=bloque_memoria,
        bloque_guion=bloque_guion,
        bloque_operativo=bloque_contexto,
    )
    return _mensajes_desde_plan(plan, historial)


def _assert_system_al_principio(messages: list[dict[str, Any]]) -> None:
    """Invariante F6.5.1: ningún mensaje `system` puede aparecer después del
    primer mensaje no-`system`. Protege contra regresiones futuras que
    vuelvan a romper el chat template de modelos como vLLM+Qwen3."""
    visto_no_system = False
    for m in messages:
        if m["role"] == "system":
            assert not visto_no_system, "mensaje system después de un mensaje no-system"
        else:
            visto_no_system = True


def _tool_mencionada_no_ejecutada(
    entrada_usuario: str, nombres_expuestos: list[str], nombres_ejecutados: set[str]
) -> str | None:
    """Si el usuario nombró explícitamente (por su nombre API) alguna de las
    tools expuestas en este turno y esa tool todavía no se ha ejecutado de
    verdad, devuelve su nombre. `None` si no hay ninguna tool mencionada
    pendiente."""
    texto = entrada_usuario.lower()
    for nombre in nombres_expuestos:
        if nombre in nombres_ejecutados:
            continue
        if nombre.lower() in texto:
            return nombre
    return None


class AgenteDM:
    def __init__(
        self,
        cliente: ClienteLLM,
        registro: RegistroHerramientas,
        sesion: Sesion,
        *,
        system_prompt: str,
        max_iter_turno: int = 8,
        debug: bool = False,
        constructor_memoria: ConstructorContextoMemoria | None = None,
        constructor_guion: ConstructorContextoGuion | None = None,
        campaña_id: str | None = None,
        gestor_combate: GestorCombateNarrativo | None = None,
        skills_activas: SkillsInput = (),
        gestor_estado: Any | None = None,
    ) -> None:
        self.cliente = cliente
        self.registro = registro
        self.sesion = sesion
        self.system_prompt = system_prompt
        self.max_iter_turno = max(1, max_iter_turno)
        self.debug = debug
        # Inyección de memoria narrativa (F4.3): solo si hay constructor y campaña.
        self.constructor_memoria = constructor_memoria
        # Divulgación progresiva (R2 W4): proyección filtrada del guion, opcional.
        self.constructor_guion = constructor_guion
        self.campaña_id = campaña_id
        # Contexto operativo activo (F6.5-B): solo si hay gestor y campaña.
        self.gestor_combate = gestor_combate
        self.skills_activas = skills_activas
        self.gestor_estado = gestor_estado
        self.ultimo_prefix_hash: str | None = None
        self.on_mecanica: Callable[[str], None] | None = None

    def notificar_mecanica(self, nombre_api: str, args: dict[str, Any], resultado: Any) -> None:
        """Emite la línea de telemetría `[mecánica]` de una tool real ya ejecutada."""
        if self.on_mecanica is None or not isinstance(resultado, dict):
            return
        linea = formatear_mecanica(nombre_api, args, resultado)
        if linea:
            self.on_mecanica(linea)

    # -- Construcción de messages ---------------------------------------------

    def plan_contexto(self) -> PlanContextoSystem:
        """Construye el plan ordenado del único mensaje `system` (DM-12)."""
        return PlanContextoSystem.desde_partes(
            self.system_prompt,
            skills_activas=self.skills_activas,
            bloque_memoria=self._bloque_memoria(),
            bloque_guion=self._bloque_guion(),
            bloque_operativo=self._bloque_reglas_y_operativo(),
        )

    def _messages_base(self) -> list[dict[str, Any]]:
        """System prompt + historial narrativo (solo turnos user/assistant).

        Los eventos `tool_call`/`tool_result` persistidos NO se reinyectan entre
        turnos en esta versión mínima; el round-trip de tools vive solo dentro
        del turno en curso.

        El prefijo estable y los bloques dinámicos se fusionan en un único
        mensaje `system` inicial vía `PlanContextoSystem` (F6.5.1 / DM-12).
        """
        historial: list[dict[str, Any]] = []
        for ev in self.sesion.historial():
            tipo = ev.get("tipo")
            if tipo == "user":
                historial.append({"role": "user", "content": ev.get("content", "")})
            elif tipo == "assistant":
                contenido = ev.get("content")
                if contenido:
                    historial.append({"role": "assistant", "content": contenido})
        plan = self.plan_contexto()
        self.ultimo_prefix_hash = plan.prefix_hash
        return _mensajes_desde_plan(plan, historial)

    def _bloque_reglas_y_operativo(self) -> str:
        """Reglas anti-teatro (DM-18c) + contexto operativo, solo con campaña activa."""
        operativo = self._bloque_contexto_operativo()
        if not self.campaña_id:
            return operativo
        reglas = construir_reglas_dm(guion_activo=self._hay_guion_activo())
        return f"{reglas}\n\n{operativo}" if operativo else reglas

    def _bloque_guion(self) -> str:
        """Bloque de guion permitido (R2 W4), o "" si no procede.

        La proyección se construye con el choke point único (`proyectar`) dentro del
        constructor, que solo acepta/produce `ContextoGuion`: el `GuionAventura` crudo
        nunca llega a `construir_mensajes_llm`.
        """
        if self.constructor_guion is None or not self.campaña_id:
            return ""
        contexto = self.constructor_guion.contexto_dm(self.campaña_id)
        if contexto is None:
            return ""
        return self.constructor_guion.construir_bloque_dm(contexto)

    def _bloque_memoria(self) -> str:
        """Bloque de memoria narrativa a inyectar, o "" si no procede."""
        if self.constructor_memoria is None or not self.campaña_id:
            return ""
        return self.constructor_memoria.construir_bloque_memoria(self.campaña_id)

    def _bloque_contexto_operativo(self) -> str:
        """Bloque de contexto operativo activo (F6.5-B), o "" si no procede."""
        if not self.campaña_id:
            return ""
        partes: list[str] = []
        if self.gestor_combate is not None:
            partes.append(construir_bloque_contexto_operativo(self.gestor_combate, self.campaña_id))
        if self.gestor_estado is not None:
            personaje = construir_bloque_personaje_activo(self.gestor_estado, self.campaña_id)
            if personaje:
                partes.append(personaje)
        if self.gestor_estado is not None or self.gestor_combate is not None:
            partes.append(
                construir_bloque_estado_actual(
                    self.campaña_id,
                    gestor_estado=self.gestor_estado,
                    gestor_combate=self.gestor_combate,
                    contexto_guion=self._contexto_guion(),
                )
            )
        return "\n\n".join(partes)

    # -- Ejecución de una tool call -------------------------------------------

    def _ejecutar_tool_call(self, tc: ToolCall) -> tuple[dict[str, Any], bool]:
        """Devuelve (resultado, ok). Nunca lanza: una tool desconocida o un
        fallo se convierten en un resultado de error controlado."""
        try:
            self.registro.nombre_api_a_interno(tc.nombre_api)
        except HerramientaNoRegistrada:
            return ({"error": f"herramienta desconocida: {tc.nombre_api}"}, False)

        try:
            res = self.registro.dispatch_api(tc.nombre_api, ctx=None, **tc.argumentos)
        except TypeError as e:
            return ({"error": f"argumentos inválidos para {tc.nombre_api}: {e}"}, False)
        except Exception as e:  # noqa: BLE001 - el bucle no puede morir por una tool
            # [v3:F1] Supervivencia de sesión. No se captura `Exception` por gusto:
            # una mutación que ya escribió el estado y cayó en el `append` levanta
            # `OSError`, y si eso matara el proceso se perdería la sesión entera por un
            # hecho no escrito. Con `ok=False` el bucle sigue vivo y el
            # `transicion_pendiente.json` queda para que el paso 0 de la siguiente
            # llamada (o el arranque) recupere el evento.
            #
            # La semántica es honesta pero imprecisa para el LLM: `ok=False` puede
            # significar «no pasó nada» o «la mutación SÍ se aplicó y falta su
            # evento». Se distingue por el pendiente, no por el mensaje, y por eso el
            # texto lo dice: afirmar «no se aplicó» sería mentira la mitad de las veces.
            # `ToolAbortada` (transición abortada antes de escribir) cae aquí igual:
            # para el LLM los dos son «esta tool no produjo resultado».
            return (
                {
                    "error": f"fallo al ejecutar {tc.nombre_api}: {e}",
                    "aviso": (
                        "la mutación pudo haberse aplicado; el evento correspondiente "
                        "queda pendiente de reparación en la próxima operación"
                    ),
                },
                False,
            )

        if res.ok:
            return (res.datos, True)
        return ({"error": "; ".join(res.errores) or "tool falló"}, False)

    # -- Selección contextual de tools (F6.2) -----------------------------------

    def _tools_para_turno(self, entrada_usuario: str) -> list[dict[str, Any]] | None:
        """Filtra las tools que se exponen al LLM en este turno.

        Con guion activo (DM-18d) decide la **fase real** (combate en curso o no): su
        núcleo jugable se expone siempre y las palabras clave solo añaden extras. Sin
        guion, router por intención (F6.2); si no hay intención clara, todas las tools
        salvo `TOOLS_CONDICIONES`, que requieren selección explícita (G1).
        """
        todas = self.registro.esquemas_disponibles(ctx=None)
        if self._hay_guion_activo():
            nombres_relevantes: frozenset[str] | None = seleccionar_tools_por_fase(
                self._fase_router(),
                entrada_usuario,
                lanza_conjuros=self._personaje_lanza_conjuros(),
            )
        else:
            nombres_relevantes = seleccionar_tools_para_turno(entrada_usuario)
        if nombres_relevantes is None:
            seleccionadas = [t for t in todas if t["function"]["name"] not in TOOLS_CONDICIONES]
        else:
            seleccionadas = [t for t in todas if t["function"]["name"] in nombres_relevantes]
        if self.debug:
            nombres = [t["function"]["name"] for t in seleccionadas]
            print(f"[debug] tools expuestas: {', '.join(nombres) if nombres else '(ninguna)'}")
        return seleccionadas or None

    def _contexto_guion(self) -> ContextoGuion | None:
        if self.constructor_guion is None or not self.campaña_id:
            return None
        try:
            return self.constructor_guion.contexto_dm(self.campaña_id)
        except (ErrorEstado, OSError, ValueError):
            return None

    def _hay_guion_activo(self) -> bool:
        return self._contexto_guion() is not None

    def _fase_router(self) -> FaseRouter:
        if (
            self.gestor_combate is not None
            and self.campaña_id
            and combate_en_curso(self.gestor_combate, self.campaña_id) is not None
        ):
            return FaseRouter.COMBATE
        return FaseRouter.EXPLORACION

    def _personaje_lanza_conjuros(self) -> bool:
        if self.gestor_estado is None or not self.campaña_id:
            return False
        ficha = cargar_ficha_activa(self.gestor_estado, self.campaña_id)
        return ficha is not None and bool(ficha.huecos_conjuro_max or ficha.conjuros_conocidos)

    def _registrar_usuario_idempotente(self, entrada_usuario: str) -> None:
        """Evita duplicar la línea `user` al reintentar un turno interrumpido por error."""
        historial = self.sesion.historial()
        if historial:
            ultimo = historial[-1]
            if ultimo.get("tipo") == "user" and ultimo.get("content") == entrada_usuario:
                return
        self.sesion.registrar_usuario(entrada_usuario)

    def _mensaje_correctivo_tool_explicita(self, tool_pendiente: str) -> str:
        mensaje = _MENSAJE_TOOL_EXPLICITA_NO_EJECUTADA.format(nombre=tool_pendiente)
        bloque_contexto = self._bloque_contexto_operativo()
        if bloque_contexto:
            return f"{mensaje}\n\n{bloque_contexto}"
        return mensaje

    def _mensaje_respuesta_vacia(self, nombres_tools_ejecutadas: set[str]) -> str:
        if nombres_tools_ejecutadas:
            ultima_tool = list(nombres_tools_ejecutadas)[-1]
            return _MENSAJE_RESPUESTA_VACIA_CON_TOOL.format(tool=ultima_tool)
        return _MENSAJE_RESPUESTA_VACIA

    def _ejecutar_ronda_tools(
        self,
        resp: RespuestaLLM,
        messages: list[dict[str, Any]],
        tool_calls_ejecutadas: set[tuple[str, str]],
        nombres_tools_ejecutadas: set[str],
    ) -> bool:
        """Reinyecta `tool_calls`, ejecuta tools nuevas y añade mensajes `role='tool'`.

        Devuelve `True` si alguna tool se ejecutó con éxito en esta ronda.
        """
        progreso = False
        messages.append(
            {
                "role": "assistant",
                "content": resp.content,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.nombre_api, "arguments": tc.argumentos_json},
                    }
                    for tc in resp.tool_calls
                ],
            }
        )

        for tc in resp.tool_calls:
            clave = (tc.nombre_api, json.dumps(tc.argumentos, sort_keys=True))
            if clave in tool_calls_ejecutadas:
                # F6.3-A: misma tool + mismos argumentos ya ejecutada en este turno.
                if self.debug:
                    print(f"[debug] tool duplicada ignorada: {tc.nombre_api}({tc.argumentos})")
                resultado_dup = {
                    "aviso": (
                        f"tool duplicada ignorada: {tc.nombre_api} ya se ejecutó con estos "
                        "mismos argumentos en este turno"
                    )
                }
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.nombre_api,
                        "content": json.dumps(resultado_dup, ensure_ascii=False),
                    }
                )
                continue

            tool_calls_ejecutadas.add(clave)
            self.sesion.registrar_tool_call(tc.nombre_api, tc.argumentos)
            resultado, ok = self._ejecutar_tool_call(tc)
            nombres_tools_ejecutadas.add(tc.nombre_api)
            progreso = progreso or ok
            self.sesion.registrar_tool_result(tc.nombre_api, resultado, ok=ok)
            if ok:
                self.notificar_mecanica(tc.nombre_api, tc.argumentos, resultado)
            if self.debug:
                print(f"[debug] tool {tc.nombre_api}({tc.argumentos}) -> ok={ok} {resultado}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "name": tc.nombre_api,
                    "content": json.dumps(resultado, ensure_ascii=False),
                }
            )
        return progreso

    # -- Turno completo --------------------------------------------------------

    def responder(self, entrada_usuario: str) -> str:
        self._registrar_usuario_idempotente(entrada_usuario)
        messages = self._messages_base()
        tools = self._tools_para_turno(entrada_usuario)
        nombres_expuestos = [t["function"]["name"] for t in (tools or [])]
        reintento_simulada_usado = False
        reintento_tool_explicita_usado = False
        # (nombre_api, argumentos_json_normalizados) ya ejecutados en este turno (F6.3-A).
        tool_calls_ejecutadas: set[tuple[str, str]] = set()
        nombres_tools_ejecutadas: set[str] = set()
        rondas_sin_progreso = 0

        for _ in range(self.max_iter_turno):
            try:
                resp = self.cliente.chat(messages, tools=tools)
            except ErrorRespuestaLLM as err:
                if not _es_error_json_tool_call(err):
                    raise
                rondas_sin_progreso += 1
                if rondas_sin_progreso >= _MAX_RONDAS_SIN_PROGRESO:
                    tools = None
                messages.append(
                    {"role": "user", "content": _MENSAJE_JSON_TOOL_INVALIDO.format(err=err)}
                )
                continue

            if not resp.tiene_tool_calls:
                content = resp.content or ""
                if _contiene_tool_call_simulada(content):
                    if self.debug:
                        print(
                            "[debug] posible tool call simulada en texto; "
                            "no se ha ejecutado ninguna herramienta"
                        )
                    if not reintento_simulada_usado:
                        reintento_simulada_usado = True
                        messages.append({"role": "assistant", "content": content})
                        messages.append(
                            {"role": "user", "content": _MENSAJE_CORRECTIVO_TOOL_SIMULADA}
                        )
                        continue
                    self.sesion.registrar_asistente(content)
                    return content

                # F6.3-C: el usuario pidió explícitamente una tool expuesta y no se
                # ha ejecutado de verdad todavía → reintento corrector una vez.
                tool_pendiente = _tool_mencionada_no_ejecutada(
                    entrada_usuario, nombres_expuestos, nombres_tools_ejecutadas
                )
                if tool_pendiente is not None:
                    if not reintento_tool_explicita_usado:
                        reintento_tool_explicita_usado = True
                        if self.debug:
                            print(
                                "[debug] tool explícita mencionada pero no ejecutada: "
                                f"{tool_pendiente}"
                            )
                        mensaje_correctivo = self._mensaje_correctivo_tool_explicita(tool_pendiente)
                        messages.append({"role": "assistant", "content": content})
                        messages.append({"role": "user", "content": mensaje_correctivo})
                        continue
                    mensaje_final = (
                        f"No se ha podido ejecutar la herramienta solicitada: {tool_pendiente}."
                    )
                    self.sesion.registrar_asistente(mensaje_final)
                    return mensaje_final

                # F6.3-B: ni texto útil ni tool calls → mensaje seguro, no un turno vacío.
                if not content.strip():
                    if self.debug:
                        print("[debug] respuesta vacía del modelo sin tool calls")
                    # F6.5.3a: si se ejecutó una tool, usar fallback enriquecido.
                    mensaje = self._mensaje_respuesta_vacia(nombres_tools_ejecutadas)
                    self.sesion.registrar_asistente(mensaje)
                    return mensaje

                self.sesion.registrar_asistente(content)
                return content

            progreso = self._ejecutar_ronda_tools(
                resp, messages, tool_calls_ejecutadas, nombres_tools_ejecutadas
            )
            rondas_sin_progreso = 0 if progreso else rondas_sin_progreso + 1
            if rondas_sin_progreso >= _MAX_RONDAS_SIN_PROGRESO and tools is not None:
                tools = None
                messages.append({"role": "user", "content": _MENSAJE_SIN_PROGRESO_TOOLS})

        # Se alcanzó el límite de iteraciones sin respuesta final.
        aviso = (
            "[El Director se ha enredado resolviendo herramientas y ha alcanzado el "
            f"límite de {self.max_iter_turno} iteraciones en este turno. Reformula tu acción.]"
        )
        self.sesion.registrar_asistente(aviso)
        return aviso

    def responder_stream(
        self,
        entrada_usuario: str,
        on_chunk: Callable[[str], None] | None = None,
        on_actividad: Callable[[], None] | None = None,
    ) -> str:
        """Ejecuta el turno en streaming SSE con barrera mecánica (DM-13 / DM-18b).

        Con tools activas el texto se retiene solo mientras haya ambigüedad de
        `tool_calls`/pseudo-calls (`BarreraStream`); en cuanto la ronda es claramente
        narrativa se vuelca el buffer y los deltas siguientes salen en vivo a `on_chunk`.
        `on_actividad` se invoca al empezar cada ronda de herramientas.
        """

        def _emitir(texto: str) -> None:
            if on_chunk is not None and texto:
                on_chunk(texto)

        self._registrar_usuario_idempotente(entrada_usuario)
        messages = self._messages_base()
        tools = self._tools_para_turno(entrada_usuario)
        nombres_expuestos = [t["function"]["name"] for t in (tools or [])]
        reintento_simulada_usado = False
        reintento_tool_explicita_usado = False
        tool_calls_ejecutadas: set[tuple[str, str]] = set()
        nombres_tools_ejecutadas: set[str] = set()

        rondas_sin_progreso = 0
        emitidos_turno: list[str] = []

        for _ in range(self.max_iter_turno):
            barrera = BarreraStream(
                en_vivo=tools is None,
                es_pseudo_call=_contiene_tool_call_simulada,
                previos=emitidos_turno,
            )
            resp: RespuestaLLM | None = None

            try:
                for evento in self.cliente.chat_stream(messages, tools=tools):
                    if isinstance(evento, ChunkTexto):
                        _emitir(barrera.texto(evento.delta))
                    elif isinstance(evento, FragmentoToolCall):
                        barrera.bloquear()
                    elif isinstance(evento, FinRespuesta):
                        resp = evento.respuesta
            except ErrorRespuestaLLM as err:
                if not _es_error_json_tool_call(err) or barrera.emitido:
                    raise
                rondas_sin_progreso += 1
                if rondas_sin_progreso >= _MAX_RONDAS_SIN_PROGRESO:
                    tools = None
                messages.append(
                    {"role": "user", "content": _MENSAJE_JSON_TOOL_INVALIDO.format(err=err)}
                )
                continue
            emitido_en_vivo = barrera.emitido
            if barrera.texto_emitido:
                emitidos_turno.append(barrera.texto_emitido)

            if resp is None:
                raise ErrorRespuestaLLM("el flujo SSE terminó sin evento FinRespuesta")

            if resp.tiene_tool_calls:
                if on_actividad is not None:
                    on_actividad()
                progreso = self._ejecutar_ronda_tools(
                    resp, messages, tool_calls_ejecutadas, nombres_tools_ejecutadas
                )
                rondas_sin_progreso = 0 if progreso else rondas_sin_progreso + 1
                if rondas_sin_progreso >= _MAX_RONDAS_SIN_PROGRESO and tools is not None:
                    tools = None
                    messages.append({"role": "user", "content": _MENSAJE_SIN_PROGRESO_TOOLS})
                continue

            content = "" if resp.finish_reason == "tool_calls" else (resp.content or "")

            if _contiene_tool_call_simulada(content) and not emitido_en_vivo:
                if self.debug:
                    print(
                        "[debug] posible tool call simulada en texto; "
                        "no se ha ejecutado ninguna herramienta"
                    )
                if not reintento_simulada_usado:
                    reintento_simulada_usado = True
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": _MENSAJE_CORRECTIVO_TOOL_SIMULADA})
                    continue
                self.sesion.registrar_asistente(content)
                return content

            tool_pendiente = _tool_mencionada_no_ejecutada(
                entrada_usuario, nombres_expuestos, nombres_tools_ejecutadas
            )
            if tool_pendiente is not None:
                if not reintento_tool_explicita_usado:
                    reintento_tool_explicita_usado = True
                    if self.debug:
                        print(
                            f"[debug] tool explícita mencionada pero no ejecutada: {tool_pendiente}"
                        )
                    mensaje_correctivo = self._mensaje_correctivo_tool_explicita(tool_pendiente)
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": mensaje_correctivo})
                    continue
                mensaje_final = (
                    f"No se ha podido ejecutar la herramienta solicitada: {tool_pendiente}."
                )
                if not emitido_en_vivo:
                    _emitir(mensaje_final)
                self.sesion.registrar_asistente(mensaje_final)
                return mensaje_final

            if not content.strip():
                if self.debug:
                    print("[debug] respuesta vacía del modelo sin tool calls")
                mensaje = self._mensaje_respuesta_vacia(nombres_tools_ejecutadas)
                if not emitido_en_vivo:
                    _emitir(mensaje)
                self.sesion.registrar_asistente(mensaje)
                return mensaje

            for pendiente in barrera.cierre(content):
                _emitir(pendiente)

            self.sesion.registrar_asistente(content)
            return content

        aviso = (
            "[El Director se ha enredado resolviendo herramientas y ha alcanzado el "
            f"límite de {self.max_iter_turno} iteraciones en este turno. Reformula tu acción.]"
        )
        _emitir(aviso)
        self.sesion.registrar_asistente(aviso)
        return aviso
