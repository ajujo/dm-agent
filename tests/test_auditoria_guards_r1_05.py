"""Guards estructurales de W12 (R1-05): cierre de escapes productivos.

Autoridad: kernel `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (NK4.7-quater,
NK4.8, NK11.1, NK11.8; N2, N3) y PLAN §W12. La SPEC histórica no es normativa.

W12 **no** rediseña el camino productivo (W9) ni el gate (W8b): hace imposible
saltarse una semántica ya existente. Cada guard es load-bearing y tiene:

* **BLANCO** — el árbol productivo real pasa (W9/W10/W11 + seams legacy permitidos);
* **NEGRO** — la violación mínima inyectada en un fragmento aislado hace el guard RED.

Guards:

* ``G-W12-3`` — ningún efecto fuera del coordinador en el camino durable: suma cruda
  (``open("w")``, ``Path.open("w")``, ``os.open``/``os.replace``/``os.unlink``,
  ``json.dump``, ``write_text``/``write_bytes``) y writers productivos conocidos,
  evaluados **por módulo/función**, sin exigir co-ocurrencia productor+writer en la
  misma ``FunctionDef`` (cierre F-01).
* ``G-W12-5`` — un solo coordinador por owner y un solo escritor de ``M``:
  ``turno.confirmar`` por la seam INTERNAL ``dispatch_interno`` (NK11.8, N2). Escanea
  **todo** ``nucleo/`` y resuelve aliases (cierre F-02).
* ``G-W12-4`` — ``INTERNAL`` no invocable externamente; filtro por **capacidad**, nunca
  por lista de nombres; única INTERNAL ``turno.confirmar`` (NK11.1, I-W13).
"""

from __future__ import annotations

import ast
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from dm_agent.herramientas.base import CAPACIDAD_INTERNAL, CAPACIDAD_PUBLIC, capacidad_de
from dm_agent.herramientas.registro import HerramientaNoAccesible
from tests._auditoria_w12_ast import (
    Aliases,
    construcciones_coordinador,
    es_sink_raw,
    fallos_coordinador_no_resuelto,
    nombre_llamada,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
_NUCLEO = SRC / "nucleo"
_TURNO_DURABLE = _NUCLEO / "turno_durable.py"
_BUCLE = _NUCLEO / "bucle.py"
_REGISTRO = SRC / "herramientas" / "registro.py"

#: Writers productivos conocidos (W9/W12): su llamada conduce a un efecto durable.
#: No incluye al conmutador (es el dueño de la escritura) ni a los readers.
_WRITERS_DIRECTOS = frozenset(
    {
        "registrar_usuario",
        "registrar_asistente",
        "registrar_tool_call",
        "registrar_tool_result",
        "registrar_entrada",
        "guardar_estado_partida",
        "escribir_estado_partida",
        "escribir_bytes_evento",
        "write_text",
        "write_bytes",
        "_escribir_json_atomico",
        "_escribir_lista_atomico",
    }
)

#: Funciones legacy (pre-W12) autorizadas a escribir su estado por la vía no-durable.
#: Autoridad: PLAN/W9 documentan `agente.responder` (y su streaming no-durable
#: `responder_stream`/`_ejecutar_ronda_tools` hasta DM-14) y las ramas no-durables de
#: `nucleo/bucle.py` (`_cerrar_fallback`, `_dispatch_y_formatear`) como camino previo
#: sin `M` v2; R1-06 es quien las retira. La exención es **símbolo a símbolo**, no de
#: módulo: cualquier writer nuevo fuera de estas funciones es RED.
_LEGACY_WRITER_EXEMPT = frozenset(
    {
        ("agente.py", "responder"),
        ("agente.py", "responder_stream"),
        ("agente.py", "_ejecutar_ronda_tools"),
        # DM-18b: helper de `S.user` llamado SOLO desde `responder`/`responder_stream`.
        ("agente.py", "_registrar_usuario_idempotente"),
        ("bucle.py", "_cerrar_fallback"),
        ("bucle.py", "_dispatch_y_formatear"),
    }
)

#: Nombres internos/API que un gate/filtro **no** puede usar como lista negra (NK11.1).
_NOMBRES_DE_TOOLS = ("turno.confirmar", "turno_confirmar")


def _funciones(arbol: ast.Module) -> list[ast.FunctionDef]:
    return [n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)]


def _leer(archivo: Path) -> ast.Module:
    return ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))


