"""Coordinador de unidad `U` — BEGIN, productores NK4, publicación atómica y recovery (W4).

Este módulo **orquesta** autoridades ya existentes y **no decide semántica nueva**:

- **W2a** (``estado/io.py``) **escribe durablemente**: ``crear_pending_durable_exclusivo``,
  ``actualizar_pending_atomico_durable``, ``eliminar_pending_durable``. Ninguna ruta de este
  módulo toca ``Path.write_text``/``os.replace`` directamente.
- **W2b** (``estado/testigo.py``, ``clasificacion_storage.py``) **observa físicamente**.
- **W3** (``validador_u.py``, ``clasificadores.py``, ``fronteras.py``) **adjudica**.
- **W4** (este módulo) **orquesta y publica**.

Frontera de la wave. Aquí vive:

- ``CoordinadorUnidad.begin_unidad`` (NK8.2): abre la unidad, construye `U` `CLASE-A` y la
  publica con **creación exclusiva** (cardinalidad 1, sin TOCTOU).
- ``ContextoUnidad`` (NK4.6): productores que inscriben efectos con **identidad del dueño
  primero** y **una** escritura atómica por inscripción.
- ``CoordinadorUnidad.publicar_efecto_aplicado`` (NK7.3): **una sola** autoridad que publica
  ``APPLIED`` **junto** con la frontera avanzada del fold, en **una** escritura atómica.
- ``CoordinadorUnidad.recover_effect`` (NK6.1): adjudica contra el disco AHORA y aplica la
  acción única; la rama `APPLIED` **reutiliza** la misma publicación (no hay una segunda vía).

**Fuera de la wave.** No hay PREPARE/COMMIT (W5), ni escritores de `S`/`N`/`E` (W6), ni
capacidad (W8b), ni integración de bucle (W9) ni de arranque (W11). ``admitir_unidad``
(NK11.2) es de W11: aquí ``begin_unidad`` no ejecuta la admisión completa, sólo las guardas
de cardinalidad/llamador que el kernel exige en el propio BEGIN (NK3).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, cast

from pydantic import ValidationError

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.unidad import (
    TIPO_COMMIT_POR_CLASE,
    TIPOS_CON_TESTIGO,
    AfterStateCreatedArtifact,
    AfterStateDomainTransition,
    AfterStateEventSet,
    AfterStateNarrativaPrefix,
    AfterStateSessionPrefix,
    DueñoEscritor,
    EfectoPersistido,
    FaseEjecucion,
    FronterasConfirmadasTestigo,
    FronterasIniciales,
    Invocacion,
    LLMToolBatch,
    MedidaEnBegin,
    Operacion,
    PruebaAppendReplayable,
    PruebaCreate,
    PruebaEvento,
    PruebaManifest,
    ReplayEnvelope,
    RepresentacionManifest,
    SessionFrontier,
    Suboperacion,
    TestigoStorage,
    ToolInvocationPlan,
    TurnoPendiente,
    serializar_turno_pendiente,
)
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    FICHERO_TURNO_PENDIENTE,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
)
from dm_agent.estado.clasificadores import Clasificacion
from dm_agent.estado.commit import (
    ErrorCommit,
    ErrorPrepareIlegal,
    ErrorTargetIncoherente,
    Preflight,
    cobertura_contigua_eventos,
    commit_event_de,
    commit_event_orden,
    construir_commit_event,
    efectos_de,
    es_clase_b,
    gate_completitud,
    medir_prefijo_precommit,
    preflight_commit,
    recomponer_target,
    resolver_target_para_preflight,
    sha256_target,
    validar_u_gate,
)
from dm_agent.estado.fronteras import construir_snapshot_aplicado, frontier_objetivo_esperado
from dm_agent.estado.io import (
    actualizar_pending_atomico_durable,
    crear_pending_durable_exclusivo,
    eliminar_pending_durable,
    longitud_fisica,
)
from dm_agent.estado.planificacion import (
    ContextoPlanificacion,
    ErrorPlanificacionUnidad,
    PlanInvocacion,
    RegistroPlanificadores,
    TransicionDominio,
)

#: Familia de escritor por clase de efecto (NK1.7-bis). Vocabulario CERRADO.
_FAMILIA_POR_CLASE: dict[str, str] = {
    "EVENT_BACKED": "RegistroEventosEstado",
    "APPEND_BACKED": "Sesion",
    "CREATE_BACKED": "crear_sesion_estricta",
}

#: Fase inicial del BEGIN por tipo (NK3-ter). Nunca `COMPLETA`.
_FASE_INICIAL: dict[str, FaseEjecucion] = {
    "NORMAL": FaseEjecucion.PREPARANDO,
    "TOOL": FaseEjecucion.PREPARANDO,
    "CONTROL_NUEVA": FaseEjecucion.CREANDO_OBJETIVO,
    "CONTROL_CIERRE": FaseEjecucion.PRODUCIENDO_CIERRE,
    "CONTROL_BOOTSTRAP": FaseEjecucion.CREANDO_OBJETIVO,
}


class Llamador(StrEnum):
    """Origen de la llamada al BEGIN (NK3: quién abre y quién hace JOIN)."""

    EXTERNO = "EXTERNO"
    INTERNO = "INTERNO"


class ErrorUnidad(Exception):
    """Error base de la unidad (W4)."""


class ErrorUnidadDesincronizada(ErrorUnidad):
    """El `U` esperado por el llamador **no** es el `U` durable vigente (NK7.3/NK13).

    Bajo el modelo S1 (monoproceso, un solo escritor por campaña; `transicion.py:31-33`
    y R1-05-K0.3) no hay mutadores concurrentes; pero un llamador **puede** conservar un
    snapshot `U0` obsoleto (p. ej. la `U` leída al arranque para recovery) mientras el
    durable ya avanzó a `U1`, o mientras el pending fue eliminado. Esta divergencia es
    **fail-closed**: ninguna mutación ni borrado se aplica sobre un snapshot stale, y
    `os.replace` **nunca** resucita un pending eliminado.
    """


class ErrorCardinalidadUnidad(ErrorUnidad):
    """Cardinalidad 1: ya existe una `U` abierta y el llamador es EXTERNO (NK3)."""


class ErrorProgramacionUnidad(ErrorUnidad):
    """Llamador INTERNO sin `U` abierta (ERROR DE PROGRAMACIÓN, NK4.6 regla 6)."""


class ErrorProductorUnidad(ErrorUnidad):
    """Productor invocado con datos que no cierran (p. ej. `op_id` inexistente, NK4.6)."""


class ErrorPublicacionUnidad(ErrorUnidad):
    """`publicar_efecto_aplicado` recibió una evidencia que no es `APPLIED` (NK7.3)."""


class EstadoRecovery(StrEnum):
    """Desenlace de `recover_effect` (NK6.1/NK6/NK8.3bis).

    - `APPLIED`: el efecto quedó (o estaba) aplicado; no hay replay.
    - `RECOVERY_REQUIRED`: fail-closed, cero escrituras (UNDECIDABLE, residuo no elegible,
      replay que no concluye).
    - `CLEAN_ABORT`: aborto limpio de la unidad (residuo `NOT_APPLIED` elegible).
    """

    APPLIED = "APPLIED"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"
    CLEAN_ABORT = "CLEAN_ABORT"


@dataclass(frozen=True)
class ResultadoRecovery:
    """Resultado de `recover_effect` (NK6.1).

    `escrituras` cuenta las mutaciones **durables** de `U` efectuadas (0 en las ramas
    fail-closed), de modo que un test puede asertar «cero escrituras» sin espiar.
    """

    estado: EstadoRecovery
    escrituras: int = 0
    motivo: str = ""


@dataclass(frozen=True)
class ResultadoCommit:
    """Resultado de `commit_unidad` (W5, NK9.2).

    - `preflight`: la clasificación de `preflight_commit` (NK9.4) que decidió el cierre.
    - `despachos`: cuántos despachos de `turno.confirmar` se hicieron (0 para `TARGET`).
    """

    preflight: Preflight
    despachos: int = 0


#: Ejecutor de replay inyectable (NK6.1 paso 2a). W4 **orquesta**: invoca este callable
#: (que produce el efecto físico), **re-observa** el storage (W2b/W3) y solo publica
#: `APPLIED`+frontera si W3 lo demuestra. El retorno del ejecutor **nunca** es autoridad
#: semántica. W4 **no** contiene ningún productor físico de `S`/`N`/`E`/CREATE: W6 conecta
#: los producers reales implementando este contrato, sin cambiar la semántica del coordinador.
EjecutorReplay = Callable[[EfectoPersistido], None]


@dataclass(frozen=True)
class EfectoPreparado:
    """Handle de un efecto ya **inscrito durablemente** como `INTENT` (W6).

    Devuelto por los productores W6 (`preparar_s_*`/`preparar_n`/`preparar_evento`/
    `preparar_create`). Es la frontera explícita entre **PREPARAR** (INTENT durable, NK4.6)
    y **EJECUTAR** (efecto físico): `ejecutar_efecto` y `publicar_efecto` consumen este
    handle y **derivan** el efecto del `U` durable por `effect_seq` (nunca de un intent
    reconstruido libremente).

    Los campos `clase`/`writer_family` permiten **verificar** que el efecto durable es el
    que el handle cree ejecutar (fail-closed ante binding roto).
    """

    effect_seq: int
    clase: str
    writer_family: str


#: Escritores FÍSICOS por familia (vocabulario CERRADO, NK1.7-bis). Un writer fuera de
#: esta tabla es error de configuración/spec (fail-closed), nunca un no-op silencioso.
_FAMILIAS_FISICAS: frozenset[str] = frozenset(
    {
        "Sesion",
        "GestorMemoriaNarrativa.registrar_entrada",
        "RegistroEventosEstado",
        "crear_sesion_estricta",
        # HOTFIX W6 (D-W9-03): familia de transición de dominio (R0-03, NK1.7-bis).
        "GestorTransiciones",
    }
)


def ejecutar_efecto_fisico(efecto: EfectoPersistido, raiz: Path, campaña_id: str) -> None:
    """Productor físico ÚNICO de un efecto (W6): normal y replay comparten esta función.

    Deriva **todo** del registro durable (el efecto), nunca de RAM:

    - `APPEND_BACKED`: escribe **exactamente** `payload_destino` con el writer de la
      familia (`Sesion` o `GestorMemoriaNarrativa.registrar_entrada`); verifica el binding
      `payload_destino == bytes_canonicos_hex` (NK1.5-ter) antes de tocar disco.
    - `EVENT_BACKED`: apenda cada evento con `RegistroEventosEstado`, usando los bytes
      sellados en `after_state_esperado` (EVENT_SET) cuando están disponibles; el mismo
      `id` con distinto payload es `EventoDivergente` (no se corrige).
    - `CREATE_BACKED`: `Sesion.crear_estricta` con `O_EXCL` y los bytes de la cabecera
      sellados (sin reapertura).

    El **retorno** no decide nada: la adjudicación (W2b/W3) y la publicación `APPLIED`
    (W4) son posteriores y externas a esta función.

    Raises:
        ErrorProductorUnidad: clase/familia desconocida, binding de bytes roto, o el
            writer real falla (p. ej. `ErrorCreacionSesion`/`EventoDivergente`).
    """
    familia = str(efecto.replay_envelope.dueño_escritor.writer_family)
    if familia not in _FAMILIAS_FISICAS:  # pragma: no cover - vocabulario cerrado
        raise ErrorProductorUnidad(f"familia de writer desconocida {familia!r} (fail-closed)")

    if efecto.clase == "APPEND_BACKED":
        prueba = efecto.prueba
        if not isinstance(prueba, PruebaAppendReplayable):
            raise ErrorProductorUnidad(
                "APPEND_BACKED exige PruebaAppendReplayable para ejecutarse (NK1.6)"
            )
        payload = efecto.replay_envelope.payload_destino
        if payload is None:
            raise ErrorProductorUnidad("APPEND_BACKED sin payload_destino (NK1.7-bis)")
        datos = bytes.fromhex(payload)
        if datos != bytes.fromhex(prueba.bytes_canonicos_hex):
            raise ErrorProductorUnidad(
                "payload_destino != bytes_canonicos_hex: dos autoridades de bytes que "
                "discrepan (NK1.5-ter, fail-closed)"
            )
        ruta = raiz / prueba.artefacto
        if familia == "Sesion":
            from dm_agent.persistencia.sesion import Sesion

            Sesion(ruta).escribir_bytes_exactos(datos)
        elif familia == "GestorMemoriaNarrativa.registrar_entrada":
            from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

            GestorMemoriaNarrativa(raiz).escribir_bytes_entrada(ruta, datos)
        else:  # pragma: no cover - familia APPEND no-Sesion/N
            raise ErrorProductorUnidad(
                f"familia {familia!r} no es un writer APPEND real (fail-closed)"
            )
        return

    if efecto.clase == "EVENT_BACKED":
        if familia == "GestorTransiciones":
            _ejecutar_transicion_dominio(efecto, raiz, campaña_id)
            return
        if familia != "RegistroEventosEstado":
            raise ErrorProductorUnidad(
                f"EVENT_BACKED con familia {familia!r} != RegistroEventosEstado (fail-closed)"
            )
        from dm_agent.estado.eventos import RegistroEventosEstado

        registro = RegistroEventosEstado(raiz)
        prueba = efecto.prueba
        assert hasattr(prueba, "eventos")
        after = efecto.replay_envelope.after_state_esperado
        sellados = list(after.eventos_esperados) if isinstance(after, AfterStateEventSet) else []
        for indice, evento in enumerate(prueba.eventos):
            if indice < len(sellados):
                datos = (sellados[indice] + "\n").encode("utf-8")
            else:  # pragma: no cover - EVENT_SET canónico siempre lo aporta
                datos = registro.bytes_de_evento(evento)
            registro.escribir_bytes_evento(campaña_id, evento, datos)
        return

    if efecto.clase == "CREATE_BACKED":
        if familia != "crear_sesion_estricta":
            raise ErrorProductorUnidad(
                f"CREATE_BACKED con familia {familia!r} != crear_sesion_estricta (fail-closed)"
            )
        prueba = efecto.prueba
        assert isinstance(prueba, PruebaCreate)
        from dm_agent.persistencia.sesion import Sesion

        Sesion.crear_estricta(
            raiz / SUBDIR_SESIONES,
            id=prueba.id_esperado,
            campaña_id=campaña_id,
            bytes_cabecera=bytes.fromhex(prueba.cabecera_bytes_hex),
        )
        return

    raise ErrorProductorUnidad(  # pragma: no cover - clase cerrada
        f"clase de efecto desconocida {efecto.clase!r} (fail-closed)"
    )


def _transiciones_fisicas(raiz: Path) -> Any:
    """Conmutador R0-03 cableado para ejecutar UNA transición de dominio (HOTFIX W6).

    Incluye los gestores de combate y entidades para que `guardar_combate` y
    `guardar_entidad` tengan su writer real (sin ellos, ambos métodos fallan cerrado).
    Se construye **solo** en el APPLY/replay de un efecto de dominio; no es el
    conmutador del COMMIT.
    """
    from dm_agent.estado.combate import GestorCombateNarrativo
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.gestor import GestorEstado
    from dm_agent.estado.transicion import GestorTransiciones
    from dm_agent.memoria.entidades import GestorEntidadesNarrativas

    gestor = GestorEstado(raiz)
    transiciones = GestorTransiciones(
        gestor,
        RegistroEventosEstado(raiz),
        combate_gestor=GestorCombateNarrativo(raiz),
        entidades_gestor=GestorEntidadesNarrativas(raiz),
    )
    gestor.cablear(transiciones)
    return transiciones


def _operacion_de_ruta(ruta: str) -> str:
    """Operación del writer a partir de la ruta del target (sin aventuras, ambiguas)."""
    if ruta.startswith("fichas/"):
        return "ficha"
    if ruta.startswith("combates/"):
        return "combate"
    if ruta.startswith("entidades/"):
        return "entidad"
    raise ErrorProductorUnidad(
        f"ruta de transición de dominio {ruta!r} sin operación sellada en "
        "argumentos_normalizados (fail-closed, HOTFIX W6)"
    )


def _tipo_entidad_de_ruta(ruta: str) -> str:
    """Tipo de entidad (clave `GuardarEntidad`) a partir de `entidades/<fichero>.json`."""
    from dm_agent.estado.entidades import FICHEROS_ENTIDAD

    fichero = Path(ruta).name
    for tipo, nombre in FICHEROS_ENTIDAD.items():
        if nombre == fichero:
            return tipo
    raise ErrorProductorUnidad(
        f"fichero de entidad {fichero!r} no corresponde a ningún tipo conocido (fail-closed)"
    )


def _ejecutar_transicion_dominio(efecto: EfectoPersistido, raiz: Path, campaña_id: str) -> None:
    """APPLY físico de UNA transición de dominio delegando **íntegro** en R0-03.

    Deriva todo del efecto durable sellado (`after_state`, `prueba.eventos`,
    `argumentos_normalizados`): no re-decide negocio, no re-tira RNG y no re-genera
    ids. El writer es siempre `GestorTransiciones`; el coordinador **no** reimplementa
    `guardar_ficha`/`guardar_combate`/`guardar_entidad`/`guardar_aventura`/
    `cambiar_estado_aventura` (NK0.5/NK0.6, HOTFIX W6).
    """
    from dm_agent.esquemas.unidad import PruebaEvento

    after = efecto.replay_envelope.after_state_esperado
    if not isinstance(after, AfterStateDomainTransition):
        raise ErrorProductorUnidad(
            "la familia GestorTransiciones exige after_state DOMAIN_TRANSITION_STATE "
            "(fail-closed, NK1.7-bis)"
        )
    prueba = efecto.prueba
    if not isinstance(prueba, PruebaEvento):
        raise ErrorProductorUnidad(
            "la familia GestorTransiciones exige PruebaEvento (fail-closed, NK1.5-bis)"
        )
    eventos = list(prueba.eventos)
    args = efecto.replay_envelope.argumentos_normalizados
    operacion = str(args.get("operacion") or _operacion_de_ruta(after.ruta))
    tool = args.get("tool")
    tool_arg = str(tool) if tool else None
    # El candidato puede diferir del oráculo de estado (agregado de entidades): se sella
    # explícitamente en `argumentos_normalizados` cuando es así. Para ficha/combate/
    # aventura coincide con el estado esperado.
    modelo_texto = str(args.get("modelo_canonico") or after.valor_esperado_canonico)
    transiciones = _transiciones_fisicas(raiz)

    if operacion == "ficha":
        from dm_agent.esquemas.ficha import Ficha

        ficha = Ficha.model_validate_json(modelo_texto)
        transiciones.guardar_ficha(campaña_id, ficha, eventos, tool=tool_arg)
        return
    if operacion == "combate":
        from dm_agent.esquemas.combate import CombateNarrativo

        combate = CombateNarrativo.model_validate_json(modelo_texto)
        referencia = args.get("referencia")
        transiciones.guardar_combate(
            campaña_id,
            combate,
            eventos,
            referencia=dict(referencia) if referencia else None,
            tool=tool_arg,
        )
        return
    if operacion == "entidad":
        from dm_agent.estado.entidades import ESQUEMAS_ENTIDAD
        from dm_agent.estado.transicion import GuardarEntidad
        from dm_agent.nucleo.mutaciones import RUTA_ENTIDAD

        tipo = cast(
            GuardarEntidad, str(args.get("tipo_entidad") or _tipo_entidad_de_ruta(after.ruta))
        )
        esquema = ESQUEMAS_ENTIDAD[tipo]
        entidad = esquema.model_validate_json(modelo_texto)
        # `guardar_entidad` exige la `ruta_rel` de la tabla del conmutador
        # (`entidades/<fichero>.json`, relativa a la campaña), no la ruta completa del
        # `after_state` (que es relativa a `raiz` para el oráculo del clasificador).
        transiciones.guardar_entidad(
            campaña_id, tipo, RUTA_ENTIDAD[tipo], eventos, entidad, tool=tool_arg
        )
        return
    if operacion == "aventura_crear":
        from dm_agent.esquemas.aventura import Aventura

        aventura = Aventura.model_validate_json(modelo_texto)
        transiciones.guardar_aventura(aventura, eventos, tool=tool_arg)
        return
    if operacion == "aventura_estado":
        from dm_agent.esquemas.aventura import Aventura, AventuraEstado

        aventura = Aventura.model_validate_json(after.valor_esperado_canonico)
        transiciones.cambiar_estado_aventura(
            campaña_id,
            aventura.id,
            AventuraEstado(aventura.estado),
            eventos,
            tool=tool_arg,
        )
        return
    raise ErrorProductorUnidad(
        f"operación de dominio desconocida {operacion!r} (fail-closed, HOTFIX W6)"
    )


class EjecutorReplayReal:
    """`EjecutorReplay` productivo W6: dispatcha al **mismo** productor físico.

    Es un adaptador fino (sin estado global, sin singleton): el coordinador lo recibe por
    **inyección explícita** (`CoordinadorUnidad(..., ejecutor_replay=…)`). Tanto el camino
    normal (`CoordinadorUnidad.ejecutar_efecto`) como la recuperación (`recover_effect`)
    llaman a `ejecutar_efecto_fisico` sobre el **mismo** efecto durable, de modo que sus
    efectos físicos son idénticos por construcción.
    """

    def __init__(self, raiz: Path | str, campaña_id: str) -> None:
        self.raiz = Path(raiz)
        self.campaña_id = campaña_id

    def __call__(self, efecto: EfectoPersistido) -> None:
        ejecutar_efecto_fisico(efecto, self.raiz, self.campaña_id)


class ContextoUnidad:
    """Contexto transaccional de la unidad (NK4.6): `ctx.tx`.

    Es **un** objeto por unidad, instanciado por el borde y compartido. **No** es un
    global, ni un `threading.local`, ni una variable de módulo: la ausencia del handle en
    el camino productivo es un ERROR DE PROGRAMACIÓN.

    Los productores siguen el principio **IDENTIDAD DEL DUEÑO PRIMERO** (NK4): derivan
    `op_id`/`subop_id`/`effect_seq` **internamente** y publican `U` entero en **una** sola
    escritura atómica durable. El llamador **nunca** aporta un `EfectoPersistido` sellado.
    """

    def __init__(self, coordinador: CoordinadorUnidad, turno_tx_id: str) -> None:
        self._co = coordinador
        self._turno_tx_id = turno_tx_id

    # -- lectura de identidad ------------------------------------------------ #

    @property
    def campaña_id(self) -> str:
        return self._co.campaña_id

    @property
    def turno_tx_id(self) -> str:
        return self._turno_tx_id

    @property
    def raiz_storage(self) -> Path:
        return self._co.raiz

    @property
    def dir_sesiones(self) -> Path:
        return self._co.raiz / SUBDIR_SESIONES

    @property
    def sesion_predecesora_id(self) -> str | None:
        return self._co.leer_unidad().sesion_predecesora_id

    @property
    def sesion_objetivo_id(self) -> str | None:
        return self._co.leer_unidad().sesion_objetivo_id

    @property
    def sesion_predecesora_frontier(self) -> SessionFrontier | None:
        return self._co.leer_unidad().sesion_predecesora_frontier

    @property
    def sesion_objetivo_frontier(self) -> SessionFrontier | None:
        return self._co.leer_unidad().sesion_objetivo_frontier

    # -- productores NK4 ----------------------------------------------------- #

    def preparar_operacion_contenedora(self, nombre: str, *, artefactos: list[str]) -> str:
        """Productor C (NK4.4): inscribe una `Operacion` con `efecto: null`.

        No incrementa `effects_enrolled` (una contenedora no es un efecto). Devuelve
        `op_id`.
        """
        del artefactos  # la contenedora pura no porta prueba ni sobre
        base = self._leer()
        u = base.model_copy(deep=True)
        op_id = uuid.uuid4().hex
        operacion = Operacion(
            op_id=op_id,
            operation_seq=len(u.operaciones),
            nombre=nombre,
            efecto=None,
        )
        u.operaciones.append(operacion)
        self._publicar(u, base_esperada=base)
        return op_id

    def preparar_operacion_efecto(
        self,
        nombre: str,
        *,
        clase: str,
        eventos: list[Any] | None = None,
        prueba: Any | None = None,
        datos_replay: Mapping[str, Any] | None = None,
        artefactos: list[str],
        after_state: Any | None = None,
        escena_origen: str | None = None,
        escena_destino_normalizada: str | None = None,
        capitulo_destino_normalizada: str | None = None,
        writer_family: str | None = None,
    ) -> str:
        """Productor A (NK4.3): una `Operacion` dueña de UN efecto.

        Deriva `op_id`, `operation_seq` y `effect_seq` internamente; construye el sobre
        con esa identidad y publica `U` en **una** escritura atómica. Devuelve `op_id`.

        `writer_family` permite resolver el dueño real cuando la clase no basta (p. ej.
        un `APPEND_BACKED` sobre `N`, cuya familia es
        `GestorMemoriaNarrativa.registrar_entrada`, no `Sesion`): W6 lo usa para no
        contaminar el vocabulario cerrado de familias. Si es `None`, se usa el default de
        la clase.
        """
        u = self._leer()
        base = u.model_copy(deep=True)
        op_id = uuid.uuid4().hex
        efecto = self._construir_efecto(
            identidad=op_id,
            effect_seq=u.effects_enrolled,
            clase=clase,
            eventos=eventos,
            prueba=prueba,
            datos_replay=datos_replay,
            artefactos=artefactos,
            after_state=after_state,
            escena_origen=escena_origen,
            escena_destino_normalizada=escena_destino_normalizada,
            capitulo_destino_normalizada=capitulo_destino_normalizada,
            writer_family=writer_family,
        )
        u.operaciones.append(
            Operacion(
                op_id=op_id,
                operation_seq=len(u.operaciones),
                nombre=nombre,
                efecto=efecto,
            )
        )
        u.effects_enrolled += 1
        self._publicar(u, base_esperada=base)
        return op_id

    def preparar_suboperacion(
        self,
        op_id: str,
        *,
        clase: str,
        nombre: str,
        eventos: list[Any] | None = None,
        prueba: Any | None = None,
        datos_replay: Mapping[str, Any] | None = None,
        artefactos: list[str],
        after_state: Any | None = None,
        escena_origen: str | None = None,
        escena_destino_normalizada: str | None = None,
        capitulo_destino_normalizada: str | None = None,
        writer_family: str | None = None,
    ) -> str:
        """Productor B (NK4.2): una `Suboperacion` con efecto completo.

        `subop_seq := len(U.suboperaciones)`, `subop_id := f"{tx}:{subop_seq}"`,
        `effect_seq := U.effects_enrolled`. La identidad se deriva **antes** de sellar el
        sobre; el llamador nunca la aporta.
        """
        u = self._leer()
        base = u.model_copy(deep=True)
        if all(op.op_id != op_id for op in u.operaciones):
            raise ErrorProductorUnidad(
                f"op_id {op_id!r} no existe en U.operaciones (NK4.6 regla 2)"
            )
        subop_seq = len(u.suboperaciones)
        subop_id = f"{self._turno_tx_id}:{subop_seq}"
        efecto = self._construir_efecto(
            identidad=subop_id,
            effect_seq=u.effects_enrolled,
            clase=clase,
            eventos=eventos,
            prueba=prueba,
            datos_replay=datos_replay,
            artefactos=artefactos,
            after_state=after_state,
            escena_origen=escena_origen,
            escena_destino_normalizada=escena_destino_normalizada,
            capitulo_destino_normalizada=capitulo_destino_normalizada,
            writer_family=writer_family,
        )
        u.suboperaciones.append(
            Suboperacion(
                subop_id=subop_id,
                subop_seq=subop_seq,
                op_padre=op_id,
                nombre=nombre,
                efecto=efecto,
            )
        )
        u.effects_enrolled += 1
        self._publicar(u, base_esperada=base)
        return subop_id

    def preparar_transicion(
        self,
        op_id: str,
        *,
        nombre: str,
        eventos: list[Any],
        artefactos: list[str],
        datos_replay: Mapping[str, Any] | None = None,
        after_state: Any | None = None,
        escena_origen: str | None = None,
        escena_destino_normalizada: str | None = None,
        capitulo_destino_normalizada: str | None = None,
    ) -> str:
        """Azúcar (NK4.2): `EVENT_BACKED`, converge en `preparar_suboperacion`."""
        return self.preparar_suboperacion(
            op_id,
            clase="EVENT_BACKED",
            nombre=nombre,
            eventos=eventos,
            datos_replay=datos_replay,
            artefactos=artefactos,
            after_state=after_state,
            escena_origen=escena_origen,
            escena_destino_normalizada=escena_destino_normalizada,
            capitulo_destino_normalizada=capitulo_destino_normalizada,
        )

    def preparar_transicion_create(
        self,
        op_id: str,
        *,
        nombre: str,
        prueba: Any,
        artefactos: list[str],
        datos_replay: Mapping[str, Any] | None = None,
    ) -> str:
        """Azúcar (NK4.2): `CREATE_BACKED`, converge en `preparar_suboperacion`."""
        return self.preparar_suboperacion(
            op_id,
            clase="CREATE_BACKED",
            nombre=nombre,
            prueba=prueba,
            datos_replay=datos_replay,
            artefactos=artefactos,
        )

    def preparar_suboperacion_append(
        self,
        op_id: str,
        *,
        nombre: str,
        artefacto: str,
        bytes_canonicos: bytes,
        offset_inicial: int,
        prefijo_sellado: bytes | None = None,
        session_id: str | None = None,
    ) -> str:
        """Azúcar de test/uso real: `APPEND_BACKED` REPLAYABLE sobre `artefacto`.

        Construye la `PruebaAppendReplayable` y el `after_state` SESSION_PREFIX sellando
        la huella del prefijo resultante. `prefijo_sellado` son los bytes reales del
        prefijo confirmado que el efecto **espera** tras aplicarse (si no se aporta, se
        usa un prefijo local coherente con el offset).
        """
        offset_final = offset_inicial + len(bytes_canonicos)
        prefijo = prefijo_sellado if prefijo_sellado is not None else b"\x00" * offset_final
        return self.preparar_suboperacion(
            op_id,
            clase="APPEND_BACKED",
            nombre=nombre,
            prueba=_prueba_append_replayable(
                artefacto=artefacto,
                offset_inicial=offset_inicial,
                bytes_canonicos=bytes_canonicos,
            ),
            datos_replay={
                "payload_destino": bytes_canonicos.hex(),
                # Datos para que `_construir_efecto` selle el after_state con la identidad
                # REAL del dueño (SG-1/N18): no se pre-construye un objeto con identidad.
                "session_prefix": {
                    "session_id": session_id or self.sesion_objetivo_id or "",
                    "ruta_relativa": artefacto,
                    "byte_offset": offset_final,
                    "prefix_sha256": hashlib.sha256(prefijo).hexdigest(),
                },
            },
            artefactos=[artefacto],
        )

    # -- marcado de estado (NK4.6 regla 5) ----------------------------------- #

    def marcar(self, identidad: str, estado: str) -> None:
        """Único accesor de marcado de estado de un efecto (NK4.6 regla 5).

        El **avance de la frontera objetivo** NO es un efecto colateral de `marcar`:
        es una publicación explícita y atómica (NK7.3). Por eso `marcar` **no** puede
        establecer `APPLIED`: esa transición exige re-adjudicación física (W3) **y** el
        fold de frontera, y solo la publica `publicar_efecto_aplicado` (NK7.3/N38/C-8).

        Estados permitidos (NK5) y su dueño:

        - `INTENT`: estado de inscripción; puede fijarse (idempotente) por el productor.
        - `NOT_APPLIED`: no-terminal, no toca la frontera; puede fijarse tras adjudicar
          ausencia, pero **no** habilita por sí solo un replay (la prueba manda, NK6.1).
        - `APPLIED`: **PROHIBIDO** aquí; usar `publicar_efecto_aplicado` (re-adjudicación +
          fold atómico).
        - `UNDECIDABLE`: **PROHIBIDO** aquí; es un desenlace fail-closed de la adjudicación
          (NK5/NK6.1), nunca una decisión del llamador.

        Args:
            identidad: `replay_envelope.identidad` del dueño del efecto.
            estado: estado destino; `APPLIED`/`UNDECIDABLE` se rechazan.

        Raises:
            ErrorProductorUnidad: identidad inexistente o estado no permitido.
        """
        estado_str = str(estado)
        if estado_str == "APPLIED":
            raise ErrorProductorUnidad(
                "`marcar` no puede publicar APPLIED: usa `publicar_efecto_aplicado` "
                "(re-adjudicación W3 + fold de frontera atómico, NK7.3/N38)"
            )
        if estado_str == "UNDECIDABLE":
            raise ErrorProductorUnidad(
                "`marcar` no puede fijar UNDECIDABLE: es un desenlace fail-closed de la "
                "adjudicación (NK5/NK6.1), nunca una decisión del llamador"
            )
        base = self._leer()
        u = base.model_copy(deep=True)
        for dueno in list(u.operaciones) + list(u.suboperaciones):
            if dueno.efecto is not None and dueno.efecto.replay_envelope.identidad == identidad:
                dueno.efecto.estado = estado  # type: ignore[assignment]
                self._publicar(u, base_esperada=base)
                return
        raise ErrorProductorUnidad(f"no existe dueño con identidad {identidad!r} (marcar)")

    # -- W7: planificación durable de tool calls (NK4.7-bis) ----------------- #

    def construir_efecto_s(
        self,
        registro: dict[str, Any],
        *,
        effect_seq: int,
        identidad: str,
        timestamp: str,
        session_id: str | None = None,
        nombre: str = "S.tool_call",
        argumentos_normalizados: dict[str, Any] | None = None,
    ) -> EfectoPersistido:
        """Construye (SIN inscribir) el efecto `APPEND_BACKED` de un registro `S`.

        `identidad` es la del dueño (para los appends de una invocación, su
        `invocation_id`): **liga** el efecto a la receta durable del plan (NK4.7-bis
        regla 7). El guard de prefijo futuro es el **mismo** de W6 (`_calcular_append`).
        """
        artefacto, bytes_a, offset_inicial, after = self._co._calcular_append(
            clase_artefacto="S",
            registro=dict(registro),
            entrada=None,
            timestamp=timestamp,
            session_id=session_id,
            after_state_factory=lambda *, identidad, frontera: AfterStateSessionPrefix(
                writer_family="Sesion", identidad=identidad, frontera_esperada=frontera
            ),
            session_frontier_id=None,
        )
        return self._construir_efecto(
            identidad=identidad,
            effect_seq=effect_seq,
            clase="APPEND_BACKED",
            eventos=None,
            prueba=_prueba_append_replayable(
                artefacto=artefacto, offset_inicial=offset_inicial, bytes_canonicos=bytes_a
            ),
            datos_replay={
                "payload_destino": bytes_a.hex(),
                "target_logico": "sesion",
                "transition_kind": "sesion",
                "argumentos_normalizados": dict(argumentos_normalizados or {}),
            },
            artefactos=[artefacto],
            after_state=after,
            escena_origen=None,
            escena_destino_normalizada=None,
            writer_family="Sesion",
        )

    def construir_efecto_n(
        self,
        entrada: Any,
        *,
        effect_seq: int,
        identidad: str,
        nombre: str = "n.registrar",
        argumentos_normalizados: dict[str, Any] | None = None,
    ) -> EfectoPersistido:
        """Construye (SIN inscribir) el `APPEND_BACKED` de dominio de una `N` (W7)."""
        artefacto, bytes_a, offset_inicial, after = self._co._calcular_append(
            clase_artefacto="N",
            registro=None,
            entrada=entrada,
            timestamp=None,
            session_id=None,
            after_state_factory=lambda *, identidad, frontera: AfterStateNarrativaPrefix(
                writer_family="GestorMemoriaNarrativa.registrar_entrada",
                identidad=identidad,
                frontera_esperada=frontera,
            ),
            session_frontier_id=entrada.sesion_id,
        )
        return self._construir_efecto(
            identidad=identidad,
            effect_seq=effect_seq,
            clase="APPEND_BACKED",
            eventos=None,
            prueba=_prueba_append_replayable(
                artefacto=artefacto, offset_inicial=offset_inicial, bytes_canonicos=bytes_a
            ),
            datos_replay={
                "payload_destino": bytes_a.hex(),
                "target_logico": f"narrativa:{self.campaña_id}",
                "transition_kind": "narrativa",
                "argumentos_normalizados": dict(argumentos_normalizados or {}),
            },
            artefactos=[artefacto],
            after_state=after,
            escena_origen=None,
            escena_destino_normalizada=_clasificar_entrada_n(entrada)[1],
            capitulo_destino_normalizada=_clasificar_entrada_n(entrada)[2],
            writer_family="GestorMemoriaNarrativa.registrar_entrada",
        )

    def construir_efecto_evento(
        self,
        eventos: tuple[Evento, ...],
        *,
        effect_seq: int,
        identidad: str,
        nombre: str,
        argumentos_normalizados: dict[str, Any] | None = None,
    ) -> EfectoPersistido:
        """Construye (SIN inscribir) el `EVENT_BACKED` **sin** estado de dominio.

        Familia `RegistroEventosEstado`, `after_state` `EVENT_SET`. Es el efecto de las
        tools que sólo registran hechos (`dados.tirar`), sin mutar ficha/combate/entidad.
        """
        after = AfterStateEventSet(
            writer_family="RegistroEventosEstado",
            identidad=identidad,
            eventos_esperados=[evento.model_dump_json() for evento in eventos],
        )
        artefacto = f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/{FICHERO_EVENTOS}"
        return self._construir_efecto(
            identidad=identidad,
            effect_seq=effect_seq,
            clase="EVENT_BACKED",
            eventos=list(eventos),
            prueba=None,
            datos_replay={
                "target_logico": "evento",
                "transition_kind": "evento",
                "argumentos_normalizados": dict(argumentos_normalizados or {}),
            },
            artefactos=[artefacto],
            after_state=after,
            escena_origen=None,
            escena_destino_normalizada=None,
            writer_family="RegistroEventosEstado",
        )

    def construir_efecto_dominio(
        self,
        transicion: TransicionDominio,
        *,
        effect_seq: int,
        identidad: str,
        nombre: str,
    ) -> EfectoPersistido:
        """Construye (SIN inscribir) el `EVENT_BACKED` de una transición de dominio.

        `after_state` `DOMAIN_TRANSITION_STATE` (writer `GestorTransiciones`), prueba
        `PruebaEvento` con todos los eventos sellados (uno o varios = UNA transición) y
        la receta de ejecución (`operacion`/`tool`/`referencia`/`tipo_entidad`/
        `modelo_canonico`) en `argumentos_normalizados`. Recovery usa esta receta tal
        cual: no re-decide negocio ni infiere la operación de referencia del disco.
        """
        after_state_canonico = transicion.after_state_canonico or transicion.modelo_canonico
        after = AfterStateDomainTransition(
            writer_family="GestorTransiciones",
            identidad=identidad,
            valor_esperado_canonico=after_state_canonico,
            ruta=transicion.ruta,
        )
        argumentos: dict[str, Any] = dict(transicion.argumentos_normalizados)
        argumentos["operacion"] = transicion.operacion
        if nombre:
            argumentos["tool"] = nombre
        if transicion.modelo_canonico != after_state_canonico:
            argumentos["modelo_canonico"] = transicion.modelo_canonico
        if transicion.referencia:
            argumentos["referencia"] = dict(transicion.referencia)
        if transicion.tipo_entidad:
            argumentos["tipo_entidad"] = transicion.tipo_entidad
        return self._construir_efecto(
            identidad=identidad,
            effect_seq=effect_seq,
            clase="EVENT_BACKED",
            eventos=list(transicion.eventos),
            prueba=None,
            datos_replay={
                "target_logico": transicion.target_logico,
                "transition_kind": transicion.transition_kind,
                "target_fisico": transicion.ruta,
                "effect_kind": "transicion_de_dominio",
                "evento_id": transicion.eventos[0].id if transicion.eventos else None,
                "argumentos_normalizados": argumentos,
            },
            artefactos=[transicion.ruta],
            after_state=after,
            escena_origen=None,
            escena_destino_normalizada=None,
            writer_family="GestorTransiciones",
        )

    def publicar_invocacion_planificada(
        self, inv: Invocacion, plan: PlanInvocacion
    ) -> TurnoPendiente:
        """PUBLICA el `ToolInvocationPlan` de UNA invocación en UNA escritura atómica.

        Semántica (NK4.7-bis / adjudicación W7 de prefijo futuro):

        - inscribe como `INTENT` el `S.tool_call` de la invocación (primer append de la
          invocación sobre `S`; su offset se sella contra el prefijo FÍSICO actual);
        - inscribe como `INTENT` los efectos de dominio 0..N **heterogéneos**:
          transiciones de dominio (`DOMAIN_TRANSITION_STATE`, writer `GestorTransiciones`),
          eventos sin estado (`EVENT_SET`) y appends a `N`; estos viven en streams
          distintos de `S` y por tanto no anticipan bytes de `S`;
        - **no** inscribe el `S.tool_result`: queda como **receta** pre-sellada en el plan
          (con `after_state=None`) y se inscribe **sólo** después de que el `S.tool_call`
          esté `APPLIED` (`ejecutar_invocacion`). Así **nunca** hay dos `INTENT` APPEND
          simultáneos sobre el mismo stream (NO PREFIX FUTURE, W6-m-02);
        - el plan es append-only: misma invocación + mismo contenido ⇒ idempotente; mismo
          `invocation_id` con contenido distinto ⇒ fail-closed, sin sobrescribir.
        """
        base = self._leer()
        inv_durable = {i.invocation_id: i for b in base.tool_batches for i in b.invocaciones}
        if not base.tool_batches:
            raise ErrorPlanificacionUnidad(
                "no hay `U.tool_batches`: no se puede publicar un plan huérfano (NK4.7-bis)"
            )
        if inv.invocation_id not in inv_durable:
            raise ErrorPlanificacionUnidad(
                f"la invocación {inv.invocation_id!r} no pertenece a ningún batch durable "
                "(fail-closed, NK4.7-bis)"
            )
        ref = inv_durable[inv.invocation_id]
        if (
            ref.ordinal != inv.ordinal
            or ref.tool_name != inv.tool_name
            or ref.args_canonicos != inv.args_canonicos
        ):
            raise ErrorPlanificacionUnidad(
                "binding de invocación divergente del batch durable (fail-closed, NK4.7-bis)"
            )
        if plan.tool != inv.tool_name or plan.args_canonicos != inv.args_canonicos:
            raise ErrorPlanificacionUnidad(
                "el plan no casa con la invocación (tool/args divergentes, fail-closed)"
            )

        batch_poseedor = next(
            b
            for b in base.tool_batches
            if any(i.invocation_id == inv.invocation_id for i in b.invocaciones)
        )
        inv_ids_batch = {i.invocation_id for i in batch_poseedor.invocaciones}
        planes_del_batch = [p for p in base.tool_plans if p.invocation_id in inv_ids_batch]
        existente = next((p for p in base.tool_plans if p.invocation_id == inv.invocation_id), None)
        if existente is not None:
            if _mismo_plan_semantico(existente, inv, plan, base=base, raiz=self._co.raiz):
                return base
            raise ErrorPlanificacionUnidad(
                f"ya existe un plan para {inv.invocation_id!r} con contenido distinto: "
                "`tool_plans` es append-only, no se sobrescribe (fail-closed, NK4.7-bis)"
            )
        if inv.ordinal != len(planes_del_batch):
            raise ErrorPlanificacionUnidad(
                f"`tool_plans` sólo admite ordinales contiguos desde 0 **dentro de su "
                f"batch**: se pidió el ordinal {inv.ordinal} con {len(planes_del_batch)} "
                "planes publicados para ese batch (fail-closed, NK4.7-bis)"
            )

        nuevo_plan = self._construir_tool_invocation_plan(inv, plan, base)

        u = base.model_copy(deep=True)
        # 1) `S.tool_call` (INTENT): el PRIMER append de la invocación.
        u.operaciones.append(
            Operacion(
                op_id=f"tool_call:{inv.invocation_id}",
                operation_seq=len(u.operaciones),
                nombre="S.tool_call",
                efecto=nuevo_plan.append_tool_call.model_copy(deep=True),
            )
        )
        u.effects_enrolled += 1
        # 2) efecto(s) de DOMINIO (INTENT), en su propio stream/artefacto.
        if plan.dominios or plan.eventos or plan.entradas_n:
            contenedora = Operacion(
                op_id=f"tool:{inv.invocation_id}",
                operation_seq=len(u.operaciones),
                nombre="tool.dominio",
                efecto=None,
            )
            u.operaciones.append(contenedora)
            argumentos_comunes = {
                "invocation_id": inv.invocation_id,
                "model_tool_call_id": inv.model_tool_call_id,
            }
            for transicion in plan.dominios:
                subop_id = f"{self.turno_tx_id}:{len(u.suboperaciones)}"
                efecto_dom = self.construir_efecto_dominio(
                    transicion,
                    effect_seq=u.effects_enrolled,
                    identidad=subop_id,
                    nombre=transicion.nombre,
                )
                u.suboperaciones.append(
                    Suboperacion(
                        subop_id=subop_id,
                        subop_seq=len(u.suboperaciones),
                        op_padre=contenedora.op_id,
                        nombre=transicion.nombre,
                        efecto=efecto_dom,
                    )
                )
                u.effects_enrolled += 1
            for evento_dominio in plan.eventos:
                subop_id = f"{self.turno_tx_id}:{len(u.suboperaciones)}"
                efecto_ev = self.construir_efecto_evento(
                    (evento_dominio,),
                    effect_seq=u.effects_enrolled,
                    identidad=subop_id,
                    nombre="evento.registrar",
                    argumentos_normalizados=argumentos_comunes,
                )
                u.suboperaciones.append(
                    Suboperacion(
                        subop_id=subop_id,
                        subop_seq=len(u.suboperaciones),
                        op_padre=contenedora.op_id,
                        nombre="evento.registrar",
                        efecto=efecto_ev,
                    )
                )
                u.effects_enrolled += 1
            for indice, entrada in enumerate(plan.entradas_n):
                # NO PREFIX FUTURE (review §26): sólo la PRIMERA entrada `N` se inscribe
                # como `INTENT`; las posteriores son recetas diferidas
                # (`nuevo_plan.appends_diferidos`) que se inscriben en orden, cada una
                # tras quedar `APPLIED` la anterior.
                if indice > 0:
                    continue
                subop_id = f"{self.turno_tx_id}:{len(u.suboperaciones)}"
                efecto_n = self.construir_efecto_n(
                    entrada,
                    effect_seq=u.effects_enrolled,
                    identidad=subop_id,
                    argumentos_normalizados=argumentos_comunes,
                )
                u.suboperaciones.append(
                    Suboperacion(
                        subop_id=subop_id,
                        subop_seq=len(u.suboperaciones),
                        op_padre=contenedora.op_id,
                        nombre=_clasificar_entrada_n(entrada)[0],
                        efecto=efecto_n,
                    )
                )
                u.effects_enrolled += 1
        # 3) el plan append-only.
        u.tool_plans.append(nuevo_plan)
        # NK3-ter: en `TOOL` el sellado del `ToolInvocationPlan` es la fase `TOOL_PLAN`
        # ("falta sellar el plan antes de cualquier efecto mutante"). Se publica junto
        # con el `S.tool_call` INTENT y el plan, en la misma escritura atómica.
        if str(u.tipo_unidad) == "TOOL":
            u.fase_ejecucion = FaseEjecucion.TOOL_PLAN
        self._publicar(u, base_esperada=base)
        return u

    def _construir_tool_invocation_plan(
        self, inv: Invocacion, plan: PlanInvocacion, base: TurnoPendiente
    ) -> ToolInvocationPlan:
        """Construye el `ToolInvocationPlan` (receta pura) contra `base` (W7).

        `effect_seq_base` = `effects_enrolled` al sellar. `append_tool_call` es el efecto
        `S.tool_call` en `effect_seq_base` (se inscribe al publicar). `append_tool_result`
        es una **receta** en `effect_seq_base + 1 + n_dominio` con `after_state=None`: su
        `after_state` físico se sella al inscribirlo, ya `APPLIED` el `S.tool_call`.
        """
        base_seq = base.effects_enrolled
        n_dominio = len(plan.dominios) + len(plan.eventos) + len(plan.entradas_n)
        op_call = f"tool_call:{inv.invocation_id}"
        efecto_call = self.construir_efecto_s(
            {
                "tipo": "tool_call",
                "nombre_api": inv.tool_name,
                "argumentos": dict(inv.args_canonicos),
            },
            effect_seq=base_seq,
            identidad=op_call,
            timestamp=plan.timestamp,
            nombre="S.tool_call",
            argumentos_normalizados={
                "invocation_id": inv.invocation_id,
                "model_tool_call_id": inv.model_tool_call_id,
            },
        )
        efecto_result = self._receta_tool_result(
            inv,
            plan,
            base_seq + 1 + n_dominio,
            offset_inicial=_offset_final_de_append(efecto_call),
        )
        # Recetas diferidas de los `N` posteriores al primero (NO PREFIX FUTURE). Su
        # `effect_seq` se anticipa; su offset físico se sella al inscribirlas, tras
        # quedar `APPLIED` la entrada anterior.
        recetas_diferidas: list[EfectoPersistido] = []
        seq_entradas = base_seq + 1 + len(plan.dominios) + len(plan.eventos)
        for indice, entrada in enumerate(plan.entradas_n):
            if indice == 0:
                continue
            recetas_diferidas.append(
                self._receta_entrada_n(
                    entrada,
                    effect_seq=seq_entradas + indice,
                    identidad=f"n:{inv.invocation_id}:{indice}",
                )
            )
        return ToolInvocationPlan(
            invocation_id=inv.invocation_id,
            ordinal=inv.ordinal,
            tool=inv.tool_name,
            args_canonicos=dict(inv.args_canonicos),
            mutante=plan.mutante,
            efectos_previstos=list(range(base_seq + 1, base_seq + 1 + n_dominio)),
            effect_seq_base=base_seq,
            tool_result_canonico={
                "ok": plan.ok,
                "resultado": dict(plan.tool_result_canonico),
                "timestamp": plan.timestamp,
            },
            tool_result_effect_seq=base_seq + 1 + n_dominio,
            append_tool_call=efecto_call,
            append_tool_result=efecto_result,
            appends_diferidos=recetas_diferidas,
        )

    def _receta_entrada_n(
        self, entrada: Any, *, effect_seq: int, identidad: str
    ) -> EfectoPersistido:
        """Receta pre-sellada de un append a `N` diferido (bytes conocidos, sin offset).

        El offset físico se sella al inscribirla, ya `APPLIED` la entrada anterior; por
        eso la prueba es un marcador (`offset_inicial=0`) que `inscribir_entrada_diferida`
        re-sella y verifica contra el disco. El modelo de la entrada viaja en
        `argumentos_normalizados['entrada_canonica']` para reconstruir la inscripción sin
        conservar el objeto en RAM.
        """
        from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

        artefacto = f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/narrativa/entradas.jsonl"
        bytes_a = GestorMemoriaNarrativa(self._co.raiz).bytes_de_entrada(entrada)
        return self._construir_efecto(
            identidad=identidad,
            effect_seq=effect_seq,
            clase="APPEND_BACKED",
            eventos=None,
            prueba=_prueba_append_replayable(
                artefacto=artefacto, offset_inicial=0, bytes_canonicos=bytes_a
            ),
            datos_replay={
                "payload_destino": bytes_a.hex(),
                "target_logico": f"narrativa:{self.campaña_id}",
                "transition_kind": "narrativa",
                "argumentos_normalizados": {"entrada_canonica": entrada.model_dump_json()},
            },
            artefactos=[artefacto],
            after_state=None,
            escena_origen=None,
            escena_destino_normalizada=_clasificar_entrada_n(entrada)[1],
            capitulo_destino_normalizada=_clasificar_entrada_n(entrada)[2],
            writer_family="GestorMemoriaNarrativa.registrar_entrada",
        )

    def inscribir_entrada_diferida(
        self, receta: EfectoPersistido, op_padre: str
    ) -> EfectoPersistido:
        """INSCRIBE una receta de `N` diferida, ya `APPLIED` la entrada anterior.

        Reconstruye la `EntradaNarrativa` sellada en `argumentos_normalizados`, sella su
        offset contra el prefijo físico real (`_calcular_append`, W6-m-02), le da la
        identidad del dueño (`subop_id`, N18) y verifica que los bytes coinciden con la
        receta. Devuelve el efecto inscrito.
        """
        from dm_agent.esquemas.narrativa import EntradaNarrativa

        base = self._leer()
        if base.effects_enrolled != receta.effect_seq:
            raise ErrorPlanificacionUnidad(
                f"entrada diferida: effects_enrolled={base.effects_enrolled} != "
                f"effect_seq={receta.effect_seq} (fail-closed, W7)"
            )
        entrada = EntradaNarrativa.model_validate_json(
            receta.replay_envelope.argumentos_normalizados["entrada_canonica"]
        )
        subop_id = f"{self.turno_tx_id}:{len(base.suboperaciones)}"
        argumentos = {
            k: v
            for k, v in receta.replay_envelope.argumentos_normalizados.items()
            if k != "entrada_canonica"
        }
        efecto = self.construir_efecto_n(
            entrada,
            effect_seq=base.effects_enrolled,
            identidad=subop_id,
            argumentos_normalizados=argumentos,
        )
        prueba_receta = receta.prueba
        assert isinstance(prueba_receta, PruebaAppendReplayable)
        prueba_real = efecto.prueba
        assert isinstance(prueba_real, PruebaAppendReplayable)
        if prueba_real.bytes_canonicos_hex != prueba_receta.bytes_canonicos_hex:
            raise ErrorPlanificacionUnidad(
                "la entrada `N` diferida real diverge de la receta pre-sellada "
                "(bytes), fail-closed (NO PREFIX FUTURE, W7)"
            )
        u = base.model_copy(deep=True)
        u.suboperaciones.append(
            Suboperacion(
                subop_id=subop_id,
                subop_seq=len(u.suboperaciones),
                op_padre=op_padre,
                nombre=_clasificar_entrada_n(entrada)[0],
                efecto=efecto,
            )
        )
        u.effects_enrolled += 1
        self._publicar(u, base_esperada=base)
        return efecto

    def _receta_tool_result(
        self,
        inv: Invocacion,
        plan: PlanInvocacion,
        effect_seq: int,
        *,
        offset_inicial: int,
    ) -> EfectoPersistido:
        """Receta pre-sellada del `S.tool_result` (bytes conocidos, `after_state=None`).

        El offset es la **anticipación** determinista (justo tras el `S.tool_call` sellado);
        el `after_state` físico se sella al inscribirlo. No es un `INTENT` durable y por
        tanto no crea un prefijo futuro (NO PREFIX FUTURE / NO VIRTUAL STREAM, W7).
        """
        sid = self.sesion_objetivo_id
        if sid is None:
            raise ErrorPlanificacionUnidad("S.tool_result sin sesión objetivo (NK7.1)")
        from dm_agent.persistencia.sesion import Sesion

        artefacto = f"{SUBDIR_SESIONES}/{sid}.jsonl"
        ruta = self._co.raiz / artefacto
        registro = {
            "tipo": "tool_result",
            "nombre_api": inv.tool_name,
            "ok": plan.ok,
            "resultado": dict(plan.tool_result_canonico),
            "timestamp": plan.timestamp,
        }
        bytes_a = Sesion(ruta).bytes_de_registro(registro)
        return self._construir_efecto(
            identidad=f"tool_result:{inv.invocation_id}",
            effect_seq=effect_seq,
            clase="APPEND_BACKED",
            eventos=None,
            prueba=_prueba_append_replayable(
                artefacto=artefacto, offset_inicial=offset_inicial, bytes_canonicos=bytes_a
            ),
            datos_replay={
                "payload_destino": bytes_a.hex(),
                "target_logico": "sesion",
                "transition_kind": "sesion",
                "argumentos_normalizados": {
                    "invocation_id": inv.invocation_id,
                    "model_tool_call_id": inv.model_tool_call_id,
                },
            },
            artefactos=[artefacto],
            after_state=None,
            escena_origen=None,
            escena_destino_normalizada=None,
            writer_family="Sesion",
        )

    def inscribir_tool_result(self, inv: Invocacion, plan: ToolInvocationPlan) -> int:
        """INSCRIBE el `S.tool_result` pre-sellado, ya `APPLIED` el `S.tool_call` (W7).

        Sólo se invoca desde `CoordinadorUnidad.ejecutar_invocacion`/recovery, **después**
        de que el `S.tool_call` de la invocación esté `APPLIED`: así nunca coexisten dos
        `INTENT` APPEND sobre el mismo stream (NO PREFIX FUTURE). Sella el `after_state`
        físico contra el prefijo real actual y exige que el `effect_seq` sea el que el plan
        anticipó (fail-closed). Devuelve el `effect_seq` inscrito.
        """
        base = self._leer()
        if base.effects_enrolled != plan.tool_result_effect_seq:
            raise ErrorPlanificacionUnidad(
                f"S.tool_result: effects_enrolled={base.effects_enrolled} != "
                f"plan.tool_result_effect_seq={plan.tool_result_effect_seq} (fail-closed, W7)"
            )
        envolvente = plan.tool_result_canonico
        efecto = self.construir_efecto_s(
            {
                "tipo": "tool_result",
                "nombre_api": inv.tool_name,
                "ok": bool(envolvente.get("ok", True)),
                "resultado": dict(envolvente.get("resultado", {})),
            },
            effect_seq=base.effects_enrolled,
            identidad=f"tool_result:{inv.invocation_id}",
            timestamp=str(envolvente.get("timestamp", "")),
            nombre="S.tool_result",
            argumentos_normalizados={
                "invocation_id": inv.invocation_id,
                "model_tool_call_id": inv.model_tool_call_id,
            },
        )
        if efecto.prueba != plan.append_tool_result.prueba:
            raise ErrorPlanificacionUnidad(
                "el `S.tool_result` real diverge de la receta pre-sellada del plan "
                "(bytes/offset), fail-closed (NK4.7-bis regla 4)"
            )
        u = base.model_copy(deep=True)
        u.operaciones.append(
            Operacion(
                op_id=f"tool_result:{inv.invocation_id}",
                operation_seq=len(u.operaciones),
                nombre="S.tool_result",
                efecto=efecto,
            )
        )
        u.effects_enrolled += 1
        self._publicar(u, base_esperada=base)
        return efecto.effect_seq

    # -- internos ------------------------------------------------------------ #

    def _leer(self) -> TurnoPendiente:
        """Lee el `U` durable vigente (autoridad) para construir una mutación."""
        return self._co.leer_unidad()

    def _publicar(self, u: TurnoPendiente, *, base_esperada: TurnoPendiente) -> None:
        """Publica la mutación exigiendo que el durable siga siendo `base_esperada`."""
        self._co._publicar_unidad(u, base_esperada=base_esperada)

    def _construir_efecto(
        self,
        *,
        identidad: str,
        effect_seq: int,
        clase: str,
        eventos: list[Any] | None,
        prueba: Any | None,
        datos_replay: Mapping[str, Any] | None,
        artefactos: list[str],
        after_state: Any | None,
        escena_origen: str | None,
        escena_destino_normalizada: str | None,
        capitulo_destino_normalizada: str | None = None,
        writer_family: str | None = None,
    ) -> EfectoPersistido:
        prueba_final = _prueba_de_clase(clase, prueba=prueba, eventos=eventos)
        datos = dict(datos_replay or {})
        after_state_final = _after_state_final(after_state, datos, identidad)
        familia = writer_family or _FAMILIA_POR_CLASE[clase]
        sobre = ReplayEnvelope(
            modo_replay=_modo_por_clase(clase, datos),  # type: ignore[arg-type]
            dueño_escritor=DueñoEscritor(
                writer_family=familia,  # type: ignore[arg-type]
                schema_version=1,
            ),
            effect_kind=datos.get("effect_kind", "operacion"),
            transition_kind=datos.get("transition_kind", _transition_kind(clase)),
            clase=clase,  # type: ignore[arg-type]
            campaña_id=self.campaña_id,
            turno_tx_id=self.turno_tx_id,
            identidad=identidad,
            target_logico=datos.get("target_logico", "pj:heroe"),
            target_fisico=_target_fisico(prueba_final, datos),
            evento_id=_evento_id(prueba_final, datos),
            payload_destino=datos.get("payload_destino"),
            argumentos_normalizados=dict(datos.get("argumentos_normalizados", {})),
            after_state_esperado=after_state_final,
        )
        return EfectoPersistido(
            clase=clase,  # type: ignore[arg-type]
            estado="INTENT",  # type: ignore[arg-type]
            effect_seq=effect_seq,
            prueba=prueba_final,
            replay_envelope=sobre,
            artefactos=list(artefactos),
            escena_origen=escena_origen,
            escena_destino_normalizada=escena_destino_normalizada,
            capitulo_destino_normalizada=capitulo_destino_normalizada,
        )


class CoordinadorUnidad:
    """Coordinador de la unidad `U` de una campaña (W4).

    Una instancia por campaña/uso; **no** guarda estado global y **no** es autoridad de
    persistencia: la autoridad es el ``turno_pendiente.json`` durable. El contexto
    transaccional se obtiene de ``self.contexto`` tras un ``begin_unidad``/reanudación.
    """

    def __init__(
        self,
        raiz_storage: Path | str,
        campaña_id: str,
        *,
        ejecutor_replay: EjecutorReplay | None = None,
        despachador_interno: Callable[..., Any] | None = None,
    ) -> None:
        self.raiz = Path(raiz_storage)
        self.campaña_id = campaña_id
        self._contexto: ContextoUnidad | None = None
        #: Ejecutor de replay inyectable. `None` ⇒ la recuperación de un efecto replayable
        #: **no** puede re-ejecutarlo: fail-closed (`RECOVERY_REQUIRED`), nunca no-op.
        #: W4 no contiene productores físicos; W6 inyecta los reales.
        self._ejecutor_replay = ejecutor_replay
        #: Seam programática **INTERNAL** (NK11.8) para `turno.confirmar`, inyectada por
        #: el borde W9 (`RegistroHerramientas.dispatch_interno`). Si es `None` (montajes
        #: W4-W8b sin registro cableado) se conserva la instanciación directa de W5; el
        #: camino productivo **siempre** la aporta, de modo que el commit usa la "vía
        #: normal del registro" y no una instancia directa.
        self._despachador_interno = despachador_interno

    def _ejecutar_replay(self, efecto: EfectoPersistido) -> None:
        """Invoca el ejecutor de replay inyectado (orquestación, NK6.1 paso 2a).

        W4 **no** escribe `S`/`N`/`E`/CREATE: delega en el ejecutor. Sin ejecutor
        conectado, un replay necesario es fail-closed (`ErrorProgramacionUnidad`): no se
        simula el efecto ni se declara éxito sin él (NK6.1).
        """
        if self._ejecutor_replay is None:
            raise ErrorProgramacionUnidad(
                "replay requerido sin ejecutor conectado: W4 no produce efectos físicos; "
                "W6 debe inyectar `ejecutor_replay` (fail-closed, NK6.1)"
            )
        self._ejecutor_replay(efecto)

    # -- rutas --------------------------------------------------------------- #

    @property
    def ruta_campaña(self) -> Path:
        return self.raiz / SUBDIR_CAMPAÑAS / self.campaña_id

    @property
    def ruta_pending(self) -> Path:
        return self.ruta_campaña / FICHERO_TURNO_PENDIENTE

    @property
    def contexto(self) -> ContextoUnidad | None:
        """Contexto vigente de la unidad (o `None` si no se ha abierto/reanudado)."""
        return self._contexto

    # -- BEGIN (NK8.2) ------------------------------------------------------- #

    def begin_unidad(
        self,
        tipo_unidad: str,
        *,
        sesion_predecesora_id: str | None,
        sesion_objetivo_id: str | None,
        llamador: Llamador,
        turno_tx_id_esperado: str | None = None,
    ) -> str:
        """Abre la unidad: construye y publica `U` `CLASE-A` (NK8.2).

        Guardas del kernel (NK3): si ya existe una `U`, un llamador **EXTERNO** recibe
        `RECOVERY_REQUIRED` (aquí `ErrorCardinalidadUnidad`, sin escribir); un llamador
        **INTERNO** hace JOIN. Si **no** existe `U` y el llamador es **INTERNO**, es un
        ERROR DE PROGRAMACIÓN.

        **JOIN con binding (NK3).** Un JOIN **hereda** la identidad de la unidad: no puede
        aportar otra tx. El llamador INTERNO debe aportar ``turno_tx_id_esperado`` (la
        identidad de la `U` a la que cree pertenecer); el JOIN solo procede si coincide
        con ``turno_tx_id`` del pending vigente. Sin él, o con uno divergente ⇒
        `ErrorProgramacionUnidad` (binding error, cero escrituras). Así un JOIN accidental
        a una `U` incompatible se rechaza.

        La publicación usa `crear_pending_durable_exclusivo` (sin TOCTOU): **nunca**
        ``if exists(): write()``.
        """
        if self.ruta_pending.exists():
            existente = self.leer_unidad()
            if llamador is Llamador.INTERNO:
                if turno_tx_id_esperado is None:
                    raise ErrorProgramacionUnidad(
                        "JOIN INTERNO sin `turno_tx_id_esperado`: no se une a una U "
                        "implícita (binding obligatorio, NK3)"
                    )
                if turno_tx_id_esperado != existente.turno_tx_id:
                    raise ErrorProgramacionUnidad(
                        f"JOIN INTERNO a tx {turno_tx_id_esperado!r} ≠ tx vigente "
                        f"{existente.turno_tx_id!r} (RECHAZO_IDENTIDAD, NK3)"
                    )
                self._contexto = ContextoUnidad(self, existente.turno_tx_id)
                return existente.turno_tx_id
            raise ErrorCardinalidadUnidad(
                f"ya existe una U abierta en {self.ruta_pending} (cardinalidad 1, NK3)"
            )
        if llamador is Llamador.INTERNO:
            raise ErrorProgramacionUnidad(
                "llamador INTERNO sin U abierta: no hay unidad que unir (NK3)"
            )

        turno_tx_id = uuid.uuid4().hex
        prueba_manifest = self._prueba_manifest()
        pre_frontier = self._frontera_predecesora(sesion_predecesora_id)
        fronteras_iniciales = FronterasIniciales(
            evento_tail=self._tail_fisico_eventos(),
            sesion_predecesora=pre_frontier,
            narrativa_bytes=self._longitud_narrativa(),
        )
        u = TurnoPendiente(
            turno_tx_id=turno_tx_id,
            tipo_unidad=tipo_unidad,  # type: ignore[arg-type]
            campaña_id=self.campaña_id,
            sesion_predecesora_id=sesion_predecesora_id,
            sesion_objetivo_id=sesion_objetivo_id,
            turno_base=self._turno_base(),
            prueba_manifest=prueba_manifest,
            fronteras_iniciales=fronteras_iniciales,
            sesion_predecesora_frontier=pre_frontier,
            sesion_objetivo_frontier=None,
            fase_ejecucion=_FASE_INICIAL[tipo_unidad],
            clasificacion_storage=None,
            operaciones=[],
            suboperaciones=[],
            effects_enrolled=0,
        )
        # FRONTERA OBJETIVO (NK8.2 paso 6-bis): el fold sin efectos `APPLIED`.
        u.sesion_objetivo_frontier = frontier_objetivo_esperado(u)
        if tipo_unidad in TIPOS_CON_TESTIGO:
            u.clasificacion_storage = self._capturar_testigo(u)
        # NK8.2 paso 7: la publicación del BEGIN es SIEMPRE creación exclusiva. Nunca
        # `if exists(): write()`: si una `U` apareció entre la guarda de cardinalidad y
        # aquí (creador concurrente), `os.link`/`O_EXCL` la detecta y NO se sobrescribe.
        self._crear_unidad_exclusiva(u)
        self._contexto = ContextoUnidad(self, turno_tx_id)
        return turno_tx_id

    # -- W7: batch durable de tool calls (NK4.7-bis) ------------------------ #

    def publicar_tool_batch(self, batch: LLMToolBatch) -> TurnoPendiente:
        """PUBLICA durablemente un `LLMToolBatch` en `U.tool_batches` (NK4.7-bis, F-08).

        Una `U NORMAL` puede contener 0..N respuestas del LLM con `tool_calls`; cada
        respuesta publica **un** batch, APPEND-ONLY, en orden de round (posición en la
        lista). Reglas:

        - binding de identidad: `batch_id`/`invocation_id` deben ser exactamente los que
          derivan de `(campaña_id, turno_tx_id, response_identity, ordinal)` con
          `NAMESPACE_R1_05`; cualquier otra identidad ⇒ fail-closed;
        - retry idempotente: mismo `batch_id` + mismo contenido ⇒ no se re-apenda;
          mismo `batch_id` + contenido distinto ⇒ fail-closed, sin sobrescribir;
        - un batch **nuevo** (batch_id distinto) se apenda al final, pero **sólo** cuando
          todos los batches previos están **completamente planificados** (cada invocación
          con su `ToolInvocationPlan`): el batch precede a sus propios planes y no se
          salta un batch previo pendiente (NK4.7-bis).
        """
        from dm_agent.nucleo.identidad import batch_id as _batch_id
        from dm_agent.nucleo.identidad import invocation_id as _inv_id

        actual = self.leer_unidad()
        if not batch.invocaciones:
            raise ErrorPlanificacionUnidad(
                "un `LLMToolBatch` sin invocaciones no se publica: `tool_batches` queda "
                "`[]` cuando la respuesta no trae `tool_calls` (NK4.7-bis)"
            )
        esperado_batch = _batch_id(actual.campaña_id, actual.turno_tx_id, batch.response_identity)
        if batch.batch_id != esperado_batch:
            raise ErrorPlanificacionUnidad(
                f"batch_id {batch.batch_id!r} != uuid5 esperado {esperado_batch!r} "
                "(identidad no determinista, fail-closed, NK4.7-ter)"
            )
        for inv in batch.invocaciones:
            esperada = _inv_id(actual.turno_tx_id, batch.batch_id, inv.ordinal)
            if inv.invocation_id != esperada:
                raise ErrorPlanificacionUnidad(
                    f"invocation_id {inv.invocation_id!r} != uuid5 esperado {esperada!r} "
                    "(ordinal/identidad divergentes, NK4.7-ter)"
                )
        existente = next((b for b in actual.tool_batches if b.batch_id == batch.batch_id), None)
        if existente is not None:
            if existente.model_dump(mode="json") == batch.model_dump(mode="json"):
                return actual
            raise ErrorPlanificacionUnidad(
                "ya hay un `LLMToolBatch` durable con el mismo `batch_id` y contenido "
                "distinto: es inmutable y append-only, no se sobrescribe (fail-closed, "
                "NK4.7-bis regla 1)"
            )
        # Batch nuevo: sólo se apenda cuando TODOS los batches previos están COMPLETOS
        # (cada invocación planificada **y** todos sus efectos `APPLIED`). No basta
        # «planificado»: un batch con efectos pendientes no precede a la siguiente
        # respuesta del LLM (F-08, NK4.7-bis). El retry del MISMO batch se resuelve antes
        # (`existente`), de modo que republicar un batch idéntico sigue siendo idempotente
        # aunque todavía esté en ejecución.
        for previo in actual.tool_batches:
            if not _batch_completo(actual, previo):
                raise ErrorPlanificacionUnidad(
                    f"no se apenda un batch nuevo: el batch previo {previo.batch_id!r} no "
                    "está COMPLETO (invocaciones sin plan o efectos no `APPLIED`); el batch "
                    "previo debe materializarse antes de la siguiente respuesta del LLM "
                    "(fail-closed, NK4.7-bis, F-08)"
                )
        nuevo = actual.model_copy(deep=True)
        nuevo.tool_batches.append(batch.model_copy(deep=True))
        # NK3-ter: una respuesta del LLM con `tool_calls` en un `NORMAL` pasa el turno a
        # `EN_ESPERA_DE_TOOL` (hay un `LLMToolBatch` pendiente de procesar). La
        # transición se publica **junto** con el batch, en la misma escritura atómica.
        if str(nuevo.tipo_unidad) == "NORMAL":
            nuevo.fase_ejecucion = FaseEjecucion.EN_ESPERA_DE_TOOL
        self._publicar_unidad(nuevo, base_esperada=actual)
        return nuevo

    # -- lectura y publicación ----------------------------------------------- #

    def leer_unidad(self) -> TurnoPendiente:
        """Deserializa la `U` durable actual (round-trip canónico)."""
        return TurnoPendiente.model_validate_json(self.ruta_pending.read_text(encoding="utf-8"))

    def _crear_unidad_exclusiva(self, u: TurnoPendiente) -> None:
        """Publica la `U` NUEVA del BEGIN con **creación exclusiva** y durable (NK8.2 paso 7).

        Usa ``crear_pending_durable_exclusivo`` **sin** rama `exists()`: la exclusión la da
        la primitiva (`O_EXCL`/`os.link`), no una comprobación previa (sin TOCTOU). Si ya
        existe una `U` (creador concurrente que ganó la carrera), `FileExistsError` se
        traduce al error normativo de cardinalidad (`ErrorCardinalidadUnidad` =
        `RECOVERY_REQUIRED`, NK3): **nunca** se sobrescribe el pending ajeno.
        """
        texto = _serializar(u)
        try:
            crear_pending_durable_exclusivo(self.ruta_pending, texto)
        except FileExistsError as exc:
            raise ErrorCardinalidadUnidad(
                f"ya existe una U abierta en {self.ruta_pending} (cardinalidad 1, NK3)"
            ) from exc

    def _cargar_actual_exigiendo(self, u_esperada: TurnoPendiente) -> TurnoPendiente:
        """Carga el `U` durable **vigente** y exige que sea el snapshot esperado (NK7.3/NK13).

        Única autoridad de sincronización de W4: la usan TODAS las rutas mutantes que
        reciben un `u` del llamador (`publicar_efecto_aplicado`, `recover_effect`,
        `clean_abort`) y las que publican una actualización sobre una base leída
        (`_publicar_unidad`). El `u` recibido es **como máximo una expectativa**; la
        autoridad es ``turno_pendiente.json``.

        Comprueba, en orden:

        1. **presencia**: el pending debe existir; si no, no hay autoridad vigente y
           actualizar con `os.replace` lo **resucitaría** ⇒ fail-closed.
        2. **parse estricto**: un pending corrupto falla como corrupción (no como
           «diferente, reintentar»); no se sobrescribe.
        3. **binding de campaña**: ``actual.campaña_id == self.campaña_id``.
        4. **binding de transacción**: ``actual.turno_tx_id == u_esperada.turno_tx_id``.
        5. **igualdad canónica completa**: ``serializar_turno_pendiente(actual) ==
           serializar_turno_pendiente(u_esperada)`` (W1b, round-trip lossless). Detecta
           cualquier cambio load-bearing: efecto añadido, estado cambiado, frontera
           cambiada, `TestigoStorage` cambiado, preparación A/B cambiada.

        Args:
            u_esperada: el snapshot que el llamador cree vigente.

        Returns:
            El `U` durable vigente (autoridad), ya validado.

        Raises:
            ErrorUnidadDesincronizada: pending ausente, divergente o de otra campaña/tx.
        """
        if not self.ruta_pending.exists():
            raise ErrorUnidadDesincronizada(
                f"no hay U durable vigente en {self.ruta_pending} (fail-closed, NK7.3/NK13)"
            )
        try:
            actual = self.leer_unidad()
        except (ValidationError, OSError, UnicodeDecodeError, ValueError) as exc:
            raise ErrorUnidadDesincronizada(
                f"U durable ilegible/corrupta en {self.ruta_pending}: {type(exc).__name__} "
                "(fail-closed, NK12.5)"
            ) from exc
        if actual.campaña_id != self.campaña_id:
            raise ErrorUnidadDesincronizada(
                f"U durable de campaña {actual.campaña_id!r} ≠ {self.campaña_id!r} "
                "(RECHAZO_IDENTIDAD, NK3)"
            )
        if actual.turno_tx_id != u_esperada.turno_tx_id:
            raise ErrorUnidadDesincronizada(
                f"U durable tx {actual.turno_tx_id!r} ≠ tx esperada "
                f"{u_esperada.turno_tx_id!r} (binding, NK1.5-ter)"
            )
        if _representacion_canonica(actual) != _representacion_canonica(u_esperada):
            raise ErrorUnidadDesincronizada(
                "U durable divergente del snapshot esperado por el llamador "
                "(stale snapshot; cero escrituras, NK7.3)"
            )
        return actual

    def _publicar_unidad(self, u: TurnoPendiente, *, base_esperada: TurnoPendiente) -> None:
        """Actualiza la `U` existente en UNA escritura atómica durable (W2a).

        Camino de **actualización** para productores, `marcar` y `publicar_efecto_aplicado`:
        todas mutan una `U` ya abierta. El **BEGIN** no pasa por aquí (usa
        ``_crear_unidad_exclusiva``, NK8.2 paso 7).

        **Update-only real:** antes de publicar exige que el durable vigente sea
        ``base_esperada`` (la base sobre la que se construyó `u`). Si el pending fue
        eliminado o avanzó, ``actualizar_pending_atomico_durable`` **no** se invoca: así
        `os.replace` nunca resucita un pending eliminado ni pisa un estado más nuevo.
        """
        self._cargar_actual_exigiendo(base_esperada)
        texto = _serializar(u)
        actualizar_pending_atomico_durable(self.ruta_pending, texto)

    def publicar_efecto_aplicado(
        self, u: TurnoPendiente, effect_seq: int, evidencia: Clasificacion
    ) -> TurnoPendiente:
        """PUBLICAR_EFECTO_APLICADO (NK7.3): `APPLIED` + frontera en UNA escritura.

        **Una sola** autoridad de publicación: la usan el camino normal y la recuperación.
        Pasos de NK7.3:

        1. **SINCRONIZAR** con el durable: cargar el `U` vigente y exigir que coincida
           con el `u` recibido (`_cargar_actual_exigiendo`). El `u` del llamador es una
           **expectativa**, no la autoridad: un snapshot stale ⇒ fail-closed, cero
           escrituras (NK7.3/NK1.5-ter).
        2. **RE-ADJUDICAR** la prueba del efecto contra el disco **AHORA** (NK7.3 paso 2:
           «la clasificación decide, no el llamador»). El argumento `evidencia` es sólo la
           *intención* del llamador: **no** es la autoridad. Un llamador que afirme
           `APPLIED` sin efecto físico demostrable **no** publica (cero escrituras).
        3. Sólo si la re-adjudicación es `APPLIED`, construir el snapshot coherente con
           **W3** (`construir_snapshot_aplicado`) sobre el `U` VIGENTE: `estado := APPLIED`
           **y** la frontera objetivo avanzada del fold, **juntos**.
        4. Publicar ese `U` en **una** escritura atómica durable (W2a).

        Devuelve el `U` publicado.

        Raises:
            ErrorUnidadDesincronizada: el durable no coincide con el `u` recibido.
            ErrorPublicacionUnidad: la re-adjudicación contra el disco (o la intención del
                llamador) no es `APPLIED`; cero escrituras.
        """
        # Paso 1: la autoridad es el durable vigente. Un `u` stale no publica.
        actual = self._cargar_actual_exigiendo(u)
        # Paso 2+3: la prueba manda. La re-adjudicación usa la MISMA observación de disco
        # que el clasificador de W3 (autoridad única `clasificar_efecto`), de modo que un
        # llamador no puede producir `APPLIED` sin evidencia física (NK7.3 paso 2 / C-8).
        real = _clasificar_efecto(_efecto_por_seq(actual, effect_seq), actual, self)
        if real is not Clasificacion.APPLIED or evidencia is not Clasificacion.APPLIED:
            raise ErrorPublicacionUnidad(
                "no se publica APPLIED: la re-adjudicación contra el disco da "
                f"{real.value!r} (intención del llamador {evidencia.value!r}) (NK7.3 paso 2)"
            )

        nuevo = construir_snapshot_aplicado(actual, effect_seq, real)
        # NK3-ter regla 4: la fase avanza en la MISMA escritura atómica que el efecto que
        # la provoca. `_fase_tras_aplicar` deriva el «próximo ítem normativo» del efecto
        # aplicado y del tipo de unidad (nunca de heurísticas de disco).
        fase = _fase_tras_aplicar(nuevo, effect_seq)
        if fase is None and str(nuevo.tipo_unidad) == "NORMAL":
            fase = _fase_normal_tras_aplicar(nuevo)
        if fase is not None and nuevo.fase_ejecucion != fase:
            nuevo.fase_ejecucion = fase
        self._publicar_unidad(nuevo, base_esperada=actual)
        return nuevo

    # -- recovery (NK6.1/NK8.3bis) ------------------------------------------- #

    def recover_effect(self, u: TurnoPendiente, effect_seq: int) -> ResultadoRecovery:
        """RECOVER_EFFECT (NK6.1): adjudica contra el disco AHORA y aplica la acción única.

        Pasos:

        0. **SINCRONIZAR** con el durable: cargar el `U` vigente y exigir que coincida con
           el `u` recibido (`_cargar_actual_exigiendo`). La recuperación **no** actúa sobre
           un snapshot stale: ni replay, ni publicación `APPLIED`, ni clean-abort, ni
           borrado. Divergencia ⇒ `ErrorUnidadDesincronizada`, cero escrituras.
        1. Adjudicar (clasificador de la clase del efecto) sobre el `U` VIGENTE:
           - `APPLIED` ⇒ si `U` no lo refleja, publicar con **la misma** primitiva
             (`publicar_efecto_aplicado`); no hay replay.
           - `UNDECIDABLE` ⇒ `RECOVERY_REQUIRED`, cero escrituras.
           - `INTEGRITY_ERROR`/`CORRUPTION` ⇒ `RECOVERY_REQUIRED` (nunca degrada a
             `NOT_APPLIED`, nunca clean-abort).
           - `NOT_APPLIED` ⇒ ramificar por `modo_replay` (paso 2).
        2. `REPLAYABLE` ⇒ replay exacto (los bytes del sobre) + re-adjudicación + publicar
           `APPLIED`. `RESIDUO…` ⇒ clean-abort si el predicado lo permite; si no,
           `RECOVERY_REQUIRED`. Modo ausente/fuera de enum ⇒ `RECOVERY_REQUIRED` (INVALID).
        """
        # Paso 0: la autoridad es el durable vigente; el `u` es una expectativa.
        actual = self._cargar_actual_exigiendo(u)
        efecto = _efecto_por_seq(actual, effect_seq)
        # Paso 0.a (NK8.3/NK11.2-bis, HOTFIX W6): para una transición de dominio,
        # `reparar_transiciones` (R0-03) corre SIEMPRE antes de adjudicar. Cierra por
        # huella un `P` a medias (apenda el evento que falta, replaya la referencia y
        # `unlink`), de modo que la clasificación observa el estado/eventos FINALES y
        # no un parcial. Es idempotente y no toca `U`.
        if _es_transicion_dominio(efecto):
            self.reparar_r0_03()
            actual = self._cargar_actual_exigiendo(u)
            efecto = _efecto_por_seq(actual, effect_seq)
        clase = _clasificar_efecto(efecto, actual, self)
        if clase is Clasificacion.APPLIED:
            if efecto.estado != "APPLIED":
                self.publicar_efecto_aplicado(actual, effect_seq, clase)
                return ResultadoRecovery(EstadoRecovery.APPLIED, 1, "APPLIED persistido (NK6.1)")
            return ResultadoRecovery(EstadoRecovery.APPLIED, 0, "ya APPLIED (no re-ejecuta)")
        if clase in (
            Clasificacion.UNDECIDABLE,
            Clasificacion.INTEGRITY_ERROR,
            Clasificacion.CORRUPTION,
        ):
            return ResultadoRecovery(
                EstadoRecovery.RECOVERY_REQUIRED, 0, f"fail-closed: {clase.value} (NK6.1)"
            )
        # NOT_APPLIED ⇒ ramificar por modo_replay.
        modo = efecto.replay_envelope.modo_replay
        if modo == "REPLAYABLE":
            return self._replay_y_publicar(actual, efecto)
        if modo == "RESIDUO_NO_REPLAYABLE_R1_05_104":
            return self._resolver_residuo(actual, efecto)
        return ResultadoRecovery(
            EstadoRecovery.RECOVERY_REQUIRED, 0, "modo_replay ausente/fuera de enum (NK6.1 2d)"
        )

    def _replay_y_publicar(self, u: TurnoPendiente, efecto: EfectoPersistido) -> ResultadoRecovery:
        """Replay exacto del sobre + re-adjudicación + publicación durable (NK6.1 2a-2b).

        El replay es **orquestación**: W4 invoca el ejecutor inyectado (que produce el
        efecto físico), **re-observa** el storage (W2b/W3) y solo si W3 demuestra `APPLIED`
        publica `APPLIED`+frontera con la **misma** primitiva. El retorno del ejecutor
        **nunca** es autoridad semántica.
        """
        self._ejecutar_replay(efecto)
        clase = _clasificar_efecto(efecto, u, self)
        if clase is not Clasificacion.APPLIED:
            return ResultadoRecovery(
                EstadoRecovery.RECOVERY_REQUIRED, 0, f"replay no concluye APPLIED: {clase.value}"
            )
        self.publicar_efecto_aplicado(u, efecto.effect_seq, clase)
        return ResultadoRecovery(EstadoRecovery.APPLIED, 1, "replay + re-adjudicación APPLIED")

    def _resolver_residuo(self, u: TurnoPendiente, efecto: EfectoPersistido) -> ResultadoRecovery:
        """Residuo `NOT_APPLIED`: clean-abort si el predicado lo permite (NK6.1 2c/NK13).

        `u` es aquí el `U` durable **vigente** (ya validado por `recover_effect`): el
        predicado de elegibilidad se evalúa contra él, nunca contra un snapshot stale.
        """
        from dm_agent.estado.aborto import aborto_limpio_permitido

        if not aborto_limpio_permitido(u, self.raiz):
            return ResultadoRecovery(
                EstadoRecovery.RECOVERY_REQUIRED, 0, "residuo NOT_APPLIED no elegible (NK13)"
            )
        self.clean_abort(u)
        return ResultadoRecovery(EstadoRecovery.CLEAN_ABORT, 0, "aborto limpio de unidad (NK13)")

    def clean_abort(self, u: TurnoPendiente) -> None:
        """Aborto limpio de la UNIDAD (NK13): `unlink U` durable, sin COMMIT ni tocar `M`.

        **No** borra artefactos productivos ni «deshace» efectos: el testigo demuestra que
        no hubo mutación según el contrato.

        **Autoridad vigente:** antes del `unlink`, carga el `U` durable y exige que sea el
        snapshot esperado (`_cargar_actual_exigiendo`). Así un `u` stale **no** puede
        borrar un pending más nuevo: divergencia ⇒ fail-closed, cero borrados. La
        elegibilidad (tipo, clase, estados, testigo, commit ausente) se evalúa sobre el
        durable vigente, no sobre el argumento.

        Raises:
            ErrorUnidadDesincronizada: el durable no coincide con el `u` recibido.
        """
        actual = self._cargar_actual_exigiendo(u)
        eliminar_pending_durable(self.ruta_pending)
        del actual  # el sujeto del borrado es el pending vigente, ya validado

    # -- datos del BEGIN ----------------------------------------------------- #

    def _prueba_manifest(self) -> PruebaManifest:
        """Prueba del predecesor (NK1.2): `M` ahora, o marca explícita de ausencia."""
        ruta_m = self.ruta_campaña / FICHERO_ESTADO
        if not ruta_m.is_file():
            return PruebaManifest(existia=False, sha256=hashlib.sha256(b"").hexdigest())
        crudo = ruta_m.read_bytes()
        m = EstadoPartida.model_validate_json(crudo.decode("utf-8"))
        rep = RepresentacionManifest(
            id=m.id,
            campaña_id=m.campaña_id,
            turno=m.turno,
            sesion_id=m.sesion_id,
            escena_actual=m.escena_actual,
            capitulo_id=m.capitulo_id,
            fase_actual=str(m.fase_actual),
            personaje_activo_id=m.personaje_activo_id,
            sesion_bytes_confirmados=m.sesion_bytes_confirmados,
            sesion_prefix_sha256=m.sesion_prefix_sha256,
            narrativa_bytes_confirmados=m.narrativa_bytes_confirmados,
            narrativa_prefix_sha256=m.narrativa_prefix_sha256,
            evento_confirmado_id=m.evento_confirmado_id,
            eventos_byte_offset=m.eventos_byte_offset,
            eventos_prefix_sha256=m.eventos_prefix_sha256,
            version_schema=m.version_schema,
        )
        return PruebaManifest(
            existia=True, sha256=hashlib.sha256(crudo).hexdigest(), representacion=rep
        )

    def _turno_base(self) -> int:
        ruta_m = self.ruta_campaña / FICHERO_ESTADO
        if not ruta_m.is_file():
            return 0
        m = EstadoPartida.model_validate_json(ruta_m.read_text(encoding="utf-8"))
        return m.turno

    def _frontera_predecesora(self, sesion_predecesora_id: str | None) -> SessionFrontier | None:
        """Frontera MEDIDA del stream predecesor (NK8.2 paso 6); `null` ⇔ sin predecesor."""
        if sesion_predecesora_id is None:
            return None
        ruta_s = self.raiz / SUBDIR_SESIONES / f"{sesion_predecesora_id}.jsonl"
        offset = longitud_fisica(ruta_s) if ruta_s.exists() else 0
        datos = ruta_s.read_bytes() if ruta_s.exists() else b""
        return SessionFrontier(
            session_id=sesion_predecesora_id,
            ruta_relativa=f"{SUBDIR_SESIONES}/{sesion_predecesora_id}.jsonl",
            byte_offset=offset,
            prefix_sha256=hashlib.sha256(datos[:offset]).hexdigest(),
            sha256_cabecera=_sha256_cabecera(datos),
            identidad=sesion_predecesora_id,
            rol="sesion_predecesora",
        )

    def _tail_fisico_eventos(self) -> str | None:
        """Último `id` FÍSICO de `E` en el BEGIN, o `None` (NK1.3-bis)."""
        ruta_e = self.ruta_campaña / FICHERO_EVENTOS
        if not ruta_e.is_file():
            return None
        ultimo: str | None = None
        for linea in ruta_e.read_text(encoding="utf-8").splitlines():
            if not linea.strip():
                continue
            try:
                ultimo = str(__import__("json").loads(linea).get("id"))
            except (ValueError, AttributeError):
                continue
        return ultimo

    def _longitud_narrativa(self) -> int | None:
        """Frontera medida de `N` en el BEGIN; `None` = UNKNOWN (NK1.3-bis regla 5)."""
        from dm_agent.estado.io import ErrorLongitudFisica

        ruta_n = self.ruta_campaña / "narrativa" / "entradas.jsonl"
        try:
            return longitud_fisica(ruta_n, ausencia_es_vacio=True)
        except ErrorLongitudFisica:
            return None

    def _capturar_testigo(self, u: TurnoPendiente) -> TestigoStorage:
        """Captura el `TestigoStorage` del BEGIN (NK8.5) con el inventario productivo."""
        from dm_agent.estado.testigo import inventario_productivo

        inventario = list(inventario_productivo(self.raiz, scope=self.campaña_id).values())
        ruta_m = self.ruta_campaña / FICHERO_ESTADO
        return TestigoStorage(
            campaña_id=self.campaña_id,
            tipo_unidad=u.tipo_unidad,
            medida_en_begin=MedidaEnBegin(
                M_path=f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/{FICHERO_ESTADO}",
                M_ausente=not ruta_m.is_file(),
                inventario=inventario,
                fronteras_confirmadas=FronterasConfirmadasTestigo(
                    evento_tail=u.fronteras_iniciales.evento_tail,
                    sesion_bytes=(
                        u.sesion_predecesora_frontier.byte_offset
                        if u.sesion_predecesora_frontier is not None
                        else None
                    ),
                    narrativa_bytes=u.fronteras_iniciales.narrativa_bytes,
                ),
            ),
            layout={
                "M_path": f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/{FICHERO_ESTADO}",
                "E_path": f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/{FICHERO_EVENTOS}",
                "S_path": (
                    f"{SUBDIR_SESIONES}/{u.sesion_objetivo_id}.jsonl"
                    if u.sesion_objetivo_id is not None
                    else ""
                ),
                "N_path": f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/narrativa/entradas.jsonl",
            },
            operacion={"tool": "turno.confirmar", "tipo_evento": "turno_confirmado"},
        )

    # -- W6: productores S / N / E / CREATE (INTENT → efecto → APPLIED) ----- #

    def _ctx(self) -> ContextoUnidad:
        """Contexto transaccional vigente (W6 exige BEGIN/JOIN previo, NK4.6 regla 6)."""
        if self._contexto is None:
            raise ErrorProgramacionUnidad(
                "W6 exige un contexto de unidad (BEGIN/JOIN) antes de preparar efectos"
            )
        return self._contexto

    def _handle_de(self, identidad: str) -> EfectoPreparado:
        """Handle del efecto durable con esa identidad (`op_id`/`subop_id`).

        Lee el `U` durable (no un intent en RAM): la identidad del dueño es la que el
        productor acaba de derivar. Unión entre PREPARE y EXECUTE.
        """
        u = self.leer_unidad()
        for dueno in list(u.operaciones) + list(u.suboperaciones):
            efecto = dueno.efecto
            if efecto is not None and efecto.replay_envelope.identidad == identidad:
                return EfectoPreparado(
                    effect_seq=efecto.effect_seq,
                    clase=efecto.clase,
                    writer_family=str(efecto.replay_envelope.dueño_escritor.writer_family),
                )
        raise ErrorProductorUnidad(f"no se encontró el efecto preparado {identidad!r} (W6)")

    def _efecto_y_verificar(
        self, preparado: EfectoPreparado
    ) -> tuple[TurnoPendiente, EfectoPersistido]:
        """Carga el `U` durable y verifica que el handle casa con el efecto (fail-closed)."""
        u = self.leer_unidad()
        efecto = _efecto_por_seq(u, preparado.effect_seq)
        familia = str(efecto.replay_envelope.dueño_escritor.writer_family)
        if efecto.clase != preparado.clase or familia != preparado.writer_family:
            raise ErrorProductorUnidad(
                f"handle {preparado.clase}/{preparado.writer_family!r} no casa con el efecto "
                f"durable {efecto.clase}/{familia!r} (fail-closed, W6)"
            )
        return u, efecto

    def _base_offset(self, u: TurnoPendiente, artefacto: str, disco: int) -> int:
        """Offset inicial de un nuevo append SOBRE `artefacto` (autoridad del prefijo).

        Es el máximo entre la longitud física observada y el `offset_final_esperado` de los
        `APPEND_BACKED` REPLAYABLE ya inscritos en esta `U` sobre el mismo artefacto. En el
        camino canónico (cada append ejecutado/publicado antes del siguiente) ese máximo es
        la longitud física. Un valor **mayor** que la longitud física significa que el nuevo
        intent dependería de bytes aún no materializados: `_preparar_append` lo rechaza
        (W6-m-02, NK8.4 secuencial).
        """
        base = disco
        for efecto in _efectos_en_orden(u):
            if efecto.clase != "APPEND_BACKED":
                continue
            if not isinstance(efecto.prueba, PruebaAppendReplayable):
                continue
            if efecto.prueba.artefacto == artefacto:
                base = max(base, efecto.prueba.offset_final_esperado)
        return base

    def _calcular_append(
        self,
        *,
        clase_artefacto: str,
        registro: dict[str, Any] | None,
        entrada: Any | None,
        timestamp: str | None,
        session_id: str | None,
        after_state_factory: Any,
        session_frontier_id: str | None,
    ) -> tuple[str, bytes, int, Any]:
        """Calcula los bytes y el `after_state` de UN append, SIN inscribirlo (W7).

        Extracción **pura** (sin publicar) del núcleo común de los productores APPEND
        de W6 (`_preparar_append`). Ambos caminos comparten **esta** lógica para que el
        guard de prefijo futuro (W6-m-02) no se pueda duplicar ni divergir. Devuelve
        `(artefacto, bytes_a, offset_inicial, after_state)`.
        """
        ctx = self._ctx()
        u = self.leer_unidad()
        if clase_artefacto == "S":
            sid = session_id or ctx.sesion_objetivo_id
            if sid is None:
                raise ErrorProductorUnidad("S append sin sesión objetivo (NK7.1)")
            artefacto = f"{SUBDIR_SESIONES}/{sid}.jsonl"
            ruta = self.raiz / artefacto
            from dm_agent.persistencia.sesion import Sesion

            datos_disco = ruta.read_bytes() if ruta.exists() else b""
            assert registro is not None
            registro.setdefault("timestamp", timestamp)
            bytes_a = Sesion(ruta).bytes_de_registro(registro)
            rol_frontier = "sesion_objetivo"
            id_frontier = sid
        else:
            c = self.campaña_id
            artefacto = f"{SUBDIR_CAMPAÑAS}/{c}/narrativa/entradas.jsonl"
            ruta = self.raiz / artefacto
            from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

            datos_disco = ruta.read_bytes() if ruta.exists() else b""
            assert entrada is not None
            bytes_a = GestorMemoriaNarrativa(self.raiz).bytes_de_entrada(entrada)
            rol_frontier = "narrativa"
            id_frontier = session_frontier_id or f"narrativa:{c}"
        offset_inicial = self._base_offset(u, artefacto, len(datos_disco))
        # W6-m-02: un APPEND sólo puede sellarse contra un prefijo que EXISTE físicamente.
        # Si el offset inicial anticipa bytes aún no materializados de un APPEND anterior
        # pendiente, el `after_state` (SESSION_PREFIX/NARRATIVA_PREFIX) sería un oráculo
        # imposible. NK8.4 es secuencial (prepare→execute→publish→siguiente prepare):
        # fail-closed en PREPARE, sin publicar un segundo INTENT ni escribir nada.
        if offset_inicial > len(datos_disco):
            raise ErrorPrepareIlegal(
                f"APPEND sobre {artefacto!r} con offset_inicial={offset_inicial} > longitud "
                f"física {len(datos_disco)}: el after_state dependería de bytes futuros de un "
                "APPEND anterior aún no materializado (NK8.4 prepare→execute→publish; "
                "fail-closed, W6-m-02)"
            )
        prefijo = datos_disco[:offset_inicial]
        fin = offset_inicial + len(bytes_a)
        prefijo_resultante = prefijo + bytes_a
        fr = SessionFrontier(
            session_id=id_frontier,
            ruta_relativa=artefacto,
            byte_offset=fin,
            prefix_sha256=hashlib.sha256(prefijo_resultante).hexdigest(),
            sha256_cabecera=_sha256_cabecera(datos_disco),
            identidad=id_frontier,
            rol=rol_frontier,  # type: ignore[arg-type]
        )
        after = after_state_factory(identidad=id_frontier, frontera=fr)
        return artefacto, bytes_a, offset_inicial, after

    def _preparar_append(
        self,
        *,
        clase_artefacto: str,
        registro: dict[str, Any] | None,
        entrada: Any | None,
        timestamp: str | None,
        session_id: str | None,
        nombre: str,
        target_logico: str,
        transition_kind: str,
        writer_family: str,
        after_state_factory: Any,
        session_frontier_id: str | None,
    ) -> EfectoPreparado:
        """Núcleo común de los productores APPEND de W6 (S y N), sin semántica duplicada.

        Sella los bytes **antes** del efecto, calcula el `after_state` (SESSION_PREFIX o
        NARRATIVA_PREFIX) y publica el `INTENT` durable con el writer family resuelto.
        """
        ctx = self._ctx()
        artefacto, bytes_a, offset_inicial, after = self._calcular_append(
            clase_artefacto=clase_artefacto,
            registro=registro,
            entrada=entrada,
            timestamp=timestamp,
            session_id=session_id,
            after_state_factory=after_state_factory,
            session_frontier_id=session_frontier_id,
        )
        op_id = ctx.preparar_operacion_efecto(
            nombre,
            clase="APPEND_BACKED",
            prueba=_prueba_append_replayable(
                artefacto=artefacto, offset_inicial=offset_inicial, bytes_canonicos=bytes_a
            ),
            datos_replay={
                "payload_destino": bytes_a.hex(),
                "target_logico": target_logico,
                "transition_kind": transition_kind,
            },
            after_state=after,
            artefactos=[artefacto],
            writer_family=writer_family,
        )
        return self._handle_de(op_id)

    def preparar_s_user(
        self,
        content: str,
        *,
        timestamp: str,
        session_id: str | None = None,
        nombre: str = "S.user",
    ) -> EfectoPreparado:
        """Prepara el append `S.user` con bytes sellados antes del efecto (W6)."""
        return self._preparar_append(
            clase_artefacto="S",
            registro={"tipo": "user", "content": content},
            entrada=None,
            timestamp=timestamp,
            session_id=session_id,
            nombre=nombre,
            target_logico="sesion",
            transition_kind="sesion",
            writer_family="Sesion",
            after_state_factory=lambda *, identidad, frontera: AfterStateSessionPrefix(
                writer_family="Sesion", identidad=identidad, frontera_esperada=frontera
            ),
            session_frontier_id=None,
        )

    def preparar_s_assistant(
        self,
        content: str,
        *,
        timestamp: str,
        session_id: str | None = None,
        nombre: str = "S.assistant",
    ) -> EfectoPreparado:
        """Prepara el append `S.assistant` (cierre de `NORMAL`) (W6)."""
        return self._preparar_append(
            clase_artefacto="S",
            registro={"tipo": "assistant", "content": content},
            entrada=None,
            timestamp=timestamp,
            session_id=session_id,
            nombre=nombre,
            target_logico="sesion",
            transition_kind="sesion",
            writer_family="Sesion",
            after_state_factory=lambda *, identidad, frontera: AfterStateSessionPrefix(
                writer_family="Sesion", identidad=identidad, frontera_esperada=frontera
            ),
            session_frontier_id=None,
        )

    def preparar_s_tool_call(
        self,
        nombre_api: str,
        argumentos: dict[str, Any],
        *,
        timestamp: str,
        session_id: str | None = None,
        nombre: str = "S.tool_call",
    ) -> EfectoPreparado:
        """Prepara el append `S.tool_call` (W6)."""
        return self._preparar_append(
            clase_artefacto="S",
            registro={"tipo": "tool_call", "nombre_api": nombre_api, "argumentos": argumentos},
            entrada=None,
            timestamp=timestamp,
            session_id=session_id,
            nombre=nombre,
            target_logico="sesion",
            transition_kind="sesion",
            writer_family="Sesion",
            after_state_factory=lambda *, identidad, frontera: AfterStateSessionPrefix(
                writer_family="Sesion", identidad=identidad, frontera_esperada=frontera
            ),
            session_frontier_id=None,
        )

    def preparar_s_tool_result(
        self,
        nombre_api: str,
        resultado: dict[str, Any],
        *,
        ok: bool = True,
        timestamp: str,
        session_id: str | None = None,
        nombre: str = "S.tool_result",
    ) -> EfectoPreparado:
        """Prepara el append `S.tool_result` (W6)."""
        return self._preparar_append(
            clase_artefacto="S",
            registro={
                "tipo": "tool_result",
                "nombre_api": nombre_api,
                "ok": ok,
                "resultado": resultado,
            },
            entrada=None,
            timestamp=timestamp,
            session_id=session_id,
            nombre=nombre,
            target_logico="sesion",
            transition_kind="sesion",
            writer_family="Sesion",
            after_state_factory=lambda *, identidad, frontera: AfterStateSessionPrefix(
                writer_family="Sesion", identidad=identidad, frontera_esperada=frontera
            ),
            session_frontier_id=None,
        )

    def preparar_n(self, entrada: Any, *, nombre: str = "n.registrar") -> EfectoPreparado:
        """Prepara el append de una `EntradaNarrativa` a `N` (W6).

        Familia resuelta: `GestorMemoriaNarrativa.registrar_entrada`. **No** escribe
        `bitacora.md` (proyección derivada, W10).
        """
        return self._preparar_append(
            clase_artefacto="N",
            registro=None,
            entrada=entrada,
            timestamp=None,
            session_id=None,
            nombre=nombre,
            target_logico=f"narrativa:{self.campaña_id}",
            transition_kind="narrativa",
            writer_family="GestorMemoriaNarrativa.registrar_entrada",
            after_state_factory=lambda *, identidad, frontera: AfterStateNarrativaPrefix(
                writer_family="GestorMemoriaNarrativa.registrar_entrada",
                identidad=identidad,
                frontera_esperada=frontera,
            ),
            session_frontier_id=entrada.sesion_id,
        )

    def preparar_evento(
        self,
        eventos: list[Evento],
        *,
        nombre: str = "evento.registrar",
        op_id: str | None = None,
    ) -> EfectoPreparado:
        """Prepara un efecto `EVENT_BACKED` general (W6) dentro de una contenedora.

        El `EVENT_BACKED` es una **suboperación** (NK8.4: una transición de dominio por
        subop). El productor general **rechaza** el evento canónico de commit `C`
        (reservado a W5, NK9.3): ni su `id` (`commit_event_id`), ni su `tipo`. Así la vía
        general no puede duplicar el lifecycle de W5 ni saltarse R0-03.
        """
        ctx = self._ctx()
        u = self.leer_unidad()
        from dm_agent.nucleo.identidad import commit_event_id

        commit_id = commit_event_id(self.campaña_id, u.turno_tx_id)
        commit_tipo = TIPO_COMMIT_POR_CLASE[str(u.tipo_unidad)]
        for evento in eventos:
            if evento.id == commit_id or evento.tipo == commit_tipo:
                raise ErrorProductorUnidad(
                    "el evento de commit canónico C está reservado a W5 (turno.confirmar/R0-03); "
                    "el productor general E no lo escribe (NK9.3)"
                )
        artefacto = f"{SUBDIR_CAMPAÑAS}/{self.campaña_id}/{FICHERO_EVENTOS}"
        after = AfterStateEventSet(
            writer_family="RegistroEventosEstado",
            identidad="evento",
            eventos_esperados=[evento.model_dump_json() for evento in eventos],
        )
        contenedora = op_id or ctx.preparar_operacion_contenedora(nombre, artefactos=[artefacto])
        subop_id = ctx.preparar_suboperacion(
            contenedora,
            clase="EVENT_BACKED",
            nombre=nombre,
            eventos=list(eventos),
            datos_replay={"target_logico": "evento"},
            after_state=after,
            artefactos=[artefacto],
            writer_family="RegistroEventosEstado",
        )
        return self._handle_de(subop_id)

    def preparar_create(
        self,
        *,
        ruta: str,
        id_esperado: str,
        timestamp: str,
        nombre: str = "sesion.crear",
        bytes_cabecera: bytes | None = None,
    ) -> EfectoPreparado:
        """Prepara la `CREATE_BACKED` de la sesión objetivo (W6, NK8.4/NK11.4-ter).

        - binding de identidad: `id_esperado == stem(ruta) == U.sesion_objetivo_id`;
        - binding de campaña: la cabecera decodifica con `campaña_id == U.campaña_id`;
        - la cabecera **no** porta `sesion_id` (el id se liga por `stem(ruta)`);
        - `bytes_cabecera` sellados antes del efecto; la ejecución los escribe **exactos**
          con `O_EXCL`.
        """
        ctx = self._ctx()
        u = self.leer_unidad()
        ruta_canonica = f"{SUBDIR_SESIONES}/{id_esperado}.jsonl"
        if ruta != ruta_canonica:
            raise ErrorProductorUnidad(
                f"ruta CREATE {ruta!r} != canónica {ruta_canonica!r}: la ruta del sobre debe ser "
                "el ArtifactRef exacto, sin resolución por cwd/basename (NK11.4-ter)"
            )
        if Path(ruta).stem != id_esperado:
            raise ErrorProductorUnidad(
                f"id_esperado {id_esperado!r} != stem(ruta) {Path(ruta).stem!r} (NK11.4-ter)"
            )
        if u.sesion_objetivo_id != id_esperado:
            raise ErrorProductorUnidad(
                f"id_esperado {id_esperado!r} != U.sesion_objetivo_id {u.sesion_objetivo_id!r} "
                "(NK11.4-ter)"
            )
        from dm_agent.persistencia.sesion import _bytes_apertura

        if bytes_cabecera is None:
            bytes_cabecera = _bytes_apertura(self.campaña_id, timestamp)
        else:
            try:
                decodificada = json.loads(bytes_cabecera.decode("utf-8"))
            except (ValueError, UnicodeDecodeError) as exc:
                raise ErrorProductorUnidad(
                    "la cabecera CREATE no decodifica como JSON (INVALID, NK11.4-ter)"
                ) from exc
            if (
                not isinstance(decodificada, dict)
                or decodificada.get("tipo") != "sesion"
                or decodificada.get("campaña_id") != self.campaña_id
            ):
                raise ErrorProductorUnidad(
                    "cabecera de otra campaña/tipo: INVALID antes del sellado, cero escrituras "
                    "(NK11.4-ter)"
                )
        prueba = PruebaCreate(
            ruta=ruta,
            id_esperado=id_esperado,
            contenido_sha256=hashlib.sha256(bytes_cabecera).hexdigest(),
            cabecera_bytes_hex=bytes_cabecera.hex(),
        )
        after = AfterStateCreatedArtifact(
            writer_family="crear_sesion_estricta",
            identidad=id_esperado,
            ruta=ruta,
            id_esperado=id_esperado,
            contenido_sha256=prueba.contenido_sha256,
            cabecera_bytes_hex=prueba.cabecera_bytes_hex,
        )
        op_id = ctx.preparar_operacion_efecto(
            nombre,
            clase="CREATE_BACKED",
            prueba=prueba,
            datos_replay={
                "payload_destino": bytes_cabecera.hex(),
                "target_logico": f"sesion:{id_esperado}",
                "transition_kind": "create",
            },
            after_state=after,
            artefactos=[ruta],
            writer_family="crear_sesion_estricta",
        )
        return self._handle_de(op_id)

    def ejecutar_efecto(self, preparado: EfectoPreparado) -> None:
        """EJECUTA el efecto físico sellado (W6). Compartido con el replay.

        El retorno de los writers **no** decide nada: la adjudicación y la publicación son
        posteriores (`publicar_efecto`).
        """
        _, efecto = self._efecto_y_verificar(preparado)
        ejecutar_efecto_fisico(efecto, self.raiz, self.campaña_id)

    def publicar_efecto(self, preparado: EfectoPreparado) -> TurnoPendiente:
        """OBSERVA, ADJUDICA (W3) y PUBLICA `APPLIED`+frontera (W4) en una escritura.

        Si el disco no demuestra `APPLIED`, **no** publica: fail-closed (el retorno del
        writer nunca es autoridad).
        """
        u, efecto = self._efecto_y_verificar(preparado)
        real = _clasificar_efecto(efecto, u, self)
        if real is not Clasificacion.APPLIED:
            raise ErrorPublicacionUnidad(
                f"el efecto {preparado.effect_seq} no publica APPLIED: la re-adjudicación da "
                f"{real.value!r} (fail-closed, W6/NK7.3)"
            )
        return self.publicar_efecto_aplicado(u, preparado.effect_seq, real)

    def producir_efecto(self, preparado: EfectoPreparado) -> TurnoPendiente:
        """Camino normal completo W6: ejecutar el efecto físico y publicar `APPLIED`."""
        self.ejecutar_efecto(preparado)
        return self.publicar_efecto(preparado)

    def cerrar_ejecucion(self, u: TurnoPendiente) -> TurnoPendiente:
        """Cierre de ejecución de la unidad: publica `fase_ejecucion := COMPLETA` (W9).

        El **productor de cierre de la clase** (NK3-bis/NK3-ter) es el único que publica
        `COMPLETA`, junto con (o inmediatamente después de) el último efecto obligatorio.
        W9 lo expone aquí como una **escritura atómica única** sobre el `U` vigente: no
        reconstruye `TARGET` ni escribe `M` (eso es `PREPARE`/`COMMIT`, W5).

        `validar_U` (§NK12.2 e-ter) sigue comprobando en el COMMIT que la forma de
        `COMPLETA` es coherente con el tipo (p. ej. `NORMAL` con su `S.assistant`), de modo
        que un cierre prematuro NO puede colarse hasta `M`.

        Raises:
            ErrorUnidadDesincronizada: el durable no coincide con `u` (autoridad W4).
        """
        actual = self._cargar_actual_exigiendo(u)
        # Idempotencia (F-43): si ya está COMPLETA no se reescribe; un retry no duplica
        # ni diverge (el commit revalida con `validar_U`).
        if actual.fase_ejecucion == FaseEjecucion.COMPLETA:
            return actual
        nuevo = actual.model_copy(deep=True)
        nuevo.fase_ejecucion = FaseEjecucion.COMPLETA
        # Guarda local (F-11): el cierre no puede publicar una forma que `validar_U`
        # rechaza (p. ej. `NORMAL` sin `S.assistant`, NK12.2 e-ter). Deriva de la misma
        # autoridad que usa el COMMIT; no reimplementa la validación.
        ok_forma, motivo_forma = validar_u_gate(nuevo, self.campaña_id)
        if not ok_forma:
            raise ErrorPublicacionUnidad(
                f"cierre de ejecución rechazado por `validar_U` (fail-closed, F-11): {motivo_forma}"
            )
        self._publicar_unidad(nuevo, base_esperada=actual)
        return nuevo

    # -- W7: ejecución y recovery de planes de invocación ------------------- #

    def _producir_por_seq(self, effect_seq: int) -> TurnoPendiente:
        """Aplica o recupera un efecto del plan de forma IDEMPOTENTE (W7, NK4.7-bis).

        Re-adjudica contra el disco **antes** de cualquier mutación física (autoridad
        única W3/W4, ``recover_effect``): ``APPLIED`` ⇒ no escribe (si el `U` no lo
        refleja, publica la frontera); ``NOT_APPLIED`` ⇒ replay exacto del sobre;
        ``UNDECIDABLE``/``INTEGRITY_ERROR``/``CORRUPTION`` ⇒ fail-closed. **Nunca**
        re-ejecuta una mutación ya ``APPLIED`` (N15/NK6.1); así un retry de
        ``ejecutar_invocacion`` no duplica bytes.
        """
        res = self.recover_effect(self.leer_unidad(), effect_seq)
        if res.estado is not EstadoRecovery.APPLIED:
            raise ErrorPlanificacionUnidad(
                f"el efecto {effect_seq} no queda APPLIED: {res.estado.value} "
                f"({res.motivo}) (fail-closed, W7)"
            )
        return self.leer_unidad()

    def ejecutar_invocacion(self, inv: Invocacion) -> TurnoPendiente:
        """EJECUTA una invocación planificada en orden de `effect_seq` (W7).

        Orden estricto (NO PREFIX FUTURE): `S.tool_call` (ya `INTENT`) → efectos de
        dominio/evento/primer `N` (ya `INTENT`) → entradas `N` diferidas (se inscriben
        ahora, en orden, cada una tras la anterior `APPLIED`) → `S.tool_result` (se
        inscribe **ahora**, con el `S.tool_call` ya `APPLIED`). Nunca hay dos `INTENT`
        APPEND simultáneos sobre el mismo stream.

        **Idempotente**: cada efecto se re-adjudica antes de tocarse (`_producir_por_seq`),
        y el `S.tool_result` sólo se inscribe si aún no está enclavado en su
        `tool_result_effect_seq`. Repetir la llamada tras un éxito o tras un crash parcial
        no escribe bytes nuevos.
        """
        u = self.leer_unidad()
        plan = next((p for p in u.tool_plans if p.invocation_id == inv.invocation_id), None)
        if plan is None:
            raise ErrorPlanificacionUnidad(
                f"no hay plan para la invocación {inv.invocation_id!r} (fail-closed, W7)"
            )
        self._producir_por_seq(plan.append_tool_call.effect_seq)
        diferidos = {receta.effect_seq: receta for receta in plan.appends_diferidos}
        for seq in plan.efectos_previstos:
            if seq in diferidos:
                continue
            self._producir_por_seq(seq)
        for receta in plan.appends_diferidos:
            actual = self.leer_unidad()
            if not _efecto_existe(actual, receta.effect_seq):
                self._ctx().inscribir_entrada_diferida(receta, op_padre=f"tool:{inv.invocation_id}")
            self._producir_por_seq(receta.effect_seq)
        result_seq = plan.tool_result_effect_seq
        actual = self.leer_unidad()
        if _efecto_existe(actual, result_seq):
            efecto = _efecto_por_seq(actual, result_seq)
            if efecto.replay_envelope.identidad != f"tool_result:{inv.invocation_id}":
                raise ErrorPlanificacionUnidad(
                    f"el `effect_seq` {result_seq} del resultado está ocupado por otro "
                    "efecto (fail-closed, W7)"
                )
        else:
            self._ctx().inscribir_tool_result(inv, plan)
        self._producir_por_seq(result_seq)
        return self.leer_unidad()

    def reanudar_invocaciones(
        self, planificadores: RegistroPlanificadores | None = None
    ) -> TurnoPendiente:
        """RECOVERY de planes de tool calls sin volver a llamar al LLM (NK4.7-bis, F-08).

        Opera sobre **todos** los `tool_batches` durables en orden de round; dentro de
        cada batch, en orden de `ordinal` local. Pasos:

        1. Re-adjudica cada efecto ya inscrito por `effect_seq` (idempotente; no re-ejecuta
           una mutación `APPLIED`).
        2. Para cada plan publicado cuyo `S.tool_result` aún no está inscrito, lo inscribe
           desde la receta del plan y lo persiste.
        3. Si se aporta un `RegistroPlanificadores` puro, **continúa** las invocaciones de
           cada batch que aún no tienen plan, en orden de batch y de `ordinal`: planifica
           (sin LLM), publica el plan y lo materializa. Sin registro, el paso 3 es un
           no-op (los batches durables conservan lista/orden para que W9 los continúe).

        **Distinción de recovery (F-08).** Si el último batch durable está completo pero
        la unidad no cerró (`S.assistant` ausente) y la siguiente respuesta del LLM aún no
        existe, NO hay nada que reconstruir: el sistema necesita una **nueva inferencia**,
        no un replay del batch anterior. Esta función **no** la fabrica ni la infiere.

        Devuelve el `U` vigente. Es **idempotente**.
        """
        u = self.leer_unidad()
        if not u.tool_batches:
            return u
        for efecto in sorted(_efectos_en_orden(u), key=lambda e: e.effect_seq):
            res = self.recover_effect(self.leer_unidad(), efecto.effect_seq)
            if res.estado is not EstadoRecovery.APPLIED:
                return self.leer_unidad()
        # 1) Materializar los `S.tool_result` ya planificados cuyo efecto falta, en TODO
        #    batch y en orden de ordinal local (recovery de un batch conocido: cero LLM).
        u = self.leer_unidad()
        for batch in list(u.tool_batches):
            for plan in list(u.tool_plans):
                inv = next(
                    (i for i in batch.invocaciones if i.invocation_id == plan.invocation_id), None
                )
                if inv is None:
                    continue
                for receta in plan.appends_diferidos:
                    if not _efecto_existe(u, receta.effect_seq):
                        self._ctx().inscribir_entrada_diferida(
                            receta, op_padre=f"tool:{inv.invocation_id}"
                        )
                    self._producir_por_seq(receta.effect_seq)
                    u = self.leer_unidad()
                if _efecto_existe(u, plan.tool_result_effect_seq):
                    continue
                seq = self._ctx().inscribir_tool_result(inv, plan)
                self._producir_por_seq(seq)
                u = self.leer_unidad()
        if planificadores is None:
            return u
        # 2) Continuar las invocaciones SIN plan de cada batch, en orden de batch y de
        #    ordinal local: planifica (sin LLM), publica el plan y materializa. No se
        #    salta al siguiente batch si el anterior tiene una invocación pendiente.
        for batch in list(u.tool_batches):
            for inv in sorted(batch.invocaciones, key=lambda i: i.ordinal):
                actual = self.leer_unidad()
                if any(p.invocation_id == inv.invocation_id for p in actual.tool_plans):
                    continue
                ctx_plan = ContextoPlanificacion(
                    actual.campaña_id,
                    actual.turno_tx_id,
                    actual.sesion_objetivo_id,
                    timestamp=f"r1-05:{actual.turno_tx_id}",
                )
                plan_inv = planificadores.planificar(ctx_plan, inv)
                self._ctx().publicar_invocacion_planificada(inv, plan_inv)
                self.ejecutar_invocacion(inv)
                u = self.leer_unidad()
        return u

    # -- W5: COMMIT (NK9/NK10) ---------------------------------------------- #

    def reparar_r0_03(self) -> Any:
        """Paso 1 del COMMIT: `reparar_transiciones(c)` (R0-03 SIEMPRE primero, NK9.1).

        Reutiliza el mecanismo R0-03 existente: **no** se crea un recovery paralelo. Si
        un `P` murió entre la escritura de estado y el append, `reparar` lo cierra por la
        **huella** y apenda el evento desde el pendiente; la clasificación se hace
        **después** de la reparación, desde cero. Jamás se evalúa `TARGET` antes de reparar.
        """
        return self._transiciones().reparar(self.campaña_id)

    def _transiciones(self) -> Any:
        """Conmutador R0-03 cableado sobre esta raíz (W5).

        Se construye perezosamente y se **cachea** por instancia para no reabrir el
        `GestorEstado` en cada llamada. El conmutador es el único escritor de `M`
        (NK11.8): W5 no toca `estado_partida.json` por otra vía.
        """
        existente = getattr(self, "_transiciones_cache", None)
        if existente is not None:
            return existente
        transiciones = _transiciones_fisicas(self.raiz)
        self._transiciones_cache = transiciones
        return transiciones

    def _clasificar_todos_los_efectos(self, u: TurnoPendiente) -> tuple[bool, str]:
        """Paso 2 del COMMIT: clasifica TODOS los efectos AHORA (NK9.2 paso 2).

        La clasificación es la de W3 (vía ``clasificar_efecto`` de W4): la prueba manda,
        el `estado` durable es una caché. Cualquier efecto en `INTENT`/`NOT_APPLIED`/
        `UNDECIDABLE`/`INTEGRITY_ERROR`/`CORRUPTION` ⇒ no se prepara.
        """
        for efecto in _efectos_en_orden(u):
            real = _clasificar_efecto(efecto, u, self)
            if real is not Clasificacion.APPLIED:
                return False, (
                    f"efecto effect_seq={efecto.effect_seq} clasifica {real.value!r} != APPLIED "
                    "(NK9.2 paso 2)"
                )
        return True, ""

    def preparar_commit(
        self,
        u: TurnoPendiente,
        *,
        timestamp: str,
        personaje_seleccionado: str | None = None,
        combate_activo_personaje: str | None = None,
        fichas: list[str] | None = None,
    ) -> TurnoPendiente:
        """PREPARE (NK9.3): construye el `TARGET` y el `commit_event` y publica `CLASE-B`.

        Orden estricto:

        0. `PREPARE_LEGAL(U)` (NK6.4): completitud + todos los efectos `APPLIED`.
        1. `TARGET := recomponer_target(U)` (NK9.5), EstadoPartida v2 COMPLETO, UNA vez.
        2. `commit_event := construir_commit_event(U, TARGET, timestamp)` UNA vez; el `id`
           es función pura de `(campaña_id, turno_tx_id)` y se deriva ANTES del `TARGET`
           (SK-15): aquí `commit_id` se pasa a `recomponer_target`.
        3. persistir en `U` (UNA escritura atómica durable): `commit_event`,
           `commit_event_orden`, `commit_target_sha256` ⇒ `CLASE-A → CLASE-B`.

        El `timestamp` se **recibe** sellado por el llamador (una vez) y se persiste en
        `U.commit_event`: el reintento lo **lee**, nunca lo reconstruye (NK9.3).

        Raises:
            ErrorPrepareIlegal: `PREPARE_LEGAL` es falso (cero escrituras).
            ErrorUnidadDesincronizada: el durable no coincide con `u` (autoridad W4).
        """
        # Paso 0: gate de completitud ANTES de construir nada.
        legal, motivo = gate_completitud(u)
        if not legal:
            raise ErrorPrepareIlegal(motivo)
        # Paso 0-bis: clasificar TODOS los efectos AHORA (la prueba manda).
        ok_efectos, motivo_efectos = self._clasificar_todos_los_efectos(u)
        if not ok_efectos:
            raise ErrorPrepareIlegal(motivo_efectos)
        # Paso 0-bis-2 (K-C2): condición (C) `validar_U` de PREPARE_LEGAL (NK6.4).
        ok_val, motivo_val = validar_u_gate(u, self.campaña_id)
        if not ok_val:
            raise ErrorPrepareIlegal(motivo_val)
        # Paso 4-bis (K-C1): COBERTURA CONTIGUA del prefijo `E[0:O]` (NK9.2 4-bis/NK7.2).
        # Se mide `O` (= inicio del commit event) antes de construir el TARGET.
        o_precommit = medir_prefijo_precommit(self.ruta_campaña / FICHERO_EVENTOS).offset
        ok_cob, motivo_cob = cobertura_contigua_eventos(u, self.raiz, o=o_precommit)
        if not ok_cob:
            raise ErrorPrepareIlegal("COMMIT BLOQUEADO: " + motivo_cob)

        # SK-15: el `id` del commit es función pura y se deriva ANTES del TARGET.
        from dm_agent.nucleo.identidad import commit_event_id

        commit_id = commit_event_id(self.campaña_id, u.turno_tx_id)

        # R3 W7: si no viene sellada, se deriva de la operación APPLIED de `U`.
        if personaje_seleccionado is None:
            personaje_seleccionado = personaje_seleccionado_aplicado(u)
        fichas = self._fichas_para_seleccion(personaje_seleccionado, fichas)

        # Paso 1: TARGET (NK9.5), UNA vez.
        target_rec = recomponer_target(
            u,
            self.raiz,
            commit_id=commit_id,
            personaje_seleccionado=personaje_seleccionado,
            combate_activo_personaje=combate_activo_personaje,
            fichas=fichas,
        )

        # Paso 2: commit_event canónico UNA vez (NK9.3).
        evento = construir_commit_event(u, target_rec.estado, timestamp=timestamp)

        # Paso 3: publicar CLASE-A -> CLASE-B en UNA escritura atómica durable.
        actual = self._cargar_actual_exigiendo(u)
        nuevo = actual.model_copy(deep=True)
        nuevo.commit_event = json.loads(evento.model_dump_json())
        nuevo.commit_event_orden = commit_event_orden(actual)
        nuevo.commit_target_sha256 = sha256_target(target_rec.estado)
        self._publicar_unidad(nuevo, base_esperada=actual)
        return nuevo

    def recomponer_target(
        self,
        u: TurnoPendiente,
        *,
        commit_id: str,
        personaje_seleccionado: str | None = None,
        combate_activo_personaje: str | None = None,
        fichas: list[str] | None = None,
    ) -> Any:
        """Recompone el `TARGET` (NK9.5) — acceso público para tests y preflight."""
        return recomponer_target(
            u,
            self.raiz,
            commit_id=commit_id,
            personaje_seleccionado=personaje_seleccionado,
            combate_activo_personaje=combate_activo_personaje,
            fichas=fichas,
        )

    def _fichas_para_seleccion(
        self, seleccion: str | None, fichas: list[str] | None = None
    ) -> list[str] | None:
        """Fichas de la campaña para validar una selección; `None` sin selección.

        La selección se valida contra `fichas/` reales (fail-closed): la lista no se
        fabrica si no hay selección, para no alterar el resto de la precedencia.
        """
        if seleccion is None or fichas is not None:
            return fichas
        from dm_agent.estado.gestor import GestorEstado

        return GestorEstado(self.raiz).listar_fichas(self.campaña_id)

    def preflight_commit(self, u: TurnoPendiente) -> Any:
        """`preflight_commit(c, U)` (NK9.4) sobre el `TARGET` recomputado desde `U`.

        El `TARGET` se **recomputa** (es recomputable, no se persiste; NK9.5) con el
        `commit_id` ya persistido en `U.commit_event`, y se clasifica contra el disco
        AHORA. Devuelve un ``Preflight``.
        """
        if not es_clase_b(u):
            return Preflight.INVALID
        evento = commit_event_de(u)
        seleccion = personaje_seleccionado_aplicado(u)
        target_rec = resolver_target_para_preflight(
            u,
            self.raiz,
            commit_id=evento.id,
            personaje_seleccionado=seleccion,
            fichas=self._fichas_para_seleccion(seleccion),
        )
        return preflight_commit(u, self.raiz, target=target_rec.estado, commit_event=evento)

    def commit_unidad(
        self,
        u: TurnoPendiente,
        *,
        timestamp: str,
        personaje_seleccionado: str | None = None,
        combate_activo_personaje: str | None = None,
        fichas: list[str] | None = None,
    ) -> ResultadoCommit:
        """COMMIT completo de una unidad (NK9.2) — orquesta R0-03, verifica y limpia.

        Orden real, sin ambigüedad (SK-15/F-08):

        1. `reparar_r0_03()` (SIEMPRE primero).
        2. gate de completitud + clasificación de todos los efectos.
        3. si `U` es `CLASE-A` ⇒ `PREPARE` (construye TARGET + commit_event, publica
           `CLASE-B`); si ya es `CLASE-B` (reintento) ⇒ **no** se reconstruye nada.
        4. `preflight_commit` ⇒ PREDECESSOR / COMMIT_PENDIENTE / TARGET / INVALID.
        5. despacho (o no) de `turno.confirmar` con el `commit_event` **persistido**.
        6. verificar `M == TARGET`, `verificar_commit_event_confirmado(M, E)` y el binding
           byte a byte `E[C.id] === U.commit_event`.
        7. `unlink U` **EL ÚLTIMO** (`eliminar_pending_durable` + `fsync(dir)`).

        **Idempotente:** un `TARGET` exacto ⇒ cero re-despacho; un `COMMIT_PENDIENTE` ⇒
        se completa el append del **MISMO** evento persistido (cero reconstrucción).
        """
        # Paso 1: R0-03 SIEMPRE primero (NK9.1).
        self.reparar_r0_03()

        actual = self._cargar_actual_exigiendo(u)

        # R3 W7: la selección efectiva se deriva de la operación APPLIED de `U`
        # (`personaje.seleccionar`); no es una segunda autoridad durable.
        if personaje_seleccionado is None:
            personaje_seleccionado = personaje_seleccionado_aplicado(actual)
        fichas = self._fichas_para_seleccion(personaje_seleccionado, fichas)

        # Paso 1-bis-2 (K-C2): condición (C) `validar_U` de PREPARE_LEGAL (NK6.4),
        # aplicada TAMBIÉN en el camino de recovery/COMMIT_PENDIENTE: ningún path de
        # recovery puede confirmar una unidad cuya forma `validar_U` rechaza.
        ok_val, motivo_val = validar_u_gate(actual, self.campaña_id)
        if not ok_val:
            raise ErrorPrepareIlegal(motivo_val)

        if not es_clase_b(actual):
            legal, motivo = gate_completitud(actual)
            if not legal:
                raise ErrorPrepareIlegal(motivo)
            ok_efectos, motivo_efectos = self._clasificar_todos_los_efectos(actual)
            if not ok_efectos:
                raise ErrorPrepareIlegal(motivo_efectos)
            actual = self.preparar_commit(
                actual,
                timestamp=timestamp,
                personaje_seleccionado=personaje_seleccionado,
                combate_activo_personaje=combate_activo_personaje,
                fichas=fichas,
            )

        evento = commit_event_de(actual)
        target_rec = resolver_target_para_preflight(
            actual,
            self.raiz,
            commit_id=evento.id,
            personaje_seleccionado=personaje_seleccionado,
            combate_activo_personaje=combate_activo_personaje,
            fichas=fichas,
        )
        # Paso 4-bis (K-C1): COBERTURA CONTIGUA del prefijo `E[0:O]` (NK9.2 4-bis/NK7.2),
        # también en el camino de recovery (COMMIT_PENDIENTE/TARGET). `O` es el offset
        # persistido del TARGET (resuelto por `resolver_target_para_preflight`).
        o_precommit = target_rec.estado.eventos_byte_offset or 0
        ok_cob, motivo_cob = cobertura_contigua_eventos(actual, self.raiz, o=o_precommit)
        if not ok_cob:
            raise ErrorPrepareIlegal("COMMIT BLOQUEADO: " + motivo_cob)

        estado_preflight = preflight_commit(
            actual, self.raiz, target=target_rec.estado, commit_event=evento
        )

        despachos = 0
        if estado_preflight is Preflight.INVALID:
            raise ErrorCommit("preflight INVALID: RECOVERY_REQUIRED (cero escrituras, NK9.4)")
        if estado_preflight is Preflight.PREDECESSOR:
            # Un despacho con el evento persistido (cero reconstrucción).
            self._despachar_confirmar(target_rec.estado, evento)
            despachos = 1
        elif estado_preflight is Preflight.COMMIT_PENDIENTE:
            # Completar el append del MISMO evento persistido (orden R0-03).
            self._completar_commit_pendiente(actual, evento)
            despachos = 1
        # TARGET ⇒ cero despacho (no-op verificado, NK9.7).

        # Paso 6: verificación EXACTA contra el disco.
        self._verificar_commit(actual, target_rec.estado, evento)

        # Paso 7: unlink U EL ÚLTIMO (idempotente, NK9.7).
        eliminar_pending_durable(self.ruta_pending)
        return ResultadoCommit(preflight=estado_preflight, despachos=despachos)

    def _despachar_confirmar(self, target: EstadoPartida, evento: Evento) -> None:
        """Despacho del PREDECESSOR: una llamada a `turno.confirmar` (NK11.8).

        W9 usa la **vía normal del registro**: `RegistroHerramientas.dispatch_interno`
        con capacidad `INTERNAL` hardcodeada en el seam (el payload no la selecciona),
        manteniendo la lógica de commit en W5. Sin registro inyectado (montajes
        W4-W8b) se conserva la instanciación directa de W5; el borde productivo
        (`TurnoDurable`) **siempre** inyecta el seam.
        """
        u = self.leer_unidad()
        if self._despachador_interno is not None:
            try:
                resultado = self._despachador_interno(
                    "turno.confirmar",
                    self._contexto,
                    campaña_id=self.campaña_id,
                    target=target.model_dump(mode="json"),
                    eventos=[evento.model_dump(mode="json")],
                    tipo_unidad=str(u.tipo_unidad),
                    turno_tx_id=u.turno_tx_id,
                )
            except KeyError:
                # Registro sin `turno.confirmar` (montajes W4-W8b que no registran la
                # tool INTERNAL): se conserva la vía directa de W5. El borde productivo
                # SIEMPRE la registra (W8b), así que el camino real usa el seam.
                resultado = None
            if resultado is not None:
                if not resultado.ok:
                    raise ErrorCommit(f"turno.confirmar falló: {resultado.errores} (NK11.8)")
                return
        from dm_agent.herramientas.turno import TurnoConfirmar

        tool = TurnoConfirmar(self._transiciones())
        resultado = tool.ejecutar(
            None,
            campaña_id=self.campaña_id,
            target=target,
            eventos=[evento],
            tipo_unidad=str(u.tipo_unidad),
            turno_tx_id=u.turno_tx_id,
        )
        if not resultado.ok:
            raise ErrorCommit(f"turno.confirmar falló: {resultado.errores} (NK11.8)")

    def _completar_commit_pendiente(self, u: TurnoPendiente, evento: Evento) -> None:
        """COMMIT_PENDIENTE: R0-03 completa el append del MISMO evento persistido.

        El orden real R0-03 escribió `M` **antes** del evento; si el proceso cayó entre
        ambos, `M == TARGET` y `E` termina en `O` con `C.id ∉ E`. Se completa por la
        **misma** maquinaria R0-03 (`registrar_evento` de la reparación), con el evento
        **persistido** en `U.commit_event`: **cero** reconstrucción, cero nuevo
        `id`/`timestamp` (NK9.4/NK9.7).

        **No duplicate commit event:** antes de apendar se re-observa `E`; si el evento
        canónico YA está exactamente en `O`, no se añade de nuevo.
        """
        if self._evento_ya_en_o(u, evento):
            return
        self._transiciones().registrar_evento(self.campaña_id, evento)

    def _evento_ya_en_o(self, u: TurnoPendiente, evento: Evento) -> bool:
        """¿El commit event canónico YA está exactamente en `O`? (anti-duplicado)."""
        ruta_e = self.ruta_campaña / FICHERO_EVENTOS
        datos = ruta_e.read_bytes() if ruta_e.exists() else b""
        objetivo = resolver_target_para_preflight(
            u, self.raiz, commit_id=evento.id
        ).estado.eventos_byte_offset
        if objetivo is None or objetivo > len(datos):
            return False
        if objetivo > 0 and datos[objetivo - 1 : objetivo] != b"\n":
            return False
        fin = datos.find(b"\n", objetivo)
        if fin == -1:
            return False
        linea = datos[objetivo : fin + 1]
        return linea.rstrip(b"\n") == evento.model_dump_json().encode("utf-8")

    def _verificar_commit(self, u: TurnoPendiente, target: EstadoPartida, evento: Evento) -> None:
        """Paso 9: verificación EXACTA (NK9.2 paso 9).

        - `M` cargado == `TARGET` (round-trip, TODOS los campos canónicos);
        - `verificar_commit_event_confirmado(M, E)` (W3, NK1.3 r.1-bis);
        - `E[commit_event.id] === U.commit_event` byte a byte (mientras `U` existe);
        - `len(S)`/`len(N)` == los confirmados.
        """
        from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado

        ruta_m = self.ruta_campaña / FICHERO_ESTADO
        if not ruta_m.is_file():
            raise ErrorCommit("M no existe tras el despacho del COMMIT (NK9.2 paso 9)")
        m = EstadoPartida.model_validate_json(ruta_m.read_text(encoding="utf-8"))
        if m.model_dump() != target.model_dump():
            raise ErrorCommit(
                "M cargado != TARGET (round-trip, NK9.2 paso 9): el commit no dejó el "
                "punto confirmado esperado"
            )
        ruta_e = self.ruta_campaña / FICHERO_EVENTOS
        e_bytes = ruta_e.read_bytes() if ruta_e.exists() else b""
        ancla = verificar_commit_event_confirmado(m, e_bytes)
        if not ancla.ok:
            raise ErrorCommit(f"verificar_commit_event_confirmado ROTO: {ancla.motivo}")
        if not _evento_byte_a_byte_en_e(u, e_bytes, evento):
            raise ErrorCommit("E[commit_event.id] !== U.commit_event byte a byte (NK9.4 TARGET)")
        if not _longitudes_confirmadas_ok(u, target, self.raiz):
            raise ErrorCommit("len(S)/len(N) != confirmados (NK9.2 paso 9)")


# --------------------------------------------------------------------------- #
# Helpers de serialización y de efectos (puros)
# --------------------------------------------------------------------------- #


# --------------------------------------------------------------------------- #
# Helpers W5 del COMMIT (puros)
# --------------------------------------------------------------------------- #


class ErrorBootstrap(Exception):
    """Fallo de bootstrap `CONTROL_BOOTSTRAP CLASE-A` (NK11.3) — fail-closed.

    `INVALID_BOOTSTRAP` ⇒ `RECOVERY_REQUIRED`, cero despacho, cero escrituras, cero
    `unlink`. Siempre se materializa como esta excepción tipada; nunca se degrada a
    «campaña vacía» (NK11.3).
    """


@dataclass(frozen=True)
class ResultadoBootstrap:
    """Resultado del bootstrap/recovery de `CONTROL_BOOTSTRAP` (NK11.3)."""

    sesion_id: str
    modo: str  # "bootstrap" | "recuperado"


def _bootstrap_exigir_contrato(co: CoordinadorUnidad, u: TurnoPendiente) -> None:
    """O1-O8 de NK11.3 (conjunción total) — `INVALID_BOOTSTRAP` si falla cualquier cláusula.

    El testigo (O5) lo verifica `verificar_testigo` (NK8.5), única autoridad; aquí no se
    reimplementa el algoritmo del inventario.
    """
    from dm_agent.estado.clasificacion_storage import FICHERO_ESTADO, FICHERO_TRANSICION_PENDIENTE
    from dm_agent.estado.testigo import verificar_testigo

    if str(u.tipo_unidad) != "CONTROL_BOOTSTRAP":  # O1
        raise ErrorBootstrap(f"U.tipo_unidad={u.tipo_unidad!r} != CONTROL_BOOTSTRAP (O1)")
    if u.campaña_id != co.campaña_id:  # O2
        raise ErrorBootstrap(f"U.campaña_id {u.campaña_id!r} != {co.campaña_id!r} (O2)")
    if not u.turno_tx_id:  # O3
        raise ErrorBootstrap("U.turno_tx_id vacío (O3)")
    if u.prueba_manifest.existia is not False:  # O3: existia == false
        raise ErrorBootstrap("U.prueba_manifest.existia != false (O3)")
    if (co.ruta_campaña / FICHERO_ESTADO).exists():  # O4
        raise ErrorBootstrap("M existe: no es un bootstrap fresh; usar recovery general (O4)")
    if not verificar_testigo(co.raiz, u).ok:  # O5
        raise ErrorBootstrap("el storage ya no coincide con el testigo del BEGIN (O5)")
    if (co.ruta_campaña / FICHERO_TRANSICION_PENDIENTE).exists():  # O6
        raise ErrorBootstrap("transicion_pendiente.json presente tras R0-03 (O6)")
    if (  # O7
        u.commit_event is not None
        or u.commit_event_orden is not None
        or u.commit_target_sha256 is not None
    ):
        raise ErrorBootstrap("U porta las claves commit_event* (O7): no es bootstrap OPEN")
    if es_clase_b(u):  # O8
        raise ErrorBootstrap("U es TARGET/reintento-de-commit, no bootstrap OPEN (O8)")


def bootstrap_clase_a(co: CoordinadorUnidad, *, timestamp: str) -> ResultadoBootstrap:
    """Bootstrap `CONTROL_BOOTSTRAP CLASE-A` para una campaña fresca (NK11.3).

    Precondición: `M` ausente y `es_storage_nuevo_bootstrapeable(campaña) == True`
    (el llamador lo comprobó en `admitir_unidad`). Abre la unidad con
    `sesion_objetivo_id` planificado (persistido en `U` antes de todo efecto), inscribe
    la `CREATE_BACKED` de la sesión inicial, cierra ejecución y commitea.

    Raises:
        ErrorBootstrap: ya existe una `U` (usar `recuperar_bootstrap_clase_a`) o el
            contrato O1-O8 no se cumple.
    """
    if co.ruta_pending.exists():
        raise ErrorBootstrap(
            "ya existe una U abierta: el bootstrap recovery es `recuperar_bootstrap_clase_a` (NK11.3)"
        )
    sid = "sesion-" + uuid.uuid4().hex
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    _bootstrap_exigir_contrato(co, co.leer_unidad())
    co.producir_efecto(
        co.preparar_create(
            ruta=f"{SUBDIR_SESIONES}/{sid}.jsonl", id_esperado=sid, timestamp=timestamp
        )
    )
    co.cerrar_ejecucion(co.leer_unidad())
    co.commit_unidad(co.leer_unidad(), timestamp=timestamp)
    return ResultadoBootstrap(sesion_id=sid, modo="bootstrap")


def recuperar_bootstrap_clase_a(co: CoordinadorUnidad, *, timestamp: str) -> ResultadoBootstrap:
    """`RECUPERAR_BOOTSTRAP_CLASE_A` (NK11.3 O1-O8): converge un bootstrap interrumpido.

    Re-adjudica cada efecto por `RECOVER_EFFECT`; si el `CREATE_BACKED` de la sesión
    inicial queda `APPLIED`, cierra ejecución y commitea **una vez**. No abre un segundo
    bootstrap: la `CREATE_BACKED` se re-ejecuta con el id/ruta/bytes **persistidos**.

    Raises:
        ErrorBootstrap: `U` ausente/no bootstrap, `INVALID_BOOTSTRAP`, o un efecto
            `UNDECIDABLE`/no concluyente (fail-closed, cero escrituras propias).
    """
    if not co.ruta_pending.exists():
        raise ErrorBootstrap("no hay U abierta: no hay bootstrap que recuperar (NK11.3)")
    _bootstrap_exigir_contrato(co, co.leer_unidad())

    u = co.leer_unidad()
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        efecto = dueno.efecto
        if efecto is None:
            continue
        resultado = co.recover_effect(co.leer_unidad(), efecto.effect_seq)
        if resultado.estado is EstadoRecovery.RECOVERY_REQUIRED:
            raise ErrorBootstrap(
                f"efecto {efecto.effect_seq} no concluye en bootstrap: {resultado.motivo} (NK11.3)"
            )
        if resultado.estado is EstadoRecovery.CLEAN_ABORT:
            # CONTROL_BOOTSTRAP NO es clean-abortable (NK13): nunca debe ocurrir.
            raise ErrorBootstrap("aborto limpio propuesto sobre CONTROL_BOOTSTRAP (NK13)")

    u = co.leer_unidad()
    if str(u.fase_ejecucion) != FaseEjecucion.COMPLETA.value:
        co.cerrar_ejecucion(u)
    co.commit_unidad(co.leer_unidad(), timestamp=timestamp)
    return ResultadoBootstrap(sesion_id=str(u.sesion_objetivo_id), modo="recuperado")


def _efectos_en_orden(u: TurnoPendiente) -> list[EfectoPersistido]:
    """Todos los efectos de `U` en orden `effect_seq` (NK1.5-bis-2)."""
    efectos = [op.efecto for op in u.operaciones if op.efecto is not None]
    efectos += [sub.efecto for sub in u.suboperaciones]
    efectos.sort(key=lambda e: e.effect_seq)
    return efectos


def _nombre_efecto(u: TurnoPendiente, effect_seq: int) -> str | None:
    """Nombre del dueño (operación/suboperación) de un `effect_seq`, o `None`.

    Es un dato **estructural de `U`** (no una heurística de disco): la fase NK3-ter se
    deriva del trabajo lógico que el efecto representa, y su dueño es lo que lo nombra.
    """
    for op in u.operaciones:
        if op.efecto is not None and op.efecto.effect_seq == effect_seq:
            return op.nombre
    for sub in u.suboperaciones:
        if sub.efecto.effect_seq == effect_seq:
            return sub.nombre
    return None


def _fase_tras_aplicar(u: TurnoPendiente, effect_seq: int) -> FaseEjecucion | None:
    """Fase que provoca un efecto `APPLIED`, según NK3-ter (o `None` si no avanza).

    Sólo modela las transiciones que el kernel asigna al **productor de cada efecto
    obligatorio**; no infiere trabajo del disco. `NORMAL` con batches se resuelve aparte
    (`_fase_normal_tras_aplicar`) porque su avance depende de que el batch esté completo.
    """
    nombre = _nombre_efecto(u, effect_seq) or ""
    tipo = str(u.tipo_unidad)
    if tipo == "NORMAL":
        if nombre == "S.user":
            return FaseEjecucion.PRODUCIENDO
        if nombre == "S.assistant":
            return FaseEjecucion.COMPLETA
        return None
    if tipo == "TOOL":
        if nombre == "S.tool_call" or nombre.startswith("tool_call:"):
            return FaseEjecucion.PRODUCIENDO
        if nombre == "S.tool_result" or nombre.startswith("tool_result:"):
            return FaseEjecucion.COMPLETA
        return None
    if tipo in ("CONTROL_NUEVA", "CONTROL_BOOTSTRAP") and nombre == "sesion.crear":
        return FaseEjecucion.COMPLETA
    return None


def _fase_normal_tras_aplicar(u: TurnoPendiente) -> FaseEjecucion | None:
    """`NORMAL`: tras completar **todos** los batches durables vuelve a `PRODUCIENDO`.

    Es la corrección F-08/H17 llevada al observable durable: completado el batch, el
    próximo ítem normativo es la nueva inferencia del modelo (no `EN_ESPERA_DE_TOOL`, que
    exigiría un `ToolCall` pendiente).
    """
    if not u.tool_batches:
        return None
    if all(_batch_completo(u, b) for b in u.tool_batches):
        return FaseEjecucion.PRODUCIENDO
    return None


def _evento_byte_a_byte_en_e(u: TurnoPendiente, e_bytes: bytes, evento: Evento) -> bool:
    """¿El registro de `E` con `evento.id` es byte a byte igual a `U.commit_event`?

    Binding fuerte mientras `U` existe (NK9.4 TARGET). La representación canónica de `E`
    es `Evento.model_dump_json()`; se compara contra los bytes físicos de la línea.
    """
    esperado = evento.model_dump_json().encode("utf-8")
    inicio = 0
    while inicio < len(e_bytes):
        fin = e_bytes.find(b"\n", inicio)
        if fin == -1:
            fin = len(e_bytes)
        linea = e_bytes[inicio:fin]
        try:
            crudo = json.loads(linea.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            inicio = fin + 1
            continue
        if isinstance(crudo, dict) and crudo.get("id") == evento.id:
            return linea == esperado
        inicio = fin + 1
    return False


def _longitudes_confirmadas_ok(u: TurnoPendiente, target: EstadoPartida, raiz: Path) -> bool:
    """`len(S)`/`len(N)` == los confirmados por el `TARGET` (NK9.2 paso 9)."""
    if target.sesion_id is None:
        return False
    ruta_s = raiz / SUBDIR_SESIONES / f"{target.sesion_id}.jsonl"
    datos_s = ruta_s.read_bytes() if ruta_s.exists() else b""
    if len(datos_s) != target.sesion_bytes_confirmados:
        return False
    ruta_n = raiz / SUBDIR_CAMPAÑAS / u.campaña_id / "narrativa" / "entradas.jsonl"
    datos_n = ruta_n.read_bytes() if ruta_n.exists() else b""
    return len(datos_n) == target.narrativa_bytes_confirmados


def _serializar(u: TurnoPendiente) -> str:
    """Serializa `U` con la omisión selectiva de claves de preparación (W1b, K1.3).

    Antes de serializar, W4 **normaliza** el `estado` de cada efecto a su enum
    (`EstadoEfecto`). El snapshot de W3 (`construir_snapshot_aplicado`) es puro y
    asigna el literal; W4 es quien produce una **serialización válida** de la unidad
    (NK12.1). Sin esta normalización, pydantic emitiría un `UserWarning` de serialización
    (que el repo eleva a error).
    """
    import json

    _normalizar_estados(u)
    return json.dumps(serializar_turno_pendiente(u), ensure_ascii=False, indent=2)


def _normalizar_estados(u: TurnoPendiente) -> None:
    """Normaliza `efecto.estado` a `EstadoEfecto` en todas las operaciones/suboperaciones."""
    from dm_agent.esquemas.unidad import EstadoEfecto

    for dueno in list(u.operaciones) + list(u.suboperaciones):
        if dueno.efecto is not None and not isinstance(dueno.efecto.estado, EstadoEfecto):
            dueno.efecto.estado = EstadoEfecto(str(dueno.efecto.estado))


def _representacion_canonica(u: TurnoPendiente) -> dict[str, Any]:
    """Representación canónica W1b de `U` para comparar snapshots (NK7.3/NK13).

    Normaliza el enum `estado` antes de serializar (evita el `UserWarning` de pydantic y
    hace la comparación estable entre un `estado` guardado como `str` y como enum). El
    resultado es el dict round-trip lossless de `serializar_turno_pendiente`, de modo que
    la igualdad detecta **cualquier** campo load-bearing (efecto añadido, estado, frontera,
    `TestigoStorage`, preparación A/B).
    """
    copia = u.model_copy(deep=True)
    _normalizar_estados(copia)
    return serializar_turno_pendiente(copia)


def _sha256_cabecera(datos: bytes) -> str | None:
    """`sha256` de la primera línea física (cabecera), o `None` si no hay."""
    if not datos:
        return None
    fin = datos.find(b"\n")
    if fin == -1:
        return None
    return hashlib.sha256(datos[: fin + 1]).hexdigest()


def _modo_por_clase(clase: str, datos: Mapping[str, Any]) -> str:
    """`modo_replay` del sobre: residuo declarado o `REPLAYABLE` por defecto (NK1.7)."""
    if datos.get("residuo"):
        return "RESIDUO_NO_REPLAYABLE_R1_05_104"
    return "REPLAYABLE"


def _transition_kind(clase: str) -> str:
    """`transition_kind` por defecto (vocabulario abierto; señal de forma)."""
    return {"EVENT_BACKED": "dominio", "APPEND_BACKED": "sesion", "CREATE_BACKED": "create"}[clase]


def personaje_seleccionado_aplicado(u: TurnoPendiente) -> str | None:
    """ID de la última operación **APPLIED** `personaje.seleccionar` de `U` (R3 W7).

    La intención vive en el `ToolInvocationPlan` durable (`args_canonicos`), pero el plan
    por sí solo **no** basta (ACTIVE-CHARACTER-CONTRACT-R3 §3.1: la selección proviene de
    la operación **APPLIED**). Un plan es elegible solo si **sus** efectos de invocación
    —`S.tool_call` en `effect_seq_base`, los de dominio en `efectos_previstos` y
    `S.tool_result` en `tool_result_effect_seq`— están `APPLIED` en `U`. Entre los
    elegibles se elige el de mayor `effect_seq_base` (orden total de efectos). Un plan
    meramente durable/`INTENT` no eclipsa a uno APPLIED anterior. Sin elegibles ⇒ `None`.

    Un `personaje_id` ausente/vacío en un plan elegible es `U` incoherente ⇒
    `ErrorTargetIncoherente` (fail-closed). La pertenencia a la campaña la valida
    `derivar_ejes_vivos` contra `fichas`.
    """
    estados = {efecto.effect_seq: str(efecto.estado) for efecto in efectos_de(u)}
    elegibles: list[ToolInvocationPlan] = []
    for plan in u.tool_plans:
        if plan.tool not in ("personaje.seleccionar", "personaje_seleccionar"):
            continue
        seqs = {plan.effect_seq_base, plan.tool_result_effect_seq, *plan.efectos_previstos}
        if all(estados.get(seq) == Clasificacion.APPLIED.value for seq in seqs):
            elegibles.append(plan)
    if not elegibles:
        return None
    plan = max(elegibles, key=lambda p: p.effect_seq_base)
    valor = plan.args_canonicos.get("personaje_id")
    if not isinstance(valor, str) or not valor:
        raise ErrorTargetIncoherente(
            f"el plan de `personaje.seleccionar` {plan.invocation_id!r} no trae un "
            "`personaje_id` de texto (fail-closed, R3-A4)"
        )
    return valor


def _clasificar_entrada_n(entrada: Any) -> tuple[str, str | None, str | None]:
    """Nombre de la subop, destino estructurado y capítulo de un append a `N` (NK7.2/NK9.5).

    El **único** productor de entradas `transicion_escena` es `escena.transicionar`
    (R1-05 G-23); su `tags[1]` es el destino normalizado (R1-05-K1.10) y su `tags[4]` el
    capítulo destino (R2 W6/M1.2). Por eso una entrada de ese tipo se inscribe como subop
    `escena.transicionar` con `escena_destino_normalizada` y `capitulo_destino_normalizada`
    no nulos, y el resto de appends a `N` conservan el nombre genérico `n.registrar`.
    """
    if getattr(entrada, "tipo", None) != "transicion_escena":
        return "n.registrar", None, None
    tags = list(getattr(entrada, "tags", None) or [])
    destino = tags[1] if len(tags) >= 2 and isinstance(tags[1], str) and tags[1].strip() else None
    capitulo = tags[4] if len(tags) >= 5 and isinstance(tags[4], str) and tags[4].strip() else None
    return "escena.transicionar", destino, capitulo


def _target_fisico(prueba: Any, datos: Mapping[str, Any]) -> str | None:
    """`ArtifactRef.ruta_relativa` canónica del target, o `None` (NK1.5-ter)."""
    if getattr(prueba, "artefacto", None) is not None:
        return str(prueba.artefacto)
    if getattr(prueba, "ruta", None) is not None:
        return str(prueba.ruta)
    return datos.get("target_fisico")


def _evento_id(prueba: Any, datos: Mapping[str, Any]) -> str | None:
    """`evento_id` sellado del sobre (el PRIMERO de la `PruebaEvento`, NK1.5-bis)."""
    if datos.get("evento_id") is not None:
        return str(datos["evento_id"])
    eventos = getattr(prueba, "eventos", None)
    if eventos:
        return str(eventos[0].id)
    return None


def _after_state_final(after_state: Any, datos: Mapping[str, Any], identidad: str) -> Any | None:
    """Sella la identidad del `after_state` con la del dueño (SG-1/N18/ NK1.5-ter).

    Si el llamador aporta un `after_state` explícito, se re-sella su identidad. Si aporta
    datos de `session_prefix` (el azúcar de append), se construye el `AfterStateSessionPrefix`
    con la identidad REAL del dueño (nunca una vacía pre-construida).
    """
    if after_state is not None:
        return after_state.model_copy(update={"identidad": identidad})
    sp = datos.get("session_prefix")
    if sp is not None:
        fr = SessionFrontier(
            session_id=sp["session_id"],
            ruta_relativa=sp["ruta_relativa"],
            byte_offset=sp["byte_offset"],
            prefix_sha256=sp["prefix_sha256"],
            identidad=identidad,
            rol="sesion_objetivo",
        )
        return AfterStateSessionPrefix(
            writer_family="Sesion", identidad=identidad, frontera_esperada=fr
        )
    return None


def _prueba_de_clase(clase: str, *, prueba: Any, eventos: list[Any] | None) -> Any:
    """Construye/valida la prueba de la clase (NK4: el productor RECIBE, no fabrica)."""
    from dm_agent.esquemas.unidad import PruebaEvento

    if clase == "EVENT_BACKED":
        if prueba is not None:
            assert isinstance(prueba, PruebaEvento)
            return prueba
        if eventos is None:
            raise ErrorProductorUnidad("EVENT_BACKED exige `eventos` o `prueba` (NK4.2)")
        return PruebaEvento(eventos=list(eventos))
    if prueba is None:
        raise ErrorProductorUnidad(f"{clase} exige `prueba` explícita (NK4.2)")
    return prueba


def _prueba_append_replayable(
    *, artefacto: str, offset_inicial: int, bytes_canonicos: bytes
) -> Any:
    """`PruebaAppendReplayable` FORMA A con sus igualdades por construcción (NK1.6)."""
    from dm_agent.esquemas.unidad import PruebaAppendReplayable

    return PruebaAppendReplayable(
        artefacto=artefacto,
        offset_inicial=offset_inicial,
        bytes_len=len(bytes_canonicos),
        payload_sha256=hashlib.sha256(bytes_canonicos).hexdigest(),
        offset_final_esperado=offset_inicial + len(bytes_canonicos),
        bytes_canonicos_hex=bytes_canonicos.hex(),
    )


def _efecto_por_seq(u: TurnoPendiente, effect_seq: int) -> EfectoPersistido:
    """El `EfectoPersistido` con ese `effect_seq`, o error (contrato del llamador)."""
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        if dueno.efecto is not None and dueno.efecto.effect_seq == effect_seq:
            return dueno.efecto
    raise ErrorProductorUnidad(f"no existe efecto con effect_seq={effect_seq} (NK7.3)")


def _offset_final_de_append(efecto: EfectoPersistido) -> int:
    """`offset_final_esperado` de un efecto `APPEND_BACKED` replayable (W7)."""
    from dm_agent.esquemas.unidad import PruebaAppendReplayable

    prueba = efecto.prueba
    if not isinstance(prueba, PruebaAppendReplayable):
        raise ErrorProductorUnidad("se esperaba PruebaAppendReplayable para el offset (W7)")
    return prueba.offset_final_esperado


def _es_transicion_dominio(efecto: EfectoPersistido) -> bool:
    """¿El efecto es una transición de dominio (`DOMAIN_TRANSITION_STATE`)? (W6)."""
    return efecto.clase == "EVENT_BACKED" and isinstance(
        efecto.replay_envelope.after_state_esperado, AfterStateDomainTransition
    )


def _efecto_existe(u: TurnoPendiente, effect_seq: int) -> bool:
    """`True` si hay un dueño con ese `effect_seq` en `U` (W7)."""
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        if dueno.efecto is not None and dueno.efecto.effect_seq == effect_seq:
            return True
    return False


def _batch_completo(u: TurnoPendiente, batch: LLMToolBatch) -> bool:
    """¿Está el `batch` COMPLETO en `u` (F-08, NK4.7-bis)?

    Completitud DERIVADA del estado durable (nunca un booleano persistido): cada
    invocación del batch tiene su `ToolInvocationPlan`, y TODOS los efectos de ese plan
    —`S.tool_call` en `plan.effect_seq_base`, los efectos de dominio en
    `plan.efectos_previstos` y el `S.tool_result` en `plan.tool_result_effect_seq`—
    están inscritos en `U` y en estado `APPLIED`. Un batch con cualquier efecto ausente
    o no-`APPLIED` (`INTENT`/`UNDECIDABLE`) NO está completo.

    Un batch «sólo planificado» (efectos `INTENT`) no precede a la siguiente respuesta
    del LLM: el resultado pre-sellado aún no es durable (F-08).
    """
    planes = {p.invocation_id: p for p in u.tool_plans}
    estados = {e.effect_seq: str(e.estado) for e in _efectos_en_orden(u)}
    for inv in batch.invocaciones:
        plan = planes.get(inv.invocation_id)
        if plan is None:
            return False
        seqs = {plan.effect_seq_base, *plan.efectos_previstos, plan.tool_result_effect_seq}
        if any(estados.get(seq) != "APPLIED" for seq in seqs):
            return False
    return True


def _mismo_plan_semantico(
    existente: ToolInvocationPlan,
    inv: Invocacion,
    plan: PlanInvocacion,
    *,
    base: TurnoPendiente,
    raiz: Path,
) -> bool:
    """`True` si el plan ya publicado describe la MISMA invocación (retry idempotente).

    Se compara el CONTENIDO semántico (tool, args, resultado canónico, mutabilidad,
    `model_tool_call_id`) y el contenido de los efectos ya enclavados (bytes exactos de
    `S.tool_call` y de los dominios `N`), y no los `effect_seq` ya fijados por la primera
    publicación: reintentar la misma respuesta no debe duplicar ni renumerar planes, y un
    retry con contenido distinto debe fallar-closed (NK4.7-bis, retry idempotente).
    """
    env = existente.tool_result_canonico
    if not (
        existente.tool == inv.tool_name
        and existente.args_canonicos == inv.args_canonicos
        and existente.mutante == plan.mutante
        and bool(env.get("ok", True)) == plan.ok
        and dict(env.get("resultado", {})) == dict(plan.tool_result_canonico)
        and str(env.get("timestamp", "")) == plan.timestamp
        and len(existente.efectos_previstos) == plan.n_efectos_dominio
    ):
        return False
    # `model_tool_call_id` es información load-bearing conservada (NK4.7-ter).
    if (
        existente.append_tool_call.replay_envelope.argumentos_normalizados.get("model_tool_call_id")
        != inv.model_tool_call_id
    ):
        return False
    prueba_call = existente.append_tool_call.prueba
    assert isinstance(prueba_call, PruebaAppendReplayable)
    from dm_agent.persistencia.sesion import Sesion

    registro_call = {
        "tipo": "tool_call",
        "nombre_api": inv.tool_name,
        "argumentos": dict(inv.args_canonicos),
        "timestamp": plan.timestamp,
    }
    if (
        prueba_call.bytes_canonicos_hex
        != Sesion(raiz / prueba_call.artefacto).bytes_de_registro(registro_call).hex()
    ):
        return False
    # Efectos de dominio ya enclavados, en orden de inscripción: transiciones de
    # dominio (`GestorTransiciones`), eventos sin estado (`RegistroEventosEstado`) y
    # appends a `N`. Se compara el CONTENIDO load-bearing de cada uno (no la
    # cardinalidad ni el `effect_seq`).
    from dm_agent.esquemas.unidad import AfterStateDomainTransition
    from dm_agent.memoria.narrativa import GestorMemoriaNarrativa

    gestor_n = GestorMemoriaNarrativa(raiz)
    dominios = list(plan.dominios)
    eventos = list(plan.eventos)
    entradas = list(plan.entradas_n)
    # Los appends a `N` posteriores al primero son recetas diferidas (aún no
    # inscritas como subop): se comparan contra `existente.appends_diferidos`, no
    # contra el disco (`_efecto_por_seq` fallaría).
    if len(existente.appends_diferidos) != max(0, len(entradas) - 1):
        return False
    # Defensa de retry (además de `validar_U`): una receta durable con `effect_seq`
    # duplicado, fuera de `efectos_previstos` o no ordenada ⇒ el plan NO es el mismo.
    seqs_recetas = [r.effect_seq for r in existente.appends_diferidos]
    if len(set(seqs_recetas)) != len(seqs_recetas):
        return False
    if seqs_recetas != sorted(seqs_recetas):
        return False
    if any(seq not in existente.efectos_previstos for seq in seqs_recetas):
        return False
    artefacto_n_esperado = f"campañas/{base.campaña_id}/narrativa/entradas.jsonl"
    diferidos = {receta.effect_seq: receta for receta in existente.appends_diferidos}
    di = ei = ni = 0
    for seq in existente.efectos_previstos:
        if seq in diferidos:
            if ni >= len(entradas):
                return False
            receta = diferidos[seq]
            prueba_receta = receta.prueba
            assert isinstance(prueba_receta, PruebaAppendReplayable)
            # La receta `N` diferida se compara campo a campo (writer, target, payload,
            # bytes); un retry con cualquier campo mutado ⇒ fail-closed.
            bytes_entrada = gestor_n.bytes_de_entrada(entradas[ni]).hex()
            if (
                str(receta.replay_envelope.dueño_escritor.writer_family)
                != "GestorMemoriaNarrativa.registrar_entrada"
            ):
                return False
            if receta.replay_envelope.target_fisico != prueba_receta.artefacto:
                return False
            if prueba_receta.artefacto != artefacto_n_esperado:
                return False
            if prueba_receta.bytes_canonicos_hex != bytes_entrada:
                return False
            if receta.replay_envelope.payload_destino != bytes_entrada:
                return False
            ni += 1
            continue
        efecto = _efecto_por_seq(base, seq)
        familia = str(efecto.replay_envelope.dueño_escritor.writer_family)
        if familia == "GestorTransiciones":
            if di >= len(dominios):
                return False
            transicion = dominios[di]
            di += 1
            after = efecto.replay_envelope.after_state_esperado
            if not isinstance(after, AfterStateDomainTransition):
                return False
            esperado_canonico = transicion.after_state_canonico or transicion.modelo_canonico
            if after.ruta != transicion.ruta:
                return False
            if after.valor_esperado_canonico != esperado_canonico:
                return False
            if not isinstance(efecto.prueba, PruebaEvento):
                return False
            if list(efecto.prueba.eventos) != list(transicion.eventos):
                return False
        elif familia == "RegistroEventosEstado":
            if ei >= len(eventos):
                return False
            if not isinstance(efecto.prueba, PruebaEvento):
                return False
            if list(efecto.prueba.eventos) != [eventos[ei]]:
                return False
            ei += 1
        else:
            if ni >= len(entradas):
                return False
            prueba_n = efecto.prueba
            assert isinstance(prueba_n, PruebaAppendReplayable)
            if prueba_n.bytes_canonicos_hex != gestor_n.bytes_de_entrada(entradas[ni]).hex():
                return False
            ni += 1
    return di == len(dominios) and ei == len(eventos) and ni == len(entradas)


def _clasificar_efecto(
    efecto: EfectoPersistido, u: TurnoPendiente, co: CoordinadorUnidad
) -> Clasificacion:
    """Clasifica un efecto contra el disco AHORA (W3), sin heuristicas locales."""
    return clasificar_efecto(efecto, u, raiz=co.raiz, campaña_id=co.campaña_id)


def clasificar_efecto(
    efecto: EfectoPersistido,
    u: TurnoPendiente,
    *,
    raiz: Path,
    campaña_id: str,
) -> Clasificacion:
    """Clasifica un efecto contra el disco AHORA con los clasificadores puros de W3.

    **Unica** autoridad de clasificacion runtime de W4: la usan la recuperacion y el
    predicado de aborto limpio (NK13 clausula 3, "demostrablemente NOT_APPLIED"). Nunca
    aplica reglas locales tipo `size > offset_final => APPLIED`.
    """
    from dm_agent.esquemas.unidad import PruebaAppendReplayable, PruebaAppendResiduo104
    from dm_agent.estado.atribucion import atribuir_tail
    from dm_agent.estado.clasificadores import (
        AtribucionDeCola,
        clasificar_append,
        clasificar_create,
        clasificar_residuo104,
    )

    prueba = efecto.prueba
    if efecto.clase == "EVENT_BACKED":
        return _clasificar_evento(efecto, raiz, campaña_id, u)
    if efecto.clase == "APPEND_BACKED":
        if isinstance(prueba, PruebaAppendResiduo104):
            size = _longitud_artefacto(raiz, prueba.artefacto, ausencia_es_vacio=True)
            return clasificar_residuo104(efecto, size)
        assert isinstance(prueba, PruebaAppendReplayable)
        artefacto = prueba.artefacto
        datos = _leer_artefacto(raiz, artefacto)
        if datos is None:
            return Clasificacion.UNDECIDABLE
        atribucion = atribuir_tail(u, datos, prueba.offset_inicial, artifact_ref=artefacto)
        de_cola = AtribucionDeCola(
            atribucion.clasificacion_de(efecto.effect_seq), atribucion.motivo
        )
        return clasificar_append(efecto, len(datos), de_cola)
    if efecto.clase == "CREATE_BACKED":
        obs = _observar_create(raiz, efecto)
        return clasificar_create(efecto, obs, campaña_id=campaña_id)
    return Clasificacion.UNDECIDABLE


def _clasificar_evento(
    efecto: EfectoPersistido, raiz: Path, campaña_id: str, u: TurnoPendiente
) -> Clasificacion:
    """Clasifica un `EVENT_BACKED` con el mapa `id -> Evento` de `E` (NK5.1)."""
    from dm_agent.esquemas.evento import Evento
    from dm_agent.estado.clasificadores import clasificar_prueba_evento

    ruta_e = raiz / SUBDIR_CAMPAÑAS / campaña_id / FICHERO_EVENTOS
    observados: dict[str, Evento] = {}
    if ruta_e.is_file():
        for linea in ruta_e.read_text(encoding="utf-8").splitlines():
            if not linea.strip():
                continue
            try:
                ev = Evento.model_validate_json(linea)
            except ValueError:
                continue
            observados[ev.id] = ev
    from dm_agent.esquemas.unidad import PruebaEvento

    prueba = efecto.prueba
    assert isinstance(prueba, PruebaEvento)
    base = clasificar_prueba_evento(prueba, observados)
    after = efecto.replay_envelope.after_state_esperado
    if isinstance(after, AfterStateDomainTransition):
        sucesores = _after_states_sucesores(efecto, after, u, observados)
        return _cross_check_dominio(base, after, raiz, sucesores=sucesores)
    return base


def _after_states_sucesores(
    efecto: EfectoPersistido,
    after: AfterStateDomainTransition,
    u: TurnoPendiente,
    observados: dict[str, Any],
) -> tuple[str, ...]:
    """`after_state` de efectos POSTERIORES de `U` sobre la misma ruta y ya `APPLIED`.

    DM-18d: dos transiciones de dominio de la misma unidad pueden escribir el mismo
    target (`combate.iniciar` + `combate.tirar_iniciativa`, `inventario.añadir` +
    `inventario.equipar`). El disco refleja entonces el último escritor, no el
    `after_state` del primero. Solo cuenta un sucesor cuya prueba de evento ya es
    `APPLIED`: un sucesor sin evento no puede justificar bytes distintos (fail-closed).
    """
    from dm_agent.esquemas.unidad import PruebaEvento
    from dm_agent.estado.clasificadores import clasificar_prueba_evento

    valores: list[str] = []
    for otro in _efectos_en_orden(u):
        if otro.effect_seq <= efecto.effect_seq or otro.clase != "EVENT_BACKED":
            continue
        otro_after = otro.replay_envelope.after_state_esperado
        if not isinstance(otro_after, AfterStateDomainTransition) or otro_after.ruta != after.ruta:
            continue
        if not isinstance(otro.prueba, PruebaEvento):
            continue
        if clasificar_prueba_evento(otro.prueba, observados) is Clasificacion.APPLIED:
            valores.append(otro_after.valor_esperado_canonico)
    return tuple(valores)


def _cross_check_dominio(
    base: Clasificacion,
    after: AfterStateDomainTransition,
    raiz: Path,
    *,
    sucesores: tuple[str, ...] = (),
) -> Clasificacion:
    """Adjudica conjuntamente prueba de evento + `after_state` de dominio (HOTFIX W6).

    El kernel (NK1.7/NK1.7-bis) declara `after_state_esperado` como oráculo de
    **integridad** y la prueba de evento como oráculo de **existencia**; ambos describen
    el MISMO efecto y deben concordar (NK1.7). Regla exacta:

    - prueba no-`APPLIED` ⇒ se conserva (la atomicidad R0-03 garantiza que el estado no
      se tocó si el evento no está; NK1.5-bis + NK0.6);
    - prueba `APPLIED` ⇒ cross-check del estado: ruta ausente/ilegible ⇒ `UNDECIDABLE`;
      contenido != `valor_esperado_canonico` y != el `after_state` de todo sucesor `APPLIED`
      de `U` sobre la misma ruta (`sucesores`, DM-18d) ⇒ `INTEGRITY_ERROR`; si coincide,
      `APPLIED`.

    No escribe ni repara: la reparación R0-03 corre ANTES (paso 0.a) y es idempotente.
    """
    if base is not Clasificacion.APPLIED:
        return base
    ruta = raiz / after.ruta
    if not ruta.is_file():
        return Clasificacion.UNDECIDABLE
    try:
        datos = ruta.read_bytes()
    except OSError:
        return Clasificacion.UNDECIDABLE
    validos = (after.valor_esperado_canonico, *sucesores)
    if all(datos != valor.encode("utf-8") for valor in validos):
        return Clasificacion.INTEGRITY_ERROR
    return Clasificacion.APPLIED


def _longitud_artefacto(raiz: Path, artefacto: str, *, ausencia_es_vacio: bool) -> int | None:
    """Longitud fisica del artefacto, o `None` si la medida falla (fail-closed)."""
    from dm_agent.estado.io import ErrorLongitudFisica

    ruta = raiz / artefacto
    try:
        return longitud_fisica(ruta, ausencia_es_vacio=ausencia_es_vacio)
    except ErrorLongitudFisica:
        return None


def _leer_artefacto(raiz: Path, artefacto: str) -> bytes | None:
    """Bytes fisicos de un artefacto, o `None` si no es legible (fail-closed)."""
    ruta = raiz / artefacto
    if not ruta.exists():
        return b""
    try:
        return ruta.read_bytes()
    except OSError:
        return None


def _observar_create(raiz: Path, efecto: EfectoPersistido) -> Any:
    """Observa fisicamente el target de un `CREATE_BACKED` (NK5.1/NK11.4-ter)."""
    from dm_agent.esquemas.unidad import PruebaCreate
    from dm_agent.estado.clasificadores import ObservacionCreate

    prueba = efecto.prueba
    assert isinstance(prueba, PruebaCreate)
    ruta = raiz / prueba.ruta
    if not ruta.exists():
        return ObservacionCreate(existe=False)
    try:
        datos = ruta.read_bytes()
    except OSError:
        return ObservacionCreate(existe=True, medida_resoluble=False)
    return ObservacionCreate(
        existe=True,
        contenido_sha256=hashlib.sha256(datos).hexdigest(),
        bytes_observados_hex=datos.hex(),
        id_por_stem=ruta.stem,
        medida_resoluble=True,
    )
