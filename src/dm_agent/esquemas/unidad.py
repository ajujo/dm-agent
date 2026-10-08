"""Esquemas durables puros de la unidad R1-05 (W1a).

Este módulo introduce, en W1a, la **representación pura** de las piezas que el
kernel define en NK1.2/NK1.3/K1.3-bis/NK1.5-ter/NK1.7/NK1.7-bis, **sin** ningún
producer: nada aquí escribe en disco ni depende de `estado/io.py`.

La unidad `U`, los efectos persistidos, el sobre de replay completo y los
productores son **W1b+**; aquí sólo se prefiguran los tipos que
`U` reutilizará (`FronterasIniciales`, `ArtifactRef`, `DueñoEscritor`,
`ExpectedAfterState`).

Convenciones: `extra="forbid"` (espejo del resto de esquemas durables) y nombres
de campo **exactos** del kernel. Ninguna validación toca el filesystem: la
verificación física de prefijos pertenece a `validar_y_leer_prefijo_confirmado`
(NK1.3), que es de una wave con recovery.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia
from dm_agent.esquemas.evento import Evento

#: Roles de una frontera appendable (NK1.3). Vocabulario CERRADO.
RolFrontera = Literal["sesion_predecesora", "sesion_objetivo", "narrativa", "eventos"]

#: `kind` de un `ArtifactRef` (NK1.5-ter). Vocabulario CERRADO.
KindArtefacto = Literal[
    "eventos", "sesion", "narrativa", "fichero_por_id", "agregado", "directorio"
]

#: Identificadores de *writer family* del árbol real (NK1.7-bis). Vocabulario CERRADO.
FamiliaEscritor = Literal[
    "Sesion",
    "GestorMemoriaNarrativa.registrar_entrada",
    "GestorTransiciones",
    "turno.confirmar",
    "RegistroEventosEstado",
    "crear_sesion_estricta",
]

#: `discriminator` de `ExpectedAfterState` (NK1.7-bis). Vocabulario CERRADO.
DiscriminadorAfterState = Literal[
    "SESSION_PREFIX",
    "NARRATIVA_PREFIX",
    "DOMAIN_TRANSITION_STATE",
    "ESTADO_PARTIDA_V2",
    "EVENT_SET",
    "CREATED_ARTIFACT",
]


class SessionFrontier(BaseModel):
    """Frontera confirmada de un stream appendable (NK1.3 / R1-05-K1.3).

    `prefix_sha256` es, por definición, `sha256(bytes[0:byte_offset])` del stream
    nombrado. Una frontera **nunca** es un entero suelto: siempre nombra su stream.
    """

    model_config = ConfigDict(extra="forbid")

    session_id: CadenaNoVacia
    ruta_relativa: CadenaNoVacia
    byte_offset: int = Field(ge=0)
    prefix_sha256: CadenaNoVacia
    sha256_cabecera: str | None = None
    identidad: CadenaNoVacia
    rol: RolFrontera


#: Alias normativo: `ConfirmedPrefix` es la representación conceptual única de
#: frontera de un stream appendable (`E`/`N`/`S`), exactamente `SessionFrontier`
#: (NK1.3 R1-05-K1.3). Se expone el nombre para que las waves posteriores citen el
#: término del kernel sin duplicar el modelo.
ConfirmedPrefix = SessionFrontier


class PruebaManifest(BaseModel):
    """Prueba del predecesor que `U` persiste en el BEGIN (NK1.2).

    Representación **canónica** del `M` vigente (o marca explícita de que `M` no
    existía), suficiente para decidir `M == predecesor esperado` sin memoria de
    proceso. **No** duplica estado de dominio: copia punteros y fronteras.
    """

    model_config = ConfigDict(extra="forbid")

    #: `RepresentacionManifest` == el `M` completo (los mismos campos de NK1.1).
    existia: bool
    sha256: CadenaNoVacia
    representacion: RepresentacionManifest | None = None

    @model_validator(mode="after")
    def _validar_representacion(self) -> PruebaManifest:
        """`existia` ⇔ `representacion` presente (NK1.2).

        - `M` ausente (`existia: false`) ⇒ `representacion: null` (sólo
          `CONTROL_BOOTSTRAP`).
        - `M` presente (`existia: true`) ⇒ `representacion` **completa**;
          `existia: true` con `representacion: null` ⇒ `U` corrupta.
        """
        if self.existia and self.representacion is None:
            raise ValueError(
                "PruebaManifest con existia=true exige representacion completa; "
                "existia=true con representacion=null es U corrupta (NK1.2)"
            )
        if not self.existia and self.representacion is not None:
            raise ValueError(
                "PruebaManifest con existia=false exige representacion=null "
                "(M ausente sólo en CONTROL_BOOTSTRAP, NK1.2)"
            )
        return self


class RepresentacionManifest(BaseModel):
    """Copia canónica de los punteros/fronteras de `M` dentro de `PruebaManifest`.

    Contiene **los mismos** campos de `EstadoPartida` v2 (NK1.2); el predecesor
    copia el par completo (offset pre-commit + huella + `id` del evento de commit),
    **no** un ancla parcial.
    """

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    campaña_id: CadenaNoVacia
    turno: int = Field(ge=0)
    sesion_id: str | None
    escena_actual: str
    #: R2 W6: capítulo materializado del predecesor (`""` = UNKNOWN).
    capitulo_id: str = ""
    fase_actual: str
    personaje_activo_id: CadenaNoVacia | None
    sesion_bytes_confirmados: int | None = Field(ge=0)
    sesion_prefix_sha256: str | None
    narrativa_bytes_confirmados: int | None = Field(ge=0)
    narrativa_prefix_sha256: str | None
    evento_confirmado_id: str | None
    eventos_byte_offset: int | None = Field(ge=0)
    eventos_prefix_sha256: str | None
    version_schema: int


class FronterasIniciales(BaseModel):
    """Fotografía física de `E`/`S`/`N` en el BEGIN (R1-05-K1.3-bis).

    **Una sola forma serializada**: objeto con **exactamente tres** claves. Nunca
    una lista de `SessionFrontier` ni una mezcla lista/objeto. **No** es el dueño
    serializado de ninguna frontera (el dueño es el campo propio de `U`).
    """

    model_config = ConfigDict(extra="forbid")

    #: Último `id` **físico** de `E` en el BEGIN; `null` = log vacío.
    evento_tail: str | None = None
    #: `== U.sesion_predecesora_frontier` (MISMO objeto, rol "sesion_predecesora");
    #: `null` ⇔ `sesion_predecesora_id == null`.
    sesion_predecesora: SessionFrontier | None = None
    #: Frontera medida de `N` en el BEGIN; `null` = UNKNOWN (`N` no medible).
    narrativa_bytes: int | None = Field(ge=0, default=None)


class ArtifactRef(BaseModel):
    """Target físico resuelto por el LAYOUT REAL (NK1.5-ter).

    Toda ruta que aparezca en una prueba o en un sobre es un `ArtifactRef`, no una
    cadena suelta: nombrar el mismo efecto por dos layouts distintos es `INVALID`.
    """

    model_config = ConfigDict(extra="forbid")

    kind: KindArtefacto
    id_logico: CadenaNoVacia
    ruta_relativa: CadenaNoVacia
    #: Binding de campaña cuando el layout lo sitúa dentro de la campaña; `None`
    #: para artefactos GLOBALES por layout (sesiones: `sesiones/<sid>.jsonl`).
    campaña_id: str | None = None
    #: `op_id` o `subop_id` del dueño (`== sobre.identidad`).
    identidad_efecto: CadenaNoVacia

    @model_validator(mode="after")
    def _validar_kind_ruta(self) -> ArtifactRef:
        """Forma y ruta son una sola cosa (NK1.5-ter regla 4).

        Reglas estructurales comprobables sin disco:

        - una sesión **nunca** se describe bajo `campañas/<c>/…` (su ruta real es
          global, `sesiones/<sid>.jsonl`) y su `campaña_id` es `None`;
        - los artefactos intra-campaña (`eventos`, `narrativa`, `fichero_por_id`,
          `agregado`) exigen `campaña_id` presente (su ruta es relativa a
          `campañas/<c>/`).
        """
        if self.kind == "sesion":
            if self.ruta_relativa.startswith("campañas/"):
                raise ValueError(
                    f"ArtifactRef kind='sesion' con ruta bajo campañas ({self.ruta_relativa!r}): "
                    "la ruta real de una sesión es global, 'sesiones/<sid>.jsonl' (NK1.5-ter)"
                )
            if self.campaña_id is not None:
                raise ValueError(
                    "ArtifactRef kind='sesion' exige campaña_id=None (artefacto global "
                    "por layout, NK1.5-ter)"
                )
        elif self.kind in ("eventos", "narrativa", "fichero_por_id", "agregado"):
            if self.campaña_id is None:
                raise ValueError(
                    f"ArtifactRef kind={self.kind!r} exige campaña_id (artefacto "
                    "intra-campaña, NK1.5-ter)"
                )
            if not self.ruta_relativa.startswith("campañas/"):
                raise ValueError(
                    f"ArtifactRef kind={self.kind!r} exige ruta relativa a 'campañas/' y "
                    f"viene {self.ruta_relativa!r} (NK1.5-ter)"
                )
        return self


class DueñoEscritor(BaseModel):
    """Identidad de *writer family* TIPADA (NK1.7, G-10).

    No es un `str` libre: un dueño que no resuelva a exactamente una familia
    conocida es `INVALID`.
    """

    model_config = ConfigDict(extra="forbid")

    writer_family: FamiliaEscritor
    schema_version: int = Field(ge=0)


class _AfterStateBase(BaseModel):
    """Base de las variantes de `ExpectedAfterState` (NK1.7/1.7-bis).

    Cada variante lleva su `discriminator` (cerrado), su `writer_family`
    (`DueñoEscritor`) coherente y sus bindings; la unión está discriminada por
    `discriminator`.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=0, default=1)
    writer_family: FamiliaEscritor
    #: Binding de identidad del dueño (`op_id`/`subop_id`).
    identidad: CadenaNoVacia


