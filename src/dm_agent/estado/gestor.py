"""GestorEstado: persistencia JSON de `Ficha` y `EstadoPartida` (F3.2).

Guarda y carga los esquemas de F3.1 con escritura atómica y snapshots
opcionales. NO incluye todavía tools de ficha/HP/XP, combate, inventario rico,
mundo, misiones, RAG ni memoria narrativa: solo persistencia de los esquemas.

Estructura en disco:

    <storage>/
    └── campañas/
        └── <campaña_id>/
            ├── estado_partida.json
            ├── fichas/
            │   └── <personaje_id>.json
            └── snapshots/
                ├── estado_partida_<ts>.json
                └── ficha_<personaje_id>_<ts>.json
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ValidationError

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.io import _escribir_json_atomico

if TYPE_CHECKING:  # solo tipos: `estado.transicion` importa este módulo
    from dm_agent.estado.transicion import GestorTransiciones

_SUBDIR_CAMPAÑAS = "campañas"
_FICHERO_ESTADO = "estado_partida.json"
_SUBDIR_FICHAS = "fichas"
_SUBDIR_SNAPSHOTS = "snapshots"

#: Qué estado autoritativo escribe cada via de `GestorTransiciones.guardar_estado`.
#: Se duplican aqui los literales de `estado.transicion` (con el mismo valor) para
#: no importar el modulo: ese modulo importa este, y un import de vuelta en tiempo
#: de ejecucion cerraria un ciclo.
_ESCRITOR_FICHA = "fichas"
_ESCRITOR_ESTADO = "estado_partida"


def _texto_de(modelo: BaseModel) -> str:
    """Texto exacto que se persiste de un estado de `GestorEstado`.

    Un solo serializador para todas las rutas de escritura (`guardar_ficha`, su
    delegacion en `GestorTransiciones` y la reparacion): es lo que el conmutador
    valida y huella y lo que queda en disco. Si divergiera, la huella del
    pendiente nunca coincidiria y `reparar` descartaria transiciones sanas.
    `Ficha` y `EstadoPartida` se escriben con `indent=2` desde F3.2; cambiarlo
    aqui cambiaria el formato persistido (prohibido por R0-03).
    """
    return modelo.model_dump_json(indent=2)


class ErrorEstado(Exception):
    """Base de los errores de persistencia de estado."""


class ErrorEstadoNoEncontrado(ErrorEstado):
    """No existe el fichero/campaña/ficha solicitado."""


class ErrorEstadoInvalido(ErrorEstado):
    """El contenido en disco no es JSON válido o no cumple el esquema."""


def _timestamp_archivo() -> str:
    # UTC y seguro para nombre de fichero (sin ':').
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")


def _cargar_modelo(ruta: Path, modelo: type[BaseModel]) -> BaseModel:
    if not ruta.is_file():
        raise ErrorEstadoNoEncontrado(f"no existe: {ruta}")
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErrorEstadoInvalido(f"JSON inválido en {ruta}: {e}") from e
    try:
        return modelo.model_validate(crudo)
    except ValidationError as e:
        raise ErrorEstadoInvalido(f"esquema inválido en {ruta}: {e}") from e


class GestorEstado:
    def __init__(
        self,
        raiz_storage: Path | str,
        snapshots: bool = False,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.raiz = Path(raiz_storage)
        self.snapshots = snapshots
        # Escritor autorizado de los estados de esta raiz. Se inyecta (y no se
        # construye aqui) para no cerrar un ciclo de import: el conmutador recibe
        # este gestor en su propio constructor.
        self.transiciones = transiciones

    def cablear(self, transiciones: GestorTransiciones) -> None:
        """Declara el conmutador como unico escritor con transicion de la raiz.

        `nucleo/bucle.py` construye `GestorEstado` y luego `GestorTransiciones`
        (que lo recibe), y llama aqui para cerrar el ciclo.
        """
        self.transiciones = transiciones

    def ruta_estado_partida(self, campaña_id: str) -> Path:
        return self._ruta_estado(campaña_id)

    # -- Rutas -----------------------------------------------------------------

    def ruta_campaña(self, campaña_id: str) -> Path:
        return self.raiz / _SUBDIR_CAMPAÑAS / campaña_id

    def _ruta_estado(self, campaña_id: str) -> Path:
        return self.ruta_campaña(campaña_id) / _FICHERO_ESTADO

    def _ruta_ficha(self, campaña_id: str, personaje_id: str) -> Path:
        return self.ruta_campaña(campaña_id) / _SUBDIR_FICHAS / f"{personaje_id}.json"

    def existe_campaña(self, campaña_id: str) -> bool:
        return self.ruta_campaña(campaña_id).is_dir()

    def crear_campaña_si_no_existe(self, campaña_id: str) -> Path:
        ruta = self.ruta_campaña(campaña_id)
        (ruta / _SUBDIR_FICHAS).mkdir(parents=True, exist_ok=True)
        return ruta

    # -- Snapshots -------------------------------------------------------------

    def _snapshot_si_procede(self, campaña_id: str, destino: Path, nombre_base: str) -> Path | None:
        if not self.snapshots or not destino.exists():
            return None
        snap_dir = self.ruta_campaña(campaña_id) / _SUBDIR_SNAPSHOTS
        snap_dir.mkdir(parents=True, exist_ok=True)
        snap = snap_dir / f"{nombre_base}_{_timestamp_archivo()}.json"
        snap.write_bytes(destino.read_bytes())
        return snap

    # -- Escritores autorizados ------------------------------------------------

    def escribir_ficha_por_texto(self, campaña_id: str, personaje_id: str, texto: str) -> Path:
        """Unico punto de escritura de `fichas/<id>.json` (atomico, fsync).

        `GestorTransiciones` valida y huella un texto y necesita que **ese mismo
        texto** (byte a byte) sea el que quede en disco: si cada ruta serializara
        por su cuenta, la huella del pendiente no coincidiria y `reparar`
        descartaria transiciones sanas. Por eso `guardar_ficha` delega aqui.

        Tambien es el destino del snapshot: el snapshot se toma del fichero que
        habia antes de reemplazarlo, no del texto nuevo.
        """
        destino = self._ruta_ficha(campaña_id, personaje_id)
        destino.parent.mkdir(parents=True, exist_ok=True)
        self._snapshot_si_procede(campaña_id, destino, f"ficha_{personaje_id}")
        _escribir_json_atomico(destino, texto)
        return destino

    def escribir_estado_partida_por_texto(self, campaña_id: str, texto: str) -> Path:
        """Unico punto de escritura de `estado_partida.json` (atomico, fsync)."""
        destino = self._ruta_estado(campaña_id)
        destino.parent.mkdir(parents=True, exist_ok=True)
        self._snapshot_si_procede(campaña_id, destino, "estado_partida")
        _escribir_json_atomico(destino, texto)
        return destino

    # -- Ficha -----------------------------------------------------------------

    def guardar_ficha(self, campaña_id: str, ficha: Ficha) -> Path:
        """Persiste una ficha, delegando en el conmutador cuando esta cableado.

        Con `transiciones` inyectado la escritura es la **de ese conmutador**
        (`GestorTransiciones.guardar_estado`, via `escribir_ficha_por_texto`); sin
        inyectar —fixtures de tests, campanas auxiliares— se escribe por el
        primitivo atomico. Las dos vias acaban en el mismo escritor, asi que no hay
        dos serializadores del mismo fichero: ver `_texto_de`.

        Este metodo **no abre pendiente** y no exige evento. La obligacion de evento
        (I-2) es del contrato que muta, no del escritor: lo aplican las tools al
        pasar por `GestorTransiciones.guardar_ficha`, que si exige ≥1 evento en
        `_preparar`. Pedirlo aqui seria doble y ademas incorrecto: `guardar_ficha`
        se llama ~97 veces desde tests solo para montar el escenario de otro test
        (crear la ficha antes de dañarla), y un `ficha_guardada` en el log por cada
        montaje contaminaria los asserts de auditoria de esos tests, que cuentan los
        eventos que produjo **la accion** que estan midiendo. Tampoco se abre un
        pendiente por llamada: una transicion en curso anidaria dos y su paso 0
        vernia a repararse a si misma.

        El efecto colateral que hay que conocer: con conmutador cableado, escribir
        una ficha valida pero invalida para el negocio (`hp_actual` fuera de rango,
        por ejemplo) sigue escribiendo, porque aqui no hay reglas de negocio —solo
        esquema. Las reglas viven en las tools.
        """
        self.crear_campaña_si_no_existe(campaña_id)
        if self.transiciones is not None:
            return self.transiciones.guardar_estado(
                campaña_id,
                _ESCRITOR_FICHA,
                f"{ficha.id}.json",
                ficha,
            )
        return self.escribir_ficha_por_texto(campaña_id, ficha.id, _texto_de(ficha))

    def cargar_ficha(self, campaña_id: str, personaje_id: str) -> Ficha:
        ruta = self._ruta_ficha(campaña_id, personaje_id)
        modelo = _cargar_modelo(ruta, Ficha)
        assert isinstance(modelo, Ficha)
        return modelo

    def listar_fichas(self, campaña_id: str) -> list[str]:
        dir_fichas = self.ruta_campaña(campaña_id) / _SUBDIR_FICHAS
        if not dir_fichas.is_dir():
            return []
        return sorted(p.stem for p in dir_fichas.glob("*.json"))

    # -- EstadoPartida ---------------------------------------------------------

    def guardar_estado_partida(self, estado: EstadoPartida) -> Path:
        """Persiste `EstadoPartida` delegando en el conmutador si esta cableado.

        Mismo contrato que `guardar_ficha`: un solo escritor del fichero, cero
        pendientes por cuenta propia, cero eventos por contrato del escritor.
        """
        self.crear_campaña_si_no_existe(estado.campaña_id)
        if self.transiciones is not None:
            return self.transiciones.guardar_estado(
                estado.campaña_id,
                _ESCRITOR_ESTADO,
                _FICHERO_ESTADO,
                estado,
            )
        return self.escribir_estado_partida_por_texto(estado.campaña_id, _texto_de(estado))

    def cargar_estado_partida(self, campaña_id: str) -> EstadoPartida:
        ruta = self._ruta_estado(campaña_id)
        modelo = _cargar_modelo(ruta, EstadoPartida)
        assert isinstance(modelo, EstadoPartida)
        return modelo
