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

from dm_agent.esquemas.aventura import Aventura
from dm_agent.esquemas.campana import Campaña
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.guion import GuionAventura
from dm_agent.esquemas.guion_validacion import ErrorGuionInvalido, ErrorGuionNoEncontrado
from dm_agent.estado.io import _escribir_json_atomico, fsync_dir

if TYPE_CHECKING:  # solo tipos: `estado.transicion` importa este módulo
    from dm_agent.estado.transicion import GestorTransiciones

_SUBDIR_CAMPAÑAS = "campañas"
_FICHERO_ESTADO = "estado_partida.json"
_FICHERO_META = "meta.json"
_FICHERO_GUION = "guion_estructurado.json"
_SUBDIR_AVENTURAS = "aventuras"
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


def texto_meta_persistido(campaña: Campaña) -> str:
    """Texto exacto que se persiste en `campañas/<id>/meta.json`.

    Definido junto al dueño del fichero y una sola vez, como `texto_combate_persistido`:
    el pendiente huella un texto y `reparar` lo compara byte a byte contra el disco, así
    que validar, huellar y escribir tienen que usar estos mismos bytes. Si cada ruta
    serializara por su cuenta, la huella nunca coincidiría y `reparar` descartaría
    transiciones sanas.

    `indent=2` es el formato de todo el repo desde F3.2.
    """
    return campaña.model_dump_json(indent=2)


def _texto_meta_validado(crudo: object, ruta: Path) -> Campaña:
    """Convierte lo que hay en disco en `Campaña` traduciendo el fallo al error del gestor.

    Reutiliza el gate del esquema y no añade una comprobación de versión propia: si el
    gestor comparara `version_schema` por su cuenta habría dos políticas de versión para
    el mismo fichero y la del modelo seguiría siendo la que nadie consulta. El `try` no
    revalida nada: solo traduce el `ValidationError` al error de persistencia que espera
    quien llama, igual que `_cargar_modelo`.
    """
    try:
        return Campaña.model_validate(crudo)
    except ValidationError as e:
        raise ErrorEstadoInvalido(f"esquema inválido en {ruta}: {e}") from e


def texto_aventura_persistido(aventura: Aventura) -> str:
    """Texto exacto que se persiste en `aventuras/<id>/meta.json`.

    Definido junto al dueño del fichero y **una sola vez**, como `texto_meta_persistido`: el
    pendiente huella un texto y `reparar` lo compara byte a byte contra el disco, así que
    validar, huellar y escribir tienen que usar estos mismos bytes. Si cada ruta serializara
    por su cuenta, la huella nunca coincidiría y `reparar` descartaría transiciones sanas.

    `indent=2` es el formato de todo el repo desde F3.2.
    """
    return aventura.model_dump_json(indent=2)


def _texto_aventura_validado(crudo: object, ruta: Path) -> Aventura:
    """Convierte lo que hay en disco en `Aventura` traduciendo el fallo al error del gestor.

    Réplica de `_texto_meta_validado` y por el mismo motivo: reutiliza el gate del esquema y
    **no añade una política de versión propia**. Si el gestor comparara `version_schema` por
    su cuenta habría dos políticas de versión para el mismo fichero, y la del modelo seguiría
    siendo la que nadie consulta. El `try` no revalida nada: solo **renombra** el
    `ValidationError` al error de persistencia que espera quien llama, y por eso un
    `version_schema` no entendido llega al llamador como `ErrorEstadoInvalido` **nombrando la
    migración** (el mensaje lo escribe el propio esquema) en vez de como el error crudo.
    """
    try:
        return Aventura.model_validate(crudo)
    except ValidationError as e:
        raise ErrorEstadoInvalido(f"esquema inválido en {ruta}: {e}") from e


