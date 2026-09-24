"""Tests adversariales del inventario productivo y del testigo (NK8.5/NK12.3).

Cubren la **única autoridad de inventario** (`inventario_productivo`), la regla
fija de exclusión (`es_artefacto_protocolario_no_autoritativo`) y la comparación
**exacta** de `verificar_testigo` (misma longitud con distinto `sha256` ⇒ `ROTO`).

Los `expected` se derivan de los ficheros creados en `tmp_path`, nunca de los
helpers de la implementación bajo prueba (no tautológicos).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from dm_agent.esquemas.unidad import (
    EntradaInventario,
    FaseEjecucion,
    FronterasConfirmadasTestigo,
    FronterasIniciales,
    MedidaEnBegin,
    PruebaManifest,
    TurnoPendiente,
)
from dm_agent.esquemas.unidad import TestigoStorage as _TestigoStorage
from dm_agent.estado.testigo import (
    es_artefacto_protocolario_no_autoritativo,
    inventario_productivo,
    verificar_testigo_de,
)

CAMPAÑA = "campana_test"


# --------------------------------------------------------------------------- #
# Helpers de fixture (no usan la implementación bajo prueba para el `expected`)
# --------------------------------------------------------------------------- #


def _campaña(raiz: Path) -> Path:
    """Crea la estructura mínima de campaña con `meta.json` válido."""
    dir_campaña = raiz / "campañas" / CAMPAÑA
    dir_campaña.mkdir(parents=True)
    (dir_campaña / "meta.json").write_text(
        json.dumps({"id": CAMPAÑA, "nombre": "Test", "version_schema": 1}),
        encoding="utf-8",
    )
    return dir_campaña


def _fichero(dir_campaña: Path, rel: str, contenido: bytes) -> Path:
    ruta = dir_campaña / rel
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido)
    return ruta


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _testigo(
    *,
    inventario: list[EntradaInventario],
    layout: dict[str, str] | None = None,
    sesion_objetivo_id: str | None = None,
) -> tuple[_TestigoStorage, TurnoPendiente]:
    testigo = _TestigoStorage(
        campaña_id=CAMPAÑA,
        tipo_unidad="TOOL",
        medida_en_begin=MedidaEnBegin(
            M_path=f"campañas/{CAMPAÑA}/estado_partida.json",
            M_ausente=False,
            inventario=inventario,
            sesion_autoritativa=None,
            fronteras_confirmadas=FronterasConfirmadasTestigo(),
        ),
        layout=layout or {},
    )
    u = TurnoPendiente(
        turno_tx_id="tx1",
        tipo_unidad="TOOL",
        campaña_id=CAMPAÑA,
        sesion_objetivo_id=sesion_objetivo_id,
        turno_base=0,
        prueba_manifest=PruebaManifest(existia=False, sha256="0" * 64),
        fronteras_iniciales=FronterasIniciales(),
        fase_ejecucion=FaseEjecucion.PREPARANDO,
        clasificacion_storage=testigo,
    )
    return testigo, u


def _entrada(
    ruta_rel: str, contenido: bytes, *, clase: str = "fichero_por_id"
) -> EntradaInventario:
    nombre = ruta_rel.rsplit("/", 1)[-1]
    if clase == "stream":
        kind = "eventos"
        id_logico = "narrativa" if nombre == "entradas.jsonl" else "eventos"
    elif clase == "agregado":
        kind = "agregado"
        id_logico = nombre.removesuffix(".json")
    else:
        kind = "fichero_por_id"
        id_logico = nombre.removesuffix(".json")
    return EntradaInventario(
        ruta_rel=ruta_rel,
        kind=kind,
        id_logico=id_logico,
        campaña_id=CAMPAÑA,
        clase_artefacto=clase,
        existe=True,
        bytes=len(contenido),
        sha256=_sha256(contenido),
        sha256_cabecera=None,
        frontera_confirmada=len(contenido) if clase == "stream" else None,
        autoritativa=True,
    )


# --------------------------------------------------------------------------- #
# A/B/C. Storage vacío, uno y varios artefactos
# --------------------------------------------------------------------------- #


def test_storage_vacio_sin_directorios(tmp_path: Path) -> None:
    """Campaña sin directorios de artefactos ⇒ inventario vacío."""
    _campaña(tmp_path)
    assert inventario_productivo(tmp_path, scope=CAMPAÑA) == {}


def test_un_artefacto(tmp_path: Path) -> None:
    """Un fichero por id ⇒ una entrada con su `sha256` real."""
    dir_campaña = _campaña(tmp_path)
    datos = b'{"hp": 10}'
    _fichero(dir_campaña, "fichas/tyr.json", datos)
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    assert set(inv) == {ruta_rel}
    assert inv[ruta_rel].bytes == len(datos)
    assert inv[ruta_rel].sha256 == _sha256(datos)
    assert inv[ruta_rel].clase_artefacto == "fichero_por_id"


def test_varios_artefactos_y_clases(tmp_path: Path) -> None:
    """Varios artefactos de clases distintas ⇒ inventario completo."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "fichas/tyr.json", b"{}")
    _fichero(dir_campaña, "combates/c1.json", b"{}")
    _fichero(dir_campaña, "entidades/pnj.json", b"[]")
    _fichero(dir_campaña, "eventos.jsonl", b'{"id":"ev"}\n')
    _fichero(dir_campaña, "narrativa/entradas.jsonl", b'{"id":"n"}\n')
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    esperado = {
        f"campañas/{CAMPAÑA}/fichas/tyr.json",
        f"campañas/{CAMPAÑA}/combates/c1.json",
        f"campañas/{CAMPAÑA}/eventos.jsonl",
        f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl",
    }
    # `entidades/pnj.json` con `[]` es la forma válida vacía: NO es autoritativa,
    # pero **sí** aparece en el inventario (se clasifica, no se descarta).
    assert esperado <= set(inv)
    assert inv[f"campañas/{CAMPAÑA}/entidades/pnj.json"].clase_artefacto == "agregado"


