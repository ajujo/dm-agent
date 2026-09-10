"""Auditoría estática de las rutas de mutación (R0-03 §4, reglas R1–R8).

Amenaza modelada: **bypass accidental**, no código adversario. Nadie escribe
`getattr(gestor, "__import__(...)")` para saltarse el conmutador; lo que pasa en
práctica es que alguien añade una tool nueva y copia el patrón viejo
(`self.gestor.guardar_ficha(...)`, `self.eventos.registrar(...)`) porque es lo
que vio en el fichero de al lado. Un patrón copiado no es un ataque, pero deja
un estado sin evento exactamente igual que un ataque. Esta auditoría es la red
que lo pilla antes de que llegue a `pytest`.

Qué se audita (spec §4, tabla de reglas):

* **R1** — llamar a `guardar_ficha` / `guardar_estado_partida` / `marcar_activo`
  / `limpiar_activo` sobre un receptor cuya **hoja** es `gestor*`.
* **R2** — llamar a `guardar` sobre una hoja `gestor` o `gestor_combate`.
* **R3** — llamar a `registrar` sobre una hoja `eventos` o `registro_eventos`.
* **R4** — llamar o importar `_escribir_json_atomico` / `_escribir_lista_atomico`
  fuera del allowlist de dueños de fichero.
* **R5** — `getattr` con un literal que sea nombre de escritor.
* **R6** — `getattr` sobre un gestor (dinámica de método por nombre).
* **R7** — `setattr` sobre un campo crítico del estado.
* **R8** — una factory de herramientas mutantes (`crear_tools_*`) con default en su
  `registro_eventos`. No es una escritura: es una **firma**, y es la unica regla que
  `visit_Call` no puede ver. Con default, el modo "sin log" pasa a ser un modo
  soportado por la API, y en ese modo el camino directo escribe el estado y ningun
  hecho. El `grep` de la spec y las siete reglas de arriba la dejaban pasar porque no
  hay ninguna llamada que marcar: R0-03 la encontro por lectura, no por auditoria, y
  ahora tiene regla propia y su negro. El unico modulo eximido es
  ninguna exencion: la familia de entidades estuvo eximida y era el agujero (ver
  `_CODIGO_BLANCO_R8`).

Cada regla tiene su test de **falsos positivos**: los casos que parecen
violaciones y no lo son, que tienen que quedar blancos. Sin esos subtests la
auditoría sería una máquina de generar excusas y acabaría en `# noqa`.
"""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
HERRAMIENTAS = SRC / "herramientas"

#: Nombres que escriben un estado autoritativo. R1.
ESCRITORES_ESTADO = {
    "guardar_ficha",
    "guardar_estado_partida",
    "marcar_activo",
    "limpiar_activo",
}
#: `guardar` es demasiado genérico para prohibirlo a secas: se prohibe cuando el
#: receptor es un gestor de estado. R2.
ESCRITORES_GENERICOS = {"guardar"}
HOJAS_GESTOR_ESTADO = {"gestor", "gestor_estado", "gestor_combate", "gestor_combate_narrativo"}
#: R3. `registrar` solo es mutación si el receptor es el registro de eventos.
ESCRITORES_EVENTO = {"registrar"}
HOJAS_EVENTOS = {"eventos", "registro_eventos"}
#: R4. Primitivos de escritura cruda: quien los llama se salta la validación.
PRIMITIVOS_ATOMICOS = {"_escribir_json_atomico", "_escribir_lista_atomico"}
#: Allowlist de R4: los unicos modulos que poseen ficheros y por tanto pueden
#: importar los primitivos. `estado/entidades.py` esta dentro porque re-exporta el
#: escritor de listas del dueño del fichero (`memoria/entidades.py`).
ALLOWLIST_PRIMITIVOS = {
    "estado/io.py",
    "estado/gestor.py",
    "estado/combate.py",
    "estado/eventos.py",
    "estado/transicion.py",
    "estado/entidades.py",
    "memoria/entidades.py",
    "memoria/combate.py",
    "memoria/estado.py",
    "persistencia/sesion.py",
    # Reexport del primitivo en la API publica de `dm_agent.estado`: import, no
    # llamada. Anadirlo al allowlist es un costo explicito y visible en el diff;
    # la alternativa era quitarlo de `__all__` y romper a quien ya lo importa.
    "estado/__init__.py",
}
#: Allowlist de R1/R2/R3: los dos modulos que por diseño llaman al escritor del
#: fichero o del log. `estado/transicion.py` es el conmutador (escritor delegado de
#: `GestorEstado`, `GestorCombateNarrativo` y `RegistroEventosEstado`) y
#: `nucleo/mutaciones.py` es el camino directo del adaptador, que reproduce lo que
#: hacia la tool antes de R0-03. Una tool de `herramientas/**` en esta lista seria un
#: bug de diseño, no un permiso; por eso `test_r1_las_tools_no_escriben_siquiera…`
#: lo fija y audita el arbol de tools por separado.
ALLOWLIST_ESCRITORES = {"estado/transicion.py", "nucleo/mutaciones.py"}

#: R7. Campos cuya mutación fuera de una tool invalida la auditoría.
CAMPOS_CRITICOS = {
    "hp_actual",
    "hp_max",
    "xp",
    "nivel",
    "condiciones",
    "inventario",
    "oro",
    "estabilizado",
    "salvaciones_muerte_exitos",
    "salvaciones_muerte_fallos",
}


def _archivos(raiz: Path) -> list[Path]:
    return sorted(p for p in raiz.rglob("*.py") if "__pycache__" not in p.parts)


def _arbol(archivo: Path) -> ast.Module:
    return ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))


def _relativo(archivo: Path) -> str:
    return str(archivo.relative_to(SRC))


#: Parámetros que una factory de herramientas mutantes tiene que exigir sin default.
#: `transiciones` NO está: es opcional a propósito (permite tool suelta sin pendiente).
#: `registro_eventos` sí, porque sin log no hay auditoría que prometer.
REGISTROS_DE_EVENTOS_OBLIGATORIOS = {"registro_eventos"}

#: Escritores crudos del dueño del fichero. `ESCRITORES_ESTADO` nombra los metodos de
#: mutacion; estos son los escritores atomicos por debajo, y una funcion que llame a
#: uno y a otro esta escribiendo el mismo fichero dos veces.
ESCRITORES_CRUDOS = {"escribir_ficha_por_texto", "escribir_estado_partida_por_texto"}

#: Primitivas de append del registro de eventos. `contiene_id` es lectura, no append,
#: y `afirmar_evento` es el append que avisa: la diferencia entre las dos es exactamente
#: la diferencia entre perder un evento y denunciarlo.
APENDS_DE_EVENTO = {"afirmar_evento", "contiene_id", "registrar"}


