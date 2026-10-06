"""R2 W1 — validación estructural del guion (`validar_guion`).

`validar_guion` es pura, determinista y sin mutación: comprueba existencia/unicidad de IDs,
referencias, alcance, orden, conexiones y requisitos **estructuralmente** imposibles. No
evalúa gameplay (R4/R6): solo decide si una referencia puede existir en el script.

Cierra las porciones W1 de G1, G2, G3, G4, G15 y G16 (TEST-MAP-R2 §1).
"""

from __future__ import annotations

from dm_agent.esquemas.guion import (
    Acceso,
    Capitulo,
    Encuentro,
    Escena,
    Final,
    GuionAventura,
    Hito,
    NpcGuion,
    ObjetoEscena,
    Requisito,
    Tesoro,
    TipoAcceso,
    TipoRequisito,
)
from dm_agent.esquemas.guion_validacion import ErrorGuion, validar_guion


def _escena(id_: str, orden: int, **kw: object) -> Escena:
    datos: dict[str, object] = {
        "id": id_,
        "titulo": id_.replace("_", " ").title(),
        "orden": orden,
        "descripcion": f"Descripción de {id_}.",
    }
    datos.update(kw)
    return Escena(**datos)


def _guion(**kw: object) -> GuionAventura:
    """Guion mínimo **válido**: 2 escenas conectadas, referencias completas."""
    datos: dict[str, object] = {
        "aventura_id": "av-1",
        "campaña_id": "campana_demo",
        "titulo": "La cueva del cristal",
        "capitulo_inicial_id": "cap:uno",
        "flags_declaradas": ["escapo"],
        "capitulos": [
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="El principio.",
                escenas=[
                    _escena(
                        "sotano",
                        0,
                        objetos=[ObjetoEscena(id="obj:llave", nombre="Llave")],
                        accesos=[
                            Acceso(
                                id="acc:puerta",
                                nombre="Puerta pesada",
                                tipo=TipoAcceso.PUERTA,
                                destino_escena_id="pasillo_humedo",
                            )
                        ],
                        npcs=["npj:guardia"],
                        encuentro_id="enc:rats",
                        tesoros=["tes:cofre"],
                    ),
                    _escena("pasillo_humedo", 1),
                ],
            )
        ],
        "npcs": [NpcGuion(id="npj:guardia", nombre="Guardia")],
        "encuentros": [Encuentro(id="enc:rats", descripcion="Ratas")],
        "tesoros": [Tesoro(id="tes:cofre", nombre="Cofre", objetos=["obj:llave"])],
        "timeline": [Hito(id="hit:inicio", orden=0, tipo="inicio", referencia_id="sotano")],
        "finales": [
            Final(
                id="fin:escape",
                titulo="Escape",
                descripcion="Huyes.",
                condicion=Requisito(tipo=TipoRequisito.FLAG, ref="escapo"),
            )
        ],
    }
    datos.update(kw)
    return GuionAventura(**datos)


def _mensajes(errores: list[ErrorGuion]) -> str:
    return " | ".join(error.mensaje for error in errores)


# -- happy path / pureza -------------------------------------------------------


def test_guion_valido_sin_errores() -> None:
    assert validar_guion(_guion()) == []


def test_validar_guion_es_puro_y_determinista() -> None:
    guion = _guion()
    antes = guion.model_dump()
    primera = validar_guion(guion)
    segunda = validar_guion(guion)
    assert [e.mensaje for e in primera] == [e.mensaje for e in segunda]
    assert guion.model_dump() == antes


# -- G1/G3: referencias de acceso ---------------------------------------------


def test_accion_destino_desconocido_falla() -> None:
    """G1: un `Acceso` hacia una escena que no existe es un ID colgante."""
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos[0].destino_escena_id = "cripta_inexistente"
    errores = validar_guion(guion)
    assert errores
    assert "destino_escena_id" in _mensajes(errores)


def test_acceso_destino_inexistente() -> None:
    """G3: alias de ventana inexistente: el destino no resuelve a ninguna escena."""
    guion = _guion(
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="r",
                escenas=[
                    _escena(
                        "sotano",
                        0,
                        accesos=[
                            Acceso(
                                id="acc:ventana",
                                nombre="Ventana",
                                tipo=TipoAcceso.VENTANA,
                                destino_escena_id="jardin_inexistente",
                            )
                        ],
                    )
                ],
            )
        ]
    )
    errores = validar_guion(guion)
    assert "destino_escena_id" in _mensajes(errores)


# -- G2/G4: requisitos estructuralmente imposibles ----------------------------


def test_requisito_objeto_inexistente_falla() -> None:
    """G2: `Requisito(OBJETO)` sin objeto en el guion."""
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos[0].cerradura = None
    guion.capitulos[0].escenas[0].accesos[0].requisito = Requisito(
        tipo=TipoRequisito.OBJETO, ref="obj:inexistente"
    )
    errores = validar_guion(guion)
    assert "estructuralmente imposible" in _mensajes(errores)


