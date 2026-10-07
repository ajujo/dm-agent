"""R3 W4 — servicio puro de creación de personaje (borrador, valores iniciales, Ficha).

W4 es dominio puro: determinista, read-only, sin escritura de `Ficha`, sin eventos, sin
COMMIT y sin tools. Construye un candidato en memoria a partir de `EleccionesPersonaje` y
el catálogo H2 congelado. W5 registra las tools read-only y W6 persiste; aquí no se toca
ninguna de las dos superficies.
"""

from __future__ import annotations

import inspect

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.catalogo import Catalogo
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.personaje import BorradorPersonaje, EleccionesPersonaje
from dm_agent.personaje.catalogo import cargar_catalogo, obtener_clase
from dm_agent.personaje.creacion import (
    ErrorCreacion,
    ValoresIniciales,
    calcular_valores_iniciales,
    construir_borrador,
    construir_ficha,
    validar_elecciones,
)
from dm_agent.personaje.identidad import (
    NombreNoDerivable,
    PersonajeIdInvalido,
    generar_personaje_id,
    validar_identidad_canonica,
    validar_personaje_id,
)

CAMP = "campana_demo"


# -- helpers ------------------------------------------------------------------- #


def _catalogo() -> Catalogo:
    return cargar_catalogo()


def _elecciones(**overrides):
    base = {
        "campaña_id": CAMP,
        "nombre": "Thalindra",
        "clase_id": "fighter",
        "especie_id": "human",
        "trasfondo_id": "soldier",
    }
    base.update(overrides)
    return EleccionesPersonaje(**base)


def _elecciones_dict(**overrides):
    base = {
        "campaña_id": CAMP,
        "nombre": "Thalindra",
        "clase_id": "fighter",
        "especie_id": "human",
        "trasfondo_id": "soldier",
    }
    base.update(overrides)
    return base


def _paquete(clase_id: str):
    """Copia del paquete determinista de una clase (autoridad del catálogo)."""
    return list(obtener_clase(_catalogo(), clase_id).paquete_creacion.equipo_inicial)


# -- personaje_id (F-7): slug determinista ------------------------------------- #


def test_generar_personaje_id_normaliza_diacriticos_y_simbolos():
    assert generar_personaje_id("Thalindra D'Élite") == "thalindra_d_elite"


def test_generar_personaje_id_colapsa_y_recorta():
    assert generar_personaje_id("  ¡A--B__C!  ") == "a_b_c"


def test_generar_personaje_id_es_determinista():
    assert generar_personaje_id("Kaelen") == generar_personaje_id("Kaelen") == "kaelen"


def test_generar_personaje_id_vacio_no_derivable():
    with pytest.raises(NombreNoDerivable):
        generar_personaje_id("!!!")


def test_validar_personaje_id_acepta_slug():
    assert validar_personaje_id("pj_kaelen_1") == "pj_kaelen_1"


def test_validar_personaje_id_rechaza_mayusculas_y_largos():
    with pytest.raises(PersonajeIdInvalido):
        validar_personaje_id("Kaelen")
    with pytest.raises(PersonajeIdInvalido):
        validar_personaje_id("a" * 65)


# -- borrador: quick vs full --------------------------------------------------- #


def test_borrador_incompleto_lista_faltantes():
    borrador = construir_borrador(_elecciones(clase_id=None), _catalogo())
    assert isinstance(borrador, BorradorPersonaje)
    assert borrador.valido is False
    assert any("clase_id" in f for f in borrador.faltantes)


def test_borrador_completo_es_valido():
    borrador = construir_borrador(_elecciones(), _catalogo())
    assert borrador.valido is True
    assert borrador.faltantes == []


def test_borrador_quick_usa_sugerencia_de_atributos_del_catalogo():
    borrador = construir_borrador(_elecciones(), _catalogo())
    sugerida = obtener_clase(_catalogo(), "fighter").paquete_creacion.sugerencia_atributos
    assert borrador.elecciones.atributos == sugerida


def test_borrador_quick_usa_paquete_de_equipo_del_catalogo():
    borrador = construir_borrador(_elecciones(), _catalogo())
    esperado = [
        i.objeto_id for i in obtener_clase(_catalogo(), "fighter").paquete_creacion.equipo_inicial
    ]
    assert [i.objeto_id for i in borrador.elecciones.equipo_inicial] == esperado


def test_borrador_quick_es_determinista():
    a = construir_borrador(_elecciones(), _catalogo())
    b = construir_borrador(_elecciones(), _catalogo())
    assert a.elecciones.atributos == b.elecciones.atributos
    assert a.elecciones.equipo_inicial == b.elecciones.equipo_inicial