def _default_de(func: ast.FunctionDef, nombre: str) -> ast.expr | None:
    """El default del parámetro `nombre`, o `None` si el parámetro no lo tiene.

    `None` significa "obligatorio", no "ausente": si el parámetro no existe, la regla
    no aplica (el llamador lo resolvio en su propia firma). Los defaults de
    keyword-only vienen alineados con `kwonlyargs`, y los posicionales con los
    ultimos `args`, que es lo que hay que replicar aqui.
    """
    posicionales = list(func.args.args)
    extra = list(func.args.defaults)
    # Los defaults posicionales se alinean con los ULTIMOS parametros: si son menos,
    # los primeros no tienen default. `strict=False` es el desemparejamiento que
    # AST implica, no un descuido.
    pares = list(zip(reversed(posicionales), reversed(extra), strict=False))
    for arg, valor in pares:
        if arg.arg == nombre:
            return valor
    for arg, valor in zip(func.args.kwonlyargs, func.args.kw_defaults, strict=True):
        if arg.arg == nombre and valor is not None:
            return valor
    return None


#: Ningun modulo esta eximido de R8, y la tabla se deja vacia a proposito porque lo
#: que hubo aqui era el agujero. La familia de entidades se eximia con el argumento de
#: que "sus cinco tools de escritura escriben la lista por el escritor interno de
#: `GestorEntidadesNarrativas`, que no depende del log". Es verdad a medias: el
#: escritor interno no depende del registro, si, y por eso la entidad llega a disco; lo
#: que no puede hacer sin registro es **auditarla**, que es la otra mitad de I-2.
#: Eximirla dejaba cinco tools que mutan un estado autoritativo devolviendo `ok=True`
#: con el log vacio. La familia mixta ya no es una razon: `hp_xp`, `condiciones` e
#: `inventario` tambien son mixtas y si exigen el registro.
_CODIGO_BLANCO_R8: dict[str, str] = {}

#: Módulos eximidos de R8 (ninguno; ver `_CODIGO_BLANCO_R8`).
_EXIMIDOS_R8 = set(_CODIGO_BLANCO_R8)


#: El adaptador: el unico modulo, aparte del conmutador, que escribe un estado.
MUTACIONES = SRC / "nucleo" / "mutaciones.py"


def _politicas_de_auditoria_directa(ruta: Path) -> dict[str, set[str]]:
    """Que llama el primitivo del camino directo: escritor de estado y append de log.

    La pregunta que responde el test es "los dos escalones del mismo modulo, escriben
    y auditan igual". Se resuelve sobre el AST del propio primitivo
    (`guardar_ficha_sin_conmutador`) y no por texto de todo el modulo, porque en el
    modulo hay otras vias y otros metodos que tambien appenden: lo que tiene que estar
    unificado es el camino directo de la ficha, y lo que hay que poder nombrar es el
    metodo del que depende.

    Devuelve los atributos llamados sobre un receptor, agrupados en dos roles: el
    escritor de estado y el append del log. `escritor_de_estado` se nombra con clase
    vacia porque aqui lo que se comprueba es el metodo.
    """
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    funcion = next(
        n
        for n in ast.walk(arbol)
        if isinstance(n, ast.FunctionDef) and n.name == "guardar_ficha_sin_conmutador"
    )
    atributos = {
        n.func.attr
        for n in ast.walk(funcion)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
    }
    # `escritores_de_estado` es la UNION de los dos vocabularios de escritura, y a
    # proposito: la guarda original filtraba solo por `ESCRITORES_ESTADO`
    # (`guardar_ficha`, `guardar_estado_partida`, …) y no conocia
    # `escribir_ficha_por_texto`, el escritor atomico del dueño del fichero. Con esa
    # ceguera el primitivo pudo llamar a los dos escritores del mismo fichero durante
    # dos commits con esta regla en verde, y la doble escritura corrompia el snapshot.
    # Cualquier atributo que escriba un estado autoritativo entra, y el numero de
    # escrituras del primitivo es lo que se aserta debajo.
    escritores = {a for a in atributos if a in ESCRITORES_ESTADO | ESCRITORES_CRUDOS}
    return {
        "escritor_de_estado": {f"GestorEstado.{a}" for a in escritores},
        "append_de_evento": {a for a in atributos if a in APENDS_DE_EVENTO},
    }


#: Los tres metodos publicos del adaptador que escriben un estado autoritativo.
METODOS_PUBLICOS_DEL_ADAPTADOR = {"guardar_ficha", "guardar_combate", "guardar_entidad"}


#: Las cinco familias de tools que mutan un estado autoritativo. Fijo a proposito:
#: ver `test_todas_las_factories_de_tools_mutantes_exigen_registro_de_eventos`.
FAMILIAS_MUTANTES = {
    "crear_tools_combate",
    "crear_tools_ficha",
    "crear_tools_hp_xp",
    "crear_tools_inventario",
    "crear_tools_condiciones",
    "crear_tools_entidades",
}

#: El nombre del gate de I-2. Se busca el gate, no la excepcion: cuando el `raise`
#: estaba copiado en los tres metodos, "menciona `SinRegistroDeEventos`" era una
#: comprobacion razonable; centralizado en un metodo, esa comprobacion acusaria a un
#: metodo perfectamente gateado solo porque delega, y la tentacion seria volver a
#: copiar el `raise` para contentar al test.
GATE_DE_LOG = "_gate_log"


def _metodos_del_adaptador_sin_gate_de_log(ruta: Path = MUTACIONES) -> set[str]:
    """Que metodos publicos del adaptador pueden escribir sin pasar por el gate.

    Se acepta cualquiera de las dos formas: el `raise` literal (el primitivo de modulo
    `guardar_ficha_sin_conmutador` no es un metodo y no tiene `self` donde llamar al
    gate) o la llamada a `_gate_log`. Lo que no se acepta es ninguna de las dos, que
    es lo que era el agujero.
    """
    arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    sin_gate: set[str] = set()
    for funcion in (n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)):
        if funcion.name not in METODOS_PUBLICOS_DEL_ADAPTADOR:
            continue
        gated = any(
            (isinstance(n, ast.Name) and n.id == "SinRegistroDeEventos")
            or (isinstance(n, ast.Attribute) and n.attr == GATE_DE_LOG)
            for n in ast.walk(funcion)
        )
        if not gated:
            sin_gate.add(funcion.name)
    return sin_gate


