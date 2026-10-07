"""R3 W5 — tools read-only `personaje.*` y su registro de planificadores.

Las cuatro tools (`personaje.catalogo`, `personaje.proponer`, `personaje.validar`,
`personaje.obtener_activo`) son PUBLIC read-only: 0 escrituras, 0 eventos, 0 planes
mutantes. Reutilizan el catálogo H2 y el servicio puro de creación de W4; no reabren el
override de subconjunto de equipamiento que W4 cerró. `personaje.seleccionar` (efecto) y
`personaje.crear` (persistencia) son W6/W7.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanInvocacion
from dm_agent.herramientas.base import CAPACIDAD_PUBLIC, capacidad_de
from dm_agent.herramientas.personaje import crear_herramientas_personaje_lectura
from dm_agent.herramientas.planificadores_lectura import (
    TOOLS_LECTURA,
    crear_registro_planificadores_lectura,
)
from dm_agent.herramientas.registro import RegistroHerramientas

CAMP = "campana_demo"
OTRA = "campana_otra"
TS = "2026-01-01T00:00:00+00:00"

NOMBRES = (
    "personaje.catalogo",
    "personaje.proponer",
    "personaje.validar",
    "personaje.obtener_activo",
)


# -- helpers ------------------------------------------------------------------- #


def _ficha(pid: str = "pj_a", **overrides: Any) -> Ficha:
    base: dict[str, Any] = {
        "id": pid,
        "nombre": "Tyr",
        "clase": "Guerrero",
        "nivel": 1,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": {
            "fuerza": 15,
            "destreza": 14,
            "constitucion": 13,
            "inteligencia": 8,
            "sabiduria": 10,
            "carisma": 12,
        },
        "hp_max": 11,
        "hp_actual": 11,
        "ca": 16,
        "bonificador_competencia": 2,
    }
    base.update(overrides)
    return Ficha(**base)


def _elecciones(**overrides: Any) -> dict[str, Any]:
    base = {
        "campaña_id": CAMP,
        "nombre": "Thalindra",
        "clase_id": "fighter",
        "especie_id": "human",
        "trasfondo_id": "soldier",
    }
    base.update(overrides)
    return base


def _gestor(tmp_path: Path) -> GestorEstado:
    return GestorEstado(tmp_path)


def _registro(gestor: GestorEstado) -> RegistroHerramientas:
    reg = RegistroHerramientas()
    for tool in crear_herramientas_personaje_lectura(gestor):
        reg.registrar(tool)
    return reg


def _seed(
    gestor: GestorEstado,
    *,
    campaña: str = CAMP,
    fichas: tuple[str, ...] = ("pj_a",),
    activo: str | None = None,
) -> None:
    gestor.crear_campaña_si_no_existe(campaña)
    for pid in fichas:
        gestor.escribir_ficha_por_texto(campaña, pid, _ficha(pid).model_dump_json(indent=2))
    estado = EstadoPartida(id="m", campaña_id=campaña, personaje_activo_id=activo)
    gestor.escribir_estado_partida_por_texto(campaña, estado.model_dump_json(indent=2))


def _hash_tree(raiz: Path) -> str:
    h = hashlib.sha256()
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_file():
            h.update(str(ruta.relative_to(raiz)).encode("utf-8"))
            h.update(ruta.read_bytes())
    return h.hexdigest()


# -- registro / clasificación -------------------------------------------------- #


def test_tools_lectura_declara_las_cuatro():
    for nombre in NOMBRES:
        assert nombre in TOOLS_LECTURA
    assert len(TOOLS_LECTURA) == len(set(TOOLS_LECTURA))


def test_factory_crea_las_cuatro_read_only(tmp_path):
    tools = crear_herramientas_personaje_lectura(_gestor(tmp_path))
    assert {t.nombre for t in tools} == set(NOMBRES)
    assert all(capacidad_de(t) == CAPACIDAD_PUBLIC for t in tools)
    assert all(t.modifica == [] for t in tools)


def test_planner_registry_registra_las_cuatro(tmp_path):
    reg = _registro(_gestor(tmp_path))
    planes = crear_registro_planificadores_lectura(reg)
    assert {nombre for nombre, _ in planes.items()} == set(NOMBRES)


def test_los_cuatro_planes_son_no_mutantes(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, activo="pj_a")
    reg = _registro(gestor)
    planes = crear_registro_planificadores_lectura(reg)
    ctx = ContextoPlanificacion(CAMP, "tx", CAMP, timestamp=TS)
    args = {
        "personaje.catalogo": {},
        "personaje.proponer": {"elecciones": _elecciones()},
        "personaje.validar": {"elecciones": _elecciones()},
        "personaje.obtener_activo": {"campaña_id": CAMP},
    }
    for nombre, planificador in planes.items():
        plan = planificador(
            ctx,
            Invocacion(
                ordinal=0,
                invocation_id=f"inv-{nombre}",
                tool_name=nombre,
                args_canonicos=args[nombre],
            ),
        )
        assert isinstance(plan, PlanInvocacion)
        assert plan.mutante is False
        assert plan.eventos == () and plan.dominios == () and plan.entradas_n == ()


# -- personaje.catalogo -------------------------------------------------------- #


def test_catalogo_devuelve_h2_4_4_4(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.catalogo", ctx=None)
    assert res.ok
    catalogo = res.datos["catalogo"]
    assert len(catalogo["clases"]) == 4
    assert len(catalogo["especies"]) == 4
    assert len(catalogo["trasfondos"]) == 4
    assert {c["id"] for c in catalogo["clases"]} == {"fighter", "rogue", "wizard", "cleric"}


def test_catalogo_nombres_source_backed(tmp_path):
    reg = _registro(_gestor(tmp_path))
    catalogo = reg.dispatch("personaje.catalogo", ctx=None).datos["catalogo"]
    assert {c["id"]: c["nombre"] for c in catalogo["clases"]} == {
        "fighter": "Guerrero",
        "rogue": "Pícaro",
        "cleric": "Clérigo",
        "wizard": "Mago",
    }


def test_catalogo_fuente_singleton_y_paladin_ausente(tmp_path):
    reg = _registro(_gestor(tmp_path))
    catalogo = reg.dispatch("personaje.catalogo", ctx=None).datos["catalogo"]
    assert catalogo["fuente"]["sistema"] == "srd_5.2.1"
    for entrada in catalogo["clases"] + catalogo["especies"] + catalogo["trasfondos"]:
        assert "fuente" not in entrada
    assert "paladin" not in {c["id"] for c in catalogo["clases"]}


# -- personaje.proponer -------------------------------------------------------- #


def test_proponer_quick_fighter_rellena_desde_catalogo(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones())
    assert res.ok
    borrador = res.datos["borrador"]
    assert borrador["valido"] is True
    assert borrador["elecciones"]["atributos"]["fuerza"] == 15
    catalogo = reg.dispatch("personaje.catalogo", ctx=None).datos["catalogo"]
    fighter = next(c for c in catalogo["clases"] if c["id"] == "fighter")
    assert borrador["elecciones"]["equipo_inicial"] == [
        {**item} for item in fighter["paquete_creacion"]["equipo_inicial"]
    ]


def test_proponer_incompleto_reporta_faltantes(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones(clase_id=None))
    assert res.ok is False
    assert any("clase_id" in e for e in res.errores)


def test_proponer_es_determinista(tmp_path):
    reg = _registro(_gestor(tmp_path))
    a = reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones())
    b = reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones())
    assert a.datos == b.datos


def test_proponer_no_reabre_subconjunto_de_equipo(tmp_path):
    reg = _registro(_gestor(tmp_path))
    equipo = [{"objeto_id": "espadon", "nombre": "Espadón", "cantidad": 1, "equipado": False}]
    res = reg.dispatch(
        "personaje.proponer", ctx=None, elecciones=_elecciones(equipo_inicial=equipo)
    )
    assert res.ok is False


def test_proponer_rechaza_equipo_vacio(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones(equipo_inicial=[]))
    assert res.ok is False


# -- personaje.validar --------------------------------------------------------- #


def test_validar_ok(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones())
    assert res.ok


def test_validar_clase_desconocida(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones(clase_id="paladin"))
    assert res.ok is False
    assert any("clase_id desconocida" in e for e in res.errores)


def test_validar_especie_desconocida(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones(especie_id="orco"))
    assert res.ok is False
    assert any("especie_id desconocida" in e for e in res.errores)


def test_validar_trasfondo_desconocido(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones(trasfondo_id="noble"))
    assert res.ok is False
    assert any("trasfondo_id desconocido" in e for e in res.errores)


def test_validar_nivel_no_soportado(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones(nivel=2))
    assert res.ok is False


def test_validar_nombre_no_derivable(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones(nombre="!!!"))
    assert res.ok is False
    assert any("personaje_id" in e or "derivar" in e for e in res.errores)


def test_validar_personaje_id_invalido(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch(
        "personaje.validar", ctx=None, elecciones=_elecciones(personaje_id="Mayúsculas")
    )
    assert res.ok is False


# -- personaje.obtener_activo -------------------------------------------------- #


def test_obtener_activo_seleccion_confirmada(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a", "pj_b"), activo="pj_b")
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok
    assert res.datos["activo"]["id"] == "pj_b"
    assert res.datos["fuente"] == "seleccion_confirmada"


def test_obtener_activo_unica_ficha_sin_seleccion_no_inventa(tmp_path):
    """F1: `M` sin selección confirmada ⇒ `None` aunque haya una sola ficha."""
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo=None)
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok
    assert res.datos["activo"] is None
    assert res.datos["fuente"] is None


def test_obtener_activo_no_deriva_del_combate_activo(tmp_path):
    """F1: W5 no deriva el activo del combate; la precedencia es W7."""
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a", "pj_b"), activo=None)
    combate = CombateNarrativo(id="combate_001", campaña_id=CAMP, personaje_id="pj_b")
    gestor_combate = GestorCombateNarrativo(tmp_path)
    gestor_combate.guardar(combate)
    gestor_combate.marcar_activo(combate)
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok
    assert res.datos["activo"] is None
    assert res.datos["fuente"] is None


def test_obtener_activo_multiples_sin_seleccion_no_inventa(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a", "pj_b"), activo=None)
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok
    assert res.datos["activo"] is None
    assert res.datos["fuente"] is None


def test_obtener_activo_campaña_sin_fichas(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=(), activo=None)
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok
    assert res.datos["activo"] is None


def test_obtener_activo_campaña_inexistente(tmp_path):
    reg = _registro(_gestor(tmp_path))
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id="no_existe")
    assert res.ok is False


def test_obtener_activo_inconsistente_falla(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo="pj_fantasma")
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok is False


def test_obtener_activo_no_lee_otra_campaña(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, campaña=CAMP, fichas=("pj_a",), activo="pj_b")
    _seed(gestor, campaña=OTRA, fichas=("pj_b",), activo="pj_b")
    reg = _registro(gestor)
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok is False, "no debe resolver una ficha de otra campaña"


def test_obtener_activo_determinista(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo="pj_a")
    reg = _registro(gestor)
    a = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    b = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert a.datos == b.datos


# -- pureza -------------------------------------------------------------------- #


def test_matriz_pureza_las_cuatro_no_escriben_ni_emiten(tmp_path, monkeypatch):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo="pj_a")
    reg = _registro(gestor)
    monkeypatch.chdir(tmp_path)  # cualquier escritura relativa cae en el árbol vigilado
    invocaciones = (
        ("personaje.catalogo", {}, None),
        ("personaje.proponer", {"elecciones": _elecciones()}, None),
        ("personaje.validar", {"elecciones": _elecciones()}, None),
        ("personaje.obtener_activo", {"campaña_id": CAMP}, None),
    )
    antes = _hash_tree(tmp_path)
    for nombre, args, _ in invocaciones:
        res = reg.dispatch(nombre, ctx=None, **args)
        assert res.eventos == [], nombre
    assert _hash_tree(tmp_path) == antes


def test_proponer_no_crea_fichero_ni_borrador(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo=None)
    reg = _registro(gestor)
    antes = _hash_tree(tmp_path)
    reg.dispatch("personaje.proponer", ctx=None, elecciones=_elecciones())
    assert _hash_tree(tmp_path) == antes


def test_obtener_activo_no_escribe_m(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo=None)
    reg = _registro(gestor)
    ruta_m = tmp_path / "campañas" / CAMP / "estado_partida.json"
    antes = ruta_m.read_bytes()
    reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert ruta_m.read_bytes() == antes


def test_validar_no_toca_ficha_persistida(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo=None)
    reg = _registro(gestor)
    ruta_ficha = tmp_path / "campañas" / CAMP / "fichas" / "pj_a.json"
    antes = ruta_ficha.read_bytes()
    reg.dispatch("personaje.validar", ctx=None, elecciones=_elecciones())
    assert ruta_ficha.read_bytes() == antes


def test_legacy_tyr_no_se_migra_al_leer_activo(tmp_path):
    gestor = _gestor(tmp_path)
    _seed(gestor, fichas=("pj_a",), activo="pj_a")
    reg = _registro(gestor)
    ruta_ficha = tmp_path / "campañas" / CAMP / "fichas" / "pj_a.json"
    antes = ruta_ficha.read_bytes()
    res = reg.dispatch("personaje.obtener_activo", ctx=None, campaña_id=CAMP)
    assert res.ok
    assert res.datos["activo"]["id"] == "pj_a"
    assert ruta_ficha.read_bytes() == antes
    assert "clase_id" not in res.datos["activo"] or res.datos["activo"]["clase_id"] is None


def test_no_existe_tool_effectful_de_personaje(tmp_path):
    reg = _registro(_gestor(tmp_path))
    for prohibido in ("personaje.crear", "personaje.seleccionar", "personaje.guardar"):
        assert prohibido not in reg