class AfterStateSessionPrefix(_AfterStateBase):
    """`SESSION_PREFIX`: prefijo confirmado esperado de `S` (NK1.7-bis)."""

    discriminator: Literal["SESSION_PREFIX"] = "SESSION_PREFIX"
    writer_family: Literal["Sesion"] = "Sesion"
    frontera_esperada: SessionFrontier

    @model_validator(mode="after")
    def _validar_familia(self) -> AfterStateSessionPrefix:
        if self.writer_family != "Sesion":
            raise ValueError("SESSION_PREFIX exige writer_family='Sesion' (NK1.7-bis regla 3)")
        return self


class AfterStateNarrativaPrefix(_AfterStateBase):
    """`NARRATIVA_PREFIX`: prefijo confirmado esperado de `N` (NK1.7-bis)."""

    discriminator: Literal["NARRATIVA_PREFIX"] = "NARRATIVA_PREFIX"
    writer_family: Literal["GestorMemoriaNarrativa.registrar_entrada"] = (
        "GestorMemoriaNarrativa.registrar_entrada"
    )
    frontera_esperada: SessionFrontier

    @model_validator(mode="after")
    def _validar_familia(self) -> AfterStateNarrativaPrefix:
        if self.writer_family != "GestorMemoriaNarrativa.registrar_entrada":
            raise ValueError(
                "NARRATIVA_PREFIX exige writer_family='GestorMemoriaNarrativa.registrar_entrada' "
                "(NK1.7-bis regla 3)"
            )
        return self