def test_borrador_full_acepta_atributos_distintos_a_la_sugerencia():
    """El flujo completo no queda restringido por la sugerencia del flujo rápido."""
    manuales = {
        "fuerza": 10,
        "destreza": 10,
        "constitucion": 10,
        "inteligencia": 10,
        "sabiduria": 10,
        "carisma": 10,
    }
    borrador = construir_borrador(_elecciones(atributos=manuales), _catalogo())
    assert borrador.valido is True
    assert borrador.elecciones.atributos.fuerza == 10
    assert borrador.elecciones.atributos.fuerza != 15  # no es la sugerencia de fighter


def test_borrador_no_muta_las_elecciones_de_entrada():
    original = _elecciones()
    antes = original.model_dump()
    construir_borrador(original, _catalogo())
    assert original.model_dump() == antes


# -- validar_elecciones -------------------------------------------------------- #


def test_validar_elecciones_ok():
    assert validar_elecciones(_elecciones(), _catalogo()) == []


def test_validar_elecciones_clase_desconocida():
    errores = validar_elecciones(_elecciones(clase_id="paladin"), _catalogo())
    assert any("clase_id desconocida" in e for e in errores)


def test_validar_elecciones_especie_desconocida():
    errores = validar_elecciones(_elecciones(especie_id="orco"), _catalogo())
    assert any("especie_id desconocida" in e for e in errores)


def test_validar_elecciones_trasfondo_desconocido():
    errores = validar_elecciones(_elecciones(trasfondo_id="noble"), _catalogo())
    assert any("trasfondo_id desconocido" in e for e in errores)


def test_validar_elecciones_nivel_no_soportado():
    errores = validar_elecciones(_elecciones(nivel=2), _catalogo())
    assert any("nivel" in e for e in errores)


def test_validar_elecciones_item_ajeno_falla():
    equipo = [{"objeto_id": "hacha_berserker", "nombre": "Hacha", "cantidad": 1}]
    errores = validar_elecciones(_elecciones(equipo_inicial=equipo), _catalogo())
    assert any("no coincide con el paquete" in e for e in errores)


def test_validar_elecciones_subconjunto_falla():
    """F1: un subconjunto del paquete deja de ser un equipo coherente con la CA."""
    equipo = [
        {"objeto_id": "cota_de_malla", "nombre": "Cota de malla", "cantidad": 1, "equipado": True}
    ]
    assert validar_elecciones(_elecciones(equipo_inicial=equipo), _catalogo())


def test_validar_elecciones_equipo_vacio_falla():
    assert validar_elecciones(_elecciones(equipo_inicial=[]), _catalogo())


def test_validar_elecciones_paquete_exacto_ok():
    assert validar_elecciones(_elecciones(equipo_inicial=_paquete("fighter")), _catalogo()) == []


def test_validar_elecciones_equipado_alterado_falla():
    equipo = [i.model_copy(update={"equipado": not i.equipado}) for i in _paquete("fighter")]
    assert validar_elecciones(_elecciones(equipo_inicial=equipo), _catalogo())


def test_validar_elecciones_duplicados_falla():
    paquete = _paquete("fighter")
    equipo = [paquete[0], paquete[0], *paquete[1:]]
    assert validar_elecciones(_elecciones(equipo_inicial=equipo), _catalogo())


# -- calcular_valores_iniciales ------------------------------------------------ #


def test_hp_max_es_dado_golpe_mas_mod_constitucion():
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "wizard")
    atributos = clase.paquete_creacion.sugerencia_atributos
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
    esperado = clase.dado_golpe + (atributos.constitucion - 10) // 2
    assert valores.hp_max == esperado


def test_bonificador_competencia_es_dos_a_nivel_uno():
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "fighter")
    valores = calcular_valores_iniciales(
        clase, clase.paquete_creacion.sugerencia_atributos, fuente=catalogo.fuente.sistema
    )
    assert valores.bonificador_competencia == 2


def test_ca_heavy_armor_ignora_destreza_negativa():
    """Cierra la LOW R3-W2: cota de malla (tope 0) no depende de Des negativa."""
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "fighter")
    atributos = clase.paquete_creacion.sugerencia_atributos.model_copy(update={"destreza": 8})
    assert (atributos.destreza - 10) // 2 == -1
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
    assert valores.ca == 16


def test_ca_heavy_armor_ignora_destreza_positiva():
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "fighter")
    atributos = clase.paquete_creacion.sugerencia_atributos.model_copy(update={"destreza": 20})
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
    assert valores.ca == 16


def test_ca_medium_armor_aplica_destreza_negativa():
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "cleric")
    atributos = clase.paquete_creacion.sugerencia_atributos.model_copy(update={"destreza": 8})
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
    assert valores.ca == 14  # 13 + (-1) + 2


