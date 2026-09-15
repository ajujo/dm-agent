"""R1-02 §11.1 — esquema `Aventura` y su ciclo (unidad).

`Aventura` es el segundo esquema del repo que valida su `version_schema`: el gate vive en
el modelo, así que lo aplican a la vez la lectura y el round-trip de escritura (mismo
mecanismo que `Campaña`, A-1). Su `id` es un nombre simple de directorio porque se
convierte en componente de ruta (A-2), y su `estado` está cerrado por un grafo: **11**
aristas legales de **36** pares ordenados, con `ARCHIVADA` terminal (A-3).

Los nueve casos son los de §11.1: E-1 identificadores · E-2 nombre vacío · E-3 fechas ·
E-4 gate de versión · E-5 `extra="forbid"` · E-6 el enum persistido · E-7 la matriz 6×6 ·
E-8 pureza de la consulta de transición · E-9 smoke de reexport.

E-7 y E-8 son los dos que no pueden fallar por construcción, y por eso llevan sus dos
mitades: el recuento de aristas se aserta **además** del bucle (espejo de `len(…) == 6`
de G-L), y la pureza se comprueba por AST **y** por conducta contra una raíz inexistente.
"""

from __future__ import annotations

import ast
import itertools
from pathlib import Path

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.aventura import (
    TRANSICIONES_DE_AVENTURA,
    VERSION_ESQUEMA_AVENTURA,
    Aventura,
    AventuraEstado,
    es_transicion_legal,
)

# Aristas legales como LITERAL humano, no como derivación del módulo que se prueba:
# si el grafo y el aserto se derivaran del mismo sitio, un grafo mal declarado sería
# verde por construcción. Este literal es el que la SPEC §6.2 fija.
ARISTAS_LEGALES = {
    ("borrador", "generada"),
    ("borrador", "archivada"),
    ("generada", "activa"),
    ("generada", "archivada"),
    ("activa", "pausada"),
    ("activa", "completada"),
    ("activa", "archivada"),
    ("pausada", "activa"),
    ("pausada", "completada"),
    ("pausada", "archivada"),
    ("completada", "archivada"),
}

#: Literales del AST de la guarda: los primitivos que la auditoría considera escritura
#: cruda (`tests/test_auditoria_rutas_mutacion.py`) más las vías de exploración/lectura
#: del sistema de ficheros. Una consulta de transición que llame a cualquiera de ellos
#: dejó de ser una consulta.
ESCRITURA_CRUDA = ("_escribir_json_atomico", "_escribir_lista_atomico")
SISTEMA_FICHEROS = ("glob", "open", "Path")

DATOS = {"id": "av-1", "campaña_id": "campana_demo", "nombre": "La cueva del cristal"}

#: Primitivas prohibidas por AST más el prefijo de método del único escritor crudo de
#: la meta: `self.escribir_meta_aventura_por_texto(…)` es una `ast.Attribute`, no una
#: `ast.Name`, así que los literales de arriba no la verían.
_PRIMITIVAS_PROHIBIDAS = (*ESCRITURA_CRUDA, "escribir_meta_aventura_por_texto")


def _texto_aventura(aventura: Aventura) -> str:
    """El serializador del dueño del fichero.

    Vive en `estado/gestor.py`, no en el paquete de esquemas: uno solo para lo que se
    valida, lo que se huella y lo que queda en disco (§7.4).
    """
    from dm_agent.estado.gestor import texto_aventura_persistido

    return texto_aventura_persistido(aventura)


def _datos(**kwargs: object) -> dict:
    return {**DATOS, **kwargs}


# -- E-1 ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "id_rechazable",
    ["av/sub", "campana/sub", "/abs/x", "../evil", ".", "..", " /x", "av.sub/deep"],
)
def test_e1_un_id_que_no_es_nombre_simple_de_directorio_se_rechaza(id_rechazable: str) -> None:
    """A-2: el `id` es un componente de ruta, así que un separador escribe fuera.

    Réplica exacta del criterio de `esquemas/campaña.py`: el `id` se convierte en
    `aventuras/<id>/meta.json`, así que `av/sub` escribiría `aventuras/av/sub/meta.json` y
    `/abs/x`, un camino absoluto. El contraste `id` vs directorio lo hace luego la lectura
    (`cargar_aventura`); aquí se declara la **forma** del dato.
    """
    with pytest.raises(ValidationError, match="nombre simple"):
        Aventura(**_datos(id=id_rechazable))