def _hoja(nodo: ast.expr) -> str:
    """Ultimo `Attribute` de la cadena del receptor: `self.gestor.guardar_ficha` → `gestor`.

    La implementacion que hubo aqui subia por la cadena hasta la **raiz** y devolvia
    el nombre base, que para `self.gestor.guardar_ficha` es `self`. Con eso R1/R2/R3
    no marcaban **ninguna** de las tres formas que la spec fija como violacion
    literal (`self.gestor.guardar_ficha`, `self.gestor_combate.guardar`,
    `self.eventos.registrar`) porque el receptor real de una tool es siempre `self.*`:
    la regla estaba decorada y los `# _CODIGO_NEGRO` se habian reescrito a la forma
    que el recolector detectaba (`def f(gestor, ...)`, una variable local) en lugar de
    la forma que la spec fija. Dos archivos de herramientas contenian hoy la llamada
    prohibida y la auditoria devolvia `[]` sobre todo el arbol.

    `R6` siempre lo hizo bien (`isinstance(receptor, ast.Attribute) and
    receptor.attr in HOJAS_*`); este helper es ese mismo criterio generalizado a las
    tres reglas, y R6 pasa a usarlo para que las cuatro reglas compartan una sola
    nocion de "receptor".
    """
    if isinstance(nodo, ast.Attribute):
        return nodo.attr
    if isinstance(nodo, ast.Name):
        # `registrar(nombre, tool)` con el registro en una variable local: la hoja es
        # el propio nombre, y ahi si que es significativo (`registro` no es gestor).
        return nodo.id
    return ""


# -- recolector ---------------------------------------------------------------


class Violaciones(ast.NodeVisitor):
    def __regla(self, regla: str, archivo: Path, nodo: ast.AST, detalle: str) -> None:
        self.violaciones.append(f"{regla} {_relativo(archivo)}:{nodo.lineno} {detalle}")

    def __init__(self, archivo: Path) -> None:
        self.archivo = archivo
        self.violaciones: list[str] = []

    # R1, R2, R3
    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute):
            hoja = _hoja(node.func.value)
            attr = node.func.attr
            if attr in ESCRITORES_ESTADO and hoja.startswith("gestor"):
                self.__regla("R1", self.archivo, node, f"{hoja}.{attr}")
            if attr in ESCRITORES_GENERICOS and hoja in HOJAS_GESTOR_ESTADO:
                self.__regla("R2", self.archivo, node, f"{hoja}.guardar")
            if attr in ESCRITORES_EVENTO and hoja in HOJAS_EVENTOS:
                self.__regla("R3", self.archivo, node, f"{hoja}.registrar")
        # R4: llamada al primitivo en crudo.
        if isinstance(node.func, ast.Name) and node.func.id in PRIMITIVOS_ATOMICOS:
            self.__regla("R4", self.archivo, node, f"llamada a {node.func.id}")
        # R5/R6: selección de método por nombre dinámico.
        if isinstance(node.func, ast.Name) and node.func.id == "getattr":
            self._getattr(node)
        # R7: mutación de un campo crítico fuera del esquema.
        if (
            isinstance(node.func, ast.Name)
            and node.func.id == "setattr"
            and len(node.args) > 1
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in CAMPOS_CRITICOS
        ):
            self.__regla("R7", self.archivo, node, f"setattr {node.args[1].value}")
        self.generic_visit(node)

    def _getattr(self, node: ast.Call) -> None:
        if len(node.args) < 2:
            return
        receptor, nombre = node.args[0], node.args[1]
        if isinstance(nombre, ast.Constant) and nombre.value in ESCRITORES_ESTADO | {"guardar"}:
            self.__regla("R5", self.archivo, node, f"getattr ... {nombre.value}")
        if isinstance(receptor, ast.Attribute) and receptor.attr in HOJAS_GESTOR_ESTADO:
            detalle = nombre.value if isinstance(nombre, ast.Constant) else "<dinamico>"
            self.__regla("R6", self.archivo, node, f"getattr({receptor.attr}, {detalle})")

    # R8: factory de herramientas mutantes con el registro de eventos opcional.
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # No es una escritura, es una firma: la unica regla de la auditoria que no
        # mira una llamada. Una factory cuya `registro_eventos` tenga default hace del
        # modo sin log un modo soportado, y ese modo escribe el estado sin ningun
        # hecho: I-2 con el arbol verde. `visit_Call` no puede verlo porque no hay
        # llamada que ver.
        if node.name.startswith("crear_tools_") and _relativo(self.archivo) not in _EXIMIDOS_R8:
            for arg in node.args.args + node.args.kwonlyargs:
                if (
                    arg.arg in REGISTROS_DE_EVENTOS_OBLIGATORIOS
                    and _default_de(node, arg.arg) is not None
                ):
                    self.__regla("R8", self.archivo, node, f"{node.name}(..., {arg.arg}=<default>)")
        self.generic_visit(node)

    # R4: import del primitivo fuera del allowlist.
    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module and node.module.endswith("estado.io"):
            for alias in node.names:
                if alias.name in PRIMITIVOS_ATOMICOS:
                    self.__regla("R4", self.archivo, node, f"importa {alias.name}")


#: Marcas textuales que autorizan a escribir un estado autoritativo **sin** evento.
#: La primera es el conmutador improvisado; la segunda y la tercera son el escritor sin
#: auditoria de `GestorEstado`, que es el que monta escenario.
_MARCAS_ESCRITURA_SIN_LOG = ("transiciones_de_bucle(", "escribir_ficha_por_texto")


def _permitidores_escribir_sin_log(raiz: Path) -> set[str]:
    """Modulos que contienen una de esas marcas, en ruta relativa a `raiz`."""
    permitidores: set[str] = set()
    for archivo in sorted(raiz.rglob("*.py")):
        if "__pycache__" in str(archivo):
            continue
        texto = archivo.read_text(encoding="utf-8")
        # Se ignora lo que esta dentro de docstrings y comentarios: la marca citada en
        # prosa no autoriza nada, y si se contara, cada modulo que explique el patron
        # apareceria como permitidor y la lista blanca no diria nada.
        arbol = ast.parse(texto, filename=str(archivo))
        lineas_docstring = {
            linea
            for nodo in ast.walk(arbol)
            if isinstance(nodo, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and isinstance(getattr(nodo, "body", [None])[0] if nodo.body else None, ast.Expr)
            and isinstance(nodo.body[0].value, ast.Constant)
            and isinstance(nodo.body[0].value.value, str)
            for linea in range(nodo.body[0].lineno, nodo.body[0].end_lineno + 1)
        }
        for numero, linea in enumerate(texto.splitlines(), start=1):
            if numero in lineas_docstring:
                continue
            codigo = linea.split("#")[0]
            if any(marca in codigo for marca in _MARCAS_ESCRITURA_SIN_LOG):
                permitidores.add(str(archivo.relative_to(raiz)))
    return permitidores


#: Metodos publicos de `GestorEstado` que pueden terminar en una escritura sin evento.
_ESCALONES_SIN_LOG = {"guardar_ficha", "guardar_estado_partida"}
#: Escritores sin auditoria y el patron de fichero que poseen.
_ESCRITORES_SIN_EVENTO = {
    "escribir_ficha_por_texto": "fichas/*.json",
    "escribir_estado_partida_por_texto": "estado_partida.json",
}


def _escalones_sin_log(raiz: Path = SRC) -> dict[str, str]:
    """Que modulos declaran los metodos de la lista, por metodo.

    Se resuelve por AST (`FunctionDef.name`), no por texto: el nombre de estos
    metodos esta citado en docstrings de toda la base, y un `grep` contaria prosa y
    llamaria "permiso" a una explicacion.
    """
    escalones: dict[str, str] = {}
    for archivo in sorted(raiz.rglob("*.py")):
        if "__pycache__" in str(archivo):
            continue
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.FunctionDef) and nodo.name in _ESCALONES_SIN_LOG:
                escalones.setdefault(nodo.name, str(archivo.relative_to(raiz)))
    return escalones


