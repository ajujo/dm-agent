"""Motor de diferencial del contrato de regresión R0-04 (línea base vs árbol).

Qué protege: que ninguna def de test registrada pierda su def, baje una métrica,
gane una aserción trivial o incumpla el suelo universal; que ningún miembro de los
universos derivados (tests, helpers, fixtures, hooks) desaparezca sin retirada
referenciada ni se debilite (I-7a/I-7b); que un id retirado no se reintroduzca sin
decisión, y que la línea base exista y sea estricta (I-1/I-2/I-6).
Qué NO protege: que las métricas sean semánticamente correctas (eso es I-2 del
descubrimiento) ni la supresión de tests (I-3, otra guarda).

La identidad es ``<ruta relativa a tests/>::<qualname relativo al módulo>``, la
misma que produce :func:`scripts._regreso.descubrimiento.descubrir_tests`. Los
nodeids de pytest llevan el prefijo ``tests/`` y corchetes de parametrización; la
identidad canónica no (la parametrización es una métrica, no identidad).

Estados (§4): nuevo, sin_cambio, cambiado_no_debil (verdes); debilitado, ausente,
retirada_reintroducida, linea_base_ausente (rojos). Ningún cardinal de universo
aparece en un assert: crecer es verde.
"""

from __future__ import annotations

import ast
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import scripts._regreso.descubrimiento as descubrimiento
from scripts._regreso.descubrimiento import (
    METRICAS,
    descubrir_fixtures,
    descubrir_helpers,
    descubrir_hooks,
    descubrir_tests,
)
from scripts._regreso.registro import LineaBaseIleal, Registro

# Estados verdes: no hay degradación.
VERDE = frozenset({"nuevo", "sin_cambio", "cambiado_no_debil"})
# Estados rojos: el contrato se ha roto.
ROJO = frozenset({"debilitado", "ausente", "retirada_reintroducida", "linea_base_ausente"})


# Las métricas ordinales comparables (una baja cualquiera ⇒ debilitado) se
# derivan de la fuente única ``descubrimiento.METRICAS`` (import directo arriba).
class ContratoRoto(Exception):
    """El contrato de regresión se ha roto: hay al menos un estado rojo."""

    def __init__(self, fallos: list[str]) -> None:
        self.fallos = fallos
        super().__init__("; ".join(fallos))


@dataclass(frozen=True)
class ResultadoDiferencial:
    """Resultado del diferencial para una identidad.

    estado ∈ {nuevo, sin_cambio, cambiado_no_debil, debilitado, ausente,
    retirada_reintroducida}. ``motivos`` lista las métricas que bajaron / la
    aserción trivial detectada (solo en rojo).
    """

    id: str
    estado: str
    motivos: tuple[str, ...] = ()


def _es_trivial(node: ast.Assert) -> bool:
    """True si una aserción es trivial según §6: ``assert True``, ``assert 1 == 1``
    o comparaciones de literales idénticos.

    No cuenta como trivial una comparación de constantes con valor distinto
    (``assert 3 < 4``): sigue siendo una comprobación, aunque sea determinista.
    """
    cond = node.test
    # assert True / assert False: condición que es un literal booleano.
    if isinstance(cond, ast.Constant) and isinstance(cond.value, bool):
        return True
    # assert <literal> == <mismo literal> (1 == 1, "a" == "a", ...).
    if isinstance(cond, ast.Compare) and len(cond.ops) == 1:
        izq = cond.left
        der = cond.comparators[0]
        if (
            isinstance(izq, ast.Constant)
            and isinstance(der, ast.Constant)
            and izq.value == der.value
        ):
            return True
    return False


def _hay_asercion_trivial_en(node: ast.AST) -> bool:
    """True si el nodo contiene al menos una aserción trivial."""
    return any(_es_trivial(c) for c in ast.walk(node) if isinstance(c, ast.Assert))


