"""R3 W2 — contenido H2 del catálogo SRD 5.2.1 materializado.

Materializa el subconjunto integrado congelado (4 clases, 4 especies, 4 trasfondos) en
el formato físico aprobado por W1 (`clases.json`/`especies.json`/`trasfondos.json`) y
comprueba que el loader real lo carga como un único `Catalogo`.

Los asertos de datos mecánicos (dado de golpe, identidad de lanzador, paquete de
creación y sugerencia de atributos) fijan **valores exactos derivados de la fuente**
SRD 5.2.1, no meramente la forma: un valor válido por esquema pero factualmente
incorrecto tiene que tumbar el test. La trazabilidad campo a campo está en
`.scratch/r3-impl/w2/SOURCE-MAP.md`.
"""

from __future__ import annotations

from typing import Any

from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.personaje.catalogo import cargar_catalogo

CLASES_H2 = {"fighter", "rogue", "wizard", "cleric"}
ESPECIES_H2 = {"human", "dwarf", "elf", "halfling"}
TRASFONDOS_H2 = {"acolyte", "criminal", "sage", "soldier"}

#: `dado_golpe` = dado de puntos de golpe por nivel de la tabla de clase (SRD 5.2.1).
DADO_GOLPE = {"fighter": 10, "rogue": 8, "cleric": 8, "wizard": 6}

#: `es_lanzador` = la clase tiene el rasgo "Lanzamiento de conjuros" a nivel 1.
ES_LANZADOR = {"fighter": False, "rogue": False, "cleric": True, "wizard": True}

#: `(ca_base_equipo, tope_destreza, escudo)` de la armadura/escudo del paquete elegido.
#: `tope_destreza=10` codifica "sin tope" en el dominio R3 (Des ≤ 30 ⇒ mod ≤ +10).
#: Fuente: tabla de armaduras del SRD 5.2.1 (cuero 11+Des, camisa de malla 13+Des máx. 2,
#: cota de malla 16, escudo +2) y "sin armadura = 10 + mod Des".
PAQUETE_CA = {
    "fighter": (16, 0, 0),
    "rogue": (11, 10, 0),
    "cleric": (13, 2, 2),
    "wizard": (10, 10, 0),
}

#: Conjunto estándar por clase (SRD 5.2.1), orden `(Fue, Des, Con, Int, Sab, Car)`.
SUGERENCIA_ATRIBUTOS = {
    "fighter": (15, 14, 13, 8, 10, 12),
    "rogue": (12, 15, 13, 14, 10, 8),
    "cleric": (14, 8, 13, 10, 15, 12),
    "wizard": (8, 12, 13, 15, 14, 10),
}

#: Equipo inicial del paquete A de cada clase, como `(objeto_id, nombre, cantidad, equipado)`.
#: La moneda del paquete se omite: R3 no modela economía (R4-05).
EQUIPO = {
    "fighter": [
        ("cota_de_malla", "Cota de malla", 1, True),
        ("espadon", "Espadón", 1, False),
        ("mangual", "Mangual", 1, False),
        ("jabalina", "Jabalina", 8, False),
        ("paquete_explorador_mazmorras", "Paquete de explorador de mazmorras", 1, False),
    ],
    "rogue": [
        ("armadura_de_cuero", "Armadura de cuero", 1, True),
        ("daga", "Daga", 2, False),
        ("espada_corta", "Espada corta", 1, False),
        ("arco_corto", "Arco corto", 1, False),
        ("flecha", "Flecha", 20, False),
        ("aljaba", "Aljaba", 1, False),
        ("herramientas_de_ladron", "Herramientas de ladrón", 1, False),
        ("paquete_de_ladron", "Paquete de ladrón", 1, False),
    ],
    "cleric": [
        ("camisa_de_malla", "Camisa de malla", 1, True),
        ("escudo", "Escudo", 1, True),
        ("maza", "Maza", 1, False),
        ("paquete_de_sacerdote", "Paquete de sacerdote", 1, False),
        ("simbolo_sagrado", "Símbolo sagrado", 1, False),
    ],
    "wizard": [
        ("daga", "Daga", 2, False),
        ("canalizador_arcano_baston", "Canalizador arcano (bastón)", 1, False),
        ("libro_de_conjuros", "Libro de conjuros", 1, False),
        ("paquete_de_erudito", "Paquete de erudito", 1, False),
        ("tunica", "Túnica", 1, False),
    ],
}

#: Claves que delatarían mecánica de R4 colada en el contenido (competencias, hechizos,
#: progresión, economía). Se comprueban sobre las **claves** del JSON, no sobre la prosa.
_CLAVES_PROHIBIDAS = {
    "competencias",
    "competencia",
    "habilidades",
    "skills",
    "hechizos",
    "conjuros",
    "spells",
    "cantrips",
    "trucos",
    "slots",
    "espacios_conjuro",
    "progresion",
    "nivel_max",
    "niveles",
    "oro",
    "xp",
}


def _catalogo() -> Catalogo:
    return cargar_catalogo()