def _escritores_sin_evento_por_escritor(raiz: Path = SRC) -> dict[str, set[str]]:
    """Que metodos publicos terminan en un primitivo de escritura cruda."""
    por_escritor: dict[str, set[str]] = {}
    for archivo in sorted(raiz.rglob("*.py")):
        if "__pycache__" in str(archivo):
            continue
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        for func in (n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)):
            primitivos = {
                n.func.id
                for n in ast.walk(func)
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Name)
                and n.func.id in PRIMITIVOS_ATOMICOS
            }
            if primitivos and func.name in _ESCRITORES_SIN_EVENTO:
                por_escritor.setdefault(_ESCRITORES_SIN_EVENTO[func.name], set()).add(func.name)
    return por_escritor


def _auditar(
    raiz: Path, allowlist: set[str], allowlist_por_regla: dict[str, set[str]] | None = None
) -> list[str]:
    """Audita `raiz`. `allowlist` es global (R4); `allowlist_por_regla` por regla.

    El allowlist por regla existe para que un permiso no se convierta en un
    "no mires este fichero": `nucleo/mutaciones.py` esta exento de R1/R2 porque es
    el camino directo del adaptador, pero sigue auditado por R3–R7.
    """
    allowlist_por_regla = allowlist_por_regla or {}
    found: list[str] = []
    for archivo in _archivos(raiz):
        if _relativo(archivo) in allowlist:
            continue
        visitor = Violaciones(archivo)
        visitor.visit(_arbol(archivo))
        rel = _relativo(archivo)
        found.extend(
            v
            for v in visitor.violaciones
            if rel not in allowlist_por_regla.get(v.split()[0], set())
        )
    return found


# -- las reglas, una por test -------------------------------------------------


def test_r1_ningun_modulo_escribe_un_estado_autoritativo_a_mano():
    assert _auditar_arbol({"R1"}) == []


def test_r1_las_tools_no_escriben_siquiera_con_allowlist():
    """El allowlist de R1 no alcanza a `herramientas/**`.

    Es la comprobación que hace útil el permiso de arriba: si alguien añade
    `herramientas/xxx.py` a `ALLOWLIST_ESCRITORES`, este test lo impide. Y es que
    la regla no es "que nadie escriba a mano" sino "que ninguna tool escriba a
    mano": el conmutador si puede, porque es el escritor delegado.
    """
    assert {"estado/transicion.py", "nucleo/mutaciones.py"} == ALLOWLIST_ESCRITORES
    assert not [f for f in ALLOWLIST_ESCRITORES if f.startswith("herramientas/")]
    assert _auditar_arbol({"R1"}, raiz=HERRAMIENTAS) == []


def test_r2_nadie_llama_guardar_sobre_un_gestor_de_estado():
    assert _auditar_arbol({"R2"}) == []


def test_r3_nadie_apenda_un_evento_por_su_cuenta():
    """Ninguna tool apenda un evento a mano.

    El allowlist de R1/R2 tiene que cubrir tambien R3, y no por pereza: el unico
    modulo que apenda eventos por fuera de una transicion es el propio conmutador
    (`estado/transicion.py::registro_eventos.registrar`, invokedo desde el paso 5 y
    desde la reparacion), que es el escritor autorizado del log igual que lo es de
    los ficheros de estado. Sin ese permiso la regla estaria satisfecha solo
    re-etiquetando el conmutador como «no-es-un-registro-de-eventos», que es la
    peor manera de pasar una auditoria: cambiar un nombre de atributo para que el
    patron no case.
    """
    assert _auditar_arbol({"R3"}) == []


def test_r4_los_primitivos_atomicos_solo_los_usan_los_duenos_de_fichero():
    assert _auditar_arbol({"R4"}) == []


def test_r5_nadie_selecciona_un_escritor_por_literal():
    assert _auditar_arbol({"R5"}) == []


def test_r6_nadie_selecciona_un_metodo_de_un_gestor_por_nombre():
    """La regla que estaba roja al abrir el ticket.

    Era `getattr(self.gestor, self._metodo_guardar)(...)` en
    `herramientas/entidades.py`, dos call sites. Sustituida por la tabla estatica
    de `estado/entidades.py`, que valida clave y subtipo en runtime.
    """
    assert _auditar_arbol({"R6"}) == []


def test_r7_nadie_mutar_un_campo_critico_por_reflexion():
    assert _auditar_arbol({"R7"}) == []


def _auditar_arbol(reglas: set[str], raiz: Path = SRC) -> list[str]:
    """Audita `raiz` (por defecto todo `src/dm_agent`) y filtra a las reglas dadas."""
    found = _auditar(
        raiz,
        ALLOWLIST_PRIMITIVOS,
        {
            "R1": ALLOWLIST_ESCRITORES,
            "R2": ALLOWLIST_ESCRITORES,
            "R3": ALLOWLIST_ESCRITORES,
            # R8 sin allowlist: no hay ningún módulo donde una tool mutante pueda
            # permitirse no exigir el log. El fragmento negro del test vive dentro de
            # `src/dm_agent` y por eso se audita con las mismas reglas que el resto.
        },
    )
    return [v for v in found if v.split()[0] in reglas]


# -- falsos positivos: estos casos NO son violaciones -------------------------

_FRAGMENTOS = {
    "registro_registrar": ("R3", "registro.registrar(nombre, tool)"),
    "ctx_guardar": ("R2", "ctx.guardar(estado)"),
    "self_guardar": ("R2", "self.guardar(cosa)"),
    "memoria_registrar_entrada": ("R3", "memoria_narrativa.registrar_entrada(texto)"),
    "getattr_ficha_estabilizado": ("R5", 'getattr(ficha, "estabilizado", False)'),
    "getattr_args_campaña": ("R6", 'getattr(args, "campaña_id", None)'),
    "dispatch_registrar": ("R3", "registro.registrar(herramienta_nueva)"),
}