def _leer_json(ruta: Path) -> object:
    """Lo que hay en `ruta` como objeto JSON, traducido al error del gestor.

    `UnicodeDecodeError` entra en el mismo error que `JSONDecodeError` y no es un detalle de
    buenismo: `read_text` puede leer el fichero entero y no poder **decodificarlo** (un
    `meta.json` con bytes sueltos, o un fichero escrito por una herramienta que no usó UTF-8), y
    entonces el `except json.JSONDecodeError` no lo caza y el llamador recibe un `UnicodeDecodeError`
    crudo en vez del `ErrorEstadoInvalido` que la API promete para "contenido ilegible". El error de
    dominio es "no puedo leer esto"; el tipo de excepción de Python es un detalle.
    """
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErrorEstadoInvalido(f"JSON inválido en {ruta}: {e}") from e
    except UnicodeDecodeError as e:
        raise ErrorEstadoInvalido(f"contenido no decodificable como UTF-8 en {ruta}: {e}") from e


def _cargar_modelo(ruta: Path, modelo: type[BaseModel]) -> BaseModel:
    if not ruta.is_file():
        raise ErrorEstadoNoEncontrado(f"no existe: {ruta}")
    crudo = _leer_json(ruta)
    try:
        return modelo.model_validate(crudo)
    except ValidationError as e:
        raise ErrorEstadoInvalido(f"esquema inválido en {ruta}: {e}") from e


def _nombre_simple_segmento(campo: str, valor: str) -> str:
    """Rechaza un segmento de ruta que no es un **nombre simple**.

    El criterio vive en el esquema (`esquemas/aventura.py`) y el esquema no puede importar
    `estado/` (es la capa de abajo: sería un ciclo), así que la ruta lo vuelve a aplicar en el
    punto donde el valor **se convierte en camino**. Es el mismo criterio que aplica el
    conmutador al otro segmento que se convierte en ruta (`nombre_archivo` en
    `_ruta_del_escritor`) y por la misma razón que R1-01 fijó para el contenedor: un `id` con
    separadores escribe **fuera** de `aventuras/<id>/`. Aquí el error nombra el **campo
    culpable** en vez del camino resultante, que es lo que hace el rojo accionable.

    Se aplica en el escritor y no en `ruta_meta_aventura`: un *getter* que lanza convierte una
    pregunta en un fallo, y `aventuras_ilegibles` necesita obtener la ruta de una meta
    ilegible para poder denunciarla.
    """
    partes = Path(valor).parts
    if len(partes) != 1 or partes[0] != valor or partes[0] in {".", ".."}:
        raise ErrorEstadoInvalido(
            f"`{campo}` debe ser un nombre simple (sin separadores de ruta y distinto de '.' "
            f"y '..') y viene {valor!r}: el {campo} es el nombre de un directorio"
        )
    return valor


def _guion_desde_texto(texto: str) -> GuionAventura:
    """Convierte el texto canónico en `GuionAventura`, traduciendo el fallo a error de guion.

    Reutiliza el gate de versión del **esquema** (no añade una política propia): un
    `version_schema` no entendido llega igual desde aquí que desde el loader. El `try` solo
    renombra el `ValidationError` (JSON inválido incluido) al error tipado del guion.
    """
    try:
        return GuionAventura.model_validate_json(texto)
    except ValidationError as e:
        raise ErrorGuionInvalido(f"guion estructurado inválido: {e}") from e


