"""Tabla autoritativa de configuración para el contrato de regresión R0-04.

Qué protege: que la configuración que hace que pytest signifique algo no se
reduzca (I-4). Todo endurecimiento es legal; solo la reducción es roja.
Qué NO protege: que la configuración sea semánticamente correcta.

Las tablas son frozensets/tuples inmutables. Anti-ampliación: ninguna entrada
nueva de R0-04 en ninguna tabla (§9, pieza 5).
"""

from __future__ import annotations

from pathlib import Path

# Claves permitidas en [tool.pytest.ini_options] del pyproject.toml.
# xfail_strict está deliberadamente AUSENTE hoy (no se usa).
# ``pythonpath = ["."]`` es necesaria para que los tests importen ``scripts.*``
# bajo ``pytest`` pelado (``make check``); sin ella solo funcionan bajo
# ``python -m pytest`` (que añade el cwd). Ver CLAVES_OBLIGATORIAS.
CLAVES_PERMITIDAS: frozenset[str] = frozenset(
    {
        "addopts",
        "filterwarnings",
        "pythonpath",
        "testpaths",
    }
)

# Claves de ini que deben PERMANECER: perder cualquiera es reducción (I-4).
# ``addopts`` lleva el whitelist y ``--strict-markers``; ``filterwarnings`` el
# paraguas de warnings-as-errors; ``testpaths`` acota qué se colecta;
# ``pythonpath`` mantiene ``scripts.*`` importable bajo ``pytest`` pelado (perderla
# rompe la importación de las guardas: es reducción real). Tabla congelada.
CLAVES_OBLIGATORIAS: frozenset[str] = frozenset(
    {
        "addopts",
        "filterwarnings",
        "pythonpath",
        "testpaths",
    }
)

# Whitelist por token para addopts. -v es legal; --deselect, -m, -k, etc. no.
# Se excluyen deliberadamente los tokens que DESHABILITAN la ejecución: una sola
# línea `addopts = "... --collect-only"` haría que pytest coleccionara sin ejecutar
# ningún test y saliera con rc=0, desactivando todo el contrato con un diff de una
# línea. `-q`/`-v`/`-x`/`--tb*` no suprimen ejecución y sí son legales.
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
    }
)

# Tokens que NUNCA deben aparecer en addopts (anulan la ejecución de tests).
# Son además ilegales por no estar en la whitelist; se listan explícitos para que
# el negro de la guarda los nombre y para documentar el motivo de la exclusión.
TOKENS_ADDOPTS_PROHIBIDOS: frozenset[str] = frozenset(
    {
        "--co",
        "--collect-only",
    }
)

# Tokens que deben PERMANECER en addopts: perderlos es reducción (I-4), no solo
# un cambio neutro. `--strict-markers` es el paraguas contra marcadores no
# declarados; quitarlo abriría la puerta a `@pytest.mark.<nada>` silencioso.
TOKENS_ADDOPTS_OBLIGATORIOS: frozenset[str] = frozenset(
    {
        "--strict-markers",
    }
)

# Directorios que los walk de proyecto-completo (auditoria # noqa Zona B, scan de
# conftest rival) NO deben pisar: entornos y worktrees anidados que viven *dentro*
# del proyecto pero no son arbol fuente. Sin esto, un `.worktrees/<rama>/` o un
# `.venv/` coexistiendo hacia que el auditor viera copias de los propios scripts y
# los reportara como violaciones (falsos positivos). Se compara por **nombre de
# componente de ruta**, no por prefijo, para poder vivir en cualquier nivel.
DIRS_EXCLUIDOS_WALK: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        ".worktrees",
        ".scratch",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        "node_modules",
    }
)


def ruta_excluida(ruta_rel: str) -> bool:
    """True si alguna componente de la ruta relativa cae en DIRS_EXCLUIDOS_WALK."""
    return any(parte in DIRS_EXCLUIDOS_WALK for parte in Path(ruta_rel).parts)


# Valor obligatorio de filterwarnings: el ini debe conservar "error" (convertir
# warnings en fallos). `filterwarnings = ["ignore"]` sería una reducción que el
# I-4 enumera como roja aunque la clave siga presente.
FILTERWARNINGS_OBLIGATORIO: frozenset[str] = frozenset({"error"})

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
    # Wave C: el verificador no-pytest (espejo de check_perfil.py) trae imports
    # tras su sys.path.insert, cada uno con su propia E402.
    # Wave E: se cablean las condiciones de silencio (noqa), sombra y config
    # (violaciones), anadiendo imports al bloque (config pasa a bloque multilínea
    # con E402 en la apertura). Siete E402 en total en check_linea_base.py.
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
    ("scripts/check_linea_base.py", "E402"),
)

# Valor(es) que ``testpaths`` debe cubrir: el directorio de tests donde viven
# las guardas. Reducirlo a un subdirectorio (p. ej. ["tests/unit"]) excluiría los
# tests del contrato de la pasada de pytest sin tocar un solo test, y las guardas
# pytest-side no se ejecutarían (auto-exención de la misma clase que --co).
# Se exige que algún entrada de testpaths cubra este prefijo.
TESTPATHS_OBLIGATORIO: str = "tests"


# Marcadores de pytest que existen sin declararlos (builtins). Un
# ``@pytest.mark.X`` cuyo X está aquí o en la tabla ini ``markers`` está
# declarado; cualquiera otro es un marcador no declarado (rojo, I-3 familia 1).
# Tabla congelada (frontera autorizada): ampliarla es anti-ampliable por ==.
MARCADORES_BUILTIN: frozenset[str] = frozenset(
    {
        "parametrize",
        "usefixtures",
        "tryfirst",
        "trylast",
        "hookwrapper",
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