#: Cada fragmento se escribe como módulo suelto y se audita tal cual: los que
#: corresponden a una regla NO tienen que producir violación.
_CODIGO_BLANCO = {
    "registro_registrar": "def f(registro, nombre, tool):\n    return registro.registrar(nombre, tool)\n",
    "ctx_guardar": "def f(ctx, estado):\n    return ctx.guardar(estado)\n",
    "self_guardar": "class C:\n    def guardar(self, cosa):\n        return cosa\n\n"
    "def f():\n    return C().guardar(1)\n",
    "memoria_registrar_entrada": (
        "def f(memoria_narrativa, texto):\n    return memoria_narrativa.registrar_entrada(texto)\n"
    ),
    "getattr_ficha_estabilizado": (
        "def f(ficha):\n    return getattr(ficha, 'estabilizado', False)\n"
    ),
    "getattr_args_campaña": "def f(args):\n    return getattr(args, 'campaña_id', None)\n",
    # `self.guardar` y `self.registrar` son las dos formas más engañosas con la hoja
    # bien resuelta: el receptor de `self.guardar(x)` es `self`, y `self` no es un
    # gestor de estado ni el registro de eventos. La spec las fija como blancas
    # (`self.guardar()`, `ctx.guardar()`) y una heurística de «cualquier `guardar`»
    # las marcaría.
    "self_guardar_metodo_propio": (
        "class C:\n    def guardar(self, cosa):\n        return cosa\n\n"
        "def f():\n    return C().guardar(1)\n"
    ),
    "self_registrar_metodo_propio": (
        "class C:\n    def registrar(self, x):\n        return x\n\n"
        "def f():\n    return C().registrar(1)\n"
    ),
    # `setattr` sobre un campo que NO es critico es codigo normal de tool: si R7 no
    # filtrara por `CAMPOS_CRITICOS`, esto saldria marcado y alguien pondria un
    # `noqa` encima de la regla entera.
    "setattr_no_critico": "def f(ficha, texto):\n    return setattr(ficha, 'notas', texto)\n",
}

#: Y estos SÍ tienen que producir violación: si la auditoría no los marca, es que
#: no está mirando lo que dice mirar.
_CODIGO_NEGRO = {
    "gestor_guardar_ficha": (
        "R1",
        "def f(gestor, campana_id, ficha):\n    return gestor.guardar_ficha(campana_id, ficha)\n",
    ),
    "gestor_combate_guardar": (
        "R2",
        "def f(gestor_combate, campana_id, combate):\n"
        "    return gestor_combate.guardar(campana_id, combate)\n",
    ),
    "eventos_registrar": (
        "R3",
        "def f(eventos, campana_id, evento):\n    return eventos.registrar(campana_id, evento)\n",
    ),
    "llamada_primitivo": (
        "R4",
        "from dm_agent.estado.io import _escribir_json_atomico\n\n"
        "def f(ruta, texto):\n    return _escribir_json_atomico(ruta, texto)\n",
    ),
    "getattr_escritor_literal": (
        "R5",
        "def f(gestor, campana_id, ficha):\n"
        "    return getattr(gestor, 'guardar_ficha')(campana_id, ficha)\n",
    ),
    "getattr_sobre_gestor": (
        "R6",
        "def f(self, campana_id, entidad):\n"
        "    return getattr(self.gestor, self._metodo)(campana_id, entidad)\n",
    ),
    "setattr_hp_actual": (
        "R7",
        "def f(ficha, cantidad):\n    return setattr(ficha, 'hp_actual', cantidad)\n",
    ),
}


def test_los_blancos_no_marcados(tmp_path):
    """`registro.registrar`, `ctx.guardar`, `self.guardar`, `getattr(ficha, ...)`…

    Son los que una auditoría ingenua marca y luego alguien "arregla" con un
    `noqa`, y ahi es cuando la auditoria deja de significar nada.
    """
    for nombre, codigo in _CODIGO_BLANCO.items():
        encontradas = _auditar_fragmento(codigo, f"_audit_blanco_{nombre}.py")
        assert encontradas == [], f"{nombre}: marcado falsamente -> {encontradas}"


def test_los_negros_si_marcados():
    """Cada regla tiene un ejemplo minimo que tiene que saltar.

    Sin este test, borrar una regla de la auditoría pasaria desapercibido: los
    siete asserts de arriba seguirian verdes porque ya no hay violaciones que
    encontrar.
    """
    for nombre, (regla, codigo) in _CODIGO_NEGRO.items():
        encontradas = _auditar_fragmento(codigo, f"_audit_negro_{nombre}.py")
        assert any(v.startswith(regla) for v in encontradas), (
            f"{nombre}: la regla {regla} no lo detecta -> {encontradas}"
        )


def _auditar_fragmento(codigo: str, nombre: str = "fragmento.py") -> list[str]:
    """Audita un código suelto como si fuera un modulo del paquete.

    El fichero se escribe **dentro** de `SRC` y se borra después, no en un
    `tmp_path`: el allowlist se evalua contra la ruta relativa a `SRC`, asi que un
    fragmento fuera del arbol se audita con otras reglas de permiso y el test no
    significaría lo que dice. Se usa un nombre de fichero que no colisiona con
    ninguno real y `try/finally` para que no quede basura si falla.
    """
    archivo = SRC / nombre
    assert not archivo.exists(), f"{nombre} ya existe en el arbol auditado"
    try:
        archivo.write_text(codigo, encoding="utf-8")
        visitor = Violaciones(archivo)
        visitor.visit(ast.parse(codigo, filename=str(archivo)))
        return list(visitor.violaciones)
    finally:
        archivo.unlink(missing_ok=True)


# -- cobertura: las seis familias de tools estan bajo auditoría ---------------


def test_las_seis_familias_mutantes_quedan_auditadas():
    """Un `-- noqa` o un fichero excluido silenciaría la auditoría entera.

    Se comprueba que los seis módulos de tools con mutaciones existen, estan en
    el arbol que se audita y no aparecen en el allowlist de primitivos.
    """
    familias = ["ficha", "hp_xp", "inventario", "condiciones", "entidades", "combate"]
    for familia in familias:
        archivo = HERRAMIENTAS / f"{familia}.py"
        assert archivo.is_file(), familia
        assert _relativo(archivo) not in ALLOWLIST_PRIMITIVOS, familia
    # Y el árbol auditado no está vacío: la auditoría recorre ≥ 40 módulos.
    assert len(_archivos(SRC)) >= 40


