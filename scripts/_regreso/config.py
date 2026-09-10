"""Tabla autoritativa de configuración para el contrato de regresión R0-04.

Qué protege: que la configuración que hace que pytest signifique algo no se
reduzca (I-4). Todo endurecimiento es legal; solo la reducción es roja.
Qué NO protege: que la configuración sea semánticamente correcta.

Las tablas son frozensets/tuples inmutables. Anti-ampliación: ninguna entrada
nueva de R0-04 en ninguna tabla (§9, pieza 5).
"""

from __future__ import annotations

# Claves permitidas en [tool.pytest.ini_options] del pyproject.toml.
# xfail_strict está deliberadamente AUSENTE hoy (no se usa).
CLAVES_PERMITIDAS: frozenset[str] = frozenset(
    {
        "addopts",
        "filterwarnings",
        "testpaths",
    }
)

# Whitelist por token para addopts. -v es legal; --deselect, -m, -k, etc. no.
TOKENS_ADDOPTS: frozenset[str] = frozenset(
    {
        "-ra",
        "--strict-markers",
        "-v",
        "-x",
        "--tb=short",
        "--tb=long",
        "--tb=line",
        "-q",
        "--co",
        "--collect-only",
    }
)

# Inventario de hooks permitidos en conftest.py. Hoy: vacío.
# Cualquier hook nuevo es rojo (I-4).
HOOKS_PERMITIDOS: frozenset[str] = frozenset()

# Inventario congelado de directivas # noqa fuera de Zona A (§8).
# Pares (ruta_relativa, código). Exactamente 5 hoy.
NOQA_ZONA_B: frozenset[tuple[str, str]] = frozenset(
    {
        ("src/dm_agent/nucleo/agente.py", "BLE001"),
        ("src/dm_agent/nucleo/bucle.py", "BLE001"),
        ("src/dm_agent/estado/transicion.py", "F401"),
        ("scripts/check_perfil.py", "E402"),
        ("scripts/check_llm_mock.py", "E402"),
    }
)

# Módulos de primer nivel que no pueden existir como .py en tests/**.
# Evita que tests/dm_agent.py tape el paquete real.
MODULOS_PROHIBIDOS_EN_TESTS: frozenset[str] = frozenset(
    {
        "dm_agent",
    }
)

# Patrones de per-file-ignores / extend-exclude de ruff que alcanzan a tests/**.
# Hoy: vacío (no hay ignorados que afecten a tests/).
IGNORADOS_RUFF: frozenset[str] = frozenset()
