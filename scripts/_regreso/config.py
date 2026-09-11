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

# Nombre del target del Makefile que ejecuta el verificador de línea base (I-5).
# El target se AÑADE en Wave C; B3 solo define su nombre y comprueba la invariante
# estructural sobre copias. Decisión: 'check-regresion' — sigue la convención de
# puntos guion del Makefile existente (check-config) y nombra lo que hace.
TARGET_VERIFICADOR: str = "check-regresion"

# Ficheros de config rival de pytest cuya existencia es roja (I-4).
CONFIG_RIVAL_PYTEST: frozenset[str] = frozenset(
    {
        "pytest.ini",
        "tox.ini",
        "setup.cfg",
        "pytest.toml",
    }
)

# Inventario congelado de directivas # noqa fuera de Zona A (§8).
# Inventario de directivas # noqa legales en Zona B, como MULTICONJUNTO: una ruta
# con varias directivas del mismo código aparece una vez por directiva
# (actualizar_linea_base.py trae tres imports tras el sys.path.insert, cada uno
# con su propia E402).
NOQA_ZONA_B: tuple[tuple[str, str], ...] = (
    ("src/dm_agent/nucleo/agente.py", "BLE001"),
    ("src/dm_agent/nucleo/bucle.py", "BLE001"),
    ("src/dm_agent/estado/transicion.py", "F401"),
    ("scripts/check_perfil.py", "E402"),
    ("scripts/check_llm_mock.py", "E402"),
    # Wave B: entrypoints delgados con el patrón sys.path.insert de check_perfil.py.
    ("scripts/actualizar_linea_base.py", "E402"),
    ("scripts/actualizar_linea_base.py", "E402"),
    ("scripts/actualizar_linea_base.py", "E402"),
    ("scripts/retirar_prueba.py", "E402"),
    # Wave C: el verificador no-pytest (espejo de check_perfil.py) trae cinco
    # imports tras su sys.path.insert, cada uno con su propia E402.
    # Wave D: el import de evaluar_miembros se añade al bloque multi-línea
    # existente de diferencial (una directiva E402 en la línea de cierre),
    # y el import de auditar_supresion añade una sexta E402 (I-3).
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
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
