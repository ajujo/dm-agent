"""Esquema de Ficha de personaje (F3.1).

Esquemas mínimos pero sólidos. NO incluyen todavía cálculo automático de nada
(p. ej. el bonificador de competencia es un campo explícito), ni tools que
modifiquen la ficha (eso es F3.3+).

R3 W3 añade los IDs canónicos opcionales (`clase_id`/`especie_id`/`trasfondo_id`),
`historia` y `procedencia`. DM-03 (R4) añade campos aditivos opcionales con defaults
seguros en `ObjetoInventario` y `Ficha` (`oro`, competencias, conjuros/huecos, rasgos y
`subida_nivel_pendiente`), manteniendo `version_schema = 1` sin ruptura con R0–R3.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia

CategoriaObjeto = Literal["arma", "armadura", "escudo", "consumible", "tesoro", "utilidad"]


class Atributos(BaseModel):
    """Las seis características de D&D 5e. Cada una entre 1 y 30."""

    model_config = ConfigDict(extra="forbid")

    fuerza: int = Field(ge=1, le=30)
    destreza: int = Field(ge=1, le=30)
    constitucion: int = Field(ge=1, le=30)
    inteligencia: int = Field(ge=1, le=30)
    sabiduria: int = Field(ge=1, le=30)
    carisma: int = Field(ge=1, le=30)


class ObjetoInventario(BaseModel):
    """Entrada de inventario simple (F3.1) con metadatos opcionales de equipo rico (R4)."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    cantidad: int = Field(ge=1)
    descripcion: str | None = None
    equipado: bool = False
    categoria: CategoriaObjeto | None = None
    dano: str | None = None
    tipo_dano: str | None = None
    propiedades: list[str] = Field(default_factory=list)
    ca_base: int | None = Field(default=None, ge=0)
    tope_destreza: int | None = Field(default=None, ge=0)
    bono_ca: int = 0
    valor_oro: int = Field(ge=0, default=0)
    catalogo_id: str | None = None


class ProcedenciaValor(BaseModel):
    """Procedencia de un valor mecánico: `fuente` + `metodo` (R3-A6, F-10).

    Sin DSL de componentes: solo el origen y el método, sin fórmula genérica.
    """

    model_config = ConfigDict(extra="forbid")

    fuente: CadenaNoVacia
    metodo: CadenaNoVacia


class ProcedenciaMecanica(BaseModel):
    """Trazabilidad de los valores iniciales de creación (R3-A6, F-10).

    Un `fuente` de conjunto y una `ProcedenciaValor` por valor; sin `componentes`.
    Solo registra de dónde salen los números; R4 recalcula la mecánica.
    """

    model_config = ConfigDict(extra="forbid")

    fuente: CadenaNoVacia
    hp_max: ProcedenciaValor
    ca: ProcedenciaValor
    bonificador_competencia: ProcedenciaValor


class Ficha(BaseModel):
    """Ficha de personaje mínima con estado mecánico básico."""

    model_config = ConfigDict(extra="forbid")

    id: CadenaNoVacia
    nombre: CadenaNoVacia
    clase: CadenaNoVacia
    nivel: int = Field(ge=1, le=20)
    raza: CadenaNoVacia
    trasfondo: str = ""
    atributos: Atributos
    hp_max: int = Field(gt=0)
    hp_actual: int = Field(ge=0)
    ca: int = Field(gt=0)
    bonificador_competencia: int = Field(ge=1)
    xp: int = Field(ge=0, default=0)
    condiciones: list[str] = Field(default_factory=list)
    inventario: list[ObjetoInventario] = Field(default_factory=list)
    notas: str = ""
    salvaciones_muerte_exitos: int = Field(ge=0, default=0)
    salvaciones_muerte_fallos: int = Field(ge=0, default=0)
    estabilizado: bool = False
    version_schema: int = 1
    #: Identidad canónica (R3-A1). Opcionales: ausente = legacy (display libre).
    clase_id: str | None = None
    especie_id: str | None = None
    trasfondo_id: str | None = None
    #: Texto narrativo canónico; el `.md` de W8 lo renderiza.
    historia: str = ""
    #: Trazabilidad de los valores iniciales de creación (R3-A6).
    procedencia: ProcedenciaMecanica | None = None
    #: Campos aditivos opcionales de R4 (DM-03), compatibles con version_schema = 1.
    oro: int = Field(ge=0, default=0)
    competencias_habilidades: list[str] = Field(default_factory=list)
    competencias_salvaciones: list[str] = Field(default_factory=list)
    conjuros_conocidos: list[str] = Field(default_factory=list)
    huecos_conjuro_max: int = Field(ge=0, default=0)
    huecos_conjuro_actual: int = Field(ge=0, default=0)
    rasgos: list[str] = Field(default_factory=list)
    subida_nivel_pendiente: bool = False

    @model_validator(mode="after")
    def _validar_hp(self) -> Ficha:
        if self.hp_actual > self.hp_max:
            raise ValueError(
                f"hp_actual ({self.hp_actual}) no puede superar hp_max ({self.hp_max})"
            )
        return self

    @model_validator(mode="after")
    def _validar_huecos_conjuro(self) -> Ficha:
        if self.huecos_conjuro_actual > self.huecos_conjuro_max:
            raise ValueError(
                f"huecos_conjuro_actual ({self.huecos_conjuro_actual}) no puede superar "
                f"huecos_conjuro_max ({self.huecos_conjuro_max})"
            )
        return self
