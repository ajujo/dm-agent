"""Lector de compatibilidad del agregado R3 (R4-W0-D, HC-10/C1).

Proyecta el catálogo R3 **autoritativo** al modelo canónico del compendio sin traducir
identidad ni reescribir R3. La **única** autoridad de lectura R3 sigue siendo
``cargar_catalogo``: este módulo lo consume y no vuelve a leer/parsear los JSON agregados.

- Identidad: ``(srd, clase|especie|trasfondo, <bare_id>)``; los IDs lógicos no se traducen.
- Manifest: sintetizado a partir de ``Catalogo.fuente`` (srd, ``content_class="srd"``).
- Provenance: defaults del manifest sintetizado; sin overrides por entidad.
- Read-only: no muta el ``Catalogo`` ni los ficheros R3; no hay migración física.

No es un segundo cargador ni un owner permanente: desaparece en la wave de migración
física ``H-COMPENDIO-MIG``. No expone resolución externa: los ``EntidadCanonica`` se
indexan/publican por la frontera visibility-safe de W0-C.
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.compendio.identidad import NAMESPACE_SRD, IdentidadCanonica
from dm_agent.compendio.indice import EntidadCanonica
from dm_agent.compendio.manifiesto import Manifiesto, Procedencia, procedencia_efectiva
from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.personaje.catalogo import RUTA_CATALOGO_DEFECTO, cargar_catalogo

#: Declaración explícita de elegibilidad de la capa built-in/SRD (HC-9/DC-01).
#: No se deriva de `content_class`: la capa SRD es contenido legal redistribuible por
#: contrato y se declara como tal.
_REDISTRIBUIBLE_SRD = True
_FAMILIAS_R3_LEGACY: tuple[str, ...] = ("clase", "especie", "trasfondo")


def _manifiesto_srd(catalogo: Catalogo) -> Manifiesto:
    """Sintetiza el manifest `srd` a partir de `Catalogo.fuente` (REFERENCE-DESIGN §5)."""
    fuente = catalogo.fuente
    return Manifiesto(
        namespace=NAMESPACE_SRD,
        schema_version=dict.fromkeys(_FAMILIAS_R3_LEGACY, catalogo.version_schema),
        source=fuente.sistema,
        source_version=fuente.version,
        license=fuente.licencia,
        attribution=fuente.atribucion,
        content_class="srd",
        redistribuible=_REDISTRIBUIBLE_SRD,
        namespaces_habilitados=[NAMESPACE_SRD],
    )


def _procedencia_srd(manifiesto: Manifiesto) -> Procedencia:
    return Procedencia(
        source=manifiesto.source,
        source_version=manifiesto.source_version,
        license=manifiesto.license,
        attribution=manifiesto.attribution,
        content_class=manifiesto.content_class,
        redistribuible=bool(manifiesto.redistribuible),
    )


def cargar_capa_srd_legacy(
    raiz: Path = RUTA_CATALOGO_DEFECTO,
) -> tuple[Manifiesto, list[EntidadCanonica]]:
    """Proyecta el catálogo R3 a ``(Manifiesto srd, entidades canónicas)``.

    Consume el loader R3 autoritativo ``cargar_catalogo`` (sin reparsear). Determinista:
    las entidades se ordenan por identidad canónica.

    Args:
        raiz: raíz del catálogo R3; por defecto la del compendio SRD.

    Returns:
        El manifest sintetizado `srd` y sus entidades canónicas.

    Raises:
        ErrorCatalogo: el catálogo R3 no existe o no cumple su contrato (propagado).
    """
    catalogo = cargar_catalogo(raiz)
    manifiesto = _manifiesto_srd(catalogo)
    defaults = _procedencia_srd(manifiesto)
    procedencia = procedencia_efectiva(defaults)

    entidades: list[EntidadCanonica] = []
    for kind, entradas in (
        ("clase", catalogo.clases),
        ("especie", catalogo.especies),
        ("trasfondo", catalogo.trasfondos),
    ):
        for entrada in entradas:
            entidades.append(
                EntidadCanonica(
                    identidad=IdentidadCanonica(NAMESPACE_SRD, kind, entrada.id),
                    # Aislamiento HC-5: copia defensiva para no compartir payload
                    # mutable con el `Catalogo` autoritativo (ni con el llamante).
                    contenido=entrada.model_copy(deep=True),
                    procedencia=procedencia,
                )
            )
    entidades.sort(key=lambda e: e.identidad)
    return manifiesto, entidades