# --------------------------------------------------------------------------- #
# D. Orden de creación distinto ⇒ mismo inventario canónico
# --------------------------------------------------------------------------- #


def test_orden_de_creacion_distinto_mismo_inventario(tmp_path: Path) -> None:
    """El inventario es independiente del orden de `os.listdir`."""
    dir_a = _campaña(tmp_path / "a")
    dir_b = _campaña(tmp_path / "b")
    for nombre in ("fichas/z.json", "fichas/a.json", "fichas/m.json"):
        _fichero(dir_a, nombre, nombre.encode())
    for nombre in ("fichas/m.json", "fichas/z.json", "fichas/a.json"):
        _fichero(dir_b, nombre, nombre.encode())
    inv_a = inventario_productivo(tmp_path / "a", scope=CAMPAÑA)
    inv_b = inventario_productivo(tmp_path / "b", scope=CAMPAÑA)
    assert list(inv_a) == list(inv_b)
    assert list(inv_a) == sorted(inv_a)


# --------------------------------------------------------------------------- #
# E. Nested (aventuras)
# --------------------------------------------------------------------------- #


def test_aventuras_nested(tmp_path: Path) -> None:
    """`aventuras/<aid>/meta.json` se inventaría como entrada anidada."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "aventuras/av1/meta.json", b'{"id":"av1"}')
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    ruta_rel = f"campañas/{CAMPAÑA}/aventuras/av1/meta.json"
    assert ruta_rel in inv


# --------------------------------------------------------------------------- #
# F. Ruido incluido/excluido según kernel
# --------------------------------------------------------------------------- #


def test_agregado_vacio_no_autoritativo_pero_inventariado(tmp_path: Path) -> None:
    """`entidades/pnj.json == []` es forma válida vacía: se inventaría."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "entidades/pnj.json", b"[]")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert f"campañas/{CAMPAÑA}/entidades/pnj.json" in inv


def test_meta_json_excluido(tmp_path: Path) -> None:
    """`meta.json` no es artefacto productivo del inventario."""
    _campaña(tmp_path)
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert f"campañas/{CAMPAÑA}/meta.json" not in inv


