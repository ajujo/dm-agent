"""GestorCombateNarrativo: persistencia de combates narrativos mínimos (F5.1).

    storage/
    └── campañas/
        └── <campaña_id>/
            └── combates/
                ├── <combate_id>.json
                └── activo.json

Decisión: `activo.json` guarda solo una **referencia** (`{"combate_id": ...}`),
no el combate completo. Así solo hay un sitio que escribir por mutación (el
fichero `<combate_id>.json`); `activo.json` nunca puede quedar desincronizado
con el contenido real del combate. Solo puede haber una referencia activa por
campaña: escribirla reemplaza la anterior.
"""

from __future__ import annotations

import json
from pathlib import Path

from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.estado.io import _escribir_json_atomico

_SUBDIR_CAMPAÑAS = "campañas"
_SUBDIR_COMBATES = "combates"
_FICHERO_ACTIVO = "activo.json"


def texto_combate_persistido(combate: CombateNarrativo) -> str:
    """Texto canónico de un combate en disco.

    Un solo serializador para todas las rutas de escritura: es lo que valida y
    huella `GestorTransiciones` y lo que escribe `GestorCombateNarrativo`. Si
    divergiera, la huella del pendiente jamás coincidiría con el disco y
    `reparar` descartaría transiciones que sí se comitó (evento perdido).
    """
    return json.dumps(combate.model_dump(mode="json"), indent=2)


class ErrorCombate(Exception):
    """Base de los errores de persistencia de combate."""


class ErrorCombateNoEncontrado(ErrorCombate):
    """No existe el combate solicitado."""


class GestorCombateNarrativo:
    def __init__(self, raiz_storage: Path | str) -> None:
        self.raiz = Path(raiz_storage)

    # -- Rutas -------------------------------------------------------------

    def _dir_combates(self, campaña_id: str) -> Path:
        return self.raiz / _SUBDIR_CAMPAÑAS / campaña_id / _SUBDIR_COMBATES

    def _ruta_combate(self, campaña_id: str, combate_id: str) -> Path:
        return self._dir_combates(campaña_id) / f"{combate_id}.json"

    def _ruta_activo(self, campaña_id: str) -> Path:
        return self._dir_combates(campaña_id) / _FICHERO_ACTIVO

    # -- Consultas de referencia (para `GestorTransiciones.reparar`) ----------

    def ruta_activo(self, campaña_id: str) -> Path:
        """Ruta del fichero de referencia `activo.json` de la campaña."""
        return self._ruta_activo(campaña_id)

    def ruta_combate(self, campaña_id: str, combate_id: str) -> Path:
        """Ruta del fichero de un combate concreto."""
        return self._ruta_combate(campaña_id, combate_id)

    def guardar_por_texto(self, campaña_id: str, combate_id: str, texto: str) -> None:
        """Único punto de escritura de `combates/<id>.json` (atmico, fsync).

        `GestorTransiciones` valida y huella un texto y necesita que **ese mismo
        texto** (byte a byte) sea el que quede en disco: si cada ruta serializara
        por su cuenta, la huella del pendiente no coincidiría y `reparar`
        descartaría transiciones sanas. Por eso `guardar` delega aquí también.
        """
        _escribir_json_atomico(self._ruta_combate(campaña_id, combate_id), texto)

    def existe(self, campaña_id: str, combate_id: str) -> bool:
        """¿Existe el fichero de este combate en disco?"""
        return self._ruta_combate(campaña_id, combate_id).is_file()

    def combate_activo_id(self, campaña_id: str) -> str | None:
        """`combate_id` referenciado por `activo.json`, o `None`.

        Lee solo la referencia (no carga el combate): es lo que necesita la
        reparación para replicar la condición de `combate.terminar`.
        """
        ruta = self._ruta_activo(campaña_id)
        if not ruta.is_file():
            return None
        try:
            crudo = json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        combate_id = crudo.get("combate_id") if isinstance(crudo, dict) else None
        return combate_id if isinstance(combate_id, str) and combate_id else None

    # -- Combates ------------------------------------------------------------

    def guardar(self, combate: CombateNarrativo) -> CombateNarrativo:
        self.guardar_por_texto(combate.campaña_id, combate.id, texto_combate_persistido(combate))
        return combate

    def cargar(self, campaña_id: str, combate_id: str) -> CombateNarrativo:
        ruta = self._ruta_combate(campaña_id, combate_id)
        if not ruta.is_file():
            raise ErrorCombateNoEncontrado(f"no existe combate {combate_id!r} en {campaña_id!r}")
        return CombateNarrativo.model_validate(json.loads(ruta.read_text(encoding="utf-8")))

    def listar(self, campaña_id: str) -> list[CombateNarrativo]:
        dir_combates = self._dir_combates(campaña_id)
        if not dir_combates.is_dir():
            return []
        combates = []
        for ruta in sorted(dir_combates.glob("*.json")):
            if ruta.name == _FICHERO_ACTIVO:
                continue
            combates.append(
                CombateNarrativo.model_validate(json.loads(ruta.read_text(encoding="utf-8")))
            )
        return combates

    # -- Combate activo (referencia, F5.1: uno por campaña) -------------------

    def marcar_activo(self, combate: CombateNarrativo) -> None:
        self.marcar_activo_por_id(combate.campaña_id, combate.id)

    def marcar_activo_por_id(self, campaña_id: str, combate_id: str) -> None:
        """Escribe la referencia de combate activo por `combate_id`."""
        _escribir_json_atomico(
            self._ruta_activo(campaña_id), json.dumps({"combate_id": combate_id}, indent=2)
        )

    def limpiar_activo(self, campaña_id: str) -> None:
        self._ruta_activo(campaña_id).unlink(missing_ok=True)

    def cargar_activo(self, campaña_id: str) -> CombateNarrativo | None:
        ruta = self._ruta_activo(campaña_id)
        if not ruta.is_file():
            return None
        combate_id = json.loads(ruta.read_text(encoding="utf-8")).get("combate_id")
        if not combate_id:
            return None
        try:
            return self.cargar(campaña_id, combate_id)
        except ErrorCombateNoEncontrado:
            return None
