"""Servicio puro de creación de personaje (R3 W4).

A partir de `EleccionesPersonaje` y el catálogo H2 congelado, este módulo valida las
selecciones, calcula los valores iniciales respaldados por fuente (R3-A6) y construye una
`Ficha` candidata en memoria. Es **determinista y read-only**: no escribe `Ficha`, no toca
estado, no emite eventos, no hace COMMIT y no registra tools. W5 expone la lectura y W6 la
creación efectiva; aquí no se persiste nada.

Frontera R3/R4. Solo la aritmética mínima de nivel 1 que el plan autoriza: `hp_max =
dado_golpe + mod(constitucion)`, `ca = ca_base_equipo + contribución de Destreza + escudo`
y `bonificador_competencia = 2`. No hay competencias, hechizos, daño, economía ni
progresión; no se generaliza un motor de equipo (R4-04) ni un motor de reglas (R4).

Armadura pesada (cierre de la LOW R3-W2). En la codificación de W2 `tope_destreza == 0`
significa «armadura pesada, sin Destreza». La contribución debe ser `0` para modificadores
positivo, cero **y negativo** (la cota de malla da CA 16 con Des 8, no 15). Para el resto
de topes (`2` medio, `10` sin tope en el dominio R3) se aplica `min(mod, tope)`: recorta
solo el lado positivo y deja pasar el negativo. No es un motor de tipos de armadura.
"""

from __future__ import annotations

from dataclasses import dataclass

from dm_agent.esquemas.catalogo import Catalogo, EntradaClase, ItemEquipoInicial
from dm_agent.esquemas.ficha import (
    Atributos,
    Ficha,
    ObjetoInventario,
    ProcedenciaMecanica,
    ProcedenciaValor,
)
from dm_agent.esquemas.personaje import BorradorPersonaje, EleccionesPersonaje
from dm_agent.personaje.catalogo import obtener_clase, obtener_especie, obtener_trasfondo
from dm_agent.personaje.identidad import (
    generar_personaje_id,
    validar_identidad_canonica,
    validar_personaje_id,
)

#: Métodos de procedencia (F-10): describen la fórmula aplicada, sin DSL ni valores.
_METODO_HP = "dado_golpe + mod(constitucion)"
_METODO_CA = "ca_base_equipo + min(mod(destreza), tope_destreza) + escudo"
_METODO_CA_PESADA = "ca_base_equipo + escudo (armadura pesada: destreza ignorada)"
_METODO_BONIFICADOR = "nivel 1 = 2"


class ErrorCreacion(Exception):
    """Las elecciones no permiten construir una `Ficha` válida. Lleva `errores`."""

    def __init__(self, errores: list[str]) -> None:
        self.errores = list(errores)
        super().__init__("; ".join(self.errores))


@dataclass(frozen=True)
class ValoresIniciales:
    """Valores mecánicos iniciales de nivel 1 con su procedencia (R3-A6)."""

    hp_max: int
    ca: int
    bonificador_competencia: int
    procedencia: ProcedenciaMecanica


def _modificador(valor: int) -> int:
    """Modificador de característica: `(valor - 10) // 2` (misma semántica SRD que el
    resto del repo). Se mantiene local para no acoplar el dominio de personaje a las
    tools de exploración; es la aritmética mínima de creación, no un motor de reglas."""
    return (valor - 10) // 2


def _contribucion_destreza(mod_destreza: int, tope_destreza: int) -> int:
    """Contribución de Destreza a la CA bajo la codificación de W2 (ver módulo).

    `tope_destreza == 0` (armadura pesada) devuelve `0` aunque el modificador sea
    negativo. En cualquier otro caso devuelve `min(mod, tope)`: recorta solo el lado
    positivo y conserva el negativo.
    """
    if tope_destreza == 0:
        return 0
    return min(mod_destreza, tope_destreza)


def _buscar_por_id(entradas: list, id_valor: str | None):
    """Devuelve la entrada con ese id de la lista, o `None` si falta o no existe."""
    if id_valor is None:
        return None
    for entrada in entradas:
        if entrada.id == id_valor:
            return entrada
    return None


def _exigir_seleccion(valor: str | None, campo: str) -> str:
    """Estrecha una selección ya validada a `str` para el loader.

    `validar_elecciones` garantiza que no es `None`; esto solo hace explícito el tipo y
    falla con error tipado si se llamara fuera de ese contrato.
    """
    if valor is None:
        raise ErrorCreacion([f"falta {campo}"])
    return valor


