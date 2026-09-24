"""Identidad determinista del protocolo R1-05 (NK1.10 / NK4.7-ter).

Todos los `id` deterministas de R1-05 usan **este** namespace, una constante **en
código**, no derivada del repo, la campaña ni el reloj (NK1.10). El kernel publica
su valor como **literal**; la fórmula `uuid5(NAMESPACE_URL, "dm-agent/namespace/r1-05")`
es sólo su justificación auditable:

```
NAMESPACE_R1_05 := uuid5(uuid.NAMESPACE_URL, "dm-agent/namespace/r1-05")
                 = 7db4c14c-46af-5b81-a577-b220010a624c
```

**Prohibido**: un namespace calculado en runtime a partir de datos variables, un
namespace distinto por módulo, y `uuid4()` en cualquier `id` determinista del
protocolo (NK1.10).

Este módulo es **puro**: funciones de `(ids) -> hex`, sin reloj, sin disco, sin
estado global mutable.
"""

from __future__ import annotations

import uuid

#: Namespace canónico R1-05 (NK1.10). Literal publicado por el kernel; **no** se
#: recalcula en runtime ni depende de la máquina.
NAMESPACE_R1_05: uuid.UUID = uuid.UUID("7db4c14c-46af-5b81-a577-b220010a624c")


def namespace_r1_05() -> uuid.UUID:
    """Devuelve el namespace canónico R1-05 (NK1.10).

    Se expone como función para que los consumidores no dependan de un global
    mutable: el valor es **siempre** el mismo objeto constante.
    """
    return NAMESPACE_R1_05


def commit_event_id(campaña_id: str, turno_tx_id: str) -> str:
    """`id` determinista del evento de commit de una unidad (NK1.10).

    ```
    commit_event_id := uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex
    ```

    Función pura de `(campaña_id, turno_tx_id)`; **nunca** `uuid4()`. La misma
    fórmula vale para toda clase de unidad.
    """
    return uuid.uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:commit").hex


def manifest_bootstrap_id(campaña_id: str, turno_tx_id: str) -> str:
    """`id` determinista del manifest de bootstrap (NK1.10).

    ```
    manifest_bootstrap_id := uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:manifest").hex
    ```

    Sólo para el caso `M` ausente (bootstrap); si `M` existe, su `id` **no** cambia
    de unidad en unidad (NK9.5).
    """
    return uuid.uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:manifest").hex


def batch_id(campaña_id: str, turno_tx_id: str, response_identity: str) -> str:
    """`id` determinista del lote de tool calls de una respuesta del LLM (NK4.7-ter).

    ```
    batch_id := uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:batch:{response_identity}").hex
    ```
    """
    return uuid.uuid5(NAMESPACE_R1_05, f"{campaña_id}:{turno_tx_id}:batch:{response_identity}").hex


def invocation_id(turno_tx_id: str, batch_id: str, ordinal: int) -> str:
    """`id` determinista de una invocación dentro de un lote (NK4.7-ter).

    ```
    invocation_id := uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}").hex
    ```

    **No** depende de que el modelo haya provisto `id`: es función pura de
    `(turno_tx_id, batch_id, ordinal)`. `model_tool_call_id` es información
    adicional, no la identidad primaria.
    """
    return uuid.uuid5(NAMESPACE_R1_05, f"{turno_tx_id}:{batch_id}:{ordinal}").hex
