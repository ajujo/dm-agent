"""Guion señuelo para la matriz anti-spoiler de R2 W4.

Cada marcador es una cadena única e inequívoca (byte-a-byte). El guion tiene dos
capítulos, escenas dentro y después de la actual, NPCs/objetos/accesos con las tres
visibilidades y un tesoro/final/hito fuera de alcance. Es **test-only**: no es una
fixture de producto.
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
    Visibilidad,
)

# -- Marcadores únicos ---------------------------------------------------------

ACTUAL = "escena_actual"
ACTUAL_JUGADOR = "CANARIO_ESCENA_ACTUAL_JUGADOR"
ACTUAL_RIESGO = "CANARIO_RIESGO_ACTUAL"
ACTUAL_OPCION = "CANARIO_OPCION_ACTUAL"
OBJ_JUGADOR = "CANARIO_OBJETO_ACTUAL_JUGADOR"
OBJ_DM = "CANARIO_OBJETO_ACTUAL_DM"
OBJ_OCULTO = "CANARIO_OBJETO_ACTUAL_OCULTO"
#: Referencias anidadas que deben quedar fuera de `ContextoDM` (W4-M01).
NESTED_HIDDEN_OBJ_ID = "obj:hidden_nested"
NESTED_HIDDEN_OBJ = "CANARIO_OBJ_NESTED_OCULTO"
NESTED_DM_OBJ_ID = "obj:dm_nested"
NESTED_DM_OBJ = "CANARIO_OBJ_NESTED_DM"
NESTED_HIDDEN_NPC_ID = "npj:hidden_nested"
NESTED_HIDDEN_NPC = "CANARIO_NPC_NESTED_OCULTO"
NESTED_HIDDEN_NPC_SECRET = "CANARIO_SECRETO_NPC_NESTED"
ACC_JUGADOR = "CANARIO_ACCESO_ACTUAL_JUGADOR"
ACC_OCULTO = "CANARIO_ACCESO_ACTUAL_OCULTO"
NPC_JUGADOR = "CANARIO_NPC_ACTUAL_JUGADOR"
NPC_JUGADOR_SECRETO = "CANARIO_SECRETO_NPC_JUGADOR"
NPC_DM = "CANARIO_NPC_ACTUAL_DM"
NPC_DM_SECRETO = "CANARIO_SECRETO_DM_ACTUAL"
NPC_OCULTO = "CANARIO_NPC_ACTUAL_OCULTO"
ENCUENTRO = "CANARIO_ENCUENTRO_ACTUAL"
TESORO = "CANARIO_TESORO_ACTUAL"
ALIAS_LOCAL = "CANARIO_ALIAS_LOCAL"

FUTURO_MISMO_CAP = "CANARIO_ESCENA_POSTERIOR_CAP_UNO"
CAPITULO_FUTURO_TITULO = "CANARIO_CAPITULO_FUTURO_TITULO"
CAPITULO_FUTURO_RESUMEN = "CANARIO_CAPITULO_FUTURO_RESUMEN"
ESCENA_FUTURA = "CANARIO_ESCENA_FUTURA"
NPC_FUTURO = "CANARIO_NPC_FUTURO"
TESORO_FUTURO = "CANARIO_TESORO_FUTURO"
FINAL = "CANARIO_FINAL"
HITO = "CANARIO_HITO"

#: Todos los marcadores prohibidos en las superficies acotadas (futuro/OCULTO/fuera de alcance).
PROHIBIDOS = (
    FUTURO_MISMO_CAP,
    CAPITULO_FUTURO_TITULO,
    CAPITULO_FUTURO_RESUMEN,
    ESCENA_FUTURA,
    NPC_FUTURO,
    TESORO_FUTURO,
    FINAL,
    HITO,
    OBJ_OCULTO,
    ACC_OCULTO,
    NPC_OCULTO,
    NESTED_HIDDEN_OBJ,
    NESTED_HIDDEN_NPC,
    NESTED_HIDDEN_NPC_SECRET,
)

#: Refs anidadas que nunca deben aparecer en las superficies acotadas (W4-M01).
NESTED_HIDDEN_REFS = (NESTED_HIDDEN_OBJ_ID, NESTED_HIDDEN_NPC_ID)

#: Marcadores que el DM sí debe ver en la escena actual.
DM_VISIBLES = (NPC_DM, NPC_DM_SECRETO, NPC_JUGADOR_SECRETO, OBJ_DM, ENCUENTRO, TESORO)

#: Marcadores que el jugador sí debe ver en la escena actual.
JUGADOR_VISIBLES = (
    ACTUAL_JUGADOR,
    ACTUAL_RIESGO,
    ACTUAL_OPCION,
    OBJ_JUGADOR,
    ACC_JUGADOR,
    NPC_JUGADOR,
)


#: Ids de escenas futuras que no deben nombrarse como destino en alcance acotado.
ESCENA_FUTURA_ID = "escena_futura"
FUTURO_MISMO_CAP_ID = "escena_futura_mismo_cap"


def guion_senuelo() -> GuionAventura:
    """Construye el guion señuelo con dos capítulos y tres visibilidades."""
    actual = Escena(
        id=ACTUAL,
        titulo="Escena actual",
        orden=0,
        descripcion=f"Descripción de la escena actual: {ACTUAL_JUGADOR}.",
        riesgos=[ACTUAL_RIESGO],
        opciones_sugeridas=[ACTUAL_OPCION],
        objetos=[
            ObjetoEscena(id="obj:jugador", nombre=OBJ_JUGADOR, visibilidad=Visibilidad.JUGADOR),
            ObjetoEscena(id="obj:dm", nombre=OBJ_DM, visibilidad=Visibilidad.DM),
            ObjetoEscena(id="obj:oculto", nombre=OBJ_OCULTO, visibilidad=Visibilidad.OCULTO),
            ObjetoEscena(
                id=NESTED_HIDDEN_OBJ_ID,
                nombre=NESTED_HIDDEN_OBJ,
                visibilidad=Visibilidad.OCULTO,
            ),
            ObjetoEscena(id=NESTED_DM_OBJ_ID, nombre=NESTED_DM_OBJ, visibilidad=Visibilidad.DM),
        ],
        accesos=[
            Acceso(
                id="acc:jugador",
                nombre=ACC_JUGADOR,
                tipo=TipoAcceso.PUERTA,
                destino_escena_id="escena_futura_mismo_cap",
                visibilidad=Visibilidad.JUGADOR,
                alias=[ALIAS_LOCAL],
                cerradura={
                    "estado_inicial": "cerrada",
                    "requisito": Requisito(tipo=TipoRequisito.OBJETO, ref=NESTED_HIDDEN_OBJ_ID),
                },
            ),
            Acceso(
                id="acc:req_oculto",
                nombre="Acceso con requisito OCULTO",
                tipo=TipoAcceso.ARCO,
                destino_escena_id=None,
                visibilidad=Visibilidad.JUGADOR,
                requisito=Requisito(tipo=TipoRequisito.OBJETO, ref=NESTED_HIDDEN_OBJ_ID),
            ),
            Acceso(
                id="acc:oculto",
                nombre=ACC_OCULTO,
                tipo=TipoAcceso.PASAJE,
                destino_escena_id=ESCENA_FUTURA_ID,
                visibilidad=Visibilidad.OCULTO,
            ),
        ],
        npcs=["npj:jugador", "npj:dm", "npj:oculto"],
        encuentro_id="enc:actual",
        tesoros=["tes:actual"],
    )
    futura_mismo_cap = Escena(
        id=FUTURO_MISMO_CAP_ID,
        titulo="Futura mismo capítulo",
        orden=1,
        descripcion=f"Descripción futura en el mismo capítulo: {FUTURO_MISMO_CAP}.",
    )
    futura = Escena(
        id=ESCENA_FUTURA_ID,
        titulo="Escena futura",
        orden=0,
        descripcion=f"Descripción de capítulo futuro: {ESCENA_FUTURA}.",
        npcs=["npj:futuro"],
        tesoros=["tes:tesoro_futuro"],
    )
    return GuionAventura(
        aventura_id="av_decoy",
        campaña_id="campana_demo",
        titulo="Señuelo anti-spoiler",
        capitulo_inicial_id="cap:uno",
        flags_declaradas=["flag:fin"],
        aliases_destino={ALIAS_LOCAL: ACTUAL},
        capitulos=[
            Capitulo(
                id="cap:uno",
                titulo="Uno",
                orden=0,
                resumen="Capítulo uno.",
                escenas=[actual, futura_mismo_cap],
            ),
            Capitulo(
                id="cap:dos",
                titulo=CAPITULO_FUTURO_TITULO,
                orden=1,
                resumen=CAPITULO_FUTURO_RESUMEN,
                escenas=[futura],
            ),
        ],
        npcs=[
            NpcGuion(
                id="npj:jugador",
                nombre=NPC_JUGADOR,
                visibilidad=Visibilidad.JUGADOR,
                secreto=NPC_JUGADOR_SECRETO,
            ),
            NpcGuion(
                id="npj:dm",
                nombre=NPC_DM,
                visibilidad=Visibilidad.DM,
                secreto=NPC_DM_SECRETO,
            ),
            NpcGuion(
                id="npj:oculto",
                nombre=NPC_OCULTO,
                visibilidad=Visibilidad.OCULTO,
                secreto="CANARIO_SECRETO_OCULTO",
            ),
            NpcGuion(
                id=NESTED_HIDDEN_NPC_ID,
                nombre=NESTED_HIDDEN_NPC,
                visibilidad=Visibilidad.OCULTO,
                secreto=NESTED_HIDDEN_NPC_SECRET,
            ),
            NpcGuion(
                id="npj:futuro",
                nombre=NPC_FUTURO,
                visibilidad=Visibilidad.DM,
                secreto="CANARIO_SECRETO_FUTURO",
            ),
        ],
        encuentros=[
            Encuentro(
                id="enc:actual",
                descripcion=ENCUENTRO,
                visibilidad=Visibilidad.DM,
                enemigos=[NESTED_HIDDEN_NPC_ID, "npj:dm"],
            ),
        ],
        tesoros=[
            Tesoro(
                id="tes:actual",
                nombre=TESORO,
                visibilidad=Visibilidad.DM,
                objetos=[NESTED_HIDDEN_OBJ_ID, NESTED_DM_OBJ_ID],
            ),
            Tesoro(
                id="tes:tesoro_futuro",
                nombre=TESORO_FUTURO,
                visibilidad=Visibilidad.DM,
            ),
        ],
        timeline=[Hito(id="hit:uno", orden=0, tipo="hito", descripcion=HITO)],
        finales=[
            Final(
                id="fin:uno",
                titulo=FINAL,
                descripcion=FINAL,
                condicion=Requisito(tipo=TipoRequisito.FLAG, ref="flag:fin"),
            )
        ],
    )


def escena(guion: GuionAventura, escena_id: str) -> Escena:
    for capitulo in guion.capitulos:
        for e in capitulo.escenas:
            if e.id == escena_id:
                return e
    raise AssertionError(f"escena no encontrada: {escena_id}")