# --------------------------------------------------------------------------- #
# G-W12-3 — ningún efecto fuera del coordinador (F-01)
# --------------------------------------------------------------------------- #


def _violaciones_efectos(arbol: ast.Module, archivo: str) -> list[str]:
    """Sumideros físicos crudos y writers directos en un módulo de ``nucleo/``.

    Evalúa el **módulo/función** como unidad estructural: un writer movido a un helper
    no evade la regla (ya no se exige co-ocurrencia con un productor en la misma
    ``FunctionDef``). Las funciones legacy pre-W12 se eximen símbolo a símbolo.
    """
    aliases = Aliases(arbol)
    violaciones: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            sink = es_sink_raw(nodo, aliases)
            if sink:
                violaciones.append(f"{archivo}:{nodo.lineno} sumidero físico {sink} (NK4.7-quater)")
    for fn in _funciones(arbol):
        if (archivo, fn.name) in _LEGACY_WRITER_EXEMPT:
            continue
        for nodo in ast.walk(fn):
            if isinstance(nodo, ast.Call) and nombre_llamada(nodo.func) in _WRITERS_DIRECTOS:
                violaciones.append(
                    f"{archivo}:{fn.name}:{nodo.lineno} writer directo "
                    f"{nombre_llamada(nodo.func)} (NK4.7-quater)"
                )
    return violaciones


def _efectos(codigo: str, archivo: str = "_probe_w12.py") -> list[str]:
    return _violaciones_efectos(ast.parse(codigo), archivo)


def test_w12_blanco_ningun_efecto_fuera_del_coordinador():
    """BLANCO: ningún módulo de `nucleo/` escribe fuera del coordinador."""
    violaciones: list[str] = []
    for archivo in sorted(_NUCLEO.glob("*.py")):
        violaciones.extend(_violaciones_efectos(_leer(archivo), archivo.name))
    assert violaciones == [], (
        "NK4.7-quater/N3: efecto fuera del coordinador en el camino durable -> "
        + "; ".join(violaciones)
    )


def test_w12_helper_legacy_de_s_user_solo_se_llama_desde_caminos_legacy():
    """La exención de `_registrar_usuario_idempotente` no abre un writer en el camino durable."""
    llamadores = {
        (archivo.name, fn.name)
        for archivo in sorted(_NUCLEO.glob("*.py"))
        for fn in _funciones(_leer(archivo))
        for nodo in ast.walk(fn)
        if isinstance(nodo, ast.Call)
        and nombre_llamada(nodo.func) == "_registrar_usuario_idempotente"
    }
    assert llamadores
    assert llamadores <= _LEGACY_WRITER_EXEMPT, llamadores


def test_w12_blanco_lecturas_y_json_dumps_no_son_sinks():
    """BLANCO: lecturas y serialización no son efectos físicos (sin falsos positivos)."""
    codigo = (
        "import json\n"
        "def lee(p):\n"
        "    with open(p, 'r') as fh:\n"
        "        return fh.read()\n"
        "def lee_path(p):\n"
        "    return p.open('rb').read()\n"
        "def serializa(x):\n"
        "    return json.dumps(x)\n"
        "def escribe_texto_lectura(p):\n"
        "    return p.open('r', encoding='utf-8').read()\n"
    )
    assert _efectos(codigo) == []


def test_w12_negro_open_raw_writer_marca():
    """NEGRO F-01: `open(..., "w")` es un sumidero físico y marca."""
    assert _efectos("def f(p):\n    with open(p, 'w') as fh:\n        fh.write('x')\n")


def test_w12_negro_path_open_raw_writer_marca():
    """NEGRO F-01: `Path(...).open("w")` marca."""
    codigo = "from pathlib import Path\ndef f(p):\n    return Path(p).open('w')\n"
    assert _efectos(codigo)


def test_w12_negro_os_raw_writer_marca():
    """NEGRO F-01: primitivas `os` de escritura (`os.open`, `os.replace`) marcan."""
    assert _efectos("import os\ndef f(p):\n    return os.open(p, os.O_WRONLY)\n")
    assert _efectos("import os\ndef f(a, b):\n    os.replace(a, b)\n")
    assert _efectos("import os\ndef f(p):\n    os.unlink(p)\n")


