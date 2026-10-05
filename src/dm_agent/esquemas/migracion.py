"""Esquema `JournalMigracion`: journal administrativo de migración legacy (R1-06 W5).

Contrato congelado por el PLAN R1-06 §5.1/§5.2/§5.5. El journal declara **intención**, no
prueba física: la adjudicación la decide la inspección del artefacto final (§5.5, regla
``PHYSICAL STATE OUTRANKS STALE JOURNAL``).

Frontera R1-05: este journal es **administrativo** y separado del protocolo de gameplay
`U` (``TurnoPendiente``). **No** reutiliza ``effect_seq``, proofs ni
``ConfirmedEventAnchor``, y **no** escribe eventos de juego (D7, §4.1).

- Gate estricto de ``version_journal`` (≠1 ⇒ fail-closed; nunca parsear como latest).
- ``campaign_id`` ligado: el journal de A no se aplica a B.
- ``creado_en`` **informativo**: nunca autoridad.
- ``extra="forbid"`` (misma convención que ``Campaña``/``Selección``/``ManifestBackup``).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from dm_agent.esquemas.comun import CadenaNoVacia

#: Versión del formato del journal. Sube sólo con migración explícita (AGENTS.md §10).
VERSION_JOURNAL_MIGRACION = 1


class FaseMigracion(StrEnum):
    """Fases exactas del PLAN §5.2 (no inventar nombres ajenos).

    ``AUSENTE`` es un estado lógico (no existe ``journal.json``); los demás son valores
    persistibles de ``fase``. ``FALLIDO_UNDECIDABLE`` es terminal.
    """

    AUSENTE = "AUSENTE"
    DETECTADO = "DETECTADO"
    BACKUP_PENDIENTE = "BACKUP_PENDIENTE"
    BACKUP_VERIFICADO = "BACKUP_VERIFICADO"
    ADOPTANDO = "ADOPTANDO"
    ADOPTADO = "ADOPTADO"
    RECONCILIANDO = "RECONCILIANDO"
    APLICADO = "APLICADO"
    PUBLICADO = "PUBLICADO"
    DONE = "DONE"
    FALLIDO_UNDECIDABLE = "FALLIDO_UNDECIDABLE"


class EstadoArtefacto(StrEnum):
    """Veredicto físico por artefacto (PLAN §5.5)."""

    INTENDED = "INTENDED"
    PHYSICALLY_ABSENT = "PHYSICALLY_ABSENT"
    PHYSICALLY_PRESENT_VALID = "PHYSICALLY_PRESENT_VALID"
    PHYSICALLY_PRESENT_INVALID = "PHYSICALLY_PRESENT_INVALID"
    AMBIGUOUS = "AMBIGUOUS"


def _validar_nombre_simple(valor: str) -> str:
    """Exige un **nombre simple** de componente de ruta (sin separadores)."""
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"debe ser un nombre no vacío y viene {valor!r}")
    if valor in {".", ".."} or "/" in valor or "\\" in valor:
        raise ValueError(
            f"debe ser un nombre simple (sin separadores de ruta y distinto de '.' y '..') "
            f"y viene {valor!r}"
        )
    return valor


_ESTADOS_ARTEFACTO = {e.value for e in EstadoArtefacto}
_FASES = {f.value for f in FaseMigracion}


class JournalMigracion(BaseModel):
    """``JournalMigracion`` v1: intención/progreso de una migración administrativa."""

    model_config = ConfigDict(extra="forbid")

    version_journal: int = VERSION_JOURNAL_MIGRACION
    migracion_id: CadenaNoVacia
    campaign_id: CadenaNoVacia
    clase_origen: CadenaNoVacia
    fase: FaseMigracion
    backup_dir: str = ""
    backup_manifest_sha256: str | None = None
    backup_verificado: bool = False
    artefactos: dict[str, EstadoArtefacto] = Field(default_factory=dict)
    publicado: bool = False
    creado_en: CadenaNoVacia
    motivo_fallo: str | None = None

    @field_validator("version_journal")
    @classmethod
    def _v_version(cls, valor: int) -> int:
        """Rechaza cualquier ``version_journal`` ≠ 1, hacia arriba y hacia abajo."""
        if valor != VERSION_JOURNAL_MIGRACION:
            raise ValueError(
                f"journal.json declara version_journal={valor} y este programa solo "
                f"entiende la {VERSION_JOURNAL_MIGRACION}; se requiere una migración antes "
                "de poder reanudar"
            )
        return valor

    @field_validator("campaign_id")
    @classmethod
    def _v_campaign(cls, valor: str) -> str:
        return _validar_nombre_simple(valor)

    @field_validator("backup_dir")
    @classmethod
    def _v_backup_dir(cls, valor: str) -> str:
        """Vacío (antes de crear backup) o ruta relativa POSIX normalizada y confinada."""
        if valor == "":
            return valor
        from pathlib import PurePosixPath

        if valor.startswith("/") or "\\" in valor:
            raise ValueError(f"backup_dir debe ser relativo POSIX y viene {valor!r}")
        partes = PurePosixPath(valor).parts
        if valor != str(PurePosixPath(valor)) or any(p in {"", ".", ".."} for p in partes):
            raise ValueError(f"backup_dir debe estar normalizado y confinado y viene {valor!r}")
        return valor

    @field_validator("artefactos")
    @classmethod
    def _v_artefactos(cls, valor: dict[str, EstadoArtefacto]) -> dict[str, EstadoArtefacto]:
        """Claves de artefacto simples y veredicto del vocabulario §5.5."""
        normalizado: dict[str, EstadoArtefacto] = {}
        for clave, estado in valor.items():
            _validar_nombre_simple(clave)
            veredicto = estado.value if isinstance(estado, EstadoArtefacto) else str(estado)
            if veredicto not in _ESTADOS_ARTEFACTO:
                raise ValueError(
                    f"artefacto {clave!r} con veredicto desconocido {veredicto!r}; "
                    f"vocabulario: {sorted(_ESTADOS_ARTEFACTO)}"
                )
            normalizado[clave] = EstadoArtefacto(veredicto)
        return normalizado


def texto_journal_persistido(journal: JournalMigracion) -> str:
    """Serializa el journal de forma **canónica** (mismos bytes ⇒ misma semántica)."""
    return journal.model_dump_json(indent=2) + "\n"


__all__ = [
    "VERSION_JOURNAL_MIGRACION",
    "EstadoArtefacto",
    "FaseMigracion",
    "JournalMigracion",
    "texto_journal_persistido",
]
