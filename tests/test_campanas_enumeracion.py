"""R1-04 §5.1 — enumeración de campañas registradas en `GestorEstado`.

R1-04 necesita distinguir tres estados de un directorio bajo `campañas/` para resolver la
campaña activa sin fallback silencioso (§5.3) y para construir mensajes accionables (§5.5):

* **registrada** — directorio **con** `meta.json` que `cargar_campaña` puede leer; aparece en
  `listar_campañas()`.
* **legacy** — directorio **sin** `meta.json` (`existe_campaña` es `True`, `cargar_campaña`
  levanta `ErrorEstadoNoEncontrado`); **no** aparece en ninguna de las dos listas, porque su
  registro es R1-06 y enumerarla como corrupta tentaría a «repararla» a mano.
* **corrupta** — directorio con un `meta.json` que **no se entiende** (JSON roto, esquema
  inválido, versión futura, `id` ≠ directorio); aparece en `campañas_ilegibles()` y **no** en
  `listar_campañas()`. Su reparación es R1-05.

La enumeración existe para **validar y para mensajes accionables**, no para UX (§0.3.3), y es
estrictamente **read-only**: cero escrituras, cero eventos, cero mutación de `storage/`.

Precedente que ambos métodos espejan (§8.3): `listar_fichas` devuelve ids `sorted`, y
`aventuras_ilegibles` devuelve **rutas** (`list[Path]`), no pares `(id, motivo)` — H-4 fija que
el motivo lo deriva quien presenta el mensaje, no el enumerador.

Los casos de §13.3 (T-RES-1, T-RES-2) más las distinciones que el PLAN exige probar: cero
campañas, varias registradas (orden determinista), esquema inválido, `id` ≠ directorio, mezcla
válida+legacy+corrupta, fichero suelto bajo `campañas/`, y el selector global fuera de la
enumeración.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dm_agent.esquemas import Campaña
from dm_agent.estado.gestor import (
    ErrorEstadoInvalido,
    GestorEstado,
    texto_meta_persistido,
)

REGISTRADA = "campana_registrada"
LEGACY = "campana_legacy"
CORRUPTA = "campana_corrupta"


def _gestor(tmp_path: Path) -> GestorEstado:
    """Gestor sobre una raíz aislada (`tmp_path`), nunca `storage/` (AGENTS.md §16)."""
    return GestorEstado(tmp_path)


def _registrar(gestor: GestorEstado, campaña_id: str) -> Path:
    """Monta una campaña **registrada**: escribe un `meta.json` válido por el escritor sin auditoría.

    Mismo montaje que `tests/test_campaña_gestor.py`: `escribir_meta_por_texto` +
    `texto_meta_persistido`. El escritor crea el directorio de la campaña, así que no hace
    falta un `mkdir` previo.
    """
    campaña = Campaña(id=campaña_id, nombre=f"Campaña {campaña_id}")
    return gestor.escribir_meta_por_texto(campaña_id, texto_meta_persistido(campaña))


def _montar_legacy(gestor: GestorEstado, campaña_id: str) -> Path:
    """Monta una campaña **legacy**: directorio de campaña **sin** `meta.json` (R1-06)."""
    directorio = gestor.ruta_campaña(campaña_id) / "fichas"
    directorio.mkdir(parents=True)
    return gestor.ruta_campaña(campaña_id)


def _montar_corrupta(gestor: GestorEstado, campaña_id: str, texto: str) -> Path:
    """Monta una campaña **corrupta**: `meta.json` que no se entiende (aquí, texto no-JSON)."""
    ruta = gestor.ruta_meta(campaña_id)
    ruta.parent.mkdir(parents=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def test_t_res_1_solo_la_registrada_es_campaña_y_solo_la_corrupta_es_ilegible(
    tmp_path: Path,
) -> None:
    """T-RES-1: registrada / legacy / corrupta se reparten en las dos listas sin solaparse.

    Montaje con aserto primero: los tres directorios existen y son distinguibles por su
    `meta.json`. Sin el aserto, un montaje roto daría un verde indistinguible de la virtud.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _montar_legacy(gestor, LEGACY)
    ruta_corrupta = _montar_corrupta(gestor, CORRUPTA, "{ esto no es JSON")

    # Aserto de montaje: los tres directorios están en disco.
    assert gestor.ruta_campaña(REGISTRADA).is_dir()
    assert gestor.ruta_campaña(LEGACY).is_dir()
    assert gestor.ruta_campaña(CORRUPTA).is_dir()

    assert gestor.listar_campañas() == [REGISTRADA]
    assert gestor.campañas_ilegibles() == [ruta_corrupta]