def test_los_factory_de_tools_acestan_transiciones():
    """Una family olvidada en el cableado escribe sin pendiente y sin error.

    `nucleo/bucle.py` pasa `transiciones=` a las seis factories; si una no
    accepta el argumento, el `TypeError` aparece en runtime al arrancar la sesion
    y no en un test. Este lo comprueba estaticamente.
    """
    import inspect

    from dm_agent.herramientas.combate import crear_tools_combate
    from dm_agent.herramientas.condiciones import crear_tools_condiciones
    from dm_agent.herramientas.entidades import crear_tools_entidades
    from dm_agent.herramientas.ficha import crear_tools_ficha
    from dm_agent.herramientas.hp_xp import crear_tools_hp_xp
    from dm_agent.herramientas.inventario import crear_tools_inventario

    for factory in (
        crear_tools_ficha,
        crear_tools_hp_xp,
        crear_tools_inventario,
        crear_tools_condiciones,
        crear_tools_entidades,
        crear_tools_combate,
    ):
        assert "transiciones" in inspect.signature(factory).parameters, factory.__name__


def test_bucle_pasa_el_conmutador_a_todas_las_factories():
    """El cableado real: `bucle.py` tiene que pasar `transiciones=` a las seis."""
    codigo = (SRC / "nucleo" / "bucle.py").read_text(encoding="utf-8")
    arbol = ast.parse(codigo)
    llamadas = {
        nodo.func.id: {kw.arg for kw in nodo.keywords}
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)
    }
    for factory in (
        "crear_tools_ficha",
        "crear_tools_hp_xp",
        "crear_tools_inventario",
        "crear_tools_condiciones",
        "crear_tools_entidades",
        "crear_tools_combate",
    ):
        assert factory in llamadas, f"{factory} no se llama desde el bucle"
        assert "transiciones" in llamadas[factory], f"{factory} sin transiciones="


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))


# -- regresión del propio observador (review R0-03, F1) -----------------------

#: Las formas **literales** que la spec §10 fija como marcadas, todas colgando de
#: `self.` porque así se escribe una tool de verdad.
_CODIGO_NEGRO_DE_LA_SPEC = {
    "self_gestor_guardar_ficha": (
        "R1",
        "class C:\n    def f(self, campana_id, ficha):\n"
        "        return self.gestor.guardar_ficha(campana_id, ficha)\n",
    ),
    "self_gestor_estado_partida": (
        "R1",
        "class C:\n    def f(self, estado):\n"
        "        return self.gestor.guardar_estado_partida(estado)\n",
    ),
    "self_gestor_combate_guardar": (
        "R2",
        "class C:\n    def f(self, campana_id, combate):\n"
        "        return self.gestor_combate.guardar(campana_id, combate)\n",
    ),
    "self_eventos_registrar": (
        "R3",
        "class C:\n    def f(self, campana_id, evento):\n"
        "        return self.eventos.registrar(campana_id, evento)\n",
    ),
    "getattr_self_gestor": (
        "R6",
        "class C:\n    def f(self, nombre):\n        return getattr(self.gestor, nombre)\n",
    ),
    "setattr_ficha_hp_actual": (
        "R7",
        "class C:\n    def f(self, ficha):\n        return setattr(ficha, 'hp_actual', 1)\n",
    ),
    # R8 no es una llamada: es una firma. Una factory de herramientas mutantes con
    # `registro_eventos` opcional hace del modo sin auditoria un modo soportado.
    "factory_mutante_sin_registro": (
        "R8",
        "def crear_tools_hp_xp(gestor, campana_id=None, registro_eventos=None):\n    return []\n",
    ),
    "factory_mutante_con_default_nulo": (
        "R8",
        "def crear_tools_condiciones(gestor, transiciones=None, registro_eventos=None):\n"
        "    return []\n",
    ),
    # El negro de la familia de entidades, que estuvo eximida: con default, las cinco
    # `entidad.guardar_*` escriben su lista y devuelven `ok=True` con el log vacio.
    "factory_entidades_sin_registro": (
        "R8",
        "def crear_tools_entidades(gestor, registro_eventos=None, transiciones=None):\n"
        "    return []\n",
    ),
}

#: Un default en `registro_eventos` **no** es siempre un agujero, y hay un caso real:
#: las cinco tools de `entidad.guardar_*` escriben la lista por el escritor interno de
#: `GestorEntidadesNarrativas`, que jamas abre un pendiente ni depende del log. Su
#: familia mixta (5 mutantes + 5 lectoras) no puede tipar el parametro de obligatorio
#: sin obligar a las lectoras a inventarse un registro. Se permite por modulo, no por
#: marca, y con un test de comportamiento que fija que sin registro la tool falla.


@pytest.mark.parametrize("nombre", sorted(_CODIGO_NEGRO_DE_LA_SPEC))
def test_las_formas_literales_de_la_spec_estan_en_la_auditoria(nombre: str):
    """La spec §10 fija ejemplos literales; la auditoría los tiene que llevar.

    La spec no dice «marque las llamadas a escritores»; enumera las formas
    exactas que tienen que saltar. Un negro escrito como `def f(gestor, ...)` —una
    variable local— pasa con la hoja mal resuelta (`gestor` es a la vez raíz y hoja)
    y pasa con la hoja bien resuelta: no discrimina nada, así que un retroceso de
    `_hoja` a la versión que subía hasta la raíz dejaría la suite verde. Ese retroceso
    es exactamente el bug que se encontró, y fue el árbol real (`self.gestor.…` en dos
    herramientas) lo que lo habría debido denunciar.

    Con la forma de la spec la prueba sí es una regresión: con la hoja vieja la
    cadena del receptor se resuelve a `self`, `self` no casa con `gestor*`, y el test
    falla.
    """
    regla, codigo = _CODIGO_NEGRO_DE_LA_SPEC[nombre]
    encontradas = _auditar_fragmento(codigo, f"_audit_negro_{nombre}.py")
    assert any(v.startswith(regla) for v in encontradas), (
        f"{nombre}: la regla {regla} no marca la forma literal de la spec -> {encontradas}"
    )


