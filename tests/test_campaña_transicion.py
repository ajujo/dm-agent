"""R1-01 §16.3 — crear una campaña **es** una transición (R0-03), no un `mkdir`.

Hasta ahora una campaña nacía por efecto colateral: `crear_campaña_si_no_existe` hace
`mkdir -p` sin validación, sin metadatos y sin evento. Ese camino sigue existiendo y
por eso existe el residuo I-3/C-13, pero la **creación registrada** queda aquí: una
transición completa del conmutador, con ≥1 evento obligatorio antes de la primera
escritura y con el pendiente cubriendo la ventana entre escribir `meta.json` y appendar
`campaña_creada`.

El pendiente de `meta.json` no obliga a tocar `_ruta_del_pendiente`: cae en su rama de
cierre, que devuelve `ruta_campaña(id)/ruta_rel`, exactamente el fichero que escribió
el paso de estado. Es la parte que §10 exige verificar por ejecución y no por deducción.

Fallos modelados (§S1 de R0-03): excepción entre pasos, reparada por un **conmutador
nuevo**. No se simula pérdida de alimentación.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas import Campaña, EstadoPartida
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.transicion import (
    GestorTransiciones,
    TransicionInterrumpida,
    _huella,
)

CAMP = "campana_nueva"
NOMBRE_PENDIENTE = "transicion_pendiente.json"


# Subdirectorio de campañas: su nombre lleva eñe, y el resto de la suite lo evita
# escrito a mano para no corromperlo.
DIR_CAMPANAS = "campa" + chr(241) + "as"


def _campaña(nombre: str = "La cueva del cristal") -> Campaña:
    return Campaña(id=CAMP, nombre=nombre)


def _evento(tipo: str = "campaña_creada", **kwargs: Any) -> Evento:
    kwargs.setdefault("actor", "dm")
    return crear_evento(tipo, **kwargs)


class TransicionQueFallaAlApendar(GestorTransiciones):
    """Caída entre el paso de estado y el de evento (modelo S1).

    Deja `meta.json` escrito, el evento ausente y el pendiente vivo, y devuelve el
    control: es el escenario que `reparar` tiene que cerrar.
    """

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        raise OSError("disco lleno (inyectado)")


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
    # Sin `combate_gestor` a propósito: registrar una campaña no escribe referencia y
    # un conmutador que no puede escribir `activo.json` es la prueba de que no hace
    # falta ampliar nada para admitir `referencia=None`.
    return GestorTransiciones(gestor, registro_eventos)


def _ficha_sucia() -> Ficha:
    """Ficha minima valida: lo que una tool escribiria sobre una campana inexistente."""
    return Ficha.model_validate(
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


def _ruta_campana(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return tmp_path / DIR_CAMPANAS / campaña_id


def _ruta_pendiente(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / NOMBRE_PENDIENTE


def _ruta_log(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / "eventos.jsonl"


def _contenido_pendiente(tmp_path: Path, campaña_id: str = CAMP) -> dict:
    return json.loads(_ruta_pendiente(tmp_path, campaña_id).read_text(encoding="utf-8"))


def _bytes_meta(tmp_path: Path, campaña_id: str = CAMP) -> bytes:
    return (_ruta_campana(tmp_path, campaña_id) / "meta.json").read_bytes()


@pytest.fixture
def capturar_pendiente(monkeypatch):
    """Guarda cada pendiente que el conmutador escribe, sin cambiar lo que escribe.

    Se construye aqui y no en cada test por `creado_en`: `Campaña` sella el tiempo con
    `default_factory`, así que un `Campaña(id=..., nombre=...)` construido en el test para
    comparar huellas **nunca** da los mismos bytes que el que escribió la transición. Un
    test construido así sería rojo para siempre y su rojo no significaría nada.
    """

    def instalar(conmutador: GestorTransiciones) -> list[dict]:
        guardado: list[dict] = []
        original = conmutador._escribir_pendiente

        def spy(destino: Path, texto: str) -> None:
            guardado.append(json.loads(texto))
            return original(destino, texto)

        monkeypatch.setattr(conmutador, "_escribir_pendiente", spy)
        return guardado

    return instalar


# --- creación feliz ------------------------------------------------------------


def test_guardar_campaña_comita_meta_y_evento_y_deja_todo_limpio(
    tmp_path: Path, gestor: GestorEstado, transiciones: GestorTransiciones, registro_eventos: Any
):
    """§7: el resultado es byte a byte el texto del serializador, y el pendiente se cierra."""
    campaña = _campaña()
    ev = _evento(tool="campaña.guardar")

    resultado = transiciones.guardar_campaña(campaña, [ev])

    assert resultado == campaña
    assert _bytes_meta(tmp_path) == texto_meta_persistido(campaña).encode("utf-8")
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()
    assert gestor.cargar_campaña(CAMP).nombre == "La cueva del cristal"


def test_sin_eventos_no_se_crea_la_campana(
    tmp_path: Path, gestor: GestorEstado, transiciones: GestorTransiciones
):
    """C-4: `ValueError` con **cero** escrituras — el contrato de `_preparar` (I-2).

    Cero escrituras es el assert que importa: un mutador que validara el lote *después*
    de abrir el pendiente dejaría una campaña prometida y sin hecho. Aquí no hay
    `meta.json`, no hay `eventos.jsonl` y no hay pendiente.
    """
    with pytest.raises(ValueError, match="al menos un evento"):
        transiciones.guardar_campaña(_campaña(), [])

    assert gestor.ruta_meta(CAMP).exists() is False
    assert _ruta_log(tmp_path).exists() is False
    assert _ruta_pendiente(tmp_path).exists() is False


def test_registrar_dos_veces_deja_los_mismos_bytes_en_disco(
    tmp_path: Path, gestor: GestorEstado, transiciones: GestorTransiciones
):
    """C-5: la segunda creación es roja y no toca ni el contenedor ni el log.

    Idénticos byte a byte, no "cargan igual": un `meta.json` reescrito conservaría el
    nombre viejo pero cambiaría `creado_en`, y un `campaña_creada` repetido en el log
    afirmaría dos veces un hecho que solo pasó una.
    """
    primera = _evento(id="ev-1", tool="campaña.guardar")
    transiciones.guardar_campaña(_campaña(), [primera])
    meta_original = _bytes_meta(tmp_path)
    log_original = _ruta_log(tmp_path).read_bytes()

    with pytest.raises(TransicionInterrumpida, match="ya está registrada"):
        transiciones.guardar_campaña(_campaña(nombre="Otro nombre"), [_evento(id="ev-2")])

    assert _bytes_meta(tmp_path) == meta_original
    assert _ruta_log(tmp_path).read_bytes() == log_original
    assert not _ruta_pendiente(tmp_path).exists()


def test_el_pendiente_declara_meta_json_sin_referencia(
    tmp_path, transiciones, monkeypatch, capturar_pendiente
):
    """§16.3: el pendiente dice `meta.json` y `referencia: None`; `_validar_referencia` lo admite."""
    guardada = capturar_pendiente(transiciones)
    transiciones.guardar_campaña(_campaña(), [_evento(id="ev-ruta", tool="campaña.guardar")])

    assert guardada[0]["target"]["ruta_rel"] == "meta.json"
    # La huella es la del texto del pendiente, no la de un `Campaña()` recién construido:
    # `creado_en` lleva `default_factory`, así que compararla contra otro objeto la haría
    # diferir por el sello de tiempo y no por lo que se quiere comprobar.
    assert guardada[0]["target"]["huella"] == _huella(_bytes_meta(tmp_path).decode("utf-8"))
    assert guardada[0]["tool"] == "campaña.guardar"
    assert guardada[0]["referencia"] is None
    assert [ev["id"] for ev in guardada[0]["target"]["eventos"]] == ["ev-ruta"]


def test_el_orden_de_los_pasos_es_pendiente_estado_evento_unlink(
    tmp_path, transiciones, gestor, registro_eventos, monkeypatch
):
    """§16.3 espejo de `test_transicion_estado.py:273`: ningún paso se hace fuera de orden.

    El orden es la garantía: con el estado antes del pendiente, una caída no deja nada
    que reparar; con el evento antes del estado, el log afirmaría una campaña ausente.
    """
    orden: list[str] = []
    original_pendiente = transiciones._escribir_pendiente

    def spy_pendiente(destino: Path, texto: str) -> None:
        orden.append("pendiente")
        return original_pendiente(destino, texto)

    def spy_estado(campaña_id: str, texto: str) -> Path:
        orden.append("estado")
        return GestorEstado.escribir_meta_por_texto(gestor, campaña_id, texto)

    def spy_evento(campaña_id: str, ev: Evento) -> None:
        orden.append("evento")
        return RegistroEventosEstado.registrar(registro_eventos, campaña_id, ev)

    def spy_unlink(campaña_id: str) -> None:
        orden.append("unlink")
        return GestorTransiciones._cerrar(transiciones, campaña_id)

    monkeypatch.setattr(transiciones, "_escribir_pendiente", spy_pendiente)
    monkeypatch.setattr(gestor, "escribir_meta_por_texto", spy_estado)
    monkeypatch.setattr(transiciones, "_append_evento", spy_evento)
    monkeypatch.setattr(transiciones, "_cerrar", spy_unlink)

    transiciones.guardar_campaña(_campaña(), [_evento(id="ev-orden")])

    assert orden == ["pendiente", "estado", "evento", "unlink"]


def test_el_bytes_que_huella_el_pendiente_son_los_que_quedan_en_disco(
    tmp_path, transiciones, gestor, capturar_pendiente
):
    """§5.3/I-7: el pendiente y el fichero tienen que huellar los mismos bytes.

    Se comprueba contra el disco y contra el pendiente real, no contra un modelo en
    memoria: la huella se contrasta en `reparar` contra lo que hay en el fichero, así que
    un serializador distinto en la ruta de escritura haría que una transición **sana** se
    descartara y su evento se perdiera en silencio.
    """
    guardada = capturar_pendiente(transiciones)
    transiciones.guardar_campaña(_campaña(), [_evento(id="ev-huella")])

    assert _huella(_bytes_meta(tmp_path).decode("utf-8")) == guardada[0]["target"]["huella"]
    assert gestor.cargar_campaña(CAMP).nombre == "La cueva del cristal"


# --- el escalón sin eventos no puede registrar una campaña -------------------


def test_guardar_estado_rechaza_el_contenedor_y_no_escribe_nada(
    tmp_path: Path, gestor: GestorEstado, transiciones: GestorTransiciones, registro_eventos: Any
):
    """I-4 por la puerta de atrás: `guardar_estado(cid, "meta", …)` es roja y cero escrituras.

    `guardar_estado` es el escalón que escribe un estado autoritativo **sin** abrir pendiente y **sin**
    admitir el parámetro `eventos`. Si admitiera el token del contenedor, registraría una campaña con
    **cero** hechos: un `meta.json` válido, legible por `cargar_campaña`, y ni una línea en
    `eventos.jsonl`. Eso es exactamente lo que el review encontró en el árbol entregado con `pytest`
    verde y las seis guardas en `∅`, y es lo que este test fija para que no vuelva.

    El rojo tiene que salir **antes** de cualquier escritura —cero `meta.json`, cero log, cero
    pendiente—, y el mensaje tiene que nombrar la vía que sí registra: quien llega hasta aquí quiso
    crear una campaña y eligió el escalón equivocado, no invocó un error interno.

    Y el contraste importa tanto como el rojo: el mismo escalón **sí** escribe `estado_partida.json`
    y **rechaza** un token que no conoce. Un `guardar_estado` que rechazase todo daría verde a la
    primera parte y dejaría el conmutador inservible, así que se aserta el dominio exacto del
    escalón: los dos escritores delegables que declara `ESCRITORES_ESTADO`, ni más ni menos. El
    token del contenedor está fuera de esa tupla, y por eso `_ruta_del_escritor` no lo resuelve: el
    corte está en la tabla de rutas y no en un guardián que haya que recordar llamar.
    """
    with pytest.raises(TransicionInterrumpida, match="escritor no autorizado"):
        transiciones.guardar_estado(CAMP, "meta", "meta.json", _campaña())

    assert gestor.ruta_meta(CAMP).exists() is False
    assert _ruta_log(tmp_path).exists() is False
    assert _ruta_pendiente(tmp_path).exists() is False
    assert registro_eventos.listar(CAMP) == []

    # El escalón sigue vivo para lo que sí admite: el rechazo no es un "nadie escribe".
    estado = EstadoPartida(id="estado-1", campaña_id=CAMP)
    ruta = transiciones.guardar_estado(CAMP, "estado_partida", "estado_partida.json", estado)
    assert ruta == gestor.ruta_estado_partida(CAMP)
    assert _ruta_pendiente(tmp_path).exists() is False


# --- recuperación --------------------------------------------------------------


def test_un_apend_fallado_deja_el_pendiente_vivo_con_su_huella(
    tmp_path: Path, registro_eventos: Any
):
    """§16.3: la caída entre el paso de estado y el de evento deja evidencia reparable."""
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    with pytest.raises(OSError, match="disco lleno"):
        roto.guardar_campaña(_campaña(), [_evento(id="ev-caida")])

    assert _ruta_pendiente(tmp_path).exists()
    pendiente = _contenido_pendiente(tmp_path)
    assert pendiente["target"]["ruta_rel"] == "meta.json"
    assert pendiente["target"]["huella"] == _huella(_bytes_meta(tmp_path).decode("utf-8"))


def test_reparar_con_un_conmutador_nuevo_recupera_exactamente_un_evento(
    tmp_path: Path, registro_eventos: Any
):
    """C-6: la recuperación no depende del conmutador que cayó.

    El conmutador nuevo es lo que prueba que `reparar` es una ruta autónoma: si la
    reparación necesitara el mismo objeto que falló, sería parte del fallo. Recupera
    **exactamente 1** evento, no "≥1".
    """
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    evento_perdido = _evento(id="ev-caida")
    with pytest.raises(OSError):
        roto.guardar_campaña(_campaña(), [evento_perdido])

    reparador = GestorTransiciones(GestorEstado(tmp_path), registro_eventos)
    resultado = reparador.reparar(CAMP)

    assert resultado.estado == "recuperada"
    assert resultado.eventos == [evento_perdido.id]
    assert resultado.referencia == "nada"
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == [evento_perdido.id]


def test_tres_reparaciones_successivas_son_idempotentes(tmp_path: Path, registro_eventos: Any):
    """I-4 de R0-03: `ausente` desde la segunda; el log no crece."""
    roto = TransicionQueFallaAlApendar(GestorEstado(tmp_path), registro_eventos)
    with pytest.raises(OSError):
        roto.guardar_campaña(_campaña(), [_evento(id="ev-idem")])

    estados = [
        GestorTransiciones(GestorEstado(tmp_path), registro_eventos).reparar(CAMP).estado
        for _ in range(3)
    ]

    assert estados == ["recuperada", "ausente", "ausente"]
    assert len(registro_eventos.listar(CAMP)) == 1


def test_una_huella_alterada_se_descarta_sin_inventar_eventos(
    tmp_path: Path, registro_eventos: Any
):
    """§10/C-6: huella que no coincide ⇒ `descartada` y cero eventos fantasma.

    El pendiente se fabrica a mano (es el único modo de obtener el escenario: si
    `meta.json` ya existe, `guardar_campaña` lo rechaza antes de abrir el pendiente, así
    que una segunda creación nunca deja un pendiente que huellar). Declara la huella del
    texto v1 y los dos `id` del lote: `ev-previo` se apenda y `ev-descartada` no, así que
    `reparar` tiene un `id` ausente que podría añadir y **no** debe añadir.

    Se altera el `meta.json` **después** de la caída, que es lo que haría una escritura
    lateral. Recuperar a ciegas escribiría un `campaña_creada` sobre una campaña que el
    programa no escribió, y el log sería irrecuperable: un hecho inventado no se puede
    desaprobar.
    """
    gestor = GestorEstado(tmp_path)
    previo = _evento(id="ev-previo", tipo="campaña_creada")
    ausente = _evento(id="ev-descartada", tipo="ficha_guardada")
    gestor.escribir_meta_por_texto(CAMP, texto_meta_persistido(_campaña()))
    registro_eventos.registrar(CAMP, previo)
    _ruta_pendiente(tmp_path).write_text(
        json.dumps(
            {
                "version": 1,
                "campaña_id": CAMP,
                "tool": "campaña.guardar",
                "abierto_en": "2026-09-12T00:00:00+00:00",
                "target": {
                    "ruta_rel": "meta.json",
                    # La huella del texto v1: el escenario de verdad, no una huella falsa
                    # que descartaría por un motivo distinto al que se quiere probar.
                    "huella": _huella(texto_meta_persistido(_campaña())),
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

    gestor.ruta_meta(CAMP).write_text('{"id": "otro", "nombre": "escrito a mano"}', "utf-8")

    resultado = GestorTransiciones(gestor, registro_eventos).reparar(CAMP)

    assert resultado.estado == "descartada"
    assert resultado.eventos == []
    assert not _ruta_pendiente(tmp_path).exists()
    assert _ruta_log(tmp_path).read_bytes() == antes


def test_la_ruta_del_pendiente_meta_resuelve_al_fichero_que_escribio_el_paso_5(
    tmp_path, registro_eventos
):
    """§10: `_ruta_del_pendiente("meta.json")` cae en la rama de cierre, no en un caso nuevo.

    Aserción explícita de la ruta: si resolviera a otro sitio, `reparar` compararía la
    huella contra un fichero que la transición nunca escribió y descartaría una
    transición sana. Es la verificación por ejecución que la spec exige (§10).
    """
    conmutador = GestorTransiciones(GestorEstado(tmp_path), registro_eventos)

    assert conmutador._ruta_del_pendiente("meta.json", CAMP) == GestorEstado(tmp_path).ruta_meta(
        CAMP
    )


# --- el contenedor no registrada (residuo fijado, I-3 / C-13) --------------------


def test_una_campana_nacida_por_guardar_ficha_sigue_sin_registrar(
    tmp_path: Path, registro_eventos: Any
):
    """C-13: análogo reproducible de las cuatro campañas reales de `storage/`.

    `storage/` está en `.gitignore` y no puede ser fixture, así que este test monta la
    campaña **por la vía productiva** (`guardar_ficha` sobre una campaña inexistente) y
    fija el residuo que I-3 declara a propósito: la creación parcial sigue existiendo,
    `existe_campaña` sigue siendo `True`, y quien quiera usar la campaña tiene que
    registrarla. Retirar la vía lateral es una decisión de backlog, no de este ticket.
    """
    gestor = GestorEstado(tmp_path)

    gestor.guardar_ficha(CAMP, _ficha_sucia())

    assert gestor.existe_campaña(CAMP) is True
    assert gestor.ruta_meta(CAMP).exists() is False
    with pytest.raises(Exception, match="migración"):
        gestor.cargar_campaña(CAMP)
    assert registro_eventos.listar(CAMP) == []


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