def _cargar_retiradas(raiz: Path) -> set[str]:
    """Carga de tests/_regreso/retiradas.jsonl (ids retirados).

    El esquema de una retirada es ``{id, ref}``, no el de la línea base; por eso
    se parsea aquí con json estricto en lugar de reutilizar :class:`Registro`.
    Fichero ausente o vacío ⇒ 0 ids. Una línea ilegible aborta (gate).
    """
    ruta = raiz / "tests" / "_regreso" / "retiradas.jsonl"
    if not ruta.exists():
        return set()

    import json as _json

    ids: set[str] = set()
    for i, linea in enumerate(
        (ln for ln in ruta.read_text(encoding="utf-8").split("\n") if ln.strip()), start=1
    ):
        try:
            obj = _json.loads(linea)
        except _json.JSONDecodeError as e:
            raise ContratoRoto([f"retiradas.jsonl línea {i} no parsea: {e}"]) from e
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str) or not obj["id"]:
            raise ContratoRoto([f"retiradas.jsonl línea {i}: falta 'id' string no vacío"])
        ids.add(obj["id"])
    return ids


def _normalizar_id(valor: str) -> str:
    """Normaliza identidades de tests/miembros para portabilidad Unicode.

    macOS puede exponer nombres de fichero en NFD mientras la línea base
    persistida usa NFC. Para el contrato ambas formas representan la misma
    identidad lógica.
    """
    return unicodedata.normalize("NFC", valor)


def _cargar_linea_base(raiz: Path) -> list[dict[str, Any]]:
    """Carga estricta de tests/_regreso/linea_base.jsonl.

    Fichero ausente o vacío ⇒ 0 entradas (legal). Un contenido ilegal se propaga
    como :class:`ContratoRoto` con estado ``linea_base_ausente`` (gate roto).
    """
    ruta = raiz / "tests" / "_regreso" / "linea_base.jsonl"
    if not ruta.exists():
        return []
    reg = Registro(ruta)
    try:
        return reg.cargar()
    except LineaBaseIleal as e:
        raise ContratoRoto([f"linea_base_ausente: {e}"]) from e


def _nodos_test(raiz: Path) -> dict[str, ast.AST]:
    """Mapea id canónico → nodo AST de cada def test_* del árbol actual."""
    raiz_tests = raiz / "tests"
    if not raiz_tests.exists():
        return {}
    resultado: dict[str, ast.AST] = {}
    for ruta_rel, qn, node in descubrimiento.iterar_funcs(raiz_tests):
        if descubrimiento.es_test(qn):
            resultado[f"{ruta_rel}::{qn}"] = node
    return resultado


def evaluar_diferencial(raiz: Path) -> list[ResultadoDiferencial]:
    """Evalúa el diferencial línea base vs árbol.

    No lanza por estados rojos medibles (el orquestador del gate decide); solo
    lanza :class:`ContratoRoto` ante condiciones de gate (base/retiradas ilegales).
    """
    retiradas = _cargar_retiradas(raiz)
    linea_base = _cargar_linea_base(raiz)

    base_por_id: dict[str, dict[str, Any]] = {_normalizar_id(e["id"]): e for e in linea_base}
    metricas_arbol: dict[str, dict[str, int]] = {
        _normalizar_id(e["id"]): e for e in descubrir_tests(raiz)
    }
    nodos = {_normalizar_id(k): v for k, v in _nodos_test(raiz).items()}

    resultados: list[ResultadoDiferencial] = []

    # 1. Defs del árbol actual.
    for tid in sorted(nodos.keys()):
        if tid in base_por_id:
            base = base_por_id[tid]
            actual = metricas_arbol[tid]
            motivos: list[str] = []
            for m in METRICAS:
                if int(base[m]) > int(actual[m]):
                    motivos.append(f"{m} bajó de {base[m]} a {actual[m]}")
            if _hay_asercion_trivial_en(nodos[tid]):
                motivos.append("gana una aserción trivial")
            # Suelo universal (I-2, §6/§13 K11): n_comprobaciones >= 1 también para
            # una def REGISTRADA, no solo para una nueva. Limitarlo a "nuevo" era
            # el bug de v3 que la spec dice corregir: dejaba fuera el único test
            # que se sostiene solo por un raise/manual. Una def registrada con 0
            # comprobaciones en árbol está debilitada aunque la base también diga 0
            # (la base puede arrastrar el mismo defecto: la métrica no baja).
            if int(actual["n_comprobaciones"]) == 0:
                motivos.append("suelo n_comprobaciones==0 (def registrada)")
            estado = "debilitado" if motivos else "sin_cambio"
            resultados.append(ResultadoDiferencial(tid, estado, tuple(motivos)))
        elif tid in retiradas:
            resultados.append(
                ResultadoDiferencial(tid, "retirada_reintroducida", ("id retirado reintroducido",))
            )
        else:
            # Nueva def: el suelo universal se aplica igualmente.
            if int(metricas_arbol[tid]["n_comprobaciones"]) == 0:
                resultados.append(
                    ResultadoDiferencial(tid, "debilitado", ("suelo n_comprobaciones==0",))
                )
            else:
                resultados.append(ResultadoDiferencial(tid, "nuevo"))

    # 2. Entradas de la línea base sin def de TEST en el árbol.
    #    Se excluyen las identidades que pertenecen a los otros universos
    #    (helpers/fixtures/hooks): ésas las gobierna :func:`evaluar_miembros` con
    #    I-7a/I-7b. Si no se excluyeran, una fixture en la base (no un test)
    #    aparecería como ``ausente`` en ambas guardas y duplicaría el diagnóstico.
    ids_miembros_no_test = _ids_miembros_no_test(raiz)
    for bid in sorted(set(base_por_id) - set(nodos)):
        if bid in retiradas:
            continue  # retirada referenciada: legal.
        if bid in ids_miembros_no_test:
            continue  # lo cubre evaluar_miembros (I-7a/I-7b).
        resultados.append(
            ResultadoDiferencial(bid, "ausente", ("def no existe y no está retirada",))
        )

    return resultados


