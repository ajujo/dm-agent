"""R1-04 §4.3, §4.6, §13.3 — escritura y lectura del artefacto de selección (W1).

`storage/seleccion_campana.json` es el artefacto que fija la campaña elegida. Este
banco prueba el **dueño único** (`estado/seleccion.py`): su lector, su escritor, sus
errores y su forma de escribir (atómica, con los bytes del dueño del formato).

Los seis casos de §13.3 (T-SEL-1..T-SEL-6): ausente ⇒ `None` · JSON ilegible ⇒
`ErrorSeleccionInvalida` nombrando la ruta · versión no entendida ⇒ «migración» ·
`campaña_id` no simple ⇒ «nombre simple» · escritura atómica con el texto del dueño ·
sobrescritura permitida. La fixture es siempre un `tmp_path` (AGENTS.md §16: nunca
`storage/`).

La whitelist de G-S no se prueba aquí: `tests/test_auditoria_rutas_mutacion.py` (G-S)
protege el contrato estructural del dueño. Este banco protege su conducta.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada, texto_seleccion_persistido
from dm_agent.estado.seleccion import (
    RUTA_SELECCION,
    ErrorResolucionCampaña,
    ErrorSeleccionInvalida,
    cargar_seleccion_de_campaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)

DATOS = {"campaña_id": "campana_demo"}


def test_sel_1_ausente_devuelve_none(tmp_path: Path) -> None:
    """T-SEL-1: no existe el fichero ⇒ `None`, y no es un error.

    La ausencia de selección es un estado **legítimo** (el primer arranque), no una
    anomalía: el resolver de W3 decide después por precedencia. Confundir «no hay
    selección» con «la selección está rota» obligaría a inventar un artefacto vacío en
    el primer arranque.
    """
    assert cargar_seleccion_de_campaña(tmp_path) is None


def test_sel_2_json_ilegible_nombra_la_ruta(tmp_path: Path) -> None:
    """T-SEL-2: un fichero que no es JSON ⇒ `ErrorSeleccionInvalida` nombrando la ruta.

    El mensaje tiene que decir **dónde** (la ruta del artefacto) porque la acción es
    sobre ese fichero concreto: borrarlo o reescribirlo. Sin la ruta, el aviso obliga a
    adivinar cuál de los ficheros de `storage/` está roto.
    """
    ruta = ruta_seleccion(tmp_path)
    ruta.write_text("{ esto no es json", encoding="utf-8")

    with pytest.raises(ErrorSeleccionInvalida) as excinfo:
        cargar_seleccion_de_campaña(tmp_path)

    assert str(ruta) in str(excinfo.value)
    assert RUTA_SELECCION in str(excinfo.value)


def test_sel_3_version_no_entendida_nombra_la_migracion(tmp_path: Path) -> None:
    """T-SEL-3: `version_schema=2` en disco ⇒ `ErrorSeleccionInvalida` «migración».

    El gate de versión vive en el esquema (`CampañaSeleccionada._validar_version`) y el
    lector **lo reutiliza** en vez de comparar la versión por su cuenta: si el lector
    tuviera su propia política habría dos fuentes de verdad de la versión del fichero, y
    la del modelo seguiría siendo la que nadie consulta. Por eso el mensaje que sobrevive
    es el del esquema, que nombra la migración.
    """
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 2, "campaña_id": "campana_demo"}), encoding="utf-8"
    )

    with pytest.raises(ErrorSeleccionInvalida, match="migración"):
        cargar_seleccion_de_campaña(tmp_path)


def test_sel_3b_campo_de_menos_nombra_la_migracion(tmp_path: Path) -> None:
    """T-SEL-3b: un artefacto **sin** `campaña_id` ⇒ `ErrorSeleccionInvalida` «migración».

    SPEC §4.6 mete el «campo de más o de menos» en la **misma fila** que `version_schema ≠ 1`,
    y esa fila exige que el mensaje nombre «migración». El validador de versión del modelo no
    interviene aquí —pydantic responde `missing`—, así que el mensaje del dueño tiene que
    nombrar la acción: un artefacto con la forma equivocada es un formato que no entendemos,
    y la única salida es migrarlo (o reescribirlo).
    """
    ruta_seleccion(tmp_path).write_text(json.dumps({"version_schema": 1}), encoding="utf-8")

    with pytest.raises(ErrorSeleccionInvalida, match="migración") as excinfo:
        cargar_seleccion_de_campaña(tmp_path)

    # Nombra también el campo que falta: la acción es sobre ese dato, no sobre el fichero en
    # abstracto.
    assert "campaña_id" in str(excinfo.value)


def test_sel_3c_campo_de_mas_nombra_la_migracion(tmp_path: Path) -> None:
    """T-SEL-3c: un artefacto **con campo de más** ⇒ `ErrorSeleccionInvalida` «migración».

    Mismo caso de §4.6 que el anterior por el otro lado (`extra="forbid"`): un campo escrito a
    mano contra v1 no es metadato, es un esquema que no entendemos. Agrupar este caso con el de
    `campaña_id` inválido daría un falso mensaje —aquí no hay nada que «corregir en el id»—, así
    que su acción es la de la fila «schema/version incorrecta»: migrar.
    """
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": "campana_demo", "extra": 1}),
        encoding="utf-8",
    )

    with pytest.raises(ErrorSeleccionInvalida, match="migración"):
        cargar_seleccion_de_campaña(tmp_path)


def test_sel_4_campana_id_invalido_nombra_la_regla_de_nombre_simple(tmp_path: Path) -> None:
    """T-SEL-4: `campaña_id="a/b"` en disco ⇒ `ErrorSeleccionInvalida` «nombre simple».

    El id se resuelve a `campañas/<id>/`, así que un id con separadores describe un camino
    fuera del contenedor. El validador del esquema lo rechaza y el lector traduce el
    `ValidationError` a su error de estado **conservando el motivo**: el mensaje dice que
    el id tiene que ser un nombre simple, que es la acción («corrige el id»).
    """
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": "a/b"}), encoding="utf-8"
    )

    with pytest.raises(ErrorSeleccionInvalida, match="nombre simple") as excinfo:
        cargar_seleccion_de_campaña(tmp_path)

    # Y **no** nombra la migración: este fallo es de forma del dato (fila propia de §4.6), no
    # de esquema/versión. Decirle «migración» al usuario lo mandaría a la acción equivocada.
    assert "migración" not in str(excinfo.value)


def test_sel_4b_campo_de_mas_y_id_invalido_nombra_ambas_acciones(tmp_path: Path) -> None:
    """T-SEL-4b: carga **mixta** (campo de más **y** id inválido) ⇒ nombra «migración» y «nombre simple».

    El fallo de esquema se detecta **por tipo de error**, no por el texto global. Un artefacto
    con un campo de más **y** un `campaña_id` con separadores tiene a la vez un fallo de la fila
    «schema/version incorrecta» (campo de más ⇒ «migración») y uno de forma del dato (id ⇒
    «nombre simple»). Mirar el texto global suprimía «migración» en este caso mixto, que es un
    fallo de esquema igual; aquí se aserta que ambos motivos conviven, sin que uno borre al otro.
    """
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": "a/b", "extra": 1}),
        encoding="utf-8",
    )

    with pytest.raises(ErrorSeleccionInvalida) as excinfo:
        cargar_seleccion_de_campaña(tmp_path)

    detalle = str(excinfo.value)
    assert "migración" in detalle, (
        "el fallo de esquema (campo de más) tiene que nombrar la migración"
    )
    assert "nombre simple" in detalle, "el motivo del id inválido no se puede perder"


def test_sel_4c_campana_id_vacio_nombra_la_regla_de_cadena_no_vacia(tmp_path: Path) -> None:
    """T-SEL-4c: `campaña_id=""` en disco ⇒ `ErrorSeleccionInvalida` «no puede estar vacío».

    El vacío lo atrapa `CadenaNoVacia` **antes** que el validador de nombre simple (§13.3 H-5),
    así que su mensaje es el propio de esa regla y **no** el de «nombre simple» ni el de
    «migración». Se aserta explícitamente para no dejar sin cobertura la tercera fila de la
    tabla de lectura de §4.6.
    """
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": ""}), encoding="utf-8"
    )

    with pytest.raises(ErrorSeleccionInvalida) as excinfo:
        cargar_seleccion_de_campaña(tmp_path)

    detalle = str(excinfo.value)
    assert "no puede estar vacío" in detalle
    assert "migración" not in detalle


def test_sel_4d_version_incorrecta_y_id_invalido_nombra_ambas_acciones(tmp_path: Path) -> None:
    """T-SEL-4d: `version_schema=2` **y** `campaña_id` inválido ⇒ nombra «migración» y «nombre simple».

    El gate de versión es un `field_validator`, así que su error se emite aunque el id también
    falle (antes era un `model_validator` que pydantic saltaba ante un campo inválido, y este
    payload perdía «migración»). El lector clasifica el fallo de esquema por **campo**
    (`version_schema`), no por el texto global, así que ambos motivos conviven.
    """
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 2, "campaña_id": "a/b"}), encoding="utf-8"
    )

    with pytest.raises(ErrorSeleccionInvalida) as excinfo:
        cargar_seleccion_de_campaña(tmp_path)

    detalle = str(excinfo.value)
    assert "migración" in detalle, "un version_schema ≠ 1 tiene que nombrar la migración"
    assert "nombre simple" in detalle, "el motivo del id inválido no se puede perder"


def test_sel_5_escritura_atomica_y_texto_del_dueno(tmp_path: Path) -> None:
    """T-SEL-5: no queda `.tmp`; el contenido es **exactamente** el texto del dueño.

    Dos asertos, cada uno con su porqué:

    * **`.tmp` ausente:** la escritura pasa por `estado/io._escribir_json_atomico` (tmp +
      fsync + replace). Un `open(...).write()` crudo dejaría el artefacto a medias si el
      proceso muere entre el truncado y el contenido, y el lector siguiente leería un
      JSON truncado.
    * **bytes exactos:** el predicado es contra `texto_seleccion_persistido`, el
      serializador del dueño del formato, y **no** contra un `model_dump_json()` del
      llamador. Si cada ruta serializara por su cuenta, lo que se valida y lo que queda
      en disco dejarían de coincidir (misma doctrina que `texto_meta_persistido`).

    La ruta física es `raiz / "seleccion_campana.json"` —ASCII, decisión A-1—: se aserta
    que no existe el fichero con la eñe en el nombre.
    """
    seleccion = CampañaSeleccionada(**DATOS)
    ruta = guardar_seleccion_de_campaña(tmp_path, seleccion)

    assert ruta == tmp_path / RUTA_SELECCION
    assert ruta.name == "seleccion_campana.json"
    assert not (tmp_path / "seleccion_campaña.json").exists()
    assert list(tmp_path.glob("*.tmp")) == []
    assert ruta.read_text(encoding="utf-8") == texto_seleccion_persistido(seleccion)


def test_sel_6_sobrescritura_permitida_un_solo_fichero(tmp_path: Path) -> None:
    """T-SEL-6: la segunda escritura cambia el id y **no** duplica el artefacto.

    La selección es **mutable a propósito**: `--campaña` la reescribe cada vez que se pide
    otra campaña (§5.4.1). El escritor tiene que permitir la sobrescritura y dejar un solo
    fichero: dos artefactos de selección serían dos fuentes de verdad de la campaña activa.
    """
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="campana_a"))
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id="campana_b"))

    assert cargar_seleccion_de_campaña(tmp_path) == CampañaSeleccionada(campaña_id="campana_b")
    assert sorted(p.name for p in tmp_path.iterdir()) == [RUTA_SELECCION]


def test_sel_error_resolucion_es_de_la_familia_de_estado() -> None:
    """El error de resolución (familia (b), D-10) existe ya en esta capa.

    Se define aquí —no en W3— porque es error de **esta** capa: la CLI lo captura más
    adelante (§5.4.3) y necesita que exista con su linaje. Deriva de `ErrorEstado`, y no
    de `ErrorLLM`, que es la razón por la que el `except ErrorLLM` actual no lo atraparía.
    """
    from dm_agent.estado.gestor import ErrorEstado

    assert issubclass(ErrorSeleccionInvalida, ErrorEstado)
    assert issubclass(ErrorResolucionCampaña, ErrorEstado)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
