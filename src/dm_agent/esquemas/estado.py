"""Esquema de `EstadoPartida` — el manifest `M` (F3.1, ampliado a v2 por R1-05).

`M` es el manifest del último punto **confirmado** de una campaña. Contrato
negativo (R1-05-NK1.1): **no modela el mundo** — guarda punteros, fronteras e
identidades, nunca HP/XP/inventario/ficha/combate.

R1-05 añade la representación de **fronteras confirmadas** (NK1.1/NK1.3): cada
artefacto appendable (`E`, `N`, `S`) tiene su `byte_offset` y la huella `sha256`
de su prefijo confirmado, más el ancla lógica del log de eventos. Las tres
fronteras nullable son `null` = **UNKNOWN** y `0` = **vacío confirmado**; nunca
se confunden (NK1.1 regla 1).

W1a introduce **sólo la forma y la validación pura**: ningún producer escribe
`M` v2 todavía (el COMMIT de W5 es el primer escritor). Por eso este módulo no
tiene efectos sobre disco.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia

#: Versión del formato de `estado_partida.json`. R1-05 sube `1 -> 2` al añadir las
#: fronteras confirmadas de `E`/`N`/`S` (NK1.1/NK1.3); su migración de forma vive en
#: `scripts/migraciones/001_estado_partida_v1_a_v2.py` (NK14.1). R2 W6 sube `2 -> 3` al
#: añadir `capitulo_id` (R1-05-K0.3); su migración vive en
#: `scripts/migraciones/002_estado_partida_v2_a_v3.py`. El gate estricto de
#: `version_schema` es espejo del de `Campaña` (NK1.9).
VERSION_ESQUEMA_ESTADO = 3

#: Nombres de los campos de **frontera** de `M` v2 que el migrador v1→v2 introduce
#: como `null` (UNKNOWN). Se exponen para que migrador/tests no dupliquen literales;
#: el orden no es significativo.
CAMPOS_FRONTERA_V2: tuple[str, ...] = (
    "sesion_bytes_confirmados",
    "sesion_prefix_sha256",
    "evento_confirmado_id",
    "eventos_byte_offset",
    "eventos_prefix_sha256",
    "narrativa_bytes_confirmados",
    "narrativa_prefix_sha256",
)


class FaseActual(StrEnum):
    EXPLORACION = "exploracion"
    SOCIAL = "social"
    COMBATE = "combate"
    DESCANSO = "descanso"
    VIAJE = "viaje"
    GESTION = "gestion"


class EstadoPartida(BaseModel):
    """Manifest `M` v2: punteros, fronteras confirmadas e identidades (NK1.1)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    campaña_id: CadenaNoVacia
    personaje_activo_id: CadenaNoVacia | None = None
    fase_actual: FaseActual = FaseActual.EXPLORACION
    escena_actual: str = ""
    #: R2 W6 (M1.1): capítulo que contiene `escena_actual` según el guion autoritativo.
    #: `""` = UNKNOWN/no inicializado (nunca un escape). Un `M` current con
    #: `escena_actual != ""` exige `capitulo_id != ""` coherente (M1.6).
    capitulo_id: str = ""
    turno: int = Field(ge=0, default=0)
    sesion_id: str | None = None

    # -- Fronteras confirmadas de `S` (offset + huella del prefijo, NK1.1/NK1.3) -- #
    sesion_bytes_confirmados: int | None = Field(ge=0, default=None)
    sesion_prefix_sha256: str | None = None

    # -- Ancla del log de eventos `E` (NK1.1 regla 4/4-bis, NK1.3 regla 1-bis) -- #
    #: `null` = sin eventos confirmados.
    evento_confirmado_id: str | None = None
    #: **Offset de INICIO** del evento de commit confirmado actual (nunca el EOF posterior).
    eventos_byte_offset: int | None = Field(ge=0, default=None)
    #: `sha256(bytes(E)[0:eventos_byte_offset])` — prefijo **pre-commit**; NO incluye el
    #: evento de commit (autorreferencia imposible, NK1.1 regla 4-bis).
    eventos_prefix_sha256: str | None = None

    # -- Frontera confirmada de `N` (offset + huella del prefijo, NK1.1/NK1.3) -- #
    narrativa_bytes_confirmados: int | None = Field(ge=0, default=None)
    narrativa_prefix_sha256: str | None = None

    version_schema: int = VERSION_ESQUEMA_ESTADO

    @model_validator(mode="after")
    def _validar_version(self) -> EstadoPartida:
        """Puerta estricta de versión (NK1.9): rechaza cualquier `version_schema != 3`.

        Espejo del gate de `Campaña`: no se rechaza sólo `> 3`. Un `3` que este
        programa no sepa interpretar, un `0` o un negativo denuncian igualmente una
        anomalía y abortan (**fail-closed**). El mensaje **contiene** «migración»
        (exigido por NK1.9): un payload v2 en disco es un `M` sin migrar.
        """
        if self.version_schema != VERSION_ESQUEMA_ESTADO:
            raise ValueError(
                f"`estado_partida.json` declara version_schema={self.version_schema} y "
                f"este programa solo entiende la {VERSION_ESQUEMA_ESTADO}; se requiere una "
                f"migración antes de leer el estado de la campaña {self.campaña_id!r}"
            )
        return self

    @model_validator(mode="after")
    def _validar_coherencia_fronteras(self) -> EstadoPartida:
        """Coherencia estructural offset ⇔ huella (NK1.1 reglas 1-3).

        Tres verdades del mismo hecho no pueden divergir:

        - offset entero ⇔ huella presente (`sha256` de `bytes[0:offset]`, NK1.3);
        - `null` de offset ⇔ `null` de huella (`null` = UNKNOWN, NK1.1 regla 1);
        - un offset entero **con** huella `null`, o una huella **sin** offset entero,
          es `INVALID` (N10/N13) — no hay elección silenciosa.

        Se comprueba para cada una de las tres fronteras (`S`, `E`, `N`) sin tocar
        disco: la verificación **física** de la huella pertenece a waves posteriores
        (NK1.3 `validar_y_leer_prefijo_confirmado`).
        """
        self._exigir_offset_huella_coherentes("sesion_bytes_confirmados", "sesion_prefix_sha256")
        self._exigir_offset_huella_coherentes("eventos_byte_offset", "eventos_prefix_sha256")
        self._exigir_offset_huella_coherentes(
            "narrativa_bytes_confirmados", "narrativa_prefix_sha256"
        )
        # NK1.1 regla 2: `sesion_id == null` con una frontera de sesión entera no
        # tiene productor (un COMMIT nunca escribe `sesion_id == null`) ⇒ INVALID.
        if self.sesion_id is None and self.sesion_bytes_confirmados is not None:
            raise ValueError(
                "`sesion_id` es null pero `sesion_bytes_confirmados`="
                f"{self.sesion_bytes_confirmados}: una frontera de sesión entera exige "
                "sesión autoritativa (NK1.1 regla 2)"
            )
        return self

    def _exigir_offset_huella_coherentes(self, campo_offset: str, campo_huella: str) -> None:
        """Exige offset entero ⇔ huella presente para una frontera confirmada."""
        offset = getattr(self, campo_offset)
        huella = getattr(self, campo_huella)
        if (offset is None) != (huella is None):
            raise ValueError(
                f"frontera confirmada incoherente: {campo_offset}={offset!r} y "
                f"{campo_huella}={huella!r}; `null` ⇔ `null` (UNKNOWN) y offset entero ⇒ "
                "huella presente"
            )