def estados_rojos(resultados: list[ResultadoDiferencial]) -> list[ResultadoDiferencial]:
    """Filtro de resultados en estado rojo."""
    return [r for r in resultados if r.estado in ROJO]


def verificar_contrato(raiz: Path) -> None:
    """Evalúa el diferencial y lanza :class:`ContratoRoto` si hay estados rojos.

    Es la entrada que usa el gate no-pytest (``scripts/check_linea_base.py``).
    """
    fallos: list[str] = []
    for r in evaluar_diferencial(raiz):
        if r.estado in ROJO:
            detalle = " ".join(r.motivos)
            fallos.append(f"[{r.estado}] {r.id}{' — ' + detalle if detalle else ''}")
    if fallos:
        raise ContratoRoto(fallos)


def _ids_miembros_no_test(raiz: Path) -> set[str]:
    """Identidades de helpers/fixtures/hooks que NO son tests.

    Se usa para que :func:`evaluar_diferencial` (universo de tests) no reclame
    entradas de la base que pertenecen a los otros universos y que gobierna
    :func:`evaluar_miembros`. Un id que es a la vez test y miembro (no deber\xeda
    darse: la identidad canónica es única) se trata como test y no se excluye.
    """
    tests = {e["id"] for e in descubrir_tests(raiz)}
    miembros = {
        e["id"]
        for e in [
            *descubrir_helpers(raiz),
            *descubrir_fixtures(raiz),
            *descubrir_hooks(raiz),
        ]
    }
    return miembros - tests


def _entradas_miembros(
    raiz: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, ast.AST], set[tuple[Path, str]]]:
    """Mapea id → métricas e id → nodo AST para los cuatro universos del §5.

    Los nodos se toman de todos los defs de ``tests/**`` (tests, helpers,
    fixtures y hooks por igual): la identidad canónica es única entre universos
    porque el qualname incluye la ruta relativa al módulo. Devuelve además el
    conjunto de claves de helpers para que las métricas cuenten las llamadas a
    helper del mismo modo en el árbol y en la línea base.
    """
    raiz_tests = raiz / "tests"
    nodos: dict[str, ast.AST] = {}
    helper_keys: set[tuple[Path, str]] = set()
    if raiz_tests.exists():
        funcs = descubrimiento.iterar_funcs(raiz_tests)
        helper_keys = descubrimiento.calcular_helpers(funcs)
        for ruta_rel, qn, node in funcs:
            nodos[f"{ruta_rel}::{qn}"] = node

    entradas = list(descubrir_tests(raiz))
    entradas += list(descubrir_helpers(raiz))
    entradas += list(descubrir_fixtures(raiz))
    entradas += list(descubrir_hooks(raiz))
    metricas = {e["id"]: e for e in entradas}
    return metricas, nodos, helper_keys


