"""Barrera de streaming: retiene texto solo mientras hay ambigüedad de `tool_calls`.

Con tools expuestas el texto de una ronda no se puede entregar a ciegas: puede ser una
pseudo-call o preceder a una `tool_call` real. La barrera retiene el texto hasta que
(a) se vea un fragmento de `tool_call` (la ronda es de herramientas: se retiene entera),
(b) el texto acumulado sea claramente narrativo (suficiente longitud, sin forma de
pseudo-call) y entonces vuelca el buffer y emite en vivo el resto de deltas, o
(c) termine el flujo (el llamador decide con la respuesta completa).
"""

from __future__ import annotations

import re
from collections.abc import Callable

UMBRAL_NARRACION_CHARS = 60
_INICIO_SOSPECHOSO = ("[", "{", "<", "`")
_PATRON_LLAMADA_FUNCION = re.compile(r"\b[a-z]+_[a-z_]+\s*\(")


class BarreraStream:
    def __init__(self, *, en_vivo: bool, es_pseudo_call: Callable[[str], bool]) -> None:
        self._es_pseudo_call = es_pseudo_call
        self.en_vivo = en_vivo
        self.emitido = False
        self.bloqueada = False
        self._buffer: list[str] = []

    @property
    def chunks_retenidos(self) -> list[str]:
        return list(self._buffer)

    def bloquear(self) -> None:
        """Se vio un fragmento de `tool_call`: la ronda es de herramientas."""
        if not self.en_vivo:
            self.bloqueada = True

    def texto(self, delta: str) -> str:
        """Devuelve el texto a emitir ahora (`""` si se retiene)."""
        if not delta:
            return ""
        if self.en_vivo:
            self.emitido = True
            return delta
        self._buffer.append(delta)
        if self.bloqueada:
            return ""
        acumulado = "".join(self._buffer)
        if self._es_narracion_segura(acumulado):
            self.en_vivo = True
            self.emitido = True
            self._buffer.clear()
            return acumulado
        return ""

    def _es_narracion_segura(self, acumulado: str) -> bool:
        if len(acumulado) < UMBRAL_NARRACION_CHARS:
            return False
        if acumulado.lstrip().startswith(_INICIO_SOSPECHOSO):
            return False
        if _PATRON_LLAMADA_FUNCION.search(acumulado):
            return False
        return not self._es_pseudo_call(acumulado)