def _por_id(entradas: list[Any]) -> dict[str, Any]:
    return {str(e.id): e for e in entradas}


def _claves(arbol: Any) -> set[str]:
    """Todas las claves de un árbol JSON, recursivamente (listas y dicts)."""
    encontradas: set[str] = set()
    if isinstance(arbol, dict):
        for clave, valor in arbol.items():
            encontradas.add(str(clave))
            encontradas |= _claves(valor)
    elif isinstance(arbol, list):
        for item in arbol:
            encontradas |= _claves(item)
    return encontradas


# -- carga y fuente ----------------------------------------------------------- #


def test_catalogo_real_carga_como_un_catalogo() -> None:
    catalogo = _catalogo()
    assert isinstance(catalogo, Catalogo)
    assert catalogo.version_schema == 1


def test_fuente_exacta_a_nivel_de_catalogo() -> None:
    fuente = _catalogo().fuente
    assert fuente.sistema == "srd_5.2.1"
    assert fuente.version == "5.2.1"
    assert fuente.licencia == "CC-BY-4.0"
    assert fuente.atribucion.strip()
    assert fuente.idioma == "es"


# -- conjuntos exactos -------------------------------------------------------- #


def test_ids_exactos_de_clases_especies_y_trasfondos() -> None:
    catalogo = _catalogo()
    assert {c.id for c in catalogo.clases} == CLASES_H2
    assert {e.id for e in catalogo.especies} == ESPECIES_H2
    assert {t.id for t in catalogo.trasfondos} == TRASFONDOS_H2


def test_paladin_no_es_un_integrado_distribuido() -> None:
    catalogo = _catalogo()
    assert "paladin" not in {c.id for c in catalogo.clases}


# -- valores mecánicos respaldados por la fuente ------------------------------ #


def test_dado_golpe_source_backed() -> None:
    por_id = _por_id(_catalogo().clases)
    for clase_id, esperado in DADO_GOLPE.items():
        assert por_id[clase_id].dado_golpe == esperado


def test_identidad_de_lanzador_source_backed() -> None:
    por_id = _por_id(_catalogo().clases)
    for clase_id, esperado in ES_LANZADOR.items():
        assert por_id[clase_id].es_lanzador is esperado


def test_clase_lanzadora_no_materializa_conjuros() -> None:
    por_id = _por_id(_catalogo().clases)
    for clase_id in ("cleric", "wizard"):
        claves = _claves(por_id[clase_id].model_dump())
        assert not (claves & {"hechizos", "conjuros", "slots", "espacios_conjuro", "cantrips"})


def test_paquete_ca_source_backed() -> None:
    por_id = _por_id(_catalogo().clases)
    for clase_id, (base, tope, escudo) in PAQUETE_CA.items():
        paquete = por_id[clase_id].paquete_creacion
        assert (paquete.ca_base_equipo, paquete.tope_destreza, paquete.escudo) == (
            base,
            tope,
            escudo,
        )


def test_equipo_inicial_source_backed() -> None:
    por_id = _por_id(_catalogo().clases)
    for clase_id, esperado in EQUIPO.items():
        obtenido = [
            (i.objeto_id, i.nombre, i.cantidad, i.equipado)
            for i in por_id[clase_id].paquete_creacion.equipo_inicial
        ]
        assert obtenido == esperado


def test_objeto_id_unico_en_cada_paquete() -> None:
    for clase in _catalogo().clases:
        ids = [i.objeto_id for i in clase.paquete_creacion.equipo_inicial]
        assert len(ids) == len(set(ids))


def test_sugerencia_atributos_source_backed() -> None:
    por_id = _por_id(_catalogo().clases)
    for clase_id, esperado in SUGERENCIA_ATRIBUTOS.items():
        a = por_id[clase_id].paquete_creacion.sugerencia_atributos
        assert (
            a.fuerza,
            a.destreza,
            a.constitucion,
            a.inteligencia,
            a.sabiduria,
            a.carisma,
        ) == esperado


# -- higiene del catálogo ----------------------------------------------------- #


def test_entradas_sin_metadata_de_fuente() -> None:
    catalogo = _catalogo()
    for entrada in list(catalogo.clases) + list(catalogo.especies) + list(catalogo.trasfondos):
        assert "fuente" not in entrada.model_dump()


def test_sin_claves_de_mecanica_r4() -> None:
    claves = _claves(_catalogo().model_dump())
    assert not (claves & _CLAVES_PROHIBIDAS)


def test_descripciones_presentes_y_no_vacias() -> None:
    catalogo = _catalogo()
    for entrada in list(catalogo.clases) + list(catalogo.especies) + list(catalogo.trasfondos):
        assert entrada.descripcion.strip()


# -- determinismo ------------------------------------------------------------- #


def test_carga_determinista() -> None:
    primero = _catalogo().model_dump()
    segundo = _catalogo().model_dump()
    assert primero == segundo
    assert [c.id for c in _catalogo().clases] == [c.id for c in _catalogo().clases]