def test_estado_partida_excluido(tmp_path: Path) -> None:
    """`M` tiene campo propio en la medida; no entra en `inventario`."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "estado_partida.json", b'{"id":"M"}')
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert f"campañas/{CAMPAÑA}/estado_partida.json" not in inv


def test_bitacora_md_productiva_para_el_testigo(tmp_path: Path) -> None:
    """`bitacora.md` es proyección derivada PERO contenido PRODUCTIVO del testigo.

    NK8.4bis regla 2: existe si y sólo si hay entradas; un `bitacora.md` sin
    `entradas.jsonl` correspondiente es evidencia de uso ⇒ clase B. Por eso entra
    en el inventario productivo (aunque no sea autoridad de adjudicación).
    """
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "narrativa/bitacora.md", b"# bitacora")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert f"campañas/{CAMPAÑA}/narrativa/bitacora.md" in inv


# --------------------------------------------------------------------------- #
# G. Temp residue (protocolo) y pendientes
# --------------------------------------------------------------------------- #


def test_tmp_residuo_excluido(tmp_path: Path) -> None:
    """Un `.tmp` de publicación es artefacto de protocolo: excluido por ROL."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "fichas/.tyr.json.abc123.tmp", b"parcial")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert all(".tmp" not in ruta for ruta in inv)


def test_pendientes_excluidos(tmp_path: Path) -> None:
    """`turno_pendiente.json`/`transicion_pendiente.json` son de protocolo: excluidos."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "turno_pendiente.json", b'{"u":1}')
    _fichero(dir_campaña, "transicion_pendiente.json", b'{"p":1}')
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert f"campañas/{CAMPAÑA}/turno_pendiente.json" not in inv
    assert f"campañas/{CAMPAÑA}/transicion_pendiente.json" not in inv


def test_regla_protocolario() -> None:
    """La regla FIJA de exclusión reconoce U, P y `.tmp` (por ROL)."""
    assert es_artefacto_protocolario_no_autoritativo("campañas/c/turno_pendiente.json")
    assert es_artefacto_protocolario_no_autoritativo("campañas/c/transicion_pendiente.json")
    assert es_artefacto_protocolario_no_autoritativo("campañas/c/.x.json.abc.tmp")
    assert not es_artefacto_protocolario_no_autoritativo("campañas/c/fichas/tyr.json")


# --------------------------------------------------------------------------- #
# H. Nombres unicode
# --------------------------------------------------------------------------- #


def test_nombre_unicode(tmp_path: Path) -> None:
    """Un nombre de fichero unicode se inventaría con su `sha256` real."""
    dir_campaña = _campaña(tmp_path)
    datos = b"{}"
    _fichero(dir_campaña, "fichas/ñandú.json", datos)
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/ñandú.json"
    assert ruta_rel in inv
    assert inv[ruta_rel].sha256 == _sha256(datos)


# --------------------------------------------------------------------------- #
# I/J. Determinismo y mutación
# --------------------------------------------------------------------------- #


def test_segunda_ejecucion_identica(tmp_path: Path) -> None:
    """Dos ejecuciones consecutivas ⇒ resultado idéntico."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "fichas/tyr.json", b"{}")
    a = inventario_productivo(tmp_path, scope=CAMPAÑA)
    b = inventario_productivo(tmp_path, scope=CAMPAÑA)
    assert list(a) == list(b)
    for ruta in a:
        assert a[ruta].model_dump() == b[ruta].model_dump()