def test_ca_medium_armor_recorta_solo_el_lado_positivo():
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "cleric")
    atributos = clase.paquete_creacion.sugerencia_atributos.model_copy(update={"destreza": 20})
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
    assert valores.ca == 17  # 13 + min(+5, 2) + 2


def test_ca_uncapped_aplica_destreza_negativa():
    catalogo = _catalogo()
    for clase_id, esperado in (("wizard", 9), ("rogue", 10)):
        clase = obtener_clase(catalogo, clase_id)
        atributos = clase.paquete_creacion.sugerencia_atributos.model_copy(update={"destreza": 8})
        valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
        assert valores.ca == esperado


def test_procedencia_trazable_a_srd_y_corresponde_al_valor():
    catalogo = _catalogo()
    clase = obtener_clase(catalogo, "fighter")
    atributos = clase.paquete_creacion.sugerencia_atributos
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)
    proc = valores.procedencia
    assert isinstance(valores, ValoresIniciales)
    assert proc.fuente == "srd_5.2.1"
    assert proc.hp_max.fuente == "srd_5.2.1"
    assert "dado_golpe" in proc.hp_max.metodo and "constitucion" in proc.hp_max.metodo
    assert "ca_base_equipo" in proc.ca.metodo and "destreza" in proc.ca.metodo
    assert "nivel" in proc.bonificador_competencia.metodo
    # correspondencia explícita con el valor resultante
    assert valores.hp_max == clase.dado_golpe + (atributos.constitucion - 10) // 2
    assert valores.bonificador_competencia == 2


# -- construir_ficha ----------------------------------------------------------- #


def test_construir_ficha_marcial_es_coherente():
    catalogo = _catalogo()
    elecciones = _elecciones()
    ficha = construir_ficha(elecciones, catalogo)
    clase = obtener_clase(catalogo, "fighter")
    assert isinstance(ficha, Ficha)
    assert ficha.id == "thalindra"
    assert ficha.clase_id == "fighter" and ficha.clase == "Guerrero"
    assert ficha.especie_id == "human" and ficha.raza == "Humano"
    assert ficha.trasfondo_id == "soldier" and ficha.trasfondo == "Soldado"
    assert ficha.nivel == 1
    assert ficha.hp_max == clase.dado_golpe + (ficha.atributos.constitucion - 10) // 2
    assert ficha.hp_actual == ficha.hp_max
    assert ficha.ca == 16
    assert ficha.bonificador_competencia == 2
    assert validar_identidad_canonica(ficha, catalogo) == []


def test_construir_ficha_inventario_desde_catalogo():
    catalogo = _catalogo()
    ficha = construir_ficha(_elecciones(), catalogo)
    esperado = obtener_clase(catalogo, "fighter").paquete_creacion.equipo_inicial
    assert [i.id for i in ficha.inventario] == [i.objeto_id for i in esperado]
    assert [i.cantidad for i in ficha.inventario] == [i.cantidad for i in esperado]


def test_construir_ficha_paquete_exacto_mantiene_inventario_y_ca():
    catalogo = _catalogo()
    ficha = construir_ficha(_elecciones(equipo_inicial=_paquete("fighter")), catalogo)
    paquete = _paquete("fighter")
    assert [i.id for i in ficha.inventario] == [i.objeto_id for i in paquete]
    assert ficha.ca == 16


def test_construir_ficha_rechaza_equipo_vacio():
    with pytest.raises(ErrorCreacion):
        construir_ficha(_elecciones(equipo_inicial=[]), _catalogo())


def test_construir_ficha_rechaza_equipo_sin_armadura():
    equipo = [i for i in _paquete("fighter") if i.objeto_id != "cota_de_malla"]
    with pytest.raises(ErrorCreacion):
        construir_ficha(_elecciones(equipo_inicial=equipo), _catalogo())


def test_construir_ficha_rechaza_cleric_sin_escudo():
    equipo = [i for i in _paquete("cleric") if i.objeto_id != "escudo"]
    with pytest.raises(ErrorCreacion):
        construir_ficha(_elecciones(clase_id="cleric", equipo_inicial=equipo), _catalogo())


def test_construir_ficha_rechaza_equipado_alterado():
    equipo = [i.model_copy(update={"equipado": not i.equipado}) for i in _paquete("fighter")]
    with pytest.raises(ErrorCreacion):
        construir_ficha(_elecciones(equipo_inicial=equipo), _catalogo())


