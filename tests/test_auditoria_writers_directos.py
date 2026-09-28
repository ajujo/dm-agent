"""Auditoría de writers: la capa de planificación pura no escribe (W7, NK4.7-quater).

`estado/planificacion.py` es la frontera PLAN≠APPLY: debe ser **puro** (sin `open`,
`write`, `Path`, `os`, ni imports de los módulos de escritura). Cualquier escritura
real pertenece al coordinador y se inscribe como `EfectoPersistido` en el plan.

Autoridad: kernel R1-05 NK4.7-quater; PLAN §W7 (`test_auditoria_writers_directos`).
"""

from __future__ import annotations

import ast
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
_PLANIFICACION = _SRC / "estado" / "planificacion.py"

#: Nombres/atributos que delatan una escritura o acceso a disco.
_PROHIBIDOS = (
    "open",
    "write",
    "write_text",
    "write_bytes",
    "read_text",
    "read_bytes",
    "Path",
    "os.",
    "shutil",
    "subprocess",
)

#: Módulos de escritura que la capa pura no debe importar.
_MODULOS_PROHIBIDOS = ("dm_agent.persistencia", "dm_agent.memoria", "dm_agent.estado")


def _arbol() -> ast.Module:
    return ast.parse(_PLANIFICACION.read_text(encoding="utf-8"), filename=str(_PLANIFICACION))


def test_planificacion_no_importa_modulos_de_escritura() -> None:
    """`planificacion.py` no importa persistencia/memoria/estado (capa pura)."""
    importados: list[str] = []
    for nodo in ast.walk(_arbol()):
        if isinstance(nodo, ast.Import):
            importados.extend(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.append(nodo.module)
    for modulo in importados:
        assert not modulo.startswith(_MODULOS_PROHIBIDOS), (
            f"planificacion.py importa {modulo!r}: la capa pura no debe tocar escritura "
            "(NK4.7-quater)"
        )


def test_planificacion_no_llama_a_escritura_ni_disco() -> None:
    """Ningún `Call`/`Attribute` de la capa pura escribe ni abre disco."""
    for nodo in ast.walk(_arbol()):
        if isinstance(nodo, ast.Call):
            func = nodo.func
            nombre = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            assert nombre not in _PROHIBIDOS, (
                f"planificacion.py llama a {nombre!r}: PLAN ≠ APPLY (NK4.7-quater)"
            )


def test_planificacion_es_la_unica_capa_pura() -> None:
    """`planificacion.py` existe y la identidad sale del namespace canónico, no del reloj."""
    assert _PLANIFICACION.is_file()
    for nodo in ast.walk(_arbol()):
        if isinstance(nodo, ast.Attribute) and nodo.attr in ("uuid4", "now", "utcnow"):
            raise AssertionError(
                f"planificacion.py usa {nodo.attr!r}: identidad no determinista (NK4.7-ter)"
            )


# --------------------------------------------------------------------------- #
# W7 — planificadores PUROS de las tools reales (split W7/W9)
# --------------------------------------------------------------------------- #

_TOOLS_REALES = ("consecuencia.py", "exploracion.py", "escena.py")
_FUNCIONES_PURAS_W7 = (
    "planificar_consecuencia",
    "planificar_exploracion",
    "planificar_tirada_habilidad",
    "planificar_escena",
    "_calcular_resolver_caida",
    "_calcular_resolver_accion",
    "_calcular_tirada_habilidad",
    "_calcular_transicionar",
)
_PROHIBIDAS_W7 = (
    "registrar_entrada",
    "escribir_bytes_exactos",
    "escribir_bytes_entrada",
    "write_text",
    "write_bytes",
    "open",
    "publicar_efecto",
    "publicar_efecto_aplicado",
    "producir_efecto",
    "ejecutar_efecto",
    "ejecutar_efecto_fisico",
    "guardar_ficha",
    "guardar_estado_partida",
    "uuid4",
)


def _nombre_llamada(nodo: ast.Call) -> str:
    func = nodo.func
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


def _funciones(path: ast.Module) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in ast.walk(path) if isinstance(n, ast.FunctionDef)}


def test_planificadores_reales_no_escriben_ni_ejecutan_apply() -> None:
    """Los `planificar_*`/`_calcular_*` reales no escriben ni llaman a APPLY (W7)."""
    for nombre_fichero in _TOOLS_REALES:
        ruta = _SRC / "herramientas" / nombre_fichero
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        funciones = _funciones(arbol)
        for pura in _FUNCIONES_PURAS_W7:
            nodo = funciones.get(pura)
            if nodo is None:
                continue
            for sub in ast.walk(nodo):
                if isinstance(sub, ast.Call):
                    llamada = _nombre_llamada(sub)
                    assert llamada not in _PROHIBIDAS_W7, (
                        f"{nombre_fichero}:{pura} llama a {llamada!r}: PLAN ≠ APPLY "
                        "(W7; la aplicación es W9)"
                    )


def test_registro_interno_no_es_capability_gate() -> None:
    """El registro de planificadores es interno: no usa el registry público de tools."""
    ruta = _SRC / "herramientas" / "planificadores.py"
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    importados: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module:
            importados.append(nodo.module + "." + ",".join(a.name for a in nodo.names))
        elif isinstance(nodo, ast.Import):
            importados.extend(a.name for a in nodo.names)
    unido = " ".join(importados)
    assert "RegistroPlanificadores" in unido
    assert "RegistroHerramientas" not in unido, "no debe usar el registry público de tools"
    assert "seleccion_tools" not in unido, "no debe exponer tools al LLM (W8b)"