class AfterStateDomainTransition(_AfterStateBase):
    """`DOMAIN_TRANSITION_STATE`: modelo de dominio canónico completo (NK1.7-bis)."""

    discriminator: Literal["DOMAIN_TRANSITION_STATE"] = "DOMAIN_TRANSITION_STATE"
    writer_family: Literal["GestorTransiciones"] = "GestorTransiciones"
    #: Contenido canónico esperado (mismo serializador del conmutador).
    valor_esperado_canonico: str
    ruta: CadenaNoVacia

    @model_validator(mode="after")
    def _validar_familia(self) -> AfterStateDomainTransition:
        if self.writer_family != "GestorTransiciones":
            raise ValueError(
                "DOMAIN_TRANSITION_STATE exige writer_family='GestorTransiciones' "
                "(NK1.7-bis regla 3)"
            )
        return self


class AfterStateEstadoPartidaV2(_AfterStateBase):
    """`ESTADO_PARTIDA_V2`: el `EstadoPartida` v2 canónico completo (NK1.7-bis)."""

    discriminator: Literal["ESTADO_PARTIDA_V2"] = "ESTADO_PARTIDA_V2"
    writer_family: Literal["turno.confirmar"] = "turno.confirmar"
    valor_esperado_canonico: str

    @model_validator(mode="after")
    def _validar_familia(self) -> AfterStateEstadoPartidaV2:
        if self.writer_family != "turno.confirmar":
            raise ValueError(
                "ESTADO_PARTIDA_V2 exige writer_family='turno.confirmar' (NK1.7-bis regla 3)"
            )
        return self


class AfterStateEventSet(_AfterStateBase):
    """`EVENT_SET`: envolventes COMPLETAS de `Evento` esperadas (NK1.7-bis)."""

    discriminator: Literal["EVENT_SET"] = "EVENT_SET"
    writer_family: Literal["RegistroEventosEstado"] = "RegistroEventosEstado"
    #: Envolventes canónicas esperadas (JSON) de los eventos del efecto.
    eventos_esperados: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validar_familia(self) -> AfterStateEventSet:
        if self.writer_family != "RegistroEventosEstado":
            raise ValueError(
                "EVENT_SET exige writer_family='RegistroEventosEstado' (NK1.7-bis regla 3)"
            )
        return self


class AfterStateCreatedArtifact(_AfterStateBase):
    """`CREATED_ARTIFACT`: creación de un artefacto (NK1.7-bis)."""

    discriminator: Literal["CREATED_ARTIFACT"] = "CREATED_ARTIFACT"
    writer_family: Literal["crear_sesion_estricta"] = "crear_sesion_estricta"
    ruta: CadenaNoVacia
    id_esperado: CadenaNoVacia
    contenido_sha256: CadenaNoVacia
    cabecera_bytes_hex: str

    @model_validator(mode="after")
    def _validar_familia(self) -> AfterStateCreatedArtifact:
        if self.writer_family != "crear_sesion_estricta":
            raise ValueError(
                "CREATED_ARTIFACT exige writer_family='crear_sesion_estricta' (NK1.7-bis regla 3)"
            )
        return self


#: `ExpectedAfterState`: unión DISCRIMINADA por `discriminator` (NK1.7/1.7-bis).
#: Una combinación que no case con ninguna variante es `INVALID`, nunca una
#: interpretación ad hoc. Vocabulario CERRADO: una variante por familia REAL.
ExpectedAfterState = Annotated[
    AfterStateSessionPrefix
    | AfterStateNarrativaPrefix
    | AfterStateDomainTransition
    | AfterStateEstadoPartidaV2
    | AfterStateEventSet
    | AfterStateCreatedArtifact,
    Field(discriminator="discriminator"),
]


# =========================================================================== #
# W1b — protocolo de unidad pendiente (`U`): representación pura
#
# Todo lo anterior (W1a) son tipos de frontera/prueba/binding. Aquí se añaden la
# unidad `TurnoPendiente`, los efectos persistidos, las pruebas por clase, las
# operaciones, el tool batch y el testigo de storage. **Sin producers**: ninguna
# ruta escribe `U`; las primitivas durables viven en W2a y el coordinador en W4.
# =========================================================================== #

#: Allowlist NORMATIVA de writers que pueden declarar residuo R1-05-104
#: (NK1.11-bis). El kernel la fija **vacía**: ningún APPEND real del árbol deja
#: de poder sellar sus bytes con una ruta R1-05 disponible.
RESIDUE104_ALLOWED_WRITERS: frozenset[str] = frozenset()

#: Modo de replay de un sobre (NK1.7). Discriminante cerrado.
ModoReplay = Literal["REPLAYABLE", "RESIDUO_NO_REPLAYABLE_R1_05_104"]