def _firma_equipo(items: list[ItemEquipoInicial]) -> dict[str, tuple[str, int, bool]] | None:
    """Firma del paquete por `objeto_id`: `(nombre, cantidad, equipado)`.

    Devuelve `None` si hay `objeto_id` repetidos: una lista con duplicados no es un paquete
    determinista y no puede coincidir con el catálogo.
    """
    firma: dict[str, tuple[str, int, bool]] = {}
    for item in items:
        if item.objeto_id in firma:
            return None
        firma[item.objeto_id] = (item.nombre, item.cantidad, item.equipado)
    return firma


def _equipo_coincide_paquete(
    equipo: list[ItemEquipoInicial], paquete: list[ItemEquipoInicial]
) -> bool:
    """¿`equipo` es exactamente el paquete determinista de la clase?

    La comparación es por `objeto_id` (independiente del orden) e incluye nombre, cantidad
    y `equipado`. Un subconjunto, un item ajeno, un duplicado o cualquier manipulación de
    cantidad/equipado deja de coincidir.
    """
    firma_equipo = _firma_equipo(equipo)
    firma_paquete = _firma_equipo(paquete)
    return firma_equipo is not None and firma_equipo == firma_paquete


def validar_elecciones(elecciones: EleccionesPersonaje, catalogo: Catalogo) -> list[str]:
    """Problemas de las elecciones contra el catálogo, en orden determinista.

    Cubre selecciones ausentes o desconocidas (`clase_id`/`especie_id`/`trasfondo_id`),
    nivel fuera del alcance de R3 y `objeto_id` de equipo que no pertenece al paquete de
    la clase. No valida atributos: eso es forma de `EleccionesPersonaje`/`Atributos`.
    """
    errores: list[str] = []

    clase = _buscar_por_id(catalogo.clases, elecciones.clase_id)
    if elecciones.clase_id is None:
        errores.append("falta clase_id")
    elif clase is None:
        errores.append(f"clase_id desconocida: {elecciones.clase_id!r}")

    if elecciones.especie_id is None:
        errores.append("falta especie_id")
    elif _buscar_por_id(catalogo.especies, elecciones.especie_id) is None:
        errores.append(f"especie_id desconocida: {elecciones.especie_id!r}")

    if elecciones.trasfondo_id is None:
        errores.append("falta trasfondo_id")
    elif _buscar_por_id(catalogo.trasfondos, elecciones.trasfondo_id) is None:
        errores.append(f"trasfondo_id desconocido: {elecciones.trasfondo_id!r}")

    if elecciones.nivel != 1:
        errores.append(f"nivel no soportado por R3: {elecciones.nivel!r} (solo 1)")

    if (
        clase is not None
        and elecciones.equipo_inicial is not None
        and not _equipo_coincide_paquete(
            elecciones.equipo_inicial, clase.paquete_creacion.equipo_inicial
        )
    ):
        errores.append(
            f"equipo_inicial no coincide con el paquete determinista de {clase.id!r}: "
            "se exige el paquete exacto del catálogo (ids, nombre, cantidad y equipado)"
        )

    return errores


def construir_borrador(elecciones: EleccionesPersonaje, catalogo: Catalogo) -> BorradorPersonaje:
    """Completa un borrador con las sugerencias del catálogo y reporta lo que falta.

    Cuando las selecciones son válidas, rellena `atributos` con
    `paquete_creacion.sugerencia_atributos` (si no viene) y fija `equipo_inicial` al
    paquete determinista de la clase. Un `equipo_inicial` explícito solo es válido si
    coincide **exactamente** con ese paquete (ya verificado por `validar_elecciones`);
    nunca se acepta un subconjunto ni se ignora una diferencia. No muta `elecciones`.
    """
    faltantes = validar_elecciones(elecciones, catalogo)
    if faltantes:
        return BorradorPersonaje(elecciones=elecciones, faltantes=faltantes, valido=False)

    clase = obtener_clase(catalogo, _exigir_seleccion(elecciones.clase_id, "clase_id"))
    atributos = (
        elecciones.atributos
        if elecciones.atributos is not None
        else clase.paquete_creacion.sugerencia_atributos
    )
    efectivas = elecciones.model_copy(
        update={
            "atributos": atributos,
            "equipo_inicial": list(clase.paquete_creacion.equipo_inicial),
        }
    )
    return BorradorPersonaje(elecciones=efectivas, faltantes=[], valido=True)