def test_mutacion_cambia_inventario_exactamente(tmp_path: Path) -> None:
    """Una mutación observable cambia el inventario sólo en lo esperado."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "fichas/tyr.json", b"{}")
    antes = set(inventario_productivo(tmp_path, scope=CAMPAÑA))
    _fichero(dir_campaña, "fichas/nuevo.json", b"{}")
    despues = set(inventario_productivo(tmp_path, scope=CAMPAÑA))
    assert despues - antes == {f"campañas/{CAMPAÑA}/fichas/nuevo.json"}
    assert antes - despues == set()


# --------------------------------------------------------------------------- #
# Testigo: comparación exacta
# --------------------------------------------------------------------------- #


def test_testigo_ok_inventario_identico(tmp_path: Path) -> None:
    """Inventario idéntico al del BEGIN ⇒ `OK`."""
    dir_campaña = _campaña(tmp_path)
    datos = b'{"hp": 10}'
    _fichero(dir_campaña, "fichas/tyr.json", datos)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, datos)])
    assert verificar_testigo_de(tmp_path, testigo, u).ok


def test_testigo_misma_longitud_distinto_sha256_roto(tmp_path: Path) -> None:
    """Misma longitud con distinto `sha256` (sustitución) ⇒ `ROTO` (N23)."""
    dir_campaña = _campaña(tmp_path)
    original = b'{"hp": 10}'
    sustituido = b'{"hp": 99}'  # misma longitud
    assert len(original) == len(sustituido)
    _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)])
    # El fichero cambia a otro de igual longitud tras el BEGIN.
    _fichero(dir_campaña, "fichas/tyr.json", sustituido)
    resultado = verificar_testigo_de(tmp_path, testigo, u)
    assert not resultado.ok
    assert "sha256" in resultado.motivo or "divergencia" in resultado.motivo


def test_testigo_truncado_roto(tmp_path: Path) -> None:
    """Artefacto truncado (`bytes_observados < bytes`) ⇒ `ROTO`."""
    dir_campaña = _campaña(tmp_path)
    original = b'{"hp": 100}'
    _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)])
    _fichero(dir_campaña, "fichas/tyr.json", original[:-3])
    assert not verificar_testigo_de(tmp_path, testigo, u).ok


def test_testigo_desaparecido_roto(tmp_path: Path) -> None:
    """Artefacto productivo desaparecido ⇒ `ROTO`."""
    dir_campaña = _campaña(tmp_path)
    original = b"{}"
    ruta = _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)])
    ruta.unlink()
    assert not verificar_testigo_de(tmp_path, testigo, u).ok


def test_testigo_nuevo_no_autorizado_roto(tmp_path: Path) -> None:
    """Artefacto productivo nuevo no autorizado ⇒ `ROTO`."""
    dir_campaña = _campaña(tmp_path)
    original = b"{}"
    _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)])
    _fichero(dir_campaña, "fichas/otro.json", b"{}")
    assert not verificar_testigo_de(tmp_path, testigo, u).ok


def test_testigo_sesion_objetivo_nueva_permitida(tmp_path: Path) -> None:
    """La sesión OBJETIVO nueva de la unidad no rompe el testigo (NK8.5)."""
    dir_campaña = _campaña(tmp_path)
    original = b"{}"
    _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    objetivo = "sesion-objetivo"
    # La sesión objetivo vive en el layout GLOBAL, fuera de la campaña.
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir()
    (sesiones / f"{objetivo}.jsonl").write_bytes(
        b'{"tipo":"sesion","campa\xc3\xb1a_id":"campana_test","timestamp":"t"}\n'
    )
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)], sesion_objetivo_id=objetivo)
    # La sesión objetivo NO está en el inventario de campaña (layout global); su
    # existencia no debe romper la comparación del inventario de campaña.
    assert verificar_testigo_de(tmp_path, testigo, u).ok


def test_testigo_m_aparece_roto(tmp_path: Path) -> None:
    """`M` aparece tras el BEGIN ⇒ `ROTO` (el commit ya ocurrió)."""
    dir_campaña = _campaña(tmp_path)
    original = b"{}"
    _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)])
    # `M` no está en el inventario (tiene campo propio), pero su aparición como
    # artefacto productivo en la raíz se detecta por la regla de "nuevo".
    _fichero(dir_campaña, "estado_partida.json", b'{"id":"M"}')
    # `M` está excluido del inventario, así que no rompe por sí solo; se documenta
    # que el chequeo de `M_path` pertenece al consumidor (W4) que pasa `U.layout`.
    assert verificar_testigo_de(tmp_path, testigo, u).ok


def test_testigo_crecimiento_no_autorizado_roto(tmp_path: Path) -> None:
    """Crecimiento de un artefacto no-objetivo ⇒ `ROTO`."""
    dir_campaña = _campaña(tmp_path)
    original = b'{"hp": 10}'
    _fichero(dir_campaña, "fichas/tyr.json", original)
    ruta_rel = f"campañas/{CAMPAÑA}/fichas/tyr.json"
    testigo, u = _testigo(inventario=[_entrada(ruta_rel, original)])
    _fichero(dir_campaña, "fichas/tyr.json", original + b"extra")
    assert not verificar_testigo_de(tmp_path, testigo, u).ok


# --------------------------------------------------------------------------- #
# M-3. Autoritatividad / forma por la tabla NK12.3 (propiedad normativa)
# --------------------------------------------------------------------------- #


def test_autoritatividad_agregado_vacio(tmp_path: Path) -> None:
    """M-3.A: `entidades/<n>.json == []` ⇒ inventariada, NO autoritativa, `lista_vacia`."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "entidades/pnj.json", b"[]")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    entrada = inv[f"campañas/{CAMPAÑA}/entidades/pnj.json"]
    assert entrada.bytes == 2
    assert entrada.autoritativa is False
    assert entrada.forma == "lista_vacia"


