"""R1-02 §11.2 — la meta de aventura en `GestorEstado`: ruta, lectura, glob y peek.

`aventuras/<aid>/meta.json` es el segundo fichero de la campaña con gate de versión. Lo
que lo hace distinto del contenedor no es el esquema sino la **lectura**: aquí la ausencia
es el caso normal (una aventura puede legítimamente no existir) mientras que en
`cargar_campaña` la ausencia es un error que nombra la migración (I-5 de R1-01). Por eso
`cargar_aventura` devuelve `Aventura | None` y no un tipo de tres salidas: el repo decide
sus preguntas de existencia con dos salidas, y el ilegible es una **excepción**, no un
`None`.

El glob del listado es tolerante y **necesita** un canal de denuncia aparte
(`aventuras_ilegibles`, `list[Path]`) o la tolerancia se convierte en un «no hay»
silencioso; y el `peek` pre-esquema (`estado_en_crudo_aventura`) existe para que el bloqueo
del conmutador sea decidible sin inventar un índice.

Los nueve casos de §11.2: G-1 ruta · G-2 round-trip · G-3 las dos salidas distinguidas por
tipo · G-4 campaña disonante · G-5 ilegibles traducidos · G-6 glob sin índice · G-7
campaña inexistente · G-8 la denuncia por ruta · G-9 el peek y su prueba de que no es una
segunda fuente.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.estado.gestor import (
    ErrorEstadoInvalido,
    GestorEstado,
    texto_aventura_persistido,
)

CAMP = "campana_nueva"
AV = "av-1"

# Subdirectorio de campañas: su nombre lleva eñe, y el resto de la suite lo evita
# escrito a mano para no corromperlo (mismo criterio que `test_campaña_transicion.py`).
DIR_CAMPANAS = "campa" + chr(241) + "as"

DATOS: dict[str, Any] = {"id": AV, "campaña_id": CAMP, "nombre": "La cueva del cristal"}


def _aventura(**kwargs: Any) -> Aventura:
    return Aventura(**{**DATOS, **kwargs})


def _ruta_meta(gestor: GestorEstado, aventura_id: str = AV, campaña_id: str = CAMP) -> Path:
    return gestor.ruta_meta_aventura(campaña_id, aventura_id)


def _escribir(
    gestor: GestorEstado,
    aventura: Aventura,
    aventura_id: str | None = None,
    campaña_id: str | None = None,
) -> Path:
    """Montaje de escenario: el escritor crudo, como `escribir_meta_por_texto` en R1-01.

    `campaña_id` es el **segmento de campaña del camino**, que es justo lo que se quiere
    poder desacoplar de `aventura.campaña_id` para probar la disonancia de G-4; por defecto
    coinciden, que es el caso normal.
    """
    return gestor.escribir_meta_aventura_por_texto(
        campaña_id or aventura.campaña_id,
        aventura_id or aventura.id,
        texto_aventura_persistido(aventura),
    )


def _crudo_en(gestor: GestorEstado, aventura_id: str = AV, campaña_id: str = CAMP) -> dict:
    return json.loads(_ruta_meta(gestor, aventura_id, campaña_id).read_text(encoding="utf-8"))


def _inventario(gestor: GestorEstado) -> list[tuple[Path, bytes]]:
    """Cada **fichero** bajo la raíz, con sus bytes: la huella del estado del disco.

    Solo ficheros: el propio `campañas/` se crea como directorio al escribir, y contar
    directorios haría que una llamada que no escribe nada pareciera que sí escribió algo.
    """
    return sorted(
        (p.relative_to(gestor.raiz), p.read_bytes()) for p in gestor.raiz.rglob("*") if p.is_file()
    )


@pytest.fixture
def gestor(tmp_path: Path) -> GestorEstado:
    return GestorEstado(tmp_path)


# -- G-1 ----------------------------------------------------------------------


def test_g1_la_ruta_de_la_meta_deriva_de_la_ruta_de_la_campana(gestor: GestorEstado) -> None:
    """§7.4: la publica el **dueño**; la usan el conmutador y los tests.

    Tres mitades: la ruta del layout objetivo (`ARQUITECTURA.md:356-359`), que esté
    compuesta **desde** `ruta_campaña` (no recompuesta desde la raíz) y que el tramo propio
    sea exactamente `aventuras/<aid>/meta.json`. Si el conmutador recompusiera el prefijo por
    su cuenta, la reparación buscaría la huella en un sitio y la escritura escribiría en otro.
    """
    ruta = gestor.ruta_meta_aventura(CAMP, AV)
    assert ruta == gestor.raiz / DIR_CAMPANAS / CAMP / "aventuras" / AV / "meta.json"
    assert ruta == gestor.ruta_campaña(CAMP) / "aventuras" / AV / "meta.json"
    assert ruta.relative_to(gestor.ruta_campaña(CAMP)) == Path("aventuras") / AV / "meta.json"


def test_g1_dos_segmentos_diferentes_dan_dos_rutas_distintas(gestor: GestorEstado) -> None:
    """El `aventura_id` es un segmento real, no un nombre de fichero fijo.

    Un `aventuras/meta.json` con el `id` dentro del fichero sería un solo fichero para todas
    las aventuras, o sea un índice con otro nombre (A-7).
    """
    assert gestor.ruta_meta_aventura(CAMP, "av-1") != gestor.ruta_meta_aventura(CAMP, "av-2")
    assert gestor.ruta_meta_aventura("otra", AV) != gestor.ruta_meta_aventura(CAMP, AV)


# -- G-2 ----------------------------------------------------------------------


def test_g2_escribir_y_cargar_es_round_trip_byte_a_byte(gestor: GestorEstado) -> None:
    """§7.4: lo que se valida, lo que se huella y lo que queda en disco son **los mismos bytes**.

    Se compara el **bytes del disco** contra el serializador, no «carga igual»: si la ruta de
    escritura serializara con otro `indent`, la huella del pendiente nunca coincidiría con el
    fichero y `reparar` descartaría transiciones sanas perdiendo su evento.
    """
    aventura = _aventura()
    destino = _escribir(gestor, aventura)

    assert destino.read_bytes() == texto_aventura_persistido(aventura).encode("utf-8")
    assert '"estado": "borrador"' in destino.read_text(encoding="utf-8")
    assert gestor.cargar_aventura(CAMP, AV) == aventura
    assert texto_aventura_persistido(gestor.cargar_aventura(CAMP, AV)) == destino.read_text(
        encoding="utf-8"
    )


# -- G-3 ----------------------------------------------------------------------


def test_g3_meta_valida_bajo_su_directorio_devuelve_el_modelo(gestor: GestorEstado) -> None:
    """Mitad 1 de tres: el caso normal."""
    _escribir(gestor, _aventura())
    assert gestor.cargar_aventura(CAMP, AV) is not None
    assert gestor.cargar_aventura(CAMP, AV).nombre == "La cueva del cristal"


def test_g3_un_id_distinto_del_directorio_es_error_y_no_ausencia(gestor: GestorEstado) -> None:
    """Mitad 2 de tres: `id` ≠ nombre del directorio → `ErrorEstadoInvalido` **nombrando la
    disonancia**.

    Las tres aserciones de G-3 son necesarias: con dos no se distingue ausencia de
    disonancia. Aquí la mitad de «ausencia» está representada por el `pytest.raises` —un
    retorno `None` habría sido exactamente la lectura errónea («no hay») que A-2 cierra.
    """
    _escribir(gestor, _aventura(id=AV), aventura_id="otra")

    with pytest.raises(ErrorEstadoInvalido, match="directorio equivocado"):
        gestor.cargar_aventura(CAMP, "otra")


def test_g3_espejo_la_meta_en_el_directorio_correcto_si_carga(gestor: GestorEstado) -> None:
    """Blanco espejo de la disonancia: el mismo fichero en el directorio **que declara** carga.

    Sin este test, un lector que lanzara `ErrorEstadoInvalido` **siempre** daría verde a la
    prueba anterior.
    """
    _escribir(gestor, _aventura(id=AV), aventura_id=AV)
    assert gestor.cargar_aventura(CAMP, AV).id == AV


def test_g3_una_aventura_sin_fichero_devuelve_valor_vacio_sin_excepcion(
    gestor: GestorEstado,
) -> None:
    """Mitad 3 de tres: la **ausencia** es `None` y silenciosa, sin excepción.

    Es el caso normal: una campaña puede no tener aventuras, y un `ErrorEstadoNoEncontrado`
    aquí convertiría una pregunta en un fallo (a diferencia del contenedor, donde la
    ausencia es el residuo I-5 que nombra la migración).
    """
    assert gestor.cargar_aventura(CAMP, AV) is None
    assert not _ruta_meta(gestor).exists()


# -- G-4 ----------------------------------------------------------------------


def test_g4_una_meta_que_declara_otra_campana_es_error(gestor: GestorEstado) -> None:
    """A-2: el fichero declara la campaña a la que **pertenece**, y se le cree.

    El escenario se escribe con el **segmento de campaña del camino** distinto del que el
    fichero declara (`aventuras/av-1/meta.json` bajo la campaña B declarando la campaña A),
    que es el caso real: una meta copiada o movida de campaña. El contraste es lo que hace
    posible la reparación de T-15: un pendiente que sobrevive a un arranque de otra campaña se
    resuelve contra `ruta_campaña(cid)`, y sin el campo la reparación no podría denunciar una
    meta ajena, solo reinterpretarla como propia.

    El `mkdir -p` del escritor **crea el directorio** de la otra campaña, así que una
    afirmación adicional del blanco: escribir una meta ajena no escribe dos ficheros, y la meta
    declarada como propia bajo su propio camino carga sin problema (mitad espejo).
    """
    destino = _escribir(gestor, _aventura(campaña_id="otra_campana"), campaña_id=CAMP)

    with pytest.raises(ErrorEstadoInvalido, match="fuera de su camp"):
        gestor.cargar_aventura(CAMP, AV)
    # La denuncia es positiva: la meta no desaparece del universo, sale por el canal.
    assert gestor.aventuras_ilegibles(CAMP) == [destino]
    # Y el mismo fichero bajo la campaña que **sí** declara carga (no es un lector que aborta
    # siempre ante un `campaña_id` que no coincide con el primer segmento del camino).
    _escribir(gestor, _aventura(campaña_id="otra_campana"), campaña_id="otra_campana")
    assert gestor.cargar_aventura("otra_campana", AV).campaña_id == "otra_campana"


# -- G-5 ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "crudo",
    [
        "{no es json",
        '["lista", "no", "diccionario"]',
        '"una cadena"',
        "",
    ],
    ids=["json-roto", "no-dict", "cadena", "vacío"],
)
def test_g5_json_ilegible_es_error_del_gestor_no_el_error_crudo(
    gestor: GestorEstado, crudo: str
) -> None:
    """`ErrorEstadoInvalido` con causa, **no** `JSONDecodeError` crudo.

    El lector de JSON del gestor ya traduce; un `JSONDecodeError` que escapara sería un error
    de Python en la API del gestor, y el llamador no puede distinguir «ilegible» con el tipo
    que la API promete. El listado la descarta y el canal de ilegibles la devuelve.
    """
    _ruta_meta(gestor).parent.mkdir(parents=True, exist_ok=True)
    _ruta_meta(gestor).write_text(crudo, encoding="utf-8")

    with pytest.raises(ErrorEstadoInvalido):
        gestor.cargar_aventura(CAMP, AV)
    assert gestor.listar_aventuras(CAMP) == []
    assert gestor.aventuras_ilegibles(CAMP) == [_ruta_meta(gestor)]


def test_g5_bytes_no_decodificables_es_error_del_gestor(gestor: GestorEstado) -> None:
    """Bytes que no decodifican como UTF-8 entran en el mismo error que JSON roto.

    `read_text` puede leer el fichero entero y no poder **decodificarlo**; sin esa rama en el
    `except` el llamador recibiría un `UnicodeDecodeError` crudo. Es el mismo caso que ya
    cubre `_leer_json` para `meta.json` de campaña.
    """
    _ruta_meta(gestor).parent.mkdir(parents=True, exist_ok=True)
    _ruta_meta(gestor).write_bytes(b'{"id": "av-1", "nombre": "\xff\xfe\xfd"}')

    with pytest.raises(ErrorEstadoInvalido, match="no decodificable"):
        gestor.cargar_aventura(CAMP, AV)


def test_g5_una_version_no_entendida_aborta_nombrando_la_migracion(gestor: GestorEstado) -> None:
    """C-1(b): el rojo de **lector**, distinto del rojo de modelo de E-4.

    El gate vive en el modelo y `_texto_aventura_validado` solo **renombra** el fallo, así que
    el mensaje de migración llega del esquema. Pedirle este mensaje a un `None` (como hacía la
    v1) era infalsable: la tolerancia del listado se lo tragaba.
    """
    _escribir(gestor, _aventura(), aventura_id=AV)
    crudo = _crudo_en(gestor)
    crudo["version_schema"] = 2
    _ruta_meta(gestor).write_text(json.dumps(crudo), encoding="utf-8")

    with pytest.raises(ErrorEstadoInvalido, match="migraci"):
        gestor.cargar_aventura(CAMP, AV)
    assert gestor.aventuras_ilegibles(CAMP) == [_ruta_meta(gestor)]


def test_g5_un_campo_extra_es_error_y_sale_por_el_canal(gestor: GestorEstado) -> None:
    """`extra="forbid"` también aplica a lo que ya está en disco.

    Un campo que el formato no declara no es metadato extra inofensivo: es un fichero escrito
    por algo que no es este programa, y releerlo como válido sería silenciar la anomalía.
    """
    _escribir(gestor, _aventura())
    crudo = _crudo_en(gestor)
    crudo["aventura_activa_id"] = "av-2"
    _ruta_meta(gestor).write_text(json.dumps(crudo), encoding="utf-8")

    with pytest.raises(ErrorEstadoInvalido):
        gestor.cargar_aventura(CAMP, AV)
    assert gestor.aventuras_ilegibles(CAMP) == [_ruta_meta(gestor)]


# -- G-6 ----------------------------------------------------------------------


def test_g6_el_listado_deriva_del_glob_y_no_de_un_indice(gestor: GestorEstado) -> None:
    """A-7: el universo es el sistema de ficheros, con orden estable.

    Tres observaciones: orden (el glob de `pathlib` no lo garantiza, así que hay que
    ordenarlo), que un directorio sin fichero de meta aparece como **ausente**, y —la que
    hace el test no-decorativo— que **no existe ningún fichero de índice** en el directorio
    de aventuras.
    """
    for ident in ("av-b", "av-a", "av-c"):
        _escribir(gestor, _aventura(id=ident), aventura_id=ident)
    # Directorio de aventura vacío: existe, no tiene meta.
    (gestor.ruta_campaña(CAMP) / "aventuras" / "av-vacia").mkdir(parents=True)

    assert [a.id for a in gestor.listar_aventuras(CAMP)] == ["av-a", "av-b", "av-c"]
    assert not (gestor.ruta_campaña(CAMP) / "aventuras" / "indice.json").exists()
    assert not (gestor.ruta_campaña(CAMP) / "aventuras" / "activo.json").exists()
    assert sorted(p.name for p in (gestor.ruta_campaña(CAMP) / "aventuras").iterdir()) == [
        "av-a",
        "av-b",
        "av-c",
        "av-vacia",
    ]


def test_g6_un_directorio_vacio_es_ausente_y_no_ilegible(gestor: GestorEstado) -> None:
    """R-6: el `mkdir` lateral sigue existiendo, y un `aventuras/<aid>/` vacío es **ausente**.

    No aparece en `aventuras_ilegibles`: no hay fichero que entender. Confundir los dos
    convertiría el residuo conocido de `crear_campaña_si_no_existe` en una corrupción.
    """
    (gestor.ruta_campaña(CAMP) / "aventuras" / "av-vacia").mkdir(parents=True)

    assert gestor.listar_aventuras(CAMP) == []
    assert gestor.aventuras_ilegibles(CAMP) == []
    assert gestor.cargar_aventura(CAMP, "av-vacia") is None


# -- G-7 ----------------------------------------------------------------------


def test_g7_el_listado_de_una_campana_inexistente_es_lista_vacia(gestor: GestorEstado) -> None:
    """Una campaña que no existe es una pregunta con respuesta vacía, no un fallo.

    Diferente de `cargar_campaña`, que lanza nombrando la migración: esa es la puerta
    productiva con siete llamadas que congeló R1-01 (I-5). Y `aventuras_ilegibles` responde
    igual, para que el paso 2b no tenga que tratar el caso por su cuenta.
    """
    assert gestor.listar_aventuras("no_existe") == []
    assert gestor.aventuras_ilegibles("no_existe") == []
    assert gestor.existe_campaña("no_existe") is False


# -- G-8 ----------------------------------------------------------------------


def test_g8_el_canal_de_ilegibles_denuncia_por_ruta(gestor: GestorEstado) -> None:
    """G-8: una meta corrupta **no desaparece** silenciosamente.

    El rojo es el glob tolerante sin canal: el corrupto no aparece en el listado, así que un
    lector que solo tuviera `listar_aventuras` respondería «no hay ninguna» a la pregunta de
    unicidad. Las dos observaciones (lista **no vacía** ante una corrupta, lista **vacía**
    ante una sana) son lo que hace el blanco no trivial.
    """
    _escribir(gestor, _aventura(id="av-1"))
    _ruta_meta(gestor, "av-1").write_text("{roto", encoding="utf-8")

    assert gestor.aventuras_ilegibles(CAMP) == [_ruta_meta(gestor, "av-1")]
    assert gestor.listar_aventuras(CAMP) == []


def test_g8_con_cero_corruptas_el_canal_devuelve_lista_vacia(gestor: GestorEstado) -> None:
    """La otra mitad del blanco: con todo legible, el canal está vacío.

    Un canal que devolviera todas las rutas daría verde al test anterior; un canal que
    devolviera siempre la vacía lo mataría. Solo las dos juntos lo fijan.
    """
    _escribir(gestor, _aventura(id="av-1"))
    _escribir(gestor, _aventura(id="av-2"))

    assert gestor.aventuras_ilegibles(CAMP) == []
    assert len(gestor.listar_aventuras(CAMP)) == 2


def test_g8_el_canal_devuelve_Path_y_no_str(gestor: GestorEstado) -> None:
    """`list[Path]`, y eso es **portante**, no una preferencia de tipo.

    El paso 2b compara esas rutas contra `ruta_meta_aventura` (un `Path`) y las pasa a
    `estado_en_crudo_aventura` (que hace `read_text()`). Con `str`, la comparación sería
    `str != Path` —siempre True— y el exclusor de la propia aventura un no-op silencioso; y el
    `read_text()` sería `AttributeError`. Los dos errores están medidos en la trayectoria de
    la spec (F3-8).
    """
    _ruta_meta(gestor, "av-1").parent.mkdir(parents=True, exist_ok=True)
    _ruta_meta(gestor, "av-1").write_text("{roto", encoding="utf-8")

    ilegibles = gestor.aventuras_ilegibles(CAMP)
    assert all(isinstance(r, Path) for r in ilegibles)
    assert ilegibles == [_ruta_meta(gestor, "av-1")]
    # Y el `Path` que devuelve es exactamente el que el conmutador va a comparar.
    assert isinstance(gestor.ruta_meta_aventura(CAMP, "av-1"), Path)
    assert ilegibles[0].read_text(encoding="utf-8") == "{roto"


# -- G-9 ----------------------------------------------------------------------


def _escribir_crudo(gestor: GestorEstado, crudo: object, aventura_id: str = AV) -> Path:
    destino = _ruta_meta(gestor, aventura_id)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(crudo, ensure_ascii=False), encoding="utf-8")
    return destino


def test_g9_el_peek_lee_el_mismo_fichero_en_los_cuatro_casos(gestor: GestorEstado) -> None:
    """§6.4: los tres casos de JSON válido **más** el valor vacío.

    Los dos primeros son metas **válidas como JSON que el esquema rechaza**: son exactamente
    las que el listado descarta y el canal denuncia. El peek las decide por su `estado`
    persistido, y ahí está la decidibilidad del paso 2b (N-11).
    """
    archivada_version = _escribir_crudo(
        gestor,
        {**DATOS, "estado": "archivada", "version_schema": 99},
        aventura_id="av-x",
    )
    archivada_extra = _escribir_crudo(
        gestor, {**DATOS, "estado": "archivada", "extra": 1}, aventura_id="av-y"
    )
    activa_version = _escribir_crudo(
        gestor,
        {**DATOS, "id": "av-z", "estado": "activa", "version_schema": 99},
        aventura_id="av-z",
    )
    roto = _ruta_meta(gestor, "av-roto")
    roto.parent.mkdir(parents=True, exist_ok=True)
    roto.write_text("{no es json", encoding="utf-8")

    assert gestor.estado_en_crudo_aventura(archivada_version) == "archivada"
    assert gestor.estado_en_crudo_aventura(archivada_extra) == "archivada"
    assert gestor.estado_en_crudo_aventura(activa_version) == "activa"
    assert gestor.estado_en_crudo_aventura(roto) is None


@pytest.mark.parametrize(
    "crudo",
    [None, 42, ["lista"], {"id": "av-1"}, {"estado": 7}, {"estado": None}],
    ids=["null", "entero", "lista", "sin-estado", "estado-entero", "estado-null"],
)
def test_g9_el_peek_da_valor_vacio_ante_lo_que_no_alcanza_a_decir(
    gestor: GestorEstado, crudo: object
) -> None:
    """`None` es «el fichero no alcanza a decir qué pretendía», no «pretendía nada».

    Documentos que no son `dict` y campos ausentes/no-cadena van todos al mismo valor, porque
    el paso 2b trata los casos igual (default seguro: lo que no puede descartarse se
    bloquea).
    """
    destino = _escribir_crudo(gestor, crudo)
    assert gestor.estado_en_crudo_aventura(destino) is None


def test_g9_el_peek_de_unos_bytes_no_decodificables_es_valor_vacio(gestor: GestorEstado) -> None:
    """`UnicodeDecodeError` entra en el peek: el peek es **tolerante por debajo** del esquema.

    Un peek que lanzara convertiría el paso 2b en un fallo de E/S en vez de en un bloqueo con
    causa, y el paso 2b no puede permitirse ese tipo de excepción.
    """
    destino = _ruta_meta(gestor)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(b'{"estado": "\xff\xfe"}')

    assert gestor.estado_en_crudo_aventura(destino) is None


def test_g9_el_peek_no_es_una_segunda_fuente_de_verdad(gestor: GestorEstado) -> None:
    """A-6: la prueba de que no lo es es que **no escribe** y que coincide con el lector.

    Dos mitades: cero escrituras tras llamarlo (el disco no cambia de bytes, y no aparece
    ningún fichero nuevo: ni índice, ni caché, ni `activo.json`), y su valor para una meta
    **sana** coincide con el estado que devuelve el lector. Un `aventuras/activo.json` o un
    índice sí escribirían la respuesta; esto la vuelve a leer.
    """
    sana = _escribir(gestor, _aventura(estado=AventuraEstado.GENERADA))
    antes = _inventario(gestor)

    assert gestor.estado_en_crudo_aventura(sana) == "generada"
    for _ in range(3):
        gestor.estado_en_crudo_aventura(sana)
        gestor.aventuras_ilegibles(CAMP)

    despues = _inventario(gestor)
    assert antes == despues
    assert gestor.cargar_aventura(CAMP, AV).estado is AventuraEstado.GENERADA
    assert gestor.estado_en_crudo_aventura(sana) == gestor.cargar_aventura(CAMP, AV).estado
    assert not (gestor.ruta_campaña(CAMP) / "aventuras" / "activo.json").exists()
    assert not (gestor.ruta_campaña(CAMP) / "aventuras" / "indice.json").exists()


def test_g9_el_peek_de_una_ruta_inexistente_es_valor_vacio(gestor: GestorEstado, tmp_path):
    """Un `OSError` al leer es `None`: el paso 2b no puede recibir un fallo de E/S.

    La ruta puede desaparecer entre que el glob la encuentra y el peek la lee (es justo el
    escenario de un `rm` manual, que R-9 declara como salida del bloqueo); que eso aborte la
    activación con un `FileNotFoundError` en vez de bloquearla con causa sería un bug del
    canal de denuncia.
    """
    assert gestor.estado_en_crudo_aventura(tmp_path / "ausente" / "meta.json") is None


# -- C-7: el predicado del universo es sobre código ejecutable, no sobre prosa --


def _literales_de_cadena_src() -> list[tuple[str, int, str]]:
    """Cada literal de cadena del AST de `src/dm_agent`, con su fichero y línea.

    Sin docstrings: un comentario que **niega** el índice no puede poner rojo un criterio
    que dice «no hay índice». Ese era el defecto del grep de la v1, y es el mismo defecto
    de predicado que este mismo ticket documentó como F2-1.
    """
    src = Path(__file__).resolve().parent.parent / "src" / "dm_agent"
    found: list[tuple[str, int, str]] = []
    for archivo in sorted(src.rglob("*.py")):
        árbol = ast.parse(archivo.read_text(encoding="utf-8"))
        doc_lines: set[int] = set()
        for nodo in ast.walk(árbol):
            if not isinstance(
                nodo, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                continue
            cuerpo = nodo.body
            if (
                cuerpo
                and isinstance(cuerpo[0], ast.Expr)
                and isinstance(cuerpo[0].value, ast.Constant)
            ):
                const = cuerpo[0].value
                if isinstance(const.value, str):
                    doc_lines.update(range(const.lineno, (const.end_lineno or const.lineno) + 1))
        for nodo in ast.walk(árbol):
            if (
                isinstance(nodo, ast.Constant)
                and isinstance(nodo.value, str)
                and nodo.lineno not in doc_lines
            ):
                found.append((str(archivo.relative_to(src.parent)), nodo.lineno, nodo.value))
    return found


def test_c7_ninguna_ruta_ejecutable_construye_un_indice_o_un_puntero_de_aventura() -> None:
    """C-7: el universo se deriva del sistema de ficheros — **asertado sobre el AST**.

    El criterio de la v1 era `grep -rnIE "aventuras/(indice|activo)[.]json" src/dm_agent`
    → 0. Ejecutado sobre el árbol entregado devuelve **3**, y las tres son **docstrings**
    (`estado/gestor.py:395`, `:438`, `estado/transicion.py:714`) que explican por qué esos
    ficheros **no** existen. Es decir: el comando no puede ejecutarse y dar lo que
    promete, que es justo la clase de criterio que este ticket rechaza en §15.

    El predicado que sí significa algo es sobre **código ejecutable**: ninguna cadena del
    AST construye esas rutas. Es refutable — sembrar `Path(cid) / "aventuras" /
    "activo.json"` en `src/` lo pone rojo — y por eso es un rojo demostrable, no una
    fotografía. La ausencia en disco la aserta `test_g6_...`; lo que aquí se fija es que
    **nadie puede escribirlos**, que es la mitad que faltaba.
    """
    prohibidas = ("aventuras/indice.json", "aventuras/activo.json")
    encontradas = [
        (ficha, linea, valor)
        for ficha, linea, valor in _literales_de_cadena_src()
        if any(p in valor for p in prohibidas)
    ]
    assert encontradas == []

    # Cordura do montaje, no espírito de C-16: un explorador que non camiña nada tamén
    # devolve `[]`. Aquí o ancla non se adiviña: cóntase. Medido sobre o árbol entregado,
    # `src/dm_agent` ten **5506** literais non-doc, así que un caminante roto cae por este
    # aserto e non polo de arriba. Proibido substituílo por un `assert True` disfrazafo.
    total = _literales_de_cadena_src()
    assert len(total) > 1000
    # E o filtro non é un deserto por construción: `meta.json` sí aparece en código
    # executable, pero as rutas de aventura constrúense **por compoñentes**
    # (`"aventuras" / aid / "meta.json"`), que é xusto a forma que o grep de texto da v1
    # non podía distinguir dun índice. Este aserto é o que demostra que o negro de arriba
    # busca a cadea **concatenada**, non a palabra.
    assert any("meta.json" in valor for _, _, valor in total)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))


# -- el rojo que le faltaba al escritor crudo (review N-1) ---------------------


def test_escribir_por_texto_rechaza_un_id_que_sale_del_directorio_de_la_campana(
    tmp_path: Path, gestor: GestorEstado
) -> None:
    """La guarda de ruta del **escritor** tiene su propio rojo, no el del modelo.

    E-1 cubre el **modelo**: `Aventura(id="../evil")` es `ValidationError` por el
    validador del esquema. Este banco cubría la **lectura** desentonada (`cargar_aventura`
    aborta cuando el `id` del fichero no casa con el directorio) y nada cubría la
    **escritura**, así que la guarda era real pero invisible: medido con el arnés de
    siempre, sustituir las dos llamadas a `_nombre_simple_segmento` del escritor por los
    argumentos crudos dejaba **148 tests en verde** (los tres bancos de aventura). Un
    modelo de amenaza afirmado en el docstring del escritor —«un `id` con separadores
    escribe **fuera** de la campaña»— sin un rojo que lo cace es la categoría que este
    mismo ticket trata de exigible en otro sitio (C-17), y es lo que el review N-1 señaló.

    Se aserta la **traza del disco**, que es lo que el modelo de amenaza promete o niega:
    con la guarda, el `id` hostil no escribe en ningún sitio; sin ella, escribe fuera de
    `aventuras/av-1/`. El texto es legal a propósito (meta sana) para que el corte sea
    atribuible a la guarda de ruta y no a la validación, que aquí ni interviene: el
    escritor crudo **no** valida por diseño (§6.4).

    El tipo de excepción es el del conmutador, `ErrorEstadoInvalido`, no `ValueError`: el
    escritor lo lanza **antes** de tocar disco, así que el rojo sigue siendo la ausencia de
    trazas, que es lo que el modelo de amenaza dice. Anclarlo al tipo real es lo que
    impide que el test se vuelva `pytest.raises(Exception)` y no afirme nada.
    """
    aventura = _aventura()
    texto = texto_aventura_persistido(aventura)
    raiz = gestor.raiz

    with pytest.raises(ErrorEstadoInvalido, match="nombre simple"):
        gestor.escribir_meta_aventura_por_texto(CAMP, "../evil", texto)

    # Cero escrituras: ni dentro de la campaña, ni fuera de ella.
    assert not (raiz / "aventuras").exists() or list((raiz / "aventuras").rglob("*.json")) == []
    assert not (raiz.parent / "evil" / "meta.json").exists()

    # Y el mismo `campaña_id` hostil tampoco traza la campaña: la guarda es para los dos.
    with pytest.raises(ErrorEstadoInvalido, match="nombre simple"):
        gestor.escribir_meta_aventura_por_texto("../evil", AV, texto)
    assert not raiz.parent.joinpath("evil", "aventuras", AV, "meta.json").exists()
