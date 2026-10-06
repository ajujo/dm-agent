"""R2 W0 — esquema `GuionAventura` y guardas de escritor (schemas only).

W0 crea el modelo estructurado versionado (H1) y su validación intrínseca de forma. No
carga ni escribe ficheros (W1), no valida referencias cruzadas (W1) y no resuelve
disclosure (W4). El oráculo legacy (`ESCENAS`) sigue siendo la autoridad productiva hasta
W5; aquí solo se fija que el esquema **puede** representar la equivalencia estricta
congelada (M2/M3-01) sin inventar hechos.

Casos cubiertos: gate de versión, `extra="forbid"`, ids (slug/prefijo), separación
script/runtime (R-09/G17), `EfectosEntrada` (universo exacto de 4 claves, `None` vs
`False`), `riesgos`/`opciones_sugeridas`, `iluminacion=None`, `aliases_destino` global vs
`Acceso.alias` local, `Visibilidad` (G7) y la guarda de writer productivo (R2-A4 / G20).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.guion import (
    VERSION_ESQUEMA_GUION,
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

SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
GUION_PY = SRC / "esquemas" / "guion.py"

#: Campos que representarían estado mutable de runtime dentro del script. Su presencia en
#: el modelo sería la confusión script/runtime que R-03 prohíbe.
CAMPOS_RUNTIME_PROHIBIDOS = {
    "abierta",
    "abierto",
    "recogido",
    "recogida",
    "visitada",
    "visitado",
    "descubierta",
    "descubierto",
    "hp",
    "hp_actual",
    "inventario",
    "oro",
    "xp",
    "combate",
    "estado_mundo",
    "runtime",
}

#: Nombres de escritor de guion. En W0 no existía ninguno; W1 (R2-A4) añade exactamente
#: **un** escritor crudo **auditado** (`escribir_guion_por_texto` en el dueño), registrado
#: en el vocabulario de permisos de `tests/test_auditoria_rutas_mutacion.py`. Cualquier otro
#: `guardar/escribir/save/actualizar_guion*` sigue siendo un writer productivo no autorizado.
_ESCRITOR_GUION = re.compile(r"^(?:guardar|escribir|save|actualizar)_guion\w*$")
_ESCRITORES_GUION_AUTORIZADOS = {("estado/gestor.py", "escribir_guion_por_texto")}


def _escena(id_: str = "sotano", **kw: object) -> Escena:
    datos: dict[str, object] = {
        "id": id_,
        "titulo": "Sótano",
        "orden": 0,
        "descripcion": "Un sótano húmedo y oscuro.",
    }
    datos.update(kw)
    return Escena(**datos)


def _capitulo(escenas: list[Escena] | None = None) -> Capitulo:
    return Capitulo(
        id="cap:uno",
        titulo="Uno",
        orden=0,
        resumen="El principio.",
        escenas=escenas if escenas is not None else [_escena()],
    )


def _guion(**kw: object) -> GuionAventura:
    datos: dict[str, object] = {
        "aventura_id": "av-1",
        "campaña_id": "campana_demo",
        "titulo": "La cueva del cristal",
        "capitulo_inicial_id": "cap:uno",
        "capitulos": [_capitulo()],
    }
    datos.update(kw)
    return GuionAventura(**datos)


# -- Happy path / smoke de reexport -------------------------------------------


def test_guion_minimo_valida() -> None:
    guion = _guion()
    assert guion.version_schema == VERSION_ESQUEMA_GUION
    assert guion.capitulos[0].escenas[0].id == "sotano"


def test_reexport_publico() -> None:
    """El paquete de esquemas reexporta la superficie W0 (patrón E-9)."""
    import dm_agent.esquemas as esquemas

    for nombre in (
        "GuionAventura",
        "Capitulo",
        "Escena",
        "Acceso",
        "Cerradura",
        "Requisito",
        "ObjetoEscena",
        "Iluminacion",
        "NpcGuion",
        "Encuentro",
        "Tesoro",
        "Hito",
        "Final",
        "Visibilidad",
        "TipoAcceso",
        "TipoRequisito",
        "EfectosEntrada",
        "VERSION_ESQUEMA_GUION",
    ):
        assert hasattr(esquemas, nombre), nombre


# -- Gate de versión -----------------------------------------------------------


@pytest.mark.parametrize("version", [0, 2, 3, -1])
def test_version_gate_rechaza_valores_distintos_de_1(version: int) -> None:
    with pytest.raises(ValidationError, match="migración"):
        _guion(version_schema=version)


def test_version_gate_acepta_1() -> None:
    assert _guion(version_schema=1).version_schema == 1


# -- extra="forbid" ------------------------------------------------------------


def test_extra_field_rechazado() -> None:
    with pytest.raises(ValidationError):
        _escena(abierta=True)
    with pytest.raises(ValidationError):
        _guion(campo_extra=1)
    with pytest.raises(ValidationError):
        Requisito(tipo=TipoRequisito.FLAG, ref="flag:x", especulativo=True)


def test_efectos_entrada_ninguna_clave_se_inventa() -> None:
    """Solo existen las 4 claves legacy; una quinta se rechaza (no se inventa mundo)."""
    with pytest.raises(ValidationError):
        EfectosEntrada(cambia_hp=False, envenena=True)


# -- IDs -----------------------------------------------------------------------


@pytest.mark.parametrize("id_rechazable", ["cap:x", "Sotano", "sotano-1", "1sotano", "", "sot ano"])
def test_escena_id_slug(id_rechazable: str) -> None:
    with pytest.raises(ValidationError):
        _escena(id_rechazable)


def test_escena_id_slug_valido() -> None:
    assert _escena("pasillo_humedo").id == "pasillo_humedo"


def test_otros_ids_prefijo() -> None:
    """Escenas = slug; el resto con prefijo. Sin prefijo o solo-prefijo se rechaza."""
    assert Acceso(id="acc:puerta", nombre="Puerta", tipo=TipoAcceso.PUERTA).id == "acc:puerta"
    assert ObjetoEscena(id="obj:llave", nombre="Llave").id == "obj:llave"
    assert NpcGuion(id="npj:guardia", nombre="Guardia").id == "npj:guardia"
    assert Encuentro(id="enc:rats", descripcion="Ratas").id == "enc:rats"
    assert Tesoro(id="tes:cofre", nombre="Cofre").id == "tes:cofre"
    assert Hito(id="hit:inicio", orden=0, tipo="inicio").id == "hit:inicio"
    assert Final(id="fin:escape", titulo="Escape", descripcion="Huyes.").id == "fin:escape"
    assert _capitulo().id == "cap:uno"

    with pytest.raises(ValidationError):
        Acceso(id="puerta", nombre="Puerta", tipo=TipoAcceso.PUERTA)
    with pytest.raises(ValidationError):
        ObjetoEscena(id="llave", nombre="Llave")
    with pytest.raises(ValidationError):
        NpcGuion(id="guardia", nombre="Guardia")
    with pytest.raises(ValidationError):
        Capitulo(id="uno", titulo="Uno", orden=0, resumen="r", escenas=[_escena()])
    with pytest.raises(ValidationError):
        Final(id="fin:", titulo="Escape", descripcion="Huyes.")


def test_destino_escena_id_slug() -> None:
    assert (
        Acceso(
            id="acc:puerta", nombre="Puerta", tipo=TipoAcceso.PUERTA, destino_escena_id="sotano"
        ).destino_escena_id
        == "sotano"
    )
    with pytest.raises(ValidationError):
        Acceso(
            id="acc:puerta",
            nombre="Puerta",
            tipo=TipoAcceso.PUERTA,
            destino_escena_id="cap:x",
        )


# -- script vs runtime (R-09 / G17) -------------------------------------------


def test_script_sin_runtime() -> None:
    """Ningún campo mutable de runtime en el modelo, y no hay tipo híbrido `EscenaActual`.

    Además, `esquemas/guion.py` no importa `ficha`/`combate`/`herramientas` (R-09).
    """
    modelos = [
        Escena,
        Acceso,
        Cerradura,
        Requisito,
        ObjetoEscena,
        Iluminacion,
        EfectosEntrada,
        Capitulo,
        NpcGuion,
        Encuentro,
        Tesoro,
        Hito,
        Final,
        GuionAventura,
    ]
    for modelo in modelos:
        for campo in modelo.model_fields:
            assert campo not in CAMPOS_RUNTIME_PROHIBIDOS, f"{modelo.__name__}.{campo}"

    import dm_agent.esquemas.guion as modulo

    assert not hasattr(modulo, "EscenaActual")

    arbol = ast.parse(GUION_PY.read_text(encoding="utf-8"), filename=str(GUION_PY))
    prefijos_prohibidos = (
        "dm_agent.esquemas.ficha",
        "dm_agent.esquemas.combate",
        "dm_agent.herramientas",
    )
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module is not None:
            assert not nodo.module.startswith(prefijos_prohibidos), nodo.module
        if isinstance(nodo, ast.Import):
            for alias in nodo.names:
                assert not alias.name.startswith(prefijos_prohibidos), alias.name


# -- Requisito / Cerradura -----------------------------------------------------


def test_requisito_condicion_ref_vacio_falla() -> None:
    with pytest.raises(ValidationError):
        Requisito(tipo=TipoRequisito.CONDICION, ref="")
    with pytest.raises(ValidationError):
        Requisito(tipo=TipoRequisito.CONDICION, ref="   ")
    assert Requisito(tipo=TipoRequisito.CONDICION, ref="atado").ref == "atado"


def test_requisito_objeto_acepta_ref_estable() -> None:
    req = Requisito(tipo=TipoRequisito.OBJETO, ref="obj:llave")
    assert req.tipo is TipoRequisito.OBJETO


def test_cerradura_estado_inicial() -> None:
    cerrada = Cerradura(requisito=Requisito(tipo=TipoRequisito.OBJETO, ref="obj:llave"))
    assert cerrada.estado_inicial == "cerrada"
    with pytest.raises(ValidationError):
        Cerradura(
            requisito=Requisito(tipo=TipoRequisito.OBJETO, ref="obj:llave"),
            estado_inicial="oxidada",
        )


# -- EfectosEntrada (legacy exacto) -------------------------------------------


def test_efectos_entrada_dict_vacio_y_exacto() -> None:
    """Las 5 escenas legacy vacías y los 3 dicts exactos, vía `a_dict()`."""
    vacio = EfectosEntrada().a_dict()
    assert vacio == {}
    for _ in range(5):
        assert EfectosEntrada().a_dict() == vacio

    camara = EfectosEntrada(cambia_hp=False, requiere_llave=True).a_dict()
    assert camara == {"cambia_hp": False, "requiere_llave": True}

    pozo = EfectosEntrada(cambia_hp=False, pierde_tiempo=True).a_dict()
    assert pozo == {"cambia_hp": False, "pierde_tiempo": True}

    biblioteca = EfectosEntrada(cambia_hp=False, revela_peligro=True).a_dict()
    assert biblioteca == {"cambia_hp": False, "revela_peligro": True}


def test_efectos_entrada_false_no_colapsa_a_ausente() -> None:
    """`False` explícito sobrevive; `None` se omite (nunca `null`)."""
    solo_false = EfectosEntrada(cambia_hp=False)
    assert EfectosEntrada(cambia_hp=None).model_dump()["cambia_hp"] is None
    assert solo_false.a_dict() == {"cambia_hp": False}
    assert "cambia_hp" not in EfectosEntrada().a_dict()


# -- Riesgos / opciones / iluminación -----------------------------------------


def test_riesgos_preserva_orden_texto_cardinalidad() -> None:
    riesgos = ["El sonido puede propagarse.", "La luz podría delatar presencia."]
    escena = _escena(riesgos=riesgos)
    assert escena.riesgos == riesgos


def test_opciones_sugeridas_no_es_acceso() -> None:
    """Las opciones son presentación; no crean aristas ni accesos."""
    opciones = ["Inspeccionar el sótano.", "Escuchar si hay algo."]
    escena = _escena(opciones_sugeridas=opciones)
    assert escena.opciones_sugeridas == opciones
    assert escena.accesos == []


def test_iluminacion_none_no_es_oscuridad() -> None:
    """`None` = NOT SPECIFIED BY SCRIPT, nunca una oscuridad/brillo inferidos."""
    assert _escena().iluminacion is None
    con_luz = _escena(iluminacion=Iluminacion(nivel="oscuridad"))
    assert con_luz.iluminacion is not None
    assert con_luz.iluminacion.nivel == "oscuridad"


# -- Alias global vs local -----------------------------------------------------


def test_aliases_destino_global_persistido() -> None:
    aliases = {"puerta": "pasillo_humedo", "luz": "pasillo_humedo"}
    guion = _guion(aliases_destino=aliases)
    assert guion.aliases_destino == aliases
    vuelta = GuionAventura.model_validate(guion.model_dump(mode="json"))
    assert vuelta.aliases_destino == aliases


def test_alias_local_vive_en_acceso_no_sustituye_al_global() -> None:
    acceso = Acceso(
        id="acc:puerta",
        nombre="Puerta",
        tipo=TipoAcceso.PUERTA,
        destino_escena_id="pasillo_humedo",
        alias=["la puerta pesada"],
    )
    assert acceso.alias == ["la puerta pesada"]
    assert not hasattr(acceso, "aliases_destino")


# -- Visibilidad (G7) ----------------------------------------------------------


def test_visibilidad() -> None:
    """Vocabulario cerrado; `OCULTO` existe y no hay `revelar_requisito` en R2 (LOW-1)."""
    assert {v.value for v in Visibilidad} == {"jugador", "oculto", "dm"}
    assert _escena().visibilidad is Visibilidad.JUGADOR
    assert NpcGuion(id="npj:x", nombre="X").visibilidad is Visibilidad.DM
    assert Final(id="fin:x", titulo="T", descripcion="D").visibilidad is Visibilidad.DM

    for modelo in (Escena, Acceso, ObjetoEscena, NpcGuion, Encuentro, Tesoro, Final):
        assert "revelar_requisito" not in modelo.model_fields


def test_visibilidad_invalida_rechazada() -> None:
    with pytest.raises(ValidationError):
        _escena(visibilidad="invisible")


# -- NPC / encounter / treasure sin mecánica -----------------------------------


def test_npc_encuentro_tesoro_sin_mecanica() -> None:
    """Sin stats/economía; `extra="forbid"` bloquea campos de R4."""
    with pytest.raises(ValidationError):
        NpcGuion(id="npj:x", nombre="X", hp=10)
    with pytest.raises(ValidationError):
        Encuentro(id="enc:x", descripcion="d", xp=50)
    with pytest.raises(ValidationError):
        Tesoro(id="tes:x", nombre="X", oro=100)


# -- Guarda de writer productivo (R2-A4 / G20) ---------------------------------


def test_writer_guard_sin_writer_productivo() -> None:
    """R2-A4: en el árbol solo existe **un** escritor crudo de guion, y está auditado.

    W0 asertaba que no hubiera ninguno; W1 añade `escribir_guion_por_texto` en el dueño
    (`estado/gestor.py`) como escritor crudo **auditado** (permiso de owner registrado en
    `tests/test_auditoria_rutas_mutacion.py`). La guarda pasa a fijar el conjunto exacto: un
    segundo escritor de guion, o un `guardar_guion*`/`save_guion*`/`actualizar_guion*`, es
    rojo. R2-A4 sigue: no hay writer productivo con evento (la autoría es R5).
    """
    encontrados: set[tuple[str, str]] = set()
    for archivo in sorted(SRC.rglob("*.py")):
        if "__pycache__" in archivo.parts:
            continue
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and _ESCRITOR_GUION.match(
                nodo.name
            ):
                encontrados.add((str(archivo.relative_to(SRC)), nodo.name))
    assert encontrados == _ESCRITORES_GUION_AUTORIZADOS, (
        f"escritores de guion fuera del permiso de W1 (R2-A4): {sorted(encontrados)}"
    )


def test_guion_py_no_usa_primitivos_de_escritura() -> None:
    """El módulo de esquema no llama a los primitivos atómicos (no escribe ficheros)."""
    arbol = ast.parse(GUION_PY.read_text(encoding="utf-8"), filename=str(GUION_PY))
    prohibidos = {"_escribir_json_atomico", "_escribir_lista_atomico"}
    usados = {
        nodo.id for nodo in ast.walk(arbol) if isinstance(nodo, ast.Name) and nodo.id in prohibidos
    }
    assert usados == set()