def test_llave_inexistente_falla() -> None:
    """G4: la llave referenciada por una cerradura no existe como objeto."""
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos[0].requisito = Requisito(
        tipo=TipoRequisito.OBJETO, ref="obj:llave"
    )
    # `obj:llave` sí existe en el guion base: quitar el objeto lo vuelve imposible.
    guion.capitulos[0].escenas[0].objetos = []
    errores = validar_guion(guion)
    assert "obj:llave" in _mensajes(errores)


def test_requisito_flag_no_declarada_falla() -> None:
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos[0].requisito = Requisito(
        tipo=TipoRequisito.FLAG, ref="flag_no_declarada"
    )
    errores = validar_guion(guion)
    assert "flags_declaradas" in _mensajes(errores)


def test_requisito_escena_visitada_inexistente_falla() -> None:
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos[0].requisito = Requisito(
        tipo=TipoRequisito.ESCENA_VISITADA, ref="escena_inexistente"
    )
    errores = validar_guion(guion)
    assert "ESCENA_VISITADA" in _mensajes(errores)


# -- referencias colgantes de escena / tesoro / final -------------------------


def test_npcs_encuentro_tesoro_colgantes_fallan() -> None:
    guion = _guion()
    escena = guion.capitulos[0].escenas[0]
    escena.npcs = ["npj:fantasma"]
    escena.encuentro_id = "enc:fantasma"
    escena.tesoros = ["tes:fantasma"]
    mensajes = _mensajes(validar_guion(guion))
    assert "NPC inexistente" in mensajes
    assert "encuentro inexistente" in mensajes
    assert "tesoro inexistente" in mensajes


def test_tesoro_objeto_colgante_falla() -> None:
    guion = _guion()
    guion.tesoros[0].objetos = ["obj:fantasma"]
    assert "Tesoro.objetos" in _mensajes(validar_guion(guion))


def test_final_condicion_colgante_falla() -> None:
    guion = _guion()
    guion.finales[0].condicion = Requisito(tipo=TipoRequisito.OBJETO, ref="obj:fantasma")
    assert "estructuralmente imposible" in _mensajes(validar_guion(guion))


# -- G15: timeline -------------------------------------------------------------


def test_timeline_orden_y_refs() -> None:
    """G15: orden de hitos único y referencia estructural resoluble."""
    guion = _guion()
    guion.timeline = [
        Hito(id="hit:a", orden=0, tipo="inicio", referencia_id="sotano"),
        Hito(id="hit:b", orden=0, tipo="fin", referencia_id="escena_fantasma"),
    ]
    mensajes = _mensajes(validar_guion(guion))
    assert "hitos duplicado" in mensajes
    assert "referencia desconocida" in mensajes


# -- G16: conexiones / alcance -------------------------------------------------


def test_conexion_y_alcance() -> None:
    """G16: sin arista, la segunda escena es inalcanzable."""
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos = []
    assert "inalcanzable" in _mensajes(validar_guion(guion))


def test_escena_inalcanzable_falla() -> None:
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos = []
    guion.aliases_destino = {}
    errores = validar_guion(guion)
    assert [e for e in errores if "inalcanzable" in e.mensaje]


def test_alias_global_da_alcanzabilidad_legacy() -> None:
    """El índice global actúa de testigo de alcanzabilidad (fixture A)."""
    guion = _guion()
    guion.capitulos[0].escenas[0].accesos = []
    guion.aliases_destino = {"pasillo": "pasillo_humedo"}
    assert validar_guion(guion) == []


# -- duplicados / orden / capítulo inicial ------------------------------------


def test_escena_en_dos_capitulos_falla() -> None:
    guion = _guion(
        capitulos=[
            Capitulo(
                id="cap:uno", titulo="Uno", orden=0, resumen="r", escenas=[_escena("sotano", 0)]
            ),
            Capitulo(
                id="cap:dos", titulo="Dos", orden=1, resumen="r", escenas=[_escena("sotano", 0)]
            ),
        ],
        capitulo_inicial_id="cap:uno",
    )
    assert "duplicado" in _mensajes(validar_guion(guion))


def test_orden_duplicado_hueco_falla() -> None:
    guion = _guion(
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="r",
                escenas=[_escena("sotano", 0), _escena("pasillo_humedo", 0)],
            )
        ]
    )
    assert "orden" in _mensajes(validar_guion(guion))

    hueco = _guion(
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="r",
                escenas=[_escena("sotano", 0), _escena("pasillo_humedo", 3)],
            )
        ]
    )
    assert "contiguo" in _mensajes(validar_guion(hueco))


def test_id_duplicado_falla() -> None:
    guion = _guion()
    guion.npcs.append(NpcGuion(id="npj:guardia", nombre="Otro guardia"))
    assert "duplicado" in _mensajes(validar_guion(guion))


def test_capitulo_inicial_inexistente_falla() -> None:
    guion = _guion(capitulo_inicial_id="cap:inexistente")
    assert "capitulo_inicial_id" in _mensajes(validar_guion(guion))