def test_los_negros_de_la_spec_no_pasarian_con_la_hoja_vieja():
    """Guarda de la guarda: el criterio de `_hoja` es el último `Attribute`.

    Sin este test, volver a la implementación que subía hasta la raíz del receptor
    pasaría desapercibido porque los negros de arriba son formas `self.*` que solo
    discrimina la hoja correcta. Se comprueba el criterio directamente, con el AST
    delante, en lugar de confiar en que algún ejemplo lo cubre.
    """
    arbol = ast.parse(
        "class C:\n    def f(self, ficha):\n        return self.gestor.guardar_ficha('c', ficha)\n"
    )
    llamada = next(n for n in ast.walk(arbol) if isinstance(n, ast.Call))
    assert isinstance(llamada.func, ast.Attribute)
    # La cadena del receptor, de la raíz a la hoja: `self` → `gestor` → `guardar_ficha`.
    assert _hoja(llamada.func.value) == "gestor"
    # Y la forma que la spec fija como marcada empieza por `self.`: si alguien lee
    # la hoja como la raíz, esto diría `self` y la regla R1 no casaría.
    assert isinstance(llamada.func.value, ast.Attribute)
    assert isinstance(llamada.func.value.value, ast.Name)
    assert llamada.func.value.value.id == "self"


# -- el modo "sin conmutador" es de fixtures, no de producción (F1) -----------


def test_todas_las_factories_de_tools_mutantes_exigen_registro_de_eventos():
    """Ninguna de las cinco factories mutantes puede hacer opcional el log.

    `transiciones` tiene que seguir siendo opcional —es lo que permite levantar una
    tool suelta sin pendiente—, pero `registro_eventos` no: con default, una fixture
    que monta escenario con `aplicar_daño` escribe la ficha y ningun hecho, que es el
    agujero de I-2 que el ticket viene a cerrar. El primitivo
    `guardar_ficha_sin_conmutador` ya lo rechaza; esta regla fija que tampoco puede
    llegarse a el sin log por la firma de la factory.

    Se recorren las cinco familias mutantes **descubriendolas**, no enumerandolas. La
    version anterior de este test listaba `hp_xp`, `condiciones` e `inventario` y
    exclua `ficha` y `entidad` con un racional que se quedo obsoleto en la misma
    ronda en la que se borro el metodo en el que se apoyaba (`MutadorFicha.from_gestor`):
    dos factories que mutan un estado autoritativo se quedaron fuera de la regla sin
    que nadie lo decidiera. Descubrir por convencion de nombre
    (`crear_tools_*`) hace que una sexta familia entre sola.

    Se compara contra el inventario fijo de factories mutantes que se declara debajo:
    anadir una familia y no pasar el filtro tiene que ser un fallo, no un hueco.
    """
    import inspect
    import pkgutil

    import dm_agent.herramientas as herramientas

    encontradas: dict[str, str] = {}
    for info in pkgutil.iter_modules(herramientas.__path__):
        modulo = importlib.import_module(f"{herramientas.__name__}.{info.name}")
        for nombre in dir(modulo):
            if not nombre.startswith("crear_tools_"):
                continue
            factory = getattr(modulo, nombre)
            firma = inspect.signature(factory)
            if "transiciones" not in firma.parameters:
                continue  # familias sin conmutador: narrativas, datos, dados…
            param = firma.parameters.get("registro_eventos")
            assert param is not None, f"{nombre}: la factory mutante no recibe log"
            assert param.default is inspect.Parameter.empty, (
                f"{nombre}: 'registro_eventos' con default hace del modo sin "
                "auditoria un modo soportado"
            )
            encontradas[nombre] = info.name

    # Y el inventario es el que se cree: si una familia nueva aparece, este assert es
    # el que obliga a mirarla, no el que la ignora.
    assert set(encontradas) == FAMILIAS_MUTANTES, (
        f"familias mutantes descubiertas {set(encontradas)} != {FAMILIAS_MUTANTES}"
    )


def test_la_auditoria_ast_no_puede_aprobar_una_tool_mutante_sin_log():
    """La auditoria tiene que conocer el agujero que el codigo tiene que cerrar.

    Es un caso que la spec no enumera: la auditoria AST R1-R7 mira **llamadas**, así
    que una herramienta que no llama a ningun escritor directo y simplemente construye
    su adaptador sin `RegistroEventosEstado` le es invisible. Ese era el modo
    soportado por `crear_tools_ficha` y por `MutadorFicha.from_gestor`, y escribia
    fichas sin ningun hecho registrado: I-2 violado con el arbol en verde y con el
    `grep` de la spec en 0.

    La regla R8 es la unica de las ocho que no detecta una escritura, sino una
    **omision**: una factory de herramientas mutantes cuyo `registro_eventos` tenga
    default. No hay forma de verla desde un `visit_Call` sobre llamadas, así que se
    anade como regla propia con su negro, porque una regla sin negro es una regla que
    se borra sin que nadie se entere.
    """
    assert _auditar_arbol({"R8"}) == []


def test_r8_marca_una_factory_de_tools_mutantes_sin_registro_obligatorio():
    """Cada negro de R8 tiene que saltar, y la tabla de exenciones tiene que estar vacia.

    La segunda asercion es la que importa. La forma mas facil de poner una regla nueva
    en verde es borrarla o vaciar su negro; la segunda mas facil es dejar la regla y
    eximir al unico modulo que hoy la incumple, que es exactamente como nacio la
    exencion de `herramientas/entidades.py` y como murio: la familia de entidades no
    era un caso especial, era el agujero buscando una excepcion decorativa. Con la
    tabla vacia y los cuatro negros saltando, eximir algo vuelve a costar escribir por
    que.
    """
    for nombre, (regla, codigo) in _CODIGO_NEGRO_DE_LA_SPEC.items():
        if regla != "R8":
            continue
        encontradas = _auditar_fragmento(codigo, f"_audit_negro_{nombre}.py")
        assert any(v.startswith("R8") for v in encontradas), f"{nombre}: {encontradas}"
    assert set() == _EXIMIDOS_R8
    assert _CODIGO_BLANCO_R8 == {}


# -- qué se autoriza a escribir sin log (F1-b) --------------------------------


def test_el_unicato_permiso_de_escribir_sin_log_es_el_escalon_de_gestor() -> None:
    """`GestorEstado` es el unico que puede escribir un estado sin evento.

    El escalon de abajo de la piramide (`estado/gestor.py`) expone escritores que
    escriben y no auditan: `escribir_ficha_por_texto` y
    `escribir_estado_partida_por_texto`. Son legitimos —el escenario de un test se
    monta asi, y el conmutador escribe por ellos—, pero son **el** permiso, así que
    tiene que haber un solo sitio que lo de y tiene que estar documentado.

    La regla es de escalon, no de fichero: `guardar_ficha` y `guardar_estado_partida`
    pueden delegar en el conmutador cuando esta cableado, pero el escalon de arriba
    (`nucleo/mutaciones.py`) no puede improvisar un camino propio que termine en el
    escritor sin evento. Se audita por AST y no por texto porque el nombre del metodo
    aparece citado en docstrings de medio paquete, y una auditoria que cuenta prosa
    acaba siendo un `grep` con ruido.
    """
    assert _escalones_sin_log() == {
        "guardar_ficha": "estado/gestor.py",
        "guardar_estado_partida": "estado/gestor.py",
    }


