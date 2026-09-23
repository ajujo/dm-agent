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

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia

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
