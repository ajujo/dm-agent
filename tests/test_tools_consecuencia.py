"""Tests de la tool consecuencia_resolver_caida (F5.7b.1).

Cubre:
- Tool existe y está registrada
- Consecuencia para personaje estable a 0 HP
- Consecuencia para personaje caído no estabilizado
- Consecuencia para personaje moribundo
- tipo_preferido explícito
- tipo_preferido="auto" determinista
- No cura HP
- No mata definitivamente
- Registro en bitácora narrativa
- Advertencias según estado vital
- Selección contextual de tools
- F5.7b.1a: Respetar estado estable persistido (ficha.estabilizado, salvaciones)
"""

from __future__ import annotations

import pytest

from dm_agent.esquemas.ficha import Atributos, Ficha
from dm_agent.estado.gestor import GestorEstado
from dm_agent.herramientas.consecuencia import (
    PLANTILLAS,
    TIPOS_CONSECUENCIA,
    crear_tool_consecuencia,
)
from dm_agent.herramientas.registro import RegistroHerramientas
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa
from dm_agent.nucleo.seleccion_tools import seleccionar_tools_para_turno

CAMP = "campana_demo"
PJ = "pj_tyr"


@pytest.fixture
def gestor_memoria(tmp_path):
    return GestorMemoriaNarrativa(tmp_path)


@pytest.fixture
def gestor_estado(tmp_path):
    return GestorEstado(tmp_path)


@pytest.fixture
def tool(gestor_memoria, gestor_estado):
    return crear_tool_consecuencia(gestor_memoria, gestor_estado)


@pytest.fixture
def reg(gestor_memoria, gestor_estado):
    r = RegistroHerramientas()
    r.registrar(crear_tool_consecuencia(gestor_memoria, gestor_estado))
    return r, gestor_memoria, gestor_estado


# -- Tests de registro --------------------------------------------------------


def test_tool_existe_y_esta_registrada(reg):
    """F5.7b.1: La tool está registrada con nombre correcto."""
    r, _, _ = reg
    assert "consecuencia.resolver_caida" in r


def test_tool_disponible_siempre(gestor_memoria, gestor_estado):
    """F5.7b.1: La tool es siempre disponible."""
    t = crear_tool_consecuencia(gestor_memoria, gestor_estado)
    ok, motivo = t.disponible(None)
    assert ok is True
    assert motivo == ""


# -- Tests de ejecución básica ------------------------------------------------


def test_consecuencia_estable_a_0_hp(reg):
    """F5.7b.1: Consecuencia para personaje estable a 0 HP devuelve ok=True."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        motivo="Tyr quedó estable tras ser derrotado por ratas gigantes",
    )
    assert res.ok
    assert res.datos["personaje_id"] == PJ
    assert res.datos["estado_vital"] == "estable"
    assert res.datos["hp_actual"] == 0
    assert res.datos["tipo"] in TIPOS_CONSECUENCIA
    assert res.datos["severidad"] in ("leve", "moderada", "grave")
    assert "resumen" in res.datos
    assert "nueva_escena" in res.datos
    assert "ganchos" in res.datos
    assert "efectos" in res.datos
    assert "advertencias" in res.datos


def test_consecuencia_no_cura_hp(reg):
    """F5.7b.1: La consecuencia no cura al personaje."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        motivo="caída en combate",
    )
    assert res.ok
    assert res.datos["hp_actual"] == 0
    assert res.datos["efectos"]["cambia_hp"] is False
    assert res.datos["efectos"]["requiere_curacion_para_actuar"] is True


