"""R3 W8 — proyección Markdown de ficha y trasfondo (`fichas_md/<pid>.md`).

La `Ficha` v1 estructurada es la autoridad; el `.md` es una proyección derivada,
determinista y regenerable. Nunca se lee el `.md` para construir `Ficha` ni para
decidir el personaje activo.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.personaje import EleccionesPersonaje
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.transicion import TransicionInterrumpida
from dm_agent.nucleo import arranque
from dm_agent.personaje.catalogo import cargar_catalogo
from dm_agent.personaje.creacion import construir_ficha
from dm_agent.personaje.markdown import (
    ErrorProyeccionFicha,
    detectar_ficha_md_divergente,
    regenerar_ficha_md,
    render_ficha_markdown,
    ruta_ficha_md,
)

CAMP = "campana_w8"
OTRA = "campana_otra"


def _ficha(pid: str = "pj_a", **overrides) -> Ficha:
    base = {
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


def _gestor(tmp_path: Path, *, campañas: tuple[str, ...] = (CAMP,)) -> GestorEstado:
    gestor = GestorEstado(tmp_path)
    for campaña in campañas:
        gestor.crear_campaña_si_no_existe(campaña)
    return gestor


def _guardar(gestor: GestorEstado, ficha: Ficha, campaña: str = CAMP) -> None:
    gestor.guardar_ficha(campaña, ficha)


# -- renderer puro -------------------------------------------------------------


def test_render_determinista():
    ficha = _ficha()
    assert render_ficha_markdown(ficha) == render_ficha_markdown(ficha)


def test_render_incluye_secciones_y_valores():
    texto = render_ficha_markdown(_ficha())
    for aguja in (
        "# Ficha de personaje",
        "## Identidad",
        "## Atributos",
        "## Estado",
        "## Equipo",
        "## Trasfondo",
        "**ID**: `pj_a`",
        "**Nombre**: Tyr",
        "**Clase**: Guerrero",
        "**HP**: 11 / 11",
        "**CA**: 16",
        "**Bonificador de competencia**: +2",
        "| Fuerza | 15 |",
    ):
        assert aguja in texto, aguja


def test_render_lee_ca_hp_y_prof_sin_recalcular():
    """El renderer lee los valores tal cual; no recalcula mecánica."""
    ficha = _ficha(ca=99, hp_max=77, hp_actual=70, bonificador_competencia=7)
    texto = render_ficha_markdown(ficha)
    assert "**HP**: 70 / 77" in texto
    assert "**CA**: 99" in texto
    assert "**Bonificador de competencia**: +7" in texto


def test_render_legacy_sin_ids_conserva_display_libre():
    ficha = _ficha(clase="CualquierCosa", raza="Inventado", trasfondo="Otro")
    texto = render_ficha_markdown(ficha)
    assert "**Clase**: CualquierCosa" in texto
    assert "(`" not in texto  # sin IDs no se añade ningún `(id)`


def test_render_canonico_muestra_ids():
    ficha = _ficha(
        clase_id="fighter",
        clase="Guerrero",
        especie_id="human",
        raza="Humano",
        trasfondo_id="soldier",
        trasfondo="Soldado",
    )
    texto = render_ficha_markdown(ficha)
    assert "Guerrero (`fighter`)" in texto
    assert "Humano (`human`)" in texto
    assert "Soldado (`soldier`)" in texto


def test_render_equipo_vacio_y_poblado():
    assert "- Sin equipo." in render_ficha_markdown(_ficha())
    ficha = _ficha(
        inventario=[
            {"id": "cota", "nombre": "Cota de malla", "cantidad": 1, "equipado": True},
            {"id": "daga", "nombre": "Daga", "cantidad": 2},
        ]
    )
    texto = render_ficha_markdown(ficha)
    assert "- Cota de malla ×1 (equipado)" in texto
    assert "- Daga ×2" in texto


def test_render_historia_y_placeholder():
    assert "Sin historia registrada." in render_ficha_markdown(_ficha())
    texto = render_ficha_markdown(_ficha(historia="Nacida en la frontera."))
    assert "Nacida en la frontera." in texto


def test_render_texto_especial_es_determinista_y_escapa_inline():
    ficha = _ficha(
        nombre="A *b* _c_ `d` [e] #f |g",
        historia="# Encabezado\n* item\n\n**negrita**",
    )
    a = render_ficha_markdown(ficha)
    b = render_ficha_markdown(ficha)
    assert a == b
    assert "A \\*b\\* \\_c\\_ \\`d\\` \\[e\\] \\#f \\|g" in a
    # La historia es bloque: se conserva tal cual (el render la incluye).
    assert "# Encabezado" in a and "* item" in a


def test_render_marcial_y_lanzador_sin_leak_r4():
    for ficha in (
        _ficha(clase="Guerrero", clase_id="fighter"),
        _ficha(clase="Mago", clase_id="wizard", raza="Elfo", especie_id="elf"),
    ):
        texto = render_ficha_markdown(ficha).lower()
        for prohibido in (
            "competencias",
            "conjuro",
            "hechizo",
            "espacio de conjuro",
            "cantrip",
            "daño",
            "peso",
            "oro",
            "progresión",
        ):
            assert prohibido not in texto, (prohibido, ficha.clase_id)


# -- creación real (W4) --------------------------------------------------------


def _elecciones(**overrides) -> EleccionesPersonaje:
    base = {
        "campaña_id": CAMP,
        "nombre": "Thalindra",
        "clase_id": "fighter",
        "especie_id": "human",
        "trasfondo_id": "soldier",
    }
    base.update(overrides)
    return EleccionesPersonaje(**base)


def test_render_quick_character():
    ficha = construir_ficha(_elecciones(), cargar_catalogo())
    texto = render_ficha_markdown(ficha)
    assert "Thalindra" in texto
    assert "Guerrero (`fighter`)" in texto
    assert "**CA**: 16" in texto


def test_render_full_character_con_historia_y_equipo():
    ficha = construir_ficha(
        _elecciones(
            nombre="Kaelen",
            clase_id="wizard",
            especie_id="elf",
            trasfondo_id="sage",
            historia="Estudioso de las ruinas.",
        ),
        cargar_catalogo(),
    )
    texto = render_ficha_markdown(ficha)
    assert "Kaelen" in texto
    assert "Mago (`wizard`)" in texto
    assert "Estudioso de las ruinas." in texto
    assert "Daga" in texto


# -- proyección persistida -----------------------------------------------------


def test_ruta_ficha_md():
    ruta = ruta_ficha_md(CAMP, "pj_a", raiz_storage="/tmp/raiz")
    assert ruta.as_posix() == f"/tmp/raiz/campañas/{CAMP}/fichas_md/pj_a.md"


def test_regenerar_crea_y_es_idempotente(tmp_path: Path):
    gestor = _gestor(tmp_path)
    _guardar(gestor, _ficha())
    ruta = regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    assert ruta.is_file()
    contenido = ruta.read_bytes()
    # Segunda regeneración: mismos bytes (idempotente).
    ruta2 = regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    assert ruta2 == ruta
    assert ruta.read_bytes() == contenido


def test_detectar_divergente_ausente_current_y_divergente(tmp_path: Path):
    gestor = _gestor(tmp_path)
    _guardar(gestor, _ficha())
    # Ausente.
    assert detectar_ficha_md_divergente(CAMP, "pj_a", raiz_storage=tmp_path) is True
    regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    # Current.
    assert detectar_ficha_md_divergente(CAMP, "pj_a", raiz_storage=tmp_path) is False
    # Divergente (edición manual del .md).
    ruta = ruta_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    ruta.write_text(ruta.read_text() + "\nmanual\n", encoding="utf-8")
    assert detectar_ficha_md_divergente(CAMP, "pj_a", raiz_storage=tmp_path) is True


def test_regenerar_refresca_tras_cambio_de_ficha(tmp_path: Path):
    gestor = _gestor(tmp_path)
    _guardar(gestor, _ficha(hp_actual=11))
    regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    _guardar(gestor, _ficha(hp_actual=4))
    ruta = regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    assert "**HP**: 4 / 11" in ruta.read_text(encoding="utf-8")
    assert detectar_ficha_md_divergente(CAMP, "pj_a", raiz_storage=tmp_path) is False


def test_md_no_es_autoridad(tmp_path: Path):
    """Editar el `.md` no cambia la `Ficha` ni el render canónico."""
    gestor = _gestor(tmp_path)
    _guardar(gestor, _ficha())
    ruta = regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    ruta.write_text("# basura\n", encoding="utf-8")
    # La fuente autoritativa sigue intacta y el detector marca divergencia.
    assert gestor.cargar_ficha(CAMP, "pj_a").nombre == "Tyr"
    assert detectar_ficha_md_divergente(CAMP, "pj_a", raiz_storage=tmp_path) is True
    regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    assert "**Nombre**: Tyr" in ruta.read_text(encoding="utf-8")


def test_aislamiento_por_campaña(tmp_path: Path):
    gestor = _gestor(tmp_path, campañas=(CAMP, OTRA))
    _guardar(gestor, _ficha(), campaña=CAMP)
    _guardar(gestor, _ficha(nombre="Otra"), campaña=OTRA)
    ruta_a = regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    ruta_b = regenerar_ficha_md(OTRA, "pj_a", raiz_storage=tmp_path)
    assert ruta_a != ruta_b
    assert "**Nombre**: Tyr" in ruta_a.read_text(encoding="utf-8")
    assert "**Nombre**: Otra" in ruta_b.read_text(encoding="utf-8")


def test_ficha_inexistente_falla_cerrado_sin_escribir(tmp_path: Path):
    _gestor(tmp_path)
    try:
        regenerar_ficha_md(CAMP, "pj_z", raiz_storage=tmp_path)
    except ErrorProyeccionFicha:
        pass
    else:
        raise AssertionError("una ficha inexistente debe fallar cerrado")
    assert not ruta_ficha_md(CAMP, "pj_z", raiz_storage=tmp_path).exists()


def test_reserva_contra_nombres_de_ruta(tmp_path: Path):
    _gestor(tmp_path)
    for malo in ("../x", "a/b", ".."):
        try:
            ruta_ficha_md(CAMP, malo, raiz_storage=tmp_path)
        except ErrorProyeccionFicha:
            continue
        raise AssertionError(f"id inválido aceptado: {malo!r}")


def test_proyeccion_no_toca_m_ni_autoridad_activa(tmp_path: Path):
    gestor = _gestor(tmp_path)
    _guardar(gestor, _ficha())
    ruta_m = tmp_path / "campañas" / CAMP / "estado_partida.json"
    assert not ruta_m.exists()
    regenerar_ficha_md(CAMP, "pj_a", raiz_storage=tmp_path)
    # No se crea `M`: el `.md` no decide el personaje activo.
    assert not ruta_m.exists()


# =============================================================================
# R3-W8 F1 — la proyección la produce el flujo productivo (commit autoritativo)
# =============================================================================


def _ficha_dict(pid: str = "pj_a", **overrides) -> dict:
    base = {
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
    return base


def _setup_tools(tmp_path: Path, *, campañas: tuple[str, ...] = (CAMP,)):
    from dm_agent.esquemas.campana import Campaña
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.gestor import texto_meta_persistido
    from dm_agent.estado.transicion import GestorTransiciones
    from dm_agent.herramientas.ficha import crear_tools_ficha
    from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
    from dm_agent.herramientas.inventario import crear_tools_inventario
    from dm_agent.herramientas.personaje import crear_tools_personaje
    from dm_agent.herramientas.registro import RegistroHerramientas

    gestor = GestorEstado(tmp_path)
    for campaña in campañas:
        gestor.escribir_meta_por_texto(
            campaña, texto_meta_persistido(Campaña(id=campaña, nombre=campaña))
        )
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos)
    gestor.transiciones = transiciones
    reg = RegistroHerramientas()
    reg.campaña_autoridad = CAMP
    for tools in (
        crear_tools_personaje(gestor, eventos, transiciones=transiciones),
        crear_tools_ficha(gestor, eventos, transiciones=transiciones),
        crear_tools_hp_xp(gestor, eventos, transiciones=transiciones),
        crear_tools_inventario(gestor, eventos, transiciones=transiciones),
    ):
        for tool in tools:
            reg.registrar(tool)
    return reg, gestor


def _md(tmp_path: Path, pid: str, campaña: str = CAMP) -> Path:
    return ruta_ficha_md(campaña, pid, raiz_storage=tmp_path)


def _assert_md_canonico(
    tmp_path: Path, gestor: GestorEstado, pid: str, campaña: str = CAMP
) -> None:
    ruta = _md(tmp_path, pid, campaña)
    assert ruta.is_file()
    assert ruta.read_text(encoding="utf-8") == render_ficha_markdown(
        gestor.cargar_ficha(campaña, pid)
    )
    assert detectar_ficha_md_divergente(campaña, pid, raiz_storage=tmp_path) is False


def _crear(reg, **overrides):
    elecciones = {
        "campaña_id": CAMP,
        "nombre": "Thalindra",
        "clase_id": "fighter",
        "especie_id": "human",
        "trasfondo_id": "soldier",
    }
    elecciones.update(overrides)
    return reg.dispatch("personaje.crear", ctx=None, campaña_id=CAMP, elecciones=elecciones)


def test_crear_produce_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    res = _crear(reg)
    assert res.ok, res.errores
    _assert_md_canonico(tmp_path, gestor, res.datos["personaje_id"])


def test_ficha_guardar_produce_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    res = reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict())
    assert res.ok, res.errores
    _assert_md_canonico(tmp_path, gestor, "pj_a")


def test_ficha_actualizar_historia_refresca_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict()).ok
    res = reg.dispatch(
        "ficha.actualizar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_a",
        cambios={"historia": "Nueva historia."},
    )
    assert res.ok, res.errores
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    assert "Nueva historia." in _md(tmp_path, "pj_a").read_text(encoding="utf-8")


def test_ficha_actualizar_nombre_refresca_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict()).ok
    res = reg.dispatch(
        "ficha.actualizar",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_a",
        cambios={"nombre": "Tyr el Rojo"},
    )
    assert res.ok, res.errores
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    assert "Tyr el Rojo" in _md(tmp_path, "pj_a").read_text(encoding="utf-8")


def test_hp_mutation_refresca_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict()).ok
    res = reg.dispatch(
        "hp_xp.aplicar_daño", ctx=None, campaña_id=CAMP, personaje_id="pj_a", cantidad=4
    )
    assert res.ok, res.errores
    assert gestor.cargar_ficha(CAMP, "pj_a").hp_actual == 7
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    assert "**HP**: 7 / 11" in _md(tmp_path, "pj_a").read_text(encoding="utf-8")


def test_inventario_mutation_refresca_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict()).ok
    res = reg.dispatch(
        "inventario.añadir",
        ctx=None,
        campaña_id=CAMP,
        personaje_id="pj_a",
        objeto={"id": "antorcha", "nombre": "Antorcha", "cantidad": 3},
    )
    assert res.ok, res.errores
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    assert "Antorcha ×3" in _md(tmp_path, "pj_a").read_text(encoding="utf-8")


def test_ficha_invalida_no_produce_md(tmp_path: Path):
    reg, _gestor = _setup_tools(tmp_path)
    res = reg.dispatch(
        "ficha.guardar",
        ctx=None,
        campaña_id=CAMP,
        ficha=_ficha_dict(hp_actual=999),
    )
    assert res.ok is False
    assert not _md(tmp_path, "pj_a").exists()


def test_creacion_campaña_incorrecta_no_produce_md_ajeno(tmp_path: Path):
    reg, _gestor = _setup_tools(tmp_path, campañas=(CAMP, OTRA))
    res = _crear(reg, campaña_id=OTRA)  # top-level CAMP != elecciones OTRA
    assert res.ok is False
    assert not _md(tmp_path, "thalindra", campaña=OTRA).exists()


def test_colision_no_sobrescribe_md_existente(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    assert _crear(reg, nombre="Kaelen").ok
    ruta = _md(tmp_path, "kaelen")
    antes = ruta.read_bytes()
    # Segunda creación con el mismo id y contenido distinto ⇒ colisión.
    res = _crear(reg, nombre="Kaelen", historia="otra")
    assert res.ok is False
    assert "personaje_id_ocupado" in " ".join(res.errores)
    assert ruta.read_bytes() == antes
    assert gestor.cargar_ficha(CAMP, "kaelen").historia == ""


def test_seleccionar_no_cambia_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    assert _crear(reg, nombre="Kaelen").ok
    assert _crear(reg, nombre="Otra").ok
    ruta = _md(tmp_path, "kaelen")
    antes = ruta.read_bytes()
    res = reg.dispatch("personaje.seleccionar", ctx=None, campaña_id=CAMP, personaje_id="kaelen")
    assert res.ok, res.errores
    assert ruta.read_bytes() == antes


# =============================================================================
# R3-W8 F2 — la recuperación R0-03 no deja la proyección Markdown obsoleta
# =============================================================================


def _bootstrap_m(tmp_path: Path, campaña: str = CAMP) -> None:
    """Crea `M` v2 (escalón autoritativo) para que el paso 8 pueda correr."""
    from dm_agent.estado.coordinador import (
        CoordinadorUnidad,
        EjecutorReplayReal,
        bootstrap_clase_a,
    )

    bootstrap_clase_a(
        CoordinadorUnidad(tmp_path, campaña, ejecutor_replay=EjecutorReplayReal(tmp_path, campaña)),
        timestamp="2026-01-01T00:00:00+00:00",
    )


def _crash_entre_estado_y_evento(transiciones, accion) -> None:
    """Ejecuta `accion` con el append de eventos de R0-03 forzado a morir.

    Deja el estado autoritativo ya escrito y `transicion_pendiente.json` vivo: el
    hueco exacto que F2 exige cubrir.
    """
    original = type(transiciones)._append_evento

    def revienta(self, campaña_id, evento):
        raise TransicionInterrumpida("crash simulado entre estado y evento")

    type(transiciones)._append_evento = revienta
    try:
        with pytest.raises(TransicionInterrumpida):
            accion()
    finally:
        type(transiciones)._append_evento = original


def test_f2_recovery_tras_crash_refresca_md(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    _bootstrap_m(tmp_path)
    tr = gestor.transiciones
    assert tr is not None
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict()).ok
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    _crash_entre_estado_y_evento(
        tr,
        lambda: reg.dispatch(
            "ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict(hp_actual=3)
        ),
    )
    # Estado autoritativo nuevo en disco, proyección obsoleta, transición pendiente.
    assert gestor.cargar_ficha(CAMP, "pj_a").hp_actual == 3
    assert "**HP**: 11 / 11" in _md(tmp_path, "pj_a").read_text(encoding="utf-8")
    assert tr.ruta_pendiente(CAMP).is_file()
    # Arranque productivo: R0-03 (escalón 1) → proyección derivada (escalón 8).
    assert tr.reparar(CAMP).estado == "recuperada"
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    assert "**HP**: 3 / 11" in _md(tmp_path, "pj_a").read_text(encoding="utf-8")
    assert not tr.ruta_pendiente(CAMP).exists()


def test_f2_recovery_genera_md_ausente(tmp_path: Path):
    _reg, gestor = _setup_tools(tmp_path)
    _bootstrap_m(tmp_path)
    gestor.guardar_ficha(CAMP, _ficha())
    assert not _md(tmp_path, "pj_a").exists()
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    _assert_md_canonico(tmp_path, gestor, "pj_a")


def test_f2_recovery_current_no_reescribe(tmp_path: Path):
    _reg, gestor = _setup_tools(tmp_path)
    _bootstrap_m(tmp_path)
    gestor.guardar_ficha(CAMP, _ficha())
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    ruta = _md(tmp_path, "pj_a")
    antes = ruta.read_bytes()
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is False
    assert ruta.read_bytes() == antes


def test_f2_recovery_md_tamper_restaura(tmp_path: Path):
    _reg, gestor = _setup_tools(tmp_path)
    _bootstrap_m(tmp_path)
    gestor.guardar_ficha(CAMP, _ficha())
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    ruta = _md(tmp_path, "pj_a")
    ruta.write_text("basura manipulada\n", encoding="utf-8")
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    _assert_md_canonico(tmp_path, gestor, "pj_a")
    assert ruta.read_text(encoding="utf-8") != "basura manipulada\n"


def test_f2_recovery_no_emite_eventos_autoritativos(tmp_path: Path):
    reg, gestor = _setup_tools(tmp_path)
    _bootstrap_m(tmp_path)
    tr = gestor.transiciones
    assert tr is not None
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict()).ok
    _crash_entre_estado_y_evento(
        tr,
        lambda: reg.dispatch(
            "ficha.guardar", ctx=None, campaña_id=CAMP, ficha=_ficha_dict(hp_actual=3)
        ),
    )
    assert tr.reparar(CAMP).estado == "recuperada"
    ruta_eventos = tmp_path / "campañas" / CAMP / "eventos.jsonl"
    eventos_antes = ruta_eventos.read_bytes()
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    # La proyección es mantenimiento derivado: 0 eventos de mutación de personaje.
    assert ruta_eventos.read_bytes() == eventos_antes


def test_f2_recovery_ficha_invalida_no_proyecta(tmp_path: Path):
    _reg, _gestor = _setup_tools(tmp_path)
    _bootstrap_m(tmp_path)
    ruta = tmp_path / "campañas" / CAMP / "fichas" / "pj_roto.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("{no es una ficha valida}", encoding="utf-8")
    # No lanza ni fabrica `.md` desde JSON dudoso (autoridad incierta).
    arranque.reparar_proyeccion(tmp_path, CAMP)
    assert not _md(tmp_path, "pj_roto").exists()


def test_f2_recovery_aislamiento_entre_campañas(tmp_path: Path):
    _reg, gestor = _setup_tools(tmp_path, campañas=(CAMP, OTRA))
    _bootstrap_m(tmp_path, CAMP)
    _bootstrap_m(tmp_path, OTRA)
    gestor.guardar_ficha(CAMP, _ficha())
    gestor.guardar_ficha(OTRA, _ficha(hp_actual=5))
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    assert arranque.reparar_proyeccion(tmp_path, OTRA) is True
    md_otra_antes = _md(tmp_path, "pj_a", campaña=OTRA).read_bytes()
    # Se manipula y repara solo A: B queda byte-idéntica.
    _md(tmp_path, "pj_a", campaña=CAMP).write_text("basura\n", encoding="utf-8")
    assert arranque.reparar_proyeccion(tmp_path, CAMP) is True
    assert _md(tmp_path, "pj_a", campaña=OTRA).read_bytes() == md_otra_antes
    _assert_md_canonico(tmp_path, gestor, "pj_a", CAMP)
