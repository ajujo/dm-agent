"""Integración de las tools con `GestorTransiciones` (R0-03 B3/B4/B5/B6).

Lo que se comprueba aquí es el **contrato de integración**, no el conmutador (ese
está en `test_transicion_estado.py`):

1. Ninguna herramienta que muta estado escribe por su cuenta: todas pasan por el
   conmutador, único que abre `transicion_pendiente.json`.
2. Tras cada tool de mutación el pendiente está ausente (se cerró) y su evento está
   en el log: estado y auditoría no pueden divergir (I-1 + I-8).
3. Si el conmutador aborta (`TransicionInterrumpida`), la tool devuelve `ok=False`
   con el estado viejo intacto: nunca un crash ni una mutación huérfana.
4. `GestorEstado.guardar_ficha` sigue siendo el escritor persistido sin transición:
   lo llaman ~97 sitios de tests y el propio conmutador, y no puede abrir un segundo
   pendiente sobre la campaña.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.evento import crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.seleccion import ErrorResolucionCampaña
from dm_agent.estado.transicion import (
    _FICHERO_PENDIENTE,
    GestorTransiciones,
    TransicionInterrumpida,
)
from dm_agent.herramientas.combate import crear_tools_combate
from dm_agent.herramientas.condiciones import crear_tools_condiciones
from dm_agent.herramientas.entidades import crear_tools_entidades
from dm_agent.herramientas.ficha import crear_tools_ficha
from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
from dm_agent.herramientas.inventario import crear_tools_inventario
from dm_agent.herramientas.registro import (
    RegistroHerramientas,
    nombre_interno_a_api,
)
from dm_agent.llm.cliente import ToolCall
from dm_agent.memoria.entidades import GestorEntidadesNarrativas
from dm_agent.nucleo.agente import AgenteDM
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.nucleo.mutaciones import MutadorFicha, SinRegistroDeEventos

CAMP = "campana_r003b"
PJ = "tyr"
# `campañas` se compone sin la eñe literal: los generadores de archivos de este
# repo no siempre preservan UTF-8 y un nombre de directorio mal escrito hace que
# los asserts de ausencia pasen siempre (falso verde).
DIR_CAMPANAS = "campa" + chr(241) + "as"

# Tool que escribe el pendiente por cada mutación; los eventos sin mutación
# (`registrar_evento`) también lo usan, pero aquí solo interesan las mutaciones.
#
# Los nombres se copian de `crear_tools_*`, no de memoria ni de un alias: un nombre
# mal escrito aquí se registra como `HerramientaNoRegistrada` en tiempo de ejecución y
# el test fallaría por un motivo falso, así que la lista se comprueba contra el
# registro real en `test_el_registro_del_bucle_cubre_las_mutaciones`.
HERRAMIENTAS_CON_MUTACION = {
    "ficha.guardar",
    "ficha.actualizar",
    "hp_xp.aplicar_daño",
    "hp_xp.aplicar_curacion",
    "hp_xp.otorgar_xp",
    "hp_xp.aplicar_descanso",
    "hp_xp.tirar_salvacion_muerte",
    "hp_xp.estabilizar_personaje",
    "inventario.añadir",
    "inventario.quitar",
    "inventario.equipar",
    "inventario.desequipar",
    "inventario.usar_consumible_curacion",
    "condiciones.aplicar_condicion",
    "condiciones.retirar_condicion",
    "entidad.guardar_pnj",
    "entidad.guardar_lugar",
    "entidad.guardar_pista",
    "entidad.guardar_objetivo",
    "entidad.guardar_frente",
    "combate.iniciar",
    "combate.terminar",
    "combate.añadir_enemigo",
    "combate.daño_enemigo",
    "combate.tirar_iniciativa",
    "combate.avanzar_turno",
    "combate.atacar_enemigo",
    "combate.atacar_personaje",
    "combate.registrar_accion_turno",
    "combate.proponer_reaccion",
    "combate.resolver_reaccion",
}


def _ficha_dict(**cambios):
    base = {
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
        "hp_max": 20,
        "hp_actual": 20,
        "ca": 16,
        "bonificador_competencia": 2,
        "xp": 100,
    }
    base.update(cambios)
    return base


def ruta_pendiente(tmp_path, campaña_id: str = CAMP) -> Path:
    return tmp_path.joinpath(DIR_CAMPANAS, campaña_id, _FICHERO_PENDIENTE)


@pytest.fixture
def storage(tmp_path):
    """Storage con `GestorEstado` cableado al conmutador y las tools registradas."""
    gestor = GestorEstado(tmp_path)
    # R1-06 W6: el bucle resuelve la campaña por autoridad moderna (explícita/selector), no
    # por `campaña_activa`. El escenario necesita CAMP **registrada** para poder seleccionarla;
    # el pendiente y la ficha siguen siendo la historia que el test mide.
    gestor.escribir_meta_por_texto(CAMP, texto_meta_persistido(Campaña(id=CAMP, nombre=CAMP)))
    eventos = RegistroEventosEstado(tmp_path)
    combate = GestorCombateNarrativo(tmp_path)
    entidades = GestorEntidadesNarrativas(tmp_path)
    transiciones = GestorTransiciones(
        gestor, eventos, combate_gestor=combate, entidades_gestor=entidades
    )
    gestor.transiciones = transiciones  # delegado del escritor de fichas

    reg = RegistroHerramientas()

    # Autoridad de campaña del runtime (W8b) para el binding de despacho.

    reg.campaña_autoridad = CAMP
    registro_eventos = RegistroEventosEstado(tmp_path)
    for tool in crear_tools_ficha(gestor, registro_eventos, transiciones=transiciones):
        reg.registrar(tool)
    for tool in crear_tools_hp_xp(gestor, eventos, transiciones=transiciones):
        reg.registrar(tool)
    for tool in crear_tools_inventario(gestor, eventos, transiciones=transiciones):
        reg.registrar(tool)
    for tool in crear_tools_condiciones(gestor, eventos, transiciones=transiciones):
        reg.registrar(tool)
    for tool in crear_tools_entidades(entidades, eventos, transiciones=transiciones):
        reg.registrar(tool)
    for tool in crear_tools_combate(combate, eventos, gestor, transiciones=transiciones):
        reg.registrar(tool)
    return {
        "reg": reg,
        "gestor": gestor,
        "eventos": eventos,
        "combate": combate,
        "entidades": entidades,
        "transiciones": transiciones,
        "tmp": tmp_path,
    }


# Helper de montaje, no una mutación medida: escribe la ficha con `GestorEstado`
# directo y **sin** evento, en lugar de pasar por `ficha.guardar`.
#
# No es un atajo: `ficha.guardar` es una mutación real y desde R0-03 deja su evento
# `ficha_guardada` en el log. Los tests de este fichero cuentan los eventos que
# produjo **la acción que miden** (`assert len(eventos.listar(CAMP)) == 3`); si el
# montaje del escenario añadiera un evento, esos asserts contarían uno de más y el
# fallo culparía a la tool medida por un hecho del telonero. Montar por el escritor
# puro mantiene el log en cero antes de medir, que es lo que se quiere comprobar.
def _crear_ficha(s, **cambios):
    s["gestor"].guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict(**cambios)))


def _tipos(s):
    return [e.tipo for e in s["eventos"].listar(CAMP)]


class _ClienteInutil:
    """Cliente LLM que nunca se llama.

    `AgenteDM` lo pide en el constructor pero `_ejecutar_tool_call` no lo usa: se
    ejecuta la tool directamente. Sustituir el agente real por este objeto es lo que
    permite probar la captura del fallo de `append` sin levantar un modelo ni una
    sesión en disco.
    """

    def completar(self, *a, **k):  # pragma: no cover - debe ser inalcanzable
        raise AssertionError("el fallo de append se captura antes de hablar con el LLM")


def _crear_ficha_en(s, campaña_id: str, **cambios) -> None:
    """Ficha de montaje en otra campana (para probar que el arranque no la toca)."""
    s["gestor"].guardar_ficha(campaña_id, Ficha.model_validate(_ficha_dict(**cambios)))


def _api(nombre_interno: str) -> str:
    """Nombre API real del registro, no transcrito a mano.

    El registro normaliza acentos al generar el nombre de API
    (`hp_xp.aplicar_daño` -> `hp_xp_aplicar_dano`); escribirlo de memoria daría
    `herramienta desconocida` y el test pasaría por el motivo equivocado.
    """
    return nombre_interno_a_api(nombre_interno)


def _agente(s):
    """Ejecutor de tool calls del bucle, sobre el registro ya cableado."""
    return AgenteDM(
        _ClienteInutil(),
        s["reg"],
        sesion=None,
        system_prompt="SYSTEM-BASE-DM",
        gestor_combate=s["combate"],
        campaña_id=CAMP,
    )


# --- B4: `GestorEstado.guardar_ficha` NO es una transición --------------------


def test_el_delegado_no_abre_pendiente(tmp_path):
    """`GestorEstado.guardar_ficha` delega sin abrir un segundo pendiente.

    Lo invocan ~97 sitios de tests y el propio conmutador; si cada llamada abriera
    su pendiente, toda transición anidaría dos y el paso 0 se auto-repararía.
    """
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos)
    gestor.transiciones = transiciones

    gestor.guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict()))

    assert not ruta_pendiente(tmp_path).exists()
    assert transiciones.reparar(CAMP).estado == "ausente"
    assert eventos.listar(CAMP) == []


def test_sin_delegado_guardar_ficha_sigue_escribiendo(tmp_path):
    """Un `GestorEstado` sin cablear (fixtures existentes) persiste igual.

    La delegación es opcional: no puede exigir conmutador para escribir una ficha.
    """
    gestor = GestorEstado(tmp_path)
    ruta = gestor.guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict()))
    assert ruta.is_file()
    assert gestor.cargar_ficha(CAMP, PJ).nombre == "Tyr"


def test_snapshot_se_conserva_con_delegado(tmp_path):
    """La delegación no pierde el snapshot pre-sobrescritura de F3.2."""
    gestor = GestorEstado(tmp_path, snapshots=True)
    gestor.transiciones = GestorTransiciones(gestor, RegistroEventosEstado(tmp_path))

    gestor.guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict()))
    gestor.guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict(hp_actual=10)))

    snaps = list(gestor.ruta_campaña(CAMP).joinpath("snapshots").glob("ficha_tyr_*.json"))
    assert len(snaps) == 1
    assert json.loads(snaps[0].read_text(encoding="utf-8"))["hp_actual"] == 20


# --- B3/B5/B6: cada tool deja evento y pendiente cerrado ----------------------

MUTACIONES: list[tuple[str, dict, str]] = [
    (
        "hp_xp.aplicar_daño",
        {"campaña_id": CAMP, "personaje_id": PJ, "cantidad": 5, "motivo": "hachazo"},
        "daño_aplicado",
    ),
    (
        # `hp_actual: 10` en el montaje no es un detalle: curar a un personaje que ya
        # está a HP máximo es el no-op honesto de la tool (aviso, cero escrituras, cero
        # eventos), y como tal está cubierto en `test_no_op_idempotente...`. Un
        # parametrizado con ficha a tope no mutaría nada y su assert de evento sería un
        # falso verde: pasaría aunque la tool no escribiera nunca.
        "hp_xp.aplicar_curacion",
        {
            "campaña_id": CAMP,
            "personaje_id": PJ,
            "cantidad": 3,
            "motivo": "poción",
            "_hp_antes": 10,
        },
        "curacion_aplicada",
    ),
    (
        "hp_xp.otorgar_xp",
        {"campaña_id": CAMP, "personaje_id": PJ, "cantidad": 300, "motivo": "tesoro"},
        "xp_otorgada",
    ),
    (
        "hp_xp.estabilizar_personaje",
        {"campaña_id": CAMP, "personaje_id": PJ, "motivo": "atención"},
        "personaje_estabilizado",
    ),
    (
        "inventario.añadir",
        {
            "campaña_id": CAMP,
            "personaje_id": PJ,
            "objeto": {"id": "espada-larga", "nombre": "Espada larga", "cantidad": 1},
        },
        "objeto_añadido",
    ),
    (
        "inventario.quitar",
        {
            "campaña_id": CAMP,
            "personaje_id": PJ,
            "objeto_id": "espada-larga",
            "cantidad": 1,
        },
        "objeto_quitado",
    ),
    (
        "condiciones.aplicar_condicion",
        {"campaña_id": CAMP, "personaje_id": PJ, "condicion": "cegado"},
        "condicion_aplicada",
    ),
    (
        "condiciones.retirar_condicion",
        {"campaña_id": CAMP, "personaje_id": PJ, "condicion": "cegado"},
        "condicion_retirada",
    ),
    (
        "entidad.guardar_pnj",
        {"campaña_id": CAMP, "id": "pnj_grifo", "nombre": "Grifo", "rol": "bestia"},
        None,
    ),
]

# Herramienta que hay que invocar antes para que la mutación sea válida.
_PRE: dict[str, tuple[str, dict]] = {
    "inventario.quitar": (
        "inventario.añadir",
        {
            "campaña_id": CAMP,
            "personaje_id": PJ,
            "objeto": {"id": "espada-larga", "nombre": "Espada larga", "cantidad": 1},
        },
    ),
    "condiciones.retirar_condicion": (
        "condiciones.aplicar_condicion",
        {"campaña_id": CAMP, "personaje_id": PJ, "condicion": "cegado"},
    ),
    "hp_xp.estabilizar_personaje": (
        "hp_xp.aplicar_daño",
        {"campaña_id": CAMP, "personaje_id": PJ, "cantidad": 99},
    ),
}


@pytest.mark.parametrize("nombre,args,tipo", MUTACIONES, ids=[m[0] for m in MUTACIONES])
def test_cada_mutacion_deja_evento_y_pendiente_cerrado(storage, nombre, args, tipo):
    """I-1 + I-2 + I-8 después de cada tool: evento en el log, pendiente ausente."""
    s = storage
    args = dict(args)
    # `_hp_antes` monta el escenario, no es un argumento de la tool: los esquemas
    # rechazan claves desconocidas, así que se retira del `dispatch` y se usa para
    # escribir la ficha inicial con el HP que la mutación necesita para no ser no-op.
    _crear_ficha(s, hp_actual=args.pop("_hp_antes", 20))
    if nombre in _PRE:
        pre_nombre, pre_args = _PRE[nombre]
        assert s["reg"].dispatch(pre_nombre, ctx=None, **pre_args).ok

    res = s["reg"].dispatch(nombre, ctx=None, **args)
    assert res.ok, res.errores

    assert not ruta_pendiente(s["tmp"]).exists(), f"{nombre} dejó un pendiente abierto"
    assert s["transiciones"].reparar(CAMP).estado == "ausente"
    if tipo is not None:
        assert tipo in _tipos(s), f"{nombre} no registró {tipo!r}"


def test_los_eventos_llevan_la_tool_que_los_produjo(storage):
    """El campo `tool` del evento identifica a la herramienta: sin él la auditoría
    no es auditable, y el pendiente lo usa para nombrar la transición."""
    s = storage
    _crear_ficha(s)

    assert (
        s["reg"]
        .dispatch("hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=5)
        .ok
    )
    assert (
        s["reg"]
        .dispatch(
            "condiciones.aplicar_condicion",
            ctx=None,
            campaña_id=CAMP,
            personaje_id=PJ,
            condicion="cegado",
        )
        .ok
    )

    evs = s["eventos"].listar(CAMP)
    assert [e.tool for e in evs] == ["hp_xp.aplicar_daño", "condiciones.aplicar_condicion"]


def test_daño_y_curacion_dejan_hp_coherente_con_el_evento(storage):
    """`hp_antes`/`hp_despues` del evento coinciden con la ficha en disco."""
    s = storage
    _crear_ficha(s)

    assert (
        s["reg"]
        .dispatch("hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=5)
        .ok
    )
    assert (
        s["reg"]
        .dispatch("hp_xp.aplicar_curacion", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=2)
        .ok
    )

    evs = [e for e in s["eventos"].listar(CAMP) if "hp_antes" in e.datos]
    assert [e.datos["hp_antes"] for e in evs] == [20, 15]
    assert [e.datos["hp_despues"] for e in evs] == [15, 17]
    assert s["gestor"].cargar_ficha(CAMP, PJ).hp_actual == 17


def test_dos_mutaciones_del_mismo_id_no_dejan_pendiente_colgado(storage):
    """Dos tools seguidas: cada una cierra su pendiente (cardinalidad 1 por campaña)."""
    s = storage
    _crear_ficha(s)

    for nombre, args, _ in [MUTACIONES[0], MUTACIONES[1], MUTACIONES[2]]:
        assert s["reg"].dispatch(nombre, ctx=None, **args).ok
        assert not ruta_pendiente(s["tmp"]).exists()

    assert len(s["eventos"].listar(CAMP)) == 3


# --- no-op y errores de negocio: cero escrituras ------------------------------


def test_no_op_idempotente_no_abre_pendiente_ni_evento(storage):
    """Condición ya presente: no escribe, no abre pendiente, no añade evento."""
    s = storage
    _crear_ficha(s)
    assert (
        s["reg"]
        .dispatch(
            "condiciones.aplicar_condicion",
            ctx=None,
            campaña_id=CAMP,
            personaje_id=PJ,
            condicion="cegado",
        )
        .ok
    )
    antes = len(s["eventos"].listar(CAMP))

    res = s["reg"].dispatch(
        "condiciones.aplicar_condicion",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        condicion="cegado",
    )

    assert res.ok and res.datos["cambio"] is False
    assert len(s["eventos"].listar(CAMP)) == antes
    assert not ruta_pendiente(s["tmp"]).exists()
    assert s["transiciones"].reparar(CAMP).estado == "ausente"


def test_error_de_negocio_no_deja_pendiente(storage):
    """`ok=False` por ficha inexistente: sin pendiente abierto ni evento."""
    s = storage
    _crear_ficha(s)

    res = s["reg"].dispatch(
        "hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id="nadie", cantidad=5
    )

    assert not res.ok
    assert not ruta_pendiente(s["tmp"]).exists()
    assert _tipos(s) == []
    assert s["transiciones"].reparar(CAMP).estado == "ausente"


def test_ficha_invalida_no_deja_pendiente(storage):
    """Un candidato que no valida aborta antes del paso 2: cero escrituras."""
    s = storage
    ficha_mala = _ficha_dict(hp_actual=-1)

    res = s["reg"].dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=ficha_mala)

    assert not res.ok
    assert not ruta_pendiente(s["tmp"]).exists()
    assert s["gestor"].listar_fichas(CAMP) == []


# --- el conmutador aborta: tool-error, no crash -------------------------------


def test_transicion_interrumpida_llega_como_tool_error(storage):
    """§5/§8: `TransicionInterrumpida` se traduce a `ok=False`, ficha vieja intacta."""
    s = storage
    _crear_ficha(s)
    hp_viejo = s["gestor"].cargar_ficha(CAMP, PJ).hp_actual
    transiciones = s["transiciones"]

    def aborta(*a, **k):
        raise TransicionInterrumpida("el candidato no pasa la validación")

    transiciones._abrir = aborta  # type: ignore[method-assign]
    try:
        datos, ok = _agente(s)._ejecutar_tool_call(
            ToolCall(
                id="call-1",
                nombre_api=_api("hp_xp.aplicar_daño"),
                argumentos={"campaña_id": CAMP, "personaje_id": PJ, "cantidad": 5},
                argumentos_json="{}",
            )
        )
    finally:
        del transiciones._abrir  # type: ignore[attr-defined]

    assert not ok
    assert "candidato no pasa" in datos["error"]
    assert s["gestor"].cargar_ficha(CAMP, PJ).hp_actual == hp_viejo
    assert _tipos(s) == []
    assert not ruta_pendiente(s["tmp"]).exists()


def test_fallo_de_apend_deja_el_pendiente_y_lo_recupera_la_siguiente_tool(storage):
    """El append cae: queda el pendiente y la siguiente mutación recupera el evento.

    El estado ya está en disco, así que `reparar` (paso 0 de la siguiente tool)
    reaparece el evento perdido: ningún evento se pierde entre llamadas.

    Se invoca a través de `AgenteDM._ejecutar_tool_call` y no de `dispatch` directo,
    que es lo que hace el bucle real [v3:F1]: el `OSError` **sube** de la tool por
    diseño (el registro no filtra fallos de E/S, serían bugs disfrazados de tool-error)
    y quien lo convierte en `ok=False` es el ejecutor del turno. Probar contra
    `dispatch` probaría una capa que en producción no ve ese fallo.
    """
    s = storage
    _crear_ficha(s)
    transiciones = s["transiciones"]
    original = transiciones._append_evento
    estado = {"roto": True}

    def apend_roto(campaña_id, evento):
        if estado["roto"]:
            estado["roto"] = False
            raise OSError("disco lleno")
        return original(campaña_id, evento)

    transiciones._append_evento = apend_roto  # type: ignore[method-assign]
    agente = _agente(s)
    try:
        datos, ok = agente._ejecutar_tool_call(
            ToolCall(
                id="call-1",
                nombre_api=_api("hp_xp.aplicar_daño"),
                argumentos={"campaña_id": CAMP, "personaje_id": PJ, "cantidad": 5},
                argumentos_json="{}",
            )
        )
    finally:
        del transiciones._append_evento  # type: ignore[attr-defined]

    # La sesión sobrevive: `ok=False` en lugar de una excepción fuera del turno.
    assert not ok
    assert "disco lleno" in datos["error"]
    assert ruta_pendiente(s["tmp"]).is_file(), "el pendiente debe quedar para reparar"
    # El estado SÍ se escribió: por eso el mensaje avisa en lugar de negar la mutación.
    assert s["gestor"].cargar_ficha(CAMP, PJ).hp_actual == 15
    assert _tipos(s) == [], "el evento todavía no está en el log"

    siguiente = s["reg"].dispatch(
        "hp_xp.aplicar_curacion", ctx=None, campaña_id=CAMP, personaje_id=PJ, cantidad=2
    )
    assert siguiente.ok, siguiente.errores

    assert not ruta_pendiente(s["tmp"]).exists()
    # Cada `id` exactamente una vez: el de T1 recuperado y el de T2, sin duplicados.
    assert _tipos(s) == ["daño_aplicado", "curacion_aplicada"]


# --- reparación al arrancar el bucle -----------------------------------------


def _pendiente_huerfano(s, campaña_id: str = CAMP, cantidad: int = 3) -> None:
    """Deja la campana con un pendiente abierto, como lo dejaria una caida.

    No se fabrica el JSON a mano: un pendiente con claves inventadas se descartaria
    por ilegible y el test pasaria comprobando otra cosa. Se interrumpe una
    transicion real de `hp_xp.aplicar_daño` con el paso de append, dejando el estado
    **ya escrito** en disco y el evento sin appendar, que es el hueco exacto que
    `reparar` tiene que cerrar (§6 "Entre estado y append").

    El `OSError` se propaga: `dispatch` no filtra fallos de E/S a proposito, y quien
    lo convierte en tool-error es el ejecutor del turno. Aqui se deja salir porque lo
    que se quiere es el disco tal como lo dejaria un proceso muerto.
    """
    # Primera transición comitada hasta el final: sin ella la campana no tiene ficha
    # y la segunda (la que se interrumpe) rechazaria antes de abrir pendiente.
    primera = s["reg"].dispatch(
        "hp_xp.aplicar_daño",
        ctx=None,
        campaña_id=campaña_id,
        personaje_id=PJ,
        cantidad=5,
    )
    assert primera.ok, primera.errores

    transiciones = s["transiciones"]
    original = transiciones._append_evento
    disparado = {"no": True}

    def revienta(campaña, evento):
        if disparado["no"]:
            disparado["no"] = False
            raise OSError("caida entre estado y append")
        return original(campaña, evento)

    transiciones._append_evento = revienta  # type: ignore[method-assign]
    try:
        s["reg"].dispatch(
            "hp_xp.aplicar_daño",
            ctx=None,
            campaña_id=campaña_id,
            personaje_id=PJ,
            cantidad=cantidad,
        )
    except OSError:
        pass
    finally:
        del transiciones._append_evento  # type: ignore[attr-defined]
    assert ruta_pendiente(s["tmp"], campaña_id).exists()


def _config_de_prueba(tmp_path) -> Path:
    """Config minima que `SesionInteractiva` exige, bajo el arbol del test.

    `ClienteLLM.desde_config` lee `modelos.json` **y** `perfiles.json` y valida que el
    perfil apunte a un endpoint existente, asi que hay que escribir los dos ficheros
    con forma real (envoltorios `{"version": 1, ...}`) en lugar de improvisar un
    perfil suelto: un perfil mal formado daria `ErrorConfiguracionLLM` y el test
    fallaria por configuracion, no por la reparacion que se esta probando.

    El `storage` del proyecto apunta a un directorio del test: si alguna ruta se
    derivara mal, la escritura cae en `tmp_path` y no en el repo.
    """
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "local_prueba": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "local_prueba",
                        "modelo": "modelo-prueba",
                        "max_tokens": 256,
                        "temperatura": 0.7,
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (config / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "prueba",
                "perfil_por_defecto": "rapido",
                "campaña_activa": CAMP,
                "rutas": {"storage": str(tmp_path)},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return config


class _SinRed(httpx.Client):
    """Transporte que hace visible un intento de hablar con el LLM.

    `ClienteLLM` lo guarda y solo lo usa en `completar`, que el arranque no invoca. Si
    alguien cambiara el arranque para llamar al modelo, el fallo seria un
    `AssertionError` en la pila y no un timeout de conexion a `127.0.0.1:1`, que es lo
    que se tardaria en notar de otro modo.
    """

    def request(self, *args, **kwargs):  # pragma: no cover - debe ser inalcanzable
        raise AssertionError("la reparacion de arranque no puede hacer red")


def _arranca_bucle(tmp_path):
    """Arranca el bucle real sobre el storage del test.

    Cada test de este fichero empieza con `_crear_ficha(s)`, y aqui tambien hay que
    hacerlo: la primera `hp_xp.aplicar_daño` del helper falla por ficha inexistente, y
    un `assert` de eventos despues de una campana sin fichas contaria cero eventos en
    vez de contar lo que reparo el arranque.
    """
    return SesionInteractiva(
        config_dir=_config_de_prueba(tmp_path),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        campaña=CAMP,
    )


def test_el_arranque_del_bucle_repara_el_pendiente_huerfano(storage, tmp_path, capsys):
    """`SesionInteractiva.__init__` cierra el pendiente de la campana activa (I-4).

    R1-06 W4 (W4-A1=A): la campana clase B sin `M` no entra en gameplay, pero el escalon 1
    (R0-03) corre **antes** del gate: el pendiente se repara igual. Se comprueba el log
    tras construir el objeto, sin invocar una tool.
    """
    s = storage
    _crear_ficha(s)
    _pendiente_huerfano(s)
    assert _tipos(s) == ["daño_aplicado"], "el primer dano ya esta comitado"

    with pytest.raises(ErrorResolucionCampaña) as exc:
        _arranca_bucle(tmp_path)
    assert "no puede arrancar" in str(exc.value)

    assert not ruta_pendiente(tmp_path).exists()
    assert _tipos(s) == ["daño_aplicado", "daño_aplicado"]
    # Dos hechos distintos, no el mismo duplicado: `reparar` recupera el `id` del
    # pendiente, y `contiene_id` impide que el primero se escriba dos veces.
    assert len({e.id for e in s["eventos"].listar(CAMP)}) == 2
    err = capsys.readouterr().err
    assert "[reparación]" in err and CAMP in err and "recuperada" in err


def test_el_arranque_sin_pendiente_no_imprime_nada(storage, tmp_path, capsys):
    """Sin pendiente el arranque es silencioso.

    Un aviso en cada arranque normal entrenalna a ignorar el aviso que si importa,
    asi que el silencio de `estado == "ausente"` es parte del contrato.
    """
    _crear_ficha(storage)

    with pytest.raises(ErrorResolucionCampaña):
        _arranca_bucle(tmp_path)

    assert "[reparación]" not in capsys.readouterr().err
    assert not ruta_pendiente(tmp_path).exists()


def test_el_arranque_no_repara_la_campana_equivocada(storage, tmp_path):
    """Se repara la campana activa del proyecto, no la primera que este en disco.

    Con dos campanas y un pendiente en cada una, el test fija cual se cierra: si el
    arranque barriera todo el storage, una campana ajena mutaria sin que nadie la
    tocara y el log de esa campana tendria hechos que su dueno no pidio.
    """
    s = storage
    _crear_ficha(s)
    _pendiente_huerfano(s)

    otra = "campana_ajena"
    _crear_ficha_en(s, otra)
    _pendiente_huerfano(s, campaña_id=otra)
    assert ruta_pendiente(tmp_path, otra).exists()

    with pytest.raises(ErrorResolucionCampaña):
        _arranca_bucle(tmp_path)

    assert not ruta_pendiente(tmp_path).exists()
    assert ruta_pendiente(tmp_path, otra).exists(), "no hay que tocar otras campanas"


# --- combate: estado + puntero + evento en una sola transición ----------------


#: Enemigo válido según `EnemigoCombate`: `ca` es obligatorio. Se define una vez
#: porque cinco tests lo necesitan y un enemigo incompleto hace que
#: `combate.iniciar` falle por esquema y no por lo que se está midiendo.
_ENEMIGO = {"id": "goblin_1", "nombre": "Goblin", "hp_max": 7, "hp_actual": 7, "ca": 12}


def _iniciar(s, **cambios):
    args = {
        "campaña_id": CAMP,
        "personaje_id": PJ,
        "descripcion_escena": "Emboscada en el bosque",
        "enemigos": [_ENEMIGO],
    }
    args.update(cambios)
    return s["reg"].dispatch("combate.iniciar", ctx=None, **args)


def test_iniciar_y_terminar_combate_dejan_un_puntero_y_eventos_coherentes(storage):
    """`iniciar` marca el puntero, `terminar` lo retira; cada uno con su evento."""
    s = storage
    _crear_ficha(s)

    iniciado = _iniciar(s)
    assert iniciado.ok, iniciado.errores
    combate_id = iniciado.datos["combate"]["id"]
    assert s["combate"].cargar_activo(CAMP) is not None
    assert not ruta_pendiente(s["tmp"]).exists()

    terminado = s["reg"].dispatch(
        "combate.terminar", ctx=None, campaña_id=CAMP, combate_id=combate_id
    )
    assert terminado.ok, terminado.errores
    assert s["combate"].cargar_activo(CAMP) is None
    assert not ruta_pendiente(s["tmp"]).exists()

    assert _tipos(s) == ["combate_iniciado", "combate_terminado"]
    assert s["transiciones"].reparar(CAMP).estado == "ausente"


def test_el_puntero_apunta_al_combate_comitado(storage):
    """`activo.json` y el fichero de combate se escriben en la misma transición."""
    s = storage
    _crear_ficha(s)
    iniciado = _iniciar(s)
    assert iniciado.ok, iniciado.errores
    combate_id = iniciado.datos["combate"]["id"]

    assert (
        json.loads(s["combate"].ruta_activo(CAMP).read_text(encoding="utf-8"))["combate_id"]
        == combate_id
    )
    assert s["combate"].cargar(CAMP, combate_id).estado == "activo"
    assert not ruta_pendiente(s["tmp"]).exists()


def test_segundo_iniciar_no_deja_pendiente(storage):
    """El rechazo por combate activo es un error de negocio: cero escrituras."""
    s = storage
    _crear_ficha(s)
    assert _iniciar(s).ok

    res = _iniciar(s)

    assert not res.ok
    assert "combate activo" in " ".join(res.errores)
    assert not ruta_pendiente(s["tmp"]).exists()
    assert _tipos(s) == ["combate_iniciado"]


def test_atacar_enemigo_deja_estado_y_evento_sin_pendiente(storage):
    """Una mutación de combate en medio de la escena también cierra su pendiente.

    La mutación es `combate.daño_enemigo` (baja el HP de un enemigo), no
    `combate.atacar_enemigo`: esta última resuelve una tirada y solo escribe cuando
    impacta, así que su evento depende del resultado del dado. `daño_enemigo` es la
    escritura determinista que demuestra pendiente-cerrado + evento en el log.
    """
    s = storage
    _crear_ficha(s)
    iniciado = _iniciar(s)
    assert iniciado.ok, iniciado.errores
    combate_id = iniciado.datos["combate"]["id"]
    res = s["reg"].dispatch(
        "combate.daño_enemigo",
        ctx=None,
        campaña_id=CAMP,
        combate_id=combate_id,
        enemigo_id="goblin_1",
        cantidad=3,
        motivo="tajo",
    )

    assert res.ok, res.errores
    assert not ruta_pendiente(s["tmp"]).exists()
    assert s["combate"].cargar(CAMP, combate_id).enemigos[0].hp_actual == 4
    assert _tipos(s) == ["combate_iniciado", "daño_enemigo"]
    assert s["transiciones"].reparar(CAMP).estado == "ausente"


def test_un_fallo_del_append_deja_el_puntero_y_reaparece_al_reparar(storage, monkeypatch):
    """El orden `referencia → eventos → unlink` se comprueba desde fuera.

    `test_transicion_estado.py` lo fija a nivel de conmutador; aqui se comprueba con
    dos tools reales (`combate.iniciar` marca, `combate.terminar` limpia) y con
    `reparar` como unico mecanismo de recuperacion, que es lo que veria una sesion
    cortada. Invertir el orden (appendar antes de escribir el puntero) pasa
    desapercibido para los demas tests porque ambos pasos acaban ejecutandose: lo
    unico que lo delata es observar el estado **entre** los dos y despues de una
    reparacion.

    Se inyecta el fallo en el append, que es el paso posterior a la referencia: un
    `OSError` ahi deja el estado mutado y el puntero escrito en disco con el evento
    aun no registrado, que es exactamente la ventana que la reparacion cierra.
    """
    s = storage
    _crear_ficha(s)

    iniciado = _iniciar(s)
    assert iniciado.ok, iniciado.errores
    combate_id = iniciado.datos["combate"]["id"]

    # 1) `iniciar`: el puntero se aplica ANTES del append.
    def aborta_append(*a, **k):
        raise OSError("dispositivo lleno")

    monkeypatch.setattr(type(s["transiciones"]), "_append_evento", aborta_append)
    with pytest.raises(OSError):
        s["reg"].dispatch("combate.terminar", ctx=None, campaña_id=CAMP, combate_id=combate_id)

    # El combate queda terminado en disco y el puntero YA limpio, pero el evento no
    # existe: el estado mutado y la auditoria pendiente es la divergencia que I-1
    # autoriza de forma transitoria.
    assert s["combate"].cargar(CAMP, combate_id).estado == "terminado"
    assert s["combate"].cargar_activo(CAMP) is None
    assert _tipos(s) == ["combate_iniciado"]
    assert ruta_pendiente(s["tmp"]).exists()

    monkeypatch.undo()

    # 2) `reparar` recupera el evento exacto una sola vez y cierra el pendiente.
    resultado = s["transiciones"].reparar(CAMP)
    assert resultado.estado == "recuperada"
    assert _tipos(s) == ["combate_iniciado", "combate_terminado"]
    assert not ruta_pendiente(s["tmp"]).exists()
    assert s["transiciones"].reparar(CAMP).estado == "ausente"
    assert _tipos(s) == ["combate_iniciado", "combate_terminado"]


def test_un_fallo_del_append_no_marca_un_combate_nuevo_como_activo(storage, monkeypatch):
    """La otra direccion de la referencia: `limpiar` y `marcar` no son simétricas.

    Con `combate.iniciar`, si el append falla el pendiente queda con `marcar`, y
    reparar lo replaya: el combate nuevo pasa a ser el activo. Comprobarlo con la
    tool real es lo que impide que la reparacion se escriba como un `limpiar`
    incondicional (que dejaria una campana con un combate activo y su puntero
    borrado).
    """
    s = storage
    _crear_ficha(s)

    def aborta_append(*a, **k):
        raise OSError("dispositivo lleno")

    monkeypatch.setattr(type(s["transiciones"]), "_append_evento", aborta_append)
    with pytest.raises(OSError):
        _iniciar(s)

    # Sin evento y con el pendiente vivo; el combate esta escrito pero el puntero
    # todavia no apunta a él porque el append fallo antes del cierre.
    assert _tipos(s) == []
    assert ruta_pendiente(s["tmp"]).exists()
    monkeypatch.undo()

    resultado = s["transiciones"].reparar(CAMP)
    assert resultado.estado == "recuperada"
    activo = s["combate"].cargar_activo(CAMP)
    assert activo is not None
    assert _tipos(s) == ["combate_iniciado"]


# -- el agujero que la spec no cerró: mutar sin evento (review R0-03, F2) -----


def test_una_tool_mutante_sin_registro_de_eventos_no_escribe_estado_solo(tmp_path):
    """Ninguna forma de construir `ficha.actualizar` sin log puede escribir sola.

    La spec §12.6 exige que `ficha.guardar`/`ficha.actualizar` emitan evento, e I-2
    dice que no hay mutación de estado sin hecho registrado. R0-03 tenia el agujero
    abierto por dos sitios distintos, y el interesante es el segundo:

    1. el primitivo del camino directo escribia la ficha y saltaba el `append` cuando
       no habia registro;
    2. `crear_tools_ficha` no pedia el registro y `MutadorFicha.from_gestor` lo
       improvisaba a `None`, así que una tool construida "sin log" era un modo
       soportado por la firma.

    El segundo es el que la auditoria AST no podia ver: no hay llamada que marcar, es
    una firma con default. Por eso ahora `crear_tools_ficha` exige el registro —la
    unica familia mixta que quedaba, las demas (`hp_xp`, `condiciones`, `inventario`)
    ya lo pedian— y el primitivo rechaza escribir sin log. Se prueban las dos capas.

    Cero escrituras en ambos casos: ni la ficha se toca, ni hay log ni pendiente.
    """
    raiz = Path(tmp_path)
    gestor = GestorEstado(raiz)
    gestor.crear_campaña_si_no_existe("c")
    ruta_ficha = gestor.guardar_ficha("c", Ficha.model_validate(_ficha_dict(hp_actual=20)))
    texto_original = Path(ruta_ficha).read_text(encoding="utf-8")

    # Capa 1: la firma de la factory. Sin `RegistroEventosEstado` no hay tools.
    with pytest.raises(TypeError):
        crear_tools_ficha(gestor)

    # Capa 2: aunque se esquivara la firma y llegara al primitivo, no escribe.
    mutador = MutadorFicha(gestor, None, transiciones=None)
    with pytest.raises(SinRegistroDeEventos) as exc:
        mutador.ficha(
            "c",
            Ficha.model_validate(_ficha_dict(hp_actual=7)),
            [crear_evento("ficha_guardada", actor="dm", objetivo=PJ)],
        )
    assert "registro de eventos" in str(exc.value)
    assert Path(ruta_ficha).read_text(encoding="utf-8") == texto_original
    assert gestor.cargar_ficha("c", PJ).hp_actual == 20
    assert not (raiz / "c" / "transicion_pendiente.json").exists()
    assert list((raiz / "c").rglob("eventos.jsonl")) == []


# -- el primitivo escribe una vez (review 2ª ronda, B1) ------------------------


def test_el_camino_directo_de_ficha_escribe_el_fichero_una_sola_vez(tmp_path):
    """Una mutación sin conmutador = una escritura atómica del estado.

    El primitivo del camino directo llego a llamar a `GestorEstado.guardar_ficha`
    (que ya termina en `escribir_ficha_por_texto`) y despues a
    `escribir_ficha_por_texto` el mismo. Dos escrituras atómicas del mismo fichero
    por operacion no son una redundancia inocua: con `snapshots=True` el segundo
    `escribir_ficha_por_texto` toma su snapshot del fichero **recien sobrescrito**,
    así que el backup mas reciente pasaba a contener el estado POST-mutación. Es
    decir: el "backup" de `AGENTS.md` §16 restaurado deshacia la mutación que se
    acababa de aplicar, y el `fsync` por mutacion se duplicaba.

    Se cuenta por el escritor del dueño del fichero, no por el numero de ficheros en
    disco: el contador es exactamente el numero de veces que se toca
    `fichas/<id>.json`.
    """
    raiz = Path(tmp_path)
    gestor = GestorEstado(raiz)
    gestor.crear_campaña_si_no_existe("c")
    gestor.guardar_ficha("c", Ficha.model_validate(_ficha_dict(hp_actual=20)))

    llamadas: list[tuple] = []
    original = gestor.escribir_ficha_por_texto

    def espia(*args, **kwargs):
        llamadas.append(args)
        return original(*args, **kwargs)

    gestor.escribir_ficha_por_texto = espia

    mutador = MutadorFicha(
        gestor,
        RegistroEventosEstado(raiz),
        transiciones=None,
    )
    persistida = mutador.ficha(
        "c",
        Ficha.model_validate(_ficha_dict(hp_actual=7)),
        [crear_evento("ficha_guardada", actor="dm", objetivo=PJ)],
    )

    assert persistida.hp_actual == 7
    assert len(llamadas) == 1, f"escrituras del mismo fichero: {llamadas}"


def test_el_camino_directo_de_ficha_no_deja_snapshot_post_mutacion(tmp_path):
    """Con `snapshots=True` el respaldo sigue siendo el estado anterior.

    El contrato de `AGENTS.md` §16 es que antes de sobrescribir se guarda lo que
    habia. Doble escritura lo rompia sin tocar el esquema: el snapshot mas reciente
    era el valor nuevo. Este test no cuenta escrituras, lee el backup: es la forma
    de fijar la consecuencia y no el numero.
    """
    raiz = Path(tmp_path)
    gestor = GestorEstado(raiz, snapshots=True)
    gestor.crear_campaña_si_no_existe("c")
    gestor.guardar_ficha("c", Ficha.model_validate(_ficha_dict(hp_actual=20)))

    mutador = MutadorFicha(gestor, RegistroEventosEstado(raiz), transiciones=None)
    mutador.ficha(
        "c",
        Ficha.model_validate(_ficha_dict(hp_actual=7)),
        [crear_evento("ficha_guardada", actor="dm", objetivo=PJ)],
    )

    assert gestor.cargar_ficha("c", PJ).hp_actual == 7
    respaldos = sorted((raiz / "campañas" / "c" / "snapshots").glob("ficha_*.json"))
    assert respaldos, "el camino directo conserva su snapshot pre-sobrescritura"
    respaldo_mas_reciente = json.loads(respaldos[-1].read_text(encoding="utf-8"))
    assert respaldo_mas_reciente["hp_actual"] == 20, (
        "el respaldo mas reciente debe ser el estado ANTERIOR a la mutación; un "
        f"segundo `escribir_ficha_por_texto` lo deja en {respaldo_mas_reciente['hp_actual']}"
    )