#: Clase de un efecto (NK1.5). Discriminante cerrado.
ClaseEfecto = Literal["EVENT_BACKED", "APPEND_BACKED", "CREATE_BACKED"]

#: Tipo de unidad (NK1.4). Discriminante cerrado.
TipoUnidad = Literal["NORMAL", "TOOL", "CONTROL_NUEVA", "CONTROL_CIERRE", "CONTROL_BOOTSTRAP"]

#: `effect_kind` del sobre (NK1.7). Vocabulario cerrado.
EffectKind = Literal["operacion", "transicion_de_dominio", "transicion_de_escena"]

#: Tipo de commit por clase de unidad (NK1.10). Tabla autoritativa única.
TIPO_COMMIT_POR_CLASE: dict[str, str] = {
    "NORMAL": "turno_confirmado",
    "TOOL": "turno_confirmado",
    "CONTROL_NUEVA": "sesion_activada",
    "CONTROL_CIERRE": "turno_confirmado",
    "CONTROL_BOOTSTRAP": "estado_inicializado",
}

#: Las TRES claves de preparación que `CLASE-A` **omite** y `CLASE-B` **presenta**
#: (R1-05-K1.3 regla 1). La omisión es selectiva y explícita: **nunca** se usa
#: `exclude_none` recursivo (regla 5), que destruiría los nullable legítimos.
CLAVES_PREPARACION: tuple[str, ...] = (
    "commit_event",
    "commit_event_orden",
    "commit_target_sha256",
)


class FaseEjecucion(StrEnum):
    """Fases legales del progreso durable de `U` (NK3-ter). Enum CERRADO y global.

    Sólo `COMPLETA` es terminal. Qué fases son legales depende del `tipo_unidad`
    (tabla NK3-ter); la transición runtime pertenece al coordinador (W4).
    """

    PREPARANDO = "PREPARANDO"
    TOOL_PLAN = "TOOL_PLAN"
    PRODUCIENDO = "PRODUCIENDO"
    EN_ESPERA_DE_TOOL = "EN_ESPERA_DE_TOOL"
    PRODUCIENDO_CIERRE = "PRODUCIENDO_CIERRE"
    CREANDO_OBJETIVO = "CREANDO_OBJETIVO"
    COMPLETA = "COMPLETA"


#: Fases legales por tipo de unidad (NK3-ter): fase inicial y transiciones. El
#: schema comprueba **pertenencia** (una fase que el tipo no declara es `INVALID`);
#: la secuencia de transición la impone el coordinador.
FASES_POR_TIPO: dict[str, frozenset[FaseEjecucion]] = {
    "NORMAL": frozenset(
        {
            FaseEjecucion.PREPARANDO,
            FaseEjecucion.PRODUCIENDO,
            FaseEjecucion.EN_ESPERA_DE_TOOL,
            FaseEjecucion.TOOL_PLAN,
            FaseEjecucion.COMPLETA,
        }
    ),
    "TOOL": frozenset(
        {
            FaseEjecucion.PREPARANDO,
            FaseEjecucion.TOOL_PLAN,
            FaseEjecucion.PRODUCIENDO,
            FaseEjecucion.COMPLETA,
        }
    ),
    "CONTROL_NUEVA": frozenset({FaseEjecucion.CREANDO_OBJETIVO, FaseEjecucion.COMPLETA}),
    "CONTROL_CIERRE": frozenset({FaseEjecucion.PRODUCIENDO_CIERRE, FaseEjecucion.COMPLETA}),
    "CONTROL_BOOTSTRAP": frozenset({FaseEjecucion.CREANDO_OBJETIVO, FaseEjecucion.COMPLETA}),
}

#: Set CERRADO de tipos elegibles para aborto limpio (NK13). Requieren testigo de
#: storage (NK8.5). `CONTROL_BOOTSTRAP` **no** es clean-abortable (aunque sí lleva
#: testigo: lo usa el predicado de storage nuevo).
TIPOS_CON_TESTIGO: frozenset[str] = frozenset({"TOOL", "CONTROL_CIERRE", "CONTROL_BOOTSTRAP"})


class EstadoEfecto(StrEnum):
    """Enum PRODUCTIVO y CERRADO del estado de un efecto (NK1.5).

    `APPEND_BACKED` es una **clase**, no un estado: el literal legado `"APPEND"`
    no existe aquí y su presencia en un payload ⇒ `INVALID`.
    """

    INTENT = "INTENT"
    APPLIED = "APPLIED"
    NOT_APPLIED = "NOT_APPLIED"
    UNDECIDABLE = "UNDECIDABLE"


class PruebaEvento(BaseModel):
    """Prueba de un efecto `EVENT_BACKED` (NK1.5-bis).

    La **lista** de eventos es necesaria (una transición puede narrar dos hechos):
    envuelve **exactamente** los eventos esperados, no vacía, con `id`s únicos.
    `replay_envelope.evento_id` sella el **primero**.
    """

    model_config = ConfigDict(extra="forbid")

    eventos: list[Evento] = Field(min_length=1)

    @model_validator(mode="after")
    def _validar_ids(self) -> PruebaEvento:
        """Lista no vacía y con `id`s únicos (NK1.5-bis regla 1)."""
        ids = [ev.id for ev in self.eventos]
        if len(set(ids)) != len(ids):
            raise ValueError(f"PruebaEvento con ids repetidos: {ids} (NK1.5-bis)")
        return self


