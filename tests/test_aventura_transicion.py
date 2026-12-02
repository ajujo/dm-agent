"""R1-02 §11.3 — las transiciones de aventura: ciclo, unicidad y recuperación.

Dos mutadores, y son los únicos que pueden mover el `estado` de una aventura:
`guardar_aventura` (crear) y `cambiar_estado_aventura` (el ciclo). Ambos son transiciones
completas de R0-03: `_preparar` (≥1 evento) antes de cualquier escritura, `_validar`
round-trip del **texto**, `_abrir` con `ruta_rel` y huella, escritura, `_commit`.

Lo que hace interesante a este banco no es el protocolo (es el de campaña, espejado) sino
tres cosas:

* **El ciclo está cerrado**: las 11 aristas legales se conmutan, las 25 ilegales dejan los
  **mismos bytes**, cero eventos y cero pendiente (T-5/T-6). El negro mide bytes porque una
  guarda de ciclo que no mide bytes es decorativa.
* **El paso 2b es proporcional**: una meta ilegible cuyo `peek` no es `archivada` bloquea
  (T-16, en sus dos mecanismos), y una meta ilegible que el propio fichero declara
  `archivada` **no** bloquea (T-17). Sin T-17 el bloqueo sería perpetuo con verde.
* **El candidato sale de `model_copy`, que no revalida** (§6.1): la única red es el paso de
  validación, que va antes de abrir el pendiente.

Los fallos modelados son los de S1: excepción entre pasos reparada por un **conmutador
nuevo**. No se simula pérdida de alimentación.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.aventura import (
    TRANSICIONES_DE_AVENTURA,
    Aventura,
    AventuraEstado,
    es_transicion_legal,
)
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstadoInvalido, GestorEstado, texto_aventura_persistido
from dm_agent.estado.transicion import (
    _NOMBRE_META,
    ESCRITOR_AVENTURA,
    GestorTransiciones,
    TransicionInterrumpida,
    _huella,
)

CAMP = "campana_nueva"
AV = "av-1"
DIR_CAMPANAS = "campa" + chr(241) + "as"
NOMBRE_PENDIENTE = "transicion_pendiente.json"

#: Los seis estados como lista, para la matriz 6x6 de T-5/T-6.
ESTADOS = list(AventuraEstado)

#: Aristas legales como LITERAL humano (el mismo de `test_aventura_esquema.py`): derivarlas
#: del módulo probado sería asertar que la tabla coincide consigo misma.
ARISTAS_LEGALES = {
    (AventuraEstado.BORRADOR, AventuraEstado.GENERADA),
    (AventuraEstado.BORRADOR, AventuraEstado.ARCHIVADA),
    (AventuraEstado.GENERADA, AventuraEstado.ACTIVA),
    (AventuraEstado.GENERADA, AventuraEstado.ARCHIVADA),
    (AventuraEstado.ACTIVA, AventuraEstado.PAUSADA),
    (AventuraEstado.ACTIVA, AventuraEstado.COMPLETADA),
    (AventuraEstado.ACTIVA, AventuraEstado.ARCHIVADA),
    (AventuraEstado.PAUSADA, AventuraEstado.ACTIVA),
    (AventuraEstado.PAUSADA, AventuraEstado.COMPLETADA),
    (AventuraEstado.PAUSADA, AventuraEstado.ARCHIVADA),
    (AventuraEstado.COMPLETADA, AventuraEstado.ARCHIVADA),
}

#: Los 36 pares ordenados del producto cartesiano. La particion se hace contra la **consulta
#: del producto** (`es_transicion_legal`), y el **recuento** se aserta contra el literal humano
#: de 11 aristas: con las dos mitades, una tabla de aristas mal declarada es roja (una tabla con
#: una arista de menos deja un par legal en el negro, que el mutador si conmuta), mientras que
#: derivar la lista restando el literal del producto seria una asercion vacia: la lista
#: coincidiria con la tabla por construccion y el test no podria fallar nunca.
PARES = list(itertools.product(ESTADOS, ESTADOS))
PARES_LEGALES_PRODUCTO = [p for p in PARES if es_transicion_legal(*p)]
PARES_IRREGULARES = [p for p in PARES if not es_transicion_legal(*p)]

DATOS: dict[str, Any] = {"id": AV, "campaña_id": CAMP, "nombre": "La cueva del cristal"}


class TransicionQueFallaAlApendar(GestorTransiciones):
    """Caída entre el paso de estado y el de evento (modelo S1).

    Deja la meta escrita, el evento ausente y el pendiente vivo, y devuelve el control: es el
    escenario que `reparar` tiene que cerrar.
    """

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        raise OSError("disco lleno (inyectado)")


def _aventura(**kwargs: Any) -> Aventura:
    return Aventura(**{**DATOS, **kwargs})


def _evento_creada(nombre: str, **kwargs: Any) -> Evento:
    """El evento de creación **como lo construye el llamador** (§8): `nombre`+`estado`.

    Espejo de `_evento_cambio` y con el mismo motivo: el mutador no fabrica eventos, los
    recibe. Fijar la forma en un helper es lo que hace que el test de §8 aserta la
    convención del proyecto y no una invención del banco de pruebas.
    """
    kwargs.setdefault("id", "ev-crear")
    kwargs.setdefault("tool", "aventura.crear")
    return crear_evento(
        "aventura_creada",
        actor="dm",
        datos={"nombre": nombre, "estado": "borrador"},
        **kwargs,
    )


def _evento_cambio(desde: str, hacia: str, **kwargs: Any) -> Evento:
    """El evento del ciclo **como lo construye el llamador** (§8): `desde`/`hacia` en `datos`.

    El mutador no fabrica el evento (lo recibe), así que los datos del evento son del llamador
    y este helper es la única forma de producirlos en la suite. Va como helper y no repetido en
    cada test porque la convención de §8 es una sola y su formulación debe vivir en un sitio.
    """
    kwargs.setdefault("id", "ev-cambio")
    kwargs.setdefault("tool", "aventura.estado")
    return crear_evento(
        "aventura_estado_cambiado",
        actor="dm",
        datos={"desde": desde, "hacia": hacia},
        **kwargs,
    )


def _meta_en(gestor: GestorEstado, estado: str, campaña_id: str = CAMP) -> Path:
    """Escribe la meta **en el estado de partida dado** con el escritor crudo del dueño.

    Es la vía autorizada para montar escenario en este repo (R1-01 hace lo mismo con
    `escribir_meta_por_texto`) y escribe texto **válido** del esquema. Los bancos del producto
    cartesiano (T-5/T-6) la necesitan porque el mutador no admite un estado inicial que no sea
    `borrador`, y recorrer el ciclo hasta el estado de partida mezclaría tantas transiciones
    como aristas faltan para llegar a él.
    """
    return gestor.escribir_meta_aventura_por_texto(
        campaña_id, AV, texto_aventura_persistido(_aventura(estado=estado, campaña_id=campaña_id))
    )


def _propia_ilegible_archivada(gestor: GestorEstado) -> Path:
    """Deja la **propia** aventura ilegible y auto-declarada `archivada`, sin historia.

    Es el único escenario que hace **observable** el exclusor de la propia aventura del paso
    2b: para una meta ilegible **ajena** declarada `archivada` el resultado es idéntico con y
    sin exclusor (lo fija el T-17 parametrizado de abajo), así que borrar la comparación
    `ruta != propia` dejaría la suite entera en verde. Eso es lo que significa que una línea
    sea decorativa, y por eso este caso va aparte y no parametrizado con los otros T-17.

    **Escenario mínimo, sin historia, y por qué no puede ser de otra manera.** Crear es un hecho
    único que no reescribe la meta (T-3) y el log es append-only e inmutable (AGENTS.md §17),
    así que una aventura sana en la historia que luego se pudre solo se monta reescribiendo el
    log, que es justo la edición externa que la guarda de divergencia caza. Lo que sí existe es
    el escenario vacío, y el mutador **no distingue** «nunca hubo historia» de «la historia está
    en otra parte»: lo que se refuta con él es exactamente la decisión de §7.2 y nada más. Que
    el rojo no pueda venir de la divergencia está **asertado** abajo, no comentado.
    """
    return _montar_meta_ilegible(
        gestor.raiz, gestor, AV, {**DATOS, "estado": "archivada", "campo_inesperado": True}
    )


def _previo(i: int, recorrido: list[AventuraEstado]) -> str:
    """Estado del que se sale en el paso `i` del recorrido: `borrador` para el primero."""
    return "borrador" if i == 0 else recorrido[i - 1].value


def _estado_partida() -> EstadoPartida:
    """Estado de partida mínimo: lo que el escalón sin eventos sí admite (espejo de T)."""
    return EstadoPartida(id="estado-1", campaña_id=CAMP)


def _evento(tipo: str = "aventura_creada", **kwargs: Any) -> Evento:
    kwargs.setdefault("actor", "dm")
    return crear_evento(tipo, **kwargs)


def _ruta_campana(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return tmp_path / DIR_CAMPANAS / campaña_id


def _ruta_pendiente(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / NOMBRE_PENDIENTE


def _ruta_log(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / "eventos.jsonl"


def _ruta_meta(tmp_path: Path, aventura_id: str = AV, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / "aventuras" / aventura_id / "meta.json"


def _bytes_meta(tmp_path: Path, aventura_id: str = AV, campaña_id: str = CAMP) -> bytes:
    return _ruta_meta(tmp_path, aventura_id, campaña_id).read_bytes()


def _inventario(tmp_path: Path, campaña_id: str = CAMP) -> list[tuple[Path, bytes]]:
    """Cada **fichero** de la campaña con sus bytes: la huella del disco, no de un fichero.

    La mitad negra del ciclo necesita la huella **completa**: una guarda que «no cambia el
    estado» puede haber escrito el pendiente antes de rechazar, y eso es invisible comparando
    solo `meta.json`. Se limita al directorio de la campaña porque el resto de la raíz no es
    escenario de este banco.
    """
    raiz = _ruta_campana(tmp_path, campaña_id)
    return sorted((p.relative_to(raiz), p.read_bytes()) for p in raiz.rglob("*") if p.is_file())


def _contenido_pendiente(tmp_path: Path, campaña_id: str = CAMP) -> dict:
    return json.loads(_ruta_pendiente(tmp_path, campaña_id).read_text(encoding="utf-8"))


def _montar_meta_ilegible(
    tmp_path: Path,
    gestor: GestorEstado,
    aventura_id: str,
    crudo: object,
    *,
    texto: str | None = None,
) -> Path:
    """Escribe una meta **cruda** (JSON válido o roto) para los escenarios de ilegibilidad.

    Se escribe a mano y no con el escritor del gestor porque el escenario *exige* un fichero
    que el esquema rechaza: cualquier vía validada lo habría rechazado antes de escribirlo.
    """
    destino = _ruta_meta(tmp_path, aventura_id)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if texto is None:
        texto = json.dumps(crudo, ensure_ascii=False)
    destino.write_text(texto, encoding="utf-8")
    return destino


def _creada(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    *,
    estado: AventuraEstado = AventuraEstado.BORRADOR,
    **kwargs: Any,
) -> Aventura:
    """Montaje de escenario: la aventura ya existente en el estado que pida el test.

    `estado` **no** es un parámetro de `guardar_aventura` (nacer ya jugado está prohibido por
    el propio conmutador, T-4), así que para montar una aventura en otro estado hay que escribir
    su meta con el escritor crudo del dueño y **recargarla**, que es la vía autorizada para
    montar escenario. Devolver el modelo **recargado de disco** (no el construido en memoria) es
    lo que hace que el blanco de un test que compara huellas no difiera por `creado_en`.
    """
    if estado is AventuraEstado.BORRADOR and not kwargs.get("_crudo"):
        aventura = _aventura(**{k: v for k, v in kwargs.items() if k != "_crudo"})
        return transiciones.guardar_aventura(
            aventura, [_evento_creada(aventura.nombre, tool="aventura.crear")]
        )
    datos = {k: v for k, v in kwargs.items() if k != "_crudo"}
    gestor.escribir_meta_aventura_por_texto(
        CAMP,
        AV,
        texto_aventura_persistido(_aventura(estado=estado, **datos)),
    )
    cargada = gestor.cargar_aventura(CAMP, AV)
    assert cargada is not None and cargada.estado is estado
    return cargada


@pytest.fixture
def gestor(tmp_path: Path) -> GestorEstado:
    return GestorEstado(tmp_path)


@pytest.fixture
def registro_eventos(tmp_path: Path) -> RegistroEventosEstado:
    return RegistroEventosEstado(tmp_path)


@pytest.fixture
def transiciones(
    tmp_path: Path, gestor: GestorEstado, registro_eventos: RegistroEventosEstado
) -> GestorTransiciones:
    # Sin `combate_gestor` a propósito: una transición de aventura no escribe referencia y un
    # conmutador que no puede escribir `activo.json` es la prueba de que no hace falta ampliar
    # nada para admitir `referencia=None`.
    return GestorTransiciones(gestor, registro_eventos)


# -- T-1: orden observable ----------------------------------------------------


def test_t1_el_orden_observable_es_pendiente_meta_evento_unlink(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
    monkeypatch,
):
    """§7.1 T-1: ningún paso se hace fuera de orden, y el resultado es el del serializador.

    El orden **es** la garantía: con el estado antes del pendiente una caída no deja nada que
    reparar; con el evento antes del estado el log afirmaría una aventura ausente.
    """
    orden: list[str] = []
    original_pendiente = transiciones._escribir_pendiente

    def spy_pendiente(destino: Path, texto: str) -> None:
        orden.append("pendiente")
        return original_pendiente(destino, texto)

    def spy_estado(campaña_id: str, aventura_id: str, texto: str) -> Path:
        orden.append("meta")
        return GestorEstado.escribir_meta_aventura_por_texto(gestor, campaña_id, aventura_id, texto)

    def spy_evento(campaña_id: str, ev: Evento) -> None:
        orden.append("evento")
        return RegistroEventosEstado.registrar(registro_eventos, campaña_id, ev)

    def spy_unlink(campaña_id: str) -> None:
        orden.append("unlink")
        return GestorTransiciones._cerrar(transiciones, campaña_id)

    monkeypatch.setattr(transiciones, "_escribir_pendiente", spy_pendiente)
    monkeypatch.setattr(gestor, "escribir_meta_aventura_por_texto", spy_estado)
    monkeypatch.setattr(transiciones, "_append_evento", spy_evento)
    monkeypatch.setattr(transiciones, "_cerrar", spy_unlink)

    ev = _evento_creada(nombre="La cueva del cristal", id="ev-orden", tool="aventura.crear")
    resultado = transiciones.guardar_aventura(_aventura(), [ev])

    assert orden == ["pendiente", "meta", "evento", "unlink"]
    assert resultado.estado is AventuraEstado.BORRADOR
    assert _bytes_meta(tmp_path) == texto_aventura_persistido(resultado).encode("utf-8")
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()


# -- T-2: cero eventos, cero escrituras ---------------------------------------


def test_t2_sin_eventos_no_se_crea_la_aventura(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """A-5 / C-5: `ValueError` de `_preparar` con **cero** escrituras.

    Cero escrituras es el assert que importa: un mutador que validara el lote *después* de
    abrir el pendiente dejaría una aventura prometida y sin hecho. Aquí no hay `aventuras/`,
    no hay `eventos.jsonl` y no hay pendiente.
    """
    with pytest.raises(ValueError, match="al menos un evento"):
        transiciones.guardar_aventura(_aventura(), [])

    assert not (_ruta_campana(tmp_path) / "aventuras").exists()
    assert not _ruta_log(tmp_path).exists()
    assert not _ruta_pendiente(tmp_path).exists()
    assert gestor.listar_aventuras(CAMP) == []
    assert gestor.aventuras_ilegibles(CAMP) == []


# -- T-3: crear dos veces -----------------------------------------------------


def test_t3_crear_dos_veces_deja_los_mismos_bytes_y_un_solo_evento(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
):
    """Crear es un hecho único: la segunda creación es roja y no toca ni meta ni log.

    Idénticos byte a byte, no «cargan igual»: reescribir la meta conservaría el nombre viejo
    pero cambiaría `creado_en`, y un `aventura_creada` repetido afirmaría dos veces un hecho
    que pasó una vez.

    Las **dos** mitades van juntas y la segunda no es opcional. Sin la primera, crear dos veces
    reescribe la meta y añade un segundo `aventura_creada`, y la única aserción capaz de verlo es
    la comparación de bytes: tras la reescritura la meta **sigue cargando** como modelo válido,
    así que ninguna lectura la delata (lo mide
    `test_refuta_la_guarda_de_pre_existencia_de_la_creacion`). Sin la segunda, una creación que sí
    rechaza pero abre el pendiente antes de rechazar deja un `transicion_pendiente.json` en
    disco: el mismo defecto que T-6 mide por bytes, introducido aquí por la guarda propia.
    """
    _creada(tmp_path, transiciones, gestor)
    meta_original = _bytes_meta(tmp_path)
    log_original = _ruta_log(tmp_path).read_bytes()

    with pytest.raises(TransicionInterrumpida, match="ya existe"):
        transiciones.guardar_aventura(
            _aventura(nombre="Otro nombre"), [_evento(id="ev-dos", tipo="aventura_creada")]
        )

    assert _bytes_meta(tmp_path) == meta_original
    assert _ruta_log(tmp_path).read_bytes() == log_original
    assert not _ruta_pendiente(tmp_path).exists()
    assert len(registro_eventos.listar(CAMP)) == 1


# -- T-4: nacer ya jugado -----------------------------------------------------


@pytest.mark.parametrize(
    "estado",
    [
        AventuraEstado.GENERADA,
        AventuraEstado.ACTIVA,
        AventuraEstado.PAUSADA,
        AventuraEstado.COMPLETADA,
        AventuraEstado.ARCHIVADA,
    ],
)
def test_t4_nacer_en_un_estado_que_no_es_borrador_se_rechaza(
    tmp_path: Path, transiciones: GestorTransiciones, estado: AventuraEstado
):
    """§7.1: `estado != BORRADOR` al crear → `TransicionInterrumpida`, cero escrituras.

    Se lista el rechazo para **cada** uno de los otros cinco estados en lugar de uno solo:
    una guarda que solo rechazara `activa` pasaría los otros cuatro. Y el orden del rechazo
    importa: el assert de cero escrituras es lo que prueba que va antes del pendiente.
    """
    with pytest.raises(TransicionInterrumpida, match="no se nace"):
        transiciones.guardar_aventura(_aventura(estado=estado), [_evento(id="ev-nacer")])

    assert not _ruta_meta(tmp_path).exists()
    assert not _ruta_pendiente(tmp_path).exists()
    assert not _ruta_log(tmp_path).exists()


# -- T-5 / T-6: la matriz completa --------------------------------------------


@pytest.mark.parametrize(
    "desde,hasta", sorted(ARISTAS_LEGALES, key=lambda par: (par[0].value, par[1].value))
)
def test_t5_las_once_aristas_legales_se_conmutan_con_exactamente_un_evento(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
    desde: AventuraEstado,
    hasta: AventuraEstado,
):
    """A-3 / C-3 (mitad blanca): cada arista legal se conmuta con **exactamente 1** evento.

    El escenario se monta escribiendo la meta en el estado `desde` con el escritor crudo (que
    es la vía autorizada para montar escenario) porque no hay forma de *llegar* a ciertos
    estados sin recorrer el ciclo, y el test quiere aislar **una** arista.

    Se aserta además que `es_transicion_legal` está de acuerdo con la transición real: si la
    consulta dijera `False` y el conmutador dejara pasar, habría dos criterios del ciclo.
    """
    # Aserto de cordura del tamano de la matriz: el recuento legal se casa con el literal
    # humano, y los tres numeros juntos (36 / 11 / 25) no pueden divergir del grafo.
    assert len(PARES) == 36
    assert len(PARES_LEGALES_PRODUCTO) == len(ARISTAS_LEGALES) == 11
    assert len(PARES_IRREGULARES) == 25
    assert es_transicion_legal(desde, hasta) is True
    # El escenario lo monta el **escritor crudo del dueño**, no el mutador: `estado` no es
    # parámetro de `guardar_aventura` (T-4) y llegar a `completada` costaría cinco aristas, con
    # lo que el banco mezclaría cinco hechos con el que quiere aislar. El texto escrito es
    # **válido**, así que lo único ilegítimo del escenario es el estado de partida: la variable.
    _meta_en(gestor, desde.value)
    ev = _evento_cambio(desde.value, hasta.value)

    resultado = transiciones.cambiar_estado_aventura(CAMP, AV, hasta, [ev])

    assert resultado.estado is hasta
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()
    assert _bytes_meta(tmp_path) == texto_aventura_persistido(resultado).encode("utf-8")


@pytest.mark.parametrize("desde,hasta", PARES_IRREGULARES)
def test_t6_las_veinticinco_aristas_irregulares_no_escriben_nada(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
    desde: AventuraEstado,
    hasta: AventuraEstado,
):
    """A-3 / C-3 (mitad negra): los **25** pares quedan bloqueados con los **mismos bytes**.

    Se miden **bytes**, no «no cambió el estado»: la guarda de ciclo no es decorativa porque
    un `TransicionInterrumpida` que llegara después de escribir la meta dejaría una
    escritura sin hecho, y eso solo se ve comparando el fichero. Los tres ceros (bytes,
    eventos, pendiente) son la aserción completa.
    """
    assert len(PARES) == 36
    assert len(PARES_LEGALES_PRODUCTO) == len(ARISTAS_LEGALES) == 11
    assert len(PARES_IRREGULARES) == 25
    assert es_transicion_legal(desde, hasta) is False
    # Mismo montaje que T-5 y por la misma razón: el par de estados es la variable y el
    # escenario es una meta **legible** en el estado de partida.
    _meta_en(gestor, desde.value)
    # La huella se mide **antes y después** contra lo que dejó el montaje, no contra el vacío:
    # montar la meta pasa por el escritor del dueño y eso ya dejó un fichero. Comparar el disco
    # entero (no solo `meta.json`) es lo que delata un pendiente escrito antes del rechazo.
    disco_antes = _inventario(tmp_path)
    n_eventos_antes = len(registro_eventos.listar(CAMP))

    with pytest.raises(TransicionInterrumpida, match="no es una arista"):
        transiciones.cambiar_estado_aventura(
            CAMP, AV, hasta, [_evento_cambio(desde.value, hasta.value)]
        )

    assert _inventario(tmp_path) == disco_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert len(registro_eventos.listar(CAMP)) == n_eventos_antes


# -- T-7: dos activas ---------------------------------------------------------


def test_t7_activar_cuando_outra_ya_esta_activa_es_rojo_y_cero_escrituras(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, registro_eventos
):
    """A-6 / C-4: el conflicto se nombra y no se escribe nada.

    El conflicto se nombra **por id**: un mensaje que dijera «ya hay una activa» sin decir
    cuál no permite corregir el escenario. Y el orden del paso 2b es el que lo hace posible:
    se comprueba contra el universo derivado del FS antes de `_preparar`.
    """
    _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-otra",
        {**DATOS, "id": "av-otra", "estado": "activa"},
    )
    _creada(tmp_path, transiciones, gestor)

    with pytest.raises(TransicionInterrumpida, match="av-otra"):
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.ACTIVA,
            [_evento_cambio("borrador", "activa", id="ev-doble")],
        )

    assert _bytes_meta(tmp_path) == texto_aventura_persistido(
        gestor.cargar_aventura(CAMP, AV)
    ).encode("utf-8")
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-crear"]


# -- T-8: el ciclo no reescribe metadatos inmutables --------------------------


def test_t8_cambiar_el_estado_no_rearma_fecha_nombre_ni_identificador(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """C-6: bytes por campo. Fuerte porque `model_copy(update=…)` **no revalida**.

    Si el candidato se construyera de nuevo (en vez de copiar el modelo leído de disco) el
    `default_factory` de `creado_en` reararía el sello y el cambio de estado escribiría una
    fecha nueva sin que ningún evento lo dijera. Se comparan los campos **persistidos**, no
    los objetos en memoria.
    """
    creada = _creada(tmp_path, transiciones, gestor)
    crudo_antes = json.loads(_bytes_meta(tmp_path).decode("utf-8"))

    resultado = transiciones.cambiar_estado_aventura(
        CAMP,
        AV,
        AventuraEstado.GENERADA,
        [_evento(id="ev-gen", tipo="aventura_estado_cambiado")],
    )
    crudo_despues = json.loads(_bytes_meta(tmp_path).decode("utf-8"))

    assert crudo_despues["creado_en"] == crudo_antes["creado_en"]
    assert crudo_despues["nombre"] == crudo_antes["nombre"]
    assert crudo_despues["id"] == crudo_antes["id"]
    assert crudo_despues["campaña_id"] == crudo_antes["campaña_id"]
    assert crudo_despues["version_schema"] == crudo_antes["version_schema"]
    assert crudo_despues["estado"] == "generada"
    assert resultado == creada.model_copy(update={"estado": AventuraEstado.GENERADA})


# -- T-9: huella --------------------------------------------------------------


def test_t9_la_huella_del_pendiente_es_la_del_texto_que_queda_en_disco(
    tmp_path: Path, transiciones: GestorTransiciones, monkeypatch
):
    """§7.1/§7.2: el pendiente y el fichero huellan **los mismos bytes**.

    Se captura el pendiente sin cambiar lo que escribe: compararla contra un `Aventura()`
    recién construido la haría diferir por `creado_en` (`default_factory`) y su rojo no
    significaría nada.
    """
    guardado: list[dict] = []
    original = transiciones._escribir_pendiente

    def spy(destino: Path, texto: str) -> None:
        guardado.append(json.loads(texto))
        return original(destino, texto)

    monkeypatch.setattr(transiciones, "_escribir_pendiente", spy)
    transiciones.guardar_aventura(_aventura(), [_evento(id="ev-huella", tool="aventura.crear")])

    assert guardado[0]["target"]["ruta_rel"] == f"aventuras/{AV}/meta.json"
    assert guardado[0]["target"]["huella"] == _huella(_bytes_meta(tmp_path).decode("utf-8"))
    assert guardado[0]["referencia"] is None
    assert guardado[0]["tool"] == "aventura.crear"


# -- T-10/T-11/T-12: recuperación --------------------------------------------


def test_t10_un_apend_fallado_deja_el_pendiente_vivo_y_un_conmutador_nuevo_repara(
    tmp_path: Path, registro_eventos
):
    """C-11: la recuperación no depende del conmutador que cayó, y son **exactamente 1** evento.

    El conmutador nuevo es lo que prueba que `reparar` es una ruta autónoma: si necesitara el
    mismo objeto que falló, sería parte del fallo. Se repara **exactamente 1**, no «≥1».
    """
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    perdido = _evento(id="ev-caida")
    with pytest.raises(OSError, match="disco lleno"):
        roto.guardar_aventura(_aventura(), [perdido])

    assert _ruta_pendiente(tmp_path).exists()
    assert _contenido_pendiente(tmp_path)["target"]["ruta_rel"] == f"aventuras/{AV}/meta.json"

    resultado = GestorTransiciones(GestorEstado(tmp_path), registro_eventos).reparar(CAMP)

    assert resultado.estado == "recuperada"
    assert resultado.eventos == [perdido.id]
    assert resultado.referencia == "nada"
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == [perdido.id]


def test_t10_una_transicion_de_ciclo_interrumpida_tambien_se_repara(
    tmp_path: Path, registro_eventos
):
    """La caída en el **ciclo** (no solo en la creación) se repara igual: cero cambios en `_reparar`.

    Es la afirmación de §7.5 verificada por ejecución: la reparación de una transición de
    ciclo usa la misma rama de cierre de `_ruta_del_pendiente` que la de campaña.
    """
    GestorTransiciones(GestorEstado(tmp_path), registro_eventos).guardar_aventura(
        _aventura(), [_evento(id="ev-crear")]
    )
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    perdido = _evento_cambio("borrador", "generada", id="ev-ciclo")
    with pytest.raises(OSError):
        roto.cambiar_estado_aventura(CAMP, AV, AventuraEstado.GENERADA, [perdido])

    resultado = GestorTransiciones(GestorEstado(tmp_path), registro_eventos).reparar(CAMP)

    assert resultado.estado == "recuperada"
    assert resultado.eventos == [perdido.id]
    assert GestorEstado(tmp_path).cargar_aventura(CAMP, AV).estado is AventuraEstado.GENERADA


def test_t11_tres_reparaciones_successivas_son_idempotentes(tmp_path: Path, registro_eventos):
    """I-4 de R0-03: `ausente` desde la segunda; el log no crece."""
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    with pytest.raises(OSError):
        roto.guardar_aventura(_aventura(), [_evento(id="ev-idem")])

    estados = [
        GestorTransiciones(GestorEstado(tmp_path), registro_eventos).reparar(CAMP).estado
        for _ in range(3)
    ]

    assert estados == ["recuperada", "ausente", "ausente"]
    assert len(registro_eventos.listar(CAMP)) == 1


def test_t12_una_huella_alterada_se_descarta_sin_inventar_eventos(tmp_path: Path, registro_eventos):
    """§7.5/C-11: huella que no coincide ⇒ `descartada` y cero eventos fantasma.

    El pendiente se fabrica a mano (es el único modo de obtener el escenario: si la meta ya
    existe, `guardar_aventura` la rechaza antes de abrir el pendiente). Declara la huella del
    texto v1 y los dos `id`: `ev-previo` se apenda y `ev-descartada` no, así que `reparar`
    tiene un `id` ausente que **podría** añadir y no debe.

    Se altera la meta **después** de la caída, que es lo que haría una escritura lateral:
    recuperar a ciegas escribiría un `aventura_creada` sobre una meta que el programa no
    escribió, y un hecho inventado no se puede desaprobar.
    """
    gestor = GestorEstado(tmp_path)
    previo = _evento(id="ev-previo", tipo="aventura_creada")
    ausente = _evento(id="ev-descartada", tipo="aventura_estado_cambiado")
    texto_v1 = texto_aventura_persistido(_aventura())
    _ruta_meta(tmp_path).parent.mkdir(parents=True, exist_ok=True)
    _ruta_meta(tmp_path).write_text(texto_v1, encoding="utf-8")
    registro_eventos.registrar(CAMP, previo)
    _ruta_pendiente(tmp_path).write_text(
        json.dumps(
            {
                "version": 1,
                "campaña_id": CAMP,
                "tool": "aventura.crear",
                "abierto_en": "2026-09-14T00:00:00+00:00",
                "target": {
                    "ruta_rel": f"aventuras/{AV}/meta.json",
                    "huella": _huella(texto_v1),
                    "eventos": [json.loads(ev.model_dump_json()) for ev in (previo, ausente)],
                },
                "referencia": None,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    antes = _ruta_log(tmp_path).read_bytes()
    assert b"ev-descartada" not in antes

    _ruta_meta(tmp_path).write_text('{"id": "otra"}', encoding="utf-8")

    resultado = GestorTransiciones(gestor, registro_eventos).reparar(CAMP)

    assert resultado.estado == "descartada"
    assert resultado.eventos == []
    assert not _ruta_pendiente(tmp_path).exists()
    assert _ruta_log(tmp_path).read_bytes() == antes


# -- T-13: la ruta del pendiente, leída DEL DISCO ------------------------------


def test_t13_el_pendiente_declara_la_ruta_del_fichero_que_escribio_el_paso_de_estado(
    tmp_path: Path, registro_eventos
):
    """C-12: en dos pasos, midiendo el **disco**.

    Paso 1: abrir una transición de aventura y abortarla con un fallo de sistema inyectado en
    el `append`, y leer el fichero del pendiente **de disco** para extraer la `ruta_rel` que
    declara su destino. Paso 2: comprobar que esa ruta leída **es el fichero que el paso de
    escritura dejó** y que la sha de esos bytes coincide con la huella guardada en el propio
    pendiente.

    Comparar dos expresiones propias (lo que hacía la v1) era verde por construcción: aquí
    ambos lados salen del disco.
    """
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    with pytest.raises(OSError):
        roto.guardar_aventura(_aventura(), [_evento(id="ev-ruta")])

    # Paso 1: la ruta relativa la dice el pendiente que está EN DISCO.
    pendiente = _contenido_pendiente(tmp_path)
    ruta_rel = pendiente["target"]["ruta_rel"]
    huella_del_pendiente = pendiente["target"]["huella"]
    assert isinstance(ruta_rel, str) and ruta_rel

    # Paso 2: esa ruta resuelve al fichero que el paso de escritura dejó en disco...
    conmutador = GestorTransiciones(GestorEstado(tmp_path), registro_eventos)
    destino = conmutador._ruta_del_pendiente(ruta_rel, CAMP)
    assert destino.is_file()
    assert destino == _ruta_meta(tmp_path)
    # ...y la sha de **esos bytes** es la huella que el propio pendiente guarda.
    assert _huella(destino.read_text(encoding="utf-8")) == huella_del_pendiente


def test_t13_la_ruta_resuelve_a_aquel_fichero_y_no_a_un_precedente_prestado(
    tmp_path: Path, registro_eventos
):
    """El mismo paso 2 con un `ruta_rel` **mal escrito**: resuelve a otro sitio y se nota.

    `_abrir`/`_texto_pendiente` no validan la forma de `ruta_rel` (hueco declarado §7.5), así
    que la defensa real es esta: si el paso de estado escribiera en `aventuras/av-1/meta.json`
    y el pendiente dijera otra cosa, el paso 2 de T-13 lo delata. Aquí se escribe el
    `ruta_rel` equivocado a propósito y se aserta que **no** es el fichero escrito, que es la
    refutación de que la comparación de arriba sea vacua.
    """
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    with pytest.raises(OSError):
        roto.guardar_aventura(_aventura(), [_evento(id="ev-r2")])

    conmutador = GestorTransiciones(GestorEstado(tmp_path), registro_eventos)
    mal = conmutador._ruta_del_pendiente("aventuras/otra/meta.json", CAMP)
    assert mal != _ruta_meta(tmp_path)
    assert not mal.is_file()
    assert conmutador._ruta_del_pendiente(f"aventuras/{AV}/meta.json", CAMP) == _ruta_meta(tmp_path)


# -- T-14: cardinalidad 1 de pendiente ----------------------------------------


def test_t14_una_transicion_de_aventura_abierta_se_repara_antes_de_guardar_una_ficha(
    tmp_path: Path, gestor: GestorEstado, registro_eventos
):
    """§7.5: transición de aventura abierta + `guardar_ficha` → la de la aventura se repara primero.

    I-8 de R0-03 (cardinalidad 1 pendiente/campaña) es semántica **existente**: este ticket la
    prueba y no la cambia. El conmutador que cae deja el pendiente de la aventura vivo; la
    siguiente operación de la misma campaña (guardar una ficha) lo encuentra en `_asegurar_libre`
    y lo repara antes de escribir nada.
    """
    roto = TransicionQueFallaAlApendar(gestor, registro_eventos)
    perdido = _evento(id="ev-por-reparar")
    with pytest.raises(OSError):
        roto.guardar_aventura(_aventura(), [perdido])
    assert _ruta_pendiente(tmp_path).exists()

    # Otro conmutador, cableado al mismo gestor, hace la operación siguiente.
    conmutador = GestorTransiciones(gestor, registro_eventos)
    ficha = Ficha.model_validate(
        {
            "id": "pj_x",
            "nombre": "Ajen",
            "clase": "Guerrero",
            "nivel": 1,
            "raza": "Humano",
            "trasfondo": "Naufrago",
            "atributos": {
                "fuerza": 16,
                "destreza": 12,
                "constitucion": 14,
                "inteligencia": 10,
                "sabiduria": 11,
                "carisma": 8,
            },
            "hp_max": 10,
            "hp_actual": 10,
            "ca": 16,
            "bonificador_competencia": 2,
            "xp": 0,
        }
    )
    conmutador.guardar_ficha(CAMP, ficha, [_evento(id="ev-ficha", tipo="ficha_guardada")])

    assert not _ruta_pendiente(tmp_path).exists()
    ids = [e.id for e in registro_eventos.listar(CAMP)]
    assert ids == ["ev-por-reparar", "ev-ficha"]


# -- T-15: la meta declara otra campaña ---------------------------------------


def test_t15_una_meta_que_declara_otra_campana_propaga_el_error_del_lector(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """A-2: la meta de la campaña A declara `campaña_id` B, y el mutador **no** decide sola.

    El escenario se monta escribiendo la meta bajo `aventuras/av-1/` de la campaña A pero
    declarando la campaña B, y abriendo una transición contra ella. Dos cosas se fijan aquí:
    que el mutador propaga el error del lector sin reinterpretar la meta ajena como propia (es
    exactamente el caso que hace necesario el campo `campaña_id`: sin él, la reparación de
    T-15 no podría denunciar una meta ajena, solo releerla como suya), y que no deja pendiente
    ni evento. El caso del **pendiente** que sobrevive a un arranque de otra campaña se repara
    por la misma vía: `_reparar` lee el estado por la `ruta_rel` del pendiente y la lectura es
    la que lo denuncia.
    """
    _montar_meta_ilegible(
        tmp_path, gestor, AV, {**DATOS, "campaña_id": "otra_campana", "estado": "borrador"}
    )

    # El paso 1 del flujo propaga `ErrorEstadoInvalido`, y **no** lo traduce a "no
    # registrada": convertir "no lo entiendo" en "no esta" es el bug que cierra el diseno de
    # dos salidas (§6.4). El mutador no abre pendiente ni apenda porque el paso 1 aborta.
    with pytest.raises(ErrorEstadoInvalido, match="fuera de su camp"):
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.GENERADA,
            [_evento_cambio("borrador", "generada", id="ev-ajena")],
        )

    assert not _ruta_pendiente(tmp_path).exists()
    assert not _ruta_log(tmp_path).exists()
    # Y la denuncia existe: la meta sale por el canal de ilegibles de la campana que la contiene.
    assert gestor.aventuras_ilegibles(CAMP) == [_ruta_meta(tmp_path, AV)]


# -- T-16: el rojo que la v2 perseguía, ahora decidible -----------------------


def test_t16_una_meta_ilegible_que_no_alcanza_a_decir_su_estado_bloquea(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
):
    """A-11 / C-18, caso (a) peek **vacío**: JSON roto o bytes no decodificables.

    El fichero no alcanza a decir qué pretendía, y «no sé si hay una activa» no puede
    responder «no hay ninguna». Se nombran las **rutas** en el mensaje y hay cero escrituras.

    Es el rojo que la v2 perseguía y que la v1 no podía formular: con un lector que aplastaba
    ilegible y ausente en el mismo `None`, este escenario pasaba en verde (N-6).
    """
    _creada(tmp_path, transiciones, gestor)
    assert gestor.listar_aventuras(CAMP)[0].estado is AventuraEstado.BORRADOR

    podrida = _ruta_meta(tmp_path, "av-podrida")
    podrida.parent.mkdir(parents=True, exist_ok=True)
    podrida.write_text("{esto no es json", encoding="utf-8")

    with pytest.raises(TransicionInterrumpida) as excinfo:
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.ACTIVA,
            [_evento(id="ev-activa", tipo="aventura_estado_cambiado")],
        )
    assert str(podrida) in str(excinfo.value)

    # Cero escrituras: la meta de av-1 sigue en borrador, sin pendiente y sin evento nuevo.
    assert gestor.cargar_aventura(CAMP, AV).estado is AventuraEstado.BORRADOR
    assert not _ruta_pendiente(tmp_path).exists()
    assert _ruta_log(tmp_path).read_bytes().count(b"aventura_estado_cambiado") == 0


def test_t16_una_meta_ilegible_de_bytes_no_decodificables_tambien_bloquea(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """Caso (a2): el mismo bloqueo con bytes que no decodifican, no solo JSON roto.

    Son dos subcasos del mismo mecanismo (peek `None`) pero dos caminos de lectura distintos
    dentro del gestor, y el segundo es el que un `except json.JSONDecodeError` a secas dejaría
    escapar como `UnicodeDecodeError` crudo.
    """
    _creada(tmp_path, transiciones, gestor)
    podrida = _ruta_meta(tmp_path, "av-binaria")
    podrida.parent.mkdir(parents=True, exist_ok=True)
    podrida.write_bytes(b'{"estado": "\xff\xfe\xfd"}')

    with pytest.raises(TransicionInterrumpida) as excinfo:
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.ACTIVA,
            [_evento(id="ev-activa", tipo="aventura_estado_cambiado")],
        )
    assert str(podrida) in str(excinfo.value)
    assert not _ruta_pendiente(tmp_path).exists()


def test_t16_una_meta_valida_que_declara_activa_por_outra_causa_bloquea(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """A-11 / C-18, caso (b) peek **`activa`**: JSON **válido** que declara `activa` y es
    inválido por **otra** causa.

    Un «JSON roto declarando `activa`» (redacción de la v3) es incoherente: un JSON roto no
    declara nada. Los dos mecanismos reales son versión no entendida y campo extra, y van los
    dos: son las dos formas en que una aventura puede estar **activa de hecho** y ser invisible
    para el listado tolerante.
    """
    _creada(tmp_path, transiciones, gestor)

    sospechosa = _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-escondida",
        {**DATOS, "id": "av-escondida", "estado": "activa", "version_schema": 99},
    )
    assert sospechosa in gestor.aventuras_ilegibles(CAMP)

    with pytest.raises(TransicionInterrumpida) as excinfo:
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.ACTIVA,
            [_evento(id="ev-activa", tipo="aventura_estado_cambiado")],
        )
    assert str(sospechosa) in str(excinfo.value)
    assert not _ruta_pendiente(tmp_path).exists()


def test_t16_una_meta_valida_con_campo_extra_que_declara_activa_bloquea(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """Caso (b2): el mismo bloqueo por la otra causa de invalidez, **campo extra**.

    `extra="forbid"` y `version_schema` son dos rechazos de esquema distintos; si el paso 2b
    filtrase solo por versión, este caso pasaría en verde.
    """
    _creada(tmp_path, transiciones, gestor)
    sospechosa = _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-extra",
        {**DATOS, "id": "av-extra", "estado": "activa", "puntero": "algo"},
    )

    with pytest.raises(TransicionInterrumpida) as excinfo:
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.ACTIVA,
            [_evento(id="ev-activa", tipo="aventura_estado_cambiado")],
        )
    assert str(sospechosa) in str(excinfo.value)
    assert gestor.cargar_aventura(CAMP, AV).estado is AventuraEstado.BORRADOR
    assert not _ruta_pendiente(tmp_path).exists()


# -- T-17: el blanco que la v2 bloqueaba mal ----------------------------------


@pytest.mark.parametrize(
    "crudo_extra",
    [
        {"version_schema": 99},
        {"campo_inesperado": True},
    ],
    ids=["version-no-entendida", "campo-extra"],
)
def test_t17_una_meta_ilegible_que_se_declara_archivada_no_bloquea(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, crudo_extra: dict
):
    """A-11 / C-18: JSON **válido** que declara `archivada` pero el esquema lo rechaza.

    Aparece en el canal de ilegibles, su peek es `archivada`, **no bloquea**, y activar la
    segunda **sí** funciona. Sin esta prueba el paso 2b era un bloqueo perpetuo con verde: la
    v2 bloqueaba por *toda* meta ilegible y no existe ninguna primitiva de reparación en el
    repo (R-9).

    `archivada` es el único estado que no puede volver a afirmar `activa` (es terminal), y esa
    es la razón de la exención, no un capricho.
    """
    _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    crudo = {**DATOS, "id": "av-muerta", "estado": "archivada", **crudo_extra}
    muerta = _montar_meta_ilegible(tmp_path, gestor, "av-muerta", crudo)

    assert muerta in gestor.aventuras_ilegibles(CAMP)
    assert gestor.estado_en_crudo_aventura(muerta) == "archivada"

    resultado = transiciones.cambiar_estado_aventura(
        CAMP,
        AV,
        AventuraEstado.ACTIVA,
        [_evento_cambio("generada", "activa")],
    )

    assert resultado.estado is AventuraEstado.ACTIVA
    assert gestor.cargar_aventura(CAMP, AV).estado is AventuraEstado.ACTIVA
    # La meta ilegible sigue ahí, denunciada: no se la «reparó» ni se la borró.
    assert gestor.aventuras_ilegibles(CAMP) == [muerta]


def test_t17_una_meta_ilegible_archivada_con_identificador_disonante_tampoco_bloquea(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """Un identificador disonante también es un rechazo de esquema, y el peek no lo cambia.

    T-17 enumera tres causas (versión no entendida, campo extra, identificador disonante); las
    dos primeras van parametrizadas arriba. Esta va aparte porque la disonancia la añade el
    **lector**, no el modelo: si el bloqueo se hubiera montado sobre el error del modelo, o
    sobre el `id` que declara el fichero en vez del nombre del directorio, este caso se colaría.

    La propia aventura se crea en `generada` para que el destino `activa` sea una arista legal:
    si no, el rojo sería por ciclo y no por el paso 2b.
    """
    _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    muerta = _montar_meta_ilegible(
        tmp_path, gestor, "av-muerta", {**DATOS, "id": "otro-id", "estado": "archivada"}
    )

    assert muerta in gestor.aventuras_ilegibles(CAMP)
    assert gestor.estado_en_crudo_aventura(muerta) == "archivada"

    resultado = transiciones.cambiar_estado_aventura(
        CAMP,
        AV,
        AventuraEstado.ACTIVA,
        [_evento_cambio("generada", "activa")],
    )
    assert resultado.estado is AventuraEstado.ACTIVA


def test_t17_la_propia_aventura_ilegible_bloquea_por_lectura_y_no_por_unicidad(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, registro_eventos
):
    """El exclusor de la propia aventura es **la mitad funcional** del paso 2b, no un adorno.

    El paso 2b excluye la propia aventura del universo de ilegibles antes de decidir. El único
    caso en que esa exclusión **decide algo observable** es este: la propia aventura, ilegible y
    auto-declarada `archivada`. Con una ilegible **ajena** las dos formas de la comparación
    devuelven el mismo universo y ningún aserto las separa (lo mide
    `test_refuta_la_forma_del_exclusor_de_la_propia_aventura`), así que en el escenario que la
    suite ya cubría la línea era decorativa.

    **Por qué este test no puede medir el bloqueo de unicidad.** El mutador lee el previo
    **antes** de examinar el universo, y con la propia meta ilegible esa lectura aborta con
    `ErrorEstadoInvalido` (§6.4): convertirlo en «no registrada» sería el bug que §6.4 cierra, y
    dejarlo pasar escribiría una transición sin previo verificado. Medido: con el exclusor
    debilitado a `str(r) != propia` este test **sigue** dando `ErrorEstadoInvalido` en la misma
    línea, porque el paso 2b es inalcanzable desde este disco. Lo que sí cambia es el universo
    sospechoso que el paso 2b vería, y eso se aserta en el otro test, donde el mutador sí llega
    a decidir. Lo que aquí se fija es la **proporcionalidad**: la exención libera el bloqueo de
    unicidad, no la lectura del previo, y el disco queda byte a byte intacto.
    """
    propia = _propia_ilegible_archivada(gestor)
    assert propia in gestor.aventuras_ilegibles(CAMP)
    assert gestor.estado_en_crudo_aventura(propia) == "archivada"
    # Escenario **verificado**, no supuesto: lo único que puede truncar antes del paso 2b es la
    # guarda de divergencia de `_preparar`, y con el log vacío es inalcanzable por construcción.
    assert registro_eventos.listar(CAMP) == []
    disco_antes = _inventario(tmp_path)

    with pytest.raises(ErrorEstadoInvalido):
        transiciones.cambiar_estado_aventura(
            CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("generada", "activa")]
        )

    # Cero escrituras en **toda la campaña**, no solo en la meta: sin eventos previos, cualquier
    # fichero nuevo sería del mutador.
    assert _inventario(tmp_path) == disco_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert registro_eventos.listar(CAMP) == []


def test_t17_una_meta_completada_ilegible_SI_bloquea_y_se_declara_como_decicion(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """La lista de exenciones del paso 2b es **una** y es `archivada` (§7.2, decisión).

    `completada` tampoco puede alcanzar `activa` según el grafo, así que eximirlo también sería
    correcto y más corto de bloqueo. Se excluye **solo** `archivada` porque cada exención extra
    es una decisión sobre un estado que un fichero ilegible afirma por sí mismo. Este test fija
    que la decisión sigue siendo esa: si alguien ampliara la exención, esto es rojo.
    """
    _creada(tmp_path, transiciones, gestor)
    sospechosa = _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-fin",
        {**DATOS, "id": "av-fin", "estado": "completada", "version_schema": 99},
    )

    with pytest.raises(TransicionInterrumpida) as excinfo:
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.ACTIVA,
            [_evento(id="ev-activa", tipo="aventura_estado_cambiado")],
        )
    assert str(sospechosa) in str(excinfo.value)


# -- el token informativo y la tabla del conmutador (A-9) ---------------------


def test_escribir_aventura_es_informativo_y_no_entra_en_las_dos_tablas() -> None:
    """A-9: `ESCRITOR_AVENTURA = "aventuras"` vive **fuera** del vocabulario del conmutador.

    No basta con declararlo: lo que lo hace no-decorativo es comprobar que **no** está en
    `ESCRITORES_ESTADO` (la tabla que sabe resolver el par `_ruta_del_escritor`/
    `_escribir_por_texto`) ni en `ESCRITORES_AUTORIZADOS`. Si entrara, `guardar_estado` —el
    escalón que no puede appender ni un evento— podría escribir una meta de aventura con cero
    hechos, que es la I-4 de R1-01 reproducida en el fichero nuevo.
    """
    from dm_agent.estado import transicion as modulo

    assert ESCRITOR_AVENTURA == "aventuras"
    assert ESCRITOR_AVENTURA not in modulo.ESCRITORES_ESTADO
    assert ESCRITOR_AVENTURA not in modulo.ESCRITORES_AUTORIZADOS


def test_guardar_estado_no_puede_escribir_la_meta_de_una_aventura(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """Y conductualmente: el escalón sin eventos rechaza el token y no escribe nada.

    El assert espejo es obligatorio: un `_ruta_del_escritor` que rechazara **todo** daría
    verde al rojo anterior y dejaría el conmutador inservible.
    """
    with pytest.raises(TransicionInterrumpida, match="escritor no autorizado"):
        transiciones.guardar_estado(CAMP, "aventuras", "meta.json", _aventura())

    assert not _ruta_meta(tmp_path).exists()
    assert not _ruta_pendiente(tmp_path).exists()
    assert not _ruta_log(tmp_path).exists()

    # El escalón sigue vivo para lo que sí admite.
    estado = transiciones.guardar_estado(
        CAMP, "estado_partida", "estado_partida.json", _estado_partida()
    )
    assert estado == gestor.ruta_estado_partida(CAMP)


# -- los dos tipos de evento (A-6 de §8) --------------------------------------


def test_guardar_aventura_emite_el_evento_con_nombre_y_estado_inicial(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
):
    """§8: `aventura_creada` lleva `nombre` y `estado` iniciales en `datos`.

    Las aristas son **datos** del evento, no tipos nuevos: un tipo por arista sería un
    vocabulario de N nombres sin ninguna guarda que lo case contra el árbol.
    """
    transiciones.guardar_aventura(
        _aventura(nombre="La cueva del cristal"),
        [_evento_creada(nombre="La cueva del cristal")],
    )

    [evento] = registro_eventos.listar(CAMP)
    assert evento.tipo == "aventura_creada"
    assert evento.datos == {"nombre": "La cueva del cristal", "estado": "borrador"}


def test_cambiar_estado_emite_desde_y_hacia_como_datos(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    registro_eventos,
):
    """§8: `aventura_estado_cambiado` lleva `desde` y `hacia`, y **nada más**."""
    _creada(tmp_path, transiciones, gestor)
    ev = _evento_cambio("borrador", "generada", id="ev-c")

    transiciones.cambiar_estado_aventura(CAMP, AV, AventuraEstado.GENERADA, [ev])

    [evento] = [e for e in registro_eventos.listar(CAMP) if e.id == "ev-c"]
    assert evento.tipo == "aventura_estado_cambiado"
    assert evento.datos == {"desde": "borrador", "hacia": "generada"}


def test_un_lote_de_dos_eventos_se_apenda_entero_y_un_solo_estado(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, registro_eventos
):
    """El ciclo admite un lote de ≥1 evento: se escriben **los dos** y la meta cambia **una** vez.

    Un mutador que escribiera `eventos[0]` y olvidara el resto dejaría un estado con la mitad
    de sus hechos, y ese agujero no es recuperable por `reparar`.
    """
    _creada(tmp_path, transiciones, gestor)
    a = _evento_cambio("borrador", "generada", id="ev-a")
    b = _evento(id="ev-b", tipo="escena_cerrada")

    transiciones.cambiar_estado_aventura(CAMP, AV, AventuraEstado.GENERADA, [a, b])

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-crear", "ev-a", "ev-b"]
    assert gestor.cargar_aventura(CAMP, AV).estado is AventuraEstado.GENERADA


# -- la ausencia y la ilegibilidad de la propia aventura ----------------------


def test_cambiar_el_estado_de_una_aventura_no_registrada_es_rojo(
    tmp_path: Path, transiciones: GestorTransiciones
):
    """§7.2 paso 1: `previo is None` → «aventura no registrada», con cero escrituras.

    Es el caso de ausencia, y tiene que ser un **bloqueo con mensaje**, no la excepción del
    lector: la aventura no existe, que es el caso normal del paso 1.
    """
    with pytest.raises(TransicionInterrumpida, match="no registrada"):
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.GENERADA,
            [_evento_cambio("borrador", "generada", id="ev-x")],
        )

    assert not _ruta_meta(tmp_path).exists()
    assert not _ruta_pendiente(tmp_path).exists()


def test_cambiar_el_estado_de_una_aventura_ilegible_propaga_el_error_del_lector(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """§7.2 paso 1: una meta ilegible de la **propia** aventura propaga `ErrorEstadoInvalido`.

    «No lo entiendo» **no es** «no está»: convertirlo en «no registrada» sería el bug que §6.4
    cierra, aplicado al propio mutador. Se aserta el tipo de excepción del lector, no el de
    transición.
    """
    from dm_agent.estado.gestor import ErrorEstadoInvalido

    _montar_meta_ilegible(tmp_path, gestor, AV, "{no es json")

    with pytest.raises(ErrorEstadoInvalido):
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            AventuraEstado.GENERADA,
            [_evento_cambio("borrador", "generada", id="ev-x")],
        )
    assert not _ruta_pendiente(tmp_path).exists()


def test_cambiar_a_archivada_desde_cualquier_estado_es_legal_y_terminal(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """A-3: `archivada` es alcanzable desde los cinco estados previos y luego nada sale de ella.

    Las dos mitades van juntas: la arista «existe» y la terminalidad «se mantiene». Sin la
    segunda, un grafo con `ARCHIVADA → borrador` pasaría la primera, y la exención del paso 2b
    (que depende de que `archivada` sea terminal) pasaría a ser falsa en silencio.
    """
    for previo in (
        AventuraEstado.BORRADOR,
        AventuraEstado.GENERADA,
        AventuraEstado.ACTIVA,
        AventuraEstado.PAUSADA,
        AventuraEstado.COMPLETADA,
    ):
        campaña = f"campana_{previo.value}"
        crudo = {**DATOS, "campaña_id": campaña, "estado": previo.value}
        destino = gestor.escribir_meta_aventura_por_texto(
            campaña, AV, texto_aventura_persistido(Aventura(**crudo))
        )
        assert destino.is_file()
        resultado = transiciones.cambiar_estado_aventura(
            campaña,
            AV,
            AventuraEstado.ARCHIVADA,
            [_evento_cambio(previo.value, "archivada", id=f"ev-{previo.value}")],
        )
        assert resultado.estado is AventuraEstado.ARCHIVADA

    assert TRANSICIONES_DE_AVENTURA[AventuraEstado.ARCHIVADA] == frozenset()
    for hasta in ESTADOS:
        assert es_transicion_legal(AventuraEstado.ARCHIVADA, hasta) is False

    # Y conductualmente: archivar dos veces **de la misma campaña** es una arista inexistente,
    # no "ya está archivada": la segunda llamada no tiene hecho que registrar.
    with pytest.raises(TransicionInterrumpida, match="no es una arista"):
        transiciones.cambiar_estado_aventura(
            AventuraEstado.COMPLETADA.value and "campana_completada",
            AV,
            AventuraEstado.ARCHIVADA,
            [_evento(id="ev-dos-archivos")],
        )


# -- el ciclo completo, conductual -------------------------------------------


def test_el_recorrido_largo_del_ciclo_conmuta_paso_a_paso(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, registro_eventos
):
    """Recorrido real `borrador → generada → activa → pausada → activa → completada → archivada`.

    Un test por arista (T-5) aserta la arista aislada; este aserta que el conmutador lee el
    estado **desde disco** en cada llamada: si leyera un estado cacheado en memoria, el segundo
    `activa` sería rojo. Y es el recorrido que la exención de `archivada` en el paso 2
    presupone, así que conviene tenerlo ejecutado.
    """
    _creada(tmp_path, transiciones, gestor)
    recorrido = [
        AventuraEstado.GENERADA,
        AventuraEstado.ACTIVA,
        AventuraEstado.PAUSADA,
        AventuraEstado.ACTIVA,
        AventuraEstado.COMPLETADA,
        AventuraEstado.ARCHIVADA,
    ]
    for i, hasta in enumerate(recorrido):
        transiciones.cambiar_estado_aventura(
            CAMP,
            AV,
            hasta,
            [_evento_cambio(_previo(i, recorrido), hasta.value, id=f"ev-{i}")],
        )
        assert gestor.cargar_aventura(CAMP, AV).estado is hasta

    assert len(registro_eventos.listar(CAMP)) == 1 + len(recorrido)
    # Y una vez archivada, el universo ya no puede afirmar `activa`: por eso el paso 2b puede
    # eximirla sin abrir un agujero.
    assert [a for a in gestor.listar_aventuras(CAMP) if a.estado is AventuraEstado.ACTIVA] == []


# -- el paso 2b refutable: su forma incorrecta tiene que ser roja --------------


def test_refuta_el_bloqueo_por_toda_meta_ilegible_de_la_v2(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """Refutacion del **propio paso 2b**: bloquear por *toda* meta ilegible es un rojo.

    No basta con que T-17 este verde: hay que saber que se pone rojo con la violacion
    prevista. Aqui se ejecuta sobre el mismo arbol la formula de la v2 —`sospechosas =
    ilegibles`, sin peek— y se aserta el resultado contrario al del diseno: con ella, la meta
    que el propio fichero declara `archivada` **si** bloquearia, que es el bloqueo perpetuo que
    el review tumbo (N-10): una sola meta podrida congelaria el ciclo para siempre, y no existe
    ninguna primitiva de reparacion en el ticket (R-9).

    La formula de la v2 se reimplementa aqui (no se monkeypatchea el mutador) porque lo que se
    comprueba es la **decision**, no el codigo del mutador: si el predicado de exencion se
    estrecha o se amplfa, la decision que se aserta es la que cambia.
    """
    _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    muerta = _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-muerta",
        {**DATOS, "id": "av-muerta", "estado": "archivada", "version_schema": 99},
    )
    propia = gestor.ruta_meta_aventura(CAMP, AV)

    # La formula de la v2: sin peek, toda ilegible es sospechosa.
    sospechosas_v2 = [r for r in gestor.aventuras_ilegibles(CAMP) if r != propia]
    assert sospechosas_v2 == [muerta]
    # ...y la del ticket: el peek del mismo fichero la exonera porque es terminal.
    assert [
        r
        for r in sospechosas_v2
        if gestor.estado_en_crudo_aventura(r) != AventuraEstado.ARCHIVADA.value
    ] == []

    # Con la formula de la v2 la activacion estaria bloqueada; con la del ticket no.
    resultado = transiciones.cambiar_estado_aventura(
        CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("generada", "activa")]
    )
    assert resultado.estado is AventuraEstado.ACTIVA


def test_refuta_la_falta_de_peek_una_ilegible_sin_estado_sifuera_bloqueada_por_la_v3(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """Refutacion del predicado de la v3: «ilegible y no archivada» **no era decidible**.

    La v3 expresaba el bloqueo sobre lecturas que no existen: `cargar_aventura` lanza sin
    exponer `estado`, `listar_aventuras` descarta la ilegible y `aventuras_ilegibles` devuelve
    **solo la ruta**. Aqui se reproduce la indeterminacion: de las tres lecturas, ninguna dice
    el estado de la meta sospechosa, y el peek del mismo fichero es lo unico que lo decide.
    Sin el peek, el rojo de T-16 no es ni escribible.
    """
    _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    podrida = _ruta_meta(tmp_path, "av-podrida")
    podrida.parent.mkdir(parents=True, exist_ok=True)
    podrida.write_text("{esto no es json", encoding="utf-8")

    ilegibles = gestor.aventuras_ilegibles(CAMP)
    assert ilegibles == [podrida]
    # Ninguna de las otras dos lecturas aporta el estado: el listado la descarta y el lector
    # lanza sin exponerlo.
    assert [a.id for a in gestor.listar_aventuras(CAMP)] == ["av-1"]
    with pytest.raises(ErrorEstadoInvalido):
        gestor.cargar_aventura(CAMP, "av-podrida")
    # Y lo unico decidible es el peek: `None` == el fichero no alcanza a decirlo.
    assert gestor.estado_en_crudo_aventura(podrida) is None

    with pytest.raises(TransicionInterrumpida):
        transiciones.cambiar_estado_aventura(
            CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("generada", "activa")]
        )


# -- matriz de refutaciones: cada guarda, con su defecto **ejecutado** ---------
#
# Las def de esta sección no prueban el producto: prueban que las pruebas de arriba se ponen
# rojas. Montan el defecto como **subclase** (el patrón de `TransicionQueFallaAlApendar` del
# banco: el mismo paso a paso, sin la guarda) y lo ejecutan contra el sistema de ficheros real.
#
# Hacen falta porque a este ticket le pasaron tres veces la misma variante: el exclusor de la
# propia aventura estaba medido como portante (F2-1) y seguía siendo decorativo en su **forma**
# (borrar la comparación dejaba la suite verde); el bloqueo del paso 2b tenía su defecto previsto
# (N-10) pero el escenario que lo exhibe necesita un previo **legible**, que la v2 no
# especificaba; y la guarda de pre-existencia pasaba por probada cuando lo único que la delata es
# comparar bytes.
#
# Las medidas completas se reproducen **desde fuera del repo** (`matriz_refutaciones.sh` siembra
# el defecto en un árbol aislado de `/tmp` y cuenta qué pruebas se ponen rojas): montar copias
# del árbol dentro del repo produce rojos falsos, medido como N-8.


def test_refuta_la_guarda_de_pre_existencia_de_la_creacion(
    tmp_path: Path, gestor: GestorEstado, registro_eventos
):
    """N-16: sin la guarda de pre-existencia, **ninguna lectura** delata la segunda creación.

    Se ejecuta el paso a paso de `guardar_aventura` sin su `if destino.exists()` y se mide el
    resultado: la meta **carga** como modelo válido, con `nombre` y `creado_en` distintos, y el
    log gana un segundo `aventura_creada` porque los `id` son distintos y el dedupe no lo ve.
    Eso es lo que justifica la segunda mitad de T-3: comparar bytes y contar eventos. Un T-3 que
    solo asertara el rechazo sería verde con el defecto puesto.
    """
    transiciones = GestorTransiciones(gestor, registro_eventos)
    _creada(tmp_path, transiciones, gestor)
    bytes_antes = _bytes_meta(tmp_path)
    creado_en_antes = json.loads(bytes_antes)["creado_en"]

    class SinGuardaDePreExistencia(GestorTransiciones):
        """`guardar_aventura` sin su `if destino.exists()`: los mismos cinco pasos, en orden."""

        def crear_de_nuevo(self, aventura, eventos):
            eventos_lista = self._preparar(aventura.campaña_id, eventos)
            texto = self._validar(aventura, texto_aventura_persistido(aventura))
            paso = self._abrir(
                aventura.campaña_id,
                tool="aventura.crear",
                ruta_rel=f"aventuras/{aventura.id}/{_NOMBRE_META}",
                huella=_huella(texto),
                eventos=eventos_lista,
            )
            self.gestor.escribir_meta_aventura_por_texto(aventura.campaña_id, aventura.id, texto)
            self._commit(paso, eventos_lista)
            return self.gestor.cargar_aventura(aventura.campaña_id, aventura.id)

    escrita = SinGuardaDePreExistencia(gestor, registro_eventos).crear_de_nuevo(
        _aventura(nombre="Otro nombre"), [_evento(id="ev-dos", tipo="aventura_creada")]
    )

    # El defecto **carga** como modelo válido: por eso T-3 compara bytes y no «cargó igual».
    assert escrita is not None and escrita.nombre == "Otro nombre"
    assert json.loads(_bytes_meta(tmp_path))["creado_en"] != creado_en_antes
    assert _bytes_meta(tmp_path) != bytes_antes
    # Dos hechos en el log cuando el hecho pasó una vez: el dedupe por `id` no lo impide.
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-crear", "ev-dos"]


def test_refuta_el_bloqueo_por_toda_meta_ilegible_con_previo_legible(
    tmp_path: Path, gestor: GestorEstado, registro_eventos
):
    """N-10 ejecutado: la fórmula de la v2 **congela el ciclo** y la del ticket no.

    El defecto se monta donde es **decidible**, y eso exige un previo legible (la v2 no lo
    especificaba: con la propia meta ilegible el paso 1 aborta y las dos fórmulas dan el mismo
    rojo, que es un escenario sordo). Con la ilegible en una aventura **ajena**:

    * fórmula de la v2 (`sospechosas = ilegibles`, sin peek): `TransicionInterrumpida`, y el
      ciclo queda congelado **para siempre** porque no hay primitiva de reparación (R-9);
    * fórmula del ticket (peek del mismo fichero, `archivada` exonera): la activación ocurre.

    Las dos mitades van en el mismo test porque lo que se mide es la **diferencia** entre las dos
    fórmulas sobre el mismo disco. Un test que solo asertara la del ticket no refuta nada: con
    cero ilegibles las dos fórmulas activan igual.
    """
    transiciones = GestorTransiciones(gestor, registro_eventos)

    def sospechosas_formula_v2(cid: str, aid: str) -> list:
        """`sospechosas = ilegibles`, tal cual la escribió la v2: sin peek, sin exención."""
        propia = gestor.ruta_meta_aventura(cid, aid)
        return [r for r in gestor.aventuras_ilegibles(cid) if r != propia]

    # Propia aventura sana en `generada`; una **ajena** ilegible que se declara archivada. El
    # campo extra es lo que la hace ilegible (`extra="forbid"`, E-5): escribir solo
    # `{"id": "av-muerta", "estado": "archivada"}` sería JSON **válido**, no un fichero que el
    # esquema rechace, y el escenario de un bloqueo por ilegible con cero ilegibles es falso.
    _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-muerta",
        {**DATOS, "id": "av-muerta", "estado": "archivada", "puntero": "av-muerta"},
    )
    assert sospechosas_formula_v2(CAMP, AV) != []
    assert gestor.estado_en_crudo_aventura(_ruta_meta(tmp_path, "av-muerta")) == "archivada"

    # Con la fórmula de la v2 la activación estaría bloqueada (y no hay salida); con la del
    # ticket, el peek exonera la ilegible porque es terminal y la activación ocurre.
    with pytest.raises(TransicionInterrumpida, match="bloqueo de la fórmula de la v2"):
        if sospechosas_formula_v2(CAMP, AV):
            raise TransicionInterrumpida("bloqueo de la fórmula de la v2 (N-10)")
    assert (
        transiciones.cambiar_estado_aventura(
            CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("generada", "activa", id="ev-act")]
        ).estado
        is AventuraEstado.ACTIVA
    )


def test_refuta_la_forma_del_exclusor_de_la_propia_aventura(
    tmp_path: Path, gestor: GestorEstado, registro_eventos
):
    """El exclusor `ruta != propia` se mide por el **universo** que deja, no por el rojo.

    El mutador rechaza de las dos maneras y por puertas distintas, así que asertar «rechaza» es
    decorativo. Lo que se aserta es el universo sospechoso que cada forma produce sobre **el
    mismo disco**:

    * `r != propia` (Path vs Path, la del diseño): la propia aventura queda fuera y `sospechosas`
      queda **vacía** —es terminal, ya no puede volver a afirmar `activa`—;
    * `str(r) != propia` (el defecto medido F2-1/F3-8: `str != Path` es **siempre True**): el
      exclusor no excluye nada y `sospechosas` conserva **la propia** aventura, con lo que el
      paso 2b cortaría antes y con otro mensaje.

    Con la ilegible en una aventura **ajena** las dos formas dejan el **mismo** universo, y por
    eso el exclusor era invisible: ningún aserto del banco lo separaba. El contra-caso está en la
    segunda mitad, con la propia meta ilegible, y es lo que hace que la comparación por `Path`
    sea una línea que decide algo. Lo que se aserta es **el universo**, no una excepción: el
    mutador rechaza de las dos maneras y por puertas distintas.
    """
    transiciones = GestorTransiciones(gestor, registro_eventos)
    # Previo **legible** en `generada`: el mutador lee el previo antes de decidir sobre el
    # universo, y con `borrador` el rojo sería el del ciclo y no el del paso 2b (`estado`
    # no es parámetro del mutador, T-4, así que el estado de partida se monta con el
    # escritor crudo del dueño).
    sana = _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    propia = gestor.ruta_meta_aventura(CAMP, AV)

    # Mitad 1 — ilegible **ajena** (campo extra: el esquema la rechaza, E-5): las dos formas
    # coinciden y el exclusor no decide nada aquí. Ese es el escenario que la suite ya cubría, y
    # el que hace que borrar la comparación pasara desapercibido.
    av_muerta = _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-muerta",
        {**DATOS, "id": "av-muerta", "estado": "archivada", "puntero": "av-muerta"},
    )
    ilegibles_ajenas = gestor.aventuras_ilegibles(CAMP)
    assert [r for r in ilegibles_ajenas if r != propia] == [
        r for r in ilegibles_ajenas if str(r) != propia
    ]
    assert (
        transiciones.cambiar_estado_aventura(
            CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("generada", "activa", id="ev-una")]
        ).estado
        is AventuraEstado.ACTIVA
    )
    assert sana.id == AV

    # Mitad 2 — ilegible en una **tercera** aventura: el exclusor deja de ser invisible. Con la
    # propia ya activada arriba, el disco tiene tres metas (la activa, una ilegible ajena y esta
    # tercera), que es el escenario en el que la forma de la comparación decide.
    tercera = _montar_meta_ilegible(
        tmp_path, gestor, "av-tercer", {**DATOS, "id": "av-tercer", "estado": "activa", "x": 1}
    )
    assert tercera in gestor.aventuras_ilegibles(CAMP)
    assert gestor.estado_en_crudo_aventura(tercera) == "activa"

    # El exclusor excluye la propia en las **dos** formas cuando la propia está sana (no está en
    # el universo de ilegibles en ninguna de las dos), y esa es exactamente la razón de que el
    # exclusor fuera decorativo: en el escenario que la suite ya cubría, las dos formas devuelven
    # el mismo universo y no hay aserto que las separe.
    universo_diseno = [r for r in gestor.aventuras_ilegibles(CAMP) if r != propia]
    universo_defectuoso = [r for r in gestor.aventuras_ilegibles(CAMP) if str(r) != propia]
    assert universo_diseno == [av_muerta, tercera] == universo_defectuoso

    # **El contra-caso que hace la línea no decorativa**: la ilegible pasa a ser la **propia**
    # meta. Se muda de campaña porque la propia aventura ya está activada aquí, y activar es un
    # hecho único (T-7) que oscurecería lo que se mide. Con la propia meta ilegible, `str != Path`
    # —siempre `True`, el defecto medido F2-1/F3-8— **no excluye nada** y devuelve la propia
    # aventura; la comparación por `Path` la deja fuera. Universos distintos: la línea decide.
    raiz_b = tmp_path / "raiz_b"
    B_CAMPAN = CAMP
    gestor_b = GestorEstado(raiz_b)
    propio_b = _propia_ilegible_archivada(gestor_b)
    assert [
        r
        for r in gestor_b.aventuras_ilegibles(B_CAMPAN)
        if r != gestor_b.ruta_meta_aventura(B_CAMPAN, AV)
    ] == []
    assert [
        r
        for r in gestor_b.aventuras_ilegibles(B_CAMPAN)
        if str(r) != gestor_b.ruta_meta_aventura(B_CAMPAN, AV)
    ] == [propio_b]
    # Cero escrituras en lo que el mutador no tocó: la **única** escritura del banco es la
    # activación de la mitad 1, y el contra-caso de la raíz B no escribe nada en la A.
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-una"]
    assert not (tmp_path / "raiz_b" / DIR_CAMPANAS / CAMP / NOMBRE_PENDIENTE).exists()


# -- la frontera del argumento `estado_nuevo` --------------------------------


def test_un_estado_que_no_es_del_enum_se_rechaza_antes_de_escribir_nada(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, registro_eventos
):
    """El argumento `estado_nuevo` entra por una frontera JSON y se normaliza o se rechaza.

    En Python `StrEnum` hace que la cadena `'activa'` sea `==` al miembro pero **no** `is`. Las
    tres decisiones del mutador se toman por `is`, de modo que con la cadena el paso 2b (unicidad
    de la activa) no corre; y como `model_copy` no revalida (§6.1) y el serializador escribe la
    cadena tal cual, la transición **se comita**. El resultado medido era dos metas `activa` en
    el mismo disco, que es exactamente lo que C-4/A-6 prohíben.

    El banco anterior no lo veía porque construye siempre el enum: `pytest.raises` sobre una
    cadena no se escribe a sí mismo. Por eso este caso fija el contrato del argumento, y no solo
    el rojo: con un valor que no es un estado hay `TransicionInterrumpida` y **cero escrituras**.
    """
    _creada(tmp_path, transiciones, gestor)
    assert _bytes_meta(tmp_path) == texto_aventura_persistido(
        gestor.cargar_aventura(CAMP, AV)
    ).encode("utf-8")
    antes = _bytes_meta(tmp_path)

    with pytest.raises(TransicionInterrumpida, match="no es un estado de aventura"):
        transiciones.cambiar_estado_aventura(
            CAMP, AV, "no-existe", [_evento_cambio("borrador", "no-existe", id="ev-basura")]
        )

    assert _bytes_meta(tmp_path) == antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-crear"]


def test_una_cadena_no_elude_la_guarda_de_unidad_de_la_activa(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado, registro_eventos
) -> None:
    """A-6 / C-4 con el estado como **cadena**: la guarda tiene que decidir lo mismo.

    Es el mismo escenario que T-7 (`test_t7_activar_cuando_outra_ya_esta_activa_es_rojo_y_cero_
    escrituras`) y el mismo aserto, con una sola diferencia: el destino llega como la cadena
    `'activa'`. Un contrato que solo se cumple cuando el llamador trae el enum no es un contrato,
    y esta es la frontera por la que llega el valor en producción (el `arguments` de un
    `/chat/completions` es JSON).

    El rojo reproducido sin la normalización: la llamada **triunfa** y el disco queda con dos
    metas `activa`. Tras normalizar el argumento, el rojo es el de T-7 y el disco no cambia.
    """
    _montar_meta_ilegible(
        tmp_path, gestor, "av-otra", {**DATOS, "id": "av-otra", "estado": "activa"}
    )
    _creada(tmp_path, transiciones, gestor)
    assert [a.id for a in gestor.listar_aventuras(CAMP) if a.estado is AventuraEstado.ACTIVA] == [
        "av-otra"
    ]

    with pytest.raises(TransicionInterrumpida, match="av-otra"):
        transiciones.cambiar_estado_aventura(
            CAMP, AV, "activa", [_evento_cambio("borrador", "activa", id="ev-cadena")]
        )

    # Cero escrituras: ni meta, ni pendiente, ni evento. Y sobre todo: sigue habiendo **una**
    # sola activa, que es el invariante que el defecto rompía.
    assert _bytes_meta(tmp_path) == texto_aventura_persistido(
        gestor.cargar_aventura(CAMP, AV)
    ).encode("utf-8")
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-crear"]
    assert [a.id for a in gestor.listar_aventuras(CAMP) if a.estado is AventuraEstado.ACTIVA] == [
        "av-otra"
    ]


# -- el exclusor de la propia aventura, medido contra la producción ------------


def test_la_guarda_del_bloqueo_proporcional_tiene_un_escenario_rojo_y_no_es_vacua(
    tmp_path: Path, transiciones: GestorTransiciones, gestor: GestorEstado
):
    """La guarda del bloqueo proporcional **decide**: con una ilegible sospechosa se corta.

    Es el test que faltaba para que el paso 2b sea un contrato y no prosa. Sin él, borrar la
    guarda de `sospechosas` por completo dejaría el banco en verde: de los 250 caminos del disco
    que la suite monta, el único con una ilegible sospechosa es el que construye este test, y en
    él el resultado cambia de «se activa» a «se corta». Medido antes de añadirlo: sustituir en el
    conmutador `if sospechosas:` por `if False:` no ponía **ningún** test rojo.

    Dos cosas se fijan aquí y ninguna es la fórmula del `peek`:

    * el **corte**: `TransicionInterrumpida` que nombra la ruta de la ilegible, con el rojo antes
      de cualquier escritura;
    * la **cero-escritura** sobre el disco completo de la campaña (inventario por bytes, T-6): la
      propia meta sigue en `generada`, sin pendiente y sin evento.

    La ilegible es **ajena** y se declara `completada`, no `archivada`: `archivada` es la exención
    única de §7.2 y con ella el bloqueo sería el test de al lado, no este. La propia aventura está
    en `generada`, un paso antes de `activa`, y montada por el mutador: por eso el paso 1 lee una
    meta sana y el corte es atribuible al paso 2b y no a la lectura del previo.
    """
    _creada(tmp_path, transiciones, gestor, estado=AventuraEstado.GENERADA)
    sospechosa = _montar_meta_ilegible(
        tmp_path,
        gestor,
        "av-podrida",
        {**DATOS, "id": "av-podrida", "estado": "completada", "x": 1},
    )
    assert gestor.aventuras_ilegibles(CAMP) == [sospechosa]
    assert gestor.estado_en_crudo_aventura(sospechosa) == AventuraEstado.COMPLETADA.value
    disco_antes = _inventario(tmp_path)

    with pytest.raises(TransicionInterrumpida) as excinfo:
        transiciones.cambiar_estado_aventura(
            CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("generada", "activa", id="ev-corta")]
        )
    assert str(sospechosa) in str(excinfo.value)

    # Cero escrituras en **toda la campaña**: el corte es antes de abrir el pendiente.
    assert _inventario(tmp_path) == disco_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert gestor.cargar_aventura(CAMP, AV).estado is AventuraEstado.GENERADA


def test_el_universo_sospechoso_del_paso_2b_excluye_la_propia_por_ruta(
    tmp_path: Path, gestor: GestorEstado
):
    """El exclusor de la propia aventura es **decorativo hoy**, y este test dice por qué lo es.

    Tres mitades, y la tercera es la que vale:

    1. Sobre el único disco en el que la propia meta está en `aventuras_ilegibles`
       (`_propia_ilegible_archivada`), la comparación por `Path` deja el universo sospechoso
       **vacío** y la por `str` —`str != Path` es siempre `True`, el defecto que la spec nombra
       F2-1/F3-8— conserva **la propia** meta. La diferencia es real sobre un fichero real.
    2. El `peek` se aserta antes (`archivada`) para que el vacío no pueda atribuirse a la
       **exención**: la exención y la exclusión son las dos mitades del paso 2b y se prueban por
       separado.
    3. Y **aquí está el límite honesto**: esa diferencia no es observable desde el mutador. El
       paso 1 (`cargar_aventura` del previo) siempre antecede al paso 2b y lee la **misma** ruta
       que el exclusor quiere excluir, así que cuando la propia meta es ilegible el mutador
       aborta antes de decidir sobre el universo; y cuando es legible, no está en el universo.
       Medido: `if sospechosas:` → `if False:` pone **7 tests rojos** (el bloqueo proporcional
       sí es un contrato con dientes, `test_la_guarda_del_bloqueo_proporcional_...`), pero
       `r != propia` → `True` —suprimir el exclusor por completo— no pone **ninguno** rojo.

    Este test fija entonces la **razón** de la línea, no una conducta que todavía dependa de
    ella, y dice qué la haría decidir: una legibilidad asimétrica entre la meta que lee el paso 1
    y la que ve `aventuras_ilegibles` (otro `stat`, o `ruta_meta_aventura` resolviendo contra otra
    raíz que la del glob). Si eso llega a ser verdad, el rojo aparece solo: la mitad 3 se puede
    refutar con el mutador en cuanto el escenario exista, y el aserto de la mitad 1 se caerá con
    él.
    """
    propia = _propia_ilegible_archivada(gestor)
    ilegibles = gestor.aventuras_ilegibles(CAMP)
    assert ilegibles == [propia]
    # No es un vacío por montaje roto: el peek sí alcanza a decir qué declara el fichero.
    assert gestor.estado_en_crudo_aventura(propia) == AventuraEstado.ARCHIVADA.value

    sospechosas_diseno = [r for r in ilegibles if r != gestor.ruta_meta_aventura(CAMP, AV)]
    sospechosas_defecto = [r for r in ilegibles if str(r) != gestor.ruta_meta_aventura(CAMP, AV)]

    assert sospechosas_diseno == []
    assert sospechosas_defecto == [propia]
    assert sospechosas_diseno != sospechosas_defecto

    # Mitad 3: el decorativismo se **muestra**, no se admite. Sobre este disco el mutador corta en
    # el paso 1 —que lee la misma ruta que el exclusor quiere excluir— y deja la campaña byte a
    # byte intacta, que es la razón de que la diferencia de universos de arriba no se traduzca en
    # ninguna conducta. Si algún día la ilegibilidad se observa de forma asimétrica entre el paso 1
    # y el glob, el rojo aparece solo: el exclusor pasa a decidir y este aserto lo denuncia.
    transiciones = GestorTransiciones(gestor, RegistroEventosEstado(gestor.raiz))
    disco_antes = _inventario(gestor.raiz)

    with pytest.raises(ErrorEstadoInvalido):
        transiciones.cambiar_estado_aventura(
            CAMP, AV, AventuraEstado.ACTIVA, [_evento_cambio("archivada", "activa")]
        )

    # El corte viene del paso 1 y no se escribió nada: sin pendiente, sin log, meta sin reescribir.
    assert _inventario(gestor.raiz) == disco_antes
    assert not _ruta_pendiente(gestor.raiz).exists()
    assert gestor.aventuras_ilegibles(CAMP) == [propia]


# -- fin de la matriz de refutaciones ----------------------------------------


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
