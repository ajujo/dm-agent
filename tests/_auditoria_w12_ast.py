"""Helpers AST compartidos por los guards estructurales de W12 (R1-05).

No es un framework: resuelve import-alias triviales (incluidos ``from pkg import sub`` y
los relativos ``from . import sub`` / ``from ..estado import sub``), reconoce sumideros
físicos de escritura y hace el ``dataflow`` mínimo (``Name -> None``) que exigen los
cierres F-01/F-02/F-03 de la revisión de cierre de W12.

Autoridad: kernel ``NK4.7-quater`` (writer directo oculto no permitido), ``NK4.8``
(el borde cablea el conmutador; los módulos de ``nucleo/`` que construyen
adaptadores lo pasan), ``NK11.8`` (seam INTERNAL del coordinador); PLAN §W12.

Alcance declarado: resuelve aliases de import **triviales** y **fail-closed** ante un
símbolo relevante que no pueda clasificar; no es un analizador de flujo completo. No
ejecuta código de producto para clasificar sinks; sólo inspecciona el AST. El universo
de constructores que exigen conmutador se **deriva por firma** del árbol real con
``inspect`` (no hay lista manual de nombres paralela al producto).
"""

from __future__ import annotations

import ast
import functools
import importlib
import inspect
import pkgutil
from dataclasses import dataclass
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
NUCLEO = SRC / "nucleo"

#: Módulos/atributos de ``os`` que representan una mutación del filesystem.
_OS_MUTADORES = {"replace", "rename", "unlink", "remove", "rmdir"}
#: Flags de ``os.open`` que implican escritura/creación/truncado/append.
_FLAGS_ESCRITURA = {"O_WRONLY", "O_RDWR", "O_TRUNC", "O_APPEND", "O_CREAT"}
#: Caracteres de modo que abren un fichero para escritura.
_MODOS_ESCRITURA = frozenset("wax+")


# --------------------------------------------------------------------------- #
# Resolución de llamadas y aliases de import
# --------------------------------------------------------------------------- #


def nombre_llamada(func: ast.expr) -> str:
    """Nombre simple de la función/atributo de una llamada (o ``""``)."""
    if isinstance(func, ast.Attribute):
        return func.attr
    return getattr(func, "id", "")


def _aplanar(node: ast.expr) -> list[str] | None:
    """``a.b.c`` -> ``["a", "b", "c"]``; ``None`` si la cadena no es pura Name/Attribute."""
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, ast.Attribute):
        base = _aplanar(node.value)
        if base is None:
            return None
        return base + [node.attr]
    return None


def _modulo_absoluto(module: str | None, level: int, paquete: str) -> str:
    """Módulo punteado de un ``import``, normalizando los relativos (F-03).

    ``level == 0`` es absoluto. ``level >= 1`` cuelga del paquete de la unidad
    analizada: ``from . import x`` -> ``paquete.x``; ``from ..estado import x`` ->
    ``padre.estado``; ``from .mutaciones import X`` -> ``paquete.mutaciones``. No es un
    import system completo: sólo la semántica trivial que necesitan los guards W12.
    """
    if not level:
        return module or ""
    partes = paquete.split(".") if paquete else []
    base = partes[: len(partes) - (level - 1)] if level > 1 else partes
    sufijo = module.split(".") if module else []
    return ".".join([*base, *sufijo])