class PruebaAppendReplayable(BaseModel):
    """`PruebaAppend` FORMA A: prueba replayable con bytes exactos (NK1.6)."""

    model_config = ConfigDict(extra="forbid")

    artefacto: CadenaNoVacia
    offset_inicial: int = Field(ge=0)
    bytes_len: int = Field(ge=0)
    payload_sha256: CadenaNoVacia
    offset_final_esperado: int = Field(ge=0)
    bytes_canonicos_hex: CadenaNoVacia

    @model_validator(mode="after")
    def _validar_igualdades(self) -> PruebaAppendReplayable:
        """Igualdades por construcción (NK1.6): `offset_final == inicial + bytes_len`.

        `bytes_len == len(bytes_canonicos)` y `payload_sha256 == sha256(...)` se
        derivan del hex y el kernel las comprueba en la validación estricta de
        `U` (W3); aquí se
        comprueba la aritmética estructural comprobable en memoria.
        """
        if self.offset_final_esperado != self.offset_inicial + self.bytes_len:
            raise ValueError(
                "PruebaAppendReplayable: offset_final_esperado != offset_inicial + bytes_len "
                "(NK1.6)"
            )
        return self


class PruebaAppendResiduo104(BaseModel):
    """`PruebaAppend` FORMA B: residuo deliberado R1-05-104, sin bytes (NK1.6).

    Sólo evidencia lo que puede conocerse antes del efecto; **no** pretende tener
    los bytes. Legal **únicamente** bajo `modo_replay == RESIDUO_NO_REPLAYABLE_R1_05_104`
    y `clase == APPEND_BACKED` (NK1.11).
    """

    model_config = ConfigDict(extra="forbid")

    artefacto: CadenaNoVacia
    offset_inicial: int = Field(ge=0)


#: `PruebaAppend`: unión por **forma** de las dos variantes de NK1.6. El
#: discriminante real es `replay_envelope.modo_replay` (NK1.6 regla 1); la
#: coherencia forma⇔modo la impone `EfectoPersistido`.
PruebaAppend = PruebaAppendReplayable | PruebaAppendResiduo104


class PruebaCreate(BaseModel):
    """Prueba de un efecto `CREATE_BACKED` (NK1.5). Forma real del header."""

    model_config = ConfigDict(extra="forbid")

    ruta: CadenaNoVacia
    id_esperado: CadenaNoVacia
    contenido_sha256: CadenaNoVacia
    cabecera_bytes_hex: str


#: `PruebaEfecto`: unión DISCRIMINADA por el `clase` del efecto (NK1.5). Una
#: prueba SIEMPRE presente; `clase` ⇔ tipo de prueba (NK1.5 regla 1).
PruebaEfecto = PruebaEvento | PruebaAppend | PruebaCreate


class ReplayEnvelope(BaseModel):
    """Sobre autocontenido y serializado de un efecto (NK1.7).

    Discriminado por `modo_replay`. Su `dueño_escritor` es una identidad TIPADA
    (`DueñoEscritor`, W1a) y su `after_state_esperado` una unión tipada
    (`ExpectedAfterState`, W1a): **no** un `dict` genérico ni un `str` libre.
    """

    model_config = ConfigDict(extra="forbid")

    modo_replay: ModoReplay
    dueño_escritor: DueñoEscritor
    effect_kind: EffectKind
    transition_kind: CadenaNoVacia
    clase: ClaseEfecto
    campaña_id: CadenaNoVacia
    turno_tx_id: CadenaNoVacia
    #: `op_id` o `subop_id` del dueño del efecto.
    identidad: CadenaNoVacia
    target_logico: CadenaNoVacia
    #: `ArtifactRef.ruta_relativa` canónica, o `null` (`EVENT_BACKED` puede no tener).
    target_fisico: str | None = None
    argumentos_normalizados: dict[str, Any] = Field(default_factory=dict)
    evento_id: str | None = None
    payload_destino: str | None = None
    after_state_esperado: ExpectedAfterState | None = None

    @model_validator(mode="after")
    def _validar_clase_modo(self) -> ReplayEnvelope:
        """Coherencia clase ⇔ modo_replay y campos obligatorios por clase (NK1.7/NK1.6).

        - `EVENT_BACKED`/`CREATE_BACKED` con `modo_replay == RESIDUO…` ⇒ `INVALID`
          (NK1.6 regla 4);
        - un residuo exige `evento_id == payload_destino == after_state_esperado == null`
          (NK1.7).
        """
        if self.clase in ("EVENT_BACKED", "CREATE_BACKED") and (
            self.modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104"
        ):
            raise ValueError(
                f"clase {self.clase} no admite modo RESIDUO (sólo APPEND_BACKED, NK1.6 regla 4)"
            )
        if self.modo_replay == "RESIDUO_NO_REPLAYABLE_R1_05_104" and (
            self.evento_id is not None
            or self.payload_destino is not None
            or self.after_state_esperado is not None
        ):
            raise ValueError(
                "un residuo exige evento_id == payload_destino == after_state_esperado == null "
                "(NK1.7)"
            )
        return self


