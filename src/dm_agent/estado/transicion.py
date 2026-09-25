"""`GestorTransiciones`: vía única de mutación validada + evento coherente (R0-03).

Todas las mutaciones de estado crítico (`Ficha`, `CombateNarrativo`, entidades
narrativas, el contenedor `Campaña` de R1-01) y todos los eventos de `eventos.jsonl` pasan por
aquí. Nadie más en `src/dm_agent` escribe estado autoritativo ni apendea eventos: eso lo
vigila la auditoría AST `tests/test_auditoria_rutas_mutacion.py` (I-1/I-7).

Protocolo de una transición (SPEC R0-03 §4):

0. `_asegurar_libre(campaña_id)`: si hay un pendiente, se repara; si es
   ilegible, `TransicionPendienteNoResolvible` y **cero escrituras**.
1. Validar el candidato: round-trip pydantic sobre el **texto** serializado.
2. Escribir el pendiente (`transicion_pendiente.json`) con `O_EXCL` + `fsync`:
   un pendiente vivo no se sobrescribe jamás (I-8: 1 transición por campaña).
3. Escribir el estado objetivo (primitivo atómico, con `fsync`).
4. Aplicar la referencia (`marcar`/`limpiar` en `activo.json`) si procede.
5. Apendar cada evento con `flush`+`fsync`, deduplicando por `evento.id` (I-5).
6. `unlink` del pendiente. Cualquier excepción entre 3 y 5 deja el pendiente
   vivo: la ruta de error **nunca** lo borra.

`reparar(campaña_id)` es determinista e idempotente (I-4): sin pendiente es
no-op; con huella distinta descarta (el estado viejo es la verdad, sin evento
fantasma); con huella igual apenda lo que falte (una sola vez por `id`) y
reconstruye la referencia; siempre termina quitando el pendiente.

**Adversario modelado** (SPEC §11): una mala decisión de programación —una
llamada directa a `GestorEstado.guardar_ficha` o un bypass accidental—, no un
agente adversario. Por eso el pendiente es legible/editable por el operador y
la reparación no intenta verificar autoría.

**Modelo de fallo (S1)**: se garantiza coherencia ante **excepciones entre pasos
y `SIGKILL`**. NO se garantiza tolerancia a pérdida de alimentación (`fsync` de
directorio fuera de alcance). El `fsync` por evento es un refuerzo best-effort.

**Cardinalidad**: un solo escritor por campaña (monoproceso). Concurrencia
multi-proceso fuera de alcance (SPEC §11, R9).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from dm_agent.esquemas.aventura import Aventura, AventuraEstado, es_transicion_legal
from dm_agent.esquemas.campana import Campaña
from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.esquemas.entidades import EntidadBase
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento  # noqa: F401  (re-export del esquema)
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.entidades import (
    ESQUEMAS_ENTIDAD,
    FICHEROS_ENTIDAD,
    METODO_DE_ESCRITOR,
    EscritorEntidad,
    EscritorEntidadNoConocido,
    NombreMetodo,
    entidad_en_disk,
    entidades_crudas_en,
    escribir_lista_en,
    escritor_de,
    pnj_desde_crudo,
    proyeccion_de_lista,
    ruta_de_entidad,
    texto_lista_de,
)
from dm_agent.estado.eventos import EventoDivergente, RegistroEventosEstado
from dm_agent.estado.gestor import (
    _FICHERO_META,
    GestorEstado,
    texto_aventura_persistido,
    texto_meta_persistido,
)
from dm_agent.estado.io import _crear_exclusivo
from dm_agent.memoria.entidades import GestorEntidadesNarrativas

_SUBDIR_CAMPAÑAS = "campañas"
_FICHERO_PENDIENTE = "transicion_pendiente.json"

#: Nombre del fichero del manifest `M` y de su `ruta_rel` en el pendiente (`estado_partida.json`).
#: Coincide con `_FICHERO_ESTADO` del dueño; se declara aquí para que la `ruta_rel` de la transición
#: sea una constante nombrada (el conmutador la resuelve con la misma rama de `_ruta_del_pendiente`).
_NOMBRE_META_ESTADO = "estado_partida.json"

#: Nombre del fichero del contenedor, tal y como lo declara el **dueño** (`gestor.py`). El conmutador
#: lo importa y no lo redeclara: la lexicografía del pendiente (`ruta_rel`) se escribe con el mismo
#: nombre con el que el dueño resuelve la ruta, y dos literales que coinciden "por casualidad" son
#: dos literales que pueden dejar de coincidir en un commit posterior.
_NOMBRE_META = _FICHERO_META

_ACCIONES_REFERENCIA = ("marcar", "limpiar")

#: Rutas relativas que `GestorTransiciones` reconoce como estados autoritativos.
#: La tabla B3 de la SPEC: ninguna operación escribe ≥2 ficheros autoritativos;
#: `referencia` (`activo.json`) es solo una referencia.
_ESCRITORES_FICHA = "fichas"
_ESCRITORES_COMBATE = "combates"
_ESCRITORES_ENTIDAD = "entidades"
_ESCRITORES_ESTADO = "estado_partida"
#: Token del contenedor de campaña. Lo atiende `guardar_campaña` y **solo** `guardar_campaña`, y su
#: nombre dice quién lo atiende para que no vuelva a leerse como un escritor del conmutador. No
#: entra en `ESCRITORES_ESTADO`, que es lo que sabe resolver el par
#: `_ruta_del_escritor`/`_escribir_por_texto`: una tabla de rutas capaz de resolver `meta.json` es
#: una vía capaz de registrar una campaña con cero eventos, y eso es I-4. `guardar_campaña` resuelve
#: el destino con `gestor.ruta_meta(...)` y escribe con `gestor.escribir_meta_por_texto(...)` (paso 5
#: de §7 de R1-01), así que tampoco necesita entrar.
ESCRITOR_CAMPAÑA = "meta"

#: Escritores de estado autoritativo. Se declaran aquí, y no en `estado/entidades.py`,
#: porque el prefijo de la ruta es **del conmutador**: es él quien resuelve el
#: pendiente contra el dueño del fichero, y es él quien rechaza un `escritor` que no
#: reconoció. La tabla de entidades (`estado/entidades.py`) dice cómo se escribe un
#: tipo; esta dice qué prefijos de ruta son autorizables. Ninguno de los dos importa
#: al otro, así que no hay ciclo.
#: `guardar_estado` solo admite los dos de `GestorEstado` (ver `_ruta_del_escritor`);
#: `guardar_combate` y `guardar_entidad` usan los suyos propios.
#: `meta` **no** entra aquí: `ESCRITORES_AUTORIZADOS` es la lista de prefijos que el
#: conmutador admite, y el prefijo `meta` solo lo usa `guardar_campaña` (que exige ≥1
#: evento) y la rama de cierre de `_ruta_del_pendiente`.
#:
#: R1-01 deja de ser prosa y pasa a estar asertado: G-C2 confronta los valores de
#: `ESCRITORES_ESTADO` con las constantes que comparan las dos mitades del par, así que meter un
#: cuarto token "por comodidad" sin mover las dos ramas es rojo.
ESCRITORES_AUTORIZADOS = (
    _ESCRITORES_FICHA,
    _ESCRITORES_COMBATE,
    _ESCRITORES_ENTIDAD,
    _ESCRITORES_ESTADO,
)

#: Token del ciclo de aventura. Es **informativo** y vive **fuera** de las dos tablas del
#: conmutador (`ESCRITORES_ESTADO` y `ESCRITORES_AUTORIZADOS`), por el mismo motivo exacto por el
#: que `ESCRITOR_CAMPAÑA` está fuera: una tabla de rutas capaz de resolver
#: `aventuras/<aid>/meta.json` es una vía capaz de crear una aventura o de cambiarle el estado
#: con **cero** eventos, y eso es I-4. `guardar_aventura` y `cambiar_estado_aventura` resuelven
#: su destino con `gestor.ruta_meta_aventura(...)` y escriben con
#: `gestor.escribir_meta_aventura_por_texto(...)`, así que tampoco necesitan entrar.
#:
#: Se declara **a pesar de ser informativo** (A-9) porque el valor ya existe como literal en el
#: pendiente (`ruta_rel`) y en el dueño del fichero; nombrarlo es lo que hace visible en el diff
#: que el token NO entró en la tabla. `test_escribir_aventura_es_informativo_y_no_entra_en_las_
#: dos_tablas` aserta las dos ausencias, y `test_guardar_estado_no_puede_escribir_la_meta_...`
#: lo pulsa conductualmente.
ESCRITOR_AVENTURA = "aventuras"

#: Los escritores que sabe resolver el par `escritor` (`_ruta_del_escritor` /
#: `_escribir_por_texto`): los dos estados delegables de `GestorEstado`. Se declara **aquí y no
#: derivada** porque es la tabla que G-C2 confronta con las dos ramas del par: si se derivara de
#: ellas, la guarda se autojustificaría.
#:
#: El token del contenedor **no** está, y esa ausencia es el invariante: la tabla de rutas no sabe
#: resolver `meta.json`, así que no hay ninguna vía —ni esta ni ninguna otra— que pueda escribir el
#: contenedor sin abrir una transición con ≥1 evento. La versión anterior sí lo añadía y declaraba
#: al lado una segunda tupla con lo que el escalón sin eventos admitía; el review ejecutó
#: `guardar_estado(cid, "meta", _NOMBRE_META, Campaña(...))` sobre aquel árbol y escribió un
#: `meta.json` válido, legible por `cargar_campaña`, con **cero** eventos y sin pendiente. La causa
#: no era la tupla corta sino **dónde** estaba el corte: el rechazo vivía en un método propio, así
#: que la tabla de rutas seguía resolviendo el token y cualquier camino que no pasara por aquel
#: método lo escribía. Un permiso que se quita llamando a un guardián es un permiso que vuelve a
#: existir en cuanto alguien no llama; un permiso que no está en la tabla no existe.
#:
#: G-C1 pulsa que las dos mitades del par comparan las mismas constantes, y G-C2 que esas
#: constantes son exactamente los valores de esta tupla. Registrar una campaña es
#: `guardar_campaña`, que resuelve su destino con `gestor.ruta_meta(...)` y no pasa por el par.
ESCRITORES_ESTADO = (_ESCRITORES_FICHA, _ESCRITORES_ESTADO)

#: Tipo de entidad narrativa que admite `guardar_entidad`. Pese al nombre, indexa
#: TIPOS de entidad (`pnj`), no nombres de método: es el mismo conjunto de claves de
#: `METODO_DE_ESCRITOR` en `estado/entidades.py`, declarado como proyeccion de ese
#: `Literal` para que anadir un tipo sea tocar una sola tabla. Lo que viaja al
#: `transicion_pendiente.json` es la `ruta_rel` (`entidades/pnj.json`), nunca una de
#: estas claves, así que el nombre del alias es API interna y no datos persistidos.
#: La tabla `escritor → (método, fichero, esquema)` vive en `estado/entidades.py`: el
#: dueño del fichero es quien sabe cómo se escribe, y recomponer aquí los literales
#: («`pnj.json`») volvería a dejar dos fuentes de verdad para el mismo fichero.
GuardarEntidad = Literal["pnj", "lugar", "pista", "objetivo", "frente"]

#: Entidades narrativas: el nombre del fichero lo exporta el dueño (`memoria/entidades.py`),
#: nunca se recomponen literales aqui.

#: `tipo de entidad → método del gestor que lo escribe`: la tabla del dueño
#: (`estado/entidades.py::METODO_DE_ESCRITOR`) reexportada, no copiada. Antes vivía
#: aquí una segunda copia de la misma correspondencia al otro lado del ciclo de
#: imports, y lo unico que la mantenía alineada era un test.
METODO_DE_ENTIDAD: dict[GuardarEntidad, NombreMetodo] = dict(METODO_DE_ESCRITOR)

#: La `ruta_rel` que el pendiente declara por tipo de entidad: prefijo del
#: conmutador + fichero de la tabla del dueño. Compuesta, no copiada: el pendiente
#: y el fichero que escribe `GestorEntidadesNarrativas` son siempre el mismo, aunque
#: el gestor cambie de nombre de fichero.
_RUTA_REL_ENTIDAD: dict[GuardarEntidad, str] = {
    entidad: f"{_ESCRITORES_ENTIDAD}/{FICHEROS_ENTIDAD[entidad]}" for entidad in METODO_DE_ESCRITOR
}


def _ruta_rel_aventura(aventura_id: str) -> str:
    """La `ruta_rel` que el pendiente declara para una meta de aventura.

    Función y no constante: a diferencia de las entidades (un fichero por tipo, por eso
    `_RUTA_REL_ENTIDAD` es un `dict`), las aventuras son **un fichero por instancia**, así que
    la ruta depende del `id`. Compone el token informativo del conmutador con el nombre de
    fichero que declara el **dueño** (`_FICHERO_META` importado de `gestor.py`) y no un literal
    recomposto: dos literales que coinciden "por casualidad" son dos literales que pueden dejar
    de coincidir, y entonces `_ruta_del_pendiente` buscaría la huella donde el paso de escritura
    nunca escribió (T-13).
    """
    return f"{ESCRITOR_AVENTURA}/{aventura_id}/{_NOMBRE_META}"


class EscritorNoCableado(RuntimeError):
    """`GestorEstado` quiere delegar una escritura pero no tiene conmutador.

    El delegado existe para que el conmutador sea el **único** que abre
    `transicion_pendiente.json`. Si se le pide delegar sin estar cableado no se
    abre un pendiente por cuenta propia (sería un segundo mecanismo de
    transición): se escribe con el primitivo atómico de siempre, que no es una
    transición y no deja nada que reparar.
    """


class TransicionInterrumpida(RuntimeError):
    """Una transición no puede ejecutarse sin violar las invariantes.

    Se levanta **antes** de cualquier escritura: el estado y el log quedan
    intactos. Llega al jugador como tool-error (`ok=False`), nunca como crash.
    """


class TransicionPendienteNoResolvible(TransicionInterrumpida):
    """El pendiente existe pero no se puede interpretar (I-4).

    La reparación automática no adivina: exige intervención manual y deja el
    pendiente exactamente como estaba.
    """


class GestorEntidadesNoCentralizado(TransicionInterrumpida, TypeError):
    """`guardar_entidad` exige el gestor de entidades inyectado en el constructor.

    Se levanta en el paso 0, antes de tocar disco: no es un fallo de
    persistencia, es un error de cableado detectado lo antes posible. Se
    clasifica como `TypeError` de programación.
    """


@dataclass(slots=True)
class ReparacionResultado:
    """Qué hizo `reparar` (o `_asegurar_libre`) con un pendiente.

    - `estado`: `"ausente"` | `"recuperada"` | `"descartada"`.
    - `eventos`: `id`s de eventos recuperados (apendados) por la reparación; el
      caso "pendiente vivo pero los eventos ya estaban en el log" deja la lista
      vacía y `estado="recuperada"`.
    - `descartes`: motivos por los que se descartó el pendiente (huella
      divergente: el estado no llegó a escribirse).
    - `referencia`: `"nada"` (sin referencia o sin nada que replayar) |
      `"aplicada"` | `"omitida"` (el `activo.json` es de otro combate).
      Con pendiente descartada la referencia **no** se replaya.
    - `ruta_pendiente`: ruta del pendiente implicado.
    """

    estado: str
    eventos: list[str] = field(default_factory=list)
    descartes: list[str] = field(default_factory=list)
    referencia: str = "nada"
    ruta_pendiente: Path | None = None


def _huella(texto: str) -> str:
    """Huella de contenido: `sha256:<hex>` del TEXTO que va a disco.

    No es un hash del modelo en memoria sino del texto que el gestor
    correspondiente escribe (`_texto_ficha`/`_texto_combate`/`_texto_lista`), de
    modo que `reparar` pueda comparar contra el fichero real sin volver a
    serializar con otros `indent`.
    """
    return "sha256:" + hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _texto_ficha(ficha: Ficha) -> str:
    return ficha.model_dump_json(indent=2)


def _texto_de(modelo: BaseModel) -> str:
    """Texto exacto que se persiste de cualquier estado autoritativo.

    Un solo serializador para todas las rutas de escritura (el `guardar` del dueno
    del fichero, su delegacion en el conmutador y la reparacion): es lo que aqui se
    valida y huella y lo que queda en disco. Si el validador y el escritor
    serializaran por separado, la huella del pendiente nunca coincidiria con el
    disco y `reparar` descartaria transiciones que si se comito, perdiendo su
    evento en silencio.

    `indent=2` es el formato persistido desde F3.2 (`Ficha`, `EstadoPartida`) y el
    que ya usan `GestorCombateNarrativo` y las listas de entidades; cambiarlo aqui
    cambiaria el formato en disco, que R0-03 prohibe.
    """
    return modelo.model_dump_json(indent=2)


def _texto_combate(combate: CombateNarrativo) -> str:
    """Texto exacto que `GestorCombateNarrativo.guardar` persiste."""
    return json.dumps(combate.model_dump(mode="json"), indent=2)


def _ahora_utc() -> str:
    return datetime.now(UTC).isoformat()


class GestorTransiciones:
    """Punto único de entrada para mutar estado crítico y registrar eventos."""

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        *,
        combate_gestor: GestorCombateNarrativo | None = None,
        entidades_gestor: GestorEntidadesNarrativas | None = None,
    ) -> None:
        self.gestor = gestor
        self.registro_eventos = registro_eventos
        self.combate_gestor = combate_gestor
        self.entidades_gestor = entidades_gestor

    # -- Rutas ----------------------------------------------------------------

    def ruta_pendiente(self, campaña_id: str) -> Path:
        """Ruta del pendiente de transición de una campaña."""
        return self.gestor.raiz / _SUBDIR_CAMPAÑAS / campaña_id / _FICHERO_PENDIENTE

    # -- Entradas públicas ----------------------------------------------------

    def guardar_ficha(
        self,
        campaña_id: str,
        ficha: Ficha,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Ficha:
        """Comita una ficha candidata con ≥1 evento obligatorio.

        Valida, escribe pendiente → ficha → eventos, y quita el pendiente.
        Devuelve la ficha persistida (objeto **distinto** del candidato: nunca se
        comparte el objeto vivo con quien llama).

        `tool` es la herramienta que se declara en el pendiente; por defecto se
        deduce del primer evento que la lleve puesto (`_nombre_tool`). Se parameteriza
        porque quien conoce el nombre de la herramienta es el llamador, no el
        conmutador: si `daño_aplicado` lo produjo `hp_xp.aplicar_daño`, un pendiente
        que diga `ficha.guardar` no esta diciendo que paso.
        """
        eventos_lista = self._preparar(campaña_id, eventos)
        texto = _texto_de(ficha)
        self._validar(ficha, texto)
        ruta_rel = f"{_ESCRITORES_FICHA}/{ficha.id}.json"
        paso = self._abrir(
            campaña_id,
            tool=tool or self._nombre_tool(eventos_lista, "ficha.guardar"),
            ruta_rel=ruta_rel,
            huella=_huella(texto),
            eventos=eventos_lista,
        )
        self._escribir_estado_ficha(campaña_id, texto, ficha.id)
        self._commit(paso, eventos_lista)
        return self.gestor.cargar_ficha(campaña_id, ficha.id)

    def guardar_estado_confirmado(
        self,
        campaña_id: str,
        estado: EstadoPartida,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Path:
        """Comita `M` (el punto jugable confirmado) con ≥1 evento, por R0-03 (W5/NK9/NK11.8).

        Es la **única** transición R0-03 del COMMIT: escribe el `transicion_pendiente`
        con la huella del texto de `M`, escribe `M` (paso 3, estado) y **después** apenda
        los eventos (paso 5), en el orden real R0-03. Ese orden es exactamente el que
        produce el estado intermedio `COMMIT_PENDIENTE` (`M == TARGET`, `C.id ∉ E`) si el
        proceso cae entre ambos (NK9.4).

        **Un solo dueño de la escritura de `M`:** el paso de estado delega en
        `_escribir_por_texto` con el escritor `estado_partida`, que resuelve
        `GestorEstado.escribir_estado_partida_por_texto` (primitivo atómico del dueño).
        La tool `turno.confirmar` (NK11.8) es el llamador programático; el conmutador es
        quien materializa la transición.

        Devuelve la ruta del `M` escrito (el llamador lo relee para verificar el
        round-trip en el COMMIT).
        """
        eventos_lista = self._preparar(campaña_id, eventos)
        texto = self._validar(estado, _texto_de(estado))
        paso = self._abrir(
            campaña_id,
            tool=tool or self._nombre_tool(eventos_lista, "turno.confirmar"),
            ruta_rel=_NOMBRE_META_ESTADO,
            huella=_huella(texto),
            eventos=eventos_lista,
        )
        self._escribir_por_texto(_ESCRITORES_ESTADO, campaña_id, _NOMBRE_META_ESTADO, texto)
        self._commit(paso, eventos_lista)
        return self.gestor.ruta_estado_partida(campaña_id)

    def guardar_estado(
        self,
        campaña_id: str,
        escritor: str,
        nombre_archivo: str,
        modelo: BaseModel,
    ) -> Path:
        """Escribe un estado autoritativo **sin abrir transicion**.

        Existe para el delegado de `GestorEstado`: `guardar_ficha` y
        `guardar_estado_partida` se invocan ~97 veces desde tests y desde el propio
        conmutador para montar escenarios, y no pueden abrir un pendiente cada una:
        una transicion en curso anidaria dos y su paso 0 vernia a repararse a si
        misma, tomando su propio pendiente por el de una transicion anterior.

        No es una vía para saltarse I-2 (mutación sin evento). I-2 rige la
        **mutación de estado por una herramienta** y la aplica el contrato de la
        tool: toda herramienta que muta pasa por `guardar_ficha`, `guardar_combate`
        o `guardar_entidad`, que exigen ≥1 evento en `_preparar`. Lo que aqui se
        escribe es un fichero, no un hecho del juego: el montaje de un test o una
        reparacion no son hechos y no tienen nada que auditar. Por eso este metodo
        no admite ni el parametro `eventos`: no puede appender ni un evento, así
        que el evento de una mutacion real tampoco puede colarse por esta puerta.

        Por eso mismo **no** atiende el token del contenedor, y no porque un guardián se lo
        impida: el token no está en `ESCRITORES_ESTADO`, así que `_ruta_del_escritor` no sabe
        resolver `meta.json` y `_escribir_por_texto` no sabe escribirlo. Registrar una campaña es
        un hecho del juego (`campaña_creada`) y lo hace `guardar_campaña`, con su lote de eventos
        obligatorio.

        La primera versión de R1-01 sí resolvía el token en las dos mitades del par y lo rechazaba
        desde un método propio llamado delante de todo. El review lo ejecutó y escribió un
        `meta.json` válido, legible por `cargar_campaña`, con **cero** eventos y sin pendiente: el
        par tenía permiso y el guardián era un añadido, así que cualquier camino que no pasara por
        él escribía el contenedor. Por eso el corte está en la tabla y no en un guardián, y por eso
        G-C2 compara las constantes de las dos mitades del par contra los valores declarados de
        `ESCRITORES_ESTADO`.
        """
        self._ruta_del_escritor(escritor, campaña_id, nombre_archivo)
        # El texto se serializa **una vez** y se valida tal cual (I-3). La v1 hacía
        # `_validar(modelo, _texto_de(modelo))` y luego `_escribir_por_texto(…, _texto_de(modelo))`,
        # o sea dos llamadas a `model_dump_json` sobre el mismo modelo. No es ineficiencia: cuando
        # un esquema sella un `default_factory` al construirse, las dos llamadas divergen y lo que
        # se valida no son los bytes que se escriben. Con `Campaña` eso significaba que la huella del
        # pendiente podía no corresponderse con el `meta.json` escrito, y `_validar` ya no devuelve
        # el texto que supuestamente validó.
        texto = _texto_de(modelo)
        self._validar(modelo, texto)
        return self._escribir_por_texto(escritor, campaña_id, nombre_archivo, texto)

    def _ruta_del_escritor(self, escritor: str, campaña_id: str, nombre_archivo: str) -> Path:
        """Ruta absoluta de un estado, validando el escritor y el nombre.

        `nombre_archivo` no puede venir con separadores: es el punto donde un `id`
        de personaje se convierte en ruta, y un `../` aquí escribiría fuera de la
        campaña (mismo criterio de seguridad que ya aplican las tools de ficha y de
        condiciones al validar `personaje_id`).
        """
        partes = Path(nombre_archivo).parts
        if len(partes) != 1 or partes[0] != nombre_archivo or partes[0] in {".", ".."}:
            raise TransicionInterrumpida(
                f"'nombre_archivo' debe ser un nombre simple, no {nombre_archivo!r}"
            )
        if escritor == _ESCRITORES_FICHA:
            return self.gestor._ruta_ficha(campaña_id, Path(nombre_archivo).stem)
        if escritor == _ESCRITORES_ESTADO:
            return self.gestor.ruta_estado_partida(campaña_id)
        # Sin rama para `ESCRITOR_CAMPAÑA`, y es el punto del que depende I-4: este método valida el
        # escalón sin eventos, así que un token que aquí no se resuelve no lo puede escribir ninguna
        # vía que no abra transición. `guardar_campaña` no pasa por aquí —resuelve su destino con
        # `self.gestor.ruta_meta(...)` antes de abrir el pendiente—, así que la ausencia no le afecta.
        raise TransicionInterrumpida(
            f"escritor no autorizado: {escritor!r}; los válidos son {ESCRITORES_ESTADO}"
        )

    def _escribir_por_texto(
        self, escritor: str, campaña_id: str, nombre_archivo: str, texto: str
    ) -> Path:
        """Paso 3 para los estados de `GestorEstado`: el escritor autorizado.

        Se pasa el texto ya validado al primitivo atómico de `GestorEstado` (con
        su snapshot pre-sobrescritura), no a `guardar_ficha`: ese método delega de
        vuelta aquí cuando está cableado y la llamada se encajaría sola.
        """
        if escritor == _ESCRITORES_FICHA:
            return self.gestor.escribir_ficha_por_texto(
                campaña_id, Path(nombre_archivo).stem, texto
            )
        if escritor == _ESCRITORES_ESTADO:
            return self.gestor.escribir_estado_partida_por_texto(campaña_id, texto)
        raise TransicionInterrumpida(
            f"escritor no autorizado: {escritor!r}; los válidos son {ESCRITORES_ESTADO}"
        )

    def guardar_combate(
        self,
        campaña_id: str,
        combate: CombateNarrativo,
        eventos: Sequence[Evento],
        *,
        referencia: dict[str, Any] | None = None,
        tool: str | None = None,
    ) -> CombateNarrativo:
        """Comita un combate candidato con ≥1 evento y su referencia opcional.

        `referencia` es `{"accion": "marcar"|"limpiar", "combate_id": ...}`:
        `activo.json` es una **referencia**, no un segundo estado autoritativo
        (tabla B3), por eso el pendiente lleva `target` singular.
        """
        eventos_lista = self._preparar(campaña_id, eventos)
        referencia_dict = self._validar_referencia(referencia)
        texto = self._validar(combate, _texto_combate(combate))
        if self.combate_gestor is None:
            raise TransicionInterrumpida(
                "guardar_combate requiere el GestorCombateNarrativo inyectado en "
                "GestorTransiciones (cableado del bucle)"
            )
        ruta_rel = f"{_ESCRITORES_COMBATE}/{combate.id}.json"
        paso = self._abrir(
            campaña_id,
            tool=tool or self._nombre_tool(eventos_lista, "combate.guardar"),
            ruta_rel=ruta_rel,
            huella=_huella(texto),
            eventos=eventos_lista,
            referencia=referencia_dict,
        )
        self._escribir_estado_combate(campaña_id, texto, combate.id)
        self._commit(paso, eventos_lista, referencia=referencia_dict)
        return self.combate_gestor.cargar(campaña_id, combate.id)

    def guardar_entidad(
        self,
        campaña_id: str,
        tipo_entidad: GuardarEntidad,
        ruta_rel: str,
        eventos: Sequence[Evento],
        entidad: EntidadBase,
        *,
        tool: str | None = None,
    ) -> EntidadBase:
        """Comita una entidad narrativa (PNJ, lugar, pista, objetivo, frente).

        `tipo_entidad` es la clave de dominio (`pnj`, …), no el nombre del método del
        gestor: lo que el llamador elige es qué tipo escribe, y el método
        (`guardar_pnj`) se lo da la tabla `METODO_DE_ENTIDAD`. Antes el parámetro se
        llamaba `guardar_fn` y se tipaba con esos nombres de método, que es una
        segunda fuente de verdad sobre una cadena que ya está en la tabla del dueño
        del fichero.

        Devuelve la entidad **tal y como quedó en disco**, no la candidata: si el
        reemplazo por `id` cambió algo, quien llama ve el resultado real (mismo
        criterio que los escritores de `GestorEstado` y `GestorCombateNarrativo`).
        """
        escritor = self._escritor_de(tipo_entidad)
        eventos_lista = self._preparar(campaña_id, eventos)
        texto, ruta, modelos = self._proyectar_entidad(campaña_id, escritor, ruta_rel, entidad)
        paso = self._abrir(
            campaña_id,
            tool=tool or self._nombre_tool(eventos_lista, "entidad.guardar"),
            # La ruta del pendiente es la de la tabla, nunca la que pasó quien llama:
            # el camino directo de `MutacionesFicha` también puede escribir, y un
            # pendiente que huella un fichero distinto del que se escribió sería
            # irrecuperable.
            ruta_rel=_RUTA_REL_ENTIDAD[escritor],
            huella=_huella(texto),
            eventos=eventos_lista,
        )
        self._escribir_estado_entidad(ruta, modelos)
        self._commit(paso, eventos_lista)
        escrita = entidad_en_disk(self._gestor_entidades(), campaña_id, escritor, entidad.id)
        if escrita is None:
            raise TransicionInterrumpida(
                f"la entidad {entidad.id!r} no aparece en {ruta_rel!r} tras comitar la "
                "transición: el fichero no contiene lo que se escribió"
            )
        return escrita

    @staticmethod
    def _escritor_de(entidad: GuardarEntidad) -> EscritorEntidad:
        """La clave de dominio detrás de lo que pasó quien llama.

        Acepta la clave (`pnj`) y el nombre del metodo del gestor (`guardar_pnj`), que
        es lo que se lee en un `motivo` de un log. La normalizacion es la del dueno del
        fichero (`escritor_de`), no una aqui, así que no hay dos reglas de aceptacion
        que puedan divergir.
        """
        try:
            return escritor_de(entidad)
        except EscritorEntidadNoConocido as e:
            raise TransicionInterrumpida(str(e)) from e

    def guardar_campaña(
        self,
        campaña: Campaña,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Campaña:
        """Registra una campaña por **transición** (R1-01 §7): el escalón con ≥1 evento.

        Toda escritura productiva del contenedor pasa por aquí. El primitivo
        `GestorEstado.escribir_meta_por_texto` sigue existiendo y sigue siendo llamable en
        directo —§7 lo autoriza para montar escenarios de test sin auditoría, igual que
        `escribir_ficha_por_texto`—, así que lo que este escalón aporta no es ser el único camino
        posible sino el único que valida, abre pendiente con huella, exige un hecho del juego y deja
        el registro auditable. Lo que fija G-L es **quién** puede llamar al primitivo, no que este
        escalón sea ineludible; la contención es una lista de módulos, no una imposibilidad
        estructural. Ver la nota de honestidad del ADR-0008.

        El protocolo es el de R0-03 y el orden es la garantía:

        1. `_preparar` — ≥1 evento, `id` únicos y cero divergencia con el log, **antes**
           de cualquier escritura: un lote vacío no deja campaña prometida ni pendiente.
        2. Cero sobrescritura: si `meta.json` ya existe, `TransicionInterrumpida` con
           cero escrituras, cero eventos y cero pendiente. Una campaña registrada es un
           hecho pasado, y reescribirla cambiaría `creado_en` y el nombre sin que ningún
           evento lo dijera.
        3. `_validar` — round-trip del **texto**, así que el conmutador no puede escribir
           una versión de esquema que no sabe leer (I-7).
        4. `_abrir` el pendiente con `ruta_rel=_NOMBRE_META` y la huella de ese texto.
        5. El paso de estado delega en el escritor del dueño: el mismo texto byte a byte
           que se huelló, con su snapshot pre-sobrescritura.
        6. `_commit` — append con dedupe por `id` y `unlink`.

        `referencia` es `None`: registrar una campaña no apunta a ningún combate, y el
        pendiente ya admite `referencia: null`; no se amplía nada para aceptarlo.

        No hay parámetro `campaña_id` a propósito: el destino sale de `campaña.id`, así
        que es imposible por construcción escribir un contenedor cuyo `id` sea el del
        directorio donde no vive (I-1). La lectura lo contrasta igualmente en
        `cargar_campaña`, porque un fichero también llega del disco.
        """
        eventos_lista = self._preparar(campaña.id, eventos)
        destino = self.gestor.ruta_meta(campaña.id)
        if destino.exists():
            raise TransicionInterrumpida(
                f"la campaña {campaña.id!r} ya está registrada en {destino}; una campaña "
                "se registra una sola vez y sus metadatos no se reescriben por esta vía"
            )
        texto = self._validar(campaña, texto_meta_persistido(campaña))
        paso = self._abrir(
            campaña.id,
            tool=tool or self._nombre_tool(eventos_lista, "campaña.guardar"),
            # El pendiente declara la ruta relativa a la campaña; `_ruta_del_pendiente`
            # la resuelve por su rama de cierre contra `ruta_campaña(id)`, que es
            # exactamente el fichero que escribe el paso de estado de abajo.
            ruta_rel=_NOMBRE_META,
            huella=_huella(texto),
            eventos=eventos_lista,
        )
        # Paso 5 de §7: el contenedor lo escribe el **escritor del dueño**, no una rama de la tabla
        # de rutas del conmutador. No es una preferencia de estilo: la tabla de rutas es el par
        # `_ruta_del_escritor`/`_escribir_por_texto`, G-C1 exige que las dos mitades admitan el mismo
        # conjunto, y una vez que el token del contenedor entra ahí entra también en lo que admite
        # `guardar_estado` —el escalón que no puede appender ni un evento—, que es la vía de registro
        # con cero eventos que I-4 prohíbe. Escribir directo deja el token fuera de la tabla y el
        # rechazo del escalón no depende de que nadie recuerde mantener una rama.
        self.gestor.escribir_meta_por_texto(campaña.id, texto)
        self._commit(paso, eventos_lista)
        return self.gestor.cargar_campaña(campaña.id)

    def guardar_aventura(
        self,
        aventura: Aventura,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Aventura:
        """Crea una aventura por **transición** (§7.1): el escalón con ≥1 evento.

        Espejo de `guardar_campaña` y con su misma nota de honestidad: el primitivo
        `GestorEstado.escribir_meta_aventura_por_texto` sigue existiendo y sigue siendo llamable
        en directo (está autorizado para montar escenarios de test), así que lo que este escalón
        aporta no es ser el único camino posible sino el único que valida, abre pendiente con
        huella, exige un hecho del juego y deja el registro auditable. La contención es una lista
        de módulos (`PERMITIDOS_GL`), no una imposibilidad estructural (R-3).

        El orden **es** la garantía:

        1. `_preparar` — ≥1 evento, `id` únicos y cero divergencia con el log, **antes** de
           cualquier escritura: un lote vacío no deja aventura prometida ni pendiente.
        2. Cero sobrescritura: si la meta ya existe, `TransicionInterrumpida` con cero
           escrituras. Crear es un hecho único.
        3. Cero nacimiento jugado: `estado != BORRADOR` se rechaza. Nadie nace `completada`.
        4. `_validar` — round-trip del **texto**, así que el conmutador no puede escribir una
           versión de esquema que no sabe leer (I-7).
        5. `_abrir` con `ruta_rel=aventuras/<id>/meta.json` y la huella de ese texto.
        6. El paso de estado delega en el escritor del dueño.
        7. `_commit`.

        No hay parámetro `aventura_id` a propósito: el destino sale de `aventura.id`, igual que
        en el contenedor, así que es imposible escribir por construcción una meta cuyo `id` sea
        el de otro directorio. La lectura lo contrasta igualmente (`cargar_aventura`).

        `referencia` es `None`: una aventura no apunta a ningún combate.
        """
        eventos_lista = self._preparar(aventura.campaña_id, eventos)
        destino = self.gestor.ruta_meta_aventura(aventura.campaña_id, aventura.id)
        if destino.exists():
            raise TransicionInterrumpida(
                f"la aventura {aventura.id!r} ya existe en {destino}; crear es un hecho único "
                "y sus metadatos no se reescriben por esta vía"
            )
        if aventura.estado is not AventuraEstado.BORRADOR:
            raise TransicionInterrumpida(
                f"no se nace ya jugado: la aventura {aventura.id!r} declara "
                f"{aventura.estado.value!r} y toda aventura empieza en "
                f"{AventuraEstado.BORRADOR.value!r}"
            )
        texto = self._validar(aventura, texto_aventura_persistido(aventura))
        paso = self._abrir(
            aventura.campaña_id,
            tool=tool or self._nombre_tool(eventos_lista, "aventura.crear"),
            # La `ruta_rel` del pendiente se compone con el mismo `id` con el que el dueño
            # resolvió `destino` arriba: dos literales que coinciden "por casualidad" son dos
            # literales que pueden dejar de coincidir, y entonces la reparación buscaría la
            # huella en otro sitio y descartaría una transición sana (§7.5, T-13).
            ruta_rel=_ruta_rel_aventura(aventura.id),
            huella=_huella(texto),
            eventos=eventos_lista,
        )
        # El paso de estado escribe en el **escritor del dueño**, no en una rama de la tabla de
        # rutas del conmutador: el token `aventuras` está fuera de `ESCRITORES_ESTADO` a
        # propósito, y una rama aquí sería la vía de creación con cero eventos que I-4 prohíbe.
        self.gestor.escribir_meta_aventura_por_texto(aventura.campaña_id, aventura.id, texto)
        self._commit(paso, eventos_lista)
        escrita = self.gestor.cargar_aventura(aventura.campaña_id, aventura.id)
        if escrita is None:
            raise TransicionInterrumpida(
                f"la aventura {aventura.id!r} no aparece en {destino} tras comitar la "
                "transición: el fichero no contiene lo que se escribió"
            )
        return escrita

    def cambiar_estado_aventura(
        self,
        campaña_id: str,
        aventura_id: str,
        estado_nuevo: AventuraEstado,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Aventura:
        """Conmuta el `estado` de una aventura por el ciclo (A-3) con ≥1 evento.

        Único mutador del `estado`, y su firma es la garantía de que no hay un camino lateral:
        **no admite un `Aventura` del llamador**, solo `(campaña_id, aventura_id, estado_nuevo,
        eventos)`. Así no hay forma de llegar a un estado escribiendo un modelo entero, ni un
        parámetro «estado nuevo» que llegue de un `dict` (A-3).

        El orden de §7.2, y la validación va **toda delante**:

        1. `cargar_aventura` del previo: ilegible → `ErrorEstadoInvalido` **se propaga** (no es
           ausencia); `None` → «aventura no registrada».
        2. Si el destino es `ACTIVA`, unicidad derivada del sistema de ficheros (A-6/A-7), con
           **dos hechos** y cero escrituras: primero el canal de ilegibles filtrado por `peek`
           (paso 2b, abajo), después las `activa` legibles excluida la propia.
        3. `_preparar` — ≥1 evento antes de cualquier escritura. El lote lo construye **quien
           llama**: el mutador no inventa eventos, igual que `guardar_ficha` y
           `guardar_campaña`. El tipo `aventura_estado_cambiado` y su `datos` (`desde`/`hacia`)
           son convención del llamador y están documentados en §8 y fijados por tests;
           inventarlos aquí sería una segunda fábrica de hechos en el conmutador y un evento que
           el llamador no pidió.
        4. Guarda de ciclo con `es_transicion_legal`: el par de estados se nombra en el error.
        5. El candidato sale de `model_copy`, que **no revalida** (§6.1).
        6. `_validar` del **candidato** — es la única red que queda tras `model_copy`, y va
           antes de abrir el pendiente.
        7. `_abrir`, 8. escribir, 9. `_commit`.

        **El paso 2b es proporcional, y eso es el punto.** Bloquear por *toda* meta ilegible
        congela el ciclo para siempre con una sola meta podrida — no hay primitiva de reparación
        en este ticket (R-9) — y no bloquear por ninguna permite activar una segunda aventura
        mientras otra afirma `activa` escondida tras un fichero ilegible. El criterio decidible
        es el `peek` pre-esquema **del mismo fichero**: `archivada` no bloquea porque es terminal
        (esa aventura ya no puede volver a afirmar `activa`); cualquier otro valor, y el valor
        vacío, sí bloquean porque «no sé si hay una activa» no puede responder «no hay ninguna».

        El bloqueo es por **tests y lectura antes de escritura** (R-4, R-9, R-10): no hay
        bloqueo de concurrencia, ni índice, ni `aventuras/activo.json`, ni caché del `peek`. Eso
        sería reabrir R0-03 con otro ticket.
        """
        previo = self.gestor.cargar_aventura(campaña_id, aventura_id)
        if previo is None:
            raise TransicionInterrumpida(
                f"la aventura {aventura_id!r} no registrada en "
                f"{self.gestor.ruta_meta_aventura(campaña_id, aventura_id)}: no hay estado que "
                "cambiar"
            )

        # El argumento entra **por una frontera JSON** (`str` de un `/chat/completions`), y en
        # Python `StrEnum` hace que una cadena sea `==` a su miembro pero **no** `is` (verificado:
        # `'activa' == AventuraEstado.ACTIVA` es True y `'activa' is AventuraEstado.ACTIVA` es
        # False). Las tres decisiones del método se toman por `is`: la guarda de unicidad del
        # paso 2b, la arista del ciclo y la comparación de `listar_aventuras`. Con la cadena, el
        # paso 2b no corre, `es_transicion_legal` casa por `==`, `model_copy` **no revalida**
        # (§6.1) y `_validar` serializa la cadena tal cual, así que el disco llega a tener
        # **dos** metas `activa`: exactamente lo que C-4/A-6 prohíben (defecto reproducido con el
        # probe del ticket: `aventuras activas en disco: ['av-1', 'av-2']`). Normalizar aquí es
        # lo que hace que la comparación por `is` sea una decisión y no una suerte. Un valor que
        # no es un estado es `TransicionInterrumpida` con **cero escrituras**, como las demás
        # guardas del método; no se silencia ni se coacciona a un estado por defecto.
        try:
            estado_nuevo = AventuraEstado(estado_nuevo)
        except ValueError as e:
            raise TransicionInterrumpida(
                f"{estado_nuevo!r} no es un estado de aventura; los estados son "
                f"{[m.value for m in AventuraEstado]} (cero escrituras)"
            ) from e

        if estado_nuevo is AventuraEstado.ACTIVA:
            # Paso 2b: solo las metas ilegibles que **aún pueden** afirmar `activa`. La propia
            # aventura se excluye comparando `Path` contra `Path` (`aventuras_ilegibles`
            # devuelve `Path` a propósito: con `str` la comparación sería siempre True y el
            # exclusor un no-op silencioso, defecto medido F2-1/F3-8).
            propia = self.gestor.ruta_meta_aventura(campaña_id, aventura_id)
            ilegibles = [r for r in self.gestor.aventuras_ilegibles(campaña_id) if r != propia]
            sospechosas = [
                r
                for r in ilegibles
                if self.gestor.estado_en_crudo_aventura(r) != AventuraEstado.ARCHIVADA.value
            ]
            if sospechosas:
                raise TransicionInterrumpida(
                    f"no se puede activar {aventura_id!r}: hay metas de aventura ilegibles que "
                    "aún pueden afirmar el estado activo y por tanto no pueden descartarse "
                    f"(cero escrituras): {', '.join(str(r) for r in sospechosas)}"
                )
            activas = [
                a
                for a in self.gestor.listar_aventuras(campaña_id)
                if a.estado is AventuraEstado.ACTIVA and a.id != aventura_id
            ]
            if activas:
                raise TransicionInterrumpida(
                    f"no se puede activar {aventura_id!r}: la aventura {activas[0].id!r} ya está "
                    "activa y solo puede haber una (cero escrituras)"
                )

        eventos_lista = self._preparar(campaña_id, eventos)

        if not es_transicion_legal(previo.estado, estado_nuevo):
            raise TransicionInterrumpida(
                f"la transición de {previo.estado.value!r} a {estado_nuevo.value!r} no es una "
                f"arista del ciclo de aventura para {aventura_id!r} (cero escrituras)"
            )

        # `model_copy(update=…)` **no revalida** (§6.1, verificado sobre el restativo real del
        # repo): ni `field_validator` ni `model_validator` corren y no hay coerción de tipos. Por
        # eso el candidato se deriva del modelo **leído de disco** (así el ciclo no rearma
        # `creado_en` ni el nombre, T-8) y la única red es el paso de validación de abajo, que sí
        # corre los validadores al revalidar el texto y va antes de abrir el pendiente.
        candidato = previo.model_copy(update={"estado": estado_nuevo})
        # El texto es del **candidato**, no del previo: si fuera el previo, la huella del pendiente
        # nunca coincidiría con el disco y toda transición sana se descartaría.
        texto = self._validar(candidato, texto_aventura_persistido(candidato))
        paso = self._abrir(
            campaña_id,
            tool=tool or self._nombre_tool(eventos_lista, "aventura.estado"),
            ruta_rel=_ruta_rel_aventura(aventura_id),
            huella=_huella(texto),
            eventos=eventos_lista,
        )
        self.gestor.escribir_meta_aventura_por_texto(campaña_id, aventura_id, texto)
        self._commit(paso, eventos_lista)
        escrita = self.gestor.cargar_aventura(campaña_id, aventura_id)
        if escrita is None:
            raise TransicionInterrumpida(
                f"la aventura {aventura_id!r} no aparece en disco tras comitar la transición: "
                "el fichero no contiene lo que se escribió"
            )
        return escrita

    def registrar_evento(self, campaña_id: str, evento: Evento) -> None:
        """Registra un evento **sin** mutar estado (descanso corto, ataque fallido).

        Escribe el pendiente, apenda el evento (dedupe por `id`) y cierra.
        """
        self._asegurar_libre(campaña_id)
        # Dedupe por `id` también en la vía normal, y comprobado ANTES del paso 2:
        # si el `id` ya está con el mismo contenido no se duplica (I-5); si está
        # con otro contenido se aborta sin tocar disco.
        if self.registro_eventos.contiene_id(campaña_id, evento.id):
            self.registro_eventos.afirmar_evento(campaña_id, evento)
            return
        self._escribir_pendiente(
            self.ruta_pendiente(campaña_id),
            self._texto_pendiente(
                campaña_id,
                tool=self._nombre_tool([evento], "evento.registrar"),
                # `solo_evento`: no hay estado autoritativo que huellar. La
                # reparación se guía entonces por `id`; una huella calculada sobre
                # el evento jamás coincidiría con la del log entero, `reparar`
                # entraría en descarte y el evento se perdería en silencio.
                ruta_rel=self.registro_eventos.ruta_eventos(campaña_id).name,
                huella=None,
                eventos=[evento],
                solo_evento=True,
            ),
        )
        self._append_evento(campaña_id, evento)
        self._cerrar(campaña_id)

    def reparar(self, campaña_id: str) -> ReparacionResultado:
        """Repara la transición abierta de una campaña. Idempotente (I-4).

        Un fallo de E/S al leer el pendiente o el estado objetivo se traduce a
        `TransicionPendienteNoResolvible` con el pendiente intacto: la reparación
        nunca decide sin una lectura válida, porque asumir «no se escribió» a
        partir de una lectura que falló descartaría una transición que sí se
        comitó y perdería su evento para siempre.
        """
        try:
            return self._reparar(campaña_id)
        except OSError as e:
            raise TransicionPendienteNoResolvible(
                f"no se puede reparar la transición pendiente de {campaña_id!r}: fallo de "
                f"E/S al leer ({e}); el pendiente se conserva, revisión manual de "
                f"{self.ruta_pendiente(campaña_id)}"
            ) from e

    # -- Paso 0 ---------------------------------------------------------------

    def _asegurar_libre(self, campaña_id: str) -> ReparacionResultado:
        """Paso 0: garantiza cardinalidad 1 pendiente/campaña (I-8).

        Sin pendiente: no-op. Con pendiente recuperable: repara y sigue. Con
        pendiente ilegible: `TransicionPendienteNoResolvible` sin escribir nada.
        """
        return self.reparar(campaña_id)

    # -- Reparación -----------------------------------------------------------

    def _apendar_pendientes(self, campaña_id: str, eventos: Sequence[Evento]) -> list[str]:
        """Paso 5 normal: apenda los eventos que falten, saltando `id` presentes.

        Usa `self._append_evento` (el paso sustituable) porque este es el camino
        vivo: los tests de §6-3 inyectan aquí el fallo de append. La reparación usa
        `_registrar_evento`, no este método: si ambos compartieran el paso
        sustituido, romper el append vivo rompería también la reparación y el
        escenario §6-3 no podría reproducirse (§4: la reparación no puede depender
        del conmutador que está reparando).
        """
        recuperados: list[str] = []
        for ev in eventos:
            if self.registro_eventos.contiene_id(campaña_id, ev.id):
                continue
            self._append_evento(campaña_id, ev)
            recuperados.append(ev.id)
        return recuperados

    def _registrar_evento(self, campaña_id: str, eventos: Sequence[Evento]) -> list[str]:
        """Apendo de la reparación: primitiva del registro, no un paso del conmutador.

        `afirmar_evento` decide por `id`: ausente ⇒ escribe, presente e idéntico ⇒
        no escribe, presente con otro contenido ⇒ `EventoDivergente`. Nunca pasa por
        `self._append_evento`, que es precisamente el paso que se sustituye para
        simular la caída.
        """
        recuperados: list[str] = []
        for ev in eventos:
            if RegistroEventosEstado.afirmar_evento(self.registro_eventos, campaña_id, ev):
                recuperados.append(ev.id)
        return recuperados

    def _reparar(self, campaña_id: str) -> ReparacionResultado:
        destino = self.ruta_pendiente(campaña_id)
        if not destino.is_file():
            return ReparacionResultado(estado="ausente", ruta_pendiente=destino)

        try:
            pendiente = self._leer_pendiente(destino)
        except (json.JSONDecodeError, OSError) as e:
            raise TransicionPendienteNoResolvible(
                f"el registro de transición pendiente de la campaña {campaña_id!r} está "
                f"ilegible ({e}); no se puede reparar automáticamente. Revisión manual: "
                f"comprueba {destino} contra {self.registro_eventos.ruta_eventos(campaña_id)} "
                "y borra el fichero solo cuando decidas qué hacer (el programa no "
                "adivina ni sobrescribe)."
            ) from e

        if not isinstance(pendiente, dict):
            raise TransicionPendienteNoResolvible(
                f"registro de transición pendiente de {campaña_id!r} no es un objeto JSON; "
                f"revisión manual de {destino}"
            )

        objetivo = pendiente.get("target") or {}
        eventos = self._eventos_del_pendiente(objetivo, destino)
        ruta_relativa = objetivo.get("ruta_rel", "")
        huella_guardada = objetivo.get("huella")
        # `solo_evento`: pendiente de `registrar_evento`, que no escribe estado
        # autoritativo y por tanto no tiene huella que contrastar. Su verdad es el
        # propio log: se recupera por `id` y jamás se descarta.
        solo_evento = bool(pendiente.get("solo_evento"))
        descarte: list[str] = []
        descarte_referencia = False

        # Un `append` interrumpido deja una última línea a medias. Se resuelve
        # ANTES de decidir nada: si no se hiciera, el replay concatenaría sobre el
        # fragmento y `eventos.jsonl` quedaría ilegible para siempre.
        self.registro_eventos.sanear_cola(campaña_id)

        # ¿Se llegó a escribir el estado? La huella del disco manda: si no
        # coincide (fichero ausente, a medias, o escrito por otra cosa) el estado
        # viejo es la verdad y no se inventa un evento fantasma (§6-2). Como el
        # paso 3 usa el primitivo atómico (`tmp + fsync + replace`), una
        # interrupción ahí nunca deja el fichero nuevo: deja el viejo, que aquí
        # simplemente no coincide.
        if not solo_evento:
            estado = self._estado_del_pendiente(objetivo, campaña_id)
            if not self._huella_coincide(estado, huella_guardada):
                descarte.append(
                    f"el estado en {ruta_relativa!r} no coincide con la huella del "
                    "pendiente: la transición no llegó a escribir el estado"
                )
                descarte_referencia = True

        recuperados: list[str] = []
        if not descarte:
            recuperados = self._registrar_evento(campaña_id, eventos)

        # Con huella divergente el descarte es total: ni evento ni referencia,
        # porque no hay estado comitado que respalde ninguna de las dos (marcar
        # un combate que no llegó a disco sería una referencia fantasma).
        # Con huella coincidente sí se replaya la referencia: `marcar` es
        # incondicional (§6-5) y `limpiar` va condicionado por `combate_id`, así
        # que nunca toca un combate ajeno (§6-9, F3).
        referencia = (
            "nada"
            if descarte_referencia
            else self._escribir_referencia(pendiente.get("referencia"), campaña_id)[0]
        )

        destino.unlink(missing_ok=True)
        return ReparacionResultado(
            estado="descartada" if descarte else "recuperada",
            eventos=recuperados,
            descartes=descarte,
            referencia=referencia,
            ruta_pendiente=destino,
        )

    def _leer_pendiente(self, destino: Path) -> dict[str, Any]:
        """Lee el pendiente y normaliza el `null` del campo `referencia`.

        `json.dumps` de un `None` produce `null`; al recargar hay que volver a
        `None` para que el esquema de `Evento` (`extra="forbid"`) no lo rechace.
        """
        crudo = json.loads(destino.read_text(encoding="utf-8"))
        if isinstance(crudo, dict) and crudo.get("referencia") is None:
            crudo.pop("referencia", None)
        return crudo

    def _eventos_del_pendiente(self, objetivo: dict[str, Any], destino: Path) -> list[Evento]:
        crudo = objetivo.get("eventos")
        if not isinstance(crudo, list) or not crudo:
            raise TransicionPendienteNoResolvible(
                f"el pendiente {destino} no lista eventos; revisión manual (no se "
                "inventan eventos para completar la auditoría)"
            )
        try:
            return [Evento.model_validate(item) for item in crudo]
        except ValidationError as e:
            raise TransicionPendienteNoResolvible(
                f"los eventos del pendiente {destino} no cumplen el esquema ({e}); revisión manual"
            ) from e

    def _estado_del_pendiente(self, objetivo: dict[str, Any], campaña_id: str) -> str | None:
        """Texto del estado objetivo del pendiente, o `None` si no existe fichero.

        Se separa la lectura de la comparación porque un fallo de lectura **no** es
        evidencia de que el estado no se escribió: interpretar un `OSError` como
        «huella divergente» borraría el pendiente y descartaría el evento de un
        estado que sí se comitó. Solo una lectura válida autoriza recuperar o
        descartar; sin ella se aborta y el pendiente se conserva.
        """
        ruta_rel = objetivo.get("ruta_rel")
        if not isinstance(ruta_rel, str) or not ruta_rel:
            raise TransicionPendienteNoResolvible(
                f"el pendiente de la campaña {campaña_id!r} no declara una `ruta_rel` de "
                "estado válida; revisión manual"
            )
        ruta = self._ruta_del_pendiente(ruta_rel, campaña_id)
        if not ruta.is_file():
            return None
        try:
            return ruta.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            raise TransicionPendienteNoResolvible(
                f"no se puede leer el estado {ruta} para reparar la transición de "
                f"{campaña_id!r} ({e}); el pendiente se conserva para revisión manual: "
                "no se descarta ni se recupera a ciegas"
            ) from e

    @staticmethod
    def _huella_coincide(texto: str | None, huella: Any) -> bool:
        """¿El texto leído en disco es exactamente el que la transición comitó?

        Comparación byte a byte contra la huella del pendiente. Un texto `None`
        (estado ausente) nunca coincide: el paso 3 no escribió.
        """
        if not isinstance(huella, str) or texto is None:
            return False
        return _huella(texto) == huella

    def _aplicar_referencia(self, referencia: Any, campaña_id: str) -> str:
        """Paso 4 en vivo de la transición: escribe `activo.json` **antes** del append.

        Delega en `_escribir_referencia` — la misma función que usa `reparar` — a
        propósito: el puntero debe quedar aplicado junto al estado que lo
        motiva, en el commit y en la reparación, con la misma condición.

        Por qué el paso 4 precede al paso 5 y no al revés: `activo.json` no es un
        detalle interno del conmutador sino el puntero que consultan
        `combate.estado`, `contexto_operativo` y `SesionInteractiva` para
        «¿hay combate?» (`nucleo/bucle.py:462`, `contexto_operativo.py:41`), y
        `combate.iniciar_combate` para rechazar un segundo combate
        (`herramientas/combate.py:426-432`). Diferirlo a la reparación haría que
        tras un `iniciar_combate` comitado el jugador viera «no hay combate
        activo» y pudiera abrir otro: eso sí es un cambio observable de
        comportamiento, que §8 prohibe.

        Y por eso `limpiar` no puede quedar diferido tampoco: terminar un combate
        es precisamente retirar el puntero; aplazarlo dejaría el puntero apuntando
        a un combate `terminado` hasta la próxima reparación, que puede no llegar
        nunca si no hay más transiciones ni se reinicia la sesión.
        """
        return self._escribir_referencia(referencia, campaña_id)[0]

    def _escribir_referencia(self, referencia: Any, campaña_id: str) -> tuple[str, Any]:
        """Escribe la referencia `activo.json` (F3: condicion por `combate_id`).

        - `marcar`: **incondicional** (reescritura idéntica inocua; el único otro
          escritor de la referencia sería otra transición, que exige paso 0 libre)
          — §6-5.
        - `limpiar`: **solo si `activo.json` existe y su `combate_id` es igual a
          `referencia.combate_id`**, replicando la condición viva de
          `herramientas/combate.py:676-678`. Así un pendiente antiguo nunca borra el
          combate activo de otra transición — §6-6, criterio §12-9.

        Comparten cuerpo el commit (paso 4) y `reparar`, que la llama directamente
        para no depender del conmutador que está reparando. Devuelve
        `(veredicto, referencia)`: `nada` | `aplicada` | `omitida`.
        """
        if not referencia:
            return "nada", None
        if self.combate_gestor is None:
            raise TransicionInterrumpida(
                "la transición necesita el GestorCombateNarrativo para reconstruir la "
                "referencia de combate activo"
            )
        accion = referencia.get("accion")
        combate_id = referencia.get("combate_id")
        destino = self.combate_gestor.ruta_activo(campaña_id)
        if accion == "marcar":
            # Replay incondicional (§6-5): el único otro escritor de la referencia
            # es otra transición, que exige paso 0 libre.
            self.combate_gestor.marcar_activo_por_id(campaña_id, combate_id)
            return "aplicada", referencia
        if accion == "limpiar":
            # Condición viva de `combate.terminar` (herramientas/combate.py): solo
            # se limpia si el activo ES este combate. Un pendiente antiguo nunca
            # borra el combate activo de otra transición (§6-9, F3).
            if not destino.is_file():
                return "nada", referencia
            if self.combate_gestor.combate_activo_id(campaña_id) != combate_id:
                return "omitida", referencia
            self.combate_gestor.limpiar_activo(campaña_id)
            return "aplicada", referencia
        raise TransicionInterrumpida(f"acción de referencia desconocida: {accion!r}")

    # -- Validación (paso 1) --------------------------------------------------

    def _validar(self, modelo: BaseModel, texto: str) -> str:
        """Round-trip pydantic sobre el **texto** que se va a escribir (I-3).

        Se valida lo que realmente se persiste (`texto`), no el objeto en
        memoria: si el texto no decodifica contra el esquema, la transición se
        aborta antes del paso 2 (cero escrituras, cero eventos, cero pendiente).
        """
        tipo = type(modelo)
        try:
            tipo.model_validate_json(texto)
        except ValidationError as e:
            raise TransicionInterrumpida(
                f"candidato {tipo.__name__} inválido antes de persistir: {e}"
            ) from e
        return texto

    def _preparar(self, campaña_id: str, eventos: Sequence[Evento]) -> list[Evento]:
        """Paso 0 + contrato de eventos, todo antes de la primera escritura.

        Además de exigir ≥1 evento (I-2), comprueba la divergencia de `id` aquí:
        un `id` ya registrado con otro payload debe abortar con **cero**
        escrituras, no descubrirse a mitad del commit cuando ya hay un evento
        apendado y otro no.
        """
        self._asegurar_libre(campaña_id)
        lista = list(eventos)
        if not lista:
            raise ValueError(
                "toda mutación de estado exige al menos un evento (I-2); usa "
                "registrar_evento para un evento sin mutación"
            )
        self._assert_lote_con_ids_unicos(lista)
        self.registro_eventos.assert_no_divergentes(campaña_id, lista)
        return lista

    @staticmethod
    def _assert_lote_con_ids_unicos(eventos: Sequence[Evento]) -> None:
        """Ningún `id` puede repetirse **dentro** del lote de un mismo commit.

        `assert_no_divergentes` compara contra el log ya persistido; esta
        comprobación compara el lote consigo mismo, y sin ella el commit se
        autodestruía: el dedupe del paso 5 es por `id` (`_apendar_pendientes`
        continua si `contiene_id`), así que dos eventos del mismo lote con el mismo
        `id` escribían solo el primero, el pendiente se fazia con `unlink` y quedaba
        un estado mutado con la mitad de sus eventos. Ese agujero no es recuperable
        por `reparar`, porque el pendiente ya no existe: es I-5 roto desde dentro.

        Rechaza también el duplicado idéntico. Podría parecer inocuo ("escrbiría el
        mismo hecho dos veces") pero no lo es: el lote forma parte del contrato de la
        operación, y un `id` repetido significa que quien llama construyó mal el lote
        (normalmente un `+` de listas o un `model_copy` sin nuevo `id`). Fallar aqui
        cuesta un `EventoDivergente` con **cero** escrituras; dejarlo pasar cuesta un
        evento perdido en silencio.
        """
        vistos: dict[str, Evento] = {}
        for ev in eventos:
            previo = vistos.get(ev.id)
            if previo is not None:
                raise EventoDivergente(
                    f"el lote de esta transición repite el evento {ev.id!r}"
                    + (
                        " con payloads distintos"
                        if previo.model_dump_json() != ev.model_dump_json()
                        else " (el mismo evento dos veces)"
                    )
                    + "; cada evento de un commit necesita un `id` unico (I-5)"
                )
            vistos[ev.id] = ev

    def _nombre_tool(self, eventos: Sequence[Evento], por_defecto: str) -> str:
        """Herramienta que aparece en el pendiente: la del primer evento que la
        declare; si ninguno la declara, la del subsistema por defecto."""
        for evento in eventos:
            if evento.tool:
                return evento.tool
        return por_defecto

    @staticmethod
    def _ruta_relativa(base: Path, *partes: str) -> str:
        return "/".join([*(Path(p).as_posix() for p in partes[:-1]), Path(partes[-1]).name])

    def _ruta_del_pendiente(self, ruta_rel: str, campaña_id: str) -> Path:
        """Resuelve la `ruta_rel` del pendiente contra el dueño real del fichero.

        El pendiente declara una ruta **relativa a la campaña**, y la campaña es
        una sola en disco aunque tres gestores distintos la escriban:
        `GestorEstado` (fichas, `estado_partida.json`), `GestorCombateNarrativo`
        (`combates/`) y `GestorEntidadesNarrativas` (`entidades/`). Cada escritor
        tiene además su propia raiz configurable, así que resolver siempre contra
        `self.gestor.raiz` funcionaría mientras los tres compartan raiz (todos los
        tests y el bucle actual) y dejaría de funcionar en cuanto una campaña
        descentralizara sus ficheros: la reparación leería una huella ausente,
        «descartaría» una transición que sí se comitó y perdería su evento.

        Por eso el prefijo manda: cada caso pregunta la ruta al gestor que ese
        fichero le pertenece, exactamente el mismo al que el commit le escribió.
        """
        partes = Path(ruta_rel).parts
        if partes and partes[0] == _ESCRITORES_COMBATE:
            if self.combate_gestor is None:
                raise TransicionPendienteNoResolvible(
                    f"el pendiente {ruta_rel!r} es un combate y la transición no tiene "
                    "GestorCombateNarrativo inyectado; no se adivina su raiz: revisión "
                    f"manual del pendiente de {campaña_id!r}"
                )
            return self.combate_gestor._ruta_combate(campaña_id, Path(partes[-1]).stem)
        if partes and partes[0] == _ESCRITORES_ENTIDAD:
            if self.entidades_gestor is None:
                raise TransicionPendienteNoResolvible(
                    f"el pendiente {ruta_rel!r} es una entidad y la transición no tiene "
                    "GestorEntidadesNarrativas inyectado; no se adivina su raiz: revisión "
                    f"manual del pendiente de {campaña_id!r}"
                )
            return self._ruta_entidad(
                self.entidades_gestor,
                campaña_id,
                self._escritor_del_pendiente(Path(partes[-1]).name),
            )
        if partes and partes[0] == _ESCRITORES_ESTADO:
            return self.gestor.ruta_estado_partida(campaña_id)
        return self.gestor.ruta_campaña(campaña_id) / ruta_rel

    def _validar_referencia(self, referencia: dict[str, Any] | None) -> dict[str, Any] | None:
        if referencia is None:
            return None
        accion = referencia.get("accion")
        if accion not in _ACCIONES_REFERENCIA:
            raise ValueError(f"'accion' de referencia debe ser una de {_ACCIONES_REFERENCIA}")
        combate_id = referencia.get("combate_id")
        if not isinstance(combate_id, str) or not combate_id:
            raise ValueError("'combate_id' de referencia debe ser un string no vacío")
        return {"accion": accion, "combate_id": combate_id}

    # -- Paso 2: pendiente ----------------------------------------------------

    def _abrir(
        self,
        campaña_id: str,
        *,
        tool: str,
        ruta_rel: str,
        huella: str | None,
        eventos: Sequence[Evento],
        referencia: dict[str, Any] | None = None,
    ) -> Path:
        destino = self.ruta_pendiente(campaña_id)
        try:
            self._escribir_pendiente(
                destino,
                self._texto_pendiente(
                    campaña_id,
                    tool=tool,
                    ruta_rel=ruta_rel,
                    huella=huella,
                    eventos=eventos,
                    referencia=referencia,
                ),
            )
        except FileExistsError as e:
            # Otro escritor creó un pendiente entre el paso 0 y el paso 2: nunca
            # se sobrescribe (I-8). Cero escrituras de estado.
            raise TransicionInterrumpida(
                f"ya hay una transición abierta en la campaña {campaña_id!r}: "
                f"no se sobrescribe {destino}"
            ) from e
        return destino

    def _texto_pendiente(
        self,
        campaña_id: str,
        *,
        tool: str,
        ruta_rel: str,
        huella: str | None,
        eventos: Sequence[Evento],
        referencia: dict[str, Any] | None = None,
        solo_evento: bool = False,
    ) -> str:
        pendiente: dict[str, Any] = {
            "version": 1,
            "campaña_id": campaña_id,
            "tool": tool,
            "abierto_en": _ahora_utc(),
            "target": {
                "ruta_rel": ruta_rel,
                "huella": huella,
                "eventos": [json.loads(ev.model_dump_json()) for ev in eventos],
            },
            "referencia": referencia,
        }
        if solo_evento:
            # Marca explícita para `reparar`: sin `huella` y con `solo_evento` el
            # descarte por huella divergente no aplica (no hay estado que validar).
            pendiente["solo_evento"] = True
        return json.dumps(pendiente, ensure_ascii=False, indent=2)

    def _escribir_pendiente(self, destino: Path, texto: str) -> None:
        """Paso 2: crea el pendiente en exclusividad (`O_EXCL` + `fsync`).

        Un pendiente vivo NUNCA se sobrescribe: `FileExistsError` se traduce a
        `TransicionInterrumpida` en `_abrir`. El archivo `transicion_pendiente.json`
        es el único formato nuevo que introduce R0-03; no es un fichero de estado
        y `reparar` lo elimina al cerrar.
        """
        _crear_exclusivo(destino, texto)

    # -- Pasos 3–4: estado y referencia ---------------------------------------

    def _escribir_estado_ficha(self, campaña_id: str, texto: str, personaje_id: str) -> None:
        """Paso 3 de una transicion de ficha: el escritor atomico del dueno.

        No llama a `GestorEstado.guardar_ficha`: cuando ese metodo esta cableado
        delega de vuelta en `guardar_estado`, y dentro de una transicion eso
        encajaría una segunda escritura del mismo fichero. Aqui el texto ya esta
        validado y huellado, así que se escribe tal cual (con el snapshot
        pre-sobrescritura que aplica el dueño del fichero).
        """
        self.gestor.escribir_ficha_por_texto(campaña_id, personaje_id, texto)

    def _escribir_estado_combate(self, campaña_id: str, texto: str, combate_id: str) -> None:
        """Paso 3 para un combate: el primitivo atómico existente, sin re-dump.

        Se encauza por `GestorCombateNarrativo.guardar_por_texto` (`tmp + fsync +
        replace`) en vez de escribir in-place: una escritura in-place interrumpida
        deja un fichero a medias y una reparación que, al no coincidir la huella,
        descarta una transición que sí había empezado. Con `os.replace` una
        interrupción deja el fichero anterior (o ausente), que es el caso §6-2.
        """
        assert self.combate_gestor is not None  # garantizado en guardar_combate
        self.combate_gestor.guardar_por_texto(campaña_id, combate_id, texto)

    def _escribir_estado_entidad(self, ruta: Path, modelos: Sequence[EntidadBase]) -> None:
        """Paso 3 para una entidad: el primitivo atómico del dueño del fichero.

        El texto ya quedó validado y huellado en `_proyectar_entidad`, así que se
        escribe tal cual: recargar y re-serializar aquí produciría un fichero
        distinto del huellado, y `reparar` descartaría una transición comitada.
        """
        escribir_lista_en(ruta, modelos)

    # -- Paso 5: eventos ------------------------------------------------------

    def _append_evento(self, campaña_id: str, evento: Evento) -> None:
        self.registro_eventos.registrar(campaña_id, evento)

    def _commit(
        self,
        paso: Path,
        eventos: Sequence[Evento],
        *,
        referencia: dict[str, Any] | None = None,
    ) -> None:
        """Pasos 4, 5 y 6: referencia, eventos (dedupe por `id`) y cierre.

        El orden es el §4 y el de la herramienta real (`combate.iniciar_combate`
        guarda el combate y marca el activo antes de appendar, :450-451). El paso 4
        va antes del append porque el puntero es observable por `combate.estado`
        y por el propio `iniciar_combate`, que lo consulta para rechazar un segundo
        combate: diferirlo dejaría visible «no hay combate activo» tras un inicio
        ya comitado.
        """
        campaña_id = paso.parent.name
        if referencia is not None:
            self._aplicar_referencia(referencia, campaña_id)
        self._apendar_pendientes(campaña_id, eventos)
        self._cerrar(campaña_id)

    # -- Paso 6: cerrar -------------------------------------------------------

    def _cerrar(self, campaña_id: str) -> None:
        """`unlink` del pendiente. Solo se llama en el camino de éxito."""
        self.ruta_pendiente(campaña_id).unlink(missing_ok=True)

    # -- Entidades: validación por proyección ---------------------------------

    def _gestor_entidades(self) -> GestorEntidadesNarrativas:
        gestor = self.entidades_gestor
        if not isinstance(gestor, GestorEntidadesNarrativas):
            raise GestorEntidadesNoCentralizado(
                "guardar_entidad requiere el GestorEntidadesNarrativas inyectado en "
                "GestorTransiciones; sin él no se puede validar la entidad contra el "
                "estado persistido"
            )
        return gestor

    def _proyectar_entidad(
        self,
        campaña_id: str,
        escritor: EscritorEntidad,
        ruta_rel: str,
        entidad: EntidadBase,
    ) -> tuple[str, Path, Sequence[EntidadBase]]:
        """Proyección del fichero de entidades tras el reemplazo por `id`.

        Reproduce la semántica de `GestorEntidadesNarrativas._guardar` para validar y
        calcular la huella del **fichero completo** (la unidad que se escribe y la que
        contrasta `reparar`) sin invocar métodos del gestor por nombre dinámico. Ruta,
        reemplazo y serialización salen todos de `estado/entidades.py`, el mismo camino
        que pisa el adaptador cuando no hay conmutador: si las dos rutas divergieran, la
        huella del pendiente nunca coincidiría con el disco y la reparación descartaría
        transiciones que sí se comitaron.
        """
        gestor = self._gestor_entidades()
        self._validar_ruta_entidad(escritor, ruta_rel)
        ruta = self._ruta_entidad(gestor, campaña_id, escritor)
        # `escritor` ya es la clave de dominio: quien llama puede haber pasado el
        # nombre del metodo, y las tablas de abajo se indexan por la clave.
        self._validar_tipo_entidad(entidad, escritor, ruta_rel)
        proyeccion = [pnj_desde_crudo(item) for item in entidades_crudas_en(ruta)]
        # La entidad candidata entra como su subtipo concreto, decodificada de su
        # propio texto validado: el reemplazo por `id`, el ordenamiento por
        # `importancia`/`nombre` y la serialización necesitan objetos tipados reales.
        entidad_nueva = pnj_desde_crudo(
            json.loads(self._validar(entidad, entidad.model_dump_json()))
        )
        modelos = proyeccion_de_lista(proyeccion, entidad_nueva)
        # Validación por proyección sobre el TEXTO serializado (I-3): la lista
        # completa que va a disco debe decodificar, entidad por entidad, contra
        # su subtipo (`EntidadBase` es `extra="forbid"`).
        texto = texto_lista_de(modelos)
        for item in json.loads(texto):
            pnj_desde_crudo(item)
        return texto, ruta, modelos

    @staticmethod
    def _validar_ruta_entidad(escritor: EscritorEntidad, ruta_rel: str) -> None:
        """La `ruta_rel` declarada debe ser la de la tabla para ese método.

        La tabla manda sobre lo que pidió quien llama: un pendiente que huella un
        fichero distinto del que realmente se escribe es irrecuperable, y un `Lugar`
        escrito en `pistas.json` mezclaría subtipos que el lector ya no decodifica.
        """
        esperada = _RUTA_REL_ENTIDAD[escritor]
        if ruta_rel != esperada:
            raise TransicionInterrumpida(
                f"'ruta_rel' de entidad debe ser {esperada}, no {ruta_rel!r}"
            )

    @staticmethod
    def _validar_tipo_entidad(
        entidad: EntidadBase, escritor: EscritorEntidad, ruta_rel: str
    ) -> None:
        """El esquema declarado debe coincidir con el fichero de destino.

        La tabla de `estado/entidades.py` es la única fuente: si una tool pidiera
        escribir un `Lugar` en `pistas.json`, se rechaza antes de tocar disco.
        """
        esquema = ESQUEMAS_ENTIDAD[escritor]
        if not isinstance(entidad, esquema):
            raise TransicionInterrumpida(
                f"{type(entidad).__name__} no puede guardarse en {ruta_rel!r}: la tabla de "
                f"entidades exige {esquema.__name__}"
            )

    @staticmethod
    def _ruta_entidad(
        gestor: GestorEntidadesNarrativas, campaña_id: str, escritor: EscritorEntidad
    ) -> Path:
        """El fichero real de la entidad, preguntado a su dueño.

        No se recomponer el camino a mano: el gestor tiene su propia raiz, y una
        huella calculada sobre otra ruta daría «ausente» en la reparación y
        descartaría una transición que sí se comitó.
        """
        return ruta_de_entidad(gestor, campaña_id, escritor)

    @staticmethod
    def _escritor_del_pendiente(fichero: str) -> EscritorEntidad:
        """El tipo de entidad cuyo fichero declara el pendiente.

        El pendiente solo lleva el nombre del fichero (`pnj.json`) y la tabla lo
        resuelve. Un fichero que la tabla no conoce es un pendiente ilegible: la
        reparación no adivina a qué entidad pertenece.
        """
        for escritor, nombre in FICHEROS_ENTIDAD.items():
            if nombre == fichero:
                return escritor
        raise TransicionPendienteNoResolvible(
            f"el pendiente declara {fichero!r}, que no es el fichero de ninguna entidad "
            "de la tabla: revisión manual"
        )