def calcular_valores_iniciales(
    clase: EntradaClase, atributos: Atributos, *, fuente: str
) -> ValoresIniciales:
    """Calcula `hp_max`, `ca` y `bonificador_competencia` con procedencia (R3-A6).

    `hp_max = dado_golpe + mod(constitucion)`; `ca = ca_base_equipo + contribución de
    Destreza + escudo`; `bonificador_competencia = 2` a nivel 1. `fuente` es la identidad
    de la fuente del catálogo (`Catalogo.fuente.sistema`).
    """
    paquete = clase.paquete_creacion
    mod_constitucion = _modificador(atributos.constitucion)
    mod_destreza = _modificador(atributos.destreza)
    hp_max = clase.dado_golpe + mod_constitucion
    contribucion = _contribucion_destreza(mod_destreza, paquete.tope_destreza)
    ca = paquete.ca_base_equipo + contribucion + paquete.escudo

    metodo_ca = _METODO_CA_PESADA if paquete.tope_destreza == 0 else _METODO_CA
    procedencia = ProcedenciaMecanica(
        fuente=fuente,
        hp_max=ProcedenciaValor(fuente=fuente, metodo=_METODO_HP),
        ca=ProcedenciaValor(fuente=fuente, metodo=metodo_ca),
        bonificador_competencia=ProcedenciaValor(fuente=fuente, metodo=_METODO_BONIFICADOR),
    )
    return ValoresIniciales(
        hp_max=hp_max,
        ca=ca,
        bonificador_competencia=2,
        procedencia=procedencia,
    )


def resolver_personaje_id(elecciones: EleccionesPersonaje) -> str:
    """Candidato de `personaje_id` no persistente (F-7).

    Si viene explícito, lo valida; si no, lo deriva del nombre. **No** comprueba colisión
    ni reserva el id: eso pertenece al ciclo de creación efectiva (W6).
    """
    if elecciones.personaje_id is not None:
        return validar_personaje_id(elecciones.personaje_id)
    return generar_personaje_id(elecciones.nombre)


def _inventario_del_paquete(clase: EntradaClase) -> list[ObjetoInventario]:
    """Inventario inicial: **siempre** el paquete determinista de la clase.

    Es la misma fuente que alimenta la CA (`ca_base_equipo`/`tope_destreza`/`escudo`), de
    modo que inventario y CA describen el mismo equipo por construcción. Un `equipo_inicial`
    explícito ya se validó como paquete exacto, así que no cambia el resultado.
    """
    return [
        ObjetoInventario(
            id=item.objeto_id,
            nombre=item.nombre,
            cantidad=item.cantidad,
            equipado=item.equipado,
        )
        for item in clase.paquete_creacion.equipo_inicial
    ]


def construir_ficha(elecciones: EleccionesPersonaje, catalogo: Catalogo) -> Ficha:
    """Construye la `Ficha` candidata canónica de W4 (sin persistir).

    Valida las elecciones, resuelve clase/especie/trasfondo del catálogo, calcula los
    valores iniciales con procedencia, proyecta el display desde el catálogo y verifica la
    identidad con el validador compartido de W3.

    Raises:
        ErrorCreacion: si las elecciones no son válidas o la identidad canónica no casa.
    """
    errores = validar_elecciones(elecciones, catalogo)
    if errores:
        raise ErrorCreacion(errores)

    clase = obtener_clase(catalogo, _exigir_seleccion(elecciones.clase_id, "clase_id"))
    especie = obtener_especie(catalogo, _exigir_seleccion(elecciones.especie_id, "especie_id"))
    trasfondo = obtener_trasfondo(
        catalogo, _exigir_seleccion(elecciones.trasfondo_id, "trasfondo_id")
    )
    atributos = (
        elecciones.atributos
        if elecciones.atributos is not None
        else clase.paquete_creacion.sugerencia_atributos
    )
    valores = calcular_valores_iniciales(clase, atributos, fuente=catalogo.fuente.sistema)

    ficha = Ficha(
        id=resolver_personaje_id(elecciones),
        nombre=elecciones.nombre,
        clase=clase.nombre,
        nivel=elecciones.nivel,
        raza=especie.nombre,
        trasfondo=trasfondo.nombre,
        atributos=atributos,
        hp_max=valores.hp_max,
        hp_actual=valores.hp_max,
        ca=valores.ca,
        bonificador_competencia=valores.bonificador_competencia,
        inventario=_inventario_del_paquete(clase),
        historia=elecciones.historia,
        clase_id=clase.id,
        especie_id=especie.id,
        trasfondo_id=trasfondo.id,
        procedencia=valores.procedencia,
    )

    errores_identidad = validar_identidad_canonica(ficha, catalogo)
    if errores_identidad:
        raise ErrorCreacion(errores_identidad)
    return ficha