def test_t_res_1_la_legacy_no_esta_en_ninguna_de_las_dos_listas(tmp_path: Path) -> None:
    """La legacy se distingue de la corrupta: un directorio sin `meta.json` **no** es una corrupción.

    Si `campañas_ilegibles()` incluyera la legacy, R1-05 (reparar `meta.json`) la trataría como
    dañada y R1-06 (registrar heredadas) perdería su trabajo. El error lo fija I-5: sin `meta.json`
    es «campaña no registrada», no un fallo de integridad.
    """
    gestor = _gestor(tmp_path)
    _montar_legacy(gestor, LEGACY)

    assert gestor.existe_campaña(LEGACY) is True
    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == []


def test_t_res_2_el_selector_global_no_es_una_campaña(tmp_path: Path) -> None:
    """T-RES-2 / §4.1: `storage/seleccion_campana.json` es un fichero suelto, nunca una campaña.

    La enumeración recorre **directorios** bajo `campañas/`. El artefacto del selector vive en la
    raíz de `storage/` y no es un directorio de campaña; si apareciera, el resolver confundiría el
    puntero con un contenedor.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    (tmp_path / "seleccion_campana.json").write_text(
        json.dumps({"version_schema": 1, "campaña_id": REGISTRADA}), encoding="utf-8"
    )

    assert gestor.listar_campañas() == [REGISTRADA]
    assert (tmp_path / "seleccion_campana.json").is_file()


def test_sin_directorio_de_campañas_ambas_listas_estan_vacias(tmp_path: Path) -> None:
    """Sin `campañas/` (o vacío) ⇒ `[]` y `[]`: es una pregunta, no una puerta productiva.

    Espeja `listar_fichas`/`listar_aventuras`: la ausencia del directorio devuelve la lista vacía
    y **nunca** lanza, porque quien pregunta («¿qué campañas hay?») no ha pedido una campaña.
    """
    gestor = _gestor(tmp_path)

    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == []

    (tmp_path / "campañas").mkdir()
    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == []


def test_varias_registradas_se_devuelven_ordenadas(tmp_path: Path) -> None:
    """Orden determinista: `sorted` de los ids, como `listar_fichas` (§8.3)."""
    gestor = _gestor(tmp_path)
    for campaña_id in ("zeta", "alfa", "media"):
        _registrar(gestor, campaña_id)

    assert gestor.listar_campañas() == ["alfa", "media", "zeta"]
    assert gestor.campañas_ilegibles() == []


def test_un_meta_con_campo_de_mas_es_corrupta_no_legacy(tmp_path: Path) -> None:
    """Un `meta.json` con campo de más ⇒ corrupta (`ErrorEstadoInvalido`), no legacy.

    `extra="forbid"` en `Campaña` hace ilegible el fichero: sigue siendo un `meta.json` presente,
    así que su acción es R1-05 (reparar), no R1-06 (registrar). Debe aparecer en ilegibles.
    """
    gestor = _gestor(tmp_path)
    ruta = gestor.ruta_meta(CORRUPTA)
    ruta.parent.mkdir(parents=True)
    ruta.write_text(
        json.dumps(
            {"id": CORRUPTA, "nombre": "x", "creado_en": "2026-01-01T00:00:00+00:00", "extra": 1}
        ),
        encoding="utf-8",
    )

    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == [ruta]


def test_un_meta_con_version_no_entendida_es_corrupta(tmp_path: Path) -> None:
    """`version_schema` futuro ⇒ corrupta: un formato que no sabemos leer no es una campaña válida."""
    gestor = _gestor(tmp_path)
    ruta = gestor.ruta_meta(CORRUPTA)
    ruta.parent.mkdir(parents=True)
    ruta.write_text(
        json.dumps(
            {
                "id": CORRUPTA,
                "nombre": "x",
                "creado_en": "2026-01-01T00:00:00+00:00",
                "version_schema": 2,
            }
        ),
        encoding="utf-8",
    )

    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == [ruta]


def test_un_meta_cuyo_id_no_casa_con_el_directorio_es_corrupta(tmp_path: Path) -> None:
    """`id` ≠ nombre del directorio ⇒ corrupta (§5.1): dos ficheros no se desempatan leyendo uno.

    `cargar_campaña` ya lanza `ErrorEstadoInvalido` en ese caso; la enumeración lo reutiliza, así
    que cuenta como ilegible sin que este método duplique la política de parsing.
    """
    gestor = _gestor(tmp_path)
    ruta = gestor.ruta_meta(CORRUPTA)
    ruta.parent.mkdir(parents=True)
    campaña = Campaña(id="otro_id", nombre="x")
    ruta.write_text(texto_meta_persistido(campaña), encoding="utf-8")

    assert ruta.parent.name == CORRUPTA
    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == [ruta]


def test_mezcla_de_registradas_legacy_y_corruptas(tmp_path: Path) -> None:
    """Con las tres clases juntas, cada una cae en su sitio y el orden es determinista."""
    gestor = _gestor(tmp_path)
    _registrar(gestor, "b_registrada")
    _registrar(gestor, "a_registrada")
    _montar_legacy(gestor, "c_legacy")
    ruta_c1 = _montar_corrupta(gestor, "d_corrupta", "no-json")
    ruta_c2 = _montar_corrupta(gestor, "e_corrupta", "[1, 2, 3]")

    assert gestor.listar_campañas() == ["a_registrada", "b_registrada"]
    assert gestor.campañas_ilegibles() == [ruta_c1, ruta_c2]


def test_un_fichero_suelto_bajo_campañas_no_se_enumera(tmp_path: Path) -> None:
    """Una entrada que **no** es directorio bajo `campañas/` no es una campaña.

    Se enumeran directorios (`is_dir()`), nunca ficheros sueltos: un `campañas/nota.txt` o un
    `campañas/campañas.json` (globs que se colarían por un `rglob` laxo) no pueden aparecer.
    """
    gestor = _gestor(tmp_path)
    dir_campañas = tmp_path / "campañas"
    dir_campañas.mkdir(parents=True)
    (dir_campañas / "nota.txt").write_text("hola", encoding="utf-8")
    (dir_campañas / "campañas.json").write_text("{}", encoding="utf-8")

    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == []


def test_la_enumeracion_no_muta_el_disco(tmp_path: Path) -> None:
    """Read-only estricto: enumerar no crea, no borra, no reescribe ni toca un `meta.json`.

    Se toma la foto del árbol antes y después (rutas + bytes) y se exige idéntica. Sin este
    aserto, una implementación que «creara» la campaña ausente o normalizara una corrupta pasaría
    el resto del banco y mutaría `storage/` en producción.
    """
    gestor = _gestor(tmp_path)
    _registrar(gestor, REGISTRADA)
    _montar_legacy(gestor, LEGACY)
    _montar_corrupta(gestor, CORRUPTA, "{ roto")

    def _foto() -> dict[str, bytes]:
        return {
            str(p.relative_to(tmp_path)): p.read_bytes()
            for p in sorted(tmp_path.rglob("*"))
            if p.is_file()
        }

    antes = _foto()
    gestor.listar_campañas()
    gestor.campañas_ilegibles()
    assert _foto() == antes


def test_no_duplica_la_politica_de_parsing_de_cargar_campaña(tmp_path: Path) -> None:
    """La autoridad semántica es `cargar_campaña`: lo que ella acepta es lo que se enumera.

    Se introduce un cuarto estado (directorio con `meta.json` que es JSON válido pero **no** un
    objeto, p. ej. una lista) y se exige que coincida con el veredicto de `cargar_campaña`. Si la
    enumeración tuviera su propio criterio, este caso podría discrepar del lector y haber dos
    autoridades para «qué es una campaña».
    """
    gestor = _gestor(tmp_path)
    ruta = _montar_corrupta(gestor, CORRUPTA, "[1, 2, 3]")

    # El lector (autoridad) la rechaza como inválida, no como ausente.
    try:
        gestor.cargar_campaña(CORRUPTA)
        raise AssertionError("cargar_campaña no debía aceptar una lista como meta.json")
    except ErrorEstadoInvalido:
        pass

    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == [ruta]


def test_un_meta_que_no_se_puede_leer_ni_se_enumera_ni_se_pierde(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F1: un `meta.json` que **no se puede leer** (`OSError`) no escapa; se denuncia como ilegible.

    §5.1 define corrupta como un `meta.json` que «no se puede leer», y §8.3 exige que la
    enumeración tolere y devuelva lista (nunca excepción). Antes de esta corrección un
    `PermissionError` de lectura escapaba crudo de los dos enumeradores. La inyección es
    determinista y no depende de `chmod` (que bajo root o en ciertos FS no bloquea): se
    `monkeypatch`ea `Path.read_text` para que falle **solo** en la meta objetivo; el resto del
    disco permanece legible, así que el montaje es real.
    """
    gestor = _gestor(tmp_path)
    ruta_opaca = _montar_corrupta(gestor, "opaca", "{}")
    _registrar(gestor, REGISTRADA)

    # Aserto de montaje: ambas existen y la de la meta opaca es un fichero real.
    assert ruta_opaca.is_file()
    assert gestor.ruta_meta(REGISTRADA).is_file()

    real_read_text = Path.read_text

    def _read_text_que_falla(self: Path, *args: object, **kwargs: object) -> str:
        if self == ruta_opaca:
            raise PermissionError(13, "Permission denied", str(self))
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", _read_text_que_falla)

    # No escapa: la lectura fallida se omite de registradas y se denuncia como ilegible.
    assert gestor.listar_campañas() == [REGISTRADA]
    assert gestor.campañas_ilegibles() == [ruta_opaca]


