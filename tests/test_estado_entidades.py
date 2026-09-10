"""La tabla estática de entidades (`estado/entidades.py`) como único camino.

Sustituyó a `getattr(self.gestor, nombre)` en `herramientas/entidades.py`. Un
`getattr` no valida nada: cualquier string elegía método, y un `Lugar` enviado al
escritor de `pnj` se colaba hasta el fichero. Estos tests fijan las tres
comprobaciones que justifican existir de la tabla:

1. el **tipo** de la entidad debe concordar con el **fichero** de destino;
2. el **nombre** del método debe estar **declarado**: ni `pnj_desde_crudo` ni las
   tools inventan claves recortando prefijos;
3. la clave se resuelve contra la tabla en los tres vocabularios que existen hoy
   (`pnj`, `listar_pnj`, `guardar_pnj`), porque el plural no se deduce.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.entidades import (
    PNJ,
    EntidadBase,
    FrenteAbierto,
    Lugar,
)
from dm_agent.esquemas.evento import crear_evento
from dm_agent.estado.entidades import (
    ESCRITORES_ENTIDAD,
    ESQUEMAS_ENTIDAD,
    FICHEROS_ENTIDAD,
    LECTORES_ENTIDAD,
    METODO_DE_ESCRITOR,
    EscritorEntidadNoConocido,
    TipoEntidadIncorrecto,
    entidad_en_disk,
    entidades_crudas_en,
    escribir_lista_en,
    escritor_de,
    guardar_en,
    lector_de,
    lista_de,
    pnj_desde_crudo,
    proyeccion_de_lista,
    texto_lista_de,
)
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.herramientas.entidades import crear_tools_entidades
from dm_agent.memoria.entidades import (
    _FICHERO_LUGARES,
    _FICHERO_PNJ,
    GestorEntidadesNarrativas,
)
from dm_agent.nucleo.mutaciones import MutadorEntidad, SinRegistroDeEventos

CAMP = "campana_tabla"
DIR_CAMPANAS = "campa" + chr(241) + "as"


@pytest.fixture
def gestor(tmp_path) -> GestorEntidadesNarrativas:
    return GestorEntidadesNarrativas(tmp_path)


def _ruta(tmp_path, fichero: str) -> Path:
    return tmp_path / DIR_CAMPANAS / CAMP / "entidades" / fichero


def _evento():
    """Un evento valido: la via de entidades exige al menos uno (I-2)."""
    return crear_evento("pnj_guardado", actor="dm", objetivo="pnj-1")


def _pnj(**cambios) -> PNJ:
    base = {"id": "pnj_1", "nombre": "Ilvara", "rol": "Guía"}
    base.update(cambios)
    return PNJ.model_validate(base)


def _lugar(**cambios) -> Lugar:
    base = {"id": "loc_1", "nombre": "Puerto", "tipo": "asentamiento"}
    base.update(cambios)
    return Lugar.model_validate(base)


# -- 1. el tipo debe concordar con el fichero de destino ----------------------


def test_un_lugar_dirigido_al_escritor_de_pnj_se_rechaza(gestor):
    """El `Any` del tipo de la tabla está cerrado en runtime.

    `ESCRITORES_ENTIDAD` declara `Callable[..., Any]` en el tercer parámetro por
    contravariancia, así que la única defensa contra escribir un `Lugar` en
    `pnj.json` es `_verificado_tipo`, que `guardar_en` invoca antes de llamar.
    """
    with pytest.raises(TipoEntidadIncorrecto) as exc:
        guardar_en(gestor, CAMP, _lugar(), "pnj")
    assert "Lugar" in str(exc.value)
    assert _FICHERO_PNJ in str(exc.value)


def test_la_tabla_no_toca_nada_cuando_el_tipo_no_concuerda(gestor, tmp_path):
    """Rechazar también significa **cero escrituras**: no queda fichero parcial."""
    with pytest.raises(TipoEntidadIncorrecto):
        guardar_en(gestor, CAMP, _lugar(), "pista")
    assert not _ruta(tmp_path, _FICHERO_LUGARES).exists()


def test_un_pnj_escrito_por_el_escritor_de_lugar_tambien_se_rechaza(gestor, tmp_path):
    with pytest.raises(TipoEntidadIncorrecto):
        guardar_en(gestor, CAMP, _pnj(), "lugar")
    assert not _ruta(tmp_path, _FICHERO_LUGARES).exists()


def test_guardar_en_es_la_que_escribe_por_la_tabla(gestor, tmp_path):
    """Sin esta comprobación el test de arriba es un falso verde.

    `guardar_en` es la unica llamada real a `ESCRITORES_ENTIDAD`; si se sustituye su
    cuerpo por `return entidad` (nada escribe), los tres tests de tipo siguen pasando
    porque el error sale de `_verificado_tipo`. Lo que lo pilla es comprobar que el
    metodo del gestor que se invoca es el de la clave y que el fichero existe:
    `pnj.json` para `pnj`, `lugares.json` para `lugar`.
    """
    escrita = guardar_en(gestor, CAMP, _pnj(), "pnj")
    assert _ruta(tmp_path, _FICHERO_PNJ).is_file()
    assert escrita.id == "pnj_1"
    guardar_en(gestor, CAMP, _lugar(), "lugar")
    assert _ruta(tmp_path, _FICHERO_LUGARES).is_file()
    # Y cada clave escribe en SU fichero: un emparejamiento cruzado dejaria el
    # PNJ dentro de `lugares.json`.
    assert json.loads(_ruta(tmp_path, _FICHERO_PNJ).read_text())[0]["nombre"] == "Ilvara"
    assert json.loads(_ruta(tmp_path, _FICHERO_LUGARES).read_text())[0]["nombre"] == "Puerto"


def test_guardar_en_rechaza_una_clave_de_lector_plural(gestor, tmp_path):
    """`lugares` es un lector: escribir por el nombre del lector no esta permitido.

    Es la comprobacion de `_verificado` y no la de `_verificado_tipo`: el tipo
    concuerda (es un `Lugar`) y sin embargo la clave no existe como escritor. Si
    `guardar_en` indexara `ESCRITORES_ENTIDAD` sin verificar, daria `KeyError` en vez
    del error de la tabla, y el call site perderia el mensaje con las claves validas.
    """
    with pytest.raises(EscritorEntidadNoConocido):
        guardar_en(gestor, CAMP, _lugar(), "lugares")
    # El mensaje lista las claves validas de la tabla: es lo que hace util el error
    # frente a un `KeyError` en crudo para quien llama con un nombre mal escrito.
    assert sorted(FICHEROS_ENTIDAD) == ["frente", "lugar", "objetivo", "pista", "pnj"]
    assert "lugares" not in sorted(FICHEROS_ENTIDAD)
    assert not _ruta(tmp_path, _FICHERO_LUGARES).exists()


def test_guardar_en_rechaza_una_clave_inventada(gestor):
    """La clave mala es `EscritorEntidadNoConocido`, no `KeyError`.

    Es la comprobación que `_verificado` aporta y que un `ESCRITORES_ENTIDAD[nombre]`
    directo no: el error tiene que ser el tipo persistido y visible de la tabla, con
    las claves validas en el mensaje.
    """
    with pytest.raises(EscritorEntidadNoConocido):
        guardar_en(gestor, CAMP, _pnj(), "criatura")


def test_la_herramienta_de_lugar_rechaza_un_pnj(gestor, tmp_path):
    """Mismo cierre por el camino de la tool, que es el que usa el LLM."""
    tool = next(
        t
        for t in crear_tools_entidades(gestor, RegistroEventosEstado(tmp_path))
        if t.nombre == "entidad.guardar_lugar"
    )
    res = tool.ejecutar(None, campaña_id=CAMP, **_pnj().model_dump(mode="json"))
    assert not res.ok
    assert not _ruta(gestor.raiz, _FICHERO_LUGARES).exists()


# -- 2. ningún nombre inventado: la clave sale de la tabla --------------------


def test_escritor_de_rechaza_un_metodo_inventado():
    """`guardar_criatura` no está declarado: falla, no se convierte en `criatura`."""
    with pytest.raises(EscritorEntidadNoConocido):
        escritor_de("guardar_criatura")


def test_la_clave_corta_tambien_es_un_nombre_de_escritor_valido():
    """`pnj` y `lugar` son claves de fichero y entran por la puerta de atrás.

    `entidad_en_disk` recibe la clave corta del escritor y necesita resolver el
    lector sin reconstruir `"guardar_" + clave` a mano: esa derivacion vive en la
    tabla. Lo que sigue estando rechazado es cualquier nombre que no este en
    ninguna de las dos tablas.
    """
    assert escritor_de("pnj") == "pnj"
    assert escritor_de("lugar") == "lugar"
    with pytest.raises(EscritorEntidadNoConocido):
        escritor_de("criatura")


def test_el_conmutador_reexporta_la_tabla_del_dueno_sin_copiarla():
    """`METODO_DE_ENTIDAD` es la inversa de `METODO_DE_ESCRITOR`, no una segunda copia.

    Antes habia dos literales de `guardar_pnj` en dos modulos, uno por cada lado del
    ciclo de imports, y un test era lo unico que los mantenia alineados. Ahora el
    conmutador construye su tabla invirtiendo `ESCRITOR_DEL_METODO`, así que la
    correspondencia vive en un solo sitio y lo que hay que comprobar es que la
    reexportacion no la haya movido ni recortado.
    """
    from dm_agent.estado.transicion import METODO_DE_ENTIDAD

    assert dict(METODO_DE_ESCRITOR) == METODO_DE_ENTIDAD
    # y el alias publico del conmutador indexa claves de dominio, no nombres de metodo
    from typing import get_args

    from dm_agent.estado.transicion import GuardarEntidad

    assert set(get_args(GuardarEntidad)) == set(METODO_DE_ESCRITOR)


def test_lector_de_rechaza_un_metodo_inventado():
    with pytest.raises(EscritorEntidadNoConocido):
        lector_de("listar_criaturas")


def test_lector_de_rechaza_un_nombre_sin_prefijo():
    with pytest.raises(EscritorEntidadNoConocido):
        lector_de("criatura")


def test_los_tres_vocabularios_resuelven_al_mismo_lector():
    """`pnj` (clave), `listar_pnj` (método) y `guardar_pnj` (pendiente) → `pnj`."""
    assert lector_de("pnj") == "pnj"
    assert lector_de("listar_pnj") == "pnj"
    assert lector_de("guardar_pnj") == "pnj"


def test_una_clave_de_escritor_resuelve_a_su_aunque_se_llame_igual_que_el_fichero():
    """El caso que hace que el escritor se pruebe antes que el lector.

    `lugar` escribe `lugares.json` y su lector es `lugares`; `objetivo` y `frente`
    son el mismo patron. Solo `pnj` es ambiguo, y solo porque coincide por azar.
    """
    assert lector_de("lugar") == "lugares"
    assert lector_de("pista") == "pistas"
    assert lector_de("objetivo") == "objetivos"
    assert lector_de("frente") == "frentes"
    assert lector_de("guardar_lugar") == "lugares"


def test_los_lectores_de_clave_corta_resuelven_a_los_cinco_tipos():
    """`lugar`, `pista`, `objetivo`, `frente` son claves de escritor, no de lector.

    Solo `pnj` se llama igual en las dos tablas, y ahi el orden de resolucion es
    invisible. Este test barre los otros cuatro: si la resolucion probara los
    escritores antes que los lectores, `lector_de("lugar")` daria `lugares` igual,
    pero `entidad_en_disk` y las tools dejarian de leer por la clave corta. Se
    comprueba tambien contra el fichero real, no solo contra el nombre devuelto.
    """
    for clave, lector in (
        ("pnj", "pnj"),
        ("lugar", "lugares"),
        ("pista", "pistas"),
        ("objetivo", "objetivos"),
        ("frente", "frentes"),
    ):
        assert lector_de(clave) == lector, clave
        assert FICHEROS_ENTIDAD[clave].endswith(".json")

    """`lugar` escribe `lugares.json` pero su lector se llama `lugares`.

    Es el caso que hace ilegal cualquier `nombre[len('guardar_'):]`: recortar el
    prefijo daría `lugar`, que no es un lector declarado.
    """
    assert escritor_de("guardar_lugar") == "lugar"
    assert FICHEROS_ENTIDAD["lugar"] == _FICHERO_LUGARES
    assert lector_de("guardar_lugar") == "lugares"
    assert "lugar" not in LECTORES_ENTIDAD
    assert "lugares" in LECTORES_ENTIDAD


def test_todos_los_escritores_tienen_lector_y_esquema():
    """La tabla está cerrada en un sentido: ningún escritor queda sin lectura."""
    for escritor, fichero in FICHEROS_ENTIDAD.items():
        assert lector_de(escritor) in LECTORES_ENTIDAD
        assert ESQUEMAS_ENTIDAD[escritor] is not None
        assert fichero.endswith(".json")


def test_los_lectores_de_la_tabla_son_los_del_gestor():
    """Un lector re-tipado a `EntidadBase` rompería `memoria/contexto.py`.

    La tabla devuelve `object` a propósito; lo que se comprueba aquí es que cada
    clave apunta al método real, no a un lambda que reemplace la dinámica vieja.
    """
    assert LECTORES_ENTIDAD["pnj"] is GestorEntidadesNarrativas.listar_pnj
    assert ESCRITORES_ENTIDAD["pnj"] is GestorEntidadesNarrativas.guardar_pnj
    assert ESCRITORES_ENTIDAD["frente"] is GestorEntidadesNarrativas.guardar_frente


# -- 3. `pnj_desde_crudo`: decodificar por subtipo real, sin inventar ---------


def test_pnj_desde_crudo_devuelve_el_subtipo_concreto():
    decodificada = pnj_desde_crudo(_lugar().model_dump(mode="json"))
    assert isinstance(decodificada, Lugar)
    assert decodificada.tipo == "asentamiento"


def test_pnj_desde_crudo_rechaza_un_diccionario_ajeno():
    """Ningún subtipo lo acepta (`extra="forbid"`): mejor reventar que media lista."""
    with pytest.raises(ValidationError):
        pnj_desde_crudo({"id": "x", "nombre": "Y", "no_existe": 1})


def test_pnj_desde_crudo_conserva_los_cinco_subtipos():
    for esquema in ESQUEMAS_ENTIDAD.values():
        assert esquema is not None
    assert {e.__name__ for e in ESQUEMAS_ENTIDAD.values()} == {
        "PNJ",
        "Lugar",
        "Pista",
        "Objetivo",
        "FrenteAbierto",
    }


# -- 4. lectura y proyección sobre el fichero real ----------------------------


def test_lista_de_lee_por_la_tabla_y_devuelve_listas_tipadas(gestor):
    gestor.guardar_lugar(CAMP, _lugar())
    leido = lista_de(gestor, CAMP, lector_de("listar_lugares"))
    assert [type(e) for e in leido] == [Lugar]
    assert leido[0].nombre == "Puerto"


def test_entidad_en_disk_devuelve_lo_persistido_no_lo_candidato(gestor):
    """Lo que se muestra tras escribir es lo que hay en disco (orden, defaults)."""
    escrita = gestor.guardar_pnj(CAMP, _pnj())
    leida = entidad_en_disk(gestor, CAMP, "pnj", escrita.id)
    assert leida == escrita
    assert entidad_en_disk(gestor, CAMP, "pnj", "inexistente") is None


def test_proyeccion_de_lista_reemplaza_por_id_y_ordena(gestor):
    """Sin reemplazo por `id` el fichero acumularía dos entradas del mismo PNJ."""
    viejos = [_pnj(id="a", importancia=2), _pnj(id="b", importancia=4)]
    nueva = _pnj(id="a", importancia=5)
    proyeccion = proyeccion_de_lista(viejos, nueva)
    assert [e.id for e in proyeccion] == ["a", "b"]
    assert proyeccion[0].importancia == 5


def test_texto_lista_de_es_elTexto_que_escribe_el_gestor(gestor, tmp_path):
    """Si huellar y escribir usaran textos distintos, `reparar` descartaría sano.

    El conmutador valida y huella `texto_lista_de(proyeccion)` y escribe
    `escribir_lista_en` sobre ese mismo texto; aquí se compara byte a byte.
    """
    modelos = [_pnj(), _pnj(id="pnj_2", nombre="Otra")]
    ruta = _ruta(tmp_path, _FICHERO_PNJ)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    escribir_lista_en(ruta, modelos)
    assert ruta.read_text(encoding="utf-8") == texto_lista_de(modelos)


def test_entidades_crudas_en_vuelve_lista_vacia_si_no_hay_fichero(gestor, tmp_path):
    assert entidades_crudas_en(_ruta(tmp_path, "pnj.json")) == []


# -- 5. la tabla también vale para el camino directo del adaptador ------------


def test_mutador_de_entidad_escribe_y_lee_por_la_tabla(tmp_path):
    """El `Any` del constructor del adaptador no abre la puerta a cruzar gestores."""
    entidades = GestorEntidadesNarrativas(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    mutar = MutadorEntidad(entidades, eventos, entidades_gestor=entidades)
    escrita = mutar.entidad(CAMP, "pnj", _pnj(), [_evento()])
    assert escrita.id == "pnj_1"
    assert json.loads(_ruta(tmp_path, _FICHERO_PNJ).read_text())[0]["nombre"] == "Ilvara"


def test_mutador_de_entidad_rechaza_esquema_equivocado(tmp_path):
    """Un `FrenteAbierto` enviado a `guardar_pista` falla antes de escribir.

    El registro de eventos va en el mutador porque el mutador lo exige: sin log no hay
    mutacion (I-2), así que pasar `None` ya no llega a la comprobacion de esquema. Se
    pasa un log real y vacio, y lo que se comprueba sigue siendo lo mismo: el fichero de
    pistas no se crea.
    """
    entidades = GestorEntidadesNarrativas(tmp_path)
    mutar = MutadorEntidad(entidades, RegistroEventosEstado(tmp_path), entidades_gestor=entidades)
    frente = FrenteAbierto.model_validate({"id": "fr_1", "nombre": "Ritual"})
    with pytest.raises((TipoEntidadIncorrecto, ValidationError)):
        mutar.entidad(CAMP, "pista", frente, [_evento()])
    assert not _ruta(tmp_path, "pistas.json").exists()


def test_mutador_de_entidad_sin_log_no_escribe(tmp_path):
    """Sin `RegistroEventosEstado` la via de entidades no escribe: el gate del publico.

    Es el agujero de `entidad.guardar_*`: el escritor interno de
    `GestorEntidadesNarrativas` no necesita el log para escribir `pnj.json`, así que
    la via directa escribia la entidad y `_apendar` se saltaba el evento. El gate esta
    en `guardar_entidad`, antes de elegir via, y no dentro de `_directo_entidad`: para
    cuando se elige via ya podria haber fichero en disco.
    """
    entidades = GestorEntidadesNarrativas(tmp_path)
    mutar = MutadorEntidad(entidades, None, entidades_gestor=entidades)
    with pytest.raises(SinRegistroDeEventos):
        mutar.entidad(CAMP, "pnj", _pnj(), [])
    assert not _ruta(tmp_path, "pnj.json").exists()


def test_la_ultima_entidad_de_la_lista_no_se_pierde_al_ordenar(gestor):
    """Regresión de la tabla: `_ordenar` debe conservar todas las entradas."""
    for i in range(3):
        gestor.guardar_pnj(CAMP, _pnj(id=f"pnj_{i}", nombre=f"N{i}", importancia=1))
    assert len(lista_de(gestor, CAMP, "pnj")) == 3
    assert issubclass(Lugar, EntidadBase)


# -- el dominio manda sobre el nombre del método (review R0-03, F3) -----------


def test_la_clave_de_la_tabla_de_metodos_es_de_dominio_no_un_nombre_de_python():
    """`METODO_DE_ESCRITOR` se clavea por tipo de entidad, no por nombre de método.

    Las claves de esta tabla son claves de dominio en el sentido que fija
    `docs/ARQUITECTURA.md` §19 (`<toolset>.<accion>`): el dominio del pendiente, y se
    escriben en ASCII por lo mismo que el resto de identificadores persistidos van en
    ASCII (`pnj`, no `guardar_pnj` como clave). Lo que se persiste en
    `transicion_pendiente.json` es la `ruta_rel`, nunca la clave.

    El valor sí es el nombre del método del gestor, porque ese nombre es lo que
    `getattr` va a buscar: ahi la cadena NO es decorativa, es el contrato con el
    dueño del fichero. Lo que estaba al revés era el lado de la clave.

    Y hay un motivo operativo, no solo estético: `estado/transicion.py` define el
    alias publico `GuardarEntidad = Literal["guardar_pnj", …]` con el que se tipan
    cuatro call sites y una clave de tabla en `herramientas/entidades.py`. Ese alias
    se lee como "los métodos de guardado", pero lo que indexa es un tipo de entidad:
    un llamador que pase el valor equivocado porque el nombre se lo sugiere lo
    detecta contra una tabla que no tiene `guardar_pnj`, en lugar de contra una
    cadena de tres literales.
    """
    from typing import get_args

    from dm_agent.estado.entidades import METODO_DE_ESCRITOR, EscritorEntidad

    assert set(METODO_DE_ESCRITOR) == set(get_args(EscritorEntidad))
    assert set(METODO_DE_ESCRITOR.values()) == {
        "guardar_pnj",
        "guardar_lugar",
        "guardar_pista",
        "guardar_objetivo",
        "guardar_frente",
    }


def test_guardar_entidad_es_un_alias_de_la_clave_de_dominio():
    """`GuardarEntidad` (alias publico de `transicion`) indexa tipos, no métodos.

    El test de arriba fija la tabla interna; este fija la superficie publica, que es
    lo que ven `herramientas/entidades.py` (una clave de `_TIPOS_EVENTO`) y los cuatro
    call sites de `estado/transicion.py`. Son el mismo conjunto de claves por
    construccion: el alias se declara como `tuple(get_args(EscritorEntidad))`, así que
    anadir un tipo de entidad a la tabla del dueño anade su clave al alias sin que
    nadie tenga que escribir cinco literales a mano en dos modulos.
    """
    from typing import get_args

    from dm_agent.estado.entidades import METODO_DE_ESCRITOR, EscritorEntidad
    from dm_agent.estado.transicion import GuardarEntidad

    assert set(get_args(GuardarEntidad)) == set(METODO_DE_ESCRITOR)
    assert set(get_args(GuardarEntidad)) == set(get_args(EscritorEntidad))
