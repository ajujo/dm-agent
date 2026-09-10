"""Tabla de escritores de entidades narrativas, sin `getattr` dinámico (R0-03 B6).

`herramientas/entidades.py` escribía así:

    guardada = getattr(self.gestor, self._metodo_guardar)(campaña_id, entidad)

El nombre del método venía de un dict y se resolvía en tiempo de ejecución: ni el
type-checker ni un lector podían saber qué se estaba escribiendo, y un typo era un
`AttributeError` en medio de una mutación de estado. La sustituye una tabla
explícita `nombre lógico → (función de escritura, función de lectura)` con las
referencias resueltas al importar: renombrar un método del gestor rompe el import,
no la primera llamada en producción.

Por qué vive en `estado/`: el escritor lo invocan tres sitios —la tool, el camino
directo del adaptador y `GestorTransiciones` dentro de una transición— y estos no
deben conocerse entre sí. Centralizarlo aquí mantiene la tabla en un solo lugar y
el grafo de imports acíclico.

Las funciones de proyección (`proyeccion_de_lista`, `texto_lista_de`,
`escribir_lista_en`, `entidades_crudas_en`) existen para que el conmutador valide
y huella **exactamente** el fichero que el gestor va a escribir, sin copiar la
lógica de reemplazo por `id` ni la serialización: si las dos rutas divergieran, la
huella del pendiente nunca coincidiría con el disco y `reparar` descartaría
transiciones que sí se comitó.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, TypeVar, cast

from pydantic import ValidationError

# Los nombres de `estado/transicion.py` no pueden importarse de primer nivel: ese
# modulo importa a este en su cabecera y habria ciclo. Para el `cast` de
# `escritor_de` eso no basta, porque `cast(X, v)` **evalua** `X` en runtime incluso
# con `from __future__ import annotations`: lo que se importa bajo `TYPE_CHECKING` da
# NameError en la primera llamada. Lo que si funciona es el `Literal` del enum
# cerrado, que es el mismo tipo que el del diccionario y vive aqui.
if TYPE_CHECKING:  # pragma: no cover - solo tipos
    pass

from dm_agent.esquemas.entidades import (
    PNJ,
    EntidadBase,
    FrenteAbierto,
    Lugar,
    Objetivo,
    Pista,
)
from dm_agent.memoria.entidades import (
    _FICHERO_FRENTES,
    _FICHERO_LUGARES,
    _FICHERO_OBJETIVOS,
    _FICHERO_PISTAS,
    _FICHERO_PNJ,
    GestorEntidadesNarrativas,
    _escribir_lista_atomico,
    _ordenar,
    _texto_lista,
)

__all__ = [
    "ESCRITORES_ENTIDAD",
    "LECTORES_ENTIDAD",
    "ESQUEMAS_ENTIDAD",
    "FICHEROS_ENTIDAD",
    "METODO_DE_ESCRITOR",
    "ESCRITOR_DEL_METODO",
    "EscritorEntidad",
    "LectorEntidad",
    "NombreMetodo",
    "EscritorEntidadNoConocido",
    "TipoEntidadIncorrecto",
    "entidad_en_disk",
    "escritor_de",
    "guardar_en",
    "entidades_crudas_en",
    "escribir_lista_en",
    "lector_de",
    "pnj_desde_crudo",
    "proyeccion_de_lista",
    "proyector_de_entidades",
    "ruta_de_entidad",
    "texto_lista_de",
    "lista_de",
]

#: Nombres lógicos (ASCII) de cada tipo de entidad. Son los mismos tokens que ya
#: usan las tools (`guardar_pnj`, `listar_pnj`) sin el prefijo, para que el
#: cableado de `herramientas/entidades.py` sea mecánico.
EscritorEntidad = Literal["pnj", "lugar", "pista", "objetivo", "frente"]
LectorEntidad = Literal["pnj", "lugares", "pistas", "objetivos", "frentes"]

#: Nombres de metodo del gestor que el pendiente puede llegar a nombrar. Se declara
#: aqui (no se importa de `transicion`) por el ciclo de imports y porque `cast`
#: necesita el tipo como valor de runtime.
NombreMetodo = Literal[
    "guardar_pnj", "guardar_lugar", "guardar_pista", "guardar_objetivo", "guardar_frente"
]


#: `clave de dominio -> nombre del metodo del gestor`.
#
#: La clave es de dominio (`pnj`) y el valor es el identificador de Python
#: (`guardar_pnj`). Ese orden es el unico que tiene sentido: el valor es lo que
#: `getattr` va a buscar en el dueno del fichero, así que ahi la cadena es contrato; la
#: clave es lo que el llamador elige, así que ahi lo que elige el llamador es un TIPO
#: de entidad, no un nombre de metodo. Clavearla por `guardar_pnj` hacia leer una
#: tabla de dominio como un registro de metodos y invitaba a pasar el nombre equivocado
#: (`guardar` de `GestorCombateNarrativo`, por ejemplo).
#
#: Se deriva de `ESQUEMAS_ENTIDAD` y no se copia. Su inversa se deriva aqui mismo
#: (`ESCRITOR_DEL_METODO`) en vez de mantener una segunda tabla con la misma
#: correspondencia al otro lado del ciclo de imports, que es lo que habia antes: dos
#: literales de `guardar_pnj` en dos modulos que solo un test mantenía alineados.
METODO_DE_ESCRITOR: dict[EscritorEntidad, NombreMetodo] = {
    "pnj": "guardar_pnj",
    "lugar": "guardar_lugar",
    "pista": "guardar_pista",
    "objetivo": "guardar_objetivo",
    "frente": "guardar_frente",
}

#: `nombre del metodo -> clave de dominio`: la inversa, derivada. Es lo que indexa el
#: alias publico `GuardarEntidad` en `estado/transicion.py` y lo que permite que
#: `escritor_de`/`lector_de` acepten el nombre largo sin duplicar la correspondencia.
ESCRITOR_DEL_METODO: dict[NombreMetodo, EscritorEntidad] = {
    método: clave for clave, método in METODO_DE_ESCRITOR.items()
}

T = TypeVar("T")
#
#: Fichero de cada tipo. Los valores son los de las constantes del dueño del
#: fichero (`_FICHERO_PNJ`, …), no literales copiados: si el gestor cambia de
#: nombre de fichero, esta tabla lo sigue y la huella del conmutador no se queda
#: apuntando a un fichero viejo.
FICHEROS_ENTIDAD: dict[EscritorEntidad, str] = {
    "pnj": _FICHERO_PNJ,
    "lugar": _FICHERO_LUGARES,
    "pista": _FICHERO_PISTAS,
    "objetivo": _FICHERO_OBJETIVOS,
    "frente": _FICHERO_FRENTES,
}

#: `lector → fichero`: `listar_pnj` lee `pnj.json` pero `listar_lugares` lee
#: `lugares.json`; el singular/plural no se deduce, se declara.
_FICHERO_LECTOR: dict[LectorEntidad, str] = {
    "pnj": _FICHERO_PNJ,
    "lugares": _FICHERO_LUGARES,
    "pistas": _FICHERO_PISTAS,
    "objetivos": _FICHERO_OBJETIVOS,
    "frentes": _FICHERO_FRENTES,
}

#: `fichero → lector`: inversa de `_FICHERO_LECTOR`, declarada y no derivada por la
#: misma razon: `pnj.json` lo lee el lector `pnj` y `lugares.json` el lector `lugares`.
_FICHERO_A_LECTOR: dict[str, LectorEntidad] = {v: k for k, v in _FICHERO_LECTOR.items()}

#: Esquema por tipo, en el orden en que se prueban al decodificar una entidad
#: cruda (`pnj_desde_crudo`). Son los mismos subtipos que admite la tool, así que
#: un esquema nuevo hay que añadirlo aquí y en la tool.

# Las dos tablas de funciones (`LECTORES_ENTIDAD`, `ESCRITORES_ENTIDAD`) se indexan
#: con `str` y no con el `Literal`, a pesar de que `Literal` seria mas estrecho. Es
#: deliberado: quien indexa es `_verificado`, que comprueba la clave contra la tabla en
#: runtime y levanta `EscritorEntidadNoConocido` si no esta. Tipar la clave con
#: `Literal` cambiaria el contrato: el error de una clave mala pasaria de ser un
#: `EscritorEntidadNoConocido` persistido y visible a un `KeyError`... o directamente a
#: un fallo de mypy sobre un valor que en runtime sigue siendo un `str` leido de un
#: pendiente. La validacion de verdad es la de runtime, y el tipo no debe hacer creer
#: que la hace el chequeador estatico.
ESQUEMAS_ENTIDAD: dict[EscritorEntidad, type[EntidadBase]] = {
    "pnj": PNJ,
    "lugar": Lugar,
    "pista": Pista,
    "objetivo": Objetivo,
    "frente": FrenteAbierto,
}


#: Las dos tablas de funciones se tipan con `Callable[[GestorEntidadesNarrativas, str, ...], ...]`,
# la forma de un metodo **sin bindear** invocado con la instancia como primer
# argumento (`escritor(gestor, campana_id, entidad)`), que es como se indexan: por la
# clase (`GestorEntidadesNarrativas.guardar_pnj`) y no por un bound method.
#
# El retorno es `object` a proposito, y el coste de esa imprecision lo paga el lado
# del gestor: `guardar_*`/`listar_*` devuelven su subtipo preciso (`-> PNJ`,
# `-> list[Lugar]`) porque los consumen `memoria/contexto.py`, que lee `pnj.rol` y
# `lugar.tipo`. Reducirlos a `EntidadBase` para que la tabla fuera exacta habria roto
# esas lecturas (y mypy lo habria pillado). La precision se recupera en los dos
# unicos accesos, `lista_de` y `guardar_en`, cada uno detras de una comprobacion de
# runtime: `_verificado` para la clave y, en la escritura, `_verificado_tipo` contra
# el esquema del fichero de destino.
#
# El tercer parametro del tipo de `ESCRITORES_ENTIDAD` es `Any` y no `EntidadBase`,
# que es lo que "parece" correcto. No es una cesión de tipado sin mas: por
# contravariancia de argumentos un tipo de tabla que prometa aceptar *cualquier*
# `EntidadBase` solo puede cumplirse con metodos que acepten *cualquier*
# `EntidadBase`, y `guardar_pnj` solo admite un `PNJ`. Declarar `EntidadBase` habria
# obligado a re-anchorar los cinco metodos del gestor, que es justo lo que se nego
# arriba. El `Any` abre un agujero acotado, y el cerrado en runtime es el unico que
# vale aqui: `_verificado_tipo` rechaza un `Lugar` dirigido al escritor de `pnj` antes
# de invocar, y un test lo fija. Un `Protocol` con `__get__` no sirve: mypy lo trata
# como descriptor y luego declara la entrada "not callable".
LECTORES_ENTIDAD: dict[LectorEntidad, Callable[[GestorEntidadesNarrativas, str], object]] = {
    "pnj": GestorEntidadesNarrativas.listar_pnj,
    "lugares": GestorEntidadesNarrativas.listar_lugares,
    "pistas": GestorEntidadesNarrativas.listar_pistas,
    "objetivos": GestorEntidadesNarrativas.listar_objetivos,
    "frentes": GestorEntidadesNarrativas.listar_frentes,
}

#: Y cada nombre lógico de escritura, al suyo.
ESCRITORES_ENTIDAD: dict[
    EscritorEntidad, Callable[[GestorEntidadesNarrativas, str, Any], object]
] = {
    "pnj": GestorEntidadesNarrativas.guardar_pnj,
    "lugar": GestorEntidadesNarrativas.guardar_lugar,
    "pista": GestorEntidadesNarrativas.guardar_pista,
    "objetivo": GestorEntidadesNarrativas.guardar_objetivo,
    "frente": GestorEntidadesNarrativas.guardar_frente,
}


class EscritorEntidadNoConocido(KeyError):
    """Nombre lógico fuera de la tabla.

    `Literal` ya lo filtra para el type-checker; esto lo filtra en tiempo de
    ejecución para un dato que venga de fuera (un config, un JSON del LLM).
    """


class TipoEntidadIncorrecto(TypeError):
    """La entidad no corresponde al fichero de destino.

    Sería un `Lugar` escrito en `pistas.json`: el reemplazo por `id` mezclaría
    subtipos en un fichero que luego no decodifica, y el daño solo aparecería al
    leer. Se levanta antes de escribir.
    """


def _verificado(clave: str, tabla: dict, que: str) -> None:
    if clave not in tabla:
        raise EscritorEntidadNoConocido(
            f"{clave!r} no es un {que} de entidad conocido; válidos: {sorted(tabla)}"
        )


def _clave(clave: str, tabla: dict, que: str) -> Any:
    """Indexa una tabla de `Literal` con una clave ya verificada en runtime.

    Las claves de estas tablas son `Literal` cerrados, pero quien las indexa recibe un
    `str` que viene de un pendiente o de un argumento de la tool. La opcion era tipar
    los `dict` con clave `str` y perder la lista de valores posibles, o mantener el
    `Literal` y convertir aqui, despues de `_verificado`, el `str` ya comprobado en la
    clave estrecha. Se eligio lo segundo: la tabla sigue diciendo cudles son los
    nombres validos, y el unico punto que necesita confiar en el tipo es esta linea,
    detras de la comprobacion que si rechaza una clave desconocida.
    """
    _verificado(clave, tabla, que)
    return cast(Any, clave)


def ruta_de_entidad(gestor: GestorEntidadesNarrativas, campaña_id: str, escritor: str) -> Path:
    """Ruta del fichero de un tipo de entidad, sin recomponer el camino a mano.

    Se pide al dueño del fichero (`GestorEntidadesNarrativas._ruta`), que es quien
    sabe dónde vive: así el conmutador huella exactamente el fichero que el gestor
    va a escribir, no una ruta reconstruida por separado.
    """
    _verificado(escritor, FICHEROS_ENTIDAD, "escritor")
    return (
        gestor.ruta_entidades(campaña_id)
        / FICHEROS_ENTIDAD[_clave(escritor, FICHEROS_ENTIDAD, "escritor")]
    )


def _verificado_tipo(escritor: str, entidad: EntidadBase) -> None:
    """El esquema declarado debe coincidir con el fichero de destino.

    Es la comprobación de runtime que justifica el `Any` del tipo de
    `ESCRITORES_ENTIDAD`: sin ella, mandar un `Lugar` al escritor de `pnj` se
    colaria y escribiria una lista mixta en `pistas.json`... perdón, en `pnj.json`.
    """
    _verificado(escritor, ESQUEMAS_ENTIDAD, "escritor")
    esquema = ESQUEMAS_ENTIDAD[_clave(escritor, ESQUEMAS_ENTIDAD, "escritor")]
    if not isinstance(entidad, esquema):
        raise TipoEntidadIncorrecto(
            f"{type(entidad).__name__} no puede guardarse en "
            f"{FICHEROS_ENTIDAD[_clave(escritor, FICHEROS_ENTIDAD, 'escritor')]!r}: "
            f"la tabla de entidades exige {esquema.__name__}"
        )


def escritor_de(nombre: str) -> EscritorEntidad:
    """Clave de escritura para un nombre de entidad: clave de dominio o nombre de método.

    Acepta las dos formas que circulan hoy y las unifica:

    * la clave de dominio (`pnj`), la que eligen los llamadores de `guardar_entidad`
      y la que indexa la tabla de ficheros del dueño;
    * el nombre del método del gestor (`guardar_pnj`), resuelto con `ESCRITOR_DEL_METODO`.

    Falla con `EscritorEntidadNoConocido` si ninguna de las dos lo conoce, igual que el
    conmutador. El nombre largo se acepta porque sí aparece en texto legible —en el
    `motivo` del pendiente, en los mensajes de error y en los logs— y quien llega de un
    log tiene que poder pasar lo que leyó. No se expone solo esa forma porque
    `entidad_en_disk` y `lector_de` ya manejan claves de dominio: obligar a
    reconstruir `"guardar_" + clave` antes de preguntar pondría la derivación fuera de
    la tabla, que es el tipo de recorte que este módulo elimina.

    La pertenencia se comprueba antes de indexar porque las claves están declaradas
    como `Literal` y mypy rechaza que las indexe un `str`.
    """
    if nombre in ESCRITOR_DEL_METODO:
        return ESCRITOR_DEL_METODO[cast(NombreMetodo, nombre)]
    if nombre in METODO_DE_ESCRITOR:
        return cast(EscritorEntidad, nombre)
    raise EscritorEntidadNoConocido(
        f"{nombre!r} no es un escritor de entidad declarado: "
        f"{sorted(METODO_DE_ESCRITOR)} / {sorted(ESCRITOR_DEL_METODO)}"
    )


def lector_de(nombre: str) -> LectorEntidad:
    """Clave de lectura para un nombre de entidad: metodo, clave corta o escritor.

    Acepta los tres vocabularios que circulan hoy y los unifica aqui, que es el unico
    punto donde se comprueba la correspondencia:

    * la clave corta (`pnj`, `lugar`) — la usan `entidad_en_disk` y el conmutador,
      que saben a que fichero apuntan pero no a que metodo de lectura;
    * el nombre del metodo del gestor (`listar_pnj`, `listar_lugares`) — lo usa
      `herramientas/entidades.py`, que guarda el nombre del metodo en su constructor;
    * el nombre persistido por el pendiente (`guardar_pnj`) — por simetria.

    Derivar la clave recortando el prefijo seria gratis pero mentira: la
    correspondencia singular/plural no es una regla (`pnj` lee `pnj.json`, `lugar`
    escribe `lugares.json` y su lector es `lugares`), asi que cada forma se resuelve
    contra la tabla y un nombre desconocido falla con `EscritorEntidadNoConocido`.

    El orden importa: la clave de lector se prueba **primero** porque `pnj` es a la
    vez lector y escritor y coincide, mientras que `lugar` solo es escritor. Probar
    los escritores primero dejaba `lugar`/`pista`/`objetivo`/`frente` sin resolver.
    """
    if nombre in LECTORES_ENTIDAD:
        return cast(LectorEntidad, nombre)
    if nombre.startswith("listar_"):
        clave = nombre[len("listar_") :]
        if clave in LECTORES_ENTIDAD:
            return cast(LectorEntidad, clave)
    if nombre in FICHEROS_ENTIDAD or nombre.startswith("guardar_"):
        # `escritor_de` valida contra la tabla de `transicion` y devuelve la clave
        # corta; `_FICHERO_A_LECTOR` es la proyeccion inversa, declarada y no derivada.
        return _FICHERO_A_LECTOR[FICHEROS_ENTIDAD[escritor_de(nombre)]]
    raise EscritorEntidadNoConocido(
        f"{nombre!r} no es un lector de entidad declarado: {sorted(LECTORES_ENTIDAD)}"
    )


def lista_de(gestor: GestorEntidadesNarrativas, campaña_id: str, lector: str) -> list[EntidadBase]:
    """Lista tipada de un tipo de entidad (camino de lectura de las tools).

    El `cast` es el unico sitio donde se asume que la lista concreta que devuelve el
    metodo cabe en `list[EntidadBase]`; no se comprueba elemento por elemento porque
    el propio gestor valido cada entrada contra su esquema al escribirla.
    """
    _verificado(lector, LECTORES_ENTIDAD, "lector")
    leido = LECTORES_ENTIDAD[_clave(lector, LECTORES_ENTIDAD, "lector")](gestor, campaña_id)
    return cast(list[EntidadBase], leido)


def entidades_crudas_en(ruta: Path) -> list[dict]:
    """Lista cruda de un fichero de entidades (`[]` si aún no existe).

    El conmutador la necesita para proyectar la lista completa antes de escribirla;
    leerla aquí evita recomponer el `json.loads(read_text())` en dos sitios.
    """
    if not ruta.is_file():
        return []
    crudo = json.loads(ruta.read_text(encoding="utf-8"))
    return [item for item in crudo if isinstance(item, dict)]


def pnj_desde_crudo(crudo: dict) -> EntidadBase:
    """Decodifica una entidad cruda contra el primer esquema que la acepta.

    Un fichero de entidades guarda subtipos mezclados y `EntidadBase` es
    `extra="forbid"`, así que no hay un esquema único que la valide: se prueba cada
    subtipo y se conserva el objeto tipado, que es lo que necesita `_ordenar` (lee
    `importancia`/`nombre`) y la serialización. Ninguno acepta ⇒
    `ValidationError`: mejor reventar aquí que escribir una lista a medias.
    """
    ultimo: ValidationError | None = None
    for esquema in ESQUEMAS_ENTIDAD.values():
        try:
            return esquema.model_validate(crudo)
        except ValidationError as e:
            ultimo = e
    assert ultimo is not None  # ESQUEMAS_ENTIDAD no está vacío
    raise ultimo


def entidad_en_disk(
    gestor: GestorEntidadesNarrativas, campaña_id: str, escritor: str, entidad_id: str
) -> EntidadBase | None:
    """La entidad tal como está en disco, o `None` si no está.

    Lo que devuelve una escritura es la entidad persistida, no la candidata en
    memoria: si el reemplazo por `id` cambió algo (orden, valores por defecto),
    quien llama ve el resultado real. Es lo que hacen también los escritores de
    `GestorEstado` y `GestorCombateNarrativo`: recargar después de escribir.
    """
    for entidad in lista_de(gestor, campaña_id, lector_de(escritor)):
        if entidad.id == entidad_id:
            return entidad
    return None


def proyeccion_de_lista(
    modelos: Sequence[EntidadBase], entidad_nueva: EntidadBase
) -> list[EntidadBase]:
    """La lista que quedará en disco tras reemplazar por `id`, en el orden final.

    Misma operación que el guardado interno del gestor: quitar la entrada vieja con
    el mismo `id`, añadir la nueva, ordenar por importancia descendente y nombre.
    Se expone para que el conmutador valide y huella **esa** lista, byte a byte, y
    no una proyección aproximada que luego no coincida con lo escrito.
    """
    restantes = [e for e in modelos if e.id != entidad_nueva.id]
    restantes.append(entidad_nueva)
    return _ordenar(restantes)


def texto_lista_de(modelos: Sequence[EntidadBase]) -> str:
    """Texto exacto que se persiste para una lista de entidades.

    Delega en el serializador del dueño del fichero: validar, huellar y escribir
    tienen que usar el mismo texto o `reparar` descartaría transiciones sanas.
    """
    return _texto_lista(modelos)


def escribir_lista_en(ruta: Path, modelos: Sequence[EntidadBase]) -> None:
    """Escribe la lista de entidades de forma atómica (el primitivo del dueño)."""
    _escribir_lista_atomico(ruta, modelos)


def guardar_en(
    gestor: GestorEntidadesNarrativas,
    campaña_id: str,
    entidad: EntidadBase,
    escritor: str,
) -> EntidadBase:
    """Escribe `entidad` en el fichero del tipo `escritor`, validando el cruce antes.

    Unico sitio donde se invoca a un escritor de la tabla. `escritor` llega como `str`
    (la clave que persistio el pendiente, o la que deriva el nombre de la tool), por eso
    se verifican dos cosas en runtime antes de llamar: que la clave exista
    (`_verificado`) y que el subtipo de la entidad sea el que admite ese fichero
    (`_verificado_tipo`). Con las dos hechas, el `cast` del final no afirma nada que no
    se haya comprobado. Es la comprobacion que el `getattr` por nombre no hacia: con él,
    un `Lugar` enviado al escritor de `pnj` se colaba hasta el fichero.

    El orden de argumentos (objeto, destino) es el logico; `proyector_de_entidades`
    conserva el historico del conmutador y delega aqui.
    """
    _verificado(escritor, ESCRITORES_ENTIDAD, "escritor")
    _verificado_tipo(escritor, entidad)
    escritor_fn = ESCRITORES_ENTIDAD[_clave(escritor, ESCRITORES_ENTIDAD, "escritor")]
    return cast(EntidadBase, escritor_fn(gestor, campaña_id, entidad))


def proyector_de_entidades(
    gestor: GestorEntidadesNarrativas,
    escritor: str,
    entidad: EntidadBase,
    campaña_id: str,
) -> EntidadBase:
    """Escribe una entidad por el camino directo (sin transición).

    Reemplazo exacto del `getattr(self.gestor, metodo)(campaña_id, entidad)` de la
    tool: mismo método, mismos argumentos, mismo valor devuelto. Acepta la clave de
    dominio y el nombre del metodo (`guardar_pnj`) porque los dos circulan: la clave es
    lo que elige un llamador nuevo, el nombre del metodo es lo que sale en un log;
    `escritor_de` es quien unifica los dos, así que esta funcion no mantiene su propia
    lista de nombres validos. Se usa cuando no
    hay conmutador cableado (fixtures que solo levantan tools) y como paso de
    escritura del conmutador cuando la transición ya validó y huelló la proyección.

    Mantiene el orden de argumentos historico del conmutador (`escritor`, `entidad`,
    `campaña_id`) para no tocar su call site; la escritura real es `guardar_en`, que
    es quien verifica y castiga. El orden de `guardar_en` es el lógico (objeto,
    destino) y el de aqui es el heredado: la diferencia esta documentada en lugar de
    ser una trampa para quien lea solo una de las dos firmas.
    """
    return guardar_en(gestor, campaña_id, entidad, escritor_de(escritor))