def test_consecuencia_no_mata_definitivamente(reg):
    """F5.7b.1: La consecuencia no mata definitivamente al personaje."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=0,
        salvaciones_fallos=3,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="moribundo",
        hp_actual=0,
        nombre="Tyr",
        motivo="Tyr recibió 3 fallos de salvación de muerte",
    )
    assert res.ok
    assert res.datos["efectos"]["muerte_definitiva"] is False


# -- Tests de tipo_preferido --------------------------------------------------


def test_tipo_preferido_perdida_tiempo(reg):
    """F5.7b.1: tipo_preferido='perdida_tiempo' devuelve ese tipo."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        tipo_preferido="perdida_tiempo",
        motivo="caída en combate",
    )
    assert res.ok
    assert res.datos["tipo"] == "perdida_tiempo"
    assert res.datos["efectos"]["perdida_tiempo"] is True


def test_tipo_preferido_captura(reg):
    """F5.7b.1: tipo_preferido='captura' devuelve captura sin matar ni curar."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        tipo_preferido="captura",
        motivo="caída en combate",
    )
    assert res.ok
    assert res.datos["tipo"] == "captura"
    assert res.datos["hp_actual"] == 0
    assert res.datos["efectos"]["muerte_definitiva"] is False


def test_tipo_preferido_auto_determinista(reg):
    """F5.7b.1: tipo_preferido='auto' es determinista (mismo motivo → mismo tipo)."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    motivo = "Tyr quedó estable tras ser derrotado por ratas gigantes"
    res1 = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        tipo_preferido="auto",
        motivo=motivo,
    )
    res2 = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        tipo_preferido="auto",
        motivo=motivo,
    )
    assert res1.ok and res2.ok
    assert res1.datos["tipo"] == res2.datos["tipo"]


def test_tipo_preferido_invalido(reg):
    """F5.7b.1: tipo_preferido inválido devuelve error."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        tipo_preferido="muerte_inmediata",
    )
    assert res.ok is False
    assert "tipo_preferido inválido" in res.errores[0]


# -- Tests de severidad -------------------------------------------------------


def test_severidad_invalida(reg):
    """F5.7b.1: severidad inválida devuelve error."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        severidad="extrema",
    )
    assert res.ok is False
    assert "severidad inválida" in res.errores[0]


def test_severidad_moribundo_grave(reg):
    """F5.7b.1: Personaje moribundo con severidad moderada → grave."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=0,
        salvaciones_fallos=3,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="moribundo",
        hp_actual=0,
        severidad="moderada",
    )
    assert res.ok
    assert res.datos["severidad"] == "grave"


def test_severidad_estable_leve(reg):
    """F5.7b.1: Personaje estable con severidad moderada → leve."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        severidad="moderada",
    )
    assert res.ok
    assert res.datos["severidad"] == "leve"


# -- Tests de advertencias ----------------------------------------------------


def test_caido_devuelve_advertencia_salvaciones(reg):
    """F5.7b.1: Personaje caído no estabilizado devuelve advertencia de salvaciones."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="caido",
        hp_actual=0,
        nombre="Tyr",
    )
    assert res.ok
    assert len(res.datos["advertencias"]) > 0
    assert any("salvaciones de muerte" in a for a in res.datos["advertencias"])


def test_moribundo_devuelve_advertencia_critica(reg):
    """F5.7b.1: Personaje moribundo devuelve advertencia crítica, sin muerte definitiva."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=0,
        salvaciones_fallos=3,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="moribundo",
        hp_actual=0,
        nombre="Tyr",
    )
    assert res.ok
    assert res.datos["efectos"]["muerte_definitiva"] is False
    assert any(
        "moribundo" in a or "crítico" in a or "grave" in a for a in res.datos["advertencias"]
    )


# -- Tests de persistencia ----------------------------------------------------


def test_consecuencia_registra_en_bitacora(reg):
    """F5.7b.1: La consecuencia se registra en la bitácora narrativa."""
    r, gestor_memoria, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        motivo="caída en combate",
    )
    entradas = gestor_memoria.listar_entradas(CAMP)
    assert len(entradas) >= 1
    assert entradas[-1].tipo == "consecuencia"
    assert "Consecuencia de caída" in entradas[-1].contenido
    assert entradas[-1].origen == "sistema"