@pytest.mark.parametrize("id_vacio", ["", "   ", "\t"])
def test_e1_un_id_vacio_se_rechaza_aunque_sea_un_nombre_de_directorio_valido(id_vacio: str) -> None:
    """La otra mitad de E-1: `CadenaNoVacia` corta antes que el criterio de ruta.

    Va como test aparte y no como un caso más del parametrizado de arriba porque el error
    que produce es **otro** validador: los separadores los rechaza `_validar_id`, el vacío
    los rechaza el tipo anotado. Mezclarlos en un solo `match` habría obligado a elegir un
    mensaje y habría dejado la otra mitad sin asertar.
    """
    with pytest.raises(ValidationError):
        Aventura(**_datos(id=id_vacio))


# -- E-2 ----------------------------------------------------------------------


@pytest.mark.parametrize("campo", ["id", "campaña_id", "nombre"])
def test_e2_las_cadenas_del_metadato_no_pueden_ir_en_blanco(campo: str) -> None:
    """`CadenaNoVacia` rechaza vacío y también solo espacios.

    `nombre` vacío está incluido aunque §11.1 solo lo nombre: `id` y `campaña_id` son del
    mismo tipo, y un test que aserta dos de los tres sería un test con un hueco silencioso.
    """
    with pytest.raises(ValidationError):
        Aventura(**_datos(**{campo: ""}))
    with pytest.raises(ValidationError):
        Aventura(**_datos(**{campo: "   "}))


# -- E-3 ----------------------------------------------------------------------


@pytest.mark.parametrize("creado_en", ["ayer", "2026-09-14", "2026-09-14 14:03:11", "14:03"])
def test_e3_un_creado_en_sin_zona_o_sin_formato_se_rechaza(creado_en: str) -> None:
    """El `default_factory` no valida lo que llega del disco.

    `"2026-09-14"` es ISO-8601 **sin zona** y `datetime.fromisoformat` la parsea: sin el
    control de zona, un `meta.json` escrito a mano con esa fecha se cargaría como aventura
    válida y `creado_en` dejaría de ser ordenable. Réplica del validador de campaña.
    """
    with pytest.raises(ValidationError, match="creado_en"):
        Aventura(**_datos(creado_en=creado_en))


def test_e3_un_creado_en_con_desplazamiento_no_utc_se_acepta() -> None:
    """El control es de **zona**, no de UTC: no inventamos una política que nadie escribió.

    Este test es el que impide "endurecer" el validador: rechazar `+02:00` convertiría una
    preferencia de serialización en una condición de validez del dato.
    """
    aventura = Aventura(**_datos(creado_en="2026-09-14T16:03:11+02:00"))
    assert aventura.creado_en.endswith("+02:00")


# -- E-4 ----------------------------------------------------------------------


@pytest.mark.parametrize("version", [2, 0, -1, 99])
def test_e4_una_version_que_no_se_entiende_aborta_nombrando_la_migracion(version: int) -> None:
    """A-1 / C-1(a): el gate vive en el modelo y rechaza ≠ 1 **hacia arriba y abajo**.

    Un 2 en disco no es "una aventura un poco más nueva": es un formato que no sabemos
    interpretar, y releerlo como v1 corrompe en silencio. El mensaje nombra la migración
    porque es la única acción posible. Este es el rojo de **modelo** de C-1; el rojo de
    **lector** vive en `test_aventura_gestor.py` (G-5), porque pedirle el mensaje a un
    `None` tolerante es infalsable.
    """
    with pytest.raises(ValidationError, match="migración"):
        Aventura(**_datos(version_schema=version))


def test_e4_acepta_la_version_soportada_y_es_el_valor_por_defecto() -> None:
    """El blanco espejo de E-4: sin él, un validador que aborta **siempre** daría verde."""
    assert VERSION_ESQUEMA_AVENTURA == 1
    assert Aventura(**DATOS).version_schema == VERSION_ESQUEMA_AVENTURA


# -- E-5 ----------------------------------------------------------------------


def test_e5_extra_forbid_rechaza_un_campo_desconocido() -> None:
    """Un puntero a la aventura activa no puede colarse como metadato de la aventura.

    §6.1 rechaza `actualizado_en` (la historia de cambios ya es `eventos.jsonl`), cualquier
    puntero (A-6), los campos de guión (R2 con gate H1 sin cerrar) y `tono`/`mundo`/
    `nivel de juego` (`docs/esquemas/campaña.md:45`). `extra="forbid"` es lo que hace que
    esa lista de rechazos sea una propiedad del formato y no una preferencia de redacción.
    """
    for extra in (
        {"aventura_activa_id": "av-2"},
        {"actualizado_en": "2026-09-14T00:00:00+00:00"},
        {"guion": "capítulo 1"},
        {"tono": "sombrío"},
    ):
        with pytest.raises(ValidationError):
            Aventura(**_datos(**extra))