def test_un_enlace_simbolico_bajo_campañas_no_se_enumera(tmp_path: Path) -> None:
    """F2: un symlink bajo `campañas/` apuntando fuera del `storage/` no es una campaña.

    `Path.is_dir()` sigue los enlaces, así que sin la exclusión un enlace a un directorio
    **externo** haría que la enumeración devolviera una campaña que vive fuera de la raíz
    (escape de ruta). Se monta un directorio externo con un `meta.json` válido y un enlace que
    apunta a él: ni aparece en `listar_campañas()` ni en `campañas_ilegibles()`.
    """
    gestor = _gestor(tmp_path / "storage")
    (tmp_path / "storage" / "campañas").mkdir(parents=True)

    # El objetivo vive **fuera** de la raíz del gestor (hermano de `storage/`), no solo fuera de
    # `campañas/`: el escape que se prueba es salir del contenedor de almacenamiento.
    externo = tmp_path / "externo"
    externo.mkdir()
    texto = texto_meta_persistido(Campaña(id="enlace", nombre="Campaña externa"))
    (externo / "meta.json").write_text(texto, encoding="utf-8")

    enlace = tmp_path / "storage" / "campañas" / "enlace"
    enlace.symlink_to(externo, target_is_directory=True)

    # Aserto de montaje: el enlace existe y `is_dir()` lo sigue (el peligro es real, no un montaje
    # roto); la exclusión es de `is_symlink()`, no de que el enlace no resuelva. Y el objetivo
    # está fuera de la raíz del gestor.
    assert enlace.is_symlink()
    assert enlace.is_dir()
    assert (enlace / "meta.json").is_file()
    assert externo.is_relative_to(tmp_path / "storage") is False

    assert gestor.listar_campañas() == []
    assert gestor.campañas_ilegibles() == []


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
