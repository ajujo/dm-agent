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
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.unidad import (
    TIPOS_CON_TESTIGO,
    AfterStateSessionPrefix,
    DueñoEscritor,
    EfectoPersistido,
    FaseEjecucion,
    FronterasConfirmadasTestigo,
    FronterasIniciales,
    MedidaEnBegin,
    Operacion,
    PruebaManifest,
    ReplayEnvelope,
    RepresentacionManifest,
    SessionFrontier,
    Suboperacion,
    TestigoStorage,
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
from dm_agent.estado.fronteras import construir_snapshot_aplicado, frontier_objetivo_esperado
from dm_agent.estado.io import (
    actualizar_pending_atomico_durable,
    crear_pending_durable_exclusivo,
    eliminar_pending_durable,
    longitud_fisica,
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


#: Ejecutor de replay inyectable (NK6.1 paso 2a). W4 **orquesta**: invoca este callable
#: (que produce el efecto físico), **re-observa** el storage (W2b/W3) y solo publica
#: `APPLIED`+frontera si W3 lo demuestra. El retorno del ejecutor **nunca** es autoridad
#: semántica. W4 **no** contiene ningún productor físico de `S`/`N`/`E`/CREATE: W6 conecta
#: los producers reales implementando este contrato, sin cambiar la semántica del coordinador.
EjecutorReplay = Callable[[EfectoPersistido], None]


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
    ) -> str:
        """Productor A (NK4.3): una `Operacion` dueña de UN efecto.

        Deriva `op_id`, `operation_seq` y `effect_seq` internamente; construye el sobre
        con esa identidad y publica `U` en **una** escritura atómica. Devuelve `op_id`.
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
    ) -> EfectoPersistido:
        prueba_final = _prueba_de_clase(clase, prueba=prueba, eventos=eventos)
        datos = dict(datos_replay or {})
        after_state_final = _after_state_final(after_state, datos, identidad)
        sobre = ReplayEnvelope(
            modo_replay=_modo_por_clase(clase, datos),  # type: ignore[arg-type]
            dueño_escritor=DueñoEscritor(
                writer_family=_FAMILIA_POR_CLASE[clase],  # type: ignore[arg-type]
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
    ) -> None:
        self.raiz = Path(raiz_storage)
        self.campaña_id = campaña_id
        self._contexto: ContextoUnidad | None = None
        #: Ejecutor de replay inyectable. `None` ⇒ la recuperación de un efecto replayable
        #: **no** puede re-ejecutarlo: fail-closed (`RECOVERY_REQUIRED`), nunca no-op.
        #: W4 no contiene productores físicos; W6 inyecta los reales.
        self._ejecutor_replay = ejecutor_replay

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


# --------------------------------------------------------------------------- #
# Helpers de serialización y de efectos (puros)
# --------------------------------------------------------------------------- #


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
        return _clasificar_evento(efecto, raiz, campaña_id)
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


def _clasificar_evento(efecto: EfectoPersistido, raiz: Path, campaña_id: str) -> Clasificacion:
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
    return clasificar_prueba_evento(prueba, observados)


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