def _exigir_binding_guion(guion: GuionAventura, campaña_id: str, aventura_id: str) -> None:
    """LOW-11: el guion debe declarar el binding exacto de su ruta (campaña y aventura)."""
    if guion.campaña_id != campaña_id:
        raise ErrorGuionInvalido(
            f"el guion declara la campaña {guion.campaña_id!r} y está bajo {campaña_id!r}: "
            "binding de campaña cruzado"
        )
    if guion.aventura_id != aventura_id:
        raise ErrorGuionInvalido(
            f"el guion declara la aventura {guion.aventura_id!r} y está bajo {aventura_id!r}:"
            " binding de aventura cruzado"
        )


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

    def ruta_meta(self, campaña_id: str) -> Path:
        """Ruta de `meta.json`: la publica el dueño para el conmutador y para los tests.

        El conmutador la necesita dos veces: para rechazar una segunda creación y para
        resolver la `ruta_rel` del pendiente. Si cada una la recompusiera por su cuenta
        habría dos rutas del mismo fichero y la reparación buscaría la huella en el sitio
        equivocado.
        """
        return self.ruta_campaña(campaña_id) / _FICHERO_META

    def ruta_meta_aventura(self, campaña_id: str, aventura_id: str) -> Path:
        """Ruta de `aventuras/<aventura_id>/meta.json`: la publica el **dueño** del fichero.

        Igual que `ruta_meta`, el conmutador la necesita dos veces (rechazar una segunda
        creación y resolver la `ruta_rel` del pendiente) y los tests una tercera, y por eso
        sale de un único sitio: dos rutas recompuestas del mismo fichero son dos rutas que
        pueden dejar de coincidir, y entonces la reparación buscaría la huella donde el paso
        de escritura nunca escribió.

        Los dos segmentos entran **tal cual**: la ruta es una proyección pura de
        `ruta_campaña`, y el criterio de nombre simple se aplica en el punto de escritura
        (`escribir_meta_aventura_por_texto`), no aquí. Responder a un `id` malformado con una
        excepción dentro de un *getter* convertiría una pregunta en un fallo, y
        `aventuras_ilegibles` necesita **obtener** la ruta de una meta ilegible para poder
        denunciarla.
        """
        return self.ruta_campaña(campaña_id) / _SUBDIR_AVENTURAS / aventura_id / _FICHERO_META

    def ruta_guion_estructurado(self, campaña_id: str, aventura_id: str) -> Path:
        """Ruta de `aventuras/<aventura_id>/guion_estructurado.json` (dueño único).

        Proyección pura de `ruta_campaña` como `ruta_meta_aventura`: los dos segmentos entran
        tal cual y el criterio de nombre simple se aplica en el punto de escritura, no aquí.
        Es el **único** sitio que compone la ruta del guion (H1: `guion_estructurado.json` es
        la fuente canónica).
        """
        return self.ruta_campaña(campaña_id) / _SUBDIR_AVENTURAS / aventura_id / _FICHERO_GUION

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
        """Unico punto de escritura de `estado_partida.json` (atomico y durable).

        Orden exacto: `tmp + fsync(fichero) + replace + fsync_dir(parent)`. El
        `fsync_dir` publica la **entrada de directorio** (NK14/NK1.9); sin él, un corte
        tras el `replace` podría perder la publicación. Si el `fsync_dir` falla se
        propaga: nunca se declara durable un éxito que no lo es. No cambia el payload, la
        serialización, el ownership ni la semántica de eventos.
        """
        destino = self._ruta_estado(campaña_id)
        destino.parent.mkdir(parents=True, exist_ok=True)
        self._snapshot_si_procede(campaña_id, destino, "estado_partida")
        _escribir_json_atomico(destino, texto)
        fsync_dir(destino.parent)
        return destino

    def escribir_meta_por_texto(self, campaña_id: str, texto: str) -> Path:
        """Unico punto de escritura de `meta.json` (atomico, fsync, snapshot).

        Espejo de `escribir_estado_partida_por_texto` y, por eso mismo, el "escalón sin
        eventos": recibe texto y no modelo, así que no valida ni puede appendar nada. Es
        lo que usa el conmutador en su paso de escritura y lo que usa un test para montar
        escenario, igual que hoy monta una ficha con `escribir_ficha_por_texto`.

        Que no valide no significa que se pueda escribir cualquier cosa: la validación va
        **delante**, en `_validar` del conmutador, y este método solo admite el texto que
        salió de ahí. La prueba de que no hay una vía lateral es estructural: cualquier
        llamada a este escritor desde un módulo que no sea el dueño o el conmutador la
        marca G-L en `tests/test_auditoria_rutas_mutacion.py`.

        El snapshot se toma del fichero anterior, no del texto nuevo: un respaldo con el
        valor nuevo no recupera nada.
        """
        destino = self.ruta_meta(campaña_id)
        destino.parent.mkdir(parents=True, exist_ok=True)
        self._snapshot_si_procede(campaña_id, destino, "meta")
        _escribir_json_atomico(destino, texto)
        return destino

    def escribir_meta_aventura_por_texto(
        self, campaña_id: str, aventura_id: str, texto: str
    ) -> Path:
        """Unico punto de escritura de `aventuras/<id>/meta.json` (atomico, fsync).

        Espejo de `escribir_meta_por_texto` y, como él, un **escalón sin eventos**: recibe
        texto y no modelo, así que no valida ni puede appendar nada. Es lo que usa el
        conmutador en su paso de escritura y lo que usa un test para montar escenario.

        Termina en el primitivo atómico **a propósito**: es lo que lo mete en el universo que
        deriva G-E1 (`_escritores_sin_evento_por_escritor` busca `ast.Name` de
        `PRIMITIVOS_ATOMICOS` dentro de los nombres de `_ESCRITORES_SIN_EVENTO`), y un
        escritor que no terminara ahí sería **invisible** a la guarda.

        Diferencia respecto al del contenedor: no hay snapshot. El snapshot de `meta.json`
        existe porque reescribir el contenedor es un caso real; el ciclo de aventura no
        reescribe metadatos (A-3), así que un respaldo sería infraestructura sin caso.

        Que no valide no significa que se pueda escribir cualquier cosa: la validación va
        **delante**, en `_validar` del conmutador. Lo que contiene la vía lateral es que este
        nombre esté en el vocabulario que audita G-L, y que quien lo llame desde un módulo que
        no sea el dueño o el conmutador quede marcado (`test_gl_refuta_una_tool_que_escribe_
        meta_aventura` lo ejecuta).
        """
        destino = self.ruta_meta_aventura(
            _nombre_simple_segmento("campaña_id", campaña_id),
            _nombre_simple_segmento("aventura_id", aventura_id),
        )
        destino.parent.mkdir(parents=True, exist_ok=True)
        _escribir_json_atomico(destino, texto)
        return destino

    # -- Guion estructurado (R2 W1) -------------------------------------------

    def escribir_guion_por_texto(self, campaña_id: str, aventura_id: str, texto: str) -> Path:
        """Único punto de escritura de `aventuras/<id>/guion_estructurado.json` (atómico).

        Escritor crudo **auditado** (patrón `escribir_meta_aventura_por_texto`): recibe
        texto y no modelo, y no crea pendiente ni evento. R2-A4: R2 no tiene writer
        productivo con evento (la autoría es R5); esta vía es el permiso de owner con el que
        R5 escribirá. No hay snapshot: el contenido es inmutable en R2.

        LOW-11: exige una `Aventura` registrada y que el guion declare el binding exacto
        `campaña_id`/`aventura_id`, para no crear verdad canónica huérfana ni cruzada.
        """
        campaña_id = _nombre_simple_segmento("campaña_id", campaña_id)
        aventura_id = _nombre_simple_segmento("aventura_id", aventura_id)
        self._exigir_aventura_registrada(campaña_id, aventura_id)
        guion = _guion_desde_texto(texto)
        _exigir_binding_guion(guion, campaña_id, aventura_id)
        destino = self.ruta_guion_estructurado(campaña_id, aventura_id)
        destino.parent.mkdir(parents=True, exist_ok=True)
        _escribir_json_atomico(destino, texto)
        return destino

    def cargar_guion(self, campaña_id: str, aventura_id: str) -> GuionAventura:
        """Lee el guion canónico de una aventura. **Lectura pura** (no abre pendiente).

        LOW-11: exige una `Aventura` registrada; ausencia de `Aventura` o del guion ⇒
        `ErrorGuionNoEncontrado`; JSON/esquema inválido o binding cruzado ⇒
        `ErrorGuionInvalido`. No repara, no escribe y no infiere desde `guion.md`.
        """
        self._exigir_aventura_registrada(campaña_id, aventura_id)
        ruta = self.ruta_guion_estructurado(campaña_id, aventura_id)
        if not ruta.is_file():
            raise ErrorGuionNoEncontrado(f"no existe el guion: {ruta}")
        try:
            texto = ruta.read_text(encoding="utf-8")
        except UnicodeDecodeError as e:
            raise ErrorGuionInvalido(f"guion no decodificable como UTF-8 en {ruta}") from e
        guion = _guion_desde_texto(texto)
        _exigir_binding_guion(guion, campaña_id, aventura_id)
        return guion

    def _exigir_aventura_registrada(self, campaña_id: str, aventura_id: str) -> None:
        """LOW-11: sin `Aventura` registrada no hay guion que leer ni escribir."""
        if self.cargar_aventura(campaña_id, aventura_id) is None:
            raise ErrorGuionNoEncontrado(
                f"no hay Aventura registrada {aventura_id!r} en la campaña {campaña_id!r}: "
                "el guion exige dueño registrado"
            )

    # -- Aventura (episodio) --------------------------------------------------

    def cargar_aventura(self, campaña_id: str, aventura_id: str) -> Aventura | None:
        """Lee la meta de una aventura con **dos salidas**, como el resto del repo.

        `None` == sin fichero (aventura no registrada); `ErrorEstadoInvalido` == no lo
        entiendo. No hay un tipo de tres salidas a propósito (§6.4): los tres lectores
        tolerantes del repo (`cargar_activo`, `entidad_en_disk`, `cargar_campaña`) tienen dos
        salidas y su predicado universal es `x is None ⇒ sin dato`, así que un registro con
        `legible`+`causa`+`aventura` habría sido la única excepción a esa forma y un llamador
        futuro habría leído «no hay activa» donde había «no lo sé».

        Que la **ausencia** sea silenciosa aquí y sea un error en `cargar_campaña` no es una
        asimetría arbitraria: la existencia de la campaña es una puerta productiva cuya
        semántica congeló R1-01 (I-5), mientras que una aventura puede legítimamente no existir.

        Es lectura, no transición: ni abre pendiente ni apenda, como los lectores de campaña y
        de ficha.
        """
        ruta = self.ruta_meta_aventura(campaña_id, aventura_id)
        if not ruta.is_file():
            return None
        aventura = _texto_aventura_validado(_leer_json(ruta), ruta)
        if aventura.id != aventura_id:
            raise ErrorEstadoInvalido(
                f"{ruta} declara el id {aventura.id!r} y está en el directorio "
                f"{aventura_id!r}: aventura en el directorio equivocado"
            )
        if aventura.campaña_id != campaña_id:
            raise ErrorEstadoInvalido(
                f"{ruta} declara la campaña {aventura.campaña_id!r} y está bajo la campaña "
                f"{campaña_id!r}: meta de aventura fuera de su campaña"
            )
        return aventura

    def listar_aventuras(self, campaña_id: str) -> list[Aventura]:
        """Universo de aventuras: **glob ordenado**, descartando las ilegibles.

        El universo es el sistema de ficheros (A-7): no existe `aventuras/indice.json` ni
        ningún otro inventario humano, porque un índice se queda obsoleto en silencio —la
        lección que G-B1/G-E1 existen para cazar.

        Descartar las ilegibles es la política tolerante del repo, y **por eso** existe
        `aventuras_ilegibles`: un glob tolerante necesita un canal de denuncia aparte, o la
        tolerancia se convierte en un «no hay» silencioso. Una campaña inexistente devuelve la
        lista vacía: es una pregunta, no una puerta productiva.
        """
        aventuras: list[Aventura] = []
        for ruta in self._rutas_meta_aventura(campaña_id):
            try:
                cargada = self.cargar_aventura(campaña_id, ruta.parent.name)
            except ErrorEstadoInvalido:
                continue
            if cargada is not None:
                aventuras.append(cargada)
        return aventuras

    def aventuras_ilegibles(self, campaña_id: str) -> list[Path]:
        """Rutas de `aventuras/*/meta.json` que existen y **no se entienden**.

        Devuelve `Path`, no `str`: el paso 2b del conmutador compara esas rutas contra
        `ruta_meta_aventura` (un `Path`) y las pasa a `estado_en_crudo_aventura` (que hace
        `read_text()`). Con `str`, la primera comparación sería `str != Path` —**siempre
        True**— y el exclusor de la propia aventura sería un no-op silencioso, y la segunda
        lanzaría `AttributeError`. Los dos errores están medidos en la trayectoria de la spec
        (F2-1 / F3-8).

        Es la denuncia que la tolerancia del listado necesita, y **no cachea nada**: cada
        llamada vuelve a mirar el disco (A-6, R-10).
        """
        ilegibles: list[Path] = []
        for ruta in self._rutas_meta_aventura(campaña_id):
            try:
                self.cargar_aventura(campaña_id, ruta.parent.name)
            except ErrorEstadoInvalido:
                ilegibles.append(ruta)
        return ilegibles

    def estado_en_crudo_aventura(self, ruta: Path) -> str | None:
        """`estado` **pre-esquema** del MISMO fichero, o `None` si no alcanza a decirlo.

        Existe porque la pregunta del paso 2b («¿puede esta aventura volver a estar activa?»)
        tiene que decidirse con lo que el sistema realmente tiene, y las otras tres lecturas no
        lo dan: `cargar_aventura` lanza sin exponer `estado`, `listar_aventuras` descarta la
        ilegible y `aventuras_ilegibles` devuelve solo la **ruta**.

        **No es una segunda fuente de verdad** (A-6), y la comprobación de que no lo es es que
        no escribe ni cachea nada: lee el mismo `meta.json` que le pasó `aventuras_ilegibles`,
        **antes** del esquema, y devuelve lo que el fichero alcanza a decir. Un índice o un
        `aventuras/activo.json` serían una segunda fuente porque *escriben* la respuesta.

        Deliberadamente tolerante **por debajo** del esquema: `None` ante `JSONDecodeError`,
        `UnicodeDecodeError`, `OSError`, documento que no es `dict`, o campo ausente/no-cadena.
        Su verde no afirma que la meta sea válida, solo que el fichero alcanza a decir qué
        estado pretendía. Por eso el default del bloqueo es `None ⇒ sospechosa`.
        """
        try:
            crudo = json.loads(ruta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            return None
        if not isinstance(crudo, dict):
            return None
        valor = crudo.get("estado")
        return valor if isinstance(valor, str) else None

    def _rutas_meta_aventura(self, campaña_id: str) -> list[Path]:
        """El glob ordenado de metas de aventura: **único** sitio que recorre el universo.

        `listar_aventuras` y `aventuras_ilegibles` lo consumen los dos, así que son dos
        preguntas sobre el mismo glob y no dos fuentes de verdad (R-10). Un directorio
        `aventuras/<aid>/` vacío no aparece aquí —no hay fichero que entender— y por eso
        aparece como ausente y no como ilegible (R-6).
        """
        directorio = self.ruta_campaña(campaña_id) / _SUBDIR_AVENTURAS
        if not directorio.is_dir():
            return []
        return sorted(directorio.glob(f"*/{_FICHERO_META}"))

    # -- Campaña (contenedor) ---------------------------------------------------

    def cargar_campaña(self, campaña_id: str) -> Campaña:
        """Lee el contenedor con los cinco estados de error de la spec §8.

        Es lectura, no transición: ni abre pendiente ni apenda, como `cargar_ficha`. Los
        cinco estados son distintos a propósito porque piden acciones distintas:

        * sin `meta.json` → `ErrorEstadoNoEncontrado` nombrando la migración: la campaña
          existe (`existe_campaña` es `True`) pero está **sin registrar**, que es el
          estado de las cuatro campañas reales de `storage/` y de todo lo que cree
          `crear_campaña_si_no_existe` (I-5).
        * JSON ilegible / esquema inválido / versión no entendida → `ErrorEstadoInvalido`.
        * `id` ≠ nombre del directorio → `ErrorEstadoInvalido`: dos ficheros reivindicando
          el mismo `id` no se desempatan leyendo uno de ellos.
        """
        ruta = self.ruta_meta(campaña_id)
        if not ruta.is_file():
            raise ErrorEstadoNoEncontrado(
                f"la campaña {campaña_id!r} existe como directorio pero no tiene {ruta.name}: "
                f"campaña no registrada ({ruta}); se requiere migración (R1-06) antes de "
                "poder usarla"
            )
        campaña = _texto_meta_validado(_leer_json(ruta), ruta)
        if campaña.id != campaña_id:
            raise ErrorEstadoInvalido(
                f"{ruta} declara el id {campaña.id!r} y está en el directorio "
                f"{campaña_id!r}: campaña en el directorio equivocado"
            )
        return campaña

    def _rutas_meta_campaña(self) -> list[Path]:
        """El glob ordenado de los `meta.json` de campaña: **único** sitio que recorre el universo.

        `listar_campañas` y `campañas_ilegibles` lo consumen los dos, así que son dos preguntas
        sobre el mismo glob y no dos fuentes de verdad (R-10, espejo de `_rutas_meta_aventura`).

        Sobre **directorios reales** (`ruta_campaña` de cada entrada `is_dir()` **y** `not
        is_symlink()`), nunca ficheros sueltos: así `storage/seleccion_campana.json` —un fichero
        en la raíz de `storage/`, fuera de `campañas/`— jamás entra en la enumeración (§4.1), y un
        `campañas/nota.txt` tampoco. Un directorio de campaña **sin** `meta.json` (legacy) no
        produce ruta aquí: no hay fichero que entender, y por eso aparece como no registrada y no
        como ilegible (I-5).

        **Exclusión de enlaces simbólicos (endurecimiento de W2, F2 de la revisión).**
        `Path.is_dir()` sigue los symlinks, así que un enlace bajo `campañas/` apuntando a un
        directorio **externo** al `storage/` haría que la enumeración devolviera una campaña que
        vive fuera de la raíz: un escape de ruta. La enumeración solo acepta directorios reales
        bajo `campañas/`. Es un endurecimiento **deliberado** que va más allá del precedente de
        aventuras (`_rutas_meta_aventura` no excluye symlinks); ese precedente conserva su
        comportamiento y cambiarlo queda **fuera del alcance de W2**.
        """
        raiz_campañas = self.raiz / _SUBDIR_CAMPAÑAS
        if not raiz_campañas.is_dir():
            return []
        return sorted(
            entrada / _FICHERO_META
            for entrada in raiz_campañas.iterdir()
            if entrada.is_dir() and not entrada.is_symlink()
        )

    def listar_campañas(self) -> list[str]:
        """Ids de las campañas **registradas** bajo `campañas/`, ordenados.

        *Registrada* es un directorio con un `meta.json` que `cargar_campaña` puede leer (§5.1,
        requisito I-5 de R1-01 ratificado por R1-04). La autoridad semántica es `cargar_campaña`:
        este método **la usa** y no reimplementa su política de parsing (§5.3), para no tener dos
        criterios distintos de «qué es una campaña».

        La enumeración es **tolerante**: un directorio sin `meta.json` (legacy) o con un
        `meta.json` ilegible (corrupta) se **omite** y no aborta la lista. Descartar sin denunciar
        sería un «no hay» silencioso, así que el canal de denuncia es `campañas_ilegibles()`: la
        pareja tolerante + denuncia es la política del repo (`listar_aventuras`/`aventuras_ilegibles`).
        La legacy **no** entra en esa denuncia: sin `meta.json` no es una corrupción, es una campaña
        sin registrar, y su registro es R1-06 (§0.2).

        **Tolerancia a `OSError` (F1 de la revisión, local a los enumeradores de campaña).**
        §5.1 define corrupta como un `meta.json` que «**no se puede leer**», y §8.3 exige que la
        ausencia de directorio devuelva lista vacía «nunca excepción». Un fallo de lectura
        (`PermissionError`, etc.) es exactamente un `meta.json` que no se puede leer: aquí se
        omite, igual que una corrupta. El precedente `aventuras_ilegibles` tiene el mismo
        comportamiento latente; **no** se cambia (fuera del alcance de W2).

        Ausencia de `campañas/` ⇒ lista vacía, nunca excepción: es una pregunta, no una puerta
        productiva (§5.1/§8.3). Es **read-only**: no crea, no normaliza, no emite evento.

        Consumidor productivo (N8, AGENTS.md §15): el mensaje accionable del resolver (§5.2/§5.5),
        que nombra las campañas registradas disponibles cuando la resolución falla.
        """
        registradas: list[str] = []
        for ruta_meta in self._rutas_meta_campaña():
            try:
                self.cargar_campaña(ruta_meta.parent.name)
            except (ErrorEstadoInvalido, ErrorEstadoNoEncontrado, OSError):
                # `OSError` es un `meta.json` que no se puede leer (§5.1): ni registrada ni un
                # fallo que deba abortar la enumeración; `campañas_ilegibles()` lo denuncia.
                continue
            registradas.append(ruta_meta.parent.name)
        return sorted(registradas)

    def campañas_ilegibles(self) -> list[Path]:
        """Rutas de `meta.json` de campañas que existen y **no se entienden**.

        Es la denuncia que la tolerancia de `listar_campañas` necesita (§5.1). Devuelve `Path`,
        no `str` ni pares `(id, motivo)`: espeja `aventuras_ilegibles`, y el motivo lo deriva quien
        presenta el mensaje leyendo el fichero (p. ej. vía `cargar_campaña`, como hace el
        resolver), no el enumerador — H-4 de la ronda 4 descartó las tuplas.

        *Corrupta* es un directorio **con** `meta.json` que `cargar_campaña` rechaza con
        `ErrorEstadoInvalido`: JSON roto, esquema inválido, `version_schema` no entendida o `id` ≠
        nombre del directorio. **Legacy** (sin `meta.json`, `ErrorEstadoNoEncontrado`) **no**
        aparece: no hay fichero que entender, y convertirla en «ilegible» haría que R1-05 la tratara
        como dañada. La reparación de una corrupta es R1-05; la enumeración **no** repara.

        **Un `OSError` sí aparece (F1 de la revisión, local a los enumeradores de campaña).**
        §5.1 define corrupta como un `meta.json` que «**no se puede leer**»: un fallo de lectura
        (`PermissionError`, etc.) es precisamente un `meta.json` presente que no se puede leer, así
        que se denuncia su `Path` como ilegible. El precedente `aventuras_ilegibles` tiene el mismo
        comportamiento latente; **no** se cambia (fuera del alcance de W2).

        Ausencia de `campañas/` ⇒ lista vacía. Es **read-only** y no cachea nada: cada llamada
        vuelve a mirar el disco, como `aventuras_ilegibles`.
        """
        ilegibles: list[Path] = []
        for ruta_meta in self._rutas_meta_campaña():
            try:
                self.cargar_campaña(ruta_meta.parent.name)
            except ErrorEstadoInvalido:
                ilegibles.append(ruta_meta)
            except OSError:
                # `meta.json` presente que no se puede leer (§5.1): es exactamente el caso
                # «no se puede leer» que esta denuncia recoge.
                ilegibles.append(ruta_meta)
            except ErrorEstadoNoEncontrado:
                continue
        return ilegibles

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
