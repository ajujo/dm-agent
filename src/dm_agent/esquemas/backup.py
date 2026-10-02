"""Esquema `ManifestBackup`: inventario verificable de una copia de campaña (R1-06 W0).

Contrato congelado por el PLAN R1-06 §6. El manifest es **no autoreferente**: su
`sha256` se publica aparte (`manifest.sha256`), nunca dentro de los bytes que ese
mismo hash cubre. Un `manifest.json` sin su companion verificado **no** autoriza
mutación de storage legacy.

- Gate estricto de `version_manifest` (igual criterio que `Campaña`/`Selección`).
- `relative_path` normalizado y confinado (sin absoluto, `..`, `.`, `//`, `\\`).
- `sha256` con forma exacta (64 hex minúsculas).
- Sin campos de más (`extra="forbid"`).
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from dm_agent.esquemas.comun import CadenaNoVacia

#: Versión del formato del manifest. Sube sólo si un campo nuevo lo exige, con su
#: migración correspondiente (AGENTS.md §10).
VERSION_MANIFEST_BACKUP = 1

_RE_SHA256 = re.compile(r"^[0-9a-f]{64}$")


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


def validar_ruta_relativa(valor: str) -> str:
    """Exige una ruta relativa POSIX **normalizada y confinada**.

    `PurePosixPath` normaliza `.` y `//`; si la cadena no es idéntica a su forma
    normalizada, no es una ruta relativa canónica y se rechaza. Se rechaza además
    absoluto, `..` y backslash: un nombre de fichero con `\\` es ambiguo entre
    plataformas y no se admite como parte de un inventario.
    """
    if not isinstance(valor, str) or not valor:
        raise ValueError(f"relative_path no puede estar vacío y viene {valor!r}")
    if valor.startswith("/") or "\\" in valor:
        raise ValueError(f"relative_path debe ser relativo POSIX y viene {valor!r}")
    partes = PurePosixPath(valor).parts
    if valor != str(PurePosixPath(valor)) or any(p in {"", ".", ".."} for p in partes):
        raise ValueError(f"relative_path debe estar normalizado y confinado y viene {valor!r}")
    return valor


def validar_sha256(valor: str) -> str:
    """Exige `sha256` en hex minúsculas de 64 caracteres."""
    if not isinstance(valor, str) or not _RE_SHA256.match(valor):
        raise ValueError(f"sha256 debe ser 64 hex minúsculas y viene {valor!r}")
    return valor


class FicheroBackup(BaseModel):
    """Una entrada del inventario: ruta relativa, tamaño y `sha256` del contenido."""

    model_config = ConfigDict(extra="forbid")

    relative_path: CadenaNoVacia
    size: int = Field(ge=0)
    sha256: CadenaNoVacia

    @field_validator("relative_path")
    @classmethod
    def _v_ruta(cls, valor: str) -> str:
        return validar_ruta_relativa(valor)

    @field_validator("sha256")
    @classmethod
    def _v_sha(cls, valor: str) -> str:
        return validar_sha256(valor)


class ManifestBackup(BaseModel):
    """`ManifestBackup` v1: inventario verificable de una copia de campaña."""

    model_config = ConfigDict(extra="forbid")

    version_manifest: int = VERSION_MANIFEST_BACKUP
    campaign_id: CadenaNoVacia
    migracion_id: CadenaNoVacia
    clase_origen: CadenaNoVacia
    source_root_relative: CadenaNoVacia
    files: list[FicheroBackup] = Field(default_factory=list)
    completo: bool = False
    verificado: bool = False
    creado_en: CadenaNoVacia

    @field_validator("version_manifest")
    @classmethod
    def _v_version(cls, valor: int) -> int:
        """Rechaza cualquier `version_manifest` ≠ 1, hacia arriba y hacia abajo."""
        if valor != VERSION_MANIFEST_BACKUP:
            raise ValueError(
                f"`manifest.json` declara version_manifest={valor} y este programa solo "
                f"entiende la {VERSION_MANIFEST_BACKUP}; se requiere una migración antes de "
                "poder usar el backup"
            )
        return valor

    @field_validator("campaign_id")
    @classmethod
    def _v_campaign(cls, valor: str) -> str:
        return _validar_nombre_simple(valor)

    @field_validator("source_root_relative")
    @classmethod
    def _v_source_root(cls, valor: str) -> str:
        return validar_ruta_relativa(valor)

    @model_validator(mode="after")
    def _v_inventario(self) -> ManifestBackup:
        """Sin `relative_path` duplicados: el inventario es un conjunto, no una bolsa."""
        vistos: set[str] = set()
        for fichero in self.files:
            if fichero.relative_path in vistos:
                raise ValueError(
                    f"relative_path duplicado en el manifest: {fichero.relative_path!r}"
                )
            vistos.add(fichero.relative_path)
        return self


def texto_manifest_persistido(manifest: ManifestBackup) -> str:
    """Serializa el manifest de forma **canónica** (mismos bytes ⇒ misma huella).

    El orden de campos lo fija el modelo (`model_dump_json`), y las entradas del
    inventario se persisten en el orden recibido (el llamador las ordena). El
    companion `manifest.sha256` se calcula sobre **estos** bytes.
    """
    return manifest.model_dump_json(indent=2) + "\n"
