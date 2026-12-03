"""Barrera de streaming: retiene texto solo mientras hay ambigüedad de `tool_calls`.

Con tools expuestas el texto de una ronda no se puede entregar a ciegas: puede ser una
pseudo-call o preceder a una `tool_call` real. La barrera retiene el texto hasta que
(a) se vea un fragmento de `tool_call` (la ronda es de herramientas: se retiene entera),
(b) el texto acumulado sea claramente narrativo (suficiente longitud, sin forma de
pseudo-call) y entonces vuelca el buffer y emite en vivo el resto de deltas, o
(c) termine el flujo (el llamador pide `cierre()` con la respuesta completa).

Una ronda con `tool_calls` puede haber volcado ya su preámbulo en vivo; si la ronda
siguiente (reintento o narración posterior a las tools) lo repite, el prefijo repetido se
suprime comparando con los textos `previos` ya emitidos en el turno (DM-18c).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

UMBRAL_NARRACION_CHARS = 60
_INICIO_SOSPECHOSO = ("[", "{", "<", "`")
_PATRON_LLAMADA_FUNCION = re.compile(r"\b[a-z]+_[a-z_]+\s*\(")


class BarreraStream:
    def __init__(
        self,
        *,
        en_vivo: bool,
        es_pseudo_call: Callable[[str], bool],
        previos: Sequence[str] = (),
    ) -> None:
        self._es_pseudo_call = es_pseudo_call
        self.en_vivo = en_vivo
        self.emitido = False
        self.bloqueada = False
        self._buffer: list[str] = []
        self._previos = [p.strip() for p in previos if p and p.strip()]
        self._crudo: list[str] = []
        self._decidido = not self._previos
        self._emitidos: list[str] = []

    @property
    def chunks_retenidos(self) -> list[str]:
        return list(self._buffer)

    @property
    def texto_emitido(self) -> str:
        return "".join(self._emitidos)

    def bloquear(self) -> None:
        """Se vio un fragmento de `tool_call`: la ronda es de herramientas."""
        if not self.en_vivo:
            self.bloqueada = True

    def texto(self, delta: str) -> str:
        """Devuelve el texto a emitir ahora (`""` si se retiene)."""
        if not delta:
            return ""
        if self._decidido:
            return self._registrar(self._procesar(delta))
        self._crudo.append(delta)
        visto = "".join(self._crudo).lstrip()
        if not visto:
            return ""
        repetido = max((p for p in self._previos if visto.startswith(p)), key=len, default=None)
        if repetido is not None:
            self._decidido = True
            resto = visto[len(repetido) :]
            return self._registrar(self._procesar(resto)) if resto else ""
        if any(p.startswith(visto) for p in self._previos):
            return ""
        self._decidido = True
        return self._registrar(self._procesar("".join(self._crudo)))

    def cierre(self, contenido: str = "") -> list[str]:
        """Chunks pendientes al terminar la ronda (`[]` si ya salieron o era repetición)."""
        if self.emitido:
            return []
        if not self._decidido and self._crudo:
            return []
        pendientes = list(self._buffer) or ([contenido] if contenido and not self._crudo else [])
        for chunk in pendientes:
            self._registrar(chunk)
        return pendientes

    def _registrar(self, texto: str) -> str:
        if texto:
            self._emitidos.append(texto)
            self.emitido = True
        return texto

    def _procesar(self, delta: str) -> str:
        if self.en_vivo:
            return delta
        self._buffer.append(delta)
        if self.bloqueada:
            return ""
        acumulado = "".join(self._buffer)
        if self._es_narracion_segura(acumulado):
            self.en_vivo = True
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