def test_consecuencia_incluye_tags(reg):
    """F5.7b.1: La consecuencia incluye tags relevantes."""
    r, gestor_memoria, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        estado_vital="estable",
        hp_actual=0,
        nombre="Tyr",
        tipo_preferido="perdida_tiempo",
        motivo="caída en combate",
    )
    entradas = gestor_memoria.listar_entradas(CAMP)
    assert len(entradas) >= 1
    tags = entradas[-1].tags
    assert "perdida_tiempo" in tags
    assert "caida" in tags
    assert PJ in tags


# -- Tests de validación ------------------------------------------------------


def test_falta_campaña_id(reg):
    """F5.7b.1: Falta campaña_id devuelve error."""
    r, _, _ = reg
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        personaje_id=PJ,
    )
    assert res.ok is False
    assert "obligatorios" in res.errores[0]


def test_falta_personaje_id(reg):
    """F5.7b.1: Falta personaje_id devuelve error."""
    r, _, _ = reg
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
    )
    assert res.ok is False
    assert "obligatorios" in res.errores[0]


# -- Tests de plantillas ------------------------------------------------------


def test_todas_plantillas_tienen_campos_requeridos():
    """F5.7b.1: Todas las plantillas tienen los campos requeridos."""
    for tipo in TIPOS_CONSECUENCIA:
        assert tipo in PLANTILLAS, f"Falta plantilla para {tipo}"
        p = PLANTILLAS[tipo]
        assert "resumen" in p
        assert "nueva_escena" in p
        assert "ganchos" in p
        assert "efectos" in p
        assert "advertencias" in p
        assert p["efectos"]["muerte_definitiva"] is False
        assert p["efectos"]["cambia_hp"] is False


def test_plantillas_incluyen_placeholder_nombre():
    """F5.7b.1: Las plantillas incluyen {nombre} para personalización."""
    for tipo, p in PLANTILLAS.items():
        assert "{nombre}" in p["resumen"], f"{tipo}: falta {{nombre}} en resumen"
        assert "{nombre}" in p["nueva_escena"], f"{tipo}: falta {{nombre}} en nueva_escena"


# -- Tests de selección contextual --------------------------------------------


def test_seleccion_expone_consecuencia_que_ocurre_despues():
    """F5.7b.1: '¿Qué ocurre después?' expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Tyr está estable. ¿Qué ocurre después?")
    assert sel is not None
    assert "consecuencia_resolver_caida" in sel


def test_seleccion_expone_consecuencia_resuelve_derrota():
    """F5.7b.1: 'resuelve la derrota' expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Resuelve la derrota de Tyr.")
    assert sel is not None
    assert "consecuencia_resolver_caida" in sel


def test_seleccion_expone_consecuencia_continua_escena():
    """F5.7b.1: 'continúa la escena' expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Continúa la escena después de la caída.")
    assert sel is not None
    assert "consecuencia_resolver_caida" in sel


def test_seleccion_expone_consecuencia_esta_estable():
    """F5.7b.1: 'Tyr está estable' expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Tyr está estable. ¿Qué hacemos?")
    assert sel is not None
    assert "consecuencia_resolver_caida" in sel


def test_seleccion_no_expone_consecuencia_para_ficha():
    """F5.7b.1: 'muéstrame la ficha' no expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Muéstrame la ficha de Tyr.")
    assert sel is not None
    assert "consecuencia_resolver_caida" not in sel


def test_seleccion_no_rompe_ataque_tipico():
    """F5.7b.1: 'Ataca a la rata' no expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Ataca a la rata con tu espada larga.")
    assert sel is not None
    assert "consecuencia_resolver_caida" not in sel