def test_e5_los_seis_campos_declarados_y_ninguno_mas() -> None:
    """El inventario del formato: exactamente los siete campos de §6.1.

    Un campo nuevo que no declare la SPEC mueve este conjunto, y ese es el punto: el
    inventario humano de campos está casado contra el modelo por un `==`.
    """
    assert set(Aventura.model_fields) == {
        "id",
        "campaña_id",
        "nombre",
        "estado",
        "creado_en",
        "version_schema",
    }


# -- E-6 ----------------------------------------------------------------------


def test_e6_el_enum_serializa_como_su_cadena_y_el_round_trip_devuelve_el_miembro() -> None:
    """A-1/E-6: el enum persistido como cadena, verificado sobre el texto **persistido**.

    No sobre `model_dump()`: lo que viaja a disco es lo que produce
    `texto_aventura_persistido`, y el round-trip tiene que devolver el **miembro** del enum
    (no su cadena) para que `aventura.estado is AventuraEstado.ACTIVA` funcione tras leer.
    """
    aventura = Aventura(**DATOS)
    assert aventura.estado is AventuraEstado.BORRADOR
    assert AventuraEstado.ACTIVA == "activa"

    texto = _texto_aventura(aventura)
    assert '"estado": "borrador"' in texto
    recargado = Aventura.model_validate_json(texto)
    assert recargado.estado is AventuraEstado.BORRADOR
    assert isinstance(recargado.estado, AventuraEstado)


def test_e6_un_estado_de_enum_desconocido_es_error_de_validacion() -> None:
    """Un `"estado": "suspendida"` en disco es un fichero que no se entiende, no un default.

    Sin el enum estricto un valor futuro se reinterpretaría como el valor por defecto y la
    aventura cambiaría de estado al leerla, que es la corrupción silenciosa que A-1 evita.
    """
    with pytest.raises(ValidationError):
        Aventura(**_datos(estado="suspendida"))
    with pytest.raises(ValidationError):
        Aventura(**_datos(estado=""))


# -- E-7 ----------------------------------------------------------------------


def test_e7_la_matriz_6x6_de_pares_coincide_con_el_literal_de_aristas() -> None:
    """A-3 / C-3: los **36** pares ordenados, contra un literal humano de **11** aristas.

    El bucle recorre `AventuraEstado × AventuraEstado` y clasifica **cada** par, así que no
    hay un par sin asertar. El literal de arriba es humano (no derivado del módulo probado):
    derivarlo de la propia tabla sería asertar que la tabla coincide consigo misma.
    """
    pares = list(itertools.product(AventuraEstado, AventuraEstado))
    legales = {(d.value, h.value) for d, h in pares if es_transicion_legal(d, h)}

    assert len(pares) == 36
    assert legales == ARISTAS_LEGALES


def test_e7_el_recuento_de_aristas_legales_no_puede_divergir_del_grafo() -> None:
    """Aserto de cordura: el **número** se aserta además del conjunto.

    Espejo de `len(ESCRITORES_ESTADO_DE_CAMPAÑA) == 6` de G-L. Sin esta línea, una tabla a
    la que le falta una arista y un literal al que le falte la misma arista darían verde: el
    recuento es lo que impide que las dos mitades se pudran juntas.
    """
    assert len(TRANSICIONES_DE_AVENTURA) == len(AventuraEstado) == 6
    assert sum(len(destinos) for destinos in TRANSICIONES_DE_AVENTURA.values()) == 11
    assert len(ARISTAS_LEGALES) == 11


def test_e7_archivada_es_terminal_y_alcanzable_desde_cualquier_otro_estado() -> None:
    """A-3: `ARCHIVADA` no tiene salida, y **todos** los demás pueden archivar.

    Las dos mitades son independientes: una tabla con `ARCHIVADA` con una arista saliente, o
    con un estado del que no se pueda archivar, mueve exactamente uno de los dos asserts.
    """
    assert TRANSICIONES_DE_AVENTURA[AventuraEstado.ARCHIVADA] == frozenset()
    # `ARISTAS_LEGALES` guarda **cadenas** (es un literal humano), así que el origen del par
    # es el que se proyecta: los cinco estados desde los que se puede archivar.
    assert {d for d, h in ARISTAS_LEGALES if h == "archivada"} == {
        "borrador",
        "generada",
        "activa",
        "pausada",
        "completada",
    }


# -- E-8 ----------------------------------------------------------------------


