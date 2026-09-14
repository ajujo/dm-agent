"""R1-01 §16.2 — el contenedor en `GestorEstado`: rutas, lectura estricta y escritor.

`meta.json` es la única autoridad nueva que introduce el ticket (§1.5): el nombre de
la campaña y la versión de esquema que entiende. Dos cosas lo hacen distinto de los
ficheros que ya posee `GestorEstado`:

* **Tiene gate de versión.** `Ficha` y `EstadoPartida` aceptan cualquier
  `version_schema`; `Campaña` no, así que `cargar_campaña` aborta ante un formato que
  no entiende en lugar de reinterpretarlo como v1.
* **No puede escribirse sin validación.** `escribir_meta_por_texto` es el único punto
  que toca el fichero y solo recibe texto ya validado y huellado, igual que
  `escribir_estado_partida_por_texto`; el primitivo atómico en crudo está prohibido
  fuera del dueño (R4) y llamarlo desde otro módulo lo ve G-L.

Los cinco estados de error de §8 se prueban aquí, incluido el que fija I-5: un
directorio sin `meta.json` es una campaña **no registrada**, no una campaña corrupta.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.estado.gestor import (
    ErrorEstadoInvalido,
    ErrorEstadoNoEncontrado,
    GestorEstado,
    texto_meta_persistido,
)

CAMP = "campana_nueva"


def _escribir_meta(gestor: GestorEstado, campaña: Campaña) -> Path:
    """Montaje de escenario: el escritor sin auditoría, como `escribir_ficha_por_texto`."""
    return gestor.escribir_meta_por_texto(campaña.id, texto_meta_persistido(campaña))


def test_ruta_meta_vive_en_la_raiz_de_la_campana(tmp_path: Path) -> None:
    """§5.4: la ruta la publica el dueño del fichero; la usan el conmutador y los tests."""
    gestor = GestorEstado(tmp_path)
    assert gestor.ruta_meta(CAMP) == tmp_path / "campañas" / CAMP / "meta.json"


def test_un_directorio_sin_meta_es_una_campana_no_registrada(tmp_path: Path) -> None:
    """I-5 / C-7: `existe_campaña` no cambia de semántica y el error nombra migración.

    El error no puede decir "corrupto": un directorio sin `meta.json` es una de las
    cuatro campañas que hoy hay en `storage/`, y las cuatro son legítimas. Decir
    "corrupta" convertiría un dato sin registrar en un fallo de integridad y tentaría
    a alguien a "repararlo" escribiéndole un `meta.json` a mano.
    """
    gestor = GestorEstado(tmp_path)
    (gestor.ruta_campaña(CAMP) / "fichas").mkdir(parents=True)

    assert gestor.existe_campaña(CAMP) is True
    assert gestor.ruta_meta(CAMP).exists() is False
    with pytest.raises(ErrorEstadoNoEncontrado, match="migración") as excinfo:
        gestor.cargar_campaña(CAMP)
    assert "corrupt" not in str(excinfo.value).lower()


def test_un_meta_ilegible_es_error_invalido_y_no_no_encontrado(tmp_path: Path) -> None:
    """§8: distinguimos "no está" de "está y no decodifica" (patrón `_cargar_modelo`)."""
    gestor = GestorEstado(tmp_path)
    gestor.ruta_meta(CAMP).parent.mkdir(parents=True)
    gestor.ruta_meta(CAMP).write_text("{ esto no es json", encoding="utf-8")

    with pytest.raises(ErrorEstadoInvalido):
        gestor.cargar_campaña(CAMP)


def test_un_meta_con_campo_de_mas_es_error_invalido(tmp_path: Path) -> None:
    """`extra="forbid"` en el esquema se convierte en el error de gestor, no en un `ValidationError`."""
    gestor = GestorEstado(tmp_path)
    _escribir_meta(gestor, Campaña(id=CAMP, nombre="Demo"))
    crudo = json.loads(gestor.ruta_meta(CAMP).read_text(encoding="utf-8"))
    crudo["aventura_activa_id"] = "av_1"
    gestor.ruta_meta(CAMP).write_text(json.dumps(crudo), encoding="utf-8")

    with pytest.raises(ErrorEstadoInvalido):
        gestor.cargar_campaña(CAMP)


def test_un_meta_de_version_futura_aborta_nombrando_migracion(tmp_path: Path) -> None:
    """§12: el gate está en el esquema, así que la lectura estricta lo aplica gratis."""
    gestor = GestorEstado(tmp_path)
    _escribir_meta(gestor, Campaña(id=CAMP, nombre="Demo"))
    crudo = json.loads(gestor.ruta_meta(CAMP).read_text(encoding="utf-8"))
    crudo["version_schema"] = VERSION_ESQUEMA_CAMPAÑA + 1
    gestor.ruta_meta(CAMP).write_text(json.dumps(crudo), encoding="utf-8")

    with pytest.raises(ErrorEstadoInvalido, match="migración"):
        gestor.cargar_campaña(CAMP)


def test_un_meta_del_directorio_equivocado_es_error_invalido(tmp_path: Path) -> None:
    """I-2 por lectura: el `id` del fichero tiene que ser el nombre del directorio.

    Es la única manera de pillar un `meta.json` copiado de otra campaña, que es justo
    lo que haría una recuperación mal cableada: dos campañas con el mismo `id` interno
    y ninguna manera de saber cuál manda.
    """
    gestor = GestorEstado(tmp_path)
    destino = gestor.ruta_meta(CAMP)
    destino.parent.mkdir(parents=True)
    destino.write_text(
        texto_meta_persistido(Campaña(id="otra_campana", nombre="Demo")), encoding="utf-8"
    )

    with pytest.raises(ErrorEstadoInvalido, match="directorio equivocado"):
        gestor.cargar_campaña(CAMP)


def test_escribir_meta_deja_exactamente_el_texto_del_serializador(tmp_path: Path) -> None:
    """§5.3/I-7: lo que se escribe es byte a byte lo que `_validar` huelló."""
    gestor = GestorEstado(tmp_path)
    campaña = Campaña(id=CAMP, nombre="La cueva del cristal")
    texto = texto_meta_persistido(campaña)

    destino = gestor.escribir_meta_por_texto(campaña.id, texto)

    assert destino == gestor.ruta_meta(CAMP)
    assert destino.read_bytes() == texto.encode("utf-8")
    assert gestor.cargar_campaña(CAMP) == campaña


def test_el_snapshot_mas_reciente_contiene_los_bytes_anteriores(tmp_path: Path) -> None:
    """§16.2: el respaldo es lo que había antes de sobrescribir, no el valor nuevo.

    Se lee el backup en lugar de contar escrituras: el criterio de
    `test_transicion_tools.py` para el mismo contrato en las fichas. Un snapshot del
    texto nuevo sería un backup que no recupera nada.
    """
    gestor = GestorEstado(tmp_path, snapshots=True)
    primera = Campaña(id=CAMP, nombre="Primera")
    _escribir_meta(gestor, primera)
    segunda = Campaña(id=CAMP, nombre="Segunda")
    _escribir_meta(gestor, segunda)

    directorio = gestor.ruta_campaña(CAMP) / "snapshots"
    copias = sorted(directorio.glob("meta_*.json"))
    assert len(copias) == 1, f"snapshots esperados 1, hay {len(copias)}"
    assert copias[0].read_bytes() == texto_meta_persistido(primera).encode("utf-8")


def test_un_meta_sin_fichas_ni_combates_es_una_campana_valida(tmp_path: Path) -> None:
    """El contenedor no exige contenido: sus cinco datos autoritativos son independientes."""
    gestor = GestorEstado(tmp_path)
    _escribir_meta(gestor, Campaña(id=CAMP, nombre="Solo el contenedor"))

    assert gestor.cargar_campaña(CAMP).nombre == "Solo el contenedor"
    assert gestor.listar_fichas(CAMP) == []


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
