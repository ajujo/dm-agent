"""R0-03 (Fase A, TDD): `GestorTransiciones` — vía única de mutación validada.

Cubre el conmutador con protocolo de pendientes (SPEC R0-03 v3 4):

- paso 0 `_asegurar_libre`: **máximo 1 transición abierta por campaña** (I-8);
- `O_EXCL` al escribir el pendiente: un pendiente vivo **nunca** se sobrescribe;
- orden estricto `pendiente → estado → evento → unlink` (I-2);
- validación del candidato **antes** de cualquier efecto (I-3);
- `reparar` determinista e **idempotente** (I-4) con replay de referencia
  condicionado (F3);
- dedupe por `evento.id` (I-5);
- modelo de fallo declarado (S1): **excepciones entre pasos y SIGKILL**;
  power-loss NO es garantía.

Los fallos se inyectan con excepciones (`monkeypatch`), que es el modelo de
fallo del ticket. No se simula pérdida de alimentación.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.entidades import PNJ
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.eventos import EventoDivergente, RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.transicion import (
    GestorEntidadesNoCentralizado,
    GestorTransiciones,
    TransicionInterrumpida,
    TransicionPendienteNoResolvible,
)
from dm_agent.memoria.entidades import GestorEntidadesNarrativas

CAMP = "campana_demo"
PJ = "pj_tyr"
NOMBRE_PENDIENTE = "transicion_pendiente.json"
# Subdirectorio de campañas del storage (su nombre lleva una eñe, que los
# generadores de test no deben escribir a mano para no corromperla).
DIR_CAMPANAS = "campa" + chr(241) + "as"
RUTA_ACTIVO = ("combates", "activo.json")


def ruta_activo(tmp_path, campaña_id: str = CAMP):
    """Ruta del puntero `activo.json` de una campaña."""
    return tmp_path.joinpath(DIR_CAMPANAS, campaña_id, *RUTA_ACTIVO)


# --- helpers ----------------------------------------------------------------


def _ficha_dict(hp_actual=20, hp_max=20, **extra):
    datos = {
        "id": PJ,
        "nombre": "Tyr",
        "clase": "Guerrero",
        "nivel": 2,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": {
            "fuerza": 16,
            "destreza": 12,
            "constitucion": 14,
            "inteligencia": 10,
            "sabiduria": 11,
            "carisma": 8,
        },
        "hp_max": hp_max,
        "hp_actual": hp_actual,
        "ca": 16,
        "bonificador_competencia": 2,
        "xp": 100,
    }
    datos.update(extra)
    return datos


def _ficha(**kwargs) -> Ficha:
    return Ficha.model_validate(_ficha_dict(**kwargs))


def _combate(cid: str = CAMP, id_: str = "combate_1", estado: str = "activo") -> CombateNarrativo:
    return CombateNarrativo(
        id=id_,
        campaña_id=cid,
        personaje_id=PJ,
        estado=estado,
        enemigos=[
            EnemigoCombate(
                id="goblin_1", nombre="Goblin", hp_max=7, hp_actual=7, ca=15, mod_destreza=1
            )
        ],
    )


def evento(tipo: str = "daño_aplicado", **kwargs: Any) -> Evento:
    """Construye un `Evento` auditable con defaults de la DM."""
    kwargs.setdefault("objetivo", PJ)
    return crear_evento(tipo, actor="dm", **kwargs)


class TransicionQueFallaAlApendar(GestorTransiciones):
    """Append de eventos siempre falla: modelo de fallo S1 (excepción entre pasos).

    Deja el estado escrito, el evento ausente y el pendiente vivo, y devuelve el
    control a quien llama (no aborta la sesión).
    """

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        raise OSError("disco lleno (inyectado)")


class TransicionQueFallaTrasApendar(GestorTransiciones):
    """Escribe el evento y falla justo después: el `id` ya quedó en el log."""

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        GestorTransiciones._append_evento(self, campaña_id, ev)
        raise OSError("caída justo después del append")


class TransicionQueFallaAlSegundoEvento(GestorTransiciones):
    """Falla solo en el segundo evento de un commit de dos (caso multi-evento)."""

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        if ev.id == "ev-multi-2":
            raise OSError("caída entre los dos eventos")
        GestorTransiciones._append_evento(self, campaña_id, ev)


@pytest.fixture
def gestor(tmp_path):
    g = GestorEstado(tmp_path)
    g.crear_campaña_si_no_existe(CAMP)
    g.guardar_ficha(CAMP, _ficha())
    return g


@pytest.fixture
def registro_eventos(tmp_path):
    return RegistroEventosEstado(tmp_path)


@pytest.fixture
def combate_gestor(tmp_path):
    return GestorCombateNarrativo(tmp_path)


@pytest.fixture
def entidades(tmp_path):
    return GestorEntidadesNarrativas(tmp_path)


@pytest.fixture
def transiciones(tmp_path, gestor, registro_eventos, combate_gestor, entidades):
    return GestorTransiciones(
        gestor,
        registro_eventos,
        combate_gestor=combate_gestor,
        entidades_gestor=entidades,
    )


def _ruta_pendiente(tmp_path, campaña_id: str = CAMP):
    return tmp_path / "campañas" / campaña_id / NOMBRE_PENDIENTE


def _contenido_pendiente(tmp_path, campaña_id: str = CAMP) -> dict:
    return json.loads(_ruta_pendiente(tmp_path, campaña_id).read_text(encoding="utf-8"))


# --- contrato del conmutador --------------------------------------------------


def test_guardar_ficha_comita_estado_y_evento_y_deja_todo_limpio(
    tmp_path, gestor, transiciones, registro_eventos
):
    candidata = _ficha(hp_actual=10)
    ev = evento("daño_aplicado", tool="hp_xp.aplicar_daño", datos={"cantidad": 10})

    resultado = transiciones.guardar_ficha(CAMP, candidata, [ev])

    assert resultado.hp_actual == 10
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 10
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()


def test_guardar_combate_comita_estado_y_evento(
    tmp_path, transiciones, combate_gestor, registro_eventos
):
    combate = _combate()
    ev = evento("combate_iniciado")

    resultado = transiciones.guardar_combate(CAMP, combate, [ev])

    assert resultado.id == combate.id
    assert combate_gestor.cargar(CAMP, combate.id).id == combate.id
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]


def test_eventos_vacios_levantan_valor_y_no_escriben_nada(
    tmp_path, gestor, transiciones, registro_eventos
):
    candidata = _ficha(hp_actual=3)

    with pytest.raises(ValueError):
        transiciones.guardar_ficha(CAMP, candidata, [])

    # Cero efectos: ni ficha escrita (sigue en 20), ni evento, ni pendiente.
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 20
    assert registro_eventos.listar(CAMP) == []
    assert not _ruta_pendiente(tmp_path).exists()


def test_secuencia_con_dos_eventos_se_appendea_en_orden(
    tmp_path, gestor, transiciones, registro_eventos
):
    candidata = _ficha(hp_actual=20, inventario=[])
    ev1 = evento("consumible_usado", id="ev-1")
    ev2 = evento("curacion_aplicada", id="ev-2")

    transiciones.guardar_ficha(CAMP, candidata, [ev1, ev2])

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-1", "ev-2"]


def test_registrar_evento_no_exige_mutacion(tmp_path, transiciones, registro_eventos):
    ev = evento("ataque_fallido_descritivo")

    transiciones.registrar_evento(CAMP, ev)

    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    # No crea pendiente ni toca la ficha.
    assert not _ruta_pendiente(tmp_path).exists()


def test_registrar_evento_con_eventos_de_mas_de_uno_es_error(transiciones):
    with pytest.raises(TypeError):
        transiciones.registrar_evento(CAMP, evento(), evento())  # type: ignore[call-arg]


# --- I-3: validar antes de cualquier efecto ------------------------------------


def test_candidato_invalido_no_deja_pendiente_ni_evento(
    tmp_path, gestor, transiciones, registro_eventos
):
    class FichaRota(Ficha):
        """Ficha válida cuyo TEXTO serializado no decodifica: el round-trip del
        paso 1 es lo que debe fallar, no el mero volcado en memoria."""

        def model_dump_json(self, **kwargs):
            return '{"id": "pj_tyr", "hp_actual": "no-es-un-entero"}'

    with pytest.raises(ValidationError):
        transiciones.guardar_ficha(CAMP, FichaRota(), [evento()])

    # Paso 1: cero escrituras, cero eventos, cero pendiente.
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 20
    assert registro_eventos.listar(CAMP) == []
    assert not _ruta_pendiente(tmp_path).exists()


# --- orden de los pasos -------------------------------------------------------


def test_orden_de_los_pasos_pendiente_estado_evento_unlink(tmp_path, transiciones, monkeypatch):
    """El pendiente se escribe ANTES que el estado y que el evento."""

    orden: list[str] = []
    original_pendiente = transiciones._escribir_pendiente

    def spy_pendiente(destino, texto):
        orden.append("pendiente")
        return original_pendiente(destino, texto)

    def spy_estado(campaña_id, texto, personaje_id):
        orden.append("estado")
        return GestorEstado.escribir_ficha_por_texto(
            transiciones.gestor, campaña_id, personaje_id, texto
        )

    def spy_evento(campaña_id, ev):
        orden.append("evento")
        return RegistroEventosEstado.registrar(transiciones.registro_eventos, campaña_id, ev)

    def spy_unlink(campaña_id):
        orden.append("unlink")
        return GestorTransiciones._cerrar(transiciones, campaña_id)

    monkeypatch.setattr(transiciones, "_escribir_pendiente", spy_pendiente)
    monkeypatch.setattr(transiciones, "_escribir_estado_ficha", spy_estado)
    monkeypatch.setattr(transiciones, "_append_evento", spy_evento)
    monkeypatch.setattr(transiciones, "_cerrar", spy_unlink)

    transiciones.guardar_ficha(CAMP, _ficha(hp_actual=9), [evento()])

    assert orden == ["pendiente", "estado", "evento", "unlink"]


def test_pendiente_se_persiste_con_la_huella_y_los_eventos(tmp_path, transiciones, monkeypatch):
    ev = evento("daño_aplicado", id="ev-huella", tool="hp_xp.aplicar_daño")
    capturado: dict = {}
    original = transiciones._escribir_pendiente

    def spy(destino, texto):
        capturado.update(json.loads(texto))
        return original(destino, texto)

    monkeypatch.setattr(transiciones, "_escribir_pendiente", spy)

    transiciones.guardar_ficha(CAMP, _ficha(hp_actual=11), [ev])

    assert capturado["version"] == 1
    assert capturado["campaña_id"] == CAMP
    assert capturado["tool"] == "hp_xp.aplicar_daño"
    assert capturado["target"]["ruta_rel"] == "fichas/pj_tyr.json"
    assert capturado["target"]["huella"].startswith("sha256:")
    assert [e["id"] for e in capturado["target"]["eventos"]] == ["ev-huella"]
    assert capturado["referencia"] is None


# --- I-8 / paso 0: cardinalidad 1 pendiente por campaña -----------------------


def test_pendiente_vivo_recuperable_se_repara_y_la_transicion_progreso(
    tmp_path, gestor, registro_eventos, transiciones
):
    """T2 (misma campaña) con el pendiente de T1 vivo: repara T1 y luego comita."""
    ev_t1 = evento("daño_aplicado", id="ev-t1", tool="hp_xp.aplicar_daño")
    ficha_t1 = _ficha(hp_actual=7)
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlApendar)
    with pytest.raises(OSError):
        con_fallo.guardar_ficha(CAMP, ficha_t1, [ev_t1])

    # Disco: ficha nueva de T1, evento T1 ausente, pendiente vivo.
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 7
    assert registro_eventos.listar(CAMP) == []
    assert _ruta_pendiente(tmp_path).exists()

    ev_t2 = evento("xp_otorgada", id="ev-t2", tool="hp_xp.otorgar_xp")
    transiciones.guardar_ficha(CAMP, _ficha(hp_actual=7, xp=150), [ev_t2])

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-t1", "ev-t2"]
    assert not _ruta_pendiente(tmp_path).exists()


def test_pendiente_ilegible_aborta_con_error_y_cero_escrituras(
    tmp_path, gestor, registro_eventos, transiciones
):
    pendiente = _ruta_pendiente(tmp_path)
    pendiente.parent.mkdir(parents=True, exist_ok=True)
    bytes_originales = b'{"version": 1, "campa'  # JSON truncado: ilegible
    pendiente.write_bytes(bytes_originales)

    with pytest.raises(TransicionPendienteNoResolvible):
        transiciones.guardar_ficha(CAMP, _ficha(hp_actual=1), [evento()])

    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 20
    assert registro_eventos.listar(CAMP) == []
    # El pendiente original queda byte-idéntico: nunca se sobrescribe.
    assert pendiente.read_bytes() == bytes_originales


def test_pendiente_ilegible_tambien_guarda_registrar_evento_y_combate(
    tmp_path, registro_eventos, transiciones
):
    pendiente = _ruta_pendiente(tmp_path)
    pendiente.parent.mkdir(parents=True, exist_ok=True)
    pendiente.write_text("no es json", encoding="utf-8")

    with pytest.raises(TransicionPendienteNoResolvible):
        transiciones.registrar_evento(CAMP, evento())
    with pytest.raises(TransicionPendienteNoResolvible):
        transiciones.guardar_combate(CAMP, _combate(), [evento()])
    with pytest.raises(TransicionPendienteNoResolvible):
        transiciones.guardar_entidad(
            CAMP, "pnj", "entidades/pnj.json", [evento()], PNJ(id="pnj-1", nombre="Mira")
        )

    assert registro_eventos.listar(CAMP) == []


def test_asegurar_libre_se_aplica_a_las_cuatro_entradas_publicas(
    tmp_path, transiciones, monkeypatch
):
    llamadas: list[str] = []
    monkeypatch.setattr(
        transiciones,
        "_asegurar_libre",
        lambda campaña_id: llamadas.append(campaña_id),
    )

    transiciones.guardar_ficha(CAMP, _ficha(hp_actual=5), [evento()])
    transiciones.guardar_combate(CAMP, _combate(), [evento()])
    transiciones.registrar_evento(CAMP, evento())
    transiciones.guardar_entidad(
        CAMP, "pnj", "entidades/pnj.json", [evento()], PNJ(id="pnj-1", nombre="Mira")
    )

    assert llamadas == [CAMP, CAMP, CAMP, CAMP]


def test_excl_no_sobrescribe_un_pendiente_vivo_creado_a_mano(
    tmp_path, gestor, registro_eventos, transiciones, monkeypatch
):
    """Pendiente escrito por otra transición entre el paso 0 y el paso 2."""
    original = transiciones._asegurar_libre

    def simular_otra_transicion(campaña_id: str) -> None:
        original(campaña_id)
        destino = _ruta_pendiente(tmp_path)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            json.dumps({"version": 1, "campaña_id": CAMP, "incompleto": True}), encoding="utf-8"
        )

    monkeypatch.setattr(transiciones, "_asegurar_libre", simular_otra_transicion)

    with pytest.raises(TransicionInterrumpida):
        transiciones.guardar_ficha(CAMP, _ficha(hp_actual=4), [evento()])

    # Ni estado ni eventos; el pendiente ajeno sigue intacto.
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 20
    assert registro_eventos.listar(CAMP) == []
    assert json.loads(_ruta_pendiente(tmp_path).read_text())["incompleto"] is True


# --- reparación (paso 0 y `reparar`) ------------------------------------------


def test_fallo_entre_estado_y_evento_recupera_exactamente_un_evento(
    tmp_path, gestor, registro_eventos
):
    ev = evento("daño_aplicado", id="ev-recuperado")
    transiciones = _transiciones_para(tmp_path)
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlApendar)
    with pytest.raises(OSError):
        con_fallo.guardar_ficha(CAMP, _ficha(hp_actual=6), [ev])

    resultado = transiciones.reparar(CAMP)

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-recuperado"]
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 6
    assert not _ruta_pendiente(tmp_path).exists()
    assert resultado.eventos == ["ev-recuperado"]
    assert resultado.descartes == []


def test_reparar_es_idempotente_tres_veces(tmp_path, registro_eventos):
    ev = evento("daño_aplicado", id="ev-idem")
    transiciones = _transiciones_para(tmp_path)
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlApendar)
    with pytest.raises(OSError):
        con_fallo.guardar_ficha(CAMP, _ficha(hp_actual=6), [ev])

    primera = transiciones.reparar(CAMP)
    segunda = transiciones.reparar(CAMP)
    tercera = transiciones.reparar(CAMP)

    assert primera.eventos == ["ev-idem"]
    assert segunda.eventos == []
    assert tercera.eventos == []
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-idem"]


def test_reparar_sin_pendiente_es_no_op(tmp_path, transiciones):
    resultado = transiciones.reparar(CAMP)

    assert resultado.eventos == []
    assert resultado.descartes == []
    assert resultado.referencia == "nada"
    assert not _ruta_pendiente(tmp_path).exists()


def test_reparar_con_huella_distinta_descarta_sin_evento_fantasma(
    tmp_path, gestor, registro_eventos, transiciones, monkeypatch
):
    """Fallo antes de escribir el estado: el estado viejo es la verdad."""
    ev = evento("daño_aplicado", id="ev-fantasma")

    def fallo_previo(campaña_id, texto, personaje_id):
        raise OSError("caída antes de escribir el estado")

    monkeypatch.setattr(transiciones, "_escribir_estado_ficha", fallo_previo)
    with pytest.raises(OSError):
        transiciones.guardar_ficha(CAMP, _ficha(hp_actual=2), [ev])

    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 20
    assert registro_eventos.listar(CAMP) == []

    resultado = transiciones.reparar(CAMP)

    assert resultado.descartes
    assert resultado.eventos == []
    assert registro_eventos.listar(CAMP) == []
    assert not _ruta_pendiente(tmp_path).exists()
    # Idempotente también tras descartar.
    assert transiciones.reparar(CAMP).descartes == []


def test_reparar_no_duplica_cuando_el_evento_ya_esta_en_el_log(tmp_path, gestor, registro_eventos):
    """Fallo post-append y pre-unlink: el `id` ya está en el log ⇒ solo unlink."""
    ev = evento("daño_aplicado", id="ev-duplicado")
    transiciones = _transiciones_para(tmp_path)
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaTrasApendar)
    with pytest.raises(OSError):
        con_fallo.guardar_ficha(CAMP, _ficha(hp_actual=8), [ev])

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-duplicado"]

    resultado = transiciones.reparar(CAMP)

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-duplicado"]
    assert resultado.eventos == []
    assert not _ruta_pendiente(tmp_path).exists()


def test_reparar_multievento_recupera_ambos_y_solo_ambos(tmp_path, gestor, registro_eventos):
    """Commit de 2 eventos con fallo en el segundo: reparación ⇒ ambos, 1 vez."""
    ev1 = evento("consumible_usado", id="ev-multi-1")
    ev2 = evento("curacion_aplicada", id="ev-multi-2")
    transiciones = _transiciones_para(tmp_path)
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlSegundoEvento)
    with pytest.raises(OSError):
        con_fallo.guardar_ficha(CAMP, _ficha(hp_actual=20, inventario=[]), [ev1, ev2])

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-multi-1"]

    resultado = transiciones.reparar(CAMP)

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-multi-1", "ev-multi-2"]
    assert resultado.eventos == ["ev-multi-2"]
    transiciones.reparar(CAMP)
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-multi-1", "ev-multi-2"]


def test_reparar_pendiente_ilegible_da_error_con_instrucciones(tmp_path, transiciones):
    pendiente = _ruta_pendiente(tmp_path)
    pendiente.parent.mkdir(parents=True, exist_ok=True)
    pendiente.write_text("{ trun", encoding="utf-8")

    with pytest.raises(TransicionPendienteNoResolvible) as excinfo:
        transiciones.reparar(CAMP)

    mensaje = str(excinfo.value)
    assert "manual" in mensaje.lower()
    # No lo borra: la reparación automática no adivina (I-4).
    assert pendiente.exists()


# --- referencia (activo.json) --------------------------------------------------


def test_marcar_referencia_se_replaya_y_es_idempotente(tmp_path, transiciones, combate_gestor):
    combate = _combate()
    ev = evento("combate_iniciado", id="ev-marcar")

    transiciones.guardar_combate(
        CAMP, combate, [ev], referencia={"accion": "marcar", "combate_id": combate.id}
    )

    assert combate_gestor.cargar_activo(CAMP) is not None
    # replay manual: reescribir la misma referencia es inocuo.
    transiciones._escribir_referencia({"accion": "marcar", "combate_id": combate.id}, CAMP)
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == combate.id


def _gestores(tmp_path):
    """Los cuatro gestores de persistencia apuntando a `tmp_path`."""
    return {
        "gestor": GestorEstado(tmp_path),
        "registro_eventos": RegistroEventosEstado(tmp_path),
        "combate_gestor": GestorCombateNarrativo(tmp_path),
        "entidades_gestor": GestorEntidadesNarrativas(tmp_path),
    }

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        if ev.id == "ev-multi-2":
            raise OSError("caída entre los dos eventos")
        GestorTransiciones._append_evento(self, campaña_id, ev)


def _transiciones_para(tmp_path, clase=GestorTransiciones):
    """`GestorTransiciones` (o una subclase con fallo inyectado) sobre `tmp_path`."""
    return clase(**_gestores(tmp_path))


def _contenido_activo(tmp_path, campaña_id: str = CAMP):
    return ruta_activo(tmp_path, campaña_id).read_text(encoding="utf-8")


class TransicionQueFallaAlReferenciar(GestorTransiciones):
    """El paso 4 (referencia) falla tras escribir el estado.

    Es el escalón real de §6-3 y §6-5: el único caso en que la reparación tiene
    que replayar la referencia, porque el conmutador se cayó antes de escribir el
    puntero y antes de appendar.
    """

    def _aplicar_referencia(self, referencia, campaña_id):
        raise OSError("caída al escribir la referencia")


class TransicionQueFallaALaMitadDelAppend(GestorTransiciones):
    """Append interrumpido a media escritura: deja cola parcial (modelo S1).

    Simula el proceso muerto justo después de escribir parte de la línea, sin
    `fsync` ni salto de línea: es lo que `SIGKILL` deja en disco.
    """

    def _append_evento(self, campaña_id: str, ev: Evento) -> None:
        ruta = self.registro_eventos.ruta_eventos(campaña_id)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        texto = ev.model_dump_json()
        with ruta.open("a", encoding="utf-8") as f:
            f.write(texto[: len(texto) // 2])
        raise OSError("caída a mitad del append")


class TransicionQueFallaAlLeerElPendiente(GestorTransiciones):
    """Fallo de lectura del estado objetivo: no hay evidencia para decidir.

    Es el caso "el disco devuelve E/S transitoria al leer": la reparación debe
    negarse a actuar, no asumir que el estado no se escribió (lo contrario sería
    descartar una transición que sí se comitó).
    """

    def _estado_del_pendiente(self, objetivo, campaña_id):
        raise OSError("E/S transitoria al leer el estado (inyectada)")


class TransicionQueFallaAlEscribirCombate(GestorTransiciones):
    """Paso 3 (estado de combate) falla antes de escribir: cero escrituras."""

    def _escribir_estado_combate(self, campaña_id, texto, combate_id):
        raise OSError("caída al escribir el combate")


def test_fallo_antes_de_escribir_estado_descarta_sin_evento_ni_referencia(
    tmp_path, transiciones, registro_eventos, combate_gestor
):
    """6-2: el paso 3 abortó ⇒ huella divergente ⇒ descarte determinista.

    Sin evento fantasma: el estado viejo (aquí: ausencia del combate) es la
    verdad, y el proceso es idempotente.
    """
    combate = _combate()
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlEscribirCombate)
    with pytest.raises(OSError):
        con_fallo.guardar_combate(
            CAMP,
            combate,
            [evento("combate_iniciado", id="ev-iniciado")],
            referencia={"accion": "marcar", "combate_id": combate.id},
        )

    assert not combate_gestor.existe(CAMP, combate.id)
    assert registro_eventos.listar(CAMP) == []

    resultado = transiciones.reparar(CAMP)
    assert resultado.descartes
    assert resultado.eventos == []
    # El descarte es total: ni evento (no hay estado comitado que lo respalde) ni
    # referencia (no se marca activo de un combate que no llegó a disco).
    assert resultado.referencia == "nada"
    assert registro_eventos.listar(CAMP) == []
    assert not ruta_activo(tmp_path).exists()
    assert not _ruta_pendiente(tmp_path).exists()
    assert transiciones.reparar(CAMP).estado == "ausente"


def test_replay_de_marcar_es_incondicional(tmp_path, transiciones, combate_gestor):
    """`marcar` se replayea tal cual (6-5): reescribe la misma referencia."""
    combate = _combate()
    assert (
        transiciones._escribir_referencia({"accion": "marcar", "combate_id": combate.id}, CAMP)[0]
        == "aplicada"
    )
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == combate.id

    assert (
        transiciones._escribir_referencia({"accion": "marcar", "combate_id": combate.id}, CAMP)[0]
        == "aplicada"
    )
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == combate.id


def test_replay_de_limpiar_no_toca_el_activo_de_otro_combate(
    tmp_path, transiciones, combate_gestor
):
    """F3: `limpiar` solo actúa si el activo es el MISMO `combate_id`."""
    # Referencia ajena/no coincide: el activo de otro combate queda intacto.
    ajeno = _combate(id_="combate_ajeno")
    combate_gestor.guardar(ajeno)
    combate_gestor.marcar_activo(ajeno)

    assert (
        transiciones._escribir_referencia({"accion": "limpiar", "combate_id": "combate_1"}, CAMP)[0]
        == "omitida"
    )
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == "combate_ajeno"

    transiciones._escribir_referencia({"accion": "limpiar", "combate_id": "combate_ajeno"}, CAMP)
    assert not ruta_activo(tmp_path).exists()


def test_fallo_al_apendar_tras_terminar_repara_el_evento_y_la_referencia(
    tmp_path, transiciones, registro_eventos, combate_gestor
):
    """§6-3: el combate y su referencia sí se escribieron; el append no.

    El paso 4 va antes que el 5 porque el puntero es observable por las tools, así
    que al caer el append ya no queda nada que replayar: la reparación recupera el
    evento exactamente una vez y el veredicto de referencia es `nada` (no hay
    fichero que limpiar). El caso en que la reparación sí replaya `limpiar` es el
    de un fallo en el propio paso 4: `test_fallo_al_escribir_la_referencia...`.
    """
    combate = _combate()
    ev_terminado = evento("combate_terminado", id="ev-terminado")
    combate_gestor.guardar(combate)
    combate_gestor.marcar_activo(combate)

    # Paso 3 completo, paso 5 caído: el pendiente queda vivo y el activo intacto.
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlApendar)
    with pytest.raises(OSError):
        con_fallo.guardar_combate(
            CAMP,
            combate.model_copy(update={"estado": "terminado"}),
            [ev_terminado],
            referencia={"accion": "limpiar", "combate_id": combate.id},
        )

    assert combate_gestor.cargar(CAMP, combate.id).estado == "terminado"
    assert registro_eventos.listar(CAMP) == []
    # El paso 4 ya escribió la referencia, así que el caso §6-3 se cierra solo:
    # `limpiar` está satisfecho, no hay fichero, y la reparación se limita a
    # recuperar el evento exacto.
    assert not ruta_activo(tmp_path).exists()

    resultado = transiciones.reparar(CAMP)
    assert resultado.eventos == [ev_terminado.id]
    assert resultado.referencia == "nada"
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev_terminado.id]
    assert not ruta_activo(tmp_path).exists()
    assert transiciones.reparar(CAMP).estado == "ausente"


def test_referencia_rechaza_accion_desconocida(
    tmp_path, transiciones, registro_eventos, combate_gestor
):
    combate = _combate()
    with pytest.raises(ValueError):
        transiciones.guardar_combate(
            CAMP, combate, [evento()], referencia={"accion": "borrar", "combate_id": combate.id}
        )
    # Rechazo en el paso 1: cero escrituras (ni combate, ni evento, ni pendiente).
    assert not combate_gestor.existe(CAMP, combate.id)
    assert registro_eventos.listar(CAMP) == []
    assert not _ruta_pendiente(tmp_path).exists()


def test_combate_sin_referencia_deja_activo_intacto(tmp_path, transiciones, combate_gestor):
    combate = _combate()
    transiciones.guardar_combate(CAMP, combate, [evento()])
    assert combate_gestor.cargar_activo(CAMP) is None


# --- guardar_entidad ----------------------------------------------------------


def test_guardar_entidad_comita_la_lista_y_emite_evento(tmp_path, transiciones, registro_eventos):
    """`guardar_entidad` escribe por el gestor centralizado y auditá el cambio."""
    transiciones.entidades_gestor.guardar_pnj(CAMP, PNJ(id="pnj-0", nombre="Previo", importancia=4))
    ev = evento("entidad_guardada", id="ev-ent")

    transiciones.guardar_entidad(
        CAMP, "pnj", "entidades/pnj.json", [ev], PNJ(id="pnj-1", nombre="Mira")
    )

    persistidas = transiciones.entidades_gestor.listar_pnj(CAMP)
    assert [e.id for e in persistidas] == ["pnj-0", "pnj-1"]
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-ent"]
    # El pendiente se cierra.
    assert not _ruta_pendiente(tmp_path).exists()


def test_guardar_entidad_sin_gestor_centralizado_es_error(tmp_path, transiciones, registro_eventos):
    sin_entidades = GestorTransiciones(
        GestorEstado(tmp_path),
        RegistroEventosEstado(tmp_path),
        combate_gestor=GestorCombateNarrativo(tmp_path),
    )

    with pytest.raises(GestorEntidadesNoCentralizado):
        sin_entidades.guardar_entidad(
            CAMP, "pnj", "entidades/pnj.json", [evento()], PNJ(id="pnj-1", nombre="Mira")
        )

    # Error de cableado: cero escrituras.
    assert registro_eventos.listar(CAMP) == []
    assert not _ruta_pendiente(tmp_path).exists()


def test_guardar_entidad_rechaza_gestor_no_centralizado(tmp_path):
    transiciones = GestorTransiciones(
        GestorEstado(tmp_path),
        RegistroEventosEstado(tmp_path),
        combate_gestor=GestorCombateNarrativo(tmp_path),
        entidades_gestor=SimpleNamespace(),  # tipo equivocado
    )

    with pytest.raises(GestorEntidadesNoCentralizado):
        transiciones.guardar_entidad(
            CAMP, "pnj", "entidades/pnj.json", [evento()], PNJ(id="pnj-1", nombre="Mira")
        )


def test_entidades_gestor_se_resuelve_por_rutas_reales(tmp_path):
    gestor = GestorEntidadesNarrativas(tmp_path)
    transiciones = GestorTransiciones(
        GestorEstado(tmp_path),
        RegistroEventosEstado(tmp_path),
        combate_gestor=GestorCombateNarrativo(tmp_path),
        entidades_gestor=gestor,
    )
    assert transiciones.entidades_gestor is gestor


# --- durabilidad del append ----------------------------------------------------


def test_append_de_evento_hace_flush_y_fsync(tmp_path, registro_eventos, monkeypatch):
    transiciones = _transiciones_para(tmp_path)
    fsyncs: list[int] = []
    monkeypatch.setattr("os.fsync", lambda fd: fsyncs.append(fd))

    transiciones.registrar_evento(CAMP, evento())

    assert fsyncs, "el append de eventos debe fsync"
    assert [e.id for e in registro_eventos.listar(CAMP)]  # y sigue escribiéndose


def test_escritura_del_pendiente_hace_fsync(tmp_path, transiciones, monkeypatch):
    fsyncs: list[int] = []
    monkeypatch.setattr("os.fsync", lambda fd: fsyncs.append(fd))

    transiciones.guardar_ficha(CAMP, _ficha(hp_actual=13), [evento()])

    assert fsyncs, "la escritura del pendiente debe fsync"


# --- dedupe por id (I-5) -------------------------------------------------------


def test_contiene_id_detecta_eventos_del_log(tmp_path, registro_eventos):
    assert registro_eventos.contiene_id(CAMP, "no-existe") is False
    registro_eventos.registrar(CAMP, evento(id="ev-x"))
    assert registro_eventos.contiene_id(CAMP, "ev-x") is True
    assert registro_eventos.contiene_id("otra-campana", "ev-x") is False


def test_registrar_no_duplicatea_por_id_aunque_se_llame_dos_veces(
    tmp_path, transiciones, registro_eventos
):
    ev = evento("dedupe", id="ev-dedup")
    transiciones.registrar_evento(CAMP, ev)
    transiciones.registrar_evento(CAMP, ev)

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-dedup"]


# --- modelo de fallo declarado (S1) --------------------------------------------


def test_transicion_interrumpida_es_un_errores_de_transicion():
    assert issubclass(TransicionInterrumpida, Exception)
    assert issubclass(TransicionPendienteNoResolvible, TransicionInterrumpida)


# --- Reparaciones de Wave A (review del conmutador) ---------------------------
#
# Hallazgos del review de `eb0ee5b`, verificados y reproducidos aquí antes de
# tocar el conmutador. Cada uno es una ventana de pérdida de evento, no una
# duda de estilo.


def test_reparar_recupera_un_registrar_evento_interrumpido(
    tmp_path, transiciones, registro_eventos
):
    """Pendiente de evento-sin-mutación: la huella NO es la de un fichero.

    `registrar_evento` no escribe estado autoritativo, así que exigirle una
    huella coincidente de `eventos.jsonl` es un error de diseño: nunca coincide,
    `reparar` descarta y el evento se pierde en silencio (SIGKILL entre paso 2 y
    paso 5). El pendiente debe declararse `solo_evento` y repararse por `id`.
    """
    ev = evento("descanso_corto", id="ev-descanso")
    # Con el append caído queda el escenario real de SIGKILL: pendiente vivo y
    # evento ausente.
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlApendar)
    with pytest.raises(OSError):
        con_fallo.registrar_evento(CAMP, ev)
    assert registro_eventos.listar(CAMP) == []
    assert _ruta_pendiente(tmp_path).is_file()

    resultado = transiciones.reparar(CAMP)

    assert resultado.estado == "recuperada", resultado
    assert resultado.eventos == [ev.id]
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()


def test_reparar_no_repite_un_registrar_evento_ya_apendado(
    tmp_path, transiciones, registro_eventos
):
    """SIGKILL tras el append, antes del unlink: dedupe por `id`, no duplicado."""
    ev = evento("descanso_corto", id="ev-descanso")
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaTrasApendar)
    with pytest.raises(OSError):
        con_fallo.registrar_evento(CAMP, ev)
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]

    resultado = transiciones.reparar(CAMP)

    assert resultado.estado == "recuperada"
    assert resultado.eventos == []
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()


def test_reparar_aborta_si_el_estado_no_puede_leerse(tmp_path, transiciones, registro_eventos):
    """F2 del review: lectura fallida ≠ "el estado no se escribió".

    Interpretar un `OSError` como huella divergente borraría el pendiente y
    descartaría el evento de un estado **sí** comitado. `reparar` debe negarse a
    actuar y conservar el pendiente byte idéntico: sin evidencia no hay decisión.

    Punto de inyección: `_estado_del_pendiente`, el escalón que lee el fichero de
    estado para comparar la huella. El evento del pendiente ya está en el log, así
    que un descarte erróneo sería irrelevante para el log pero dejaría la
    auditoría sin cerrar; y en el caso simétrico (estado comitado, evento ausente)
    sería una pérdida definitiva.
    """
    ev = evento("combate_terminado", id="ev-lectura")
    combate = _combate()
    # Un pendiente vivo, tal como lo deja un fallo entre el paso 3 y el 5.
    con_append_caido = _transiciones_para(tmp_path, TransicionQueFallaAlApendar)
    with pytest.raises(OSError):
        con_append_caido.guardar_combate(
            CAMP,
            combate.model_copy(update={"estado": "terminado"}),
            [ev],
            referencia={"accion": "limpiar", "combate_id": combate.id},
        )
    assert _ruta_pendiente(tmp_path).is_file()

    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlLeerElPendiente)
    bytes_originales = _ruta_pendiente(tmp_path).read_bytes()

    with pytest.raises(TransicionPendienteNoResolvible) as exc:
        con_fallo.reparar(CAMP)

    assert "revisión manual" in str(exc.value).lower()
    # El pendiente sigue ahí, byte idéntico: no se descarta a ciegas.
    assert _ruta_pendiente(tmp_path).read_bytes() == bytes_originales


def test_reparar_resuelve_una_cola_parcial_antes_del_replay(
    tmp_path, transiciones, registro_eventos
):
    """F3 del review: un append interrumpido deja `}{...` ilegible para siempre.

    El escritor es único y monoproceso, así que la última línea del log sin
    `\\n` es por definición propia y interrumpida: o decodifica (se termina con
    el salto) o es basura del tamaño de una escritura parcial y se elimina antes
    de replayar. El log debe volver a ser legible por `listar`.
    """
    ev = evento("sanacion_aplicada", id="ev-curacion")
    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaALaMitadDelAppend)
    with pytest.raises(OSError):
        con_fallo.guardar_ficha(CAMP, _ficha(hp_actual=9), [ev])

    ruta = registro_eventos.ruta_eventos(CAMP)
    assert not ruta.read_text(encoding="utf-8").endswith("\n")  # línea truncada

    resultado = transiciones.reparar(CAMP)

    assert resultado.estado == "recuperada"
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert not _ruta_pendiente(tmp_path).exists()


def test_dedupe_por_id_rechaza_un_payload_distinto(tmp_path, transiciones, registro_eventos):
    """F4 del review: mismo `id` con payload distinto no es el mismo evento.

    Tratar cualquier coincidencia de `id` como "ya registrado" permitiría comitar
    un estado nuevo conservando un evento antiguo que ya no lo audita. Se
    conserva el evento por `id`: si el contenido difiere, se aborta.
    """
    ev = evento("daño_aplicado", id="ev-colision", datos={"cantidad": 3})
    registro_eventos.registrar(CAMP, ev)

    # Mismo `id`, otro payload: no es el mismo evento, así que el dedupe no
    # puede fingir que ya está registrado.
    divergente = evento("daño_aplicado", id="ev-colision", datos={"cantidad": 99})

    with pytest.raises(EventoDivergente):
        transiciones.registrar_evento(CAMP, divergente)

    # Nada escrito: ni el pendiente ni el estado, y el log intacto.
    assert not _ruta_pendiente(tmp_path).exists()
    assert [e.datos for e in registro_eventos.listar(CAMP)] == [{"cantidad": 3}]


def test_orden_estado_referencia_evento_unlink(tmp_path, transiciones, combate_gestor, monkeypatch):
    """Orden observable del commit: estado, referencia, eventos, unlink.

    Es el orden de la spec y el de la herramienta real: `combate.iniciar_combate`
    escribe el combate y marca el activo antes de appendar
    (`herramientas/combate.py:450-451`). El paso 4 no puede ir después del append:
    el puntero es observable por `combate.estado`, así que diferirlo haría
    dependiente del éxito del commit un estado que el jugador ya consultaría.
    """
    orden: list[str] = []

    def spy_estado(campaña_id, texto, combate_id):
        orden.append("estado")
        return GestorTransiciones._escribir_estado_combate(
            transiciones, campaña_id, texto, combate_id
        )

    def spy_referencia(referencia, campaña_id):
        orden.append("referencia")
        return GestorTransiciones._aplicar_referencia(transiciones, referencia, campaña_id)

    def spy_evento(campaña_id, ev):
        orden.append("evento")
        return RegistroEventosEstado.registrar(transiciones.registro_eventos, campaña_id, ev)

    def spy_unlink(campaña_id):
        orden.append("unlink")
        return GestorTransiciones._cerrar(transiciones, campaña_id)

    monkeypatch.setattr(transiciones, "_escribir_estado_combate", spy_estado)
    monkeypatch.setattr(transiciones, "_aplicar_referencia", spy_referencia)
    monkeypatch.setattr(transiciones, "_append_evento", spy_evento)
    monkeypatch.setattr(transiciones, "_cerrar", spy_unlink)

    combate = _combate()
    transiciones.guardar_combate(
        CAMP,
        combate,
        [evento("combate_iniciado", id="ev-orden-ref")],
        referencia={"accion": "marcar", "combate_id": combate.id},
    )

    assert orden == ["estado", "referencia", "evento", "unlink"]
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == combate.id


def test_commit_aplica_la_referencia_con_la_misma_condicion_que_reparar(
    tmp_path, transiciones, registro_eventos, combate_gestor
):
    """El puntero termina en el mismo sitio se aplique en el commit o en la reparación.

    "marcar" se nota en cuanto se comita: "combate.iniciar_combate" consulta el
    puntero para rechazar un segundo combate y "combate.estado" sin
    "combate_id" responde por él. "limpiar" va condicionado por "combate_id",
    la condición viva de "combate.terminar", así que un pendiente antiguo no
    borra el activo de otra transición (criterio 12-9).
    """
    combate = _combate()
    combate_gestor.guardar(combate)

    transiciones.guardar_combate(
        CAMP,
        combate,
        [evento("combate_iniciado", id="ev-marcar-vivo")],
        referencia={"accion": "marcar", "combate_id": combate.id},
    )
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == combate.id

    transiciones.guardar_combate(
        CAMP,
        combate.model_copy(update={"estado": "terminado"}),
        [evento("combate_terminado", id="ev-ref-final")],
        referencia={"accion": "limpiar", "combate_id": combate.id},
    )
    assert not ruta_activo(tmp_path).exists()
    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-marcar-vivo", "ev-ref-final"]
    assert transiciones.reparar(CAMP).estado == "ausente"


def test_fallo_en_el_paso_de_referencia_se_replaya_al_reparar(
    tmp_path, transiciones, registro_eventos, combate_gestor
):
    """§6-5: el paso 4 cae tras escribir el estado; la reparación lo replaya.

    Es el único caso en que `reparar` escribe el puntero: el estado ya está en
    disco (huella coincidente) y ningún evento se apendó. Con `marcar` el replay es
    incondicional y el evento se recupera exactamente una vez.
    """
    combate = _combate()
    ev = evento("combate_iniciado", id="ev-ref-caido")

    con_fallo = _transiciones_para(tmp_path, TransicionQueFallaAlReferenciar)
    with pytest.raises(OSError):
        con_fallo.guardar_combate(
            CAMP,
            combate,
            [ev],
            referencia={"accion": "marcar", "combate_id": combate.id},
        )

    # Estado escrito, puntero ausente, evento ausente, pendiente vivo.
    assert combate_gestor.cargar(CAMP, combate.id).estado == "activo"
    assert not ruta_activo(tmp_path).exists()
    assert registro_eventos.listar(CAMP) == []
    assert _ruta_pendiente(tmp_path).is_file()

    resultado = transiciones.reparar(CAMP)
    assert resultado.eventos == [ev.id]
    assert resultado.referencia == "aplicada"
    assert json.loads(_contenido_activo(tmp_path))["combate_id"] == combate.id
    assert [e.id for e in registro_eventos.listar(CAMP)] == [ev.id]
    assert transiciones.reparar(CAMP).estado == "ausente"


# -- colisión de `id` DENTRO del mismo lote (review R0-03, F4) ----------------


def test_dos_eventos_del_mismo_lote_con_el_mismo_id_y_payload_distinto_abortan(
    tmp_path, gestor, registro_eventos
):
    """Un lote con dos `id` repetidos y payloads distintos no puede comitarse.

    El dedupe del paso 5 es por `id`, así que antes de este fix el segundo evento se
    saltaba en silencio: el log se quedaba con `tipo_a`, el pendiente se fazia
    (`unlink`) y el estado quedaba mutado con un evento de los dos. Eso es I-5 roto
    por dentro del propio commit, no por una caída: ninguna reparación lo recupera
    porque el pendiente ya no existe.

    `assert_no_divergentes` mira el log ya persistido pero no el lote, y
    `_apendar_pendientes` consultaba solo el log. La comprobación del lote tiene que
    hacerse en el paso 1, con cero escrituras, como el resto del contrato.
    """
    ev1 = evento("tipo_a", id="ev-colision")
    ev2 = evento("tipo_b", id="ev-colision")  # mismo `id`, payload distinto
    assert ev1.id == ev2.id
    transiciones = _transiciones_para(tmp_path)

    with pytest.raises(EventoDivergente):
        transiciones.guardar_ficha(CAMP, _ficha(hp_actual=5), [ev1, ev2])

    # Cero escrituras: ni ficha, ni evento, ni pendiente.
    assert registro_eventos.listar(CAMP) == []
    assert gestor.cargar_ficha(CAMP, PJ).hp_actual == 20
    assert not _ruta_pendiente(tmp_path).exists()


def test_el_mismo_id_con_el_mismo_payload_no_es_una_colision(tmp_path, gestor, registro_eventos):
    """Un lote con un `id` repetido y payload idéntico tampoco vale: mismo contrato.

    No es un caso legitimo —una tool no debe emitir dos veces el mismo hecho—, pero
    la distinción importa para no confundir "divergente" con "repetido": el
    duplicado idéntico es inocuo para el log y debe fallar por el mismo motivo
    explícito, no pasar y escribir un evento por los dos.
    """
    ev1 = evento("tipo_a", id="ev-repetido")
    transiciones = _transiciones_para(tmp_path)

    with pytest.raises(EventoDivergente):
        transiciones.guardar_ficha(CAMP, _ficha(hp_actual=5), [ev1, ev1.model_copy()])

    assert registro_eventos.listar(CAMP) == []


def test_un_lote_valido_de_dos_eventos_sigue_comitando(tmp_path, gestor, registro_eventos):
    """Guarda del fix: los dos `id` distintos del caso real no se ven afectados."""
    ev1 = evento("consumible_usado", id="ev-ok-1")
    ev2 = evento("curacion_aplicada", id="ev-ok-2")
    transiciones = _transiciones_para(tmp_path)

    transiciones.guardar_ficha(CAMP, _ficha(hp_actual=20, inventario=[]), [ev1, ev2])

    assert [e.id for e in registro_eventos.listar(CAMP)] == ["ev-ok-1", "ev-ok-2"]