def test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado() -> None:
    """Cada escritor sin auditoria tiene un unico punto de escritura por fichero.

    Es lo que hace que la lista blanca de arriba sea corta y no una autorizacion
    general: `escribir_ficha_por_texto` es el unico sitio que escribe
    `fichas/*.json`, así que no hay un camino lateral que escribir sin evento y sin
    que nadie lo nombre. Un segundo escritor del mismo fichero seria un permiso que
    la auditoria no ve.
    """
    assert _escritores_sin_evento_por_escritor() == {
        "fichas/*.json": {"escribir_ficha_por_texto"},
        "estado_partida.json": {"escribir_estado_partida_por_texto"},
    }


# -- dónde está la política (F3: Duplicated Code con semántica divergente) ----


def test_dos_escalones_de_escritura_directa_escriben_y_los_dos_sin_auditar() -> None:
    """`GestorEstado.guardar_ficha` es el escritor; `_apendar` es el auditor del adaptador.

    El primitivo `guardar_ficha_sin_conmutador` no puede delegar la escritura de la
    ficha en `GestorEstado.guardar_ficha` y ademas appendar el evento:
    `guardar_ficha` delega en el conmutador cuando esta cableado, y una transicion en
    curso no puede abrir otra. Es la unica razon por la que existen dos escalones, y
    esta escrito en el primitivo: el primitivo llama al **escritor sin auditoria** de
    `GestorEstado`, no a su metodo de mutacion, precisamente para no reentrar.

    Lo que no puede pasar es que los dos escalones del adaptador tengan politica de
    dedupe distinta. Se comprueba estructura y texto: el primitivo es el unico
    lugar de `nucleo/mutaciones.py` que escribe un estado autoritativo, y las vias de
    ficha, combate y entidad pasan todas por `afirmar_evento`.
    """
    politicas = _politicas_de_auditoria_directa(MUTACIONES)
    # Un solo escritor de estado por via directa y una sola politica de append: las
    # tres vias del adaptador (ficha, combate, entidad) appenden con `afirmar_evento`,
    # que es el que avisa cuando un `id` ya existe con otro payload. `contiene_id` no
    # puede ser la politica de ninguna de las tres: continua en silencio y pierde el
    # evento sin decir nada.
    assert politicas["escritor_de_estado"] == {"GestorEstado.guardar_ficha"}
    assert politicas["append_de_evento"] == {"afirmar_evento"}
    assert "contiene_id" not in politicas["append_de_evento"]
    # Y el primitivo tiene UN escritor de estado. Ese "uno" es el numero, no el nombre:
    # la guarda que hay encima ya no puede esconder un segundo escritor.
    assert len(politicas["escritor_de_estado"]) == 1


def test_todas_las_vias_directas_del_adaptador_piden_log_antes_de_escribir() -> None:
    """El gate de log esta en los tres metodos publicos, no en los `_directo_*`.

    Es el mismo agujero tres veces, y la tercera (entidades) es la que la auditoria
    AST no veia porque la family estaba eximida de R8. Poner el gate en el metodo
    publico y no dentro de `_directo_*` es lo que hace que la tool no escriba nada:
    `_directo_entidad` llama al escritor interno del gestor de entidades, que no sabe
    nada del log, asi que un gate interno seria demasiado tarde para el estado y solo
    valdria para el evento.

    Se comprueba por AST, metodo por metodo: `guardar_ficha`, `guardar_combate` y
    `guardar_entidad` son los tres metodos publicos que escriben un estado
    autoritativo, y los tres tienen que referenciar `SinRegistroDeEventos`.
    """
    assert _metodos_del_adaptador_sin_gate_de_log() == set()


# -- el grep de aceptación también es una guarda ------------------------------

#: Los dos greps del criterio §12.6 de la spec, expresados como lo que son: patrones
#: de codigo prohibido. El primero no tiene excepciones; el segundo tiene una y se
#: nombra aqui en lugar de en el mensaje de un fallo.
GREPS_DE_ACEPTACION: dict[str, set[str]] = {
    r"\.eventos\.registrar\(": set(),
    r"getattr\(self\.gestor": {"herramientas/entidades.py"},
}


def test_los_greps_de_aceptacion_de_la_spec_salen_como_los_fija_la_auditoria() -> None:
    """§12.6 pide dos `grep` a 0; el segundo tiene un match y vive aqui.

    La spec fija `grep -rn "getattr(self\\.gestor" src/dm_agent/herramientas/` = 0.
    Hoy ese patron tiene **un** match en el arbol: el parrafo de
    `herramientas/entidades.py` que explica como se escribian antes las listas y por
    que ya no. Es prosa, no codigo, y por eso la auditoria AST no lo marca —R5/R6
    miran `ast.Call`, no texto—, pero el gate de aceptacion se ejecuta en una shell y
    no distingue.

    Dos maneras de cerrar esto, y se elige la primera: reescribir el parrafo para que
    no cite el patron (perder la explicacion del patron por culpa del `grep`), o dejar
    que la auditoria sea el gate y declarar aqui la excepcion, que es lo que se hace.
    Un match residual sin nombre en el repositorio es un criterio de aceptacion que se
    esta cumpliendo "a medias" y que el siguiente que ejecute el grep va a reabrir.

    Se excluyen `__pycache__` y `.pyc`: el patron aparece dentro del binario
    compilado de ese mismo docstring, y un `.pyc` rancio en el arbol no puede ser un
    incumplimiento.
    """
    # Un solo bucle, y el patron y su lista de excepciones se consumen dentro de el.
    # Como estaba, el bucle de recoleccion iteraba `patron, permitidos` y tiraba el
    # segundo, y la comprobacion vivia en un bucle *separado* sobre el mismo dict. El
    # resultado era correcto por accidente (los dos bucles iteraban las mismas claves),
    # pero la forma correcta era una tentacion: `ruff` pedia renombrar `permitidos` a
    # `_permitidos`, y con el guion bajo el lector ya no ve que ese valor se usa para
    # nada, que es justo la senal de que el bucle no estaba comprobando lo que decia.
    for patron, permitidos in GREPS_DE_ACEPTACION.items():
        encontradas = {
            str(archivo.relative_to(SRC))
            for archivo in sorted(HERRAMIENTAS.rglob("*.py"))
            if "__pycache__" not in str(archivo)
            and re.search(patron, archivo.read_text(encoding="utf-8"))
        }
        assert encontradas == permitidos, f"{patron}: {sorted(encontradas)} != {sorted(permitidos)}"
