"""Reglas puras de equipo: ataque canónico, CA, capacidad y comercio (DM-04).

Sin E/S, red, LLM ni mutación in-place: todas las funciones leen la ficha y
devuelven valores nuevos. El daño nunca se inventa: si falta en el inventario y
en el catálogo, se lanza ``ErrorReglasEquipo``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from dm_agent.esquemas.catalogo import EntradaObjeto
from dm_agent.esquemas.ficha import Ficha, ObjetoInventario
from dm_agent.reglas.habilidades import modificador_atributo

CAPACIDAD_MAX_OBJETOS = 20

_PATRON_DANO = re.compile(r"^(\d+d\d+)([+-]\d+)?$")


class ErrorReglasEquipo(Exception):
    """Error propio de las reglas de equipo, con código estable."""

    def __init__(self, codigo: str, detalle: str = "") -> None:
        self.codigo = codigo
        super().__init__(f"{codigo}: {detalle}" if detalle else codigo)


@dataclass(frozen=True, slots=True)
class FuenteAtaque:
    """Ataque derivado de un arma concreta (cierre de D-COMBATE-08)."""

    objeto_id: str
    nombre: str
    modificador_ataque: int
    dano: str
    tipo_dano: str
    atributo_usado: str
    competente: bool
    a_distancia: bool = False


@dataclass(frozen=True, slots=True)
class PerfilCompetenciaArma:
    """Competencia marcial de una clase para un arma concreta."""

    simple: bool
    marcial: bool
    armas: frozenset[str] = frozenset()


#: Armas marciales del catálogo SRD que usa el proyecto (ids locales).
ARMAS_MARCIALES: frozenset[str] = frozenset({"espadon", "mangual", "espada_corta"})

#: Perfil estático por clase SRD. Sin campo nuevo en ``Ficha``.
COMPETENCIA_ARMA_POR_CLASE: Mapping[str, PerfilCompetenciaArma] = MappingProxyType(
    {
        "fighter": PerfilCompetenciaArma(simple=True, marcial=True),
        "rogue": PerfilCompetenciaArma(
            simple=True,
            marcial=False,
            armas=frozenset({"espada_corta", "arco_corto", "daga"}),
        ),
        "cleric": PerfilCompetenciaArma(simple=True, marcial=False),
        "wizard": PerfilCompetenciaArma(simple=True, marcial=False),
    }
)


def _total_objetos(ficha: Ficha) -> int:
    return sum(item.cantidad for item in ficha.inventario)


def capacidad_disponible(ficha: Ficha) -> int:
    """Huecos de capacidad libres; nunca negativo."""
    return max(0, CAPACIDAD_MAX_OBJETOS - _total_objetos(ficha))


def puede_anadir(ficha: Ficha, cantidad: int) -> bool:
    """Indica si caben ``cantidad`` objetos más; cantidades negativas no."""
    if cantidad < 0:
        return False
    return capacidad_disponible(ficha) >= cantidad


def _id_local(valor: str) -> str:
    return valor.rsplit(":", 1)[-1].strip().lower()


def _clase_normalizada(ficha: Ficha) -> str:
    clase = ficha.clase_id or ficha.clase
    return clase.strip().lower()


def _entrada_catalogo(
    item: ObjetoInventario,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None,
) -> EntradaObjeto | None:
    if not catalogo_objetos:
        return None
    for clave in (item.catalogo_id, item.id):
        if not clave:
            continue
        if clave in catalogo_objetos:
            return catalogo_objetos[clave]
        local = _id_local(clave)
        if local in catalogo_objetos:
            return catalogo_objetos[local]
    local_item = _id_local(item.id)
    for clave, entrada in catalogo_objetos.items():
        if _id_local(clave) == local_item:
            return entrada
    return None


def _es_arma(item: ObjetoInventario) -> bool:
    return item.categoria == "arma" or item.dano is not None


def _es_marcial(item: ObjetoInventario, entrada: EntradaObjeto | None) -> bool:
    identificador = _id_local(item.catalogo_id or item.id)
    if identificador in ARMAS_MARCIALES:
        return True
    if entrada is not None and _id_local(entrada.id) in ARMAS_MARCIALES:
        return True
    propiedades = {propiedad.strip().lower() for propiedad in item.propiedades}
    return "marcial" in propiedades


def _es_competente(ficha: Ficha, item: ObjetoInventario, entrada: EntradaObjeto | None) -> bool:
    perfil = COMPETENCIA_ARMA_POR_CLASE.get(_clase_normalizada(ficha))
    if perfil is None:
        return False
    identificador = _id_local(item.catalogo_id or item.id)
    if identificador in perfil.armas:
        return True
    if _es_marcial(item, entrada):
        return perfil.marcial
    return perfil.simple


def _propiedades(item: ObjetoInventario, entrada: EntradaObjeto | None) -> set[str]:
    propiedades = item.propiedades or (entrada.propiedades if entrada else [])
    return {propiedad.strip().lower() for propiedad in propiedades}


def _expresion_dano(base: str, modificador: int) -> str:
    limpia = base.strip()
    if _PATRON_DANO.match(limpia) is None:
        raise ErrorReglasEquipo("DANO_INVALIDO", f"expresión de daño no soportada: {base!r}")
    if modificador == 0:
        return limpia
    return f"{limpia}{modificador:+d}"


def _arma_solicitada(
    ficha: Ficha,
    arma_id: str | None,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> ObjetoInventario:
    if arma_id is not None:
        buscado = _id_local(arma_id)
        for item in ficha.inventario:
            if buscado in {_id_local(item.id), _id_local(item.catalogo_id or "")}:
                return item
        raise ErrorReglasEquipo("ARMA_NO_ENCONTRADA", arma_id)
    for item in ficha.inventario:
        if not item.equipado:
            continue
        # Fichas antiguas guardan el arma solo con id y nombre: decide el catálogo.
        entrada = _entrada_catalogo(item, catalogo_objetos)
        if _es_arma(item) or (entrada is not None and entrada.categoria == "arma"):
            return item
    raise ErrorReglasEquipo("SIN_ARMA_EQUIPADA", "no hay arma equipada")


def resolver_fuente_ataque(
    ficha: Ficha,
    arma_id: str | None = None,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> FuenteAtaque:
    """Deriva ataque, daño y tipo de daño del arma indicada o equipada."""
    item = _arma_solicitada(ficha, arma_id, catalogo_objetos)
    entrada = _entrada_catalogo(item, catalogo_objetos)
    propiedades = _propiedades(item, entrada)

    atributo = "destreza" if {"sutil", "a_distancia"} & propiedades else "fuerza"
    dado = item.dano or (entrada.dano if entrada else None)
    tipo_dano = item.tipo_dano or (entrada.tipo_dano if entrada else None)
    if dado is None:
        raise ErrorReglasEquipo("SIN_DANO", f"el arma {item.id!r} no declara daño")
    if tipo_dano is None:
        raise ErrorReglasEquipo("SIN_TIPO_DANO", f"el arma {item.id!r} no declara tipo de daño")

    modificador = modificador_atributo(int(getattr(ficha.atributos, atributo)))
    competente = _es_competente(ficha, item, entrada)
    bono_competencia = int(ficha.bonificador_competencia) if competente else 0
    return FuenteAtaque(
        objeto_id=item.id,
        nombre=item.nombre,
        modificador_ataque=modificador + bono_competencia,
        dano=_expresion_dano(dado, modificador),
        tipo_dano=tipo_dano,
        atributo_usado=atributo,
        competente=competente,
        a_distancia="a_distancia" in propiedades,
    )


def _armadura_equipada(ficha: Ficha) -> ObjetoInventario | None:
    for item in ficha.inventario:
        if item.equipado and item.categoria == "armadura":
            return item
    return None


def _escudo_equipado(ficha: Ficha) -> ObjetoInventario | None:
    for item in ficha.inventario:
        if item.equipado and item.categoria == "escudo":
            return item
    return None


def calcular_ca_efectiva(
    ficha: Ficha,
    catalogo_objetos: Mapping[str, EntradaObjeto] | None = None,
) -> int:
    """CA efectiva con armadura, escudo y estilo de defensa equipados."""
    modificador_destreza = modificador_atributo(int(ficha.atributos.destreza))
    armadura = _armadura_equipada(ficha)
    if armadura is None:
        ca = 10 + modificador_destreza
    else:
        entrada_armadura = _entrada_catalogo(armadura, catalogo_objetos)
        ca_base = armadura.ca_base
        if ca_base is None and entrada_armadura is not None:
            ca_base = entrada_armadura.ca_base
        if ca_base is None:
            ca = 10 + modificador_destreza
        else:
            tope = armadura.tope_destreza
            if tope is None and entrada_armadura is not None:
                tope = entrada_armadura.tope_destreza
            contribucion = modificador_destreza if tope is None else min(modificador_destreza, tope)
            ca = ca_base + contribucion
            if "estilo_defensa" in ficha.rasgos:
                ca += 1

    escudo = _escudo_equipado(ficha)
    if escudo is not None:
        entrada_escudo = _entrada_catalogo(escudo, catalogo_objetos)
        bono = escudo.bono_ca
        if bono == 0 and entrada_escudo is not None:
            bono = entrada_escudo.bono_ca
        ca += bono
    return ca


def _item_de_compra(objeto: EntradaObjeto, cantidad: int) -> ObjetoInventario:
    return ObjetoInventario(
        id=objeto.id,
        nombre=objeto.nombre,
        cantidad=cantidad,
        descripcion=objeto.descripcion,
        categoria=objeto.categoria,
        dano=objeto.dano,
        tipo_dano=objeto.tipo_dano,
        propiedades=list(objeto.propiedades),
        ca_base=objeto.ca_base,
        tope_destreza=objeto.tope_destreza,
        bono_ca=objeto.bono_ca,
        valor_oro=objeto.valor_oro,
        catalogo_id=objeto.id,
    )


def calcular_compra(
    ficha: Ficha,
    objeto: EntradaObjeto,
    cantidad: int = 1,
) -> tuple[Ficha, int]:
    """Compra pura: devuelve ficha nueva y gasto total, sin mutar la original."""
    if cantidad < 1:
        raise ErrorReglasEquipo("CANTIDAD_INVALIDA", f"cantidad={cantidad}")
    gasto = objeto.valor_oro * cantidad
    if gasto > ficha.oro:
        raise ErrorReglasEquipo("ORO_INSUFICIENTE", f"cuesta {gasto} y hay {ficha.oro}")
    if not puede_anadir(ficha, cantidad):
        raise ErrorReglasEquipo(
            "CAPACIDAD_EXCEDIDA",
            f"capacidad disponible={capacidad_disponible(ficha)} y se piden {cantidad}",
        )

    inventario: list[ObjetoInventario] = []
    incrementado = False
    for item in ficha.inventario:
        if not incrementado and item.id == objeto.id:
            inventario.append(item.model_copy(update={"cantidad": item.cantidad + cantidad}))
            incrementado = True
        else:
            inventario.append(item)
    if not incrementado:
        inventario.append(_item_de_compra(objeto, cantidad))

    nueva = ficha.model_copy(update={"oro": ficha.oro - gasto, "inventario": inventario})
    return nueva, gasto


def calcular_venta(
    ficha: Ficha,
    objeto_id: str,
    cantidad: int = 1,
    ratio: float = 0.5,
) -> tuple[Ficha, int]:
    """Venta pura: valida stock y ratio, y devuelve ficha nueva e ingreso."""
    if cantidad < 1:
        raise ErrorReglasEquipo("CANTIDAD_INVALIDA", f"cantidad={cantidad}")
    if not 0 < ratio <= 1:
        raise ErrorReglasEquipo("RATIO_INVALIDO", f"ratio={ratio}")
    buscado = _id_local(objeto_id)
    indice = None
    for posicion, item in enumerate(ficha.inventario):
        if buscado in {_id_local(item.id), _id_local(item.catalogo_id or "")}:
            indice = posicion
            break
    if indice is None:
        raise ErrorReglasEquipo("OBJETO_NO_ENCONTRADO", objeto_id)
    item = ficha.inventario[indice]
    if item.cantidad < cantidad:
        raise ErrorReglasEquipo("STOCK_INSUFICIENTE", f"hay {item.cantidad} y se venden {cantidad}")
    ingreso = int(item.valor_oro * cantidad * ratio)

    inventario = list(ficha.inventario)
    restante = item.cantidad - cantidad
    if restante == 0:
        inventario.pop(indice)
    else:
        inventario[indice] = item.model_copy(update={"cantidad": restante})
    nueva = ficha.model_copy(update={"oro": ficha.oro + ingreso, "inventario": inventario})
    return nueva, ingreso
