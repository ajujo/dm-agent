"""Tests de las tools condiciones.* (F3-04).

Usan almacenamiento temporal real (tmp_path) con `GestorEstado` y
`RegistroEventosEstado`; no tocan `storage/` real.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.condiciones import crear_tools_condiciones
from dm_agent.herramientas.registro import RegistroHerramientas

CAMP = "campana_demo"
PJ = "pj_tyr"

APLICAR = "condiciones.aplicar_condicion"
RETIRAR = "condiciones.retirar_condicion"
LISTAR = "condiciones.listar_condiciones"


def _ficha_dict(condiciones=None):
    return {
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
        "xp": 0,
        "condiciones": condiciones or [],
    }


def _crear_ficha(gestor: GestorEstado, condiciones=None) -> Path:
    ruta = gestor.guardar_ficha(CAMP, Ficha.model_validate(_ficha_dict(condiciones)))
    return ruta


@pytest.fixture
def entorno(tmp_path):
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    reg = RegistroHerramientas()
    for tool in crear_tools_condiciones(gestor, eventos):
        reg.registrar(tool)
    return reg, eventos, gestor


# --- factoría y nombres -------------------------------------------------------


def test_factoria_tres_tools_en_orden_canonico(entorno):
    reg, _, _ = entorno
    assert len(reg) == 3
    herramientas = [reg.obtener(n) for n in (APLICAR, RETIRAR, LISTAR)]
    assert [h.nombre for h in herramientas] == [APLICAR, RETIRAR, LISTAR]


def test_nombres_api_sin_aliases(entorno):
    reg, _, _ = entorno
    assert reg.nombre_api_a_interno("condiciones_aplicar_condicion") == APLICAR
    assert reg.nombre_api_a_interno("condiciones_retirar_condicion") == RETIRAR
    assert reg.nombre_api_a_interno("condiciones_listar_condiciones") == LISTAR
    # Sin aliases: ninguna otra tool del registro toca condiciones.
    nombres = {reg.obtener(n).nombre for n in (APLICAR, RETIRAR, LISTAR)}
    assert len(nombres) == 3


def test_esquemas_cerrados(entorno):
    reg, _, _ = entorno
    for nombre in (APLICAR, RETIRAR, LISTAR):
        schema = reg.obtener(nombre).schema
        assert schema["additionalProperties"] is False
        assert "campaña_id" in schema["required"]
        assert "personaje_id" in schema["required"]
    aplicar = reg.obtener(APLICAR)
    retirar = reg.obtener(RETIRAR)
    listar = reg.obtener(LISTAR)
    assert "condicion" in aplicar.schema["required"]
    assert "condicion" in retirar.schema["required"]
    assert "condicion" not in listar.schema["required"]
    # `motivo` es opcional en aplicar/retirar.
    assert "motivo" in aplicar.schema["properties"]
    assert "motivo" in retirar.schema["properties"]
    assert "motivo" not in listar.schema.get("properties", {})


# --- listar -------------------------------------------------------------------


def test_listar_exacto_valores_y_orden_sin_persistencia_ni_evento(entorno):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor, condiciones=[" Fatigado ", "paralizado"])
    bytes_antes = ruta.read_bytes()

    res = reg.dispatch(LISTAR, ctx=None, campaña_id=CAMP, personaje_id=PJ)

    assert res.ok
    assert res.datos == {"personaje_id": PJ, "condiciones": [" Fatigado ", "paralizado"]}
    # Estrictamente de lectura: sin guardar ni eventos.
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


def test_listar_vacio(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)
    res = reg.dispatch(LISTAR, ctx=None, campaña_id=CAMP, personaje_id=PJ)
    assert res.ok
    assert res.datos == {"personaje_id": PJ, "condiciones": []}


# --- aplicar (mutación efectiva) ----------------------------------------------


def test_aplicar_efectiva_normaliza_añade_y_persiste(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, condiciones=["paralizado"])

    # Spy: cuenta las llamadas reales a guardar_ficha sin alterar el efecto.
    guardados: list[tuple] = []
    guardar_original = gestor.guardar_ficha

    def guardar_espia(*args, **kwargs):
        guardados.append((args, kwargs))
        return guardar_original(*args, **kwargs)

    gestor.guardar_ficha = guardar_espia

    res = reg.dispatch(
        APLICAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="  Fatigado  "
    )

    assert res.ok
    assert res.datos["personaje_id"] == PJ
    assert res.datos["condicion"] == "fatigado"
    assert res.datos["cambio"] is True
    assert res.datos["condiciones"] == ["paralizado", "fatigado"]
    # Salida exacta: sin claves inesperadas.
    assert res.datos == {
        "personaje_id": PJ,
        "condiciones": ["paralizado", "fatigado"],
        "condicion": "fatigado",
        "cambio": True,
    }
    # Persistencia validada.
    assert gestor.cargar_ficha(CAMP, PJ).condiciones == ["paralizado", "fatigado"]
    # Exactamente una llamada a guardar_ficha (efecto real conservado).
    assert len(guardados) == 1
    # Exactamente un evento.
    eventos_registrados = eventos.listar(CAMP)
    assert len(eventos_registrados) == 1


def test_aplicar_evento_payload_canonico(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, condiciones=["paralizado"])

    res = reg.dispatch(
        APLICAR,
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        condicion="Fatigado",
        motivo="caído al fango",
    )
    assert res.ok

    (evento,) = eventos.listar(CAMP)
    assert evento.tipo == "condicion_aplicada"
    assert evento.actor == "dm"
    assert evento.objetivo == PJ
    assert evento.tool == APLICAR
    assert evento.motivo == "caído al fango"
    assert evento.datos == {
        "personaje_id": PJ,
        "condicion": "fatigado",
        "condiciones_antes": ["paralizado"],
        "condiciones_despues": ["paralizado", "fatigado"],
        "motivo": "caído al fango",
    }


def test_aplicar_evento_motivo_none(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor)

    res = reg.dispatch(APLICAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="asustado")
    assert res.ok

    (evento,) = eventos.listar(CAMP)
    assert evento.motivo is None
    assert evento.datos["motivo"] is None


def test_aplicar_condicion_casera_entendida(entorno):
    reg, _, gestor = entorno
    _crear_ficha(gestor)

    res = reg.dispatch(
        APLICAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="Maldición_Casera"
    )

    assert res.ok
    assert res.datos["condicion"] == "maldición_casera"
    assert res.datos["cambio"] is True
    assert gestor.cargar_ficha(CAMP, PJ).condiciones == ["maldición_casera"]


def test_aplicar_presente_equivalente_no_op(entorno):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor, condiciones=["FATIGADO"])
    bytes_antes = ruta.read_bytes()

    res = reg.dispatch(APLICAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="fatigado")

    assert res.ok
    assert res.datos["condicion"] == "fatigado"
    assert res.datos["cambio"] is False
    # La lista heredada no se reescribe.
    assert res.datos["condiciones"] == ["FATIGADO"]
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


# --- retirar (mutación efectiva) -------------------------------------------------


def test_retirar_efectiva_elimina_y_persiste(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, condiciones=["paralizado", "fatigado"])

    guardados: list[tuple] = []
    guardar_original = gestor.guardar_ficha

    def guardar_espia(*args, **kwargs):
        guardados.append((args, kwargs))
        return guardar_original(*args, **kwargs)

    gestor.guardar_ficha = guardar_espia

    res = reg.dispatch(RETIRAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="  Fatigado ")

    assert res.ok
    assert res.datos == {
        "personaje_id": PJ,
        "condiciones": ["paralizado"],
        "condicion": "fatigado",
        "cambio": True,
    }
    assert gestor.cargar_ficha(CAMP, PJ).condiciones == ["paralizado"]
    assert len(guardados) == 1
    eventos_registrados = eventos.listar(CAMP)
    assert len(eventos_registrados) == 1


def test_retirar_evento_payload_canonico(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, condiciones=["paralizado", "fatigado"])

    res = reg.dispatch(
        RETIRAR,
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        condicion="Fatigado",
        motivo="descansó una ronda",
    )
    assert res.ok

    (evento,) = eventos.listar(CAMP)
    assert evento.tipo == "condicion_retirada"
    assert evento.actor == "dm"
    assert evento.objetivo == PJ
    assert evento.tool == RETIRAR
    assert evento.motivo == "descansó una ronda"
    assert evento.datos == {
        "personaje_id": PJ,
        "condicion": "fatigado",
        "condiciones_antes": ["paralizado", "fatigado"],
        "condiciones_despues": ["paralizado"],
        "motivo": "descansó una ronda",
    }


def test_retirar_evento_motivo_none(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, condiciones=["fatigado"])

    res = reg.dispatch(RETIRAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="fatigado")
    assert res.ok

    (evento,) = eventos.listar(CAMP)
    assert evento.motivo is None
    assert evento.datos["motivo"] is None


def test_retirar_ausente_equivalente_no_op(entorno):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor, condiciones=["paralizado"])
    bytes_antes = ruta.read_bytes()

    res = reg.dispatch(RETIRAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="fatigado")

    assert res.ok
    assert res.datos == {
        "personaje_id": PJ,
        "condiciones": ["paralizado"],
        "condicion": "fatigado",
        "cambio": False,
    }
    # Sin guardar ni eventos; la lista heredada queda intacta.
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


def test_retirar_elimina_todos_los_equivalentes_heredados_y_conserva_orden(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(
        gestor,
        condiciones=["paralizado", " Fatigado ", "ASUSTADO", "FATIGADO", "atontado"],
    )

    res = reg.dispatch(RETIRAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="fatigado")

    assert res.ok
    # Sin 'Fatigado'/'FATIGADO'; el resto conserva su orden exacto.
    assert res.datos["condiciones"] == ["paralizado", "ASUSTADO", "atontado"]
    assert gestor.cargar_ficha(CAMP, PJ).condiciones == ["paralizado", "ASUSTADO", "atontado"]
    (evento,) = eventos.listar(CAMP)
    assert evento.datos["condiciones_antes"] == [
        "paralizado",
        " Fatigado ",
        "ASUSTADO",
        "FATIGADO",
        "atontado",
    ]
    assert evento.datos["condiciones_despues"] == ["paralizado", "ASUSTADO", "atontado"]


def test_retirar_vacia_lista(entorno):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor, condiciones=["fatigado"])

    res = reg.dispatch(RETIRAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="fatigado")

    assert res.ok
    assert res.datos["condiciones"] == []
    assert gestor.cargar_ficha(CAMP, PJ).condiciones == []
    assert len(eventos.listar(CAMP)) == 1


# --- validación de entrada (errores controlados) --------------------------------

# Formas inseguras: ruta absoluta, `.`/`..`, separadores de ruta.
IDS_INSEGURAS = ["/absoluta", "/", "..", ".", "campana/otra", "campana\\otra", "../escape"]


@pytest.mark.parametrize("campo", ["campaña_id", "personaje_id"])
@pytest.mark.parametrize("valor", IDS_INSEGURAS)
def test_ids_con_ruta_rechazados_en_listar(entorno, campo, valor):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor)
    bytes_antes = ruta.read_bytes()

    args = {"campaña_id": CAMP, "personaje_id": PJ}
    args[campo] = valor
    res = reg.dispatch(LISTAR, ctx=None, **args)

    assert res.ok is False
    assert res.errores
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


@pytest.mark.parametrize("tool", [APLICAR, RETIRAR])
@pytest.mark.parametrize("campo", ["campaña_id", "personaje_id"])
@pytest.mark.parametrize("valor", IDS_INSEGURAS)
def test_ids_con_ruta_rechazados_en_aplicar_y_retirar(entorno, tool, campo, valor):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor)
    bytes_antes = ruta.read_bytes()

    args = {"campaña_id": CAMP, "personaje_id": PJ}
    args[campo] = valor
    res = reg.dispatch(tool, ctx=None, **args, condicion="fatigado")

    assert res.ok is False
    assert res.errores
    # Sin persistencia ni eventos: error controlado antes de cargar/guardar.
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


# --- IDs que provocan errores de sistema (NUL embebido, componente largo) -----

# NUL embebido: los syscalls lo rechazan con ValueError.
# Componente sobredimensionado (>255 bytes): OSError ENAMETOOLONG determinista.
IDS_CON_NUL = ["campana\x00demo", "pj\x00tyr"]
ID_SOBREDIMENSIONADO = "a" * 300


@pytest.mark.parametrize("tool", [APLICAR, RETIRAR, LISTAR])
@pytest.mark.parametrize("campo", ["campaña_id", "personaje_id"])
@pytest.mark.parametrize("valor", IDS_CON_NUL + [ID_SOBREDIMENSIONADO])
def test_ids_con_nul_o_sobredimensionados_error_controlado(entorno, tool, campo, valor):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor)
    bytes_antes = ruta.read_bytes()

    args = {"campaña_id": CAMP, "personaje_id": PJ}
    args[campo] = valor
    if tool in (APLICAR, RETIRAR):
        res = reg.dispatch(tool, ctx=None, **args, condicion="fatigado")
    else:
        res = reg.dispatch(LISTAR, ctx=None, **args)

    # Error controlado: sin traceback, sin persistencia ni eventos.
    assert res.ok is False
    assert res.errores
    assert all(isinstance(e, str) for e in res.errores)
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


def test_aplicar_personaje_id_traversal_no_lea_ni_escribe_otra_ficha(tmp_path):
    """Explotación real: leer (y reescribir) la ficha de otra campaña."""
    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    reg = RegistroHerramientas()
    for tool in crear_tools_condiciones(gestor, eventos):
        reg.registrar(tool)

    # Campaña legítima (vacía) + campaña "víctima" con una ficha.
    gestor.crear_campaña_si_no_existe(CAMP)
    gestor.guardar_ficha("otra", Ficha.model_validate({**_ficha_dict(), "id": "victima"}))
    ruta_victima = gestor._ruta_ficha("otra", "victima")
    bytes_victima = ruta_victima.read_bytes()

    res = reg.dispatch(
        APLICAR,
        ctx=None,
        campaña_id=CAMP,
        personaje_id="../../otra/fichas/victima",
        condicion="fatigado",
    )

    assert res.ok is False
    assert res.errores
    # Ni la ficha de la otra campaña ni su log de eventos se tocan.
    assert ruta_victima.read_bytes() == bytes_victima
    assert gestor.listar_fichas(CAMP) == []
    assert eventos.listar(CAMP) == []
    assert eventos.listar("otra") == []


def test_id_valido_con_punto_interno_aceptado_sin_cambiar(entorno):
    reg, _, gestor = entorno
    gestor.crear_campaña_si_no_existe("campana.v1")
    gestor.guardar_ficha("campana.v1", Ficha.model_validate({**_ficha_dict(), "id": "pj.tyr"}))

    res = reg.dispatch(LISTAR, ctx=None, campaña_id="campana.v1", personaje_id="pj.tyr")

    assert res.ok
    assert res.datos == {"personaje_id": "pj.tyr", "condiciones": []}


# --- regresión G4: IDs válidos se usan en forma original, sin strip -------------

CAMP_BLANCO = " campaña_demo "
PJ_BLANCO = " pj_tyr "


def test_ids_validos_con_blanqueos_se_usan_sin_strip(entorno):
    """IDs válidos con espacios a los lados deben resolverse tal cual.

    Regresión (G4): si la implementación hiciera `strip()` sobre los IDs,
    la ficha creada bajo el ID original no se encontraría y la búsqueda
    fallaría. Aquí se crea y busca todo con los IDs exactos (sin strip).
    """
    reg, eventos, gestor = entorno

    # Creación/almacenamiento bajo los IDs exactos, con espacios.
    ruta = gestor.guardar_ficha(
        CAMP_BLANCO, Ficha.model_validate({**_ficha_dict(), "id": PJ_BLANCO})
    )
    assert ruta == gestor._ruta_ficha(CAMP_BLANCO, PJ_BLANCO)
    # Persistencia bajo el ID original sin strip.
    assert gestor.listar_fichas(CAMP_BLANCO) == [PJ_BLANCO]

    # Búsqueda con los IDs exactos: resuelve y devuelve la forma original.
    res = reg.dispatch(LISTAR, ctx=None, campaña_id=CAMP_BLANCO, personaje_id=PJ_BLANCO)

    assert res.ok
    assert res.datos == {"personaje_id": PJ_BLANCO, "condiciones": []}
    # Operación de lectura: sin eventos.
    assert eventos.listar(CAMP_BLANCO) == []

    # Prueba de que NO se stripó: con los IDs recortados la búsqueda falla
    # (no existe campaña/ficha bajo esos nombres), lo que demuestra que la
    # operación anterior usó los valores originales sin normalizar.
    res_strip = reg.dispatch(
        LISTAR, ctx=None, campaña_id=CAMP_BLANCO.strip(), personaje_id=PJ_BLANCO.strip()
    )
    assert res_strip.ok is False
    assert res_strip.errores


@pytest.mark.parametrize("tool", [APLICAR, RETIRAR])
@pytest.mark.parametrize("valor", [7, [], {"m": "x"}, True])
def test_motivo_no_str_rechazado_sin_persistencia_ni_evento(entorno, tool, valor):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor)
    bytes_antes = ruta.read_bytes()

    res = reg.dispatch(
        tool,
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        condicion="fatigado",
        motivo=valor,
    )

    assert res.ok is False
    assert res.errores
    # Ficha y eventos.jsonl intactos: sin guardar ni registrar.
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("campaña_id", None),
        ("campaña_id", 123),
        ("campaña_id", "   "),
        ("personaje_id", None),
        ("personaje_id", True),
        ("personaje_id", ""),
    ],
)
def test_ids_invalidos_error_controlado(entorno, campo, valor):
    reg, eventos, gestor = entorno
    _crear_ficha(gestor)

    args = {"campaña_id": CAMP, "personaje_id": PJ}
    args[campo] = valor
    res = reg.dispatch(LISTAR, ctx=None, **args)

    assert res.ok is False
    assert res.errores
    assert eventos.listar(CAMP) == []


@pytest.mark.parametrize("tool", [APLICAR, RETIRAR])
@pytest.mark.parametrize("valor", [None, True, 7, "   "])
def test_condicion_invalida_rechazada(entorno, tool, valor):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor)
    bytes_antes = ruta.read_bytes()

    res = reg.dispatch(tool, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion=valor)

    assert res.ok is False
    assert res.errores
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


@pytest.mark.parametrize("tool", [LISTAR, APLICAR, RETIRAR])
def test_campana_inexistente_error_controlado(entorno, tool):
    reg, eventos, _ = entorno
    res = reg.dispatch(tool, ctx=None, campaña_id="campana_nada", personaje_id=PJ)
    assert res.ok is False
    assert res.errores
    assert eventos.listar(CAMP) == []


@pytest.mark.parametrize("tool", [LISTAR, APLICAR, RETIRAR])
def test_ficha_ausente_error_controlado(entorno, tool):
    reg, eventos, gestor = entorno
    gestor.crear_campaña_si_no_existe(CAMP)

    args = {"campaña_id": CAMP, "personaje_id": "pj_nadie"}
    if tool in (APLICAR, RETIRAR):
        args["condicion"] = "fatigado"
    res = reg.dispatch(tool, ctx=None, **args)

    assert res.ok is False
    assert res.errores
    assert eventos.listar(CAMP) == []


def test_ficha_invalida_error_controlado_sin_traceback(entorno):
    reg, eventos, gestor = entorno
    ruta = _crear_ficha(gestor)
    # Ficha con esquema inválido: el validador debe rechazarla.
    ruta.write_text('{"id": "pj_tyr", "nivel": "no-numero"}', encoding="utf-8")
    bytes_antes = ruta.read_bytes()

    res = reg.dispatch(RETIRAR, ctx=None, campaña_id=CAMP, personaje_id=PJ, condicion="fatigado")

    assert res.ok is False
    assert res.errores
    # Sin traceback expuesto: los errores son mensajes controlados.
    assert all(isinstance(e, str) for e in res.errores)
    assert ruta.read_bytes() == bytes_antes
    assert eventos.listar(CAMP) == []


# --- registro en el bucle -------------------------------------------------------


def test_bucle_registra_tres_tools_condiciones(tmp_path):
    from dm_agent.nucleo.bucle import _crear_registro

    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    reg = _crear_registro(
        gestor,
        eventos,
        MagicMock(),  # memoria_narrativa
        MagicMock(),  # resumidor
        MagicMock(),  # cierre
        tmp_path / "sesiones",
        MagicMock(),  # entidades_narrativas
        MagicMock(),  # combate
    )

    for nombre in (APLICAR, RETIRAR, LISTAR):
        assert nombre in reg
    condiciones_registradas = [n for n in (APLICAR, RETIRAR, LISTAR) if n in reg]
    assert len(condiciones_registradas) == 3
