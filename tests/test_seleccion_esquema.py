"""R1-04 §4.6 — esquema `CampañaSeleccionada` (el artefacto de selección persistente).

El artefacto `storage/seleccion_campana.json` fija la campaña elegida para que la
elección sobreviva entre arranques sin depender de `--campaña` ni del fallback legacy
`campaña_activa`. Es un esquema **nuevo** —no reusa `Campaña`— y versionado con el mismo
gate estricto que `meta.json`: `version_schema` distinto de 1 aborta nombrando la
migración, y el `campaña_id` es un nombre simple porque se resuelve a `campañas/<id>/`.

Los cinco casos de §13.3 (T-ES-1..T-ES-5): round-trip del serializador único · versión 2
y 0 rechazadas nombrando la migración · `extra="forbid"` · regla de nombre simple
separada del vacío de `CadenaNoVacia` · exactamente dos campos, sin `actualizado_en`.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dm_agent.esquemas.seleccion_campana import (
    VERSION_ESQUEMA_SELECCION,
    CampañaSeleccionada,
    texto_seleccion_persistido,
)

DATOS = {"campaña_id": "campana_demo"}


def test_el_round_trip_del_serializador_devuelve_el_mismo_texto() -> None:
    """T-ES-1: `texto_seleccion_persistido` es el contrato, no un helper de formato.

    Validar y escribir usan los mismos bytes: si quien valida serializara por su cuenta,
    el fichero en disco y lo validado dejarían de coincidir. `model_validate_json`
    recupera el modelo y el texto vuelve byte a byte (patrón `texto_meta_persistido`).
    """
    seleccion = CampañaSeleccionada(**DATOS)
    texto = texto_seleccion_persistido(seleccion)
    # El contrato es `model_dump_json(indent=2)` en bytes exactos: sin este aserto, la
    # prueba se satisfaría con `indent=4` o compacto y no fijaría el formato del dueño
    # (regla 6 de la SPEC: asertos sobre el texto del dueño, no sobre un serializador
    # cualquiera del llamador).
    assert texto == seleccion.model_dump_json(indent=2)
    assert CampañaSeleccionada.model_validate_json(texto) == seleccion
    assert texto_seleccion_persistido(CampañaSeleccionada.model_validate_json(texto)) == texto


def test_una_version_futura_aborta_nombrando_la_migracion() -> None:
    """T-ES-2 (arriba): un 2 en disco no es "casi v1", es un formato que no se entiende.

    Releerlo como v1 corrompería en silencio; el mensaje nombra la migración porque es la
    única acción posible (patrón `Campaña._validar_version`).
    """
    with pytest.raises(ValidationError, match="migración"):
        CampañaSeleccionada(**DATOS, version_schema=2)


def test_una_version_cero_o_invalida_aborta_nombrando_la_migracion() -> None:
    """T-ES-2 (abajo): se rechaza cualquier valor ≠ 1, no solo > 1.

    Un 0 o un negativo denuncian un escritor roto, no una versión antigua soportada: no
    hay formato previo del que migrar, R1-04 introduce el formato.
    """
    with pytest.raises(ValidationError, match="migración"):
        CampañaSeleccionada(**DATOS, version_schema=0)


def test_la_version_aborta_aunque_otro_campo_tambien_sea_invalido() -> None:
    """T-ES-2 (simultáneo): `version_schema=2` **y** `campaña_id` inválido ⇒ sigue nombrando «migración».

    Corrección descubierta en la revisión adversarial de W1: el gate de versión era un
    `model_validator(mode="after")` y pydantic **no lo ejecuta** si un validador de campo ya
    falló, así que este payload perdía «migración» y solo veía el error del id. La SPEC cerró
    el comportamiento observable («cualquier versión ≠ 1 nombra migración»); un
    `field_validator("version_schema")` lo garantiza también ante errores simultáneos, sin
    cambiar el schema ni la decisión de producto. El mensaje conserva además el motivo del id.
    """
    with pytest.raises(ValidationError) as excinfo:
        CampañaSeleccionada(campaña_id="a/b", version_schema=2)

    detalle = str(excinfo.value)
    assert "migración" in detalle
    assert "nombre simple" in detalle


def test_extra_forbid_rechaza_un_campo_desconocido() -> None:
    """T-ES-3: un campo escrito a mano no puede colarse como parte del contrato.

    Sin `extra="forbid"` alguien añadiría hoy un `aventura_activa_id` contra v1 y quien
    leyera el artefacto lo aceptaría sin validarlo.
    """
    with pytest.raises(ValidationError):
        CampañaSeleccionada(**DATOS, aventura_activa_id="x")


def test_un_campana_id_que_no_es_nombre_simple_se_rechaza() -> None:
    """T-ES-4 (regla de nombre simple, §4.6).

    El `campaña_id` se resuelve a `campañas/<id>/`, así que un id con separadores escribe
    fuera del contenedor. Se replica la **regla** de `Campaña._validar_id` (no se importa
    el validador, que crearía acoplamiento entre esquemas).
    """
    with pytest.raises(ValidationError, match="nombre simple"):
        CampañaSeleccionada(campaña_id="a/b")
    with pytest.raises(ValidationError, match="nombre simple"):
        CampañaSeleccionada(campaña_id="../evil")
    with pytest.raises(ValidationError, match="nombre simple"):
        CampañaSeleccionada(campaña_id="/abs")
    with pytest.raises(ValidationError, match="nombre simple"):
        CampañaSeleccionada(campaña_id=".")
    with pytest.raises(ValidationError, match="nombre simple"):
        CampañaSeleccionada(campaña_id="..")


def test_un_campana_id_vacio_lo_atrapa_cadena_no_vacia() -> None:
    """T-ES-4 (vacío, **separado** del nombre simple, §13.3 H-5).

    `""` lo atrapa `CadenaNoVacia` **antes** que el validador de nombre simple: agruparlo
    bajo «nombre simple» daría un falso rojo. Los dos casos se asertan por separado.
    """
    with pytest.raises(ValidationError, match="no puede estar vacío"):
        CampañaSeleccionada(campaña_id="")


def test_no_existe_actualizado_en_ni_ningun_otro_campo() -> None:
    """T-ES-5: exactamente `{version_schema, campaña_id}` (D-4).

    Sin `actualizado_en`: no hay requisito real que lo necesite y un timestamp no
    sustituye un log. Un campo sin escritor y lector identificables hoy sería la
    ampliación «por si acaso» que AGENTS.md §15 prohíbe.
    """
    assert VERSION_ESQUEMA_SELECCION == 1
    assert set(CampañaSeleccionada.model_fields) == {"version_schema", "campaña_id"}


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