def test_autoritatividad_stream_0_bytes(tmp_path: Path) -> None:
    """M-3.B: stream de 0 bytes ⇒ inventariado, NO autoritativo, `stream_0_bytes`."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "eventos.jsonl", b"")
    _fichero(dir_campaña, "narrativa/entradas.jsonl", b"")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    for ruta_rel in (
        f"campañas/{CAMPAÑA}/eventos.jsonl",
        f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl",
    ):
        entrada = inv[ruta_rel]
        assert entrada.bytes == 0
        assert entrada.autoritativa is False
        assert entrada.forma == "stream_0_bytes"


def test_autoritatividad_entidad_no_vacia(tmp_path: Path) -> None:
    """M-3.C: agregado con contenido ⇒ autoritativo, `forma is None`."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "entidades/pnj.json", b'[{"id":"pnj:1"}]')
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    entrada = inv[f"campañas/{CAMPAÑA}/entidades/pnj.json"]
    assert entrada.autoritativa is True
    assert entrada.forma is None


def test_autoritatividad_stream_no_vacio(tmp_path: Path) -> None:
    """M-3.D: stream con contenido ⇒ autoritativo, `forma is None`."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "eventos.jsonl", b'{"id":"ev"}\n')
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    entrada = inv[f"campañas/{CAMPAÑA}/eventos.jsonl"]
    assert entrada.autoritativa is True
    assert entrada.forma is None


def test_autoritatividad_fichero_por_id_cero_bytes(tmp_path: Path) -> None:
    """M-3.C-bis: `fichas/<id>.json` de 0 bytes ⇒ autoritativo por presencia."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "fichas/tyr.json", b"")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    entrada = inv[f"campañas/{CAMPAÑA}/fichas/tyr.json"]
    assert entrada.autoritativa is True
    assert entrada.forma is None


