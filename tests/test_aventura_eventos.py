"""R1-03 §11 — banco de los constructores del evento de aventura (capa `esquemas`).

Segundo de los tres bancos de R1-03 (SPEC §11.0): invoca la capa que construye el
evento, `src/dm_agent/esquemas/aventura.py`, no al mutador ni a las tools. Entra en
el árbol en rojo **antes** de que existan los dos constructores y las dos constantes
de tipo: su rojo es un `ImportError` de **nombres ausentes** desde un módulo que ya
existe, no un fallo de colección (SPEC §13.1 paso 1c).

Dos casos, sin `parametrize`, imports a nivel de módulo:

* **T-A-11** — vocabulario de tipos por derivación: el conjunto de tipos `aventura_*`
  que producen los dos constructores es exactamente los dos tipos del contrato, y el
  `datos` de `aventura_estado_cambiado` son `desde`/`hacia` **y nada más**.
* **T-A-20** — el `id` del evento es pasable y por tanto memorable: con `id="ev-1"`
  los dos constructores lo devuelven, dos llamadas sin `id=` dan ids distintos, y sin
  pasar `id` el identificador sigue viniendo de `crear_evento` (`uuid4().hex`).

Negro de T-A-20 (el único con dientes): un constructor que descarte o trague el
`id=` recibido. No hay experimento sobre `reparar`: T-A-20 no la invoca.
"""

from __future__ import annotations

import uuid

from dm_agent.esquemas.aventura import (
    TIPO_EVENTO_AVENTURA_CREADA,
    TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO,
    evento_aventura_creada,
    evento_aventura_estado_cambiado,
)
from dm_agent.esquemas.evento import Evento


def test_t_a_11_vocabulario_de_tipos() -> None:
    """T-A-11 — el vocabulario `aventura_*` se aserta por derivación, no por literal.

    El conjunto de tipos que **producen** los dos constructores es exactamente el de
    las dos constantes del contrato: añadir un tercer tipo (o una variante de payload
    en una tool) deja de casar con este `==`. Y el `datos` de
    `aventura_estado_cambiado` se compara por igualdad exacta de diccionario, no por
    «contiene»: una clave añadida (p. ej. `aventura_id`) es un rojo.
    """
    creada = evento_aventura_creada("La cueva del cristal", "borrador")
    cambio = evento_aventura_estado_cambiado("activa", "pausada")

    tipos_producidos = {creada.tipo, cambio.tipo}
    assert tipos_producidos == {
        TIPO_EVENTO_AVENTURA_CREADA,
        TIPO_EVENTO_AVENTURA_ESTADO_CAMBIADO,
    }
    assert creada.tipo == "aventura_creada"
    assert cambio.tipo == "aventura_estado_cambiado"

    # `datos` exacto: `desde`/`hacia`, y nada más (comparación por `==`, no «contiene»).
    assert cambio.datos == {"desde": "activa", "hacia": "pausada"}


def test_t_a_20_el_id_del_evento_es_pasable() -> None:
    """T-A-20 — el `id` es pasable y por tanto memorable.

    Con `id="ev-1"` los dos constructores devuelven un `Evento` con ese id (es el
    parámetro que necesita la dedupe por `contiene_id`). Sin `id=`, dos llamadas dan
    ids distintos, y cada id sigue siendo un hex de 32 caracteres: el identificador
    viene de `crear_evento` (`uuid4().hex`), no del constructor. El único negro con
    dientes es «`id=` ignorado»: si el constructor descarta o traga el id recibido,
    el primer aserto falla.
    """
    creada = evento_aventura_creada("La cueva del cristal", "borrador", id="ev-1")
    cambio = evento_aventura_estado_cambiado("activa", "pausada", id="ev-1")

    assert isinstance(creada, Evento)
    assert creada.id == "ev-1"
    assert isinstance(cambio, Evento)
    assert cambio.id == "ev-1"

    # Sin `id=`: dos llamadas dan ids distintos…
    sin_id_a = evento_aventura_creada("La cueva del cristal", "borrador")
    sin_id_b = evento_aventura_estado_cambiado("activa", "pausada")
    assert sin_id_a.id != sin_id_b.id

    # …y el id sigue viniendo de `crear_evento` (`uuid4().hex`): hex de 32 caracteres.
    for evento in (sin_id_a, sin_id_b):
        uuid.UUID(evento.id)
        assert len(evento.id) == 32