def _cuerpo_de_consulta() -> ast.FunctionDef:
    """El `FunctionDef` de `es_transicion_legal` leído **de su fichero fuente**."""
    import dm_agent.esquemas.aventura as modulo

    ruta = Path(modulo.__file__)
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef) and nodo.name == "es_transicion_legal":
            return nodo
    raise AssertionError("no existe `es_transicion_legal` en el módulo del esquema")


def test_e8_la_consulta_de_transicion_no_toca_el_sistema_de_ficheros_por_ast() -> None:
    """Mitad AST de E-8: el cuerpo no llama a escritura cruda ni a exploración, y **sí** ve la tabla.

    Las dos mitades van juntas: un cuerpo vacío pasaría la primera mitad y fallaría la
    segunda. El escritor crudo de la meta se añade como nombre de **atributo**
    (`self.escribir_…` es `ast.Attribute`, no `ast.Name`), así que va por literal de nombre
    y no solo por la lista de primitivos que la auditoría casa con `ast.Name`.
    """
    func = _cuerpo_de_consulta()
    llamadas = {
        (n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
        for n in ast.walk(func)
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
    }
    nombres = {n.id for n in ast.walk(func) if isinstance(n, ast.Name)}
    rutas = {n.attr for n in ast.walk(func) if isinstance(n, ast.Attribute)}

    assert not (llamadas & set(_PRIMITIVAS_PROHIBIDAS))
    assert not (llamadas & {"glob", "open"})
    assert not (nombres & {"Path"})
    assert not (rutas & {"read_text", "write_text", "read_bytes", "write_bytes"})
    # Y la otra mitad: la tabla de aristas **es** lo que consulta.
    assert "TRANSICIONES_DE_AVENTURA" in nombres


def test_e8_la_consulta_es_conductualmente_pura_contra_una_raiz_inexistente(
    tmp_path: Path,
) -> None:
    """Mitad conductual de E-8: mismo resultado **y** cero ficheros creados.

    «Mismo resultado tras mutar nada» era infalsable (así lo fija §11.1 E-8): lo que se
    comprueba es que la llamada no crea nada, **medido contra el directorio temporal aislado
    del banco de pruebas**.

    Que la consulta sea de dos argumentos y no reciba un gestor **es** el diseño (§6.2: una
    consulta sobre la tabla de aristas, sin estado que leer), así que la parte conductual no
    puede «llamar al gestor»: lo que se aserta es el invariante que la hace segura — que el
    ciclo se decide **sin disco**, y por lo tanto el conmutador no puede tener una segunda
    fuente de verdad ni una ruta que escribir. Un `es_transicion_legal` que abriera un
    `meta.json` dejaría aquí un fichero donde antes no había ninguno.
    """
    from dm_agent.estado.gestor import GestorEstado

    raiz = tmp_path / "storage"
    inexistente = GestorEstado(raiz)

    antes = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    resultado_antes = es_transicion_legal(AventuraEstado.BORRADOR, AventuraEstado.ACTIVA)
    resultado_despues = es_transicion_legal(AventuraEstado.BORRADOR, AventuraEstado.ACTIVA)
    otra = es_transicion_legal(AventuraEstado.GENERADA, AventuraEstado.ACTIVA)
    despues = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))

    assert resultado_antes is False
    assert resultado_despues is resultado_antes
    assert otra is True
    # Cero ficheros creados: ni el directorio de campañas aparece, ni el árbol cambia.
    assert antes == [] == despues
    assert not Path(raiz / ("campa" + chr(241) + "as")).exists()
    # Y la raíz inexistente sigue inexistente tras consultar el ciclo: la consulta no crea la
    # campaña "para poder leerla".
    assert inexistente.existe_campaña("campana_demo") is False
    assert not raiz.exists()


# -- E-9 ----------------------------------------------------------------------


def test_e9_reexport_desde_el_paquete_de_esquemas() -> None:
    """Smoke de reexport: mitiga R-5, que **ninguna** guarda aserta `esquemas.__all__`.

    El riesgo es real y no teórico: los cinco nombres son API pública (§12) y olvidar el
    reexport no es rojo para nadie. Por eso este test existe, y por eso no se añade una
    guarda sobre `__all__`: sería un vocabulario humano sin `==` contra el árbol, el patrón
    que G-E1 existe para cazar.
    """
    from dm_agent import esquemas

    for nombre in (
        "Aventura",
        "AventuraEstado",
        "TRANSICIONES_DE_AVENTURA",
        "es_transicion_legal",
        "VERSION_ESQUEMA_AVENTURA",
    ):
        assert nombre in esquemas.__all__
        assert hasattr(esquemas, nombre)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