def test_borrador_no_ofrece_equipo_incoherente():
    """No existe borrador válido con un equipo distinto del paquete determinista."""
    borrador = construir_borrador(_elecciones(equipo_inicial=[]), _catalogo())
    assert borrador.valido is False
    assert borrador.faltantes


def test_cleric_paquete_exacto_escudo_equipado():
    ficha = construir_ficha(_elecciones(clase_id="cleric"), _catalogo())
    escudo = next(item for item in ficha.inventario if item.id == "escudo")
    assert escudo.equipado is True
    assert ficha.ca == 14


def test_ca_e_inventario_describen_el_mismo_paquete():
    """Invariante F1: la CA y el inventario salen del mismo paquete determinista."""
    catalogo = _catalogo()
    for clase_id, ca_esperada in (("fighter", 16), ("cleric", 14), ("rogue", 13), ("wizard", 11)):
        ficha = construir_ficha(_elecciones(clase_id=clase_id), catalogo)
        paquete = _paquete(clase_id)
        assert [i.id for i in ficha.inventario] == [i.objeto_id for i in paquete]
        assert ficha.ca == ca_esperada
    with pytest.raises(ErrorCreacion):
        construir_ficha(_elecciones(equipo_inicial=[]), catalogo)


def test_construir_ficha_preserva_historia():
    ficha = construir_ficha(_elecciones(historia="Nacida en la frontera."), _catalogo())
    assert ficha.historia == "Nacida en la frontera."


def test_construir_ficha_usa_personaje_id_explicito():
    ficha = construir_ficha(_elecciones(personaje_id="pj_thalindra"), _catalogo())
    assert ficha.id == "pj_thalindra"


def test_construir_ficha_lanzador_es_identidad_sin_conjuros():
    catalogo = _catalogo()
    ficha = construir_ficha(
        _elecciones(clase_id="wizard", especie_id="elf", trasfondo_id="sage"), catalogo
    )
    assert ficha.clase_id == "wizard" and ficha.clase == "Mago"
    for campo in ("hechizos", "conjuros", "espacios_de_conjuro", "cantrips"):
        assert campo not in Ficha.model_fields
    assert obtener_clase(catalogo, "wizard").es_lanzador is True


def test_construir_ficha_no_declara_competencias():
    assert "competencias" not in Ficha.model_fields
    with pytest.raises(ValidationError):
        Ficha(
            id="x",
            nombre="X",
            clase="Guerrero",
            nivel=1,
            raza="Humano",
            atributos={
                "fuerza": 10,
                "destreza": 10,
                "constitucion": 10,
                "inteligencia": 10,
                "sabiduria": 10,
                "carisma": 10,
            },
            hp_max=10,
            hp_actual=10,
            ca=10,
            bonificador_competencia=2,
            competencias=["sigilo"],
        )


def test_construir_ficha_adjunta_procedencia_por_valor():
    catalogo = _catalogo()
    ficha = construir_ficha(_elecciones(), catalogo)
    proc = ficha.procedencia
    assert proc is not None
    assert proc.fuente == catalogo.fuente.sistema
    assert proc.hp_max.fuente == catalogo.fuente.sistema
    assert proc.ca.fuente == catalogo.fuente.sistema
    assert proc.bonificador_competencia.fuente == catalogo.fuente.sistema
    assert "dado_golpe" in proc.hp_max.metodo
    assert "ca_base_equipo" in proc.ca.metodo
    assert "nivel" in proc.bonificador_competencia.metodo
    clase = obtener_clase(catalogo, "fighter")
    assert ficha.hp_max == clase.dado_golpe + (ficha.atributos.constitucion - 10) // 2
    assert ficha.bonificador_competencia == 2


def test_construir_ficha_invalida_falla_determinista():
    with pytest.raises(ErrorCreacion) as exc:
        construir_ficha(_elecciones(clase_id="paladin"), _catalogo())
    assert any("clase_id desconocida" in e for e in exc.value.errores)


def test_construir_ficha_no_muta_las_elecciones_de_entrada():
    elecciones = _elecciones()
    antes = elecciones.model_dump()
    construir_ficha(elecciones, _catalogo())
    assert elecciones.model_dump() == antes


def test_creacion_no_usa_primitivos_de_escritura_ni_persistencia():
    """Guarda de pureza: el servicio W4 no escribe `Ficha` ni toca persistencia."""
    import dm_agent.personaje.creacion as modulo

    fuente = inspect.getsource(modulo)
    prohibidos = (
        "GestorEstado",
        "MutadorFicha",
        "GestorTransiciones",
        "guardar_ficha",
        "write_text",
        "write_bytes",
        "open(",
        "subprocess",
    )
    for token in prohibidos:
        assert token not in fuente, f"creacion.py no debe usar {token!r}"
