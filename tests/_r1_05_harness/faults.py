"""Inyección determinista de fallo por **excepción** (W0b → W2a).

El modelo de fallo del repo (R0-03 S1) sólo se probaba por ``monkeypatch`` de un
paso concreto; el kernel R1-05 necesita, además, demostrar el **orden** de las
operaciones de durabilidad y el efecto físico de fallar en cada frontera. Este
módulo es el helper reutilizable para el modelo «excepción entre pasos» que el PLAN
W0b difirió a W2a (su primer consumidor real: ``estado/io.py``).

Dos familias, deliberadamente separadas:

- **``espia_orden`` / ``EspiaOperaciones``**: registra el orden observable de las
  operaciones de durabilidad (``open``/``write``/``fsync``/``link``/``replace``/
  ``unlink``) **sin** mutar la semántica productiva. Es lo que permite asertar
  ``write < file-sync < publish < dir-sync`` en vez de un ``assert fsync.called``.
- **``fallar_en`` / ``FalloInyectado``**: hace que la n-ésima llamada a una
  operación concreta lance una excepción, para ejercitar el cleanup y el estado
  físico «antes/después» de cada frontera.

**Sin ``subprocess``** (I-3): el crash testing con procesos reales vive en
``scripts/r1_05/crash_harness.py``. Aquí sólo se modela el fallo **in-process**
(la evidencia de orden y de cleanup cooperativo). La evidencia de estado físico
tras una terminación abrupta la produce el crash harness, no estos helpers.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any
from unittest import mock

#: Puntos de fallo nominales de las primitivas durables (orden de llamada del
#: kernel NK14). No es una enumeración cerrada del producto: es el vocabulario del
#: helper. Cada string es el nombre del atributo de ``os`` que el espía intercepta.
PUNTOS_OS: tuple[str, ...] = ("open", "write", "fsync", "link", "replace", "unlink", "close")


class FalloInyectado(Exception):
    """Excepción lanzada por ``fallar_en`` para simular un fallo en una frontera.

    Se distingue de un ``OSError`` real para que un test pueda asertar con
    precisión que el fallo **es** el inyectado (y no uno del filesystem), y para que
    los error-paths productivos (que capturan ``FileNotFoundError``, p. ej.) no lo
    absorban por accidente.
    """


class EspiaOperaciones:
    """Registro del **orden** de las operaciones de filesystem, sin mutar semántica.

    Envuelve las funciones de ``os`` indicadas en ``puntos`` y anota cada llamada
    (nombre) en ``registro`` **antes** de delegar en la función real. La
    observación no cambia el comportamiento: el wrapper delega siempre.
    """

    def __init__(self, puntos: Sequence[str] = PUNTOS_OS) -> None:
        self.puntos = tuple(puntos)
        #: Nombres de operación en orden de llamada.
        self.registro: list[str] = []
        #: Rutas concretas por operación (para discriminar fichero vs directorio).
        self.rutas: list[tuple[str, Any]] = []
        self._parches: list[Any] = []

    def __enter__(self) -> EspiaOperaciones:
        for punto in self.puntos:
            parche = self._parchear(punto)
            parche.start()
            self._parches.append(parche)
        return self

    def __exit__(self, *exc: object) -> None:
        for parche in reversed(self._parches):
            parche.stop()
        self._parches.clear()

    def _parchear(self, punto: str) -> Any:
        real = getattr(os, punto)
        registro = self.registro
        rutas = self.rutas

        def envoltorio(*args: Any, **kwargs: Any) -> Any:
            registro.append(punto)
            rutas.append((punto, args[0] if args else None))
            return real(*args, **kwargs)

        return mock.patch.object(os, punto, envoltorio)


@contextmanager
def espia_orden(puntos: Sequence[str] = PUNTOS_OS) -> Iterator[EspiaOperaciones]:
    """Context manager que espía el orden de las operaciones de ``os``.

    Uso::

        with espia_orden() as espia:
            actualizar_pending_atomico_durable(ruta, "hola")
        assert "fsync" in espia.registro

    ``fsync`` aparece dos veces en las primitivas de publicación (fichero y
    directorio); para discriminar cuál es cuál, ``rutas`` lleva la ruta/descriptor
    del primer argumento de cada llamada: el ``fsync`` de fichero recibe un ``int``
    (fd) y el de directorio también recibe un ``int``, así que el test discrimina
    por **posición** en ``registro`` respecto a ``link``/``replace``, no por
    argumento.
    """
    with EspiaOperaciones(puntos) as espia:
        yield espia


@contextmanager
def fallar_en(
    operacion: str,
    *,
    ocurrencia: int = 1,
    excepcion: type[BaseException] = FalloInyectado,
) -> Iterator[list[str]]:
    """Hace fallar la ``ocurrencia``-ésima llamada a ``os.<operacion>``.

    ``ocurrencia`` es 1-based. Antes de fallar, registra los nombres de operación
    llamados en una lista que se cede al contexto (``[punto, …]``), de modo que un
    test pueda asertar **en qué orden** se llegó hasta la frontera que falla.

    ``excepcion`` permite simular un fallo del filesystem (``OSError``) en vez del
    ``FalloInyectado`` por defecto: el error-path productivo que captura
    ``OSError`` (p. ej. el cleanup del ``.tmp``) sólo se ejercita con un ``OSError``
    real. Las operaciones posteriores a la que falla no se ejecutan (el error-path
    productivo decide qué cleanup corre).
    """
    llamadas: list[str] = []
    contador = {"n": 0}
    real = getattr(os, operacion)

    def envoltorio(*args: Any, **kwargs: Any) -> Any:
        llamadas.append(operacion)
        contador["n"] += 1
        if contador["n"] == ocurrencia:
            raise excepcion(f"fallo inyectado en os.{operacion} (ocurrencia {ocurrencia})")
        return real(*args, **kwargs)

    with mock.patch.object(os, operacion, envoltorio):
        yield llamadas