class EfectoPersistido(BaseModel):
    """Única representación serializada de un efecto durable (NK1.5).

    `clase` es el discriminante; `prueba` casa **exactamente** con él;
    `replay_envelope` está **siempre** presente (nunca `null`).
    """

    model_config = ConfigDict(extra="forbid")

    clase: ClaseEfecto
    estado: EstadoEfecto
    #: Orden TOTAL de efectos de la unidad (NK1.5-bis-2): único, contiguo desde 0,
    #: derivado de `effects_enrolled` en el instante anterior a la publicación.
    effect_seq: int = Field(ge=0)
    prueba: PruebaEfecto
    replay_envelope: ReplayEnvelope
    #: Rutas RELATIVAS tocadas (diagnóstico / verificación cruzada).
    artefactos: list[str] = Field(default_factory=list)
    #: Sólo `escena.transicionar`.
    escena_origen: str | None = None
    #: Sólo `escena.transicionar` (autoridad del destino, NK9.5).
    escena_destino_normalizada: str | None = None
    #: Sólo `escena.transicionar` (R2 W6/M1.2): capítulo de la escena ORIGEN.
    capitulo_origen: str | None = None
    #: Sólo `escena.transicionar` (R2 W6/M1.2): capítulo de la escena DESTINO, del
    #: MISMO efecto APPLIED que `escena_destino_normalizada`. `None` = no aplicable.
    capitulo_destino_normalizada: str | None = None

    @model_validator(mode="after")
    def _validar_clase_prueba(self) -> EfectoPersistido:
        """`clase` ⇔ tipo de `prueba` (NK1.5 regla 1) y forma⇔modo del append (NK1.6).

        - `EVENT_BACKED` ⇒ `PruebaEvento`;
        - `APPEND_BACKED` ⇒ `PruebaAppend` (FORMA A ⇔ `REPLAYABLE`, FORMA B ⇔ residuo);
        - `CREATE_BACKED` ⇒ `PruebaCreate`.
        """
        prueba = self.prueba
        if self.clase == "EVENT_BACKED":
            if not isinstance(prueba, PruebaEvento):
                raise ValueError("EVENT_BACKED exige PruebaEvento (NK1.5 regla 1)")
        elif self.clase == "CREATE_BACKED":
            if not isinstance(prueba, PruebaCreate):
                raise ValueError("CREATE_BACKED exige PruebaCreate (NK1.5 regla 1)")
        else:  # APPEND_BACKED
            if isinstance(prueba, PruebaEvento | PruebaCreate):
                raise ValueError("APPEND_BACKED exige PruebaAppend (NK1.5 regla 1)")
            if isinstance(prueba, PruebaAppendReplayable) and (
                self.replay_envelope.modo_replay != "REPLAYABLE"
            ):
                raise ValueError(
                    "PruebaAppend FORMA A exige modo_replay == REPLAYABLE (NK1.6 regla 2)"
                )
            if isinstance(prueba, PruebaAppendResiduo104) and (
                self.replay_envelope.modo_replay != "RESIDUO_NO_REPLAYABLE_R1_05_104"
            ):
                raise ValueError(
                    "PruebaAppend FORMA B exige modo_replay == RESIDUO… (NK1.6 regla 3)"
                )
        return self


class Operacion(BaseModel):
    """Contenedora pura o dueña de UN efecto (NK1.8).

    `efecto is None` ⇒ contenedora pura (sin prueba/clase/estado propios); presente
    ⇒ dueña de **exactamente un** efecto, modelado **dentro** de `efecto`.
    """

    model_config = ConfigDict(extra="forbid")

    op_id: CadenaNoVacia
    operation_seq: int = Field(ge=0)
    nombre: CadenaNoVacia
    efecto: EfectoPersistido | None = None


class Suboperacion(BaseModel):
    """Representa UN efecto concreto de una operación (NK1.9)."""

    model_config = ConfigDict(extra="forbid")

    subop_id: CadenaNoVacia
    subop_seq: int = Field(ge=0)
    #: `op_id` que la contiene (relación sólo de pertenencia y orden).
    op_padre: CadenaNoVacia
    nombre: CadenaNoVacia
    #: Efecto completo desde su inscripción (nunca contenedora pura).
    efecto: EfectoPersistido


class Invocacion(BaseModel):
    """Una tool call de una respuesta del LLM, ordenada por ordinal (NK4.7-bis)."""

    model_config = ConfigDict(extra="forbid")

    ordinal: int = Field(ge=0)
    invocation_id: CadenaNoVacia
    model_tool_call_id: str | None = None
    tool_name: CadenaNoVacia
    args_canonicos: dict[str, Any] = Field(default_factory=dict)


class LLMToolBatch(BaseModel):
    """Receta durable de UNA respuesta del LLM con `tool_calls` (NK4.7-bis).

    Vive **dentro** de `U` (`U.tool_batches`, lista append-only); cada batch es la
    receta de **una** respuesta del LLM con `tool_calls` y **no** es exclusivo de
    `tipo_unidad` `TOOL`. Un `NORMAL` puede contener 0..N respuestas con `tool_calls`
    (turno conversacional multi-round, F-08); el orden es la posición en la lista. La
    lista es durable e inmutable: prohibido reconstruirla regenerando el LLM (regla 1).
    """

    model_config = ConfigDict(extra="forbid")

    batch_id: CadenaNoVacia
    response_identity: CadenaNoVacia
    invocaciones: list[Invocacion] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validar_ordinales(self) -> LLMToolBatch:
        """Ordinales contiguos desde `0` y sin invocaciones duplicadas (NK4.7-bis).

        Los `ordinal` son la posición en la respuesta (base 0, contiguos). Un
        `invocation_id` repetido ⇒ `INVALID`.
        """
        ordinales = [inv.ordinal for inv in self.invocaciones]
        if ordinales != list(range(len(ordinales))):
            raise ValueError(
                f"LLMToolBatch con ordinales no contiguos desde 0: {ordinales} (NK4.7-bis)"
            )
        ids = [inv.invocation_id for inv in self.invocaciones]
        if len(set(ids)) != len(ids):
            raise ValueError(f"LLMToolBatch con invocation_id repetidos: {ids} (NK4.7-bis)")
        return self