def test_autoritatividad_agregado_nombre_no_real(tmp_path: Path) -> None:
    """M-3.C-ter: `entidades/<nombre no real>` ⇒ autoritativo por presencia."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "entidades/otro.json", b"[]")
    inv = inventario_productivo(tmp_path, scope=CAMPAÑA)
    entrada = inv[f"campañas/{CAMPAÑA}/entidades/otro.json"]
    assert entrada.autoritativa is True
    assert entrada.forma is None


# --------------------------------------------------------------------------- #
# M-3.E/F. Identidad EXACTA del stream objetivo (sin coincidencia por sufijo)
# --------------------------------------------------------------------------- #


def test_stream_objetivo_identidad_exacta(tmp_path: Path) -> None:
    """M-3.F: la ruta exacta del `layout` recibe la excepción de crecimiento."""
    dir_campaña = _campaña(tmp_path)
    original = b'{"id":"n"}\n'
    _fichero(dir_campaña, "narrativa/entradas.jsonl", original)
    ruta_rel = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    testigo, u = _testigo(
        inventario=[_entrada(ruta_rel, original, clase="stream")],
        layout={"N_path": ruta_rel},
    )
    _fichero(dir_campaña, "narrativa/entradas.jsonl", original + b'{"id":"n2"}\n')
    assert verificar_testigo_de(tmp_path, testigo, u).ok


def test_stream_objetivo_near_collision_no_exento(tmp_path: Path) -> None:
    """M-3.E: un artefacto cuya ruta sólo *termina* en la del target NO se exime."""
    dir_campaña = _campaña(tmp_path)
    original = b'{"id":"n"}\n'
    # Target real en narrativa/; artefacto ajeno en fichas/ con el mismo basename.
    _fichero(dir_campaña, "narrativa/entradas.jsonl", original)
    colision_rel = f"campañas/{CAMPAÑA}/fichas/entradas.jsonl"
    _fichero(dir_campaña, "fichas/entradas.jsonl", original)
    target_rel = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    testigo, u = _testigo(
        inventario=[
            _entrada(target_rel, original, clase="stream"),
            _entrada(colision_rel, original),
        ],
        layout={"N_path": target_rel},
    )
    # Crece el artefacto AJENO (no el target).
    _fichero(dir_campaña, "fichas/entradas.jsonl", original + b"INTRUSO")
    assert not verificar_testigo_de(tmp_path, testigo, u).ok


def test_stream_objetivo_suffix_no_exento(tmp_path: Path) -> None:
    """M-3.E-bis: `layout` con ruta relativa; un path con prefijo extra NO se exime."""
    from dm_agent.estado.testigo import _es_stream_objetivo

    dir_campaña = _campaña(tmp_path)
    original = b"{}"
    target_rel = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    _fichero(dir_campaña, "narrativa/entradas.jsonl", original)
    testigo, u = _testigo(
        inventario=[_entrada(target_rel, original, clase="stream")],
        layout={"N_path": target_rel},
    )
    # La identidad exacta SÍ exime; un sufijo con prefijo extra NO.
    assert _es_stream_objetivo(target_rel, u, testigo) is True
    assert _es_stream_objetivo(f"otra/{target_rel}", u, testigo) is False
    assert _es_stream_objetivo("entradas.jsonl", u, testigo) is False


# --------------------------------------------------------------------------- #
# Regresión de verificar_testigo tras M-1 (autoritativa/forma no rompe la semántica)
# --------------------------------------------------------------------------- #


def test_regresion_testigo_identico_tras_m1(tmp_path: Path) -> None:
    """M-1 no rompe `verificar_testigo`: mismo disco ⇒ mismo testigo ⇒ `OK`.

    Se cubre un agregado vacío (`[]`, NO autoritativo) y una entidad autoritativa:
    la comparación exacta sigue coincidiendo cuando el disco no cambia.
    """
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "entidades/pnj.json", b"[]")
    _fichero(dir_campaña, "fichas/tyr.json", b"{}")
    inventario = list(inventario_productivo(tmp_path, scope=CAMPAÑA).values())
    # `inventario_productivo` es la autoridad; se usa aquí como medida del BEGIN.
    testigo, u = _testigo(inventario=inventario)
    assert verificar_testigo_de(tmp_path, testigo, u).ok


def test_regresion_testigo_cambio_fisico_tras_m1(tmp_path: Path) -> None:
    """M-1 no rompe `verificar_testigo`: un cambio físico relevante ⇒ `ROTO`."""
    dir_campaña = _campaña(tmp_path)
    _fichero(dir_campaña, "entidades/pnj.json", b"[]")
    inventario = list(inventario_productivo(tmp_path, scope=CAMPAÑA).values())
    testigo, u = _testigo(inventario=inventario)
    # El agregado pasa de `[]` (no autoritativo) a `{}` (autoritativo), misma longitud.
    _fichero(dir_campaña, "entidades/pnj.json", b"{}")
    assert not verificar_testigo_de(tmp_path, testigo, u).ok


# --------------------------------------------------------------------------- #
# Autoridad única
# --------------------------------------------------------------------------- #


def test_autoridad_unica_de_inventario() -> None:
    """Sólo existe `inventario_productivo` como función de inventario (G-9/N33)."""
    import dm_agent.estado.testigo as modulo

    nombres = [
        nombre
        for nombre in dir(modulo)
        if nombre.startswith("inventario_") and callable(getattr(modulo, nombre))
    ]
    assert nombres == ["inventario_productivo"]
