"""Turno durable productivo (W9): NORMAL / TOOL / CONTROL_* sobre el coordinador.

Este módulo es el **consumer productivo** de las capas ya cerradas:

- **W4** `CoordinadorUnidad` (BEGIN/JOIN, productores, recovery, clean-abort);
- **W5** COMMIT (`preparar_commit`/`commit_unidad`) y `turno.confirmar` **INTERNAL**
  (el coordinador la despacha por la vía programática; el bucle **nunca** la llama por
  `dispatch_api` EXTERNAL, NK11.1/NK11.8);
- **W6** productores físicos `S`/`N`/`E`/CREATE;
- **W7** `LLMToolBatch` + `ToolInvocationPlan` + `RegistroPlanificadores` + recovery;
- **W8a/W8b** FASE 0 (schema/capacidad/binding) y el gate `INTERNAL`.

**Frontera de la wave.** W9 **conecta** estas capas al bucle: FASE 0 antes del BEGIN,
`BEGIN` externo único, `ctx.tx` compartido por el turno, batch durable del LLM, plan por
invocación, APPLY ruteado, `S.tool_result` desde la receta, cierre de ejecución y COMMIT.
**No** reimplementa ninguna de esas autoridades.

**Boundary honesto (bloque C/D).** El kernel exige que **toda** escritura real de una tool
aparezca preinscrita como `EfectoPersistido` (NK4.7-quater). W7 extrajo los primeros
planificadores **puros** (`consecuencia.resolver_caida`, `exploracion.resolver_accion`,
`exploracion.tirada_habilidad`, `escena.transicionar`) y W9 completó el routing de las tools
`PUBLIC` mutantes reales. Una tool **sin planificador puro** (nueva, no registrada) no puede
sellar su `S.tool_result` antes de ejecutarla; el kernel (NK4.7-bis regla 8) manda **STOP**
en ese caso. Aquí se materializa como `ErrorImpactoArquitecturaPlan`: la unidad **no** se abre
con una tool no separable, en vez de mutar por una vía oculta.

Autoridad: kernel R1-05 NK3/NK3-ter/NK4.6/NK4.7-bis/NK4.8/NK8.2/NK8.4/NK11.1/NK11.8/NK9;
PLAN §W9.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.aventura import AventuraEstado, evento_aventura_estado_cambiado
from dm_agent.esquemas.guion_validacion import ErrorGuion
from dm_agent.esquemas.unidad import FaseEjecucion, Invocacion
from dm_agent.estado.commit import ErrorCommit
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    ErrorUnidadDesincronizada,
    Llamador,
    bootstrap_clase_a,
    recuperar_bootstrap_clase_a,
)
from dm_agent.estado.gestor import (
    ErrorEstadoInvalido,
    ErrorEstadoNoEncontrado,
    GestorEstado,
)
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    ErrorPlanificacionUnidad,
    LlamadaLLM,
    PlanInvocacion,
    RegistroPlanificadores,
    construir_llm_tool_batch,
)
from dm_agent.herramientas.base import CAPACIDAD_INTERNAL, capacidad_de
from dm_agent.herramientas.planificadores import crear_registro_planificadores
from dm_agent.herramientas.planificadores_dominio import (
    plan_dominio,
    transicion_aventura_actualizar_estado,
)
from dm_agent.herramientas.planificadores_lectura import crear_registro_planificadores_lectura
from dm_agent.herramientas.registro import HerramientaNoRegistrada
from dm_agent.llm.cliente import ErrorLLM, ErrorRespuestaLLM, ToolCall
from dm_agent.nucleo.agente import (
    _MAX_RONDAS_SIN_PROGRESO,
    _MENSAJE_JSON_TOOL_INVALIDO,
    _contiene_tool_call_simulada,
    _es_error_json_tool_call,
)
from dm_agent.nucleo.binding_campana import (
    MOTIVO_RECHAZO_IDENTIDAD,
    _es_id_canonico,
    aventura_ligada_a,
    validar_binding_de_despacho,
)
from dm_agent.nucleo.guarda_ataque import (
    TOOL_ATAQUE,
    TOOLS_CON_MECANICA_DE_JUGADOR,
    GuardaAtaque,
    ObjetivoAmbiguo,
    evaluar_guarda_ataque,
    guarda_vigente,
    narracion_de_respaldo,
)

__all__ = [
    "ErrorTurnoDurable",
    "ErrorImpactoArquitecturaPlan",
    "TurnoDurable",
]


class ErrorTurnoDurable(Exception):
    """Error base del turno durable (W9)."""


class ErrorImpactoArquitecturaPlan(ErrorTurnoDurable):
    """Una tool mutante real no es separable PLAN→APPLY (NK4.7-bis regla 8).

    `TOOL PLAN ARCHITECTURE IMPACT SUSPECTED`: se nombra la herramienta concreta y se
    **fail-closed** (cero mutación oculta), en vez de dejar que un writer directo burle el
    plan. No es una degradación silenciosa: la unidad no se abre.
    """

    def __init__(self, tool: str) -> None:
        self.tool = tool
        super().__init__(
            f"TOOL PLAN ARCHITECTURE IMPACT SUSPECTED: la tool {tool!r} no tiene planificador "
            "puro y su APPLY no puede separarse de su resultado sin cambiar el comportamiento "
            "de producto (NK4.7-bis regla 8). Toda `PUBLIC` mutante real está ruteada por un "
            "planificador puro; una tool nueva sin planner es de su propia wave. Fail-closed: "
            "cero mutación oculta."
        )


#: Mensaje de cierre cuando el modelo alcanza el máximo de iteraciones sin respuesta.
_AVISO_LIMITE = (
    "[El Director se ha enredado resolviendo herramientas y ha alcanzado el límite de "
    "iteraciones en este turno. Reformula tu acción.]"
)
#: Mensaje seguro para una respuesta vacía sin tool calls (F6.3-B).
_AVISO_VACIO = (
    "No he recibido una respuesta útil del modelo ni se ha ejecutado ninguna herramienta. "
    "Repite la instrucción de forma más directa o usa una sola herramienta."
)
#: Cierre degradado de un turno previo interrumpido cuyo endpoint sigue fallando al reanudar.
_AVISO_TURNO_INTERRUMPIDO = (
    "[El turno anterior quedó interrumpido por un fallo del modelo/endpoint y se ha cerrado "
    "sin respuesta del Director. Repite tu acción.]"
)


def _fallo_de_tool(resultado: dict[str, Any]) -> bool:
    return bool(resultado.get("error") or resultado.get("errores"))


def _ahora() -> str:
    """Timestamp sellado **una vez** para el plan/commit (nunca deriva identidad, NK1.10)."""
    return datetime.now(UTC).isoformat()


def bootstrap_campaña(
    *,
    raiz_storage: Path | str,
    campaña_id: str,
    registro: Any | None,
    timestamp: str,
) -> str:
    """Bootstrap `CONTROL_BOOTSTRAP CLASE-A` por el borde (NK11.3).

    Construye el `CoordinadorUnidad` con el ejecutor de replay real y la seam INTERNAL
    del registro (NK11.8) —la misma que usa `TurnoDurable`— y delega en
    `bootstrap_clase_a`. Devuelve el id de la sesión inicial creada y activada.
    """
    registro_obj = getattr(registro, "dispatch_interno", None)
    co = CoordinadorUnidad(
        raiz_storage,
        campaña_id,
        ejecutor_replay=EjecutorReplayReal(raiz_storage, campaña_id),
        despachador_interno=registro_obj,
    )
    return bootstrap_clase_a(co, timestamp=timestamp).sesion_id


def recuperar_bootstrap_campaña(
    *,
    raiz_storage: Path | str,
    campaña_id: str,
    registro: Any | None,
    timestamp: str,
) -> str:
    """`RECUPERAR_BOOTSTRAP_CLASE_A` por el borde productivo (NK11.3).

    Reconstruye la `U CONTROL_BOOTSTRAP` interrumpida reutilizando el **owner único**
    `recuperar_bootstrap_clase_a`: re-adjudica cada efecto, cierra y commitea **una** vez.
    No abre una segunda `U` ni exige `M` como precondición (el bootstrap puede ser quien
    aún deba crearlo). Misma seam INTERNAL del registro (NK11.8) que `bootstrap_campaña`.
    """
    registro_obj = getattr(registro, "dispatch_interno", None)
    co = CoordinadorUnidad(
        raiz_storage,
        campaña_id,
        ejecutor_replay=EjecutorReplayReal(raiz_storage, campaña_id),
        despachador_interno=registro_obj,
    )
    return recuperar_bootstrap_clase_a(co, timestamp=timestamp).sesion_id


_MENSAJE_FORZAR_ATAQUE = (
    "El jugador ha atacado y no has ejecutado ninguna acción de combate: nada ha ocurrido "
    "todavía. Llama ahora a la herramienta {tool} con estos argumentos: {args}. No narres."
)
_MENSAJE_NARRAR_ATAQUE = (
    "El ataque ya está resuelto. Narra en dos o tres frases únicamente ese resultado, sin "
    "llamar a herramientas ni inventar daño, muertes o turnos enemigos."
)


class TurnoDurable:
    """Orquesta una unidad durable (NORMAL / TOOL / CONTROL_*) sobre el coordinador.

    Una instancia por campaña (sin estado global). El `agente` es el `AgenteDM` del bucle:
    aporta el `cliente`, la `sesion`, la selección de tools y la construcción de `messages`
    (memoria narrativa + contexto operativo). El turno durable **no** duplica esa lógica.
    """

    def __init__(
        self,
        *,
        raiz_storage: Path | str,
        campaña_id: str,
        gestor: GestorEstado,
        agente: Any,
        planificadores: RegistroPlanificadores | None = None,
        entidades: Any | None = None,
        combate: Any | None = None,
        resumidor: Any | None = None,
        cierre: Any | None = None,
        dir_sesiones: Path | str | None = None,
    ) -> None:
        self.raiz = Path(raiz_storage)
        self.campaña_id = campaña_id
        self.gestor = gestor
        self.agente = agente
        self._entidades = entidades
        self._combate = combate
        self._resumidor = resumidor
        self._cierre = cierre
        self._dir_sesiones = dir_sesiones
        # Registro combinado: planificadores puros reales (W7 + W9) + planificadores
        # read-only (W9). Toda tool `PUBLIC` con planificador tiene routing normativo;
        # las que no lo tienen se rechazan en la admisión de la respuesta (D-W9-03).
        self.planificadores = planificadores or self._registro_planificadores(gestor, agente)

    def _registro_planificadores(self, gestor: GestorEstado, agente: Any) -> RegistroPlanificadores:
        """Fusiona los planificadores mutantes W7/W9 con los read-only W9."""
        base = crear_registro_planificadores(
            gestor,
            entidades=self._entidades,
            combate=self._combate,
            resumidor=self._resumidor,
            cierre=self._cierre,
            dir_sesiones=self._dir_sesiones,
        )
        registro = getattr(agente, "registro", None)
        if registro is not None:
            for nombre, planificador in crear_registro_planificadores_lectura(registro).items():
                base.registrar(nombre, planificador)
        return base

    # -- disponibilidad / autoridad de sesión -------------------------------- #

    def disponible(self) -> bool:
        """¿Está el storage listo para el camino durable (M v2 con sesión ligada)?

        Sin `M` v2 confirmado no hay ancla de commit: ese arranque es de **W11**
        (bootstrap/reconciliación). W9 **no** adelanta W11: cuando no hay `M`, el bucle
        conserva el camino previo (documentado en el borde).
        """
        try:
            m = self.gestor.cargar_estado_partida(self.campaña_id)
        except (ErrorEstadoInvalido, ErrorEstadoNoEncontrado, ValidationError, OSError, ValueError):
            # M ausente/ilegible ⇒ no disponible: el arranque (bootstrap) es de W11.
            return False
        return m.version_schema == 3 and bool(m.sesion_id)

    def _sesion_id(self) -> str:
        m = self.gestor.cargar_estado_partida(self.campaña_id)
        sid = m.sesion_id
        if not sid:
            raise ErrorTurnoDurable(
                "M.sesion_id es None: no hay sesión objetivo durable (W11 bootstrap)"
            )
        return sid

    def _coordinador(self) -> CoordinadorUnidad:
        registro = getattr(self.agente, "registro", None)
        return CoordinadorUnidad(
            self.raiz,
            self.campaña_id,
            ejecutor_replay=EjecutorReplayReal(self.raiz, self.campaña_id),
            # F-07: el COMMIT usa la seam INTERNAL del registro (NK11.8), no una
            # instanciación directa de `TurnoConfirmar`.
            despachador_interno=(registro.dispatch_interno if registro is not None else None),
        )

    def _commit(self, co: CoordinadorUnidad, *, timestamp: str) -> None:
        """COMMIT de la unidad, traduciendo el fail-closed a `ErrorTurnoDurable` (M1).

        NK11.9: un `RECOVERY_REQUIRED`/fail-closed **de unidad** en caliente no mata el
        REPL. Los errores del seam de commit (`ErrorCommit`, que incluye
        `ErrorPrepareIlegal`) y la desincronización CURRENT se traducen a la
        representación recuperable de W9 conservando `__cause__`; el pending y el
        estado durable quedan intactos (cero escrituras). No se captura `ErrorUnidad`
        en bloque (no se ocultan bugs de programación, §28).

        R3 W8 F3: antes de comitear se ejecuta la autoridad R0-03 en vivo
        (`co.reparar_r0_03()`, idempotente y ya invocada por `commit_unidad` paso 1) y
        DESPUÉS se repara la proyección derivada de `Ficha`
        (`reparar_proyecciones_ficha`). Es necesario porque el APPLY durable de una
        transición de dominio (`coordinador._ejecutar_transicion_dominio` →
        `GestorTransiciones.guardar_ficha`) y una recuperación R0-03 en vivo **no** pasan
        por `AdaptadorTransicion.guardar_ficha`, de modo que sin este owner la
        documentación quedaría obsoleta. No se toca `R0-03` ni se escribe Markdown aquí.
        """
        try:
            co.reparar_r0_03()
            self._proyectar_ficha_live()
            co.commit_unidad(co.leer_unidad(), timestamp=timestamp)
        except (ErrorCommit, ErrorUnidadDesincronizada) as exc:
            raise ErrorTurnoDurable(
                f"commit de la unidad no concluyó: {exc} (fail-closed, NK11.9)"
            ) from exc

    def _proyectar_ficha_live(self) -> None:
        """R3 W8 F3: repara `fichas_md/` en el borde productivo del COMMIT en vivo.

        El APPLY durable de una transición de dominio escribe la `Ficha` por
        `coordinador._ejecutar_transicion_dominio` → `GestorTransiciones.guardar_ficha`,
        que **no** pasa por `AdaptadorTransicion.guardar_ficha`; y una recuperación R0-03
        en vivo (`reparar_r0_03`, p. ej. tras un `OSError` capturado por `AgenteDM`)
        tampoco re-entra por el adaptador. Ambos dejan la proyección derivada obsoleta.
        Este owner de composición (`nucleo/turno_durable`, que ya conoce `campaña_id`,
        `raiz` y el orden R0-03 → proyección) la regenera desde la `Ficha` autoritativa
        con la primitiva existente `reparar_proyecciones_ficha`. No limpia pendientes,
        no emite eventos y no toca `R0-03`; la `Ficha` sigue siendo la única autoridad.
        """
        from dm_agent.personaje.markdown import reparar_proyecciones_ficha

        try:
            reparar_proyecciones_ficha(self.campaña_id, raiz_storage=self.raiz)
        except OSError as exc:
            raise ErrorTurnoDurable(
                f"proyección fichas_md no regenerable tras el COMMIT en vivo: {exc} "
                "(fail-closed, NK11.9)"
            ) from exc

    # -- entrada productiva: NORMAL ------------------------------------------ #

    def ejecutar_normal(self, entrada_usuario: str, *, timestamp: str | None = None) -> str:
        """Turno conversacional `NORMAL` (NK8.4): BEGIN → … → COMPLETA → COMMIT.

        - FASE 0: el texto del usuario no es una tool call; no hay schema que validar. La
          validación de schema por `ToolCall` del LLM es `JOIN-FASE-0` (en `_aplicar_llm`).
        - `BEGIN NORMAL` **externo único**; una `U` previa pendiente se recupera antes
          (W9 recovery del propio turno, no el arranque de W11).
        - `S.user` por el producer; bucle del modelo con batch durable; `S.assistant`;
          cierre de ejecución; COMMIT (`turno := turno_base + 1`).
        """
        ts = timestamp or _ahora()
        co = self._coordinador()
        self._recuperar_pendiente(co)
        sid = self._sesion_id()
        guarda = self.evaluar_guarda(entrada_usuario)
        tx = co.begin_unidad(
            "NORMAL",
            sesion_predecesora_id=sid,
            sesion_objetivo_id=sid,
            llamador=Llamador.EXTERNO,
        )
        ctx = co.contexto
        assert ctx is not None
        co.producir_efecto(co.preparar_s_user(entrada_usuario, timestamp=ts, session_id=sid))
        final = self._bucle_llm(
            co,
            sid,
            entrada_usuario,
            ts,
            guarda=guarda if isinstance(guarda, GuardaAtaque) else None,
        )
        co.producir_efecto(co.preparar_s_assistant(final, timestamp=ts, session_id=sid))
        co.cerrar_ejecucion(co.leer_unidad())
        self._commit(co, timestamp=ts)
        del tx
        return final

    def evaluar_guarda(self, entrada_usuario: str) -> GuardaAtaque | ObjetivoAmbiguo | None:
        """¿Obliga este mensaje a un ataque mecánico? Solo lectura (DM-18h)."""
        sesion = self.agente.sesion
        sesion.invalidar_cache()
        return evaluar_guarda_ataque(
            entrada_usuario,
            campaña_id=self.campaña_id,
            gestor_combate=self._combate,
            gestor_estado=self.gestor,
            historial=sesion.historial(),
        )

    def _bucle_llm(
        self,
        co: CoordinadorUnidad,
        sid: str,
        entrada_usuario: str,
        ts: str,
        *,
        guarda: GuardaAtaque | None = None,
    ) -> str:
        """Bucle del modelo del turno `NORMAL`: 0..N rondas con tool calls (F-08).

        Cada respuesta del LLM con `tool_calls` publica **un** `LLMToolBatch` durable en
        `U.tool_batches` (append-only, orden de round); la lista y el orden de
        `tool_calls` quedan fijados durablemente antes de la primera tool call. El bucle
        termina cuando el modelo responde **sin** `tool_calls` (assistant final). El
        recovery de un batch ya durable continúa sin re-llamar al LLM (NK4.7-bis).

        Con `guarda` (DM-18h) el turno no termina sin un `tool_result` ok de una acción
        de combate con mecánica, y el texto previo a él se retiene en streaming.
        """
        agente = self.agente
        # El camino durable apenda `S` por el coordinador: refrescar la vista en memoria
        # antes de construir el historial del modelo (si no, se reenviaría una vista stale).
        agente.sesion.invalidar_cache()
        tools = agente._tools_para_turno(entrada_usuario)
        messages = agente._messages_base()
        esquema_ataque: list[dict[str, Any]] = []
        if guarda is not None:
            esquema_ataque = [
                t
                for t in agente.registro.esquemas_disponibles(ctx=None)
                if t["function"]["name"] == TOOL_ATAQUE
            ]
            if not esquema_ataque:
                guarda = None
            elif all(t["function"]["name"] != TOOL_ATAQUE for t in tools or []):
                tools = [*(tools or []), *esquema_ataque]
        retener = getattr(agente.cliente, "retener_texto", None)
        if retener is not None:
            retener(guarda is not None)
        rondas_sin_progreso = 0
        for iteracion in range(agente.max_iter_turno):
            try:
                resp = agente.cliente.chat(messages, tools=tools)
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
                content = (resp.content or "").strip()
                if guarda is not None and guarda_vigente(guarda, self._combate):
                    return self._exigir_ataque(
                        co, sid, ts, guarda, esquema_ataque, messages, content
                    )
                if not content:
                    content = _AVISO_VACIO
                return content
            # Admisión de la respuesta ANTES de publicar su batch (FASE 0 + planabilidad,
            # D-W9-03): si **alguna** invocación no es admisible no se publica ningún
            # batch durable (rechazo de respuesta completa), de modo que nunca queda un
            # batch con una invocación sin plan que bloquee al siguiente. Cero mutación
            # durable de esa respuesta (la decisión es pura, sin escrituras).
            rechazo = self._admitir_respuesta(co, resp)
            if rechazo is not None:
                messages.append(
                    {
                        "role": "assistant",
                        "content": resp.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.nombre_api,
                                    "arguments": tc.argumentos_json,
                                },
                            }
                            for tc in resp.tool_calls
                        ],
                    }
                )
                for tc, error in zip(resp.tool_calls, rechazo, strict=True):
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id or tc.nombre_api,
                            "name": tc.nombre_api,
                            "content": json.dumps(error, ensure_ascii=False),
                        }
                    )
                continue
            # Cada ronda con tool_calls publica su propio batch durable (F-08). La
            # `response_identity` (= ordinal de iteración dentro de la unidad) distingue
            # batches; un retry de la MISMA respuesta reusa el mismo `batch_id`.
            batch = self._publicar_batch(co, resp, iteracion)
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
            for inv in batch.invocaciones:
                resultado = self._aplicar_invocacion(co, inv, sid, ts)
                agente.notificar_mecanica(inv.tool_name, dict(inv.args_canonicos), resultado)
                if (
                    guarda is not None
                    and inv.tool_name in TOOLS_CON_MECANICA_DE_JUGADOR
                    and not _fallo_de_tool(resultado)
                ):
                    guarda = None
                    if retener is not None:
                        retener(False)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": inv.model_tool_call_id or inv.invocation_id,
                        "name": inv.tool_name,
                        "content": json.dumps(resultado, ensure_ascii=False),
                    }
                )
        if guarda is not None and guarda_vigente(guarda, self._combate):
            return self._exigir_ataque(co, sid, ts, guarda, esquema_ataque, messages, "")
        return _AVISO_LIMITE

    # -- guarda de ataque (DM-18h) ------------------------------------------- #

    def _exigir_ataque(
        self,
        co: CoordinadorUnidad,
        sid: str,
        ts: str,
        guarda: GuardaAtaque,
        esquema_ataque: list[dict[str, Any]],
        messages: list[dict[str, Any]],
        texto_sin_mecanica: str,
    ) -> str:
        """Reintento forzado, APPLY desde el runtime si falla y narración sin tools.

        `texto_sin_mecanica` nunca se devuelve ni se persiste: solo sirve de contexto
        al reintento.
        """
        cliente = self.agente.cliente
        if texto_sin_mecanica:
            messages.append({"role": "assistant", "content": texto_sin_mecanica})
        args_json = json.dumps(guarda.argumentos(), ensure_ascii=False)
        messages.append(
            {
                "role": "user",
                "content": _MENSAJE_FORZAR_ATAQUE.format(tool=TOOL_ATAQUE, args=args_json),
            }
        )
        forzada: ToolCall | None = None
        try:
            # Con una sola tool expuesta, `required` fuerza el ataque y lo admiten más
            # backends que el objeto `{"type": "function"}`. Si lo rechazan, runtime.
            resp = cliente.chat(messages, tools=esquema_ataque, tool_choice="required")
        except ErrorLLM:
            pass
        else:
            forzada = next(
                (
                    tc
                    for tc in resp.tool_calls
                    if tc.nombre_api == TOOL_ATAQUE and guarda.coincide(tc.argumentos)
                ),
                None,
            )

        resultado: dict[str, Any] | None = None
        if forzada is not None:
            argumentos = dict(forzada.argumentos)
            if guarda.arma_id is not None:
                argumentos.setdefault("arma_id", guarda.arma_id)
            resultado = self._aplicar_ataque(co, sid, ts, "guarda-forzada", argumentos, messages)
        if resultado is None or _fallo_de_tool(resultado):
            resultado = self._aplicar_ataque(
                co, sid, ts, "guarda-runtime", guarda.argumentos_runtime(), messages
            )
        if _fallo_de_tool(resultado):
            return narracion_de_respaldo(guarda, resultado)

        messages.append({"role": "user", "content": _MENSAJE_NARRAR_ATAQUE})
        try:
            resp = cliente.chat(messages, tools=None)
        except ErrorLLM:
            return narracion_de_respaldo(guarda, resultado)
        narracion = (resp.content or "").strip()
        if not narracion or resp.tiene_tool_calls or _contiene_tool_call_simulada(narracion):
            return narracion_de_respaldo(guarda, resultado)
        return narracion

    def _aplicar_ataque(
        self,
        co: CoordinadorUnidad,
        sid: str,
        ts: str,
        identidad: str,
        argumentos: dict[str, Any],
        messages: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Un ataque como batch durable propio de la unidad en curso."""
        fallo = self._join_fase_0(co, TOOL_ATAQUE, argumentos)
        if fallo is not None:
            return fallo
        batch = construir_llm_tool_batch(
            campaña_id=self.campaña_id,
            turno_tx_id=co.leer_unidad().turno_tx_id,
            response_identity=identidad,
            llamadas=[
                LlamadaLLM(
                    tool_name=TOOL_ATAQUE, args_canonicos=argumentos, model_tool_call_id=None
                )
            ],
        )
        co.publicar_tool_batch(batch)
        inv = batch.invocaciones[0]
        resultado = self._aplicar_invocacion(co, inv, sid, ts)
        self.agente.notificar_mecanica(TOOL_ATAQUE, dict(argumentos), resultado)
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": inv.invocation_id,
                        "type": "function",
                        "function": {
                            "name": TOOL_ATAQUE,
                            "arguments": json.dumps(argumentos, ensure_ascii=False),
                        },
                    }
                ],
            }
        )
        messages.append(
            {
                "role": "tool",
                "tool_call_id": inv.invocation_id,
                "name": TOOL_ATAQUE,
                "content": json.dumps(resultado, ensure_ascii=False),
            }
        )
        return resultado

    # -- entrada productiva: TOOL (/tool) ------------------------------------ #

    def ejecutar_tool(
        self,
        nombre_api: str,
        argumentos: dict[str, Any],
        *,
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Unidad `TOOL` de un `/tool` directo (NK8.4): **siempre** abre unidad.

        Mute o no, un `/tool` registra `tool_call`/`tool_result`; su `turno := turno_base`
        (no es turno conversacional). FASE 0 se aplica en el borde del bucle (W8a/W8b)
        antes del BEGIN; aquí se asume ya validada.
        """
        ts = timestamp or _ahora()
        co = self._coordinador()
        self._recuperar_pendiente(co)
        sid = self._sesion_id()
        co.begin_unidad(
            "TOOL",
            sesion_predecesora_id=sid,
            sesion_objetivo_id=sid,
            llamador=Llamador.EXTERNO,
        )
        batch = construir_llm_tool_batch(
            campaña_id=self.campaña_id,
            turno_tx_id=co.leer_unidad().turno_tx_id,
            response_identity="tool-directo",
            llamadas=[
                LlamadaLLM(
                    tool_name=nombre_api, args_canonicos=dict(argumentos), model_tool_call_id=None
                )
            ],
        )
        co.publicar_tool_batch(batch)
        inv = batch.invocaciones[0]
        resultado = self._aplicar_invocacion(co, inv, sid, ts)
        co.cerrar_ejecucion(co.leer_unidad())
        self._commit(co, timestamp=ts)
        return resultado

    def marcar_aventura_generada(
        self, aventura_id: str, *, timestamp: str | None = None
    ) -> dict[str, Any]:
        """Transiciona durablemente `BORRADOR -> GENERADA` tras validar el guion."""
        binding = aventura_ligada_a(self.campaña_id, aventura_id, self.raiz)
        if not binding.ok:
            return {"error": binding.mensaje()}
        previo = self.gestor.cargar_aventura(self.campaña_id, aventura_id)
        if previo is None:
            return {"error": f"aventura no registrada: {aventura_id!r}"}
        if previo.estado is AventuraEstado.GENERADA:
            return {"aventura_id": previo.id, "estado": previo.estado.value}
        if previo.estado is not AventuraEstado.BORRADOR:
            return {
                "error": (
                    f"la transición de {previo.estado.value!r} a 'generada' "
                    f"no es válida para {aventura_id!r}"
                )
            }
        try:
            self.gestor.cargar_guion(self.campaña_id, aventura_id)
        except (ErrorEstadoInvalido, ErrorEstadoNoEncontrado, ErrorGuion, OSError) as exc:
            return {"error": f"guion inválido o ausente para {aventura_id!r}: {exc}"}

        ts = timestamp or _ahora()
        co = self._coordinador()
        self._recuperar_pendiente(co)
        sid = self._sesion_id()
        co.begin_unidad(
            "TOOL",
            sesion_predecesora_id=sid,
            sesion_objetivo_id=sid,
            llamador=Llamador.EXTERNO,
        )
        turno_tx_id = co.leer_unidad().turno_tx_id
        batch = construir_llm_tool_batch(
            campaña_id=self.campaña_id,
            turno_tx_id=turno_tx_id,
            response_identity="aventura-generada",
            llamadas=[
                LlamadaLLM(
                    tool_name="aventura_marcar_generada",
                    args_canonicos={"campaña_id": self.campaña_id, "aventura_id": aventura_id},
                    model_tool_call_id=None,
                )
            ],
        )
        co.publicar_tool_batch(batch)
        inv = batch.invocaciones[0]
        candidato = previo.model_copy(update={"estado": AventuraEstado.GENERADA})
        evento = evento_aventura_estado_cambiado(
            previo.estado.value,
            AventuraEstado.GENERADA.value,
            tool="aventura.marcar_generada",
            aventura_id=aventura_id,
        ).model_copy(update={"id": f"{inv.invocation_id}:ev0", "timestamp": ts})
        dominio = transicion_aventura_actualizar_estado(
            candidato,
            (evento,),
            nombre="aventura.marcar_generada",
        )
        ctx = co.contexto
        assert ctx is not None
        datos_res = {"aventura_id": candidato.id, "estado": candidato.estado.value}
        plan = plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ContextoPlanificacion(self.campaña_id, turno_tx_id, sid, timestamp=ts),
            ok=True,
            datos=datos_res,
            errores=[],
            dominios=(dominio,),
        )
        ctx.publicar_invocacion_planificada(inv, plan)
        co.ejecutar_invocacion(inv)
        co.cerrar_ejecucion(co.leer_unidad())
        self._commit(co, timestamp=ts)
        return datos_res

    # -- entradas productivas: CONTROL_NUEVA / CONTROL_CIERRE ---------------- #

    def ejecutar_control_nueva(self, *, timestamp: str | None = None) -> str:
        """`CONTROL_NUEVA` (`/nueva`, NK8.4): crea la sesión objetivo y la activa.

        `sesion_id` planificado por el protocolo (no por el reloj); la `CREATE_BACKED` es
        el efecto especial requerido; `turno := turno_base` (no es turno conversacional).
        Devuelve el id de la sesión nueva.
        """
        import uuid

        ts = timestamp or _ahora()
        co = self._coordinador()
        self._recuperar_pendiente(co)
        predecesora = self._sesion_id()
        sesion_nueva = "sesion-" + uuid.uuid4().hex
        co.begin_unidad(
            "CONTROL_NUEVA",
            sesion_predecesora_id=predecesora,
            sesion_objetivo_id=sesion_nueva,
            llamador=Llamador.EXTERNO,
        )
        co.producir_efecto(
            co.preparar_create(
                ruta=f"sesiones/{sesion_nueva}.jsonl",
                id_esperado=sesion_nueva,
                timestamp=ts,
            )
        )
        co.cerrar_ejecucion(co.leer_unidad())
        self._commit(co, timestamp=ts)
        return sesion_nueva

    def ejecutar_control_cierre(self, entradas: list[Any], *, timestamp: str | None = None) -> None:
        """`CONTROL_CIERRE` (`/cerrar`, NK8.4): 2 × entrada narrativa + COMMIT.

        Cada entrada es una operación `APPEND_BACKED` con su `PruebaAppend` completa
        (bytes y `timestamp` sellados ANTES del efecto). `turno := turno_base`.
        """
        ts = timestamp or _ahora()
        co = self._coordinador()
        self._recuperar_pendiente(co)
        sid = self._sesion_id()
        co.begin_unidad(
            "CONTROL_CIERRE",
            sesion_predecesora_id=sid,
            sesion_objetivo_id=sid,
            llamador=Llamador.EXTERNO,
        )
        for entrada in entradas:
            co.producir_efecto(co.preparar_n(entrada))
        co.cerrar_ejecucion(co.leer_unidad())
        self._commit(co, timestamp=ts)

    # -- batch / plan / APPLY ------------------------------------------------- #

    def _publicar_batch(self, co: CoordinadorUnidad, resp: Any, iteracion: int) -> Any:
        """PUBLICA el `LLMToolBatch` durable de la respuesta del LLM (NK4.7-bis paso 0).

        `response_identity` = ordinal de iteración **dentro de la unidad** (estable para
        retry de la MISMA respuesta, distinto para otra): nunca `uuid4`/reloj/`hash()`.
        """
        llamadas = [
            LlamadaLLM(
                tool_name=tc.nombre_api,
                args_canonicos=dict(tc.argumentos),
                model_tool_call_id=tc.id or None,
            )
            for tc in resp.tool_calls
        ]
        batch = construir_llm_tool_batch(
            campaña_id=self.campaña_id,
            turno_tx_id=co.leer_unidad().turno_tx_id,
            response_identity=f"iter-{iteracion}",
            llamadas=llamadas,
        )
        co.publicar_tool_batch(batch)
        return batch

    def _aplicar_invocacion(
        self, co: CoordinadorUnidad, inv: Invocacion, sid: str, ts: str
    ) -> dict[str, Any]:
        """JOIN-FASE-0 → PLAN (puro) → publicar plan durable → APPLY (W7/W9).

        `JOIN-FASE-0` (NK11.1): en el despacho de **cada** `ToolCall` del modelo y antes
        de **cualquier** efecto de esa tool: resolución por el mismo registro → capacidad
        (bloque B) → schema (bloque A, mismo validador W8a) → binding (bloque C). Si falla
        ⇒ `ok=False` **sin** INTENT, **sin** suboperación y **sin** efecto; la unidad sigue.

        Si pasa: PLAN puro → plan durable → `ejecutar_invocacion`. El `S.tool_result`
        **no** se reconstruye: sale de la receta pre-sellada del plan. Una invocación sin
        planificador puro es fail-closed (`ErrorImpactoArquitecturaPlan`).
        """
        fallo = self._join_fase_0(co, inv.tool_name, inv.args_canonicos)
        if fallo is not None:
            return fallo
        # Retry/recovery: si el plan durable YA existe, NO se vuelve a planificar. El
        # planner puro puede consumir RNG/LLM (sellados en la receta); re-invocarlo en un
        # retry produciría bytes distintos y violaría §47/§52 (no reroll / 0 LLM extra).
        u = co.leer_unidad()
        plan_durable = next((p for p in u.tool_plans if p.invocation_id == inv.invocation_id), None)
        if plan_durable is None:
            planificador = self._planificador_para(inv)
            if planificador is None:
                raise ErrorImpactoArquitecturaPlan(inv.tool_name)
            ctx = co.contexto
            assert ctx is not None
            ctx_plan = ContextoPlanificacion(
                self.campaña_id,
                u.turno_tx_id,
                sid,
                timestamp=ts,
            )
            try:
                plan: PlanInvocacion = planificador(ctx_plan, inv)
                ctx.publicar_invocacion_planificada(inv, plan)
            except ErrorPlanificacionUnidad as exc:  # pragma: no cover - fail-closed propagado
                raise ErrorTurnoDurable(
                    f"planificación de {inv.tool_name!r} no concluyó: {exc}"
                ) from exc
        co.ejecutar_invocacion(inv)
        # El resultado sale de la receta DURABLE (no de la variable local), para que el
        # retry devuelva exactamente lo sellado la primera vez.
        plan_final = next(
            p for p in co.leer_unidad().tool_plans if p.invocation_id == inv.invocation_id
        )
        resultado = plan_final.tool_result_canonico.get("resultado")
        return resultado if isinstance(resultado, dict) else {"resultado": resultado}

    def _planificador_para(self, inv: Invocacion) -> Any | None:
        """Planificador puro de la invocación, o `None` si no está migrada (W7/W9).

        El vocabulario de la invocación es el **nombre API** (NK4.7-bis: `tool_name` es
        `nombre_api`); el `RegistroPlanificadores` interno está keyed por **nombre
        interno**. W9 resuelve el puente por el **mismo** registro (sin lista paralela) y
        devuelve el planificador; el `plan.tool` que produce sigue siendo el nombre API
        (lo sella `plan_desde_calculo` con `inv.tool_name`).
        """
        registro_herramientas = getattr(self.agente, "registro", None)
        if registro_herramientas is None:
            return None
        try:
            interno = registro_herramientas.nombre_api_a_interno(inv.tool_name)
        except HerramientaNoRegistrada:
            return None
        if not self.planificadores.contiene(interno):
            return None
        return self.planificadores.obtener(interno)

    def _tiene_planificador(self, nombre_api: str) -> bool:
        """¿La tool (por nombre API) tiene planificador puro registrado? (W9)."""
        try:
            interno = self.agente.registro.nombre_api_a_interno(nombre_api)
        except HerramientaNoRegistrada:
            return False
        return self.planificadores.contiene(interno)

    def _admitir_respuesta(self, co: CoordinadorUnidad, resp: Any) -> list[dict[str, Any]] | None:
        """Admisión atómica de una respuesta del LLM **antes** de publicar su batch.

        FASE 0 read-only (lookup/capacidad/schema/binding, bloques A/B/C) + planabilidad:
        si **todas** las `tool_calls` pasan, devuelve `None` y el batch puede publicarse.
        Si alguna falla, devuelve un resultado de error por invocación (rechazo de la
        respuesta completa) **sin escribir nada**: es la alternativa normativa del
        prompt §6 a un marcador durable de invocación rechazada (que el kernel no define,
        §5). No se ejecuta ninguna tool durante la admisión (PLAN puro).
        """
        resultados: list[dict[str, Any] | None] = []
        for tc in resp.tool_calls:
            fallo = self._join_fase_0(co, tc.nombre_api, dict(tc.argumentos))
            if fallo is None and not self._tiene_planificador(tc.nombre_api):
                # Tool sin planificador puro registrado (p. ej. una tool nueva):
                # fail-closed; cero mutación y el turno continúa. No es un owner futuro.
                fallo = {
                    "error": (
                        f"herramienta sin planificador puro (W9): "
                        f"{tc.nombre_api} no puede ejecutarse por el camino durable "
                        "(cero mutación)"
                    )
                }
            resultados.append(fallo)
        if not any(fallo is not None for fallo in resultados):
            return None
        salida: list[dict[str, Any]] = []
        for fallo in resultados:
            if fallo is not None:
                salida.append(fallo)
            else:
                salida.append(
                    {
                        "error": (
                            "respuesta rechazada: otra invocación de la misma respuesta no "
                            "pasó la admisión; no se ejecutó ninguna (cero mutación durable)"
                        )
                    }
                )
        return salida

    def _join_fase_0(
        self, co: CoordinadorUnidad, tool_name: str, args_canonicos: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Validación pura de FASE 0 de un `ToolCall` del LLM (NK11.1 JOIN-FASE-0).

        Devuelve un resultado de error (`ok=False`) si la tool debe rechazarse sin efecto,
        o `None` si puede planificarse. Reutiliza el registro y el validador reales
        (W8a) y el gate de capacidad/binding de W8b: **no** hay un segundo validador ni
        una segunda lista de nombres.
        """
        registro = self.agente.registro
        try:
            h = registro.resolver(tool_name)
        except HerramientaNoRegistrada:
            return {"error": f"herramienta desconocida: {tool_name}"}
        if capacidad_de(h) == CAPACIDAD_INTERNAL:
            # Una tool INTERNAL jamás es invocable por el LLM (NK11.1/NK11.8).
            return {"error": f"herramienta no accesible: {tool_name}"}
        validacion = registro.validar_argumentos(tool_name, args_canonicos)
        if not validacion.ok:
            return {"error": validacion.mensaje()}
        args_binding = args_canonicos
        if h.nombre == "aventura.crear":
            aventura_id = args_canonicos.get("aventura_id")
            if not _es_id_canonico("aventura_id", aventura_id):
                return {
                    "error": (
                        f"{MOTIVO_RECHAZO_IDENTIDAD}: aventura_id {aventura_id!r} "
                        "no es un nombre simple canónico"
                    )
                }
            args_binding = {k: v for k, v in args_canonicos.items() if k != "aventura_id"}
        binding = validar_binding_de_despacho(
            args_binding,
            co.contexto,
            requiere_autoridad=(h.nombre == "aventura.crear"),
            autoridad_registro=getattr(registro, "campaña_autoridad", None),
        )
        if not binding.ok:
            return {"error": binding.mensaje()}
        return None

    # -- recovery del propio turno (W9) -------------------------------------- #

    def _recovery_planificadores(self) -> Any:
        """Adaptador de recovery que resuelve el planificador por **nombre API**.

        `U.tool_batches` guarda el `tool_name` API (el que emite el LLM), pero el
        registro interno está keyed por nombre interno. El camino normal resuelve el
        puente en `_planificador_para`; la recovery debe hacer lo mismo, o un batch
        interrumpido entre su publicación y la de su plan no podría continuarse.
        """
        turno = self

        class _RegistroPorApi:
            def planificar(self, ctx: Any, inv: Invocacion) -> PlanInvocacion:
                # El `tool_name` durable es el nombre API en producto, pero los montajes
                # de test usan el nombre interno: si el registro ya lo contiene, se usa
                # directo; si no, se resuelve el puente API→interno.
                if turno.planificadores.contiene(inv.tool_name):
                    return turno.planificadores.obtener(inv.tool_name)(ctx, inv)
                planificador = turno._planificador_para(inv)
                if planificador is None:
                    raise ErrorPlanificacionUnidad(
                        f"no hay planificador puro para {inv.tool_name!r} (fail-closed, W9)"
                    )
                return planificador(ctx, inv)

        return _RegistroPorApi()

    def _recuperar_pendiente(self, co: CoordinadorUnidad) -> None:
        """Si hay una `U` previa pendiente, la recupera antes de abrir una nueva unidad.

        No es el arranque de W11 (sin scan/reconciliación completa): es la recuperación del
        **turno** cuando el path productivo ya tiene `U`. Re-adjudica los efectos y, si hay
        batch durable, **continúa** las invocaciones sin volver a llamar al LLM (W7). Si la
        unidad queda completa, la cierra y commitea; si no, fail-closed.
        """
        if not co.ruta_pending.exists():
            return
        # Escalón 3 (NK11.2-bis) defensivo: ninguna ruta de recovery puede adjudicar
        # efectos ni commitear si un prefijo confirmado de S/N/E no casa (C-1/C-2).
        # Usa la MISMA autoridad que la admisión (`verificar_prefijos_si_aplica`).
        from dm_agent.nucleo.arranque import verificar_prefijos_si_aplica

        ok_prefix, motivo_prefix = verificar_prefijos_si_aplica(self.raiz, self.campaña_id)
        if not ok_prefix:
            raise ErrorTurnoDurable(
                f"prefijo confirmado inválido: {motivo_prefix} (fail-closed, NK11.2-bis esc. 3)"
            )
        from dm_agent.estado.coordinador import EstadoRecovery

        # JOIN a la unidad existente (NK3): recuperar es una operación INTERNA sobre la
        # `U` vigente; sin contexto, los productores de recovery fallarían (NK4.6 regla 6).
        existente = co.leer_unidad()
        co.begin_unidad(
            str(existente.tipo_unidad),
            sesion_predecesora_id=existente.sesion_predecesora_id,
            sesion_objetivo_id=existente.sesion_objetivo_id,
            llamador=Llamador.INTERNO,
            turno_tx_id_esperado=existente.turno_tx_id,
        )
        co.reparar_r0_03()
        u = co.leer_unidad()
        for dueno in list(u.operaciones) + list(u.suboperaciones):
            efecto = dueno.efecto
            if efecto is None:
                continue
            res = co.recover_effect(co.leer_unidad(), efecto.effect_seq)
            if res.estado is EstadoRecovery.RECOVERY_REQUIRED:
                raise ErrorTurnoDurable(
                    f"recovery del turno pendiente no concluyó: {res.motivo} (fail-closed, W9)"
                )
        u = co.leer_unidad()
        if u.tool_batches:
            try:
                u = co.reanudar_invocaciones(self._recovery_planificadores())
            except ErrorPlanificacionUnidad as exc:
                # F-09: la recovery puede levantar `ErrorPlanificacionUnidad`; se traduce
                # a `ErrorTurnoDurable` para que el REPL la trate como recuperable
                # (NK11.9) en lugar de morir con una excepción no capturada. No se declara
                # éxito, no se borra el pending y no se finge avance: la `U` queda intacta.
                raise ErrorTurnoDurable(
                    f"recovery del batch durable no concluyó: {exc} (fail-closed, W9)"
                ) from exc
        # Cierre: la unidad puede quedar sin `S.assistant` (un `NORMAL` interrumpido).
        # NK3-ter regla 5 manda **continuar** el trabajo lógico desde la fase: si todos
        # los efectos y batches están completos y solo falta el `S.assistant`, se produce
        # una **nueva inferencia** del modelo (no un replay del batch anterior, F-08) y se
        # cierra el turno. Otro tipo/fase no terminal se falla cerrado.
        u = co.leer_unidad()
        if str(u.fase_ejecucion) == FaseEjecucion.COMPLETA.value:
            self._commit(co, timestamp=_ahora())
            self._proyectar_tras_recovery()
            return
        if self._normal_incompleto_por_assistant(u):
            sid = self._sesion_id()
            entrada = self._ultimo_user()
            # DM-18h: sin ningún batch nada se ha resuelto aún y la guarda sigue en pie
            # (con batches no se rearma, para no atacar dos veces).
            guarda = None if u.tool_batches else self.evaluar_guarda(entrada)
            try:
                final = self._bucle_llm(
                    co,
                    sid,
                    entrada,
                    _ahora(),
                    guarda=guarda if isinstance(guarda, GuardaAtaque) else None,
                )
            except ErrorLLM:
                final = _AVISO_TURNO_INTERRUMPIDO
            co.producir_efecto(co.preparar_s_assistant(final, timestamp=_ahora(), session_id=sid))
            co.cerrar_ejecucion(co.leer_unidad())
            self._commit(co, timestamp=_ahora())
            self._proyectar_tras_recovery()
            return
        raise ErrorTurnoDurable(
            f"turno pendiente con fase {u.fase_ejecucion} no terminal: requiere continuar el "
            "bucle del modelo; fail-closed en W9 (cero escritura, U intacta)"
        )

    def _proyectar_tras_recovery(self) -> None:
        """Escalón 8 de NK11.2-bis: regenera `bitacora.md` DESPUÉS del recovery.

        Consume la API W10 (`regenerar_bitacora`) sin copiarla. Si la fuente `N` es
        inválida, el fail-closed se traduce a `ErrorTurnoDurable` (NK11.9: recuperable en
        REPL; ninguna escritura autoritativa queda a medias).
        """
        from dm_agent.nucleo.arranque import ErrorArranque, reparar_proyeccion

        try:
            reparar_proyeccion(self.raiz, self.campaña_id)
        except ErrorArranque as exc:
            raise ErrorTurnoDurable(
                f"proyección no regenerable tras el recovery: {exc} (fail-closed, NK8.4bis)"
            ) from exc

    @staticmethod
    def _normal_incompleto_por_assistant(u: Any) -> bool:
        """`NORMAL` en `PRODUCENDO` con `S.user` APPLIED y sin `S.assistant` (F-10)."""
        if str(u.tipo_unidad) != "NORMAL":
            return False
        if str(u.fase_ejecucion) != FaseEjecucion.PRODUCIENDO.value:
            return False
        nombres = {op.nombre for op in u.operaciones if op.efecto is not None}
        if "S.assistant" in nombres:
            return False
        return "S.user" in nombres

    def _ultimo_user(self) -> str:
        """Último contenido `user` del historial (`S` ya aplicado), para el bucle."""
        self.agente.sesion.invalidar_cache()
        for ev in reversed(self.agente.sesion.historial()):
            if ev.get("tipo") == "user":
                return str(ev.get("content", ""))
        return ""

    # -- query read-only ------------------------------------------------------ #

    def turno_actual(self) -> int:
        """Turno conversacional confirmado (`M.turno`)."""
        return self.gestor.cargar_estado_partida(self.campaña_id).turno

    def fase_unidad(self) -> str | None:
        """Fase durable de la unidad en curso, si existe (para instrumentación/tests)."""
        co = self._coordinador()
        if not co.ruta_pending.exists():
            return None
        return str(co.leer_unidad().fase_ejecucion)