class ToolInvocationPlan(BaseModel):
    """Plan de UNA invocación, publicado antes de su primer efecto físico (NK4.7-bis).

    `U.tool_plans` es append-only. `mutante` se deriva de los efectos REALES
    (NK4.7-quater), no de `modifica[]`.
    """

    model_config = ConfigDict(extra="forbid")

    invocation_id: CadenaNoVacia
    ordinal: int = Field(ge=0)
    tool: CadenaNoVacia
    args_canonicos: dict[str, Any] = Field(default_factory=dict)
    mutante: bool
    #: `effect_seq` de cada efecto de dominio previsto y de los appends pre-sellados.
    efectos_previstos: list[int] = Field(default_factory=list)
    effect_seq_base: int = Field(ge=0)
    #: Envolvente canónica del `S.tool_result` a persistir (JSON canónico).
    tool_result_canonico: dict[str, Any] = Field(default_factory=dict)
    tool_result_effect_seq: int = Field(ge=0)
    append_tool_call: EfectoPersistido
    append_tool_result: EfectoPersistido
    #: Recetas diferidas (contrato durable v2, NK4.7-bis regla 9) de los APPEND a `N`
    #: posteriores al PRIMERO de la invocación (NO FUTURE PREFIX). El primer `N` se
    #: inscribe como `INTENT` en la publicación; los posteriores quedan como receta
    #: (`after_state=None`) y se inscriben en orden de `effect_seq`, cada uno tras quedar
    #: `APPLIED` el anterior, igual que `append_tool_result`. Cada receta pertenece a un
    #: `effect_seq` ya anticipado en `efectos_previstos`; `validar_U` la valida. Aditivo
    #: dentro de la v2 no liberada: `effect_seq`/identidad/F-08 no cambian.
    appends_diferidos: list[EfectoPersistido] = Field(default_factory=list)


class EntradaInventario(BaseModel):
    """Entrada del inventario productivo capturado en el BEGIN (NK8.5)."""

    model_config = ConfigDict(extra="forbid")

    ruta_rel: CadenaNoVacia
    kind: KindArtefacto
    id_logico: CadenaNoVacia
    campaña_id: str | None = None
    clase_artefacto: Literal["fichero_por_id", "agregado", "stream", "sesion", "directorio"]
    existe: bool
    bytes: int = Field(ge=0)
    #: OBLIGATORIA para artefactos existentes (NK8.5).
    sha256: str | None = None
    sha256_cabecera: str | None = None
    frontera_confirmada: int | None = Field(ge=0, default=None)
    forma: str | None = None
    autoritativa: bool

    @model_validator(mode="after")
    def _validar_sha256_existente(self) -> EntradaInventario:
        """`sha256` obligatoria para artefactos existentes (NK8.5).

        La misma longitud no basta: dos contenidos de igual tamaño divergen en
        huella ⇒ `ROTO`. Un artefacto existente sin `sha256` es inexpresable.
        """
        if self.existe and self.sha256 is None:
            raise ValueError(
                f"EntradaInventario existente sin sha256 ({self.ruta_rel}): obligatoria (NK8.5)"
            )
        return self


class TestigoStorage(BaseModel):
    """Evidencia durable del estado inicial del storage en el BEGIN (NK8.5).

    Se captura para `TOOL`/`CONTROL_CIERRE`/`CONTROL_BOOTSTRAP`. Es **inmutable**
    desde el BEGIN. Su `inventario` es el **único** mapa productivo (no hay lista
    competidora).
    """

    model_config = ConfigDict(extra="forbid")

    version_schema: int = 1
    campaña_id: CadenaNoVacia
    tipo_unidad: TipoUnidad
    medida_en_begin: MedidaEnBegin
    layout: dict[str, str]
    artefactos_de_protocolo: list[str] = Field(default_factory=list)
    operacion: dict[str, str] = Field(default_factory=dict)


class MedidaEnBegin(BaseModel):
    """Medida del storage en el BEGIN que el testigo sella (NK8.5)."""

    model_config = ConfigDict(extra="forbid")

    M_path: CadenaNoVacia
    M_ausente: bool
    #: Inventario productivo del scope EXACTO (único mapa productivo, NK8.5).
    inventario: list[EntradaInventario] = Field(default_factory=list)
    sesion_autoritativa: EntradaInventario | None = None
    fronteras_confirmadas: FronterasConfirmadasTestigo


class FronterasConfirmadasTestigo(BaseModel):
    """Fronteras confirmadas que el BEGIN autoriza por artefacto (NK8.5)."""

    model_config = ConfigDict(extra="forbid")

    evento_tail: str | None = None
    sesion_bytes: int | None = Field(ge=0, default=None)
    narrativa_bytes: int | None = Field(ge=0, default=None)


