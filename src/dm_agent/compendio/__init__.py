"""Fundación del compendio (R4-W0). Slices W0-A (identidad + referencias), W0-B
(familias + manifiesto/procedencia), W0-C (índice + visibilidad) y W0-D (loader +
adaptador R3).

Fachada pública de la fundación. Los conceptos diferidos (renderer Markdown, override,
persistencia) se exportarán cuando existan, no como placeholders.
"""

from __future__ import annotations

from dm_agent.compendio.errores import (
    ErrorCompendio,
    ErrorEntidad,
    ErrorEntidadDuplicada,
    ErrorIdentidad,
    ErrorKindDirectorio,
    ErrorManifiesto,
    ErrorNamespaceColision,
    ErrorProcedencia,
    ErrorReferencia,
    ErrorSchemaVersion,
)
from dm_agent.compendio.familias import (
    REGISTRO_FAMILIAS,
    FamiliaRegistrada,
    familia_por_kind,
)
from dm_agent.compendio.identidad import (
    NAMESPACE_SRD,
    IdentidadCanonica,
    namespace_campana,
    slug_componente,
)
from dm_agent.compendio.indice import (
    CODIGO_NO_ENCONTRADO,
    EntidadCanonica,
    ResolutorCompendio,
    construir_resolutor,
)
from dm_agent.compendio.legacy import cargar_capa_srd_legacy
from dm_agent.compendio.loader import MontajeCapa, cargar_compendio
from dm_agent.compendio.manifiesto import (
    Manifiesto,
    Procedencia,
    ProcedenciaEntidad,
    procedencia_efectiva,
)
from dm_agent.compendio.referencias import (
    ReferenciaTipada,
    parse_referencia,
    resolver_bare_r3,
)
from dm_agent.compendio.visibilidad import (
    ContextoVisibilidad,
    PoliticaVisibilidad,
    politica_publica,
)

__all__ = [
    "CODIGO_NO_ENCONTRADO",
    "NAMESPACE_SRD",
    "REGISTRO_FAMILIAS",
    "ContextoVisibilidad",
    "EntidadCanonica",
    "ErrorCompendio",
    "ErrorEntidad",
    "ErrorEntidadDuplicada",
    "ErrorIdentidad",
    "ErrorKindDirectorio",
    "ErrorManifiesto",
    "ErrorNamespaceColision",
    "ErrorProcedencia",
    "ErrorReferencia",
    "ErrorSchemaVersion",
    "FamiliaRegistrada",
    "IdentidadCanonica",
    "Manifiesto",
    "MontajeCapa",
    "PoliticaVisibilidad",
    "Procedencia",
    "ProcedenciaEntidad",
    "ReferenciaTipada",
    "ResolutorCompendio",
    "cargar_capa_srd_legacy",
    "construir_resolutor",
    "cargar_compendio",
    "familia_por_kind",
    "namespace_campana",
    "parse_referencia",
    "politica_publica",
    "procedencia_efectiva",
    "resolver_bare_r3",
    "slug_componente",
]