def test_seleccion_expone_consecuencia_consecuencia():
    """F5.7b.1: 'consecuencia' expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Genera una consecuencia para Tyr.")
    assert sel is not None
    assert "consecuencia_resolver_caida" in sel


def test_seleccion_expone_consecuencia_captura():
    """F5.7b.1: 'captura' expone consecuencia_resolver_caida."""
    sel = seleccionar_tools_para_turno("Tyr ha sido capturado.")
    assert sel is not None
    assert "consecuencia_resolver_caida" in sel


# -- Helper -------------------------------------------------------------------


def _guardar_ficha(
    gestor: GestorEstado,
    campaña_id: str,
    personaje_id: str,
    *,
    hp_actual: int = 0,
    hp_max: int = 20,
    estabilizado: bool = False,
    salvaciones_exitos: int = 0,
    salvaciones_fallos: int = 0,
) -> Ficha:
    """Crea y guarda una ficha de personaje para tests."""
    ficha = Ficha(
        id=personaje_id,
        nombre="Tyr",
        clase="Guerrero",
        nivel=1,
        raza="Humano",
        trasfondo="Soldado",
        atributos=Atributos(
            fuerza=16,
            destreza=14,
            constitucion=14,
            inteligencia=10,
            sabiduria=12,
            carisma=8,
        ),
        hp_max=hp_max,
        hp_actual=hp_actual,
        ca=12,
        bonificador_competencia=2,
        xp=0,
        condiciones=[],
        inventario=[],
        notas="",
        salvaciones_muerte_exitos=salvaciones_exitos,
        salvaciones_muerte_fallos=salvaciones_fallos,
        estabilizado=estabilizado,
    )
    gestor.guardar_ficha(campaña_id, ficha)
    return ficha


# -- Tests F5.7b.1a: Respetar estado estable persistido -----------------------


def test_estable_respetado_desde_ficha(reg):
    """F5.7b.1a: Personaje estabilizado devuelve estado_vital='estable'."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=True,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="Tyr quedó estable tras ser derrotado por ratas gigantes",
    )
    assert res.ok
    assert res.datos["estado_vital"] == "estable"
    assert res.datos["hp_actual"] == 0
    # No debería incluir advertencia de salvaciones de muerte
    assert not any("salvaciones de muerte" in a for a in res.datos["advertencias"])


def test_caido_respetado_desde_ficha(reg):
    """F5.7b.1a: Personaje caído (no estabilizado) devuelve estado_vital='caido'."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=0,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="Tyr cayó en combate",
    )
    assert res.ok
    assert res.datos["estado_vital"] == "caido"
    assert res.datos["hp_actual"] == 0
    # Debería incluir advertencia de salvaciones de muerte
    assert any("salvaciones de muerte" in a for a in res.datos["advertencias"])


def test_moribundo_respetado_desde_ficha(reg):
    """F5.7b.1a: Personaje con 3 fallos devuelve estado_vital='moribundo'."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=0,
        salvaciones_fallos=3,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="Tyr recibió 3 fallos de salvación de muerte",
    )
    assert res.ok
    assert res.datos["estado_vital"] == "moribundo"
    assert res.datos["hp_actual"] == 0
    # Debería incluir advertencia crítica
    assert any(
        "moribundo" in a or "crítico" in a or "grave" in a for a in res.datos["advertencias"]
    )


def test_estable_por_3_exitos(reg):
    """F5.7b.1a: Personaje con 3 exitos (sin estabilizado=True) es 'estable'."""
    r, _, gestor_estado = reg
    _guardar_ficha(
        gestor_estado,
        CAMP,
        PJ,
        hp_actual=0,
        hp_max=20,
        estabilizado=False,
        salvaciones_exitos=3,
        salvaciones_fallos=0,
    )
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id=PJ,
        motivo="Tyr logró 3 exitos de salvación de muerte",
    )
    assert res.ok
    assert res.datos["estado_vital"] == "estable"
    assert not any("salvaciones de muerte" in a for a in res.datos["advertencias"])


def test_ficha_inexistente_devuelve_error(reg):
    """F5.7b.1a: Ficha inexistente devuelve error."""
    r, _, _ = reg
    res = r.dispatch(
        "consecuencia.resolver_caida",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_inexistente",
    )
    assert res.ok is False
    assert "No se pudo cargar la ficha" in res.errores[0]
