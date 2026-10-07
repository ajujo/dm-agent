"""R2 W2 — render Markdown derivado del guion (`render_guion_md`, `render_escena_jugador_md`).

Contrato: proyección **unidireccional** modelo→Markdown, determinista y sin I/O. El render DM
es el artefacto de autoría completo (incluye secretos/`OCULTO`); el render de jugador solo
emite `Visibilidad.JUGADOR` (G9/AS-8). NO hay parser Markdown ni round-trip.

Cierra las porciones W2 de G9 (fuga por render) y G12 (render).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from dm_agent.esquemas.guion import (
    Acceso,
    Capitulo,
    Cerradura,
    EfectosEntrada,
    Encuentro,
    Escena,
    Final,
    GuionAventura,
    Hito,
    Iluminacion,
    NpcGuion,
    ObjetoEscena,
    Requisito,
    Tesoro,
    TipoAcceso,
    TipoRequisito,
    Visibilidad,
)
from dm_agent.render import render_escena_jugador_md, render_guion_md

SQUEMA_RENDER = Path(__file__).resolve().parents[1] / "src" / "dm_agent" / "render"
GUION_MD = SQUEMA_RENDER / "guion_md.py"
SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"


# -- fixtures sintéticas (sin las 8 escenas legacy: eso es W3) -----------------


def _escena_actual() -> Escena:
    return Escena(
        id="sotano",
        titulo="Sótano",
        orden=0,
        descripcion="Un sótano húmedo y oscuro.",
        opciones_sugeridas=["Inspeccionar el sótano.", "Escuchar tras la puerta."],
        riesgos=["Puede haber trampas."],
        efectos_de_entrada=EfectosEntrada(cambia_hp=False, requiere_llave=True),
        objetos=[
            ObjetoEscena(id="obj:llave", nombre="Llave"),
            ObjetoEscena(id="obj:anillo", nombre="Anillo oculto", visibilidad=Visibilidad.OCULTO),
        ],
        accesos=[
            Acceso(
                id="acc:puerta",
                nombre="Puerta pesada",
                tipo=TipoAcceso.PUERTA,
                destino_escena_id="cripta",
                requisito=Requisito(tipo=TipoRequisito.OBJETO, ref="obj:llave"),
                cerradura=Cerradura(
                    requisito=Requisito(tipo=TipoRequisito.OBJETO, ref="obj:llave")
                ),
                alias=["la puerta pesada"],
            ),
            Acceso(
                id="acc:pasaje_oculto",
                nombre="Pasaje oculto",
                tipo=TipoAcceso.PASAJE,
                visibilidad=Visibilidad.OCULTO,
            ),
        ],
        npcs=["npj:guardia"],
        encuentro_id="enc:rats",
        tesoros=["tes:cofre"],
    )


def _escena_dm() -> Escena:
    return Escena(
        id="cripta",
        titulo="Cripta sellada",
        orden=0,
        descripcion="MARCADOR-DM-UNICO. Una cripta oculta.",
        visibilidad=Visibilidad.DM,
    )


def _escena_futura() -> Escena:
    return Escena(
        id="cripta_profunda",
        titulo="Cripta profunda",
        orden=0,
        descripcion="MARCADOR-FUTURO-UNICO. Contenido de capítulo futuro.",
    )


def _guion() -> GuionAventura:
    return GuionAventura(
        aventura_id="av-1",
        campaña_id="campana_demo",
        titulo="La cueva del cristal",
        capitulo_inicial_id="cap:uno",
        flags_declaradas=["llave_usada", "escapo"],
        aliases_destino={"puerta": "sotano", "cripta": "cripta"},
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="El principio.",
                escenas=[_escena_actual()],
            ),
            Capitulo(
                id="cap:dos",
                titulo="Dos",
                orden=1,
                resumen="Más tarde.",
                escenas=[_escena_dm(), _escena_futura()],
            ),
        ],
        npcs=[
            NpcGuion(
                id="npj:guardia",
                nombre="Guardia",
                rol="vigilante",
                descripcion="Vigila la puerta.",
                secreto="SECRETO-DM-UNICO: está comprado.",
            )
        ],
        encuentros=[
            Encuentro(id="enc:rats", descripcion="Ratas en la oscuridad.", enemigos=["rata"])
        ],
        tesoros=[Tesoro(id="tes:cofre", nombre="Cofre", objetos=["obj:llave"])],
        timeline=[Hito(id="hit:inicio", orden=0, tipo="inicio", referencia_id="sotano")],
        finales=[
            Final(
                id="fin:escape",
                titulo="Escape",
                descripcion="Huyes de la cueva.",
                condicion=Requisito(tipo=TipoRequisito.FLAG, ref="escapo"),
            )
        ],
    )


# -- reexport / forma ----------------------------------------------------------


def test_render_reexport() -> None:
    import dm_agent.render as render

    assert render.render_guion_md is render_guion_md
    assert render.render_escena_jugador_md is render_escena_jugador_md


def test_render_salida_es_markdown() -> None:
    salida = render_guion_md(_guion())
    assert salida.startswith("# Guion:")
    assert not salida.lstrip().startswith("{")


# -- determinismo / orden ------------------------------------------------------


def test_render_determinista() -> None:
    guion = _guion()
    assert render_guion_md(guion) == render_guion_md(guion)
    assert render_escena_jugador_md(_escena_actual()) == render_escena_jugador_md(_escena_actual())


def test_render_orden_semantico() -> None:
    salida = render_guion_md(_guion())
    assert salida.index("### Capítulo `cap:uno`") < salida.index("### Capítulo `cap:dos`")
    assert salida.index("#### Escena `sotano`") < salida.index("#### Escena `cripta`")


# -- cobertura DM (completo) ---------------------------------------------------


def test_render_dm_incluye_todo_el_guion() -> None:
    salida = render_guion_md(_guion())
    for marcador in (
        "La cueva del cristal",
        "`av-1`",
        "`cap:uno`",
        "`sotano`",
        "`obj:llave`",
        "Anillo oculto",
        "`acc:puerta`",
        "la puerta pesada",
        "`npj:guardia`",
        "SECRETO-DM-UNICO",
        "`enc:rats`",
        "`tes:cofre`",
        "`hit:inicio`",
        "`fin:escape`",
        "llave_usada",
        "`puerta` → `sotano`",
        "##### Opciones sugeridas",
        "##### Riesgos",
        "##### Efectos de entrada",
        "##### Objetos",
        "##### Accesos",
    ):
        assert marcador in salida, marcador


def test_render_dm_incluye_capitulo_actual() -> None:
    """El render DM autoría es completo: incluye el capítulo inicial (y el resto).

    La restricción «no futuro» de la divulgación progresiva es W4 (`proyectar`); este
    artefacto derivado de autoría representa el script entero (H1).
    """
    salida = render_guion_md(_guion())
    assert "`cap:uno`" in salida
    assert "MARCADOR-FUTURO-UNICO" in salida  # el render completo sí contiene el script total


def test_render_no_futuro() -> None:
    """G9 (mitad W2): el render **de jugador** no puede emitir contenido futuro/oculto.

    Se construye un guion señuelo con un marcador único en una escena futura y se renderiza
    la escena actual como jugador: el marcador futuro no aparece byte a byte.
    """
    assert "MARCADOR-FUTURO-UNICO" not in render_escena_jugador_md(_escena_actual())
    assert "MARCADOR-DM-UNICO" not in render_escena_jugador_md(_escena_actual())


# -- render jugador (G9 / AS-8) ------------------------------------------------


def test_render_jugador_excluye_dm_oculto() -> None:
    salida = render_escena_jugador_md(_escena_actual())
    # Visible (etiqueta humana; sin ids internos):
    assert "Sótano" in salida
    assert "Llave" in salida
    assert "Puerta pesada" in salida
    assert "`obj:llave`" not in salida  # ids internos omitidos en render jugador
    assert "`acc:puerta`" not in salida
    # Oculta:
    assert "`obj:anillo`" not in salida
    assert "Anillo oculto" not in salida
    assert "`acc:pasaje_oculto`" not in salida
    assert "Pasaje oculto" not in salida
    assert "SECRETO-DM-UNICO" not in salida
    assert "`npj:guardia`" not in salida  # refs DM no van al render de jugador


def _guion_valido(escena_actual: Escena, destino_id: str = "destino") -> GuionAventura:
    """Guion mínimo **W1-válido** alrededor de `escena_actual` (contrato §17)."""
    from dm_agent.esquemas.guion_validacion import validar_guion

    escena_destino = Escena(id=destino_id, titulo="Destino", orden=1, descripcion="d")
    guion = GuionAventura(
        aventura_id="av-1",
        campaña_id="campana_demo",
        titulo="T",
        capitulo_inicial_id="cap:uno",
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="r",
                escenas=[escena_actual, escena_destino],
            )
        ],
    )
    assert validar_guion(guion) == []
    return guion


def _escena_con_acceso_visible(acceso: Acceso, **kw: object) -> Escena:
    return Escena(
        id="sala",
        titulo="Sala",
        orden=0,
        descripcion="Una sala.",
        accesos=[acceso],
        **kw,
    )


def test_render_jugador_omite_requisito_a_objeto_oculto() -> None:
    """W2-01/AS-8: un acceso visible no filtra el id de un objeto `OCULTO` que exige."""
    escena = _escena_con_acceso_visible(
        Acceso(
            id="acc:puerta",
            nombre="Puerta",
            tipo=TipoAcceso.PUERTA,
            destino_escena_id="destino",
            requisito=Requisito(
                tipo=TipoRequisito.OBJETO,
                ref="obj:SECRET_OBJECT_TOKEN",
                descripcion="Exige SECRET_OBJECT_TOKEN.",
            ),
        ),
        objetos=[
            ObjetoEscena(
                id="obj:SECRET_OBJECT_TOKEN",
                nombre="SECRET_OBJECT_TOKEN",
                visibilidad=Visibilidad.OCULTO,
            )
        ],
    )
    _guion_valido(escena)
    salida = render_escena_jugador_md(escena)
    assert "SECRET_OBJECT_TOKEN" not in salida
    assert "Puerta" in salida


def test_render_jugador_omite_cerradura_a_objeto_dm() -> None:
    """W2-01/AS-8: una cerradura visible no filtra el id de un objeto `DM`."""
    escena = _escena_con_acceso_visible(
        Acceso(
            id="acc:puerta",
            nombre="Puerta",
            tipo=TipoAcceso.PUERTA,
            destino_escena_id="destino",
            cerradura=Cerradura(
                requisito=Requisito(
                    tipo=TipoRequisito.OBJETO,
                    ref="obj:DM_LOCK_TOKEN",
                    descripcion="Exige DM_LOCK_TOKEN.",
                )
            ),
        ),
        objetos=[
            ObjetoEscena(
                id="obj:DM_LOCK_TOKEN",
                nombre="DM_LOCK_TOKEN",
                visibilidad=Visibilidad.DM,
            )
        ],
    )
    _guion_valido(escena)
    salida = render_escena_jugador_md(escena)
    assert "DM_LOCK_TOKEN" not in salida
    assert "Puerta" in salida


def test_render_jugador_omite_destino_escena() -> None:
    """W2-01: el id de la escena destino no se emite en el render de jugador."""
    token = "fut_scene_token"
    escena = _escena_con_acceso_visible(
        Acceso(
            id="acc:puerta",
            nombre="Puerta",
            tipo=TipoAcceso.PUERTA,
            destino_escena_id=token,
        )
    )
    _guion_valido(escena, destino_id=token)
    salida = render_escena_jugador_md(escena)
    assert token not in salida
    assert "Puerta" in salida


def test_render_jugador_omite_alias() -> None:
    """W2-01: el vocabulario de resolución (alias) no se emite al jugador."""
    escena = _escena_con_acceso_visible(
        Acceso(
            id="acc:puerta",
            nombre="Puerta",
            tipo=TipoAcceso.PUERTA,
            destino_escena_id="destino",
            alias=["PRIVATE_ALIAS_TOKEN"],
        )
    )
    _guion_valido(escena)
    salida = render_escena_jugador_md(escena)
    assert "PRIVATE_ALIAS_TOKEN" not in salida
    assert "Puerta" in salida


def test_render_jugador_escena_no_jugador_vacia() -> None:
    assert render_escena_jugador_md(_escena_dm()) == ""


def test_render_jugador_sin_salida_oculta() -> None:
    """AS-4: una salida `OCULTO` no aparece en el render de jugador."""
    salida = render_escena_jugador_md(_escena_actual())
    assert "Pasaje oculto" not in salida


def test_render_jugador_incluye_opciones_y_riesgos() -> None:
    salida = render_escena_jugador_md(_escena_actual())
    assert "Inspeccionar el sótano." in salida
    assert "Puede haber trampas." in salida


# -- ausencia / efectos --------------------------------------------------------


def test_render_iluminacion_none_no_fabricada() -> None:
    """`iluminacion=None` no se renderiza como oscuridad/brillo inventados."""
    salida = render_guion_md(_guion())
    assert "Iluminación" not in salida
    escena = _escena_actual()
    assert render_escena_jugador_md(escena).find("oscuridad") == -1

    con_luz = escena.model_copy(update={"iluminacion": Iluminacion(nivel="tenue")})
    assert "Iluminación: tenue" in render_guion_md(_guion_con_escena(con_luz))
    assert "Iluminación: tenue" in render_escena_jugador_md(con_luz)


def _guion_con_escena(escena: Escena) -> GuionAventura:
    guion = _guion()
    guion.capitulos[0].escenas[0] = escena
    return guion


def test_render_efectos_entrada_false_explicito() -> None:
    """`False` explícito y omisión de `None` en el render de efectos."""
    salida = render_guion_md(_guion())
    assert "cambia_hp: no" in salida
    assert "requiere_llave: sí" in salida
    assert "pierde_tiempo" not in salida


def test_render_texto_especial_y_saltos() -> None:
    escena = _escena_actual().model_copy(
        update={"descripcion": "Línea uno.\r\nLínea dos con # y * y `backtick`."}
    )
    salida = render_escena_jugador_md(escena)
    assert "Línea uno.\nLínea dos con # y * y `backtick`." in salida
    assert "\r" not in salida
    assert render_escena_jugador_md(escena) == render_escena_jugador_md(escena)


# -- pureza / no parser / no runtime ------------------------------------------


def _nombres_ast(archivo: Path) -> tuple[set[str], list[ast.AST]]:
    arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
    return {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}, list(ast.walk(arbol))


def test_render_sin_io() -> None:
    """El renderer es puro: sin ficheros, sin red, sin serializadores."""
    nombres, _ = _nombres_ast(GUION_MD)
    prohibidos = {"open", "Path", "read_text", "read_bytes", "write_text", "write_bytes"}
    assert not (nombres & prohibidos)
    fuente = GUION_MD.read_text(encoding="utf-8")
    for modulo in ("pathlib", "json", "yaml", "markdown"):
        assert f"import {modulo}" not in fuente


def test_render_no_usa_el_loader() -> None:
    """El render no carga el guion ni conoce el loader (W1)."""
    fuente = GUION_MD.read_text(encoding="utf-8")
    assert "cargar_guion" not in fuente
    assert "guion_validacion" not in fuente


def test_render_no_es_consumido_por_runtime() -> None:
    """LOW-4 (mitad W2): ningún módulo fuera de `dm_agent/render` importa el renderer."""
    consumidores = []
    for archivo in sorted(SRC.rglob("*.py")):
        if "render" in archivo.relative_to(SRC).parts:
            continue
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and (nodo.module or "").startswith(
                "dm_agent.render"
            ):
                consumidores.append(str(archivo.relative_to(SRC)))
            if isinstance(nodo, ast.Import):
                consumidores += [
                    str(archivo.relative_to(SRC))
                    for alias in nodo.names
                    if alias.name.startswith("dm_agent.render")
                ]
    assert consumidores == []


def test_render_jugador_no_expone_secretos_dm() -> None:
    """AS-8: el render de jugador no contiene el secreto DM del guion."""
    assert "SECRETO-DM-UNICO" not in render_escena_jugador_md(_escena_actual())


@pytest.mark.parametrize("visibilidad", [Visibilidad.DM, Visibilidad.OCULTO])
def test_render_jugador_escena_oculta_vacia(visibilidad: Visibilidad) -> None:
    escena = _escena_actual().model_copy(update={"visibilidad": visibilidad})
    assert render_escena_jugador_md(escena) == ""