def test_w12_negro_json_dump_marca():
    """NEGRO F-01: `json.dump` escribe en un fichero y marca."""
    codigo = "import json\ndef f(obj, fh):\n    json.dump(obj, fh)\n"
    assert _efectos(codigo)


def test_w12_negro_helper_writer_marca():
    """NEGRO F-01: un writer en un helper no evade la regla por no compartir función."""
    codigo = (
        "def _probe(contexto):\n"
        "    contexto.guardar_estado_partida(None, None)\n"
        "def ejecutar_normal(co):\n"
        "    co.producir_efecto(None)\n"
        "    _probe(co)\n"
    )
    assert _efectos(codigo)


def test_w12_negro_un_writer_directo_junto_al_coordinador_marca():
    """NEGRO: un writer directo junto a un productor del coordinador marca."""
    codigo = (
        "def turno(co, sesion, entrada):\n"
        "    co.producir_efecto(entrada)\n"
        "    sesion.registrar_usuario(entrada)\n"
    )
    assert _efectos(codigo)


def test_w12_blanco_el_contexto_sale_del_coordinador():
    """BLANCO: `turno_durable.py` hila `ctx.tx` (``co.contexto``) desde el coordinador.

    Efectos y planificación comparten **un** contexto transaccional (NK4.6); no se
    construye un segundo `ContextoUnidad` a mano.
    """
    arbol = _leer(_TURNO_DURABLE)
    contextos = [
        n for n in ast.walk(arbol) if isinstance(n, ast.Attribute) and n.attr == "contexto"
    ]
    assert contextos, "turno_durable.py no lee `co.contexto`: no hila ctx.tx"
    construcciones = [
        n
        for n in ast.walk(arbol)
        if isinstance(n, ast.Call) and nombre_llamada(n.func) == "ContextoUnidad"
    ]
    assert construcciones == [], (
        "turno_durable.py construye un `ContextoUnidad` a mano: el contexto es del "
        "coordinador (co.contexto), no del turno"
    )


def test_w12_negro_contexto_construido_a_mano_marca():
    """NEGRO: un `ContextoUnidad` construido en el turno marca."""
    codigo = "def f(co):\n    return ContextoUnidad(co, 'tx')\n"
    arbol = ast.parse(codigo)
    construcciones = [
        n
        for n in ast.walk(arbol)
        if isinstance(n, ast.Call) and nombre_llamada(n.func) == "ContextoUnidad"
    ]
    assert construcciones


# --------------------------------------------------------------------------- #
# G-W12-5 — un solo coordinador y un solo escritor de `M` (F-02)
# --------------------------------------------------------------------------- #

#: Owners autorizados a construir su coordinador (NK11.3/I-W11): el turno durable y
#: las dos operaciones de bootstrap. Cualquier otra construcción en `nucleo/` es RED.
_OWNERS_DEL_COORDINADOR = frozenset(
    {
        ("turno_durable.py", "_coordinador"),
        ("turno_durable.py", "bootstrap_campaña"),
        ("turno_durable.py", "recuperar_bootstrap_campaña"),
    }
)


def _violaciones_coordinador(arbol: ast.Module, archivo: str) -> list[str]:
    """Coordinadores fuera de owner o sin la seam INTERNAL, en **todo** ``nucleo/``."""
    violaciones: list[str] = []
    for funcion, linea, call in construcciones_coordinador(arbol):
        if (archivo, funcion) not in _OWNERS_DEL_COORDINADOR:
            violaciones.append(
                f"{archivo}:{funcion}:{linea} CoordinadorUnidad fuera de owner (I-W11/NK11.8)"
            )
            continue
        if "despachador_interno" not in {kw.arg for kw in call.keywords}:
            violaciones.append(
                f"{archivo}:{funcion}:{linea} coordinador sin `despachador_interno` (NK11.8)"
            )
    return violaciones


def test_w12_blanco_un_solo_coordinador_y_seam_internal():
    """BLANCO: cada coordinador de `nucleo/` se construye en su owner y con la seam INTERNAL.

    Escanea **todo** `nucleo/`, resuelve aliases y exige `despachador_interno`: el commit
    usa siempre la tool registrada INTERNAL (NK11.8), nunca una instancia directa ni
    escritura de `M`. Un segundo coordinador escondido en otro módulo marca.
    """
    violaciones: list[str] = []
    total = 0
    for archivo in sorted(_NUCLEO.glob("*.py")):
        arbol = _leer(archivo)
        total += len(construcciones_coordinador(arbol))
        violaciones.extend(_violaciones_coordinador(arbol, archivo.name))
        violaciones.extend(f"{archivo.name} {v}" for v in fallos_coordinador_no_resuelto(arbol))
    assert violaciones == [], (
        "I-W11/NK11.8: coordinador fuera de owner o sin seam INTERNAL -> " + "; ".join(violaciones)
    )
    assert total >= 1, "no se encontró ningún `CoordinadorUnidad` en el borde"


