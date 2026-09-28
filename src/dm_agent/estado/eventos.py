"""Registro append-only de eventos auditables por campaña (F3.4).

Cada campaña tiene un `eventos.jsonl` bajo su carpeta de storage. Cada línea es
un `dm_agent.esquemas.evento.Evento` (pydantic) serializado a JSON.

    storage/
    └── campañas/
        └── <campaña_id>/
            └── eventos.jsonl

Nota (F3.5): existen dos `Evento` en el proyecto —el dataclass de runtime
`dm_agent.nucleo.eventos.Evento` y este persistible `dm_agent.esquemas.evento.
Evento`—. F3.4 usa el persistible para `eventos.jsonl`. La unificación
runtime/persistible queda pendiente para F3.5.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from dm_agent.esquemas.evento import Evento
from dm_agent.estado.io import _append_linea_duradera, _reescribir_contenido


class RegistroEventosNoReparable(Exception):
    """El log no puede leerse para sanear su cola: no se escribe sobre él."""


class EventoDivergente(Exception):
    """Un `id` de evento ya registrado aparece con un contenido distinto.

    El log es append-only e inmutable (I-6): no se duplica, no se reescribe y no
    se finge que el evento viejo narra el estado nuevo.
    """


_SUBDIR_CAMPAÑAS = "campañas"
_FICHERO_EVENTOS = "eventos.jsonl"


class RegistroEventosEstado:
    def __init__(self, raiz_storage: Path | str) -> None:
        self.raiz = Path(raiz_storage)

    def ruta_eventos(self, campaña_id: str) -> Path:
        return self.raiz / _SUBDIR_CAMPAÑAS / campaña_id / _FICHERO_EVENTOS

    def registrar(self, campaña_id: str, evento: Evento) -> Path:
        """Append de una línea de evento, con `flush` + `fsync` (R0-03).

        No deduplica: la deduplicación por `evento.id` la aplica
        `GestorTransiciones` usando `contiene_id`.
        """
        ruta = self.ruta_eventos(campaña_id)
        _append_linea_duradera(ruta, evento.model_dump_json())
        return ruta

    def bytes_de_evento(self, evento: Evento) -> bytes:
        """Bytes **canónicos** de un evento (renderer del dueño real `E`).

        Es exactamente el renderer de `registrar`: `evento.model_dump_json() + "\n"`
        codificado en UTF-8. El productor W6 sella **estos** bytes antes del efecto.
        """
        return (evento.model_dump_json() + "\n").encode("utf-8")

    def escribir_bytes_evento(
        self, campaña_id: str, evento: Evento, datos: bytes
    ) -> tuple[Path, bool]:
        """Añade a `E` **exactamente** `datos`, con deduplicación por `id` (W6).

        - `id` ausente ⇒ append durable de `datos` (los bytes sellados) ⇒ `(ruta, True)`;
        - `id` presente con el MISMO contenido ⇒ **no** escribe ⇒ `(ruta, False)`;
        - `id` presente con OTRO contenido ⇒ `EventoDivergente` (append-only, I-6).

        La comparación es por contenido semántico (`model_dump_json`): el mismo `id` con
        payload distinto **nunca** se corrige ni se duplica (fail-closed).
        """
        ruta = self.ruta_eventos(campaña_id)
        previo = self.buscar_por_id(campaña_id, evento.id)
        if previo is not None:
            if previo.model_dump_json() == evento.model_dump_json():
                return ruta, False
            raise EventoDivergente(
                f"el evento {evento.id!r} ya está en {ruta} con otro contenido; no se duplica "
                "ni se corrige el log (append-only, I-6). Revisión manual del evento en conflicto"
            )
        _append_linea_duradera(ruta, datos.decode("utf-8"))
        return ruta, True

    def contiene_id(self, campaña_id: str, evento_id: str) -> bool:
        """¿Está ya `evento_id` en el log de la campaña? (I-5, anti-duplicado).

        Lee solo el campo `id` de cada línea y tolera líneas corruptas (una
        escritura interrumpida no debe cegar la reparación). No cambia el
        formato persistido.
        """
        return any(crudo.get("id") == evento_id for crudo in self._lineas_crudas(campaña_id))

    def _lineas_crudas(self, campaña_id: str) -> list[dict[str, object]]:
        """Objetos JSON de las líneas legibles del log (las ilegibles se omiten).

        Una escritura interrumpida puede dejar una línea a medias; `contiene_id`
        y `buscar_por_id` no deben cegar la reparación por eso. La tolerancia es
        solo de lectura: `listar` sigue siendo estricto.
        """
        ruta = self.ruta_eventos(campaña_id)
        if not ruta.is_file():
            return []
        crudos: list[dict[str, object]] = []
        with ruta.open(encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if not linea:
                    continue
                try:
                    crudo = json.loads(linea)
                except json.JSONDecodeError:
                    continue
                if isinstance(crudo, dict):
                    crudos.append(crudo)
        return crudos

    def buscar_por_id(self, campaña_id: str, evento_id: str) -> Evento | None:
        """Evento ya registrado con `evento_id`, o `None`.

        `contiene_id` responde "está"; esto responde "es el mismo evento". La
        deduplicación por `id` (I-5) solo puede omitir una escritura cuando el
        contenido coincide: un `id` repetido con payload distinto es un problema
        de auditoría, no un duplicado.
        """
        for crudo in self._lineas_crudas(campaña_id):
            if crudo.get("id") == evento_id:
                return Evento.model_validate(crudo)
        return None

    def afirmar_evento(self, campaña_id: str, evento: Evento) -> bool:
        """Garantiza que `evento` está en el log; devuelve True si lo escribió.

        Es la primitiva de deduplicación que usa `GestorTransiciones` (en la vía
        normal y en `reparar`):
        - `id` ausente ⇒ append ⇒ `True`;
        - `id` presente con el mismo contenido ⇒ no escribe ⇒ `False`;
        - `id` presente con otro contenido ⇒ `EventoDivergente` (nunca se
          sobreescribe ni se conserva un evento que ya no narra el estado).
        """
        previo = self.buscar_por_id(campaña_id, evento.id)
        if previo is None:
            self.registrar(campaña_id, evento)
            return True
        if previo.model_dump_json() != evento.model_dump_json():
            raise EventoDivergente(
                f"el evento {evento.id!r} ya está en {self.ruta_eventos(campaña_id)} con "
                "otro contenido; no se duplica ni se corrige el log (append-only, I-6). "
                "Revisión manual del evento en conflicto"
            )
        return False

    def assert_no_divergentes(self, campaña_id: str, eventos: Sequence[Evento]) -> None:
        """Ninguno de los `eventos` puede tener un `id` ya registrado con otro contenido.

        Es la comprobación que `GestorTransiciones` aplica en el paso 1, antes de
        la primera escritura: descubrir la divergencia a mitad del commit dejaría
        un evento escrito y otro no. Se informa del primero del commit, no del
        primero que se encuentre al iterar.
        """
        conflictos = [ev for ev in eventos if self._divergente(campaña_id, ev)]
        if conflictos:
            ev = conflictos[0]
            raise EventoDivergente(
                f"el evento {ev.id!r} ya está registrado en {self.ruta_eventos(campaña_id)} "
                "con otro contenido; el log es append-only (I-6): no se duplica ni se "
                "reescribe. Revisión manual del evento en conflicto"
            )

    def _divergente(self, campaña_id: str, evento: Evento) -> bool:
        """¿El `id` de `evento` está en el log con un payload distinto?"""
        previo = self.buscar_por_id(campaña_id, evento.id)
        return previo is not None and previo.model_dump_json() != evento.model_dump_json()

    def sanear_cola(self, campaña_id: str) -> str | None:
        """Termina o retira una última línea sin `\\n` (escritura interrumpida).

        El escritor del log es único y monoproceso (§11 R9), así que una cola sin
        salto de línea es siempre producto de un `append` propio interrumpido a
        mitad de escritura. Es la única excepción a "el log no se toca": no
        reescribe ni borra ningún evento **completo** (I-6), solo resuelve el
        fragmento de una escritura que nunca completó.

        - El fragmento decodifica como evento ⇒ estaba completo y solo perdió el
          `\\n`: se añade el salto (el evento se conserva).
        - No decodifica ⇒ es un fragmento de una escritura parcial, nunca un
          evento registrado: se retira, o el replay de `reparar` concatenaría
          sobre él y dejaría `eventos.jsonl` ilegible para siempre.

        Devuelve el fragmento retirado, `"completada"` si se añadió el salto, o
        `None` si la cola estaba sana. Solo actúa sobre la última línea: la
        corrupción intermedia está fuera del modelo de fallo S1 y no se toca.
        """
        ruta = self.ruta_eventos(campaña_id)
        if not ruta.is_file():
            return None
        try:
            contenido = ruta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise RegistroEventosNoReparable(
                f"no se puede leer {ruta} para sanear su cola antes de reparar ({e}); "
                "no se escribe nada sobre un log ilegible: revisión manual"
            ) from e
        if not contenido or contenido.endswith("\n"):
            return None
        fragmento = contenido.rsplit("\n", 1)[-1]
        try:
            Evento.model_validate_json(fragmento)
        except ValidationError:
            _reescribir_contenido(ruta, contenido[: len(contenido) - len(fragmento)])
            return fragmento
        _reescribir_contenido(ruta, contenido + "\n")
        return "completada"

    def listar(self, campaña_id: str) -> list[Evento]:
        ruta = self.ruta_eventos(campaña_id)
        if not ruta.is_file():
            return []
        eventos: list[Evento] = []
        with ruta.open(encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if not linea:
                    continue
                eventos.append(Evento.model_validate(json.loads(linea)))
        return eventos
