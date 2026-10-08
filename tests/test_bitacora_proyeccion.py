"""Tests de `bitacora.md` como PROYECCIÓN DERIVADA (R1-05 W10, NK8.4bis/N29).

Cubren: renderer puro y determinista; lectura de fuentes autoritativas; detección
ausente/current/divergente; regeneración atómica; idempotencia; delete→rebuild;
corrupción→rebuild; frontera confirmada (exclusión de cola no confirmada);
aislamiento de campaña; fail-closed ante fuente inválida; ausencia de escritores
directos ajenos. Todo sobre `tmp_path` real, sin tocar `./storage`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.narrativa import EntradaNarrativa
from dm_agent.memoria.bitacora_proyeccion import (
    ErrorProyeccionBitacora,
    EstadoProyeccion,
    bitacora_divergente,
    detectar_bitacora,
    leer_entradas_confirmadas,
    regenerar_bitacora,
    render_bitacora,
)
from dm_agent.memoria.narrativa import GestorMemoriaNarrativa, _seccion_markdown
from tests._r1_05_harness.faults import FalloInyectado, espia_orden, fallar_en

CAMPAÑA = "campana_w10"
OTRA = "campana_otra"


# --------------------------------------------------------------------------- #
# Fixtures / builders
# --------------------------------------------------------------------------- #


def _entrada(campaña_id: str, i: int, **kw) -> EntradaNarrativa:
    base = {
        "id": f"{campaña_id}-e{i}",
        "timestamp": f"2026-01-0{i}T00:00:00+00:00",
        "campaña_id": campaña_id,
        "tipo": "nota",
        "contenido": f"contenido {i}",
    }
    base.update(kw)
    return EntradaNarrativa(**base)


def _bytes_n(raiz: Path, campaña_id: str, entradas: list[EntradaNarrativa]) -> bytes:
    g = GestorMemoriaNarrativa(raiz)
    return b"".join(g.bytes_de_entrada(e) for e in entradas)


def _escribir_m(raiz: Path, campaña_id: str, datos_n: bytes, **over) -> None:
    campos: dict = {
        "id": "m1",
        "campaña_id": campaña_id,
        "narrativa_bytes_confirmados": len(datos_n),
        "narrativa_prefix_sha256": hashlib.sha256(datos_n).hexdigest(),
        "version_schema": 3,
        "capitulo_id": "",
    }
    campos.update(over)
    m = EstadoPartida(**campos)
    ruta = raiz / "campañas" / campaña_id / "estado_partida.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(m.model_dump_json(), encoding="utf-8")


def _montar(
    raiz: Path,
    campaña_id: str = CAMPAÑA,
    entradas: list[EntradaNarrativa] | None = None,
    *,
    bitacora: bytes | None = None,
) -> tuple[Path, bytes]:
    """Monta campaña real: `N` con `entradas` confirmadas, `M` coherente y `.md` opcional.

    Escribe `N` con el escritor autoritativo (`escribir_bytes_entrada`) y `M` como
    fixture coherente. Devuelve `(ruta_bitacora, bytes_canonicos)`.
    """
    entradas = entradas or []
    g = GestorMemoriaNarrativa(raiz)
    ruta_n = g.ruta_entradas(campaña_id)
    ruta_n.parent.mkdir(parents=True, exist_ok=True)
    if entradas:
        ruta_n.write_bytes(_bytes_n(raiz, campaña_id, entradas))
    else:
        ruta_n.write_bytes(b"")
    _escribir_m(raiz, campaña_id, ruta_n.read_bytes())
    ruta_md = g.ruta_bitacora(campaña_id)
    if bitacora is not None:
        ruta_md.write_bytes(bitacora)
    return ruta_md, render_bitacora(entradas)


def _snapshot(raiz: Path, campaña_id: str) -> dict[str, bytes]:
    dir_c = raiz / "campañas" / campaña_id
    return {
        str(p.relative_to(dir_c)): p.read_bytes() for p in sorted(dir_c.rglob("*")) if p.is_file()
    }


# --------------------------------------------------------------------------- #
# §32 Renderer puro
# --------------------------------------------------------------------------- #


def test_render_vacio():
    assert render_bitacora([]) == b""


def test_render_una_entrada_es_el_renderer_del_dueno():
    e = _entrada(CAMPAÑA, 1, titulo="Pacto", tags=["bruja"], importancia=4, origen="agente")
    esperado = (_seccion_markdown(e) + "\n").encode("utf-8")
    assert render_bitacora([e]) == esperado


def test_render_multiples_en_orden_fisico():
    entradas = [_entrada(CAMPAÑA, i) for i in range(1, 4)]
    datos = render_bitacora(entradas)
    assert datos == "".join(_seccion_markdown(e) + "\n" for e in entradas).encode("utf-8")
    assert datos.index(b"contenido 1") < datos.index(b"contenido 2") < datos.index(b"contenido 3")


def test_render_unicode_y_newlines():
    e = _entrada(CAMPAÑA, 1, contenido="Ñandú, dragón 🐉\nlínea 2\ttab")
    datos = render_bitacora([e])
    assert "Ñandú, dragón 🐉".encode() in datos
    assert b"l\xc3\xadnea 2" in datos
    assert datos.decode("utf-8").count("\n") >= 3


def test_render_determinista_mismo_input_mismos_bytes():
    entradas = [_entrada(CAMPAÑA, i) for i in range(1, 4)]
    assert render_bitacora(entradas) == render_bitacora(entradas)


def test_render_tipo_desconocido_se_representa_genericamente():
    e = _entrada(CAMPAÑA, 1, tipo="tipo_raro")
    datos = render_bitacora([e]).decode("utf-8")
    assert "## 2026-01-01T00:00:00+00:00 — Tipo_raro" in datos


def test_render_compatible_con_el_writer_legacy(tmp_path: Path):
    """El render canónico coincide con lo que `registrar_entrada` escribe en el `.md`."""
    e = _entrada(CAMPAÑA, 1, titulo="x", tags=["a", "b"], origen="usuario")
    g = GestorMemoriaNarrativa(tmp_path)
    g.registrar_entrada(e)
    assert g.ruta_bitacora(CAMPAÑA).read_bytes() == render_bitacora([e])


# --------------------------------------------------------------------------- #
# §3 Fuente de verdad / §21 inválida
# --------------------------------------------------------------------------- #


def test_m_ausente_fail_closed(tmp_path: Path):
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_frontera_none_fail_closed(tmp_path: Path):
    g = GestorMemoriaNarrativa(tmp_path)
    g.ruta_entradas(CAMPAÑA).parent.mkdir(parents=True, exist_ok=True)
    g.ruta_entradas(CAMPAÑA).write_bytes(b"")
    _escribir_m(
        tmp_path,
        CAMPAÑA,
        b"",
        narrativa_bytes_confirmados=None,
        narrativa_prefix_sha256=None,
    )
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_huella_prefijo_no_casa_fail_closed(tmp_path: Path):
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)])
    _escribir_m(
        tmp_path,
        CAMPAÑA,
        _bytes_n(tmp_path, CAMPAÑA, [_entrada(CAMPAÑA, 1)])[:-1],
        narrativa_bytes_confirmados=999,
    )
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_n_truncada_fail_closed(tmp_path: Path):
    entradas = [_entrada(CAMPAÑA, 1)]
    _montar(tmp_path, entradas=entradas)
    g = GestorMemoriaNarrativa(tmp_path)
    g.ruta_entradas(CAMPAÑA).write_bytes(b"")  # N más corta que la frontera
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_linea_invalida_fail_closed(tmp_path: Path):
    g = GestorMemoriaNarrativa(tmp_path)
    g.ruta_entradas(CAMPAÑA).parent.mkdir(parents=True, exist_ok=True)
    datos = b"{esto no es json}\n"
    g.ruta_entradas(CAMPAÑA).write_bytes(datos)
    _escribir_m(tmp_path, CAMPAÑA, datos)
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_entrada_de_otra_campana_fail_closed(tmp_path: Path):
    ajena = _entrada(OTRA, 1)
    datos = GestorMemoriaNarrativa(tmp_path).bytes_de_entrada(ajena)
    g = GestorMemoriaNarrativa(tmp_path)
    g.ruta_entradas(CAMPAÑA).parent.mkdir(parents=True, exist_ok=True)
    g.ruta_entradas(CAMPAÑA).write_bytes(datos)
    _escribir_m(tmp_path, CAMPAÑA, datos)
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_m_de_otra_campana_fail_closed(tmp_path: Path):
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)])
    ruta = tmp_path / "campañas" / CAMPAÑA / "estado_partida.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["campaña_id"] = OTRA
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ErrorProyeccionBitacora):
        leer_entradas_confirmadas(CAMPAÑA, raiz_storage=tmp_path)


def test_campana_id_no_simple_fail_closed(tmp_path: Path):
    for malo in ("../evil", "a/b", ".", "..", ""):
        with pytest.raises(ErrorProyeccionBitacora):
            regenerar_bitacora(malo, raiz_storage=tmp_path)


# --------------------------------------------------------------------------- #
# §7 Detección
# --------------------------------------------------------------------------- #


def test_deteccion_ausente(tmp_path: Path):
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)])
    assert detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.AUSENTE
    assert bitacora_divergente(CAMPAÑA, raiz_storage=tmp_path) is True


def test_deteccion_current(tmp_path: Path):
    _, esperado = _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)], bitacora=b"x")
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.CURRENT
    assert bitacora_divergente(CAMPAÑA, raiz_storage=tmp_path) is False
    assert GestorMemoriaNarrativa(tmp_path).ruta_bitacora(CAMPAÑA).read_bytes() == esperado


def test_deteccion_divergente_no_por_mtime(tmp_path: Path):
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)], bitacora=b"basura divergente\n")
    assert detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.DIVERGENTE


# --------------------------------------------------------------------------- #
# §9/§13/§14 Regeneración, idempotencia, delete→rebuild
# --------------------------------------------------------------------------- #


def test_regenerar_ausente_publica_canonico(tmp_path: Path):
    ruta_md, esperado = _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)])
    assert not ruta_md.exists()
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == esperado


def test_regenerar_idempotente_bytes_y_cero_replace(tmp_path: Path):
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, i) for i in range(1, 4)], bitacora=b"viejo")
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    canonico = GestorMemoriaNarrativa(tmp_path).ruta_bitacora(CAMPAÑA).read_bytes()
    with espia_orden(puntos=["replace"]) as espia:
        for _ in range(10):
            regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert espia.registro.count("replace") == 0
    assert GestorMemoriaNarrativa(tmp_path).ruta_bitacora(CAMPAÑA).read_bytes() == canonico


def test_regenerar_delete_rebuild(tmp_path: Path):
    entradas = [_entrada(CAMPAÑA, i) for i in range(1, 4)]
    ruta_md, esperado = _montar(tmp_path, entradas=entradas, bitacora=render_bitacora(entradas))
    ruta_md.unlink()
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == esperado


@pytest.mark.parametrize(
    "corrupto",
    [
        b"",
        b"texto basura\n",
        b"## linea extra\n\nno autoritativa\n",
    ],
)
def test_regenerar_corrupcion_rebuild(tmp_path: Path, corrupto: bytes):
    entradas = [_entrada(CAMPAÑA, i) for i in range(1, 3)]
    ruta_md, esperado = _montar(tmp_path, entradas=entradas, bitacora=corrupto)
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == esperado


def test_regenerar_linea_cambiada_y_orden_cambiado(tmp_path: Path):
    entradas = [_entrada(CAMPAÑA, i) for i in range(1, 4)]
    _, esperado = _montar(tmp_path, entradas=entradas, bitacora=render_bitacora(entradas))
    ruta_md = GestorMemoriaNarrativa(tmp_path).ruta_bitacora(CAMPAÑA)
    # línea cambiada
    ruta_md.write_bytes(esperado.replace(b"contenido 2", b"contenido X"))
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == esperado
    # orden cambiado (dos primeras secciones permutadas)
    secciones = esperado.split(b"\n\n")
    permutado = b"\n\n".join([secciones[1], secciones[0], *secciones[2:]])
    ruta_md.write_bytes(permutado)
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == esperado


def test_regenerar_no_deja_tmp_ni_toca_fuentes(tmp_path: Path):
    entradas = [_entrada(CAMPAÑA, i) for i in range(1, 4)]
    ruta_md, _ = _montar(tmp_path, entradas=entradas, bitacora=b"divergente")
    antes = _snapshot(tmp_path, CAMPAÑA)
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    despues = _snapshot(tmp_path, CAMPAÑA)
    # Sólo cambia el .md
    for clave, valor in antes.items():
        if clave.endswith("bitacora.md"):
            continue
        assert despues[clave] == valor, f"{clave} cambió"
    residuos = [p.name for p in ruta_md.parent.iterdir() if p.name.endswith(".tmp")]
    assert residuos == []
    # crecimiento: mismo conjunto de ficheros
    assert set(despues) == set(antes)


# --------------------------------------------------------------------------- #
# §17/§37 Confirmado vs no confirmado (P0)
# --------------------------------------------------------------------------- #


def test_cola_no_confirmada_excluida(tmp_path: Path):
    confirmada = _entrada(CAMPAÑA, 1)
    datos_confirmados = _bytes_n(tmp_path, CAMPAÑA, [confirmada])
    g = GestorMemoriaNarrativa(tmp_path)
    ruta_n = g.ruta_entradas(CAMPAÑA)
    ruta_n.parent.mkdir(parents=True, exist_ok=True)
    # `N` física = confirmada + cola pendiente (una entrada no confirmada)
    pendiente = _entrada(CAMPAÑA, 2, contenido="PENDIENTE NO CONFIRMADA")
    ruta_n.write_bytes(datos_confirmados + g.bytes_de_entrada(pendiente))
    _escribir_m(tmp_path, CAMPAÑA, datos_confirmados)
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    md = g.ruta_bitacora(CAMPAÑA).read_bytes()
    assert b"contenido 1" in md
    assert b"PENDIENTE NO CONFIRMADA" not in md
    assert md == render_bitacora([confirmada])


def test_stale_tras_nueva_confirmada(tmp_path: Path):
    e1 = _entrada(CAMPAÑA, 1)
    ruta_md, esperado1 = _montar(tmp_path, entradas=[e1], bitacora=render_bitacora([e1]))
    assert detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.CURRENT
    # Camino autoritativo real de `N` (W6): escritor de bytes; `M` avanza la frontera.
    g = GestorMemoriaNarrativa(tmp_path)
    e2 = _entrada(CAMPAÑA, 2)
    g.escribir_bytes_entrada(g.ruta_entradas(CAMPAÑA), g.bytes_de_entrada(e2))
    datos = g.ruta_entradas(CAMPAÑA).read_bytes()
    assert (
        detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.CURRENT
    )  # M aún viejo
    _escribir_m(tmp_path, CAMPAÑA, datos)
    assert detectar_bitacora(CAMPAÑA, raiz_storage=tmp_path) is EstadoProyeccion.DIVERGENTE
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == render_bitacora([e1, e2])
    assert ruta_md.read_bytes() != esperado1


# --------------------------------------------------------------------------- #
# §21 Fail-closed: 0 escrituras de bitácora si la autoridad no valida
# --------------------------------------------------------------------------- #


def test_fuente_invalida_no_escribe_bitacora(tmp_path: Path):
    g = GestorMemoriaNarrativa(tmp_path)
    ruta_n = g.ruta_entradas(CAMPAÑA)
    ruta_n.parent.mkdir(parents=True, exist_ok=True)
    ruta_n.write_bytes(b"{roto}\n")
    _escribir_m(
        tmp_path,
        CAMPAÑA,
        b"{roto}\n",
        narrativa_prefix_sha256=hashlib.sha256(b"{roto}\n").hexdigest(),
        narrativa_bytes_confirmados=7,
    )
    ruta_md = g.ruta_bitacora(CAMPAÑA)
    assert not ruta_md.exists()
    with pytest.raises(ErrorProyeccionBitacora):
        regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert not ruta_md.exists()


# --------------------------------------------------------------------------- #
# §23/§38 Aislamiento de campaña
# --------------------------------------------------------------------------- #


def test_aislamiento_cross_campaign(tmp_path: Path):
    ruta_a, esperado_a = _montar(tmp_path, campaña_id=CAMPAÑA, entradas=[_entrada(CAMPAÑA, 1)])
    _montar(
        tmp_path,
        campaña_id=OTRA,
        entradas=[_entrada(OTRA, 1, contenido="CONTENIDO DE LA OTRA CAMPANA")],
    )
    b_antes = _snapshot(tmp_path, OTRA)
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_a.read_bytes() == esperado_a
    assert b"CONTENIDO DE LA OTRA" not in ruta_a.read_bytes()
    assert _snapshot(tmp_path, OTRA) == b_antes


def test_bitacora_de_otra_campana_no_afecta(tmp_path: Path):
    _montar(tmp_path, campaña_id=CAMPAÑA, entradas=[_entrada(CAMPAÑA, 1)], bitacora=b"basura B")
    _montar(
        tmp_path,
        campaña_id=OTRA,
        entradas=[_entrada(OTRA, 1, contenido="CONTENIDO DE LA OTRA CAMPANA")],
        bitacora=b"A" * 20,
    )
    # Regenerar OTRA no toca el .md de CAMPAÑA
    regenerar_bitacora(OTRA, raiz_storage=tmp_path)
    assert GestorMemoriaNarrativa(tmp_path).ruta_bitacora(CAMPAÑA).read_bytes() == b"basura B"
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    md_a = GestorMemoriaNarrativa(tmp_path).ruta_bitacora(CAMPAÑA).read_bytes()
    assert md_a == render_bitacora([_entrada(CAMPAÑA, 1)])
    assert b"CONTENIDO DE LA OTRA" not in md_a


# --------------------------------------------------------------------------- #
# §34 Fault injection del writer atómico
# --------------------------------------------------------------------------- #


def test_fallo_antes_de_replace_deja_antiguo_completo(tmp_path: Path):
    entradas = [_entrada(CAMPAÑA, 1)]
    ruta_md, esperado = _montar(tmp_path, entradas=entradas, bitacora=b"ANTIGUO\n")
    antes_fuentes = {
        k: v for k, v in _snapshot(tmp_path, CAMPAÑA).items() if not k.endswith("bitacora.md")
    }
    with fallar_en("replace"), pytest.raises(FalloInyectado):
        regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == b"ANTIGUO\n"
    despues_fuentes = {
        k: v for k, v in _snapshot(tmp_path, CAMPAÑA).items() if not k.endswith("bitacora.md")
    }
    assert despues_fuentes == antes_fuentes
    # no queda basura .tmp adjudicable por el llamador
    assert [p for p in ruta_md.parent.iterdir() if p.name.endswith(".tmp")] == []
    del esperado


def test_fallo_tras_replace_deja_nuevo_completo(tmp_path: Path):
    entradas = [_entrada(CAMPAÑA, 1)]
    ruta_md, esperado = _montar(tmp_path, entradas=entradas, bitacora=b"ANTIGUO\n")
    with fallar_en("fsync", ocurrencia=2), pytest.raises(FalloInyectado):  # fsync del directorio
        regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert ruta_md.read_bytes() == esperado


# --------------------------------------------------------------------------- #
# §31 0 escritores directos ajenos
# --------------------------------------------------------------------------- #


def test_sin_escritores_directos_ajenos():
    raiz_src = Path(__file__).resolve().parent.parent / "src" / "dm_agent" / "herramientas"
    culpables: list[str] = []
    for py in raiz_src.rglob("*.py"):
        texto = py.read_text(encoding="utf-8")
        if ("bitacora.md" in texto or "ruta_bitacora" in texto) and (
            "open(" in texto or "write_text" in texto or "write_bytes" in texto
        ):
            culpables.append(str(py.relative_to(raiz_src)))
    assert culpables == [], f"tools con escritura directa a bitacora.md: {culpables}"


def test_sin_lectores_productivos():
    """N29: `bitacora.md` no es entrada de recuperación ni fuente de contexto.

    Sólo los módulos que la definen/proyectan referencian su ruta; ningún camino
    productivo la lee para decidir estado.
    """
    raiz_src = Path(__file__).resolve().parent.parent / "src" / "dm_agent"
    permitidos = {"memoria/narrativa.py", "memoria/bitacora_proyeccion.py"}
    usos: list[str] = []
    for py in raiz_src.rglob("*.py"):
        if "ruta_bitacora" in py.read_text(encoding="utf-8"):
            rel = str(py.relative_to(raiz_src))
            if rel not in permitidos:
                usos.append(rel)
    assert usos == [], f"lectores productivos de bitacora.md (N29): {usos}"


def test_wiring_startup_w11_owner_unico():
    """W11 (ex guard W10): la proyección se engancha en UN owner de arranque.

    W10 garantizaba que ningún arranque/bucle/CLI llamara a `regenerar_bitacora` antes de
    que existiera W11. Con W11 el enganche existe y es normativo: el **único** módulo de
    producto que referencia la proyección es `nucleo/arranque.py` (escalón 8 de
    NK11.2-bis). Ni el bucle, ni el CLI, ni W9 la consumen directamente (N29).
    """
    raiz_src = Path(__file__).resolve().parent.parent / "src" / "dm_agent"
    permitidos = {"nucleo/arranque.py"}
    usos: list[str] = []
    for py in raiz_src.rglob("*.py"):
        rel = str(py.relative_to(raiz_src))
        if rel == "memoria/bitacora_proyeccion.py":
            continue
        for numero, linea in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            if "regenerar_bitacora(" in linea and "def regenerar_bitacora(" not in linea:
                usos.append(f"{rel}:{numero}: {linea.strip()}")
            if "bitacora_proyeccion" in linea and "memoria/__init__" not in str(py):
                usos.append(f"{rel}:{numero}: {linea.strip()}")
    no_owner = [u for u in usos if not any(u.startswith(p + ":") for p in permitidos)]
    assert no_owner == [], f"consumidores de la proyección fuera del owner W11: {no_owner}"
    assert usos, "W11 debe enganchar la proyección en nucleo/arranque.py (escalón 8)"


def test_api_autonoma_importable():
    """La API W10 se importa y es llamable directamente sin W11."""
    from dm_agent.memoria import bitacora_proyeccion as bp

    assert callable(bp.regenerar_bitacora)
    assert callable(bp.bitacora_divergente)
    assert callable(bp.detectar_bitacora)
    assert callable(bp.render_bitacora)


def test_sin_nuevos_artefactos_en_la_campaña(tmp_path: Path):
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)])
    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    ficheros = sorted(
        str(p.relative_to(tmp_path / "campañas" / CAMPAÑA)).replace("\\", "/")
        for p in (tmp_path / "campañas" / CAMPAÑA).rglob("*")
        if p.is_file()
    )
    assert ficheros == ["estado_partida.json", "narrativa/bitacora.md", "narrativa/entradas.jsonl"]


def test_m_dump_json_es_estable(tmp_path: Path):
    """Sanidad: el fixture `M` es JSON válido y round-trips."""
    _montar(tmp_path, entradas=[_entrada(CAMPAÑA, 1)])
    ruta = tmp_path / "campañas" / CAMPAÑA / "estado_partida.json"
    m = EstadoPartida.model_validate(json.loads(ruta.read_text(encoding="utf-8")))
    assert m.campaña_id == CAMPAÑA