def evaluar_miembros(raiz: Path) -> list[ResultadoDiferencial]:
    """I-7a/I-7b sobre los universos derivados (tests, helpers, fixtures, hooks).

    Qué protege:
    - I-7a: un miembro registrado que desaparece sin retirada referenciada ⇒
      ``ausente`` (rojo). Aplica a tests, helpers, fixtures y hooks por igual.
    - I-7b: un miembro con comprobaciones en la línea base cuya métrica baje o
      gane una aserción trivial ⇒ ``debilitado`` (rojo); el inventario de
      miembros con ``n_comprobaciones > 0`` no pierde miembros.

    Qué NO protege: que las métricas sean semánticamente correctas (eso es I-2)
    ni los estados propios del universo de tests (nuevo/retirada_reintroducida,
    cubiertos por :func:`evaluar_diferencial`). Un miembro **nuevo** de cualquier
    universo es verde: crecer el árbol es libre (errata R0-04-E1).

    Detalle clave: la métrica actual se calcula sobre el **nodo AST** del árbol,
    no sobre la entrada del descubrimiento. Un helper vaciado deja de tener
    comprobaciones y sale del universo derivado, pero su def sigue existiendo:
    compararlo contra ``None`` lo dejaría escapar en verde (el hueco que R0-03
    documentó). La línea base es la fuente de verdad de qué miembros existen.
    """
    retiradas = _cargar_retiradas(raiz)
    linea_base = _cargar_linea_base(raiz)
    base_por_id: dict[str, dict[str, Any]] = {_normalizar_id(e["id"]): e for e in linea_base}
    _, nodos_crudos, helper_keys = _entradas_miembros(raiz)
    nodos = {_normalizar_id(k): v for k, v in nodos_crudos.items()}

    resultados: list[ResultadoDiferencial] = []

    # Miembros registrados que siguen en el árbol (def presente): no-degradación.
    for mid in sorted(set(base_por_id) & set(nodos)):
        base = base_por_id[mid]
        ruta_rel = Path(mid.split("::")[0])
        actual = descubrimiento.contar_metricas(nodos[mid], helper_keys, ruta_rel)
        motivos: list[str] = []
        for m in METRICAS:
            if int(base[m]) > int(actual[m]):
                motivos.append(f"{m} bajó de {base[m]} a {actual[m]}")
        if _hay_asercion_trivial_en(nodos[mid]):
            motivos.append("gana una aserción trivial")
        # Suelo universal para un miembro registrado con comprobaciones en la base
        # (I-7b): si la base decía >=1 y el árbol ahora tiene 0, el miembro vació
        # su contenido. Se protege solo si la base tenia comprobaciones (una
        # fixture sin aserciones legitima no se marca: I-7b habla de miembros CON
        # comprobaciones).
        if int(base["n_comprobaciones"]) > 0 and int(actual["n_comprobaciones"]) == 0:
            motivos.append("suelo n_comprobaciones==0 (miembro registrado)")
        estado = "debilitado" if motivos else "sin_cambio"
        resultados.append(ResultadoDiferencial(mid, estado, tuple(motivos)))

    # Miembros registrados que ya no están en el árbol (o salieron del universo).
    for bid in sorted(set(base_por_id) - set(nodos)):
        if bid in retiradas:
            continue  # retirada referenciada: legal.
        resultados.append(
            ResultadoDiferencial(bid, "ausente", ("miembro no existe y no está retirado",))
        )

    return resultados


def verificar_miembros(raiz: Path) -> None:
    """Evalúa I-7a/I-7b y lanza :class:`ContratoRoto` si hay estados rojos."""
    fallos = [
        f"[{r.estado}] {r.id}{' — ' + ' '.join(r.motivos) if r.motivos else ''}"
        for r in evaluar_miembros(raiz)
        if r.estado in ROJO
    ]
    if fallos:
        raise ContratoRoto(fallos)


def universo_helpers(raiz: Path) -> list[dict[str, Any]]:
    """Helpers del árbol (para I-7a/b; fuera de alcance de esta etapa)."""
    return descubrir_helpers(raiz)