class Aliases:
    """Mapa normalizado de aliases triviales de import de un módulo."""

    #: Paquete de las unidades que auditan los guards W12 (``nucleo/``).
    PAQUETE_DEFAULT = "dm_agent.nucleo"

    def __init__(self, arbol: ast.Module, paquete: str | None = None) -> None:
        self.paquete = paquete or self.PAQUETE_DEFAULT
        #: local -> módulo punteado (``import a.b.c as x`` / ``import os``).
        self.modulos: dict[str, str] = {}
        #: local -> (módulo, nombre) (``from M import N [as K]``); resuelve relativos.
        self.simbolos: dict[str, tuple[str, str]] = {}
        self._construir(arbol)

    def _construir(self, arbol: ast.Module) -> None:
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                for alias in nodo.names:
                    if alias.asname:
                        self.modulos[alias.asname] = alias.name
                    else:
                        raiz = alias.name.split(".")[0]
                        self.modulos[raiz] = raiz
            elif isinstance(nodo, ast.ImportFrom):
                base = _modulo_absoluto(nodo.module, nodo.level, self.paquete)
                for alias in nodo.names:
                    if alias.name == "*":
                        continue
                    self.simbolos[alias.asname or alias.name] = (base, alias.name)

    def resolver(self, func: ast.expr) -> tuple[str | None, str]:
        """Devuelve ``(módulo, nombre)`` canónico de una llamada; módulo ``None`` si es local.

        Expande el primer componente de una cadena ``a.b.f`` si ``a`` es un alias de
        módulo (``import a.b.c as a``, ``from pkg import sub``): ``sub.Symbol`` ->
        ``pkg.sub.Symbol``. Sin dependencia de texto (todo es AST).
        """
        if isinstance(func, ast.Name):
            if func.id in self.simbolos:
                return self.simbolos[func.id]
            if func.id in self.modulos:
                return self.modulos[func.id], func.id
            return None, func.id
        aplanado = _aplanar(func)
        if aplanado is None:
            # p. ej. ``Path(...).open``: no hay cadena de nombres resoluble.
            return None, nombre_llamada(func)
        if aplanado[0] in self.modulos:
            aplanado = [self.modulos[aplanado[0]], *aplanado[1:]]
        elif aplanado[0] in self.simbolos:
            modulo, nombre_simbolo = self.simbolos[aplanado[0]]
            aplanado = [f"{modulo}.{nombre_simbolo}", *aplanado[1:]]
        if len(aplanado) >= 2:
            return ".".join(aplanado[:-1]), aplanado[-1]
        return None, aplanado[0]


# --------------------------------------------------------------------------- #
# Sumideros físicos de escritura (F-01)
# --------------------------------------------------------------------------- #


def _modo_constante(nodo: ast.Call, pos: int) -> str | None:
    for kw in nodo.keywords:
        if (
            kw.arg == "mode"
            and isinstance(kw.value, ast.Constant)
            and isinstance(kw.value.value, str)
        ):
            return kw.value.value
    if len(nodo.args) > pos:
        arg = nodo.args[pos]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
    return None


def _modo_es_escritura(modo: str | None) -> bool:
    # Sin modo explícito, ``open``/``Path.open`` usan "r" (lectura).
    if modo is None:
        return False
    return any(c in _MODOS_ESCRITURA for c in modo)


def _osopen_es_escritura(nodo: ast.Call) -> bool:
    flags: ast.expr | None = None
    for kw in nodo.keywords:
        if kw.arg == "flags":
            flags = kw.value
    if flags is None and len(nodo.args) > 1:
        flags = nodo.args[1]
    if flags is None:
        return False
    nombres = {n.attr for n in ast.walk(flags) if isinstance(n, ast.Attribute)}
    nombres |= {n.id for n in ast.walk(flags) if isinstance(n, ast.Name)}
    return bool(nombres & _FLAGS_ESCRITURA)


def _es_open_builtin(func: ast.expr, aliases: Aliases) -> bool:
    if isinstance(func, ast.Name):
        if func.id == "open":
            return True
        return aliases.simbolos.get(func.id) == ("builtins", "open")
    return False


def es_sink_raw(nodo: ast.Call, aliases: Aliases) -> str | None:
    """Etiqueta del sumidero físico de escritura, o ``None`` si es lectura/puro."""
    func = nodo.func
    if isinstance(func, ast.Attribute):
        modulo, nombre = aliases.resolver(func)
        if modulo == "os":
            if nombre in _OS_MUTADORES:
                return f"os.{nombre}"
            if nombre == "open":
                return "os.open(write)" if _osopen_es_escritura(nodo) else None
        if modulo == "json" and nombre == "dump":
            return "json.dump"
        if modulo == "shutil" and nombre in {"copy", "copy2", "copyfile", "move", "rmtree"}:
            return f"shutil.{nombre}"
    if _es_open_builtin(func, aliases):
        return "open(write)" if _modo_es_escritura(_modo_constante(nodo, pos=1)) else None
    if isinstance(func, ast.Attribute) and func.attr == "open":
        # ``Path(...).open("w")`` / ``io.open`` con modo de escritura.
        return "*.open(write)" if _modo_es_escritura(_modo_constante(nodo, pos=0)) else None
    if isinstance(func, ast.Attribute) and func.attr in {"write_text", "write_bytes"}:
        return func.attr
    return None