class TurnoPendiente(BaseModel):
    """Unidad pendiente `U` (NK1.4): representación pura.

    Modela **una** unidad todavía no confirmada. Partición discriminada `CLASE-A`/
    `CLASE-B` por la **presencia** de las tres claves de preparación
    (`commit_event`, `commit_event_orden`, `commit_target_sha256`), no por su valor
    (R1-05-K1.3). La omisión es selectiva y explícita; **nunca** `exclude_none`
    recursivo. El tipo de unidad y la fase legal se comprueban estructuralmente.
    """

    model_config = ConfigDict(extra="forbid")

    #: Versión del esquema `U` (NK1.4): `≠ 2` ⇒ `INVALID`/`RECOVERY_REQUIRED` (nunca «lo
    #: ignoro», NK12.2 a). Bump 1→2 por F-08: `tool_batch` singular → `tool_batches`
    #: (append-only) es un cambio estructural incompatible. La migración de un `U` v1
    #: legado es de R1-06 (aquí no hay storage v1 real).
    version_schema: int = 2
    #: Identidad de la UNIDAD (uuid4 hex), distinta del contador `M.turno` (NK1.10).
    turno_tx_id: CadenaNoVacia
    tipo_unidad: TipoUnidad
    campaña_id: CadenaNoVacia
    sesion_predecesora_id: str | None = None
    sesion_objetivo_id: str | None = None
    turno_base: int = Field(ge=0)
    prueba_manifest: PruebaManifest
    fronteras_iniciales: FronterasIniciales
    sesion_predecesora_frontier: SessionFrontier | None = None
    sesion_objetivo_frontier: SessionFrontier | None = None
    fase_ejecucion: FaseEjecucion
    clasificacion_storage: TestigoStorage | None = None
    operaciones: list[Operacion] = Field(default_factory=list)
    suboperaciones: list[Suboperacion] = Field(default_factory=list)
    effects_enrolled: int = Field(ge=0, default=0)
    #: `len(suboperaciones) - 1` si hay subops, `0` si no (NK1.4). Condicional.
    commit_event_orden: int | None = None
    #: Envolvente completa del `Evento` de commit. Condicional (sólo `CLASE-B`).
    commit_event: dict[str, Any] | None = None
    commit_target_sha256: str | None = None
    #: Recetas durables de las respuestas del LLM con `tool_calls`, APPEND-ONLY, en
    #: orden de round. `[]` ⇔ ninguna respuesta con `tool_calls` (F-08). **No** existe
    #: un campo singular `tool_batch` (una sola autoridad): el orden de batches es la
    #: posición en esta lista; el ordinal de invocación es **local** a su batch.
    tool_batches: list[LLMToolBatch] = Field(default_factory=list)
    tool_plans: list[ToolInvocationPlan] = Field(default_factory=list)
    estado: Literal["abierta"] = "abierta"

    @model_validator(mode="after")
    def _validar_clase_ab(self) -> TurnoPendiente:
        """Partición `CLASE-A`/`CLASE-B` por PRESENCIA de las tres claves (K1.3).

        - `CLASE-A`: las tres claves **ausentes** (no presentes con `null`).
        - `CLASE-B`: las tres **presentes**, completas y coherentes.
        - una o dos presentes ⇒ `INVALID`; `null` explícito ⇒ presencia ⇒ `INVALID`.
        """
        presentes = {clave for clave in CLAVES_PREPARACION if clave in self.model_fields_set}
        if not presentes:
            return self  # CLASE-A
        if presentes != set(CLAVES_PREPARACION):
            raise ValueError(
                f"CLASE-B es todo-o-nada; claves presentes: {sorted(presentes)} (K1.3 regla 2)"
            )
        if self.commit_event is None or self.commit_target_sha256 is None:
            raise ValueError("CLASE-B exige las tres claves con valor no nulo (K1.3 regla 1)")
        return self

    @model_validator(mode="after")
    def _validar_fase_por_tipo(self) -> TurnoPendiente:
        """La fase debe pertenecer al conjunto legal del tipo (NK3-ter regla 1)."""
        legales = FASES_POR_TIPO[str(self.tipo_unidad)]
        if self.fase_ejecucion not in legales:
            raise ValueError(
                f"fase {self.fase_ejecucion} ilegal para tipo_unidad {self.tipo_unidad} (NK3-ter)"
            )
        return self

    @model_validator(mode="after")
    def _validar_effect_seq(self) -> TurnoPendiente:
        """`effect_seq` único y contiguo sobre TODOS los efectos (NK1.5-bis-2).

        Operaciones y suboperaciones comparten el dominio: los `effect_seq` deben
        ser exactamente `0..effects_enrolled-1`, sin huecos ni duplicados. Sólo se
        comprueba la **representación** (el productor lo garantiza).
        """
        seqs = [op.efecto.effect_seq for op in self.operaciones if op.efecto is not None]
        seqs += [sub.efecto.effect_seq for sub in self.suboperaciones]
        esperado = list(range(self.effects_enrolled))
        if sorted(seqs) != esperado:
            raise ValueError(
                f"effect_seq no contiguo/único: {sorted(seqs)} != {esperado} (NK1.5-bis-2 regla 3)"
            )
        return self


def serializar_turno_pendiente(u: TurnoPendiente) -> dict[str, Any]:
    """Serializa `U` con la omisión **selectiva y explícita** de las claves de preparación.

    Regla R1-05-K1.3: en `CLASE-A` las tres claves (`commit_event`,
    `commit_event_orden`, `commit_target_sha256`) **no existen** en el JSON; en
    `CLASE-B` están **las tres**. Se hace un *dump* completo y se elimina la
    **tupla exacta**, **nunca** `exclude_none` recursivo (que borraría los nullable
    legítimos). El resultado es round-trip exacto con `TurnoPendiente.model_validate`.
    """
    datos = u.model_dump()
    en_clase_a = all(clave not in u.model_fields_set for clave in CLAVES_PREPARACION)
    if en_clase_a:
        for clave in CLAVES_PREPARACION:
            datos.pop(clave, None)
    return datos