def test_w12_negro_segundo_coordinador_marca():
    """NEGRO F-02: un segundo `CoordinadorUnidad` en `bucle.py` marca."""
    codigo = (
        "from dm_agent.estado.coordinador import CoordinadorUnidad\n"
        "def otro(raiz, c):\n"
        "    return CoordinadorUnidad(raiz, c)\n"
    )
    assert _violaciones_coordinador(ast.parse(codigo), "bucle.py")


def test_w12_negro_coordinador_alias_marca():
    """NEGRO F-02: un alias trivial del coordinador no evade la regla."""
    codigo = (
        "from dm_agent.estado.coordinador import CoordinadorUnidad as CU\n"
        "def otro(raiz, c):\n"
        "    return CU(raiz, c)\n"
    )
    assert _violaciones_coordinador(ast.parse(codigo), "arranque.py")


def test_w12_negro_coordinador_package_import_marca():
    """NEGRO F-03: `from pkg import sub; sub.CoordinadorUnidad(...)` no evade."""
    codigo = (
        "from dm_agent.estado import coordinador\n"
        "def otro(raiz, c):\n"
        "    return coordinador.CoordinadorUnidad(raiz, c)\n"
    )
    assert _violaciones_coordinador(ast.parse(codigo), "arranque.py")


def test_w12_negro_coordinador_relative_import_marca():
    """NEGRO F-03: `from ..estado import coordinador` no evade."""
    codigo = (
        "from ..estado import coordinador\n"
        "def otro(raiz, c):\n"
        "    return coordinador.CoordinadorUnidad(raiz, c)\n"
    )
    assert _violaciones_coordinador(ast.parse(codigo), "arranque.py")


def test_w12_negro_coordinador_no_resoluble_marca():
    """NEGRO F-03 fail-closed: `CoordinadorUnidad` con prefijo no resoluble marca."""
    codigo = "def otro(raiz, c):\n    return misterio.CoordinadorUnidad(raiz, c)\n"
    assert fallos_coordinador_no_resuelto(ast.parse(codigo))


def test_w12_blanco_coordinador_package_import_con_seam_no_marca():
    """BLANCO F-03: package-import con owner y `despachador_interno` es GREEN."""
    codigo = (
        "from dm_agent.estado import coordinador\n"
        "def _coordinador(self):\n"
        "    return coordinador.CoordinadorUnidad(\n"
        "        self.raiz, self.c, despachador_interno=self.registro.dispatch_interno\n"
        "    )\n"
    )
    arbol = ast.parse(codigo)
    assert _violaciones_coordinador(arbol, "turno_durable.py") == []
    assert fallos_coordinador_no_resuelto(arbol) == []


def test_w12_blanco_call_irrelevante_desconocido_no_marca():
    """BLANCO F-03: un call desconocido irrelevante no dispara fail-closed."""
    codigo = "def f():\n    return misterio.helper_normal(1, 2)\n"
    assert fallos_coordinador_no_resuelto(ast.parse(codigo)) == []


def test_w12_negro_commit_sin_seam_internal_marca():
    """NEGRO: `_coordinador` sin `despachador_interno` no pasaría el blanco."""
    codigo = "def _coordinador(self):\n    return CoordinadorUnidad(self.raiz, self.c)\n"
    arbol = ast.parse(codigo)
    construcciones = construcciones_coordinador(arbol)
    assert construcciones, "el detector no vio la construcción"
    assert "despachador_interno" not in {kw.arg for kw in construcciones[0][2].keywords}


# --------------------------------------------------------------------------- #
# G-W12-4 — INTERNAL no invocable externamente; filtro por capacidad
# --------------------------------------------------------------------------- #