# --------------------------------------------------------------------------- #
# Dataflow mínimo: Name -> None (F-02)
# --------------------------------------------------------------------------- #


def _es_none(expr: ast.expr | None) -> bool:
    return isinstance(expr, ast.Constant) and expr.value is None


def _walk_propio(node: ast.AST):
    """Recorre descendientes sin entrar en funciones/lambdas anidadas."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        yield child
        yield from _walk_propio(child)


def nombres_none(func: ast.FunctionDef) -> set[str]:
    """Nombres locales cuyo **único** valor asignado en el cuerpo es ``None``."""
    solo_none: set[str] = set()
    otros: set[str] = set()
    for nodo in _walk_propio(func):
        objetivo: ast.expr | None = None
        valor: ast.expr | None = None
        if isinstance(nodo, ast.Assign):
            for target in nodo.targets:
                if isinstance(target, ast.Name):
                    if _es_none(nodo.value):
                        solo_none.add(target.id)
                    else:
                        otros.add(target.id)
        elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            objetivo, valor = nodo.target, nodo.value
            if valor is not None:
                if _es_none(valor):
                    solo_none.add(objetivo.id)
                else:
                    otros.add(objetivo.id)
    return solo_none - otros


def valor_es_none(expr: ast.expr, none_names: set[str]) -> bool:
    if _es_none(expr):
        return True
    return isinstance(expr, ast.Name) and expr.id in none_names


# --------------------------------------------------------------------------- #
# Universo de constructores que exigen conmutador (derivado por firma)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class EspecConmutador:
    nombre: str
    modulo: str
    indice: int | None  # None si es keyword-only
    tiene_default: bool


def _iter_funciones(arbol: ast.Module):
    return (n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef))


@functools.lru_cache(maxsize=1)
def universo_conmutador() -> dict[tuple[str, str], EspecConmutador]:
    """Deriva por firma los callables que reciben ``transiciones``.

    Escanea ``dm_agent.nucleo`` y ``dm_agent.herramientas``; una clase/factory nueva
    que acepte ``transiciones`` entra sola, sin lista manual paralela al producto.
    """
    from dm_agent import herramientas, nucleo

    universo: dict[tuple[str, str], EspecConmutador] = {}
    for paquete in (nucleo, herramientas):
        for info in pkgutil.iter_modules(paquete.__path__):
            modulo = importlib.import_module(f"{paquete.__name__}.{info.name}")
            for nombre, obj in inspect.getmembers(modulo):
                if getattr(obj, "__module__", None) != modulo.__name__:
                    continue
                if not (inspect.isclass(obj) or inspect.isfunction(obj)):
                    continue
                try:
                    firma = inspect.signature(obj)
                except (TypeError, ValueError):
                    continue
                if "transiciones" not in firma.parameters:
                    continue
                parametro = firma.parameters["transiciones"]
                indice = None
                if parametro.kind in (
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                ):
                    indice = list(firma.parameters).index("transiciones")
                universo[(modulo.__name__, nombre)] = EspecConmutador(
                    nombre=nombre,
                    modulo=modulo.__name__,
                    indice=indice,
                    tiene_default=parametro.default is not inspect.Parameter.empty,
                )
    return universo


def _espec_desde_args(
    nombre: str, modulo: str | None, args: ast.arguments
) -> EspecConmutador | None:
    """Espec de un ``def``/``__init__`` cuyo último parámetro relevante es ``transiciones``."""
    posicionales = [a.arg for a in (*args.posonlyargs, *args.args)]
    if posicionales and posicionales[0] == "self":
        posicionales = posicionales[1:]
    if "transiciones" in posicionales:
        return EspecConmutador(
            nombre=nombre,
            modulo=modulo or "",
            indice=posicionales.index("transiciones"),
            tiene_default=True,
        )
    if any(a.arg == "transiciones" for a in args.kwonlyargs):
        return EspecConmutador(nombre=nombre, modulo=modulo or "", indice=None, tiene_default=True)
    return None


def universo_local(arbol: ast.Module, universo) -> dict[str, EspecConmutador]:
    """Constructores con ``transiciones`` **definidos en esta unidad de traducción**.

    Cierra §17 (fail-closed): un adaptador/factory nuevo declarado en el módulo
    escaneado no puede quedar invisible por no estar en el universo instalado. Las
    clases que heredan de un constructor del universo sin redefinir ``__init__``
    heredan su espec.
    """
    aliases = Aliases(arbol)
    local: dict[str, EspecConmutador] = {}
    for nodo in ast.iter_child_nodes(arbol):
        if isinstance(nodo, ast.FunctionDef):
            espec = _espec_desde_args(nodo.name, None, nodo.args)
            if espec is not None:
                local[nodo.name] = espec
        elif isinstance(nodo, ast.ClassDef):
            init = next(
                (n for n in nodo.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"),
                None,
            )
            if init is not None:
                espec = _espec_desde_args(nodo.name, None, init.args)
                if espec is not None:
                    local[nodo.name] = espec
                continue
            for base in nodo.bases:
                modulo, nombre = aliases.resolver(base)
                heredado = universo.get((modulo, nombre)) if modulo else None
                if heredado is None:
                    candidatos = [e for (m, n), e in universo.items() if n == nombre]
                    if len(candidatos) == 1:
                        heredado = candidatos[0]
                if heredado is not None:
                    local[nodo.name] = EspecConmutador(
                        nombre=nodo.name,
                        modulo=heredado.modulo,
                        indice=heredado.indice,
                        tiene_default=heredado.tiene_default,
                    )
                    break
    return local


def _espec_de(
    func: ast.expr, aliases: Aliases, universo, local: dict[str, EspecConmutador]
) -> EspecConmutador | None:
    modulo, nombre = aliases.resolver(func)
    if modulo is None and nombre in local:
        return local[nombre]
    if modulo is not None and (modulo, nombre) in universo:
        return universo[(modulo, nombre)]
    # Nombre importado resuelto por nombre simple.
    candidatos = [
        e for (m, n), e in universo.items() if n == nombre and (modulo is None or m == modulo)
    ]
    if len(candidatos) == 1:
        return candidatos[0]
    return None


def nombres_universo(universo) -> frozenset[str]:
    """Nombres simples de los constructores que exigen conmutador (por firma)."""
    return frozenset(e.nombre for e in universo.values())


def _prefijo_resoluble(func: ast.expr, aliases: Aliases) -> bool:
    """True si el prefijo de ``a.b.f`` es un módulo/alias conocido (F-03).

    Un prefijo no resoluble (``misterio.Symbol``) no puede clasificarse: los guards
    deciden fail-closed sólo si además el nombre final es relevante.
    """
    if not isinstance(func, ast.Attribute):
        return True
    aplanado = _aplanar(func)
    if aplanado is None:
        # ``Path(...).open``: no hay prefijo de módulo que clasificar.
        return True
    return aplanado[0] in aliases.modulos or aplanado[0] in aliases.simbolos


def _motivo_no_resoluble(nodo: ast.Call, aliases: Aliases, nombres: frozenset[str]) -> str | None:
    """Fail-closed: símbolo con forma de constructor del universo que no se resuelve.

    No marca cualquier call desconocido: sólo aquél cuyo **nombre** pertenece al
    universo derivado por firma (R9) y cuyo prefijo de módulo no puede resolverse.
    """
    nombre = nombre_llamada(nodo.func)
    if nombre not in nombres:
        return None
    if isinstance(nodo.func, ast.Attribute) and not _prefijo_resoluble(nodo.func, aliases):
        return f"R9 linea {nodo.lineno}: {nombre} no resoluble/clasificado (NK4.8 fail-closed)"
    return None


def _motivo_conmutador(nodo: ast.Call, espec: EspecConmutador, none_names: set[str]) -> str | None:
    kwargs = {kw.arg: kw.value for kw in nodo.keywords if kw.arg}
    if "transiciones" in kwargs:
        if valor_es_none(kwargs["transiciones"], none_names):
            return f"R9 linea {nodo.lineno}: {espec.nombre} con transiciones=None (NK4.8)"
        return None
    if any(kw.arg is None for kw in nodo.keywords):
        return f"R9 linea {nodo.lineno}: {espec.nombre} con **kwargs no verificable (NK4.8)"
    if espec.indice is None:
        return f"R9 linea {nodo.lineno}: {espec.nombre} sin transiciones= (NK4.8)"
    if len(nodo.args) > espec.indice:
        if valor_es_none(nodo.args[espec.indice], none_names):
            return (
                f"R9 linea {nodo.lineno}: {espec.nombre} con transiciones posicional = None (NK4.8)"
            )
        return None
    if any(isinstance(arg, ast.Starred) for arg in nodo.args):
        return f"R9 linea {nodo.lineno}: {espec.nombre} con *args no verificable (NK4.8)"
    return f"R9 linea {nodo.lineno}: {espec.nombre} sin transiciones= (NK4.8)"


def violaciones_conmutador(arbol: ast.Module, universo) -> list[str]:
    """Llamadas del árbol a un constructor que exige conmutador sin uno no-``None``.

    Cubre el cuerpo de cada función y las llamadas a nivel de módulo. El universo
    combina los constructores instalados (derivados por firma) con los definidos en
    la propia unidad de traducción (fail-closed).
    """
    aliases = Aliases(arbol)
    local = universo_local(arbol, universo)
    nombres = nombres_universo(universo)
    violaciones: list[str] = []

    def _revisar(nodo: ast.AST, etiqueta: str, none_names: set[str]) -> None:
        if isinstance(nodo, ast.Call):
            espec = _espec_de(nodo.func, aliases, universo, local)
            if espec is not None:
                motivo = _motivo_conmutador(nodo, espec, none_names)
                if motivo:
                    violaciones.append(f"{etiqueta}: {motivo}")
            else:
                fallo = _motivo_no_resoluble(nodo, aliases, nombres)
                if fallo:
                    violaciones.append(f"{etiqueta}: {fallo}")

    for fn in _iter_funciones(arbol):
        none_names = nombres_none(fn)
        for nodo in _walk_propio(fn):
            _revisar(nodo, fn.name, none_names)
    for nodo in _walk_propio(arbol):
        _revisar(nodo, "<modulo>", set())
    return violaciones


# --------------------------------------------------------------------------- #
# Construcciones de CoordinadorUnidad (F-02)
# --------------------------------------------------------------------------- #

#: Identidad canónica del coordinador (NK11.8). El scan es por símbolo, no por texto.
COORDINADOR = ("dm_agent.estado.coordinador", "CoordinadorUnidad")


def construcciones_coordinador(arbol: ast.Module) -> list[tuple[str, int, ast.Call]]:
    """``(función, línea, Call)`` de cada construcción de ``CoordinadorUnidad``.

    Cubre el cuerpo de cada función y las llamadas a nivel de módulo (etiqueta
    ``<modulo>``), y resuelve aliases triviales de import.
    """
    aliases = Aliases(arbol)
    encontradas: list[tuple[str, int, ast.Call]] = []

    def _revisar(nodo: ast.AST, etiqueta: str) -> None:
        if not isinstance(nodo, ast.Call):
            return
        modulo, nombre = aliases.resolver(nodo.func)
        if nombre != COORDINADOR[1]:
            return
        if modulo is not None and modulo != COORDINADOR[0]:
            return
        encontradas.append((etiqueta, nodo.lineno, nodo))

    for fn in _iter_funciones(arbol):
        for nodo in _walk_propio(fn):
            _revisar(nodo, fn.name)
    for nodo in _walk_propio(arbol):
        _revisar(nodo, "<modulo>")
    return encontradas


def fallos_coordinador_no_resuelto(arbol: ast.Module) -> list[str]:
    """Fail-closed: ``CoordinadorUnidad`` con prefijo de módulo no resoluble (F-03).

    No marca cualquier call desconocido: sólo aquél cuyo nombre final es el símbolo
    que NK11.8/I-W8 protegen y cuyo prefijo no puede clasificarse. Un call irrelevante
    desconocido sigue siendo invisible.
    """
    aliases = Aliases(arbol)
    fallos: list[str] = []

    def _revisar(nodo: ast.AST, etiqueta: str) -> None:
        if not isinstance(nodo, ast.Call):
            return
        if nombre_llamada(nodo.func) != COORDINADOR[1]:
            return
        modulo, _ = aliases.resolver(nodo.func)
        if modulo is None or modulo == COORDINADOR[0]:
            return
        if isinstance(nodo.func, ast.Attribute) and not _prefijo_resoluble(nodo.func, aliases):
            fallos.append(
                f"{etiqueta}:{nodo.lineno} CoordinadorUnidad no resoluble/clasificado "
                "(NK11.8 fail-closed)"
            )

    for fn in _iter_funciones(arbol):
        for nodo in _walk_propio(fn):
            _revisar(nodo, fn.name)
    for nodo in _walk_propio(arbol):
        _revisar(nodo, "<modulo>")
    return fallos
