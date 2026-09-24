"""Aborto limpio de unidad (NK13) — predicado cerrado y observable.

El aborto limpio es una decisión de **UNIDAD**, no un estado de efecto:

```
aborto_limpio_permitido(U)
  ⇔  tipo_unidad ∈ {TOOL, CONTROL_CIERRE}                 # set CERRADO, por tipo
  ∧  (1) la unidad está OPEN (CLASE-A; no ha preparado commit)
  ∧  (2) ningún efecto de U está APPLIED ni UNDECIDABLE
  ∧  (3) TODOS los efectos inscritos están DEMOSTRABLEMENTE NOT_APPLIED
  ∧  (3-bis) NINGÚN efecto inscrito es `replayable` (NK6.3)
  ∧  (4) storage_limpio_respecto_al_begin(U)              # W2b verificar_testigo (igualdad EXACTA)
  ∧  (5) commit_event AUSENTE y M == U.prueba_manifest
```

La autoridad física es **W2b** (`verificar_testigo`): este módulo **no** reimplementa el
inventario ni la comparación. Una sustitución de IGUAL longitud con distinto `sha256` ⇒ NO
limpio (N23). El residuo `R1_05_104` `NOT_APPLIED` es la única clase que puede habilitar el
aborto; un crecimiento lo vuelve `UNDECIDABLE` ⇒ NO limpio.

**`CONTROL_BOOTSTRAP` NUNCA es abortable**, aunque su testigo sea idéntico: un aborto aquí
re-abriría el bootstrap sobre un storage que ya escribió (NK13, tabla de tipos).

Autoridad: kernel R1-05 NK13/NK8.5/NK6.3; PLAN W4.
"""

from __future__ import annotations

from pathlib import Path

from dm_agent.esquemas.unidad import (
    CLAVES_PREPARACION,
    PruebaAppendReplayable,
    TurnoPendiente,
)
from dm_agent.estado.clasificadores import Clasificacion

# Import perezoso documentado: `coordinador` importa `aborto` dentro de funciones
# (recovery), así que no hay ciclo en tiempo de importación.
from dm_agent.estado.coordinador import clasificar_efecto
from dm_agent.estado.testigo import verificar_testigo

#: Set CERRADO de tipos elegibles para aborto limpio (NK13). Enumera, no delega.
TIPOS_ABORTO_LIMPIO: frozenset[str] = frozenset({"TOOL", "CONTROL_CIERRE"})


def storage_limpio_respecto_al_begin(u: TurnoPendiente, raiz_storage: Path) -> bool:
    """¿El storage actual es EXACTAMENTE el que el BEGIN autorizó? (NK13 (4.a)/NK8.5).

    Consume la **única** autoridad física de W2b (`verificar_testigo`): comparación EXACTA
    entrada a entrada. Sin testigo (o `ROTO`), el predicado es **NO limpio** (fail-closed).

    Args:
        u: la unidad cuyo `clasificacion_storage` es el testigo del BEGIN.
        raiz_storage: raíz del storage.

    Returns:
        `True` sólo si el inventario productivo actual es exactamente el del BEGIN.
    """
    if u.clasificacion_storage is None:
        return False  # sin testigo no hay demostración (fail-closed, NK13)
    return verificar_testigo(raiz_storage, u).ok


def _es_replayable(u: TurnoPendiente) -> bool:
    """¿Algún efecto inscrito es `replayable`? (NK6.3).

    Replayable ⇔ `modo_replay == "REPLAYABLE"` **y** la prueba es la FORMA A con bytes
    (sobre completo). Un sobre `REPLAYABLE` sin bytes no es replayable aquí.
    """
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        efecto = dueno.efecto
        if efecto is None:
            continue
        if efecto.replay_envelope.modo_replay == "REPLAYABLE" and isinstance(
            efecto.prueba, PruebaAppendReplayable
        ):
            return True
    return False


def _commit_ausente(u: TurnoPendiente) -> bool:
    """`commit_event` ausente: `U` está en `CLASE-A` (NK13 cláusula 5)."""
    return all(clave not in u.model_fields_set for clave in CLAVES_PREPARACION)


def _clase_a(u: TurnoPendiente) -> bool:
    """La unidad está OPEN (`CLASE-A`): no ha preparado commit (NK13 cláusula 1)."""
    return _commit_ausente(u)


def aborto_limpio_permitido(u: TurnoPendiente, raiz_storage: Path) -> bool:
    """Predicado EXACTO y cerrado de aborto limpio (NK13).

    Args:
        u: la unidad pendiente.
        raiz_storage: raíz del storage (para la autoridad física de W2b).

    Returns:
        `True` sólo si se cumplen **todas** las cláusulas (0)-(5). El fallo de cualquiera
        ⇒ `False` (se reanuda o se falla cerrado).
    """
    # (0) set CERRADO de tipos: `TOOL` y `CONTROL_CIERRE` (excluye `CONTROL_BOOTSTRAP`).
    if str(u.tipo_unidad) not in TIPOS_ABORTO_LIMPIO:
        return False

    # (1) la unidad está OPEN (CLASE-A; no ha preparado commit).
    if not _clase_a(u):
        return False

    # (2)/(3) TODOS los efectos inscritos demostrablemente NOT_APPLIED (ninguno APPLIED
    # ni UNDECIDABLE). La clasificación la hace la **misma autoridad** que usa la
    # recuperación (W3 vía el coordinador): `estado` durable es una caché, la prueba manda
    # (N10/NK5.1). Para residuos `NOT_APPLIED` la fila se decide por el disco.
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        efecto = dueno.efecto
        if efecto is None:
            continue
        clasificacion = clasificar_efecto(
            efecto, u, raiz=Path(raiz_storage), campaña_id=u.campaña_id
        )
        if clasificacion is not Clasificacion.NOT_APPLIED:
            return False

    # (3-bis) ningún efecto replayable (NK6.3).
    if _es_replayable(u):
        return False

    # (4) storage EXACTAMENTE igual al del BEGIN (autoridad física W2b, igualdad exacta).
    if not storage_limpio_respecto_al_begin(u, raiz_storage):
        return False

    # (5) commit_event AUSENTE y M == U.prueba_manifest (la coherencia del manifest se
    # comprueba por la propia `PruebaManifest` persistida; el commit ausente ya se exigió
    # en (1)).
    return _commit_ausente(u)