def _nombres_internos_hardcodeados(fuente: str) -> list[str]:
    """Nombres de tool usados como **literales** en una fuente (lista negra prohibida)."""
    arbol = ast.parse(fuente)
    literales = {
        n.value for n in ast.walk(arbol) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    return [nombre for nombre in _NOMBRES_DE_TOOLS if nombre in literales]


def test_w12_blanco_gate_por_capacidad_no_por_nombre():
    """BLANCO: el gate/filtro de `registro.py` es por `capacidad_de`, sin lista negra."""
    fuente = _REGISTRO.read_text(encoding="utf-8")
    assert "capacidad_de(" in fuente, "el gate no decide por capacidad declarada"
    assert _nombres_internos_hardcodeados(fuente) == [], (
        "registro.py hardcodea nombres de tools: el gate debe ser por capacidad (NK11.1)"
    )


def test_w12_negro_lista_negra_de_nombres_marca():
    """NEGRO: una lista negra de nombres marca."""
    assert _nombres_internos_hardcodeados("OCULTAS = {'turno_confirmar'}\n") != []
    assert _nombres_internos_hardcodeados("if h.nombre == 'turno.confirmar': pass\n") != []


def test_w12_blanco_join_fase0_rechaza_internal():
    """BLANCO: el JOIN-FASE-0 del LLM rechaza INTERNAL antes de planificar (NK11.1)."""
    arbol = _leer(_TURNO_DURABLE)
    fn = next(fn for fn in _funciones(arbol) if fn.name == "_join_fase_0")
    nombres = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
    assert "CAPACIDAD_INTERNAL" in nombres, (
        "`_join_fase_0` no rechaza INTERNAL: el LLM podría invocar una tool INTERNAL"
    )


def test_w12_negro_join_fase0_sin_gate_marca():
    """NEGRO: un `_join_fase_0` sin el gate INTERNAL no pasaría el blanco."""
    codigo = "def _join_fase_0(co, tool, args):\n    return None\n"
    fn = next(fn for fn in _funciones(ast.parse(codigo)) if fn.name == "_join_fase_0")
    nombres = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
    assert "CAPACIDAD_INTERNAL" not in nombres


def _registro_productivo(tmp_path: Path):
    """Registro real del borde `_crear_registro` con su conmutador cableado."""
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.gestor import GestorEstado
    from dm_agent.estado.transicion import GestorTransiciones
    from dm_agent.nucleo.bucle import _crear_registro

    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos)
    gestor.cablear(transiciones)
    return _crear_registro(
        gestor,
        eventos,
        MagicMock(),  # memoria_narrativa
        MagicMock(),  # resumidor
        MagicMock(),  # cierre
        tmp_path / "sesiones",
        MagicMock(),  # entidades_narrativas
        MagicMock(),  # combate
        transiciones=transiciones,
    )


def test_w12_blanco_unica_internal_y_no_expuesta(tmp_path: Path):
    """BLANCO: `turno.confirmar` es la única INTERNAL y no es invocable externamente.

    Reafirmación de W8b sobre el registro **productivo** (no un registro sintético): el
    vocabulario externo la omite y `dispatch_api` (EXTERNAL) la rechaza antes de ejecutar.
    """
    registro = _registro_productivo(tmp_path)
    internas = {
        h.nombre for h in registro._herramientas.values() if capacidad_de(h) == CAPACIDAD_INTERNAL
    }
    assert internas == {"turno.confirmar"}, f"tools INTERNAL inesperadas: {sorted(internas)}"
    externos = {e["function"]["name"] for e in registro.esquemas_disponibles(None)}
    assert "turno_confirmar" not in externos, "la tool INTERNAL no debe exponerse al LLM"
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno_confirmar", None)
    with pytest.raises(HerramientaNoAccesible):
        registro.dispatch_api("turno.confirmar", None)


def test_w12_negro_capacidad_public_expone_internal(tmp_path: Path):
    """NEGRO: si la única INTERNAL degrada a PUBLIC, el guard de unicidad la marca."""
    registro = _registro_productivo(tmp_path)
    tool = registro.obtener("turno.confirmar")
    # Inyecta la violación mínima en memoria (no en disco): el guard mira `capacidad_de`.
    capacidad_original = tool.capacidad
    try:
        tool.capacidad = CAPACIDAD_PUBLIC
        internas = {
            h.nombre
            for h in registro._herramientas.values()
            if capacidad_de(h) == CAPACIDAD_INTERNAL
        }
        assert internas != {"turno.confirmar"}, "el guard no detectó la degradación a PUBLIC"
    finally:
        tool.capacidad = capacidad_original


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
