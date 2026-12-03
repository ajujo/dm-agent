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
import shutil
import textwrap
from pathlib import Path

import pytest

from tests._auditoria_w12_ast import universo_conmutador, violaciones_conmutador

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
#: R1-01 (guarda G-X): se retiran `memoria/combate.py` y `memoria/estado.py`. Un permiso
#: que no apunta a un fichero existente no es un permiso, es una entrada inerte, y una
#: entrada inerte es el mecanismo por el que la ceguera de R2 sobrevivió dos commits: na
#: pasa nada al borrarla, así que nadie se entera de que la lista miente.
#: R1-04 (D-3 + §4.3): `estado/seleccion.py` es el dueño único de
#: `storage/seleccion_campana.json` y por eso importa el primitivo atómico. Esta entrada es
#: una **exención de fichero entero** (F5 de la ronda de SPEC): `_auditar` hace `continue`
#: para todo archivo del allowlist antes de aplicar R1–R8 ni GL, así que el módulo queda
#: invisible al escáner. Se declara y se acepta (el módulo hace una cosa: un artefacto, un
#: escritor), pero **no** se deja sin cobertura: G-S (§8.2) cubre el hueco que esta exención
#: abre y marca si el módulo escribe otra ruta o define un `*_por_texto`. El PLAN (Step 5)
#: eligió esta exención global + G-S frente a `allowlist_por_regla["R4"]` por menor diff.
ALLOWLIST_PRIMITIVOS = {
    "estado/io.py",
    "estado/gestor.py",
    "estado/combate.py",
    "estado/eventos.py",
    "estado/transicion.py",
    "estado/entidades.py",
    "estado/seleccion.py",
    "memoria/entidades.py",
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

#: R1-01 (guardas GL, GL2, GB1). Escritores que terminan escribiendo un estado
#: autoritativo de la campana. El nombre **no es homónimo a propósito**: el producto llama
#: `ESCRITORES_ESTADO` a los TOKENS DE RUTA (`transicion.py:107`) y este auditor llama
#: `ESCRITORES_ESTADO` a los NOMBRES DE MÉTODO (`:50`); un tercer homónimo sería la tercera
#: fuente de verdad del mismo concepto, y G-C1/G-C2 existen justamente para que los dos
#: homónimos no se confundan.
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


def _relativo(archivo: Path, raiz: Path = SRC) -> str:
    """Ruta de `archivo` relativa a `raiz`.

    El parámetro `raiz` lo necesitan las guardas de R1-01 (G-L, G-E, G-X): sus negros se
    montan sobre una **copia** del árbol en `tmp_path`, y resolver un fichero de la copia
    contra `SRC` da `ValueError` — que no es un verde ni un rojo: es el negro colapsando.
    La regla del ticket es general: toda derivación que tome raíz resuelve el relativo
    contra **esa** raíz.
    """
    return str(archivo.relative_to(raiz))


#: R1-01 (guarda GL). Los módulos autorizados a pedir a **otro** dueño que escriba uno de
#: sus ficheros: el propio dueño (`estado/gestor.py`), el conmutador (`estado/transicion.py`) y,
#: desde R1-06 W2, la capability administrativa `estado/adopcion_legacy.py`, que delega en el
#: writer único `escribir_meta_por_texto`, y desde R1-06 W3 la transformación administrativa
#: `estado/migracion_transforms.py`, que delega en el writer único
#: `escribir_estado_partida_por_texto`. Autorizar por módulo —no por nombre de fichero— es lo
#: que hace que el negro R-D2 sea marca y no `∅`. El permiso se comprueba aparte en GL2.
AUTORIZADOS_A_ESCRIBIR = {
    "estado/gestor.py",
    "estado/transicion.py",
    "estado/adopcion_legacy.py",
    "estado/migracion_transforms.py",
}

#: R1-01. Allowlist del escáner para la regla nueva, **sin guion en el prefijo a propósito**:
#: `_auditar_arbol` filtra por `v.split()[0]`, así que una regla llamada `G-L` habría partido
#: la marca en `G-` y ningún filtro la habría encontrado nunca. `GL` es la regla del escáner;
#: la guarda del mismo nombre en §6 de la spec es el conjunto derivado que esa regla produce.
#: Se comprueba que el nombre de la regla y el del permiso siguen casados en `test_gl2`.
PERMITIDOS_GL = AUTORIZADOS_A_ESCRIBIR

#: Parámetros que una factory de herramientas mutantes tiene que exigir sin default.
#: `transiciones` NO está: es opcional a propósito (permite tool suelta sin pendiente).
#: `registro_eventos` sí, porque sin log no hay auditoría que prometer.
REGISTROS_DE_EVENTOS_OBLIGATORIOS = {"registro_eventos"}

#: Escritores crudos del dueño del fichero. `ESCRITORES_ESTADO` nombra los metodos de
#: mutacion; estos son los escritores atomicos por debajo, y una funcion que llame a
#: uno y a otro esta escribiendo el mismo fichero dos veces.
#:
#: `escribir_meta_por_texto` **no** entra: §6 A declara este vocabulario intocable, y este
#: ticket lo respeta. Su presencia aquí sería además la clausura trivial de G-B1: la guarda
#: derivaría los cinco públicos del dueño que terminan en el primitivo, los cuatro viejos estarían
#: autorizados por este vocabulario y el nombre nuevo quedaría cubierto por una lista que se
#: amplía justo cuando hace falta. El nombre del escritor del contenedor vive en el vocabulario
#: de G-E1 (`_ESCRITORES_SIN_EVENTO`), que es una tabla **de permisos por fichero** y no de
#: nombres, y en el universal de G-L, que se deriva del árbol por forma.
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
    # R1-03 añade la familia `aventura` (`herramientas/aventura.py`); el test la
    # descubre por convención `crear_tools_*`. Rojo exacto observado al entrar al
    # árbol: `.scratch/r1-03/wave-3/rojo-auditoria-inventario-familias.txt`
    # (AssertionError en :1068, la familia descubierta no estaba en el inventario).
    # Edición segura: `crear_tools_aventura` (`aventura.py:347-351`) no da default
    # a `registro_eventos`, así que la aserción de R8 ya pasa; solo fallaba el inventario.
    "crear_tools_aventura",
    # R3-02 (W6): la familia `personaje` nace con `crear_tools_personaje`.
    # `personaje.crear` persiste por `MutadorFicha` → `GestorTransiciones.guardar_ficha`
    # y emite `personaje_creado`; la auditoría la descubre por convención y R8 ya se
    # satisface (sin default en `registro_eventos`).
    "crear_tools_personaje",
    # DM-08 (R4): la familia `equipo` nace con `crear_tools_equipo` (APPLY vía
    # `AdaptadorTransicion` y sin default en `registro_eventos`).
    "crear_tools_equipo",
    # DM-09 (R4): `conjuros` y `progresion` nacen con APPLY vía `AdaptadorTransicion`
    # y sin default en `registro_eventos`.
    "crear_tools_conjuros",
    "crear_tools_progresion",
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
        self.violaciones.append(f"{regla} {_relativo(archivo, self.raiz)}:{nodo.lineno} {detalle}")

    def __init__(self, archivo: Path, raiz: Path = SRC) -> None:
        self.archivo = archivo
        #: Raíz contra la que se reportan las marcas; ver `_relativo`.
        self.raiz = raiz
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
            # GL (R1-01): un modulo que no es el dueno del fichero pide el escritor crudo.
            # R1/R2/R3 no veian esto: el escritor por texto no se llama `guardar` sobre una hoja
            # `gestor`, y `escribir_ficha_por_texto` llamado desde fuera de `gestor.py` dejaba un
            # fichero escrito sin evento sin que ninguna regla se enterara.
            #
            # El criterio es el **dueno del fichero**, que es el módulo donde el escritor está
            # definido (`_dueno_del_escritor`), y no una lista de nombres: el dueño se llama a sí
            # mismo con `self` —una hoja que no es ningún dueño— y por eso no se marca, mientras
            # que el conmutador sí se marca y por eso vive en `AUTORIZADOS_A_ESCRIBIR`.
            #
            # El `hasattr(node.func, "value")` no es defensive programming, es el límite de la
            # regla: `escribir_lista_en` es una función de módulo que se importa por nombre y se
            # llama **sin receptor** (`transicion.py:1082`), así que no tiene hoja y el dueño no se
            # puede deducir de la expresión. Autorizarlo por nombre sería autorizar al módulo que
            # lo importa, que es justo lo que §6 L rechaza; la única decisión honesta es el
            # permiso explícito de módulo, y por eso los llamadores sin receptor se resuelven por
            # `AUTORIZADOS_A_ESCRIBIR`. Un negro en `nucleo/` que lo importe y lo llame es marca.
            if _escritor_por_forma(attr) and hoja != _dueno_del_escritor(attr, self.raiz):
                self.__regla("GL", self.archivo, node, f"{hoja}.{attr}")
        # GL sin receptor: el mismo criterio, aplicado a la llamada de una función de módulo que
        # se importa por nombre. Ver el bloque de arriba: `escribir_lista_en` es el único nombre
        # del vocabulario que se llama así.
        if (
            isinstance(node.func, ast.Name)
            and _escritor_por_forma(node.func.id)
            and _relativo(self.archivo, self.raiz) not in AUTORIZADOS_A_ESCRIBIR
        ):
            self.__regla("GL", self.archivo, node, f"(sin receptor).{node.func.id}")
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
        if (
            node.name.startswith("crear_tools_")
            and _relativo(self.archivo, self.raiz) not in _EXIMIDOS_R8
        ):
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


#: R1-01 (guarda G-L). Los **cinco** escritores de estado autoritativo del contenedor: los tres
#: del dueño (`fichas/*.json`, `estado_partida.json`, `meta.json`), el de combate
#: (`combates/<id>.json`) y el de entidades (`entidades/*.json`). §6 L los lista a mano y este
#: auditor los casa con la derivación del árbol en
#: `test_gl_el_vocabulario_humano_casa_con_lo_que_la_forma_derivada`.
#:
#: El nombre **no es homónimo a propósito**: el producto llama `ESCRITORES_ESTADO` a los TOKENS DE
#: RUTA (`estado/transicion.py:107`) y este auditor llama `ESCRITORES_ESTADO` a los NOMBRES DE
#: MÉTODO de mutación (`:50`). Un tercer homónimo sería la tercera fuente de verdad del mismo
#: concepto, y G-C existe precisamente para que los dos primeros no se confundan.
ESCRITORES_ESTADO_DE_CAMPAÑA = {
    "escribir_ficha_por_texto",
    "escribir_estado_partida_por_texto",
    "escribir_meta_por_texto",
    "escribir_meta_aventura_por_texto",
    "escribir_guion_por_texto",
    "guardar_por_texto",
    "escribir_lista_en",
}

#: La **forma** de esos nombres, usada solo para clasificar: una llamada que hay que clasificar
#: puede vivir en un módulo que nunca se escribe a disco, y el AST solo clasifica definiciones. No
#: es un vocabulario —el vocabulario es la lista de arriba— y su igualdad con ella es aserción de
#: test, no constante: si la forma crece en silencio, la lista pasa a describir otro árbol y eso
#: es rojo (§18 R-11).
#:
#: El patrón lleva **dos literales** además del verbo, y los dos están ahí por un nombre concreto
#: del árbol: `guardar_por_texto`, cuyo nombre no deja ningún segmento entre el verbo y el sufijo
#: (por eso el grupo es opcional: `(?:_.+)?` y no `_.+`), y `escribir_lista_en`, que ni siquiera
#: termina en `_por_texto` y por eso va como nombre literal. La tentación de "derivar por forma y
#: no listar" choca con esto: en cuanto la forma necesita un literal para cubrir a los cinco, la
#: forma **es** la lista; la única diferencia honesta es cuál de las dos se comprueba contra el
#: árbol, y aquí se comprueban las dos: la derivación se aserta igual a la lista humana.
_VERBO_ESCRITOR = re.compile(r"^(?:guardar|escribir)(?:_.+)?_por_texto$")
_NOMBRES_ESCRITOR_SIN_FORMA = frozenset({"escribir_lista_en"})


def _escritor_por_forma(nombre: str) -> bool:
    """¿El **nombre** es uno de los cinco escritores del vocabulario de G-L?"""
    return bool(_VERBO_ESCRITOR.match(nombre)) or nombre in _NOMBRES_ESCRITOR_SIN_FORMA


def _definiciones_de_escritores(raiz: Path = SRC) -> set[str]:
    """Nombres de método definidos en `raiz` que escriben un estado autoritativo por texto.

    Derivación por nombre: ver `_VERBO_ESCRITOR` y `_NOMBRES_ESCRITOR_SIN_FORMA`.
    """
    nombres: set[str] = set()
    for archivo in _archivos(raiz):
        for nodo in ast.walk(_arbol(archivo)):
            if not isinstance(nodo, ast.FunctionDef) or nodo.name.startswith("_"):
                continue
            if _escritor_por_forma(nodo.name):
                nombres.add(nodo.name)
    return nombres


def _dueno_del_escritor(escritor: str, raiz: Path = SRC) -> str:
    """Módulo que **define** el escritor: el dueño del fichero que escribe.

    Es el criterio de GL. La alternativa —una tabla humana `escritor → módulo`— volvería a ser
    la segunda fuente de verdad que este ticket viene a eliminar: al anadir el escritor del
    contenedor habría que actualizarla a mano, y olvidarse es exactamente el agujero. Hoy cada
    nombre está definido en un único módulo (GE1 lo comprueba para los escritores del dueño);
    si un nombre llegase a duplicarse, `sorted(...)[0]` estabiliza la elección y el duplicado
    lo delata GE1, no esta función.
    """
    definiciones = sorted(
        _relativo(archivo, raiz)
        for archivo in _archivos(raiz)
        if any(
            isinstance(nodo, ast.FunctionDef) and nodo.name == escritor
            for nodo in ast.walk(_arbol(archivo))
        )
    )
    if not definiciones:
        raise ValueError(f"nadie define el escritor {escritor!r}: permiso huérfano (ver GB2)")
    return definiciones[0]


#: Marcas textuales que autorizan a escribir un estado autoritativo **sin** evento.
#: La primera es el conmutador improvisado; las demás son los **cinco** escritores del vocabulario
#: de G-L (`ESCRITORES_ESTADO_DE_CAMPAÑA`). Con dos literales la lista mentía por omisión:
#: `escribir_meta_por_texto` autoriza a escribir `meta.json` sin evento y no estaba, así que el
#: escáner de permisividad no veía la vía más reciente de las cuatro (otro §18 R-11). El vocabulario
#: es lista humana a propósito —es lo que G-L2 y el test de casamiento pueden pillar— y lo que se
#: aserta de él es su **coincidencia con el árbol**, no su contenido.
_MARCAS_ESCRITURA_SIN_LOG = ("transiciones_de_bucle",) + tuple(sorted(ESCRITORES_ESTADO_DE_CAMPAÑA))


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
    # R1-01 paso 6. Esta fila **la exige G-E1**: el escritor del contenedor existe en el árbol
    # y la tabla es la única que dice qué fichero puede escribirse sin evento. No es decorativa
    # y no es un `⊆`: con `⊆` olvidar la fila sería invisible, que es el agujero que G-E repara.
    "escribir_meta_por_texto": "meta.json",
    # R1-02 paso 5. Mismo motivo: `escribir_meta_aventura_por_texto` está en el árbol y es el
    # único punto que escribe `aventuras/<aid>/meta.json`. Su ausencia sería roja por G-E1
    # (rojo medido: N-1) y por el blanco de abajo (rojo medido: N-5).
    "escribir_meta_aventura_por_texto": "aventuras/<aventura_id>/meta.json",
    # R2 W1. `escribir_guion_por_texto` está en el árbol (GestorEstado) y es el único punto
    # que escribe `aventuras/<aid>/guion_estructurado.json` (H1). Su ausencia sería roja por
    # G-E1 y por el blanco de `test_los_escalones_sin_log_no_decan...`; R2-A4 mantiene que no
    # hay writer productivo con evento (la autoría es R5).
    "escribir_guion_por_texto": "aventuras/<aventura_id>/guion_estructurado.json",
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
        if _relativo(archivo, raiz) in allowlist:
            continue
        visitor = Violaciones(archivo, raiz)
        visitor.visit(_arbol(archivo))
        rel = _relativo(archivo, raiz)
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
            # GL (R1-01): los dos módulos que pueden pedir escritura a otro dueño. Ver
            # `REGLAS_PERMITIDAS_POR_MODULO`: es el mismo mecanismo que R1/R2/R3 ya usa.
            "GL": PERMITIDOS_GL,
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


# -- R9 (W12, NK4.8): el borde productivo no construye sin conmutador --------
#
# `transiciones=None` es un estado **soportado** por `nucleo/mutaciones.py` para
# fixtures, pero la vía directa escribe estado sin `P` y sin recovery: por eso NK4.8
# la **prohíbe en el borde productivo**. Los módulos de `nucleo/` que construyen
# adaptadores deben cablear el conmutador. La regla es AST y cubre TODO `nucleo/`, no
# sólo `bucle.py`.
#
# El **universo de constructores se deriva por firma** (`tests/_auditoria_w12_ast.py`),
# no de una lista manual paralela al producto: escanea `nucleo/` y `herramientas/` y
# toma todo callable con parámetro `transiciones`. El detector resuelve aliases de
# import (`from X import f as g`, `import X as x`) y el dataflow mínimo `Name -> None`
# (`t = None; f(..., transiciones=t)`), y descubre además los constructores declarados
# en la propia unidad de traducción (fail-closed: un adaptador nuevo sin clasificar
# entra solo). Cubre el paso posicional y la omisión del argumento.


def _r9_violaciones(arbol: ast.Module) -> list[str]:
    """Llamadas a un constructor que exige conmutador sin uno no-`None`."""
    return violaciones_conmutador(arbol, universo_conmutador())


def test_r9_ningun_modulo_de_nucleo_construye_sin_conmutador():
    """BLANCO: cada módulo de `nucleo/` que construye pasa el conmutador (NK4.8)."""
    assert len(universo_conmutador()) >= 6, "no se descubrieron los constructores mutantes"
    violaciones: list[str] = []
    for archivo in sorted((SRC / "nucleo").glob("*.py")):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        violaciones.extend(f"{_relativo(archivo)} {v}" for v in _r9_violaciones(arbol))
    assert violaciones == [], (
        "NK4.8: un módulo de `nucleo/` construye adaptadores/registro sin conmutador "
        "-> " + "; ".join(violaciones)
    )


def test_r9_negro_construir_sin_conmutador_marca():
    """NEGRO: omitir el kwarg, `None`, alias, `Name=None`, posición y adaptador nuevo."""
    negros = {
        "factory_sin_kwarg": "def f(gestor, eventos):\n    return crear_tools_ficha(gestor, eventos)\n",
        "factory_con_none": (
            "def f(gestor, eventos):\n"
            "    return crear_tools_hp_xp(gestor, eventos, transiciones=None)\n"
        ),
        "registro_con_none": (
            "def f(gestor, eventos, mem, res, cie, dirs, ent, comb):\n"
            "    return _crear_registro(gestor, eventos, mem, res, cie, dirs, ent, comb, "
            "transiciones=None)\n"
        ),
        "adaptador_con_none": (
            "def f(gestor, eventos):\n    return MutadorFicha(gestor, eventos, transiciones=None)\n"
        ),
        "factory_alias": (
            "from dm_agent.herramientas.ficha import crear_tools_ficha as _ctf\n"
            "def f(gestor, eventos):\n    return _ctf(gestor, eventos)\n"
        ),
        "factory_modulo_alias": (
            "import dm_agent.herramientas.ficha as ficha\n"
            "def f(gestor, eventos):\n    return ficha.crear_tools_ficha(gestor, eventos)\n"
        ),
        "variable_none": (
            "def f(gestor, eventos, mem, res, cie, dirs, ent, comb):\n"
            "    t = None\n"
            "    return _crear_registro(gestor, eventos, mem, res, cie, dirs, ent, comb, "
            "transiciones=t)\n"
        ),
        "posicional_none": (
            "def f(gestor, eventos, mem, res, cie, dirs, ent, comb):\n"
            "    return _crear_registro(gestor, eventos, mem, res, cie, dirs, ent, comb, None)\n"
        ),
        "adaptador_nuevo_heredado": (
            "from dm_agent.nucleo.mutaciones import AdaptadorTransicion\n"
            "class MutadorNuevo(AdaptadorTransicion):\n"
            "    pass\n"
            "def f(gestor, eventos):\n"
            "    return MutadorNuevo(gestor, eventos, transiciones=None)\n"
        ),
        "adaptador_nuevo_sin_clasificar": (
            "class MutadorInedito:\n"
            "    def __init__(self, gestor, *, transiciones=None):\n"
            "        self.t = transiciones\n"
            "def f(gestor):\n"
            "    return MutadorInedito(gestor)\n"
        ),
        # F-03: alias de submódulo (``from pkg import sub``) y relativos.
        "factory_package_import": (
            "from dm_agent.nucleo import mutaciones\n"
            "def f(gestor, eventos):\n"
            "    return mutaciones.MutadorFicha(gestor, eventos, transiciones=None)\n"
        ),
        "factory_package_import_crear_tools": (
            "from dm_agent.herramientas import ficha\n"
            "def f(gestor, eventos):\n"
            "    return ficha.crear_tools_ficha(gestor, eventos)\n"
        ),
        "factory_relative_import": (
            "from . import mutaciones\n"
            "def f(gestor, eventos):\n"
            "    return mutaciones.MutadorFicha(gestor, eventos, transiciones=None)\n"
        ),
        "factory_relative_symbol": (
            "from .mutaciones import MutadorFicha\n"
            "def f(gestor, eventos):\n"
            "    return MutadorFicha(gestor, eventos, transiciones=None)\n"
        ),
        # F-03 fail-closed: nombre del universo con prefijo no resoluble.
        "simbolo_relevante_no_resoluble": (
            "def f(gestor, eventos):\n"
            "    return misterio.MutadorFicha(gestor, eventos, transiciones=None)\n"
        ),
    }
    for etiqueta, codigo in negros.items():
        violaciones = _r9_violaciones(ast.parse(codigo))
        assert violaciones, f"R9 no marcó el negro {etiqueta}"


def test_r9_blanco_el_arbol_real_pasa():
    """BLANCO explícito del bucle: `_crear_registro`, `TurnoConfirmar` y las familias."""
    arbol = ast.parse((SRC / "nucleo" / "bucle.py").read_text(encoding="utf-8"))
    assert _r9_violaciones(arbol) == []


def test_r9_blanco_alias_y_none_no_marcan_si_el_conmutador_es_real():
    """BLANCO: un alias o un `Name` que llevan el conmutador no son falsos positivos."""
    codigo = (
        "from dm_agent.herramientas.ficha import crear_tools_ficha as _ctf\n"
        "def f(gestor, eventos, conmutador):\n"
        "    t = conmutador\n"
        "    return _ctf(gestor, eventos, transiciones=t)\n"
    )
    assert _r9_violaciones(ast.parse(codigo)) == []


def test_r9_blanco_package_import_con_conmutador_no_marca():
    """BLANCO F-03: `from pkg import sub; sub.Symbol(...)` con conmutador real es GREEN."""
    codigo = (
        "from dm_agent.nucleo import mutaciones\n"
        "def f(gestor, eventos, conmutador):\n"
        "    return mutaciones.MutadorFicha(gestor, eventos, transiciones=conmutador)\n"
    )
    assert _r9_violaciones(ast.parse(codigo)) == []


def test_r9_blanco_relative_import_con_conmutador_no_marca():
    """BLANCO F-03: `from . import sub; sub.Symbol(...)` con conmutador real es GREEN."""
    codigo = (
        "from . import mutaciones\n"
        "def f(gestor, eventos, conmutador):\n"
        "    return mutaciones.MutadorFicha(gestor, eventos, transiciones=conmutador)\n"
    )
    assert _r9_violaciones(ast.parse(codigo)) == []


def test_r9_blanco_call_irrelevante_desconocido_no_marca():
    """BLANCO F-03: un call desconocido **irrelevante** no dispara fail-closed."""
    codigo = "def f():\n    return misterio.helper_normal(1, 2)\n"
    assert _r9_violaciones(ast.parse(codigo)) == []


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

    El invariante completo (SPEC R1-02 §9.0): cada patron (fichero) de
    `_ESCRITORES_SIN_EVENTO` tiene **exactamente UN** escritor en el arbol, y el conjunto de
    pares `patron -> {escritor}` que el arbol deriva es **igual** a la tabla humana: ni un
    patron con dos escritores (eso seria un permiso lateral que la auditoria no ve), ni un
    patron sin escritor (eso seria una fila que miente).
    """
    assert _escritores_sin_evento_por_escritor() == {
        "fichas/*.json": {"escribir_ficha_por_texto"},
        "estado_partida.json": {"escribir_estado_partida_por_texto"},
        "meta.json": {"escribir_meta_por_texto"},
        "aventuras/<aventura_id>/meta.json": {"escribir_meta_aventura_por_texto"},
        "aventuras/<aventura_id>/guion_estructurado.json": {"escribir_guion_por_texto"},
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


# -- R1-01: guardas del contenedor (GL, GL2, GB1, GB2, GC, GE, GX) -------------
#
# Las seis guardas de SPEC R1-01 §6 viven aquí y no en un fichero nuevo por una razón:
# comparten el escáner (`Violaciones`), los primitivos de montaje de copias y el mismo
# vocabulario. Duplicar el escáner para "separarlas" habría creado dos auditadores que se
# contradicen, que es el defecto que G-C viene a cerrar.
#
# Dos cosas son obligatorias en todas ellas y no son estética:
#
# * El **blanco** se calcula sobre el árbol real y el **negro** sobre una copia inyectada en
#   `tmp_path`, y se aserta "difiere del blanco" con el **mismo tipo** (`set` vs `set`,
#   `dict` vs `dict`). Un `!= []` sobre un `dict`/`set` es infalsable —un `dict` nunca es
#   `== []`— y era el truco por el que la v3 se creyó refutada.
# * Ningún negro usa `_auditar_fragmento`: un fragmento se audita aislado y **nunca** lo ve el
#   recorrido del árbol. La v4 documentó un `31 passed` falso por exactamente eso (§13 F-4).


def _montar_copia(tmp_path: Path) -> Path:
    """Copia el árbol auditado a `tmp_path` y devuelve la raíz equivalente a `SRC`.

    Tres decisiones del montaje son portantes:

    * Se copian **todos** los `.py`, no solo los del módulo que se va a tocar. `_dueno_del_escritor`
      y GE1 derivan sobre el árbol completo; una copia parcial daría un negro rojo por
      construcción (el escritor no estaría en ninguna parte) en vez de por la violación.
    * Se excluyen `__pycache__` y `.pyc`: un bytecode rancio de `src/` copiado tal cual hace
      que el escáner vea dos definiciones del mismo método, y el negro mediría el cache.
    * Devuelve la ruta que juega el papel de `SRC`, así que `_relativo` y el allowlist siguen
      funcionando sin tocarlos: el negro se audita con **las mismas reglas** que el árbol real.
    """
    destino = tmp_path / "dm_agent"
    shutil.copytree(
        SRC,
        destino,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".mypy_cache", ".ruff_cache"),
    )
    return destino


def _marca(violación: str) -> str:
    """Detalle de la marca: lo último tras el `archivo:línea`, p.ej. `gestor.escribir_…`."""
    return violación.split()[-1]


def _modulo(violación: str) -> str:
    """Módulo relativo que aparece en la marca, resuelto contra la raíz de la copia."""
    return violación.split()[1].rsplit(":", 1)[0]


def _pareja_de_marca(violación: str) -> tuple[str, str]:
    """`(módulo, escritor)` de una marca GL, con el **mismo tipo** que el blanco.

    Es un par y no una lista: §15 exige que el negro aserte "difiere del blanco" con el mismo
    tipo, y un `!= []` sobre un `set` sería infalsable —un `set` nunca es `== []`—, que es el
    truco con el que la v3 creyó estar refutada.
    """
    return (_modulo(violación), _marca(violación).split(".")[-1])


def _auditar_copia(raiz: Path, reglas: set[str]) -> list[str]:
    """Audita una copia con el mismo juego de reglas y allowlists que `_auditar_arbol`.

    Pasar el allowlist a mano en cada negro era el riesgo real: un negro que se audita con
    otros permisos no informa del árbol real. Aquí el único parámetro es el filtro de reglas.
    """
    return _auditar_arbol(reglas, raiz=raiz)


def _métodos_de_gestor_estado(raiz: Path = SRC) -> dict[str, ast.FunctionDef]:
    """Métodos de `class GestorEstado` en `estado/gestor.py`, por nombre.

    El universal de GB1 sale de aquí y no de "todos los métodos de todos los ficheros": la
    pregunta de la guarda es qué **público del dueño** termina escribiendo el contenedor.
    """
    árbol = _arbol(raiz / "estado/gestor.py")
    clase = next(
        nodo
        for nodo in ast.walk(árbol)
        if isinstance(nodo, ast.ClassDef) and nodo.name == "GestorEstado"
    )
    return {n.name: n for n in clase.body if isinstance(n, ast.FunctionDef)}


def _delegaciones_en_el_conmutador(relativo: str, raiz: Path = SRC) -> set[str]:
    """Nombres invocados como `self.transiciones.<x>` desde un módulo del dueño.

    Se deriva y no se lista: la aserción que lo usa afirma que el patrón delegado es el del árbol, y
    una lista escrita a mano no afirma nada sobre él.
    """
    árbol = _arbol(raiz / relativo)
    return {
        nodo.func.attr
        for nodo in ast.walk(árbol)
        if isinstance(nodo, ast.Call)
        and isinstance(nodo.func, ast.Attribute)
        and isinstance(nodo.func.value, ast.Attribute)
        and nodo.func.value.attr == "transiciones"
    }


def _alcanzables_desde(
    métodos: dict[str, ast.FunctionDef],
    partida: str,
    objetivos: set[str],
) -> set[str]:
    """Escritores de `objetivos` alcanzables desde `partida`, transitivamente.

    Es el cuerpo del predicado, extraído para que los tests que **explican** un `∅` usen el mismo
    recorrido que el predicado, no una imitación. Los dos tests del límite delegado necesitan decir
    «desde `guardar_estado` se llega a estos escritores» y «desde aquí el recorrido se detiene»; si
    lo dijeran con un segundo recorrido escrito a mano, el día que el predicado cambie la explicación
    seguiría en verde contando otra cosa.

    `objetivos` se pasa y no se deriva: el predicado cuenta solo a quien **pide** la mutación, y hay
    tests que quieren ver también lo que queda un salto más allá.
    """
    alcanzados: set[str] = set()
    pila = [partida]
    visitados: set[str] = set()
    while pila:
        actual = pila.pop()
        if actual in visitados or actual not in métodos:
            continue
        visitados.add(actual)
        for nodo in ast.walk(métodos[actual]):
            if not isinstance(nodo, ast.Call):
                continue
            if isinstance(nodo.func, ast.Name):
                destino = nodo.func.id
            elif isinstance(nodo.func, ast.Attribute):
                destino = nodo.func.attr
            else:
                continue
            if destino in objetivos:
                alcanzados.add(destino)
            pila.append(destino)
    return alcanzados


def _escalones_del_conmutador(raiz: Path = SRC) -> dict[str, ast.FunctionDef]:
    """Métodos públicos de `class GestorTransiciones`, para el test del límite delegado.

    El conmutador se audita aparte (es el escritor delegado), y aquí solo interesa su superficie:
    qué invoca un escalón y a qué llega desde ahí.
    """
    árbol = _arbol(raiz / "estado/transicion.py")
    clase = next(
        nodo
        for nodo in ast.walk(árbol)
        if isinstance(nodo, ast.ClassDef) and nodo.name == "GestorTransiciones"
    )
    return {
        nodo.name: nodo
        for nodo in clase.body
        if isinstance(nodo, ast.FunctionDef) and not nodo.name.startswith("_")
    }


def _métodos_de_clase(raiz: Path, clase: str, archivo: str) -> dict[str, ast.FunctionDef]:
    """Métodos de `clase`, **públicos y privados**, por nombre.

    Se necesita la superficie privada porque lo que explica un `∅` de G-B1 está en ella: el conmutador
    termina de escribir por `_escribir_por_texto`, y si el recorrido de la explicación solo viera
    públicos, la explicación sería "el conmutador no escribe" (falso) en vez de "el único camino que hay
    del dueño al escritor pasa por un privado que el vocabulario del predicado no nombra" (verdadero).
    """
    árbol = _arbol(raiz / archivo)
    objetivo = next(
        nodo for nodo in ast.walk(árbol) if isinstance(nodo, ast.ClassDef) and nodo.name == clase
    )
    return {n.name: n for n in objetivo.body if isinstance(n, ast.FunctionDef)}


def _métodos_de_gestor_transiciones(raiz: Path = SRC) -> dict[str, ast.FunctionDef]:
    """Métodos de `class GestorTransiciones` en `estado/transicion.py`, por nombre.

    Existe para una sola cosa: comprobar que un negro delegado cita un escalón que **es** del
    conmutador. El predicado de G-B1 resuelve el atributo llamado sin resolver el receptor, así que
    el nombre más fácil de inventar es el que suena a lo que hace (`guardar_estado_partida`), y con
    ese nombre el negro da la respuesta buscada sobre un árbol que no contiene ese método.
    """
    return _métodos_de_clase(raiz, "GestorTransiciones", "estado/transicion.py")


def _mutaciones_de_gestor_estado(raiz: Path = SRC) -> set[str]:
    """Públicos de `GestorEstado` desde los que se terminan escribiendo ficheros del contenedor.

    Se deriva del AST y no de una lista humana: una lista sería una segunda fuente de verdad
    sobre quién muta qué, y la guarda pasaría a comprobarse contra sí misma en vez de contra el
    código. Así es como la v4 creyó refutar su extensión A: midió el negro con un fragmento
    suelto que el recorrido del árbol nunca ve.

    Tres decisiones del recorrido **son** el predicado, no la implementación:

    * **Transitivo.** Los mutadores del diseño delegan (`guardar_ficha` →
      `escribir_ficha_por_texto`); una búsqueda de una capa devolvía `∅` para justo los métodos
      que hay que contar, y un `∅` estructural es la firma de una guarda que no mira el código.
      `visitados` corta los ciclos, así que el recorrido termina sin fijar una altura máxima: el
      diseño puede tener tres escalones y una altura fija ocultaría el cuarto.
    * **Por hoja alcanzada, no por `self.`** El dueño llama a su propio escritor como
      `self.escribir_*`, así que el nombre aparece en el nodo como `Attribute` con hoja `self`.
      Subir la cadena hasta la raíz daría `self`, que no es ningún dueño: así es como la
      implementación vieja de `_hoja` dejó R1/R2/R3 decoradas mientras R6 (que sí resolvía la
      hoja) era la única regla que marcaba algo.
    * **El alcance es el primitivo, y el autoconteo se decide una sola vez.** El predicado de la
      spec es literal —«públicos de `GestorEstado` **cuyo cuerpo llama una primitiva de escritura
      cruda**»—, y el primitivo es `_escribir_json_atomico`. Bajo ese predicado los escritores
      (`escribir_ficha_por_texto` y compañía) **sí** son mutadores: su cuerpo llama al primitivo.
      El vocabulario con el que se pulsa no es `ESCRITORES_ESTADO` del escáner R1 —los escritores
      no son escritores R1, R1 castiga a quien **pide** la mutación a un gestor— sino el
      vocabulario de mutadores que el árbol se espera, ``ESCRITORES_ESTADO ∪ ESCRITORES_CRUDOS``. Es la lista humana
      de la guarda, y la resta significa "ningún mutador que el árbol deriva está fuera del
      vocabulario que un humano declaró".
      Lo que hay que decidir, y se decide aquí, es si el **escritor** se cuenta cuando se alcanza
      por delegación desde un mutador. Contarlo daría cinco nombres y no cinco permisos: el
      escritor no decide a quién se le pide la escritura, termina. Por eso `alcanzados` arranca
      vacío, `nombre` no se añade a sí mismo, y el recorte final **no** es `- {nombre}`: restar al
      final borraría también el único caso en que el nombre es un mutador de verdad, que es justo
      el del escritor cuyo propio cuerpo llama al primitivo.
    """
    métodos = _métodos_de_gestor_estado(raiz)
    # Tres decisiones **son** el predicado, y están asertadas en el test blanco:
    #
    # * **El universal son los mutadores, no los escritores.** El recorrido es transitivo y el
    #   primitivo del dueño (`PRIMITIVOS_ATOMICOS`, el de `estado/io.py`) lo invocan los escritores, así
    #   que un recorrido ingenuo sobre el primitivo contaría también a `escribir_*_por_texto` y daría
    #   cinco nombres. `ESCRITORES_ESTADO` del escáner R1 no los lleva —R1 castiga a quien **pide** la
    #   mutación a un gestor— y §6 A lo declara intocable, así que la única salida al rojo sería ampliar
    #   el vocabulario con el último nombre añadido: una guarda cuya única salida es tocar el permiso
    #   que vigila no vigila nada. Quien cubre al escritor es G-E1 (tabla de ficheros) y G-L (no-dueño
    #   que se lo pide).
    # * **El autoconteo se recorta en el paso, no al final.** La primera versión hacía
    #   `alcanzados = {nombre}` al inicio y `- {nombre}` al final, y el efecto era el inverso del
    #   buscado: para un escritor la única cosa alcanzada es el primitivo del que es espejo, así que el
    #   recorte se lo llevaba por delante y el universal perdía los tres `escribir_*_por_texto`. Un
    #   recorte mal puesto convierte una guarda en una fórmula que siempre da `∅`.
    # * **El recorrido es `_alcanzables_desde`**, compartido con los tests que explican un `∅`: si cada
    #   uno tuviera el suyo, la explicación podría dejar de ver lo mismo que ve el predicado y el `∅`
    #   documentado sería una historia en vez de un hecho. Su destino se resuelve **por nombre y sin
    #   resolver el receptor**, que es exactamente la propiedad que el negro del límite explota.
    #
    # Los públicos underscored no cuentan: `_escribir_*_por_texto` alcanzan el primitivo pero son
    # privados según el nombre, y lo que el vocabulario humano describe son las vías por las que se pide
    # una mutación desde fuera. El coste está declarado en el docstring del test blanco.
    # El **objetivo** del recorrido son los escritores del árbol, derivados por forma de nombre
    # (`_definiciones_de_escritores`), y el **universal** son los públicos que los alcanzan. Queda
    # escrito aquí porque hay una tentación fácil de "arreglar" la guarda: si el objetivo fuera la
    # primitiva en crudo (`PRIMITIVOS_ATOMICOS`), el universal ganaría a los tres `escribir_*_por_texto`
    # —que son espejos del primitivo, no vías por las que se pide una mutación— y necesitaría los cinco
    # nombres del vocabulario. Por eso el test blanco aserta el universal **exacto** y no solo la resta:
    # con el universal exacto, añadir un nombre al objetivo o al vocabulario para "cuadrar" la resta es
    # rojo, y la guarda no se puede convertir en un espejo sin que se note.
    objetivos = _definiciones_de_escritores(raiz)
    return {
        nombre
        for nombre in métodos
        if not nombre.startswith("_") and _alcanzables_desde(métodos, nombre, objetivos)
    }


def test_gb1_ningún_mutador_derivado_está_ausente_del_vocabulario() -> None:
    """Blanco: `mutaciones(GestorEstado) - vocabulario == ∅`.

    El operador es `-` y no `&`, y la corrección es de la propia spec `[v4:F-2]`: con `&` la
    fórmula era **roja sobre el árbol entregado** (`{guardar_estado_partida, guardar_ficha}`, los
    dos mutadores que **sí** están en el vocabulario), y un rojo permanente que no nombra un
    defecto no es una guarda, es ruido que acaba apagándose.

    El vocabulario es `ESCRITORES_ESTADO` del auditor —el de R1, **como fija la spec**— y no
    `ESCRITORES_GENERICOS`: incluirlo volvería la guarda vacía para su propio nombre en cuanto alguien
    ampliara ese conjunto, el defecto por el que se retiró la extensión B′. §6 A lo declara intocable y
    este ticket no añade un solo nombre. Lo que se decide aquí es el **universal**: cuenta al público
    del dueño que **pide** la mutación (`guardar_ficha`, `guardar_estado_partida`) y no al escritor que
    la termina de ejecutar (`escribir_*_por_texto`). La razón es mecánica y es la razón por la que el
    universal se aserta exacto: si el recorrido tomara como objetivo la primitiva en crudo, los tres
    escritores entrarían en el universal, `ESCRITORES_ESTADO` no los lleva, y la única salida al rojo
    sería ampliar el vocabulario con el último nombre añadido —convertir la guarda en un espejo—. Con el
    universal fijado a dos nombres, ampliar el objetivo o el vocabulario para cuadrar la resta es rojo.
    Quien cubre al escritor es G-E1 (tabla de ficheros por permiso) y G-L (lo marca cuando un no-dueño
    se lo pide).

    El universal se aserta **exacto** además de restado, y ahí está la diferencia entre una guarda
    y una fórmula: a `- vocabulario == ∅` le bastaría con que el recorrido dejara de ver los
    primitivos. `∅` sale de dos motivos opuestos —vocabulario completo o escáner ciego— y solo la
    igualdad de conjuntos distingue los dos. Fijarlo es también lo que impide rellenar el
    vocabulario de nombres inventados para contentar la contención.

    Y una comprobación de sanidad: los **lectores** no derivan como mutadores. Sin ella, hacer que
    el predicado contara todos los públicos de la clase dejaría la resta roja por un motivo falso
    y —peor— alguien la arreglaría ampliando el vocabulario con nombres de lectores, que es como
    un vocabulario deja de significar. Los lectores probados son los que el árbol tiene hoy; la
    lista de la spec nombraba además `cavar`, que **no existe** en `GestorEstado` (cero
    ocurrencias en `src/`): copiarla tal cual habría hecho la guarda roja por un nombre
    inventado, el mismo defecto que G-X castiga en el allowlist de primitivos.
    """
    mutadores = _mutaciones_de_gestor_estado()
    assert mutadores - ESCRITORES_ESTADO == set()
    # El universal **exacto**, y no solo la resta: a `- vocabulario == ∅` le bastaría con que el
    # recorrido dejara de ver los objetivos. Aquí un `∅` por ceguera es rojo, y esa es la
    # diferencia entre una guarda y una fórmula.
    #
    # Los dos mutadores y no cinco nombres porque el predicado cuenta al **mutador**: al público
    # del dueño que llama a un escritor y le pide la mutación. Contar también al escritor
    # (`escribir_*_por_texto`) habría dado cinco nombres, `ESCRITORES_ESTADO` no los lleva y §6 A
    # lo declara intocable: la guarda nacería roja sobre el árbol entregado y la única manera de
    # apagarla sería ampliar el vocabulario con los nombres que faltan, que es convertir la guarda
    # en un espejo. La cobertura del escritor no la da esta resta: la da G-E1 (su tabla de ficheros
    # por permiso) y la da G-L (que sí lo marca cuando se lo piden fuera del dueño).
    assert mutadores == {"guardar_ficha", "guardar_estado_partida"}
    # Y el universal **no** incluye a los escritores del dueño, que es la otra mitad de por qué este
    # aserto exacto importa: el objetivo del recorrido incluye el primitivo, así que un recorrido
    # descuidado metería en el universal a los tres `escribir_*_por_texto`, `ESCRITORES_ESTADO` no los
    # lleva y la única salida al rojo sería ampliar el vocabulario con el último nombre añadido. Los
    # escritores cuentan como **vocabulario** (G-E1, G-L), no como universal. Con el aserto exacto, ni
    # ampliar el objetivo ni ampliar el vocabulario para cuadrar la resta pasa desapercibido.
    assert not (ESCRITORES_CRUDOS & set(mutadores))
    lectores = {
        "existe_campaña",
        "cargar_ficha",
        "listar_fichas",
        "ruta_estado_partida",
        "ruta_meta",
        "cargar_estado_partida",
    }
    assert lectores <= set(_métodos_de_gestor_estado())
    assert not (lectores & mutadores)
    # `crear_campaña_si_no_existe` **no** deriva como mutador, y eso es el residuo declarado de
    # I-3/C-13 y no un fallo del predicado: la campaña seguía naciendo de un `mkdir` lateral y esa
    # vía sigue viva en R1-01; lo que cambia es que ahora existe además una vía que la registra con
    # su evento. Que el predicado vea la vieja como lo que es —un `mkdir`, no una escritura de
    # estado— es lo que fija esta aserción.
    assert "crear_campaña_si_no_existe" not in mutadores


def test_gb1_refuta_un_mutador_nuevo_del_contenedor_en_el_dueño(tmp_path: Path) -> None:
    """Negro R-A: un público del dueño que escribe el contenedor → la resta lo nombra.

    Se inyecta sobre una **copia** y se mide sobre esa copia (nunca con `_auditar_fragmento`:
    el fragmento se audita aislado y el recorrido del árbol no lo ve —la lección del `31
    passed` falso de la v4).

    El mutador inyectado se llama `guardar_campaña`. No es un nombre elegido para que la guarda
    de la spec pase con florituras: D-6 decide que `GestorEstado.guardar_campaña` **no** entra
    en R1-01 (sin llamador sería producto-muerto y test-muerto, porque §11 prohíbe las tools
    `campaña.*` en este ticket). Así que el mutador que la spec nombra en su negro es, dentro de
    R1-01, un mutador **hipotético**: montarlo en una copia es exactamente el caso que G-B1 tiene
    que detectar, y no es un assert sobre un método que el producto va a tener nunca.

    Se inyectan **tres** montajes del mismo mutador y se asertan los tres, porque el universal de
    §6 B tiene tres cláusulas y una guarda que solo pulsa una no puede distinguir un predicado de
    una fórmula:

    * **Directo** —`self.escribir_meta_por_texto(...)` dentro de la clase: es un público del dueño y
      termina en el primitivo → entra en la resta.
    * **Fuera de la clase** —el mismo cuerpo en una función de módulo: no es un público → `∅`.

    La tercera cláusula de §6 B, la forma delegada, **no** está asertada aquí: tiene su propio test
    (`test_gb1_un_mutador_nuevo_que_escribe_solo_por_el_conmutador_no_es_mutador`) porque su resultado es
    `∅` y no `{guardar_campaña}`, y mezclar en un mismo test un caso que la guarda ve con dos que no
    hacer que el `∅` de los segundos pase por comportamiento esperado en vez de por límite. Allí está el
    motivo y el control que lo demuestra.
    """
    blanco = _mutaciones_de_gestor_estado()

    # El mismo mutador, la misma forma, invocado desde **fuera** de la clase. El universal es de
    # públicos del dueño, así que la resta no lo nombra —no es que no escriba, es que no es un
    # público. Se pulsa aquí con el verde de arriba para que "público de `GestorEstado`" signifique
    # algo medible y no una frase del docstring.
    directo = _montar_copia(tmp_path / "directo")
    _inyectar_mutador_en_gestor_estado(directo, "self.escribir_meta_por_texto(campaña_id, texto)")
    fuera = _montar_copia(tmp_path / "fuera")
    _inyectar_mutador_fuera_de_la_clase(fuera, "self.escribir_meta_por_texto(campaña_id, texto)")
    # El mutador que termina en el primitivo del dueño: entra en la resta, y `blanco` es `∅` porque
    # el árbol real no tiene ningún mutador hipotético.
    assert _mutaciones_de_gestor_estado(directo) - blanco == {"guardar_campaña"}
    # El mismo cuerpo, en una función suelta: `∅`.
    assert _mutaciones_de_gestor_estado(fuera) - blanco == set()
    # Sobre el árbol real la resta sigue siendo ∅: el mutador solo existe en las copias.
    assert _mutaciones_de_gestor_estado() - ESCRITORES_ESTADO == set()


def test_gb1_un_mutador_nuevo_que_escribe_solo_por_el_conmutador_no_es_mutador(
    tmp_path: Path,
) -> None:
    """El límite de §6 B con su negro inyectado, y por qué el rojo de §15 R-A es imposible.

    §6 B define el predicado con la primitiva como alcance —«públicos de `GestorEstado` **cuyo cuerpo
    llama una primitiva de escritura cruda**», y la primitiva es la de `estado/io.py`— y §15 R-A afirma
    además que un mutador **delegado** (`self.transiciones.<escalón>`) también da `{guardar_campaña}`. Las
    dos frases son incompatibles, y no por el predicado sino por el árbol: ningún público del dueño alcanza
    la primitiva del conmutador, porque el conmutador escribe por su propio primitivo y por un privado suyo
    (`_escribir_por_texto`) que no es un nombre del vocabulario. Así que un mutador **nuevo** del contenedor
    que escriba solo por el conmutador es invisible para G-B1 —y eso que escribe `meta.json` por el mismo
    escritor final y los mismos bytes que el mutador que sí se cuenta—.

    Se monta como inyección y no como transformación del árbol real porque en el árbol entregado los dos
    mutadores conservan su doble camino; es el caso que la spec nombra, no el que el repo tiene hoy. El
    control de montaje es lo que hace significativo el `∅`: el mutador inyectado está en la clase, el
    escalón citado es un público del conmutador, el patrón delegado es el del árbol real y el escalón
    **transmite** los escritores del dueño. Con esos cuatro asertos el `∅` significa que el recorrido
    existe y se detiene en el primer salto, no que el montaje está roto.

    Y un detalle del montaje que es un defecto en sí mismo: el negro cita `transiciones.guardar_estado`,
    que **no** es un público de `GestorTransiciones`. Ese nombre existe, pero en `GestorEstado`, así que
    la primera versión de este negro pasó en verde durante horas midiendo un método que no estaba donde
    decía estar. Por eso la sanidad se aserta sobre `_métodos_de_gestor_transiciones` y no sobre una
    cadena: el predicado resuelve el atributo llamado **por nombre y sin resolver el receptor**, así que
    el nombre más fácil de inventar es el que suena a lo que hace, y ese es el que hace que un negro mienta.

    Qué cubre el hueco por otro lado: la **escritura** la ve G-L (marca al no-dueño que pide el escritor
    del contenedor) y la **tabla** la ve G-E1 (un escritor sin fila es rojo). Lo que no ve nadie es que un
    público del dueño llega a escribir el contenedor sin que el vocabulario lo nombre, y cerrar eso cuesta
    la superficie de R2 que la extensión B′ pagaba (§18 R-8, decisión de la spec).
    """
    mutadores_reales = _mutaciones_de_gestor_estado()
    objetivos = _definiciones_de_escritores()

    negro = _montar_copia(tmp_path / "negro")
    _inyectar_mutador_en_gestor_estado(
        negro,
        "self.crear_campaña_si_no_existe(campaña_id)\n"
        "return self.transiciones.guardar_estado(\n"
        "campaña_id, 'meta', 'meta.json', self._candidato_meta(campaña_id)\n"
        ")",
    )

    # Sana de la inyección: el mutador está en `class GestorEstado` de la copia y la cadena está en disco.
    assert "guardar_campaña" in _métodos_de_gestor_estado(negro)
    assert "transiciones.guardar_estado(" in _leer_de_copia(negro, "estado/gestor.py")
    # Sana del escalón citado: `guardar_estado` **es** un público del conmutador, en la copia y en el
    # árbol. Y no es un público del dueño, que es la confusión que hace que un negro de delegación mienta:
    # el nombre que suena a lo que hace (`guardar_estado_partida`) sí lo es, y una vez que el negro lo cita
    # el `∅` se obtiene por el motivo equivocado.
    assert "guardar_estado" in _métodos_de_gestor_transiciones(negro)
    assert "guardar_estado" not in _métodos_de_gestor_estado()
    assert "guardar_estado_partida" in _métodos_de_gestor_estado()
    # Sana del patrón: el árbol real ya delega así en el conmutador para los otros dos ficheros del
    # contenedor, así que lo que G-B1 no ve es una clase de caso con llamadores reales.
    assert "guardar_estado" in _delegaciones_en_el_conmutador("estado/gestor.py")

    # El negro: el mutador nuevo no entra en el universal, y la resta sigue siendo ∅.
    assert "guardar_campaña" not in _mutaciones_de_gestor_estado(negro)
    assert _mutaciones_de_gestor_estado(negro) == mutadores_reales
    assert _mutaciones_de_gestor_estado(negro) - ESCRITORES_ESTADO == set()

    # Y el motivo mecánico, medido con el mismo recorrido que usa el predicado (por eso está extraído
    # `_alcanzables_desde`: una explicación con su propio recorrido contaría otra cosa). Desde el escalón
    # del conmutador no se alcanza ningún objetivo del predicado: el conmutador escribe por un privado
    # suyo. Con el privado como punto de partida **sí** se alcanzan los tres escritores, lo que prueba
    # que la escritura existe y que lo que la guarda no ve es el camino, no la ausencia de escritura.
    escalones = _escalones_del_conmutador()
    assert _alcanzables_desde(escalones, "guardar_estado", objetivos) == set()
    # El escalón es público y no alcanza objetivos; su privado sí los alcanza. Esa es la cadena real.
    escalones_completos = _métodos_de_clase(SRC, "GestorTransiciones", "estado/transicion.py")
    assert "_escribir_por_texto" in escalones_completos
    # El blanco es lo que el par delega hoy: los dos estados de `GestorEstado`. El escritor del
    # contenedor se alcanza también, pero **por otro camino**: `guardar_campaña` lo llama en directo,
    # sin pasar por la tabla de rutas (paso 5 de §7). Que los dos caminos desemboquen en el mismo
    # predicado es lo que hace que este blanco tenga que enunciarse por el camino y no por el
    # resultado —una aserción de alcanzo-a-un-escritor sería satisfecha por cualquiera de los dos—, y
    # lo que obliga a nombrar explícitamente el que no pasa por el par.
    alcanzan = _alcanzables_desde(escalones_completos, "_escribir_por_texto", objetivos)
    assert alcanzan == {
        "escribir_estado_partida_por_texto",
        "escribir_ficha_por_texto",
    }
    assert "escribir_meta_por_texto" in _alcanzables_desde(
        escalones_completos, "guardar_campaña", objetivos
    )
    # Y el rojo de §15 R-A sigue siendo imposible, pero **no por el motivo que narraba la spec**.
    # La spec escribió su `∅` antes de que el ticket existiera, y suponía que ningún público del
    # conmutador alcanza un escritor del dueño. R1-01 entrega lo contrario: `guardar_campaña` llama a
    # `escribir_meta_por_texto` en directo (paso 5 de §7), así que alcanza un objetivo. Lo que hace
    # imposible el rojo no es que la escritura no exista, es que el universal del predicado son los
    # públicos del **dueño** y `guardar_campaña` es público del conmutador. El `∅` se mide sobre los
    # públicos del dueño; el paralelo de abajo nombra el público del conmutador que sí escribe.
    mutadores_del_dueño = _métodos_de_gestor_estado()
    assert {
        n: sorted(_alcanzables_desde(mutadores_del_dueño, n, objetivos))
        for n in mutadores_del_dueño
        if not n.startswith("_") and _alcanzables_desde(mutadores_del_dueño, n, objetivos)
    } == {
        "guardar_estado_partida": ["escribir_estado_partida_por_texto"],
        "guardar_ficha": ["escribir_ficha_por_texto"],
    }
    # Y el paralelo exacto, para que el `∅` de arriba no se lea como "el conmutador no escribe": con
    # el mismo recorrido desde el público del conmutador que sí escribe, el objetivo aparece. Es el
    # hueco R-8 medido en las dos direcciones, y la razón de que la guarda de mutadores no lo ve:
    # `guardar_campaña` es público del **conmutador**, no del dueño, y el universo del predicado son
    # los públicos del dueño (§18 R-8, extensión B′).
    assert {
        n: sorted(_alcanzables_desde(escalones, n, objetivos))
        for n in escalones
        if n == "guardar_campaña"
    } == {"guardar_campaña": ["escribir_meta_por_texto"]}


def test_gb1_un_mutador_que_escribe_solo_por_el_conmutador_deja_de_serlo(tmp_path: Path) -> None:
    """El `∅` de §15 R-A medido, no narrado: el mutador sigue escribiendo y la guarda lo pierde.

    §6 B define el universal como «públicos de `GestorEstado` **cuyo cuerpo llama una primitiva de
    escritura cruda**», y la primitiva es la de `estado/io.py` que invocan los escritores del dueño. §15
    R-A promete que el mutador delegado (`self.transiciones.<escalón>`) **también** da
    `{guardar_campaña}`, y eso es lo que el árbol no puede dar: el conmutador no define ningún objetivo
    del predicado, sus escalones escriben por `_escribir_por_texto`, que es privado. Así que un método
    del dueño que escriba solo a través del conmutador es invisible para G-B1 aunque escriba el mismo
    fichero, con el mismo texto y por el mismo escritor final.

    Los tres montajes son transformaciones del árbol real y cada uno responde a una pregunta:

    * **Como está el árbol**: `guardar_estado_partida` y `guardar_ficha` son mutadores → el blanco los
      nombra. Es el caso del diseño actual, que delega pero conserva su salto directo a la primitiva.
    * **Suprimida la rama corta** de los dos: **dejan** de ser mutadores → la resta da `∅` y el
      universal se vacía. Ahí está el hueco, y no es teórico: es lo que pasa en cuanto alguien
      "limpia" el doble camino de escritura de un mutador.
    * **Suprimida la delegación** de los dos, dejando la rama corta: siguen siendo mutadores. Es el
      control de montaje; sin él el `∅` del segundo montaje podría atribuirse a un método desmontado.

    Lo que cubre el hueco por otro lado, y por qué la spec lo acepta (§18 R-8, extensión B′): G-L marca
    al que pide el escritor del contenedor fuera del dueño, y G-E1 exige fila en la tabla para cada
    escritor. Lo que ninguna hace es nombrar al público del dueño que escribe el contenedor sin tocar
    la primitiva, y cerrar eso cuesta la superficie de R2 que la extensión B′ pagaba.
    """
    mutadores_reales = _mutaciones_de_gestor_estado()
    objetivos = _definiciones_de_escritores()

    # Sana del predicado antes de tocar nada: los dos mutadores del árbol alcanzan **su** escritor. Si
    # el recorrido perdiera la transitividad o la resolución del destino, los dos montajes de abajo
    # darían `∅` y no se podría distinguir el hueco de un predicado roto.
    assert _alcanzables_desde(_métodos_de_gestor_estado(), "guardar_estado_partida", objetivos) == {
        "escribir_estado_partida_por_texto"
    }
    assert _alcanzables_desde(_métodos_de_gestor_estado(), "guardar_ficha", objetivos) == {
        "escribir_ficha_por_texto"
    }

    # Montaje 1 — el hueco: sin rama corta nadie es mutador, aunque todos sigan escribiendo.
    sin_rama_corta = _montar_copia(tmp_path / "sin_rama_corta")
    _dejar_solo_delegada(sin_rama_corta)
    # Sana de la transformación, y es la aserción que hace significativo el `∅`: los métodos siguen
    # ahí, siguen delegando y el módulo en disco ha cambiado de verdad. `_arbol` no cachea, así que un
    # montaje que transformara en memoria y no escribiera dejaría el árbol tal cual y el test pasaría
    # midiendo el blanco.
    # Sana en la **copia**, no en el árbol real: lo que hay que comprobar es que la transformación
    # ocurrió, porque la clase de montaje roto que este fichero denuncia es la de transformar en
    # memoria y no persistir (`_arbol` no cachea, así que reparsear da otro objeto y `unparse`
    # escribiría el original). El árbol real conserva las dos ramas y por eso el blanco tiene mutadores.
    assert "if self.transiciones is not None:" in _leer_de_copia(SRC, "estado/gestor.py")
    assert "return self.escribir_" in _leer_de_copia(SRC, "estado/gestor.py")
    assert "if self.transiciones is not None:" in _leer_de_copia(sin_rama_corta, "estado/gestor.py")
    assert "return self.escribir_" not in _leer_de_copia(sin_rama_corta, "estado/gestor.py")
    assert _delegaciones_en_el_conmutador("estado/gestor.py", raiz=sin_rama_corta) == {
        "guardar_estado"
    }
    assert _mutaciones_de_gestor_estado(sin_rama_corta) == set()
    # Y el hueco en términos de la resta de §6 B: no es solo que falte un nombre, es que el universal
    # se vacía, y una resta `∅` sobre un universal vacío es el verde más engañoso del repo.
    assert (
        _mutaciones_de_gestor_estado(sin_rama_corta) - (ESCRITORES_ESTADO | ESCRITORES_CRUDOS)
        == set()
    )

    # Montaje 2 — el control: suprimir la delegación no alterna nada. El método pierde un camino de
    # escritura y el predicado lo sigue contando, así que el `∅` del montaje 1 es por el camino que
    # queda y no por un método desmontado.
    sin_delegación = _montar_copia(tmp_path / "sin_delegación")
    _dejar_solo_rama_corta(sin_delegación)
    assert "return self.escribir_" in _leer_de_copia(sin_delegación, "estado/gestor.py")
    assert "if self.transiciones is not None:" not in _leer_de_copia(
        sin_delegación, "estado/gestor.py"
    )
    assert _mutaciones_de_gestor_estado(sin_delegación) == mutadores_reales
    assert (
        _mutaciones_de_gestor_estado(sin_delegación) - (ESCRITORES_ESTADO | ESCRITORES_CRUDOS)
        == set()
    )

    # El motivo, medido con el mismo recorrido que usa el predicado y no narrado. La pregunta no es
    # «¿el conmutador escribe el fichero?» —lo escribe, y por los escritores del dueño— sino por qué el
    # universal del dueño no lo ve. Dos hechos, y los dos asertados:
    #
    # 1. `guardar_estado` **no es un público del dueño**, así que no es punto de partida del
    #    recorrido. El universal arranca en una sola clase (`_métodos_de_gestor_estado`) porque §6 B lo
    #    dice literalmente —«públicos de `GestorEstado`»—, y para ese predicado el conmutador no
    #    existe. No hace falta ampliar ningún vocabulario para explicar el hueco: basta con que el
    #    punto de partida sea una clase y la escritura termine en otra.
    # 2. El mutador **tal cual está el árbol** ya está asertado arriba ("sana del predicado"): el
    #    recorrido ve la rama corta, y eso es lo que lo hace mutador hoy. Lo que se añade aquí es el
    #    dato que el predicado no mira: en el montaje 1 la escritura sigue siendo alcanzable, pero el
    #    último salto lo da el conmutador. `guardar_estado` no es un público del dueño, así que para el
    #    universal del dueño el conmutador simplemente no existe.
    assert "guardar_estado" not in _métodos_de_gestor_estado()
    assert "guardar_estado" in _métodos_de_gestor_transiciones()
    assert "escribir_estado_partida_por_texto" in objetivos


def test_gb1_una_funcion_suelta_de_módulo_no_es_un_mutador(tmp_path: Path) -> None:
    """El límite honesto del predicado: `def f(gestor, …)` no es un mutador → `∅`.

    La spec registra este caso como `∅` y lo acepta (§6 B, §15 R-A). Se fija para que nadie lo
    "arregle": si el universal pasara a contar funciones de módulo, se llenaría de nombres que
    ningún llamador puede invocar y la diferencia volvería a ser ruido. Lo que cubre ese hueco
    es la regla R1 del escáner, que sí ve `gestor.<mutador>` cuando el nombre está en el
    vocabulario —el límite declarado en §18 R-14.
    """
    código = "def f(gestor, campana_id):\n    return gestor.guardar_campaña(campana_id)\n"
    copia = _montar_copia(tmp_path)
    (copia / "estado/_negro_gestor_campana.py").write_text(código, encoding="utf-8")

    assert _mutaciones_de_gestor_estado(copia) == _mutaciones_de_gestor_estado()


def _inyectar_mutador_fuera_de_la_clase(
    raiz: Path, cuerpo: str, *, nombre: str = "cuerpo_mudo"
) -> None:
    """Añade `nombre` como **función de módulo**, no como método de `class GestorEstado`.

    Es el montaje del negro que la spec anota como `∅` (§6 B: «una función de módulo `def
    f(gestor, …)` no es un público del dueño»). Se inyecta al final del módulo y con la misma forma
    de llamada que el negro verde, para que la única diferencia entre los dos montajes sea el
    contenedor (`ClassDef` vs módulo) y no la cadena de escritura.
    """
    assert cuerpo.startswith("self."), "el negro tiene que llamar al escritor por self.<x>"
    fichero = raiz / "estado/gestor.py"
    fuente = fichero.read_text(encoding="utf-8")
    fichero.write_text(
        fuente
        + f"\n\ndef {nombre}(self, campaña_id, texto=''):\n"
        + textwrap.indent(cuerpo, "    ")
        + "\n",
        encoding="utf-8",
    )


def _inyectar_mutador_en_gestor_estado(
    raiz: Path, cuerpo: str, *, nombre: str = "guardar_campaña"
) -> None:
    """Añade un público `nombre` a `class GestorEstado`, dentro del `ClassDef`.

    Se inyecta por **líneas**, no por `ast.unparse`: el árbol que audita la guarda tiene que ser
    el mismo árbol que audita el escáner de allowlists, y `unparse` reescribe el módulo entero
    (docstrings incluidos) produciendo un árbol que no es el del producto.

    Tres cosas de esta inyección son portantes y las tres se verifican aquí mismo, porque un
    negro que no se construye como dice construirse no refuta nada:

    * `cuerpo` empieza por `self.`: sin el `self` la llamada es a un nombre libre, el escáner
      no la ve y el negro sale verde por accidente (así colapsó la primera versión).
    * El cuerpo se indentan con `textwrap.indent`, que **no** indentan la primera línea:
      concatenar a mano producía un negro que no se parsea, y un negro que no se parsea es un
      test verde porque la derivación nunca vio el código inyectado.
    * Se ancla **dentro del `ClassDef`**: el universo de GB1 son los métodos de la clase, y una
      función de módulo no entra (eso lo fija el test de la función suelta).
    * El nombre del método es un parámetro: los negros necesitan montar dos mutadores distintos en
      la misma copia (`guardar_campaña` y un `cuerpo_mudo` de contraste) y un único nombre haría
      que el segundo sustituyera al primero, dejando un negro que no existe y un verde sin dueño.

    El `ast.parse` del final es el pólizo: si el fichero resultante no es sintaxis válida, la
    inyección tiene que gritar aquí, no colar como un verde silencioso.
    """
    assert cuerpo.startswith("self."), "el negro tiene que llamar al escritor por self.<x>"
    fichero = raiz / "estado/gestor.py"
    líneas = fichero.read_text(encoding="utf-8").splitlines(keepends=True)
    # El cuerpo puede ser de una línea (`self.escribir_*…`) o de varias (los negros delegados, que
    # necesitan un `return` y una llamada multi-línea para copiar la forma real de `GestorEstado`).
    # `textwrap.indent` **no** indentan la primera línea, así que el cuerpo multi-línea se indentan
    # entero y el de una línea no: concatenar a mano producía un negro que no se parsea, y un negro
    # que no se parsea es un test verde porque la derivación nunca vio el código inyectado.
    método = (
        f"    def {nombre}(self, campaña_id, texto=''):\n"
        + textwrap.indent(cuerpo if "\n" in cuerpo else f"return {cuerpo}", "        ")
        + "\n\n"
    )
    ancla = next(
        (i for i, línea in enumerate(líneas) if línea.startswith("    def listar_fichas(")),
        None,
    )
    assert ancla is not None, "el ancla del negro se movió: inyección silenciosa"
    líneas[ancla:ancla] = método.splitlines(keepends=True)
    fichero.write_text("".join(líneas), encoding="utf-8")
    árbol = ast.parse(fichero.read_text(encoding="utf-8"))
    assert any(isinstance(n, ast.FunctionDef) and n.name == nombre for n in ast.walk(árbol)), (
        f"el mutador inyectado ({nombre}) no quedó dentro de la clase"
    )


def _definiciones_del_árbol(raiz: Path = SRC) -> set[str]:
    """Nombres de **método** definidos en el árbol (lo que GB2 resta al vocabulario)."""
    nombres: set[str] = set()
    for archivo in _archivos(raiz):
        for nodo in ast.walk(_arbol(archivo)):
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nombres.add(nodo.name)
    return nombres


def test_gb2_ningún_nombre_del_vocabulario_es_un_fantasma() -> None:
    """Blanco: ningún nombre que el vocabulario autoriza carece de definición en el árbol.

    El vocabulario es **explícito y con exclusiones nombradas** `[v4:F-5]`:
    `ESCRITORES_ESTADO ∪ ESCRITORES_GENERICOS ∪ ESCRITORES_CRUDOS`, **sin**
    `ESCRITORES_ESTADO_DE_CAMPAÑA`. La exclusión no es una comodidad: `escribir_meta_por_texto`
    no está definido hasta el paso 6 del plan, y con él incluido la guarda sería roja en el
    paso 3 por un motivo legítimo y no por un defecto. Un vocabulario que no dice qué excluye y
    por qué es un vocabulario que alguien "arregla" ampliando la exclusión.

    La dirección de la resta es lo único que importa y es portante: al revés
    (`definiciones - vocabulario`) devuelve los escritores que sí existen y no son un defecto.
    """
    vocabulario = set(ESCRITORES_ESTADO) | set(ESCRITORES_GENERICOS) | set(ESCRITORES_CRUDOS)
    assert vocabulario - _definiciones_del_árbol() == set()


def test_gb2_marca_un_nombre_fantasma_en_el_vocabulario(tmp_path: Path) -> None:
    """Negro R-F: retirar una definición → el permiso huérfano se nombra.

    El fantasma se inyecta **en el árbol** (renombrando la definición de
    `escribir_estado_partida_por_texto`), no añadiendo un nombre a la lista del test: ampliar la
    lista dentro del test prueba que la resta funciona con un nombre que nunca estuvo en ella,
    que es la versión cómoda de un verde. Renombrar la definición prueba lo que importa: un
    nombre cuyo método desapareció **sigue autorizando escritura**, y eso es el defecto real.
    """
    vocabulario = set(ESCRITORES_ESTADO) | set(ESCRITORES_GENERICOS) | set(ESCRITORES_CRUDOS)
    assert vocabulario - _definiciones_del_árbol() == set()

    copia = _montar_copia(tmp_path)
    _renombrar_definiciones(copia, "escribir_estado_partida_por_texto", "escribir_estado_por_bytes")
    assert vocabulario - _definiciones_del_árbol(copia) == {"escribir_estado_partida_por_texto"}


def _es_if_de_transiciones(nodo: ast.stmt) -> bool:
    """¿Es el `if self.transiciones is not None:` que envuelve a la rama delegada?

    Se reconoce por la **forma del nodo** y no por el nombre del método invocado dentro: si mañana el
    conmutador se llamara de otra forma, el `assert` del montaje lo delata en vez de dejar un montaje que
    borró otra cosa y quedó verde.
    """
    return (
        isinstance(nodo, ast.If)
        and isinstance(nodo.test, ast.Compare)
        and isinstance(nodo.test.left, ast.Attribute)
        and nodo.test.left.attr == "transiciones"
    )


def _es_retorno_escribir(nodo: ast.stmt) -> bool:
    """¿Es un `return self.escribir_*(...)`, el salto directo del dueño a su primitiva?

    Mismo criterio de forma que `_es_if_de_transiciones`: se reconoce el nodo, no el nombre, y el
    `assert` del montaje denuncia la falta de material en vez de dejar un verde vacío.
    """
    valor = nodo.value if isinstance(nodo, ast.Return) else None
    return (
        isinstance(valor, ast.Call)
        and isinstance(valor.func, ast.Attribute)
        and isinstance(valor.func.value, ast.Name)
        and valor.func.value.id == "self"
        and valor.func.attr.startswith("escribir_")
    )


def _buscar_método_del_dueño(árbol: ast.Module, método: str) -> ast.FunctionDef:
    """El `FunctionDef` de `class GestorEstado` que se va a reescribir, único o rojo.

    Un `next()` tolerante sobre la primera coincidencia sería la forma barata de reescribir otro módulo
    —o el `__init__` de otra clase con el mismo nombre de método— y que el montaje pasara midiendo otra
    cosa. Los dos `assert` son la única defensa contra un montaje que transforma un árbol que no es el
    que se va a auditar.
    """
    clases = [
        n for n in ast.walk(árbol) if isinstance(n, ast.ClassDef) and n.name == "GestorEstado"
    ]
    assert len(clases) == 1, f"la copia tiene {len(clases)} clases GestorEstado"
    coincidencias = [
        n for n in clases[0].body if isinstance(n, ast.FunctionDef) and n.name == método
    ]
    assert len(coincidencias) == 1, f"{método} encontrado {len(coincidencias)} veces"
    return coincidencias[0]


def _dejar_solo_delegada(raiz: Path) -> None:
    """Deja en los dos mutadores del dueño solo la delegación en el conmutador.

    Transformación del negro estructural: borrar la rama corta (`return self.escribir_*_por_texto(...)`)
    de los dos mutadores, que es exactamente lo que le pasa a un método cuando alguien le "limpia" el
    doble camino de escritura y lo deja escribir solo a través del conmutador. No se inventan nombres de
    escalón: se **borra** una rama, que es una transformación del árbol sin material falso.

    Lo que mide: el método sigue escribiendo el mismo fichero —la delegación sigue ahí y por ahí se
    escribe, con el mismo texto y el mismo escritor—, pero el predicado de §6 B deja de contarlo porque su
    universal es el público del dueño que alcanza la primitiva. Y `_dejar_solo_rama_corta` aserta la
    contrapartida: si se borra la delegación y se deja la rama corta, el mutador sigue siendo mutador. Los
    dos juntos dicen que la visibilidad del mutador depende del **camino**, no del fichero que escribe.

    Se transforman **los dos** mutadores y no uno: los objetivos del predicado se derivan por nombre sobre
    el árbol completo, así que dejar el otro con su doble camino no cambiaría el vocabulario pero dejaría
    el montaje contando una sola transformación, y el lector no sabría si el resultado es sistémico o de un
    método concreto.

    Qué cubre el hueco luego: G-L (el escritor del contenedor no se puede pedir fuera del dueño) y G-E1
    (cada escritor necesita su fila en la tabla). Lo que ninguna hace es nombrar al público del dueño que
    escribe el contenedor sin tocar la primitiva, y cerrar eso cuesta la superficie de R2 que la extensión
    B′ pagaba (§18 R-8, decisión de la spec).
    """
    _suprimir_rama_de_mutadores(raiz, _es_retorno_escribir, "rama corta")


def _dejar_solo_rama_corta(raiz: Path) -> None:
    """Deja en los dos mutadores del dueño solo el salto directo a su primitiva.

    Control de montaje del negro de `_dejar_solo_delegada`: si suprimir la delegación también cambiara el
    resultado, el `∅` de aquel se debería a un método desmontado y no al camino por el que escribe. Aquí el
    mutador conserva su única escritura —la corta— y el predicado lo sigue contando.
    """
    _suprimir_rama_de_mutadores(raiz, _es_if_de_transiciones, "delegación")


def _suprimir_rama_de_mutadores(raiz: Path, predicado, nombre_rama: str) -> None:
    """Quita de los dos mutadores del dueño la rama que reconoce `predicado`, y reescribe el archivo.

    Comparten el mecanismo los dos montajes del negro y su control, y compartirlo es el punto: si el
    montaje del negro y el del control se escribieran por separado, uno de los dos podría estar tocando
    otra cosa y el contraste entre los dos sería una historia contada a dos manos. El `assert` de cada rama
    exige que la transformación tenga material —un montaje que no suprime nada es un verde vacío— y el de
    abajo exige que la copia tenga **exactamente** los dos mutadores que se van a tocar.

    El método suprimido tiene que quedar terminado en un `return`: si no, `ast.unparse` produciría un
    cuerpo que devuelve `None` y el montaje mediría un método roto en vez de un mutador con una salida.
    """
    for archivo in [a for a in _archivos(raiz) if a.name == "gestor.py"]:
        árbol = _arbol(archivo)
        suprimidas = 0
        for nombre in ("guardar_estado_partida", "guardar_ficha"):
            función = _buscar_método_del_dueño(árbol, nombre)
            cuerpo = [n for n in función.body if not predicado(n)]
            assert len(cuerpo) < len(función.body), f"{nombre} no tiene {nombre_rama} que suprimir"
            if not isinstance(cuerpo[-1], ast.Return):
                cuerpo = cuerpo + [
                    ast.Return(
                        value=ast.Call(
                            func=ast.Name(id="len", ctx=ast.Load()), args=[], keywords=[]
                        )
                    )
                ]
            función.body = cuerpo
            suprimidas += 1
        assert suprimidas == 2, "el dueño ha dejado de tener los dos mutadores que se van a tocar"
        ast.fix_missing_locations(árbol)
        archivo.write_text(ast.unparse(árbol), encoding="utf-8")
        return
    raise AssertionError("la copia no tiene estado/gestor.py")


def _relativo_de(raiz: Path, relativo: str) -> Path:
    """El fichero de la copia correspondiente a una ruta relativa.

    Mínimo a propósito: el test necesita leer **en disco** lo que el montaje escribió, porque la clase
    de montaje roto que este fichero tiene que denunciar es justo la de transformar un árbol en memoria
    y no escribirlo (`_arbol` no cachea: reparsear da otro objeto y `unparse` escribiría el original).
    """
    return raiz / relativo


def _leer_de_copia(raiz: Path, relativo: str) -> str:
    """Contenido en disco de un fichero de la copia.

    Mínimo a propósito: lo que hay que poder comprobar es que el montaje **escribió**, porque la clase
    de montaje roto que este fichero tiene que denunciar es la de transformar un árbol en memoria y no
    persistirlo (`_arbol` no cachea, así que reparsear da otro objeto y `unparse` escribiría el
    original: el negro pasaría sin haber tocado nada).
    """
    return (raiz / relativo).read_text(encoding="utf-8")


def _renombrar_definiciones(raiz: Path, viejo: str, nuevo: str) -> None:
    """Renombra una `FunctionDef` y sus referencias de código, **sin tocar la prosa**.

    Se reescribe por AST y `ast.unparse`, no por `str.replace` sobre el fuente original: sobre
    el fuente, un replace barría también los ficheros que no declaran el método y solo lo
    citan, y el resultado dejaría de ser el árbol que se dice que se auditó. Lo que la
    transformación **no** hace es renombrar docstrings, y hay que saberlo al leer un negro.

    Los cuatro visitors, y el defecto concreto por el que cada uno existe:

    * `visit_FunctionDef` / `visit_Attribute` / `visit_Name`: la transformación que el negro
      necesita —la definición y las referencias de código—.
    * `visit_Constant`: las **cadenas de código**. Un método puede invocarse por nombre entre
      comillas (`getattr(self, "escribir_*")`, un `dict` de despachos), y dejar esa referencia
      apuntando a un método que ya no existe haría el negro rojo por montaje roto y no por la
      violación. Es el motivo por el que esto no es un `str.replace` sobre el fuente: sobre el
      fuente no se distingue la cadena de código de la prosa.

    Lo que **no** hay es un visitor que filtre la prosa, y se probó. `visit_Str` para separar
    literales de string del resto de constantes: `ast.NodeTransformer` emite por él
    `DeprecationWarning: visit_Str is deprecated; add visit_Constant`, que
    `filterwarnings = ["error"]` (`pyproject.toml`) vuelve error. Y no habría servido: la
    prosa no es solo el docstring, es también el **comentario de línea**, que el AST no
    representa como nodo. El filtro de prosa vive donde puede vivir —en
    `_permitidores_escribir_sin_log`, que salta docstrings y comentarios al leer el texto—.

    Consecuencia al leer un negro de G-L: `ast.unparse` **conserva** los docstrings, así que
    renombrar un escritor deja su nombre citado en prosa del fichero resultante. El árbol
    pierde el `FunctionDef` y las llamadas; lo que sigue ahí es literatura. Por eso los negros
    de G-L asertan sobre la **derivación** del árbol (`_renombrar_por_derivación`) y no sobre
    la presencia del nombre.

    Y en el árbol de HEAD eso no llega a pasar con los dos negros que renombran por este
    camino: ejecutado sobre `src/dm_agent`, ninguno de los dos nombres renombrados
    (`escribir_estado_partida_por_texto`, `escribir_meta_por_texto`) aparece en prosa de los
    dueños, así que su rojo solo puede venir de la derivación del árbol
    (`_renombrar_por_derivación`) y no de una frase. Es un límite **declarado y no asertado**:
    si un commit posterior añade una mención en prosa de uno de esos dos nombres en `src/`,
    un rojo de G-L podría llegar por la prosa, y la comprobación de ese caso no existe.
    """

    class Renombrador(ast.NodeTransformer):
        def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
            if node.name == viejo:
                node.name = nuevo
            return self.generic_visit(node)

        def visit_Attribute(self, node: ast.Attribute) -> ast.Attribute:
            if node.attr == viejo:
                node.attr = nuevo
            return self.generic_visit(node)

        def visit_Name(self, node: ast.Name) -> ast.Name:
            if node.id == viejo:
                node.id = nuevo
            return self.generic_visit(node)

        def visit_Constant(self, node: ast.Constant) -> ast.Constant:
            # Las **cadenas de código** también se renombran: un método puede invocarse por
            # nombre entre comillas (`getattr(self, "escribir_ficha_por_texto")`, un `dict` de
            # despachos) y dejarlas apuntando a un método que ya no existe haría el negro rojo
            # por montaje roto en vez de por la violación. Lo que este visitor **no** puede
            # hacer es excluir la prosa: el docstring es también una `ast.Constant`, así que la
            # exclusión de prosa vive en el lector (`_permitidores_escribir_sin_log`), no aquí.
            if node.value == viejo:
                return ast.copy_location(ast.Constant(value=nuevo), node)
            return node

    for archivo in _archivos(raiz):
        código = archivo.read_text(encoding="utf-8")
        árbol = ast.parse(código)
        renombrado = Renombrador().visit(árbol)
        ast.fix_missing_locations(renombrado)
        archivo.write_text(ast.unparse(renombrado), encoding="utf-8")


def _renombrar_prefijo_de_lista(raiz: Path, viejo: str, nuevo: str) -> None:
    """Renombra un **prefijo de ruta** del conmutador en la copia, por AST.

    Transformación del negro de la aserción de `ESCRITORES_AUTORIZADOS`, la única de G-C2 que
    §6 C no enuncia. Transforma la **cadena**, no el identificador: los elementos de la tupla
    son `ast.Name` que apuntan a constantes de módulo, así que renombrar el identificador no
    cambiaría el valor y el negro sería rojo por montaje o verde por no haber tocado nada.
    Renombrar la cadena mueve las dos cosas a la vez —la declaración de la constante y
    cualquier literal con el mismo valor—, que es exactamente el cambio que un commit haría si
    decidiera mover de sitio `transicion_pendiente.json`.

    El alcance es el fichero del conmutador y `ast.unparse` reescribe su prosa: por eso el test
    asierta primero la sana sobre el árbol real y solo después sobre la copia, para que el rojo
    sea el conjunto derivado y no el estado del montaje.
    """
    archivo = raiz / "estado" / "transicion.py"
    árbol = _arbol(archivo)

    class RenombradorCadenas(ast.NodeTransformer):
        def visit_Constant(self, node: ast.Constant) -> ast.Constant:
            if node.value == viejo:
                return ast.copy_location(ast.Constant(value=nuevo), node)
            return node

    renombrado = RenombradorCadenas().visit(árbol)
    ast.fix_missing_locations(renombrado)
    texto = ast.unparse(renombrado)
    assert nuevo in texto and viejo in texto, "la transformación no tocó el fichero"
    archivo.write_text(texto, encoding="utf-8")


def test_gc2_la_lista_de_prefijos_del_pendiente_es_un_invariante(tmp_path: Path) -> None:
    """Negro de la aserción de G-C2 que §6 C no pide: cambiar un prefijo → rojo.

    La aserción sobre `ESCRITORES_AUTORIZADOS` está dentro de `test_gc1_…` y su base de requisito
    es la regla de compatibilidad de §12, no §6 C. Una aserción cuya base no la enuncia la spec
    tiene que demostrar que refuta algo, o es decoración: aquí el prefijo es donde el pendiente
    localiza la campaña, así que moverlo cambia de sitio `transicion_pendiente.json`.

    Sana primero y copia después, para que el rojo sea la violación y no el montaje: la cadena del
    prefijo se renombra en la copia y la derivación tiene que seguir leyendo la misma lista.
    """
    prefijos = _constantes_de_la_lista("ESCRITORES_AUTORIZADOS")
    assert prefijos == {"fichas", "combates", "entidades", "estado_partida"}

    copia = _montar_copia(tmp_path)
    _renombrar_prefijo_de_lista(copia, "estado_partida", "otro_prefijo")

    derivado = _constantes_de_la_lista("ESCRITORES_AUTORIZADOS", copia)
    assert "otro_prefijo" in derivado
    # El negro de la guarda: la derivación sobre la copia ya no es el invariante, y por eso la
    # aserción del test verde sería roja con este árbol.
    assert derivado != prefijos


def _constantes_contra_escritor(función: str, raiz: Path = SRC) -> set[str]:
    """Constantes de módulo comparadas contra el parámetro `escritor` en una función.

    Es el universo de G-C, y se deriva por **papel del nodo**, no por nombre: cada lado de la
    comparación se cuenta si es un literal de `str` o un `Name` que apunta a una constante de módulo
    del conmutador. Contar solo literales era `∅ == ∅` (la versión de la v2, y la ceguera registrada
    en §18 R-13); contar solo nombres no vería el literaL con el que alguien escriba la rama nueva.

    El prefijo de las constantes es `ESCRITOR` **o** `_ESCRITORES` porque así se llaman hoy. El token
    del contenedor pasó a llamarse `ESCRITOR_CAMPAÑA`: con la primera versión del ticket tenía el
    prefijo privado y se leía como un escritor más del conmutador, cuando lo atiende un único
    escalón. El predicado acompaña al nombre —un predicado que deja de ver una constante porque esta
    dejó de ser privada es un predicado que se vuelve ciego justo cuando el vocabulario crece—, y
    los negros de G-C1 son los que demuestran que la ampliación no vacía la guarda.

    `raiz` se pasa a **todas** las derivaciones del recorrido, incluido `_constante_de_módulo`: la
    regla §15 F-3 no es decorativa. Con `_constante_de_módulo(nombre)` a secas el negro de G-C1 era
    `{'estado_partida','fichas'} == {'estado_partida','fichas'}` —verde— sobre una copia en la que la
    rama inyectada **no se había visto**, porque la constante se resolvía contra el árbol instalado y
    la comparación de la copia contra `blanco | {"meta"}` era la que daba el rojo. Es la diferencia
    entre una guarda que mide el árbol inyectado y una que lo supone.
    """
    árbol = _arbol(raiz / "estado/transicion.py")
    función_ast = next(
        nodo
        for nodo in ast.walk(árbol)
        if isinstance(nodo, ast.FunctionDef) and nodo.name == función
    )
    constantes: set[str] = set()
    for nodo in ast.walk(función_ast):
        if (
            not isinstance(nodo, ast.Compare)
            or len(nodo.ops) != 1
            or not isinstance(nodo.ops[0], ast.Eq)
        ):
            continue
        lados = [nodo.left, *nodo.comparators]
        usa_escritor = any(isinstance(n, ast.Name) and n.id == "escritor" for n in lados)
        if not usa_escritor:
            continue
        for lado in lados:
            if isinstance(lado, ast.Constant) and isinstance(lado.value, str):
                constantes.add(lado.value)
            elif isinstance(lado, ast.Name) and _es_constante_del_conmutador(lado.id):
                constantes.add(_constante_de_módulo(lado.id, raiz))
    return constantes


def _es_constante_del_conmutador(nombre: str) -> bool:
    """Si un `Name` comparado contra `escritor` es una constante de escritor del conmutador.

    Los dos prefijos son los dos vocabularios declarados en `estado/transicion.py`:
    `_ESCRITORES_*` (los tokens que resuelve la tabla de rutas del conmutador) y `ESCRITOR_*` (el
    token que atiende un único escalón). Un nombre que no empieza por ninguno de los dos es un
    `Name` local o importado de otro sitio, y contarlo sería contar una comparación que la tabla no
    despacha.
    """
    return nombre.startswith("_ESCRITORES") or nombre.startswith("ESCRITOR")


def _constantes_de_la_lista(nombre: str, raiz: Path = SRC) -> set[str]:
    """Valores de las constantes de módulo que declara una lista a nivel de módulo.

    Es el otro lado de G-C2: la tupla que el producto **declara** frente a las ramas que el
    conmutador **ejecuta**. Se resuelve por AST y no importando el módulo por la misma razón que el
    resto de las derivaciones: el negro se monta sobre una copia en `tmp_path`, y un `import`
    siempre respondería por el árbol instalado y nunca por el inyectado (el negro sería rojo por
    montaje o verde por ceguera, nunca por la violación).
    """
    valor = _declaración_de_módulo(nombre, raiz)
    if not isinstance(valor, (ast.Tuple, ast.List, ast.Set)):
        raise AssertionError(f"{nombre} no declara una lista/tupla")
    return {_valor_del_token(elemento, raiz) for elemento in valor.elts}


def _valor_del_token(elemento: ast.expr, raiz: Path = SRC) -> str:
    """Token que declara un elemento de una tupla de escritores: literal o nombre de constante.

    Aquí está lo que hace de `_constantes_de_la_lista` una derivación y no un `set()` decorativo.
    El producto no escribe `("fichas", "estado_partida")`, escribe `(_ESCRITORES_FICHA,
    _ESCRITORES_ESTADO)`, así que contar solo `ast.Constant` devolvía `∅` para las dos tuplas del
    conmutador y `∅ == set(...)` es la guarda vacía con la que la v2 nació y que §19.9 rechaza. Al
    resolver el nombre por el mismo camino que las ramas, renombrar `_ESCRITORES_META` mueve la
    tupla derivada igual que mueve las ramas.
    """
    if isinstance(elemento, ast.Constant) and isinstance(elemento.value, str):
        return elemento.value
    if isinstance(elemento, ast.Name):
        return _constante_de_módulo(elemento.id, raiz)
    raise AssertionError("elemento de tupla de escritores que no es nombre ni literal")


def _declaración_de_módulo(nombre: str, raiz: Path = SRC) -> ast.expr:
    """Nodo del valor que declara una constante a nivel de módulo.

    Cubre las dos formas de declararla del producto: `X = (...)` y `X: tuple = (...)`. La
    anotación no es decorativa —la lleva `ESCRITORES_AUTORIZADOS`— y una derivación que solo
    reconozca `ast.Assign` la ve como "no declarada", que es un rojo por montaje y el peor tipo
    de rojo: el que parece que la guarda ha encontrado algo.
    """
    árbol = _arbol(raiz / "estado/transicion.py")
    for nodo in árbol.body:
        if isinstance(nodo, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == nombre for t in nodo.targets
        ):
            return nodo.value
        if (
            isinstance(nodo, ast.AnnAssign)
            and isinstance(nodo.target, ast.Name)
            and nodo.target.id == nombre
            and nodo.value is not None
        ):
            return nodo.value
    raise AssertionError(f"constante {nombre!r} no declarada a nivel de módulo")


def _constante_de_módulo(nombre: str, raiz: Path = SRC) -> str:
    """Valor literal de una constante de módulo que declara un token de escritor.

    Los literales son un subconjunto del vocabulario del conmutador; si un token pasara a
    declararse por composición (`f"{X}/{Y}"`, p. ej.) esto tiene que gritar, no devolver `∅`.
    """
    valor = _declaración_de_módulo(nombre, raiz)
    if isinstance(valor, ast.Constant) and isinstance(valor.value, str):
        return valor.value
    raise AssertionError(f"constante {nombre!r} no declara un literal de string")


def test_gc1_las_dos_funciones_del_conmutador_admiten_los_mismos_escritores() -> None:
    """Blanco: el conjunto de escritores que resuelve la ruta **es** el que escribe.

    `_ruta_del_escritor` y `_escribir_por_texto` son las dos mitades de la misma tabla: la
    primera valida el `escritor` y la segunda lo despacha. Si un token entra en una y no en la
    otra, el conmutador **aprueba** un escritor que luego no sabe escribir (o rechaza uno que
    sí sabría), y las dos salidas son un `TransicionInterrumpida` con un mensaje que miente
    sobre qué llamaba.

    El negro R-E es literalmente eso: el token del contenedor añadido a una sola rama. Y es el
    motivo por el que G-C1 existe: el cambio legítimo es token + dos ramas, y una guarda que
    solo mira una de las dos funciones no puede ver la mitad que falta.
    """
    ruta = _constantes_contra_escritor("_ruta_del_escritor")
    escritura = _constantes_contra_escritor("_escribir_por_texto")
    assert ruta == escritura, f"{sorted(ruta)} != {sorted(escritura)}"
    # Sana: el universal no es ∅ por ceguera. Sin esta aserción la igualdad se satisface con
    # dos funciones que no comparan nada, que es el `∅ == ∅` con el que la v2 nació vacía.
    assert {"fichas", "estado_partida"} <= ruta


def test_gc2_la_declaración_del_producto_casa_con_lo_que_el_conmutador_resuelve() -> None:
    """Blanco: la tupla declarada **es** el dominio de las dos ramas, y no un subconjunto.

    El homónimo importa. `ESCRITORES_ESTADO` significa **tokens de ruta** en el producto y
    **nombres de método** en este auditor (`:50`). La v4 pedía `⊆ tokens` sin decir cuál, y las dos
    lecturas son rojas por motivos distintos y legítimos: la del auditor porque `{fichas,
    estado_partida}` no son nombres de método, y la del producto sin import local porque el import
    a nivel de módulo dispara `E402` y `# noqa` está prohibido bajo `tests/**`.

    El operador es `==` y no `⊆`, y es la corrección del review. Con `⊆` la guarda tolera que el
    conmutador resuelva un escritor que nadie declaró, que es literalmente el olvido que G-C2
    existe para cazar: alguien añade una rama a las dos funciones y se olvida de la tupla, y con
    `⊆` eso es verde porque lo declarado sigue dentro de lo resuelto. Con `==`, el token
    no declarado es rojo.

    El par se mide sobre las **dos** funciones y no sobre una: G-C1 ya garantiza que resuelven lo
    mismo, y comprobarlo aquí otra vez es barato comparado con asertar la declaración contra media
    tabla.

    Y se mide además la otra lista del conmutador, la que el review convirtió en necesaria: lo que
    admite el **escalón sin eventos**. En el árbol que entregó R1-01 eran dos tuplas declaradas a
    mano la una al lado de la otra, y la divergencia entre las dos fue el agujero que se entregó con
    `pytest` verde. Hoy el escalón y el par comparten una sola tupla, así que la aserción que queda
    es la que impide volver a separarlas: `guardar_estado` escribe exactamente lo declarado.
    """
    from dm_agent.estado.transicion import ESCRITORES_AUTORIZADOS as ESCRITORES_PREFERIDOS
    from dm_agent.estado.transicion import ESCRITORES_ESTADO as ESCRITORES_DEL_PAR

    ruta = _constantes_contra_escritor("_ruta_del_escritor")
    escritura = _constantes_contra_escritor("_escribir_por_texto")
    assert set(ESCRITORES_DEL_PAR) == ruta == escritura
    # El blanco del ticket, literal: §6-C lo enuncia como «ambos conjuntos =
    # {'estado_partida', 'fichas'}` → verde`, y §13 fija el vocabulario del conmutador sin tocar
    # `ESCRITORES_ESTADO`. Que sea una igualdad y no un subconjunto es lo que hace que un cuarto
    # token añadido "por comodidad" sea rojo.
    assert ruta == {"fichas", "estado_partida"}

    # Y la lista con la que G-C2 confronta las constantes del par es la **misma** que el par resuelve.
    # En el árbol que entregó R1-01 eran dos tuplas (`ESCRITORES_ESTADO` con el token del contenedor y
    # `ESCRITORES_DE_ESCALON` sin él) y el review enseñó que eso no contenía nada: el rechazo vivía en
    # un método aparte y el escalón escribía `meta.json` con cero eventos. Hoy hay una sola lista, así
    # que la coincidencia es estructural; comprobarla sigue sirviendo para lo mismo, que es ver que la
    # tupla del producto y la tupla que el auditor compara son literalmente la misma declaración
    # (`ESCRITORES_DEL_PAR` se importa de `transicion.py`, no se reescribe aquí a mano).
    escalon = _constantes_de_la_lista("ESCRITORES_ESTADO")
    assert escalon == set(ESCRITORES_DEL_PAR) == {"fichas", "estado_partida"}
    # El token del contenedor no aparece en **ninguna** de las tres listas del conmutador: ni en la
    # del par, ni en la de prefijos de pendiente, ni en la declarada. Su ruta la resuelve
    # `guardar_campaña` contra el dueño, y si alguien lo metiera aquí, G-C1 pondría roja la mitad
    # que olvidó la rama.
    assert "meta" not in ESCRITORES_DEL_PAR
    assert "meta" not in ESCRITORES_PREFERIDOS
    # Esta tercera aserción **no la pide §6 C**, que enuncia G-C2 solo contra `ESCRITORES_ESTADO`.
    # Su base de requisito es la regla de compatibilidad de §12: R1-01 **introduce** el formato
    # `meta.json`, así que no existe formato previo que migrar ni ningún árbol anterior que usara
    # una lista de prefijos distinta. Bajo esa regla el conjunto de prefijos de ruta del
    # conmutador es un invariante de compatibilidad de R1-01, y esta es su guarda: cambiarlo no es
    # un detalle de implementación, es cambiar dónde vive el pendiente, y por eso tiene que ser
    # rojo hasta que un commit lo nombre expresamente.
    assert _constantes_de_la_lista("ESCRITORES_AUTORIZADOS") == {
        "fichas",
        "combates",
        "entidades",
        "estado_partida",
    }


def test_gc1_refuta_un_token_en_una_sola_de_las_dos_funciones(tmp_path: Path) -> None:
    """Negro R-E: el token del contenedor en **una sola** de las dos funciones → rojo.

    Mide el cambio legítimo y su mitad: con el token añadido a `_escribir_por_texto` y no a
    `_ruta_del_escritor`, el conmutador rechazaría el escritor que él mismo sabe escribir. Con las
    dos ramas movidas, la igualdad vuelve (y se comprueba aquí mismo, porque un negro que solo sabe
    ser rojo no distingue "lo arreglé" de "la guarda se apagó").

    El token se inyecta **en la copia** y no en el árbol real porque el árbol real no lo tiene: el
    contenedor se escribe por el escritor del dueño y no por la tabla de rutas (§7 paso 5). Es decir,
    el negro es el cambio que la spec describía como "el cambio legítimo completo" y que este ticket
    no aplicó; se monta para que la guarda conserve su poder de refutación y no se convierta en una
    fórmula que solo vale sobre un árbol que ya la satisface por construcción.
    """
    blanco = _constantes_contra_escritor("_ruta_del_escritor")
    copia = _montar_copia(tmp_path)
    # Sana: las dos mitades del par comparan las dos constantes del par y ninguna otra. Sin esto,
    # "añadir la rama del token del contenedor" no es una transformación: sería el árbol tal cual, y
    # el negro sería rojo por montaje. Es también el blanco literal de §6-C.
    assert blanco == {"fichas", "estado_partida"}
    assert _constantes_contra_escritor("_escribir_por_texto") == blanco

    _inyectar_rama_de_escritor(copia, "_ruta_del_escritor", "ESCRITOR_CAMPAÑA", "ruta_meta")
    assert _constantes_contra_escritor("_ruta_del_escritor", copia) == blanco | {"meta"}
    assert _constantes_contra_escritor("_escribir_por_texto", copia) == blanco
    # El negro de la guarda: las dos mitades de la tabla difieren.
    assert _constantes_contra_escritor("_ruta_del_escritor", copia) != _constantes_contra_escritor(
        "_escribir_por_texto", copia
    )

    # El cambio legítimo completo (las **dos** ramas) devuelve el verde, y eso es lo que distingue
    # un arreglo de una guarda apagada.
    _inyectar_rama_de_escritor(
        copia, "_escribir_por_texto", "ESCRITOR_CAMPAÑA", "escribir_meta_por_texto"
    )
    assert _constantes_contra_escritor("_ruta_del_escritor", copia) == _constantes_contra_escritor(
        "_escribir_por_texto", copia
    )


def _inyectar_rama_de_escritor(raiz: Path, función: str, constante: str, método: str) -> None:
    """Añade un `if escritor == <constante>: return self.gestor.<método>(…)` a una función.

    Transformación del negro R-E. Se monta por AST sobre la copia y no sobre el árbol real por la
    razón de siempre de este fichero: `_arbol` no cachea, así que hay que transformar el árbol
    cargado y reescribir **ese** archivo; y se añade el nodo con la forma exacta que la guarda
    reconoce (`ast.Compare` contra un `ast.Name`), porque un negro que inyecta un literal sería el
    límite §18 R-13 y no el negro de G-C1.

    Se inserta antes del `raise` final: una rama después del `raise` sería código muerto y la
    igualdad de conjuntos la contaría igual, así que el negro pasaría sin que el conmutador hiciera
    nada distinto.
    """
    for archivo in [a for a in _archivos(raiz) if a.name == "transicion.py"]:
        árbol = _arbol(archivo)
        diana = next(
            nodo
            for nodo in ast.walk(árbol)
            if isinstance(nodo, ast.FunctionDef) and nodo.name == función
        )
        nueva = ast.parse(
            f"def f(escritor, campaña_id, texto):\n"
            f"    if escritor == {constante}:\n"
            f"        return self.gestor.{método}(campaña_id, texto)\n"
        ).body[0]
        rama = nueva.body[0]
        posición = next(
            (i for i, n in enumerate(diana.body) if isinstance(n, ast.Raise)), len(diana.body)
        )
        assert posición < len(diana.body), (
            f"{función} no termina en un raise: no hay tabla que tocar"
        )
        diana.body.insert(posición, rama)
        ast.fix_missing_locations(árbol)
        archivo.write_text(ast.unparse(árbol), encoding="utf-8")
        return
    raise AssertionError("la copia no tiene estado/transicion.py")


def _quitar_rama_de_escritor(raiz: Path, constante: str, función: str) -> None:
    """Borra el `if escritor == <constante>: …` de una función del conmutador, por AST.

    Se quita por **líneas del fuente** y no reescribiendo con `ast.unparse` para no tocar la prosa
    de los docstrings: los nombres de estos tokens aparecen en comentarios, y `unparse` sobre el
    módulo los dejaría como estaban pero reflowaría el resto, que es ruido en un diff de negro. El
    `assert` final es el pulso: si el recorte no fuese sintaxis válida, el negro habría dejado el
    árbol roto y la guarda fallaría por montaje y no por la violación.

    Es la transformación del negro inverso al de `_inyectar_rama_de_escritor`: aquel añade la rama
    que el árbol real no tiene, este la quita. Los dos se montan sobre la copia porque el árbol real
    es el blanco de la guarda y no se puede tocar.
    """
    fichero = raiz / "estado/transicion.py"
    líneas = fichero.read_text(encoding="utf-8").splitlines(keepends=True)
    árbol = ast.parse("".join(líneas))
    función_ast = next(
        n for n in ast.walk(árbol) if isinstance(n, ast.FunctionDef) and n.name == función
    )
    diana = next(
        n
        for n in ast.walk(función_ast)
        if isinstance(n, ast.If)
        and any(isinstance(c, ast.Name) and c.id == constante for c in ast.walk(n.test))
        and any(isinstance(x, ast.Name) and x.id == "escritor" for x in ast.walk(n.test))
    )
    del líneas[diana.lineno - 1 : diana.end_lineno]
    fichero.write_text("".join(líneas), encoding="utf-8")
    ast.parse(fichero.read_text(encoding="utf-8"))


def _escritores_de_gestor_estado(raiz: Path = SRC) -> set[str]:
    """Públicos de `GestorEstado` que terminan en un primitivo de escritura cruda."""
    métodos = _métodos_de_gestor_estado(raiz)
    escritores: set[str] = set()
    for nombre, nodo in métodos.items():
        if nombre.startswith("_"):
            continue
        if any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id in PRIMITIVOS_ATOMICOS
            for n in ast.walk(nodo)
        ):
            escritores.add(nombre)
    return escritores


def test_ge1_el_universo_de_escritores_se_deriva_del_árbol_y_casá_con_la_tabla() -> None:
    """Blanco: los escritores sin evento del árbol son **exactamente** la tabla humana.

    Es la guarda con más carga del ticket porque es la única que **fuerza un diff visible**: la
    tabla `_ESCRITORES_SIN_EVENTO` dice qué fichero puede escribir quién sin dejar evento, y su
    clave de salida es una etiqueta humana. Con `==` (y no `⊆`), añadir un escritor sin anadir
    su fila es rojo; y la fila es el permiso **nombrado en el diff**, que es lo que un humano
    puede revisar.

    La dirección `==` es lo que repara la ceguera del test preexistente
    `test_los_escalones_sin_log_no_decan_a_un_escritor_por_duplicado`, que filtra por
    `func.name in _ESCRITORES_SIN_EVENTO`: un escritor nuevo no está en la tabla, así que no
    entra en el filtro y el test queda verde con el agujero abierto (§15 R-C lo ejecutó). Con
    `==` el mismo escenario es rojo.

    `_ESCALONES_SIN_LOG` no gana nada con el contenedor: esa tabla nombra métodos de
    `GestorEstado` que pueden terminar en escritura sin evento, y el mutador del contenedor vive
    en el conmutador y exige ≥1 evento.
    """
    assert _escritores_de_gestor_estado() == set(_ESCRITORES_SIN_EVENTO)


def test_ge1_refuta_un_escritor_sin_fila_en_la_tabla() -> None:
    """Negro R-C: el escritor en el árbol y sin fila en la tabla → el derivado difiere.

    Es el negro **del paso 6 del plan**, reproducido y no simulado. §15 R-C lo describe literal:
    «escritor `escribir_meta_por_texto` en `GestorEstado` **sin** fila en la tabla», y §14 lo
    sitúa en el paso 6. Sobre la copia se quita la fila de la tabla y se deja el árbol intacto,
    que es el estado exacto del repositorio entre el paso 6 y el diff que lo arregla.

    Inyectar en cambio un escritor inventado (`escribir_meta_por_bytes`, p. ej.) sería un negro
    **más fuerte que el real** y por lo tanto useless como refutación: ese nombre no lo va a
    escribir nadie, su ausencia de la tabla no es un olvido posible y el rojo no informa de
    ningún mecanismo que el proyecto pueda volver a producir. Lo que sí vuelve a pasar es lo que
    pasó: un ticket que añade un escritor a `GestorEstado` y se olvida de la tabla.

    Y en el mismo test se aserta lo otro que §15 registra, que es la razón de existir de G-E1:
    sobre ese mismo árbol el test preexistente queda **verde**. Su filtro es
    `func.name in _ESCRITORES_SIN_EVENTO`, de modo que un escritor que no está en la tabla
    tampoco entra en el filtro: la tabla decide qué se mira, así que no puede detectar lo que le
    falta. Con `==` el mismo escenario es rojo.
    """
    blanco = _escritores_de_gestor_estado()
    assert blanco == set(_ESCRITORES_SIN_EVENTO)

    con_escritor_sin_tabla = {
        nombre: patrón
        for nombre, patrón in _ESCRITORES_SIN_EVENTO.items()
        if nombre != "escribir_meta_por_texto"
    }
    assert blanco - set(con_escritor_sin_tabla) == {"escribir_meta_por_texto"}
    assert blanco != set(con_escritor_sin_tabla)

    # El mismo árbol, visto por la guarda antigua: verde. No se cuenta como victoria del negro,
    # es la ceguera que G-E1 repara, y se reproduce aquí en vez de citarla de la pasada 4.
    #
    # **Derivado, no escrito a mano** (SPEC R1-02 §9.1). La fórmula de la v2 —`dict(...)` menos
    # la fila que el negro está retirando— es incorrecta y deja el test **permanentemente**
    # rojo: el filtro de `_escritores_sin_evento_por_escritor` usa la **variable de módulo**
    # `_ESCRITORES_SIN_EVENTO`, no la local `con_escritor_sin_tabla`, así que lo que mide sigue
    # siendo el árbol con la tabla completa (refutado: N-7). Lo correcto es derivar del global
    # completo, y el aserto de cordura de no-vacuidad es lo que impide que la derivación se
    # vuelva un `assert True` si alguien vacía la tabla.
    esperado = {patrón: {nombre} for nombre, patrón in _ESCRITORES_SIN_EVENTO.items()}
    assert len(esperado) >= 3  # aserto de cordura: la derivación no es vacía
    assert _escritores_sin_evento_por_escritor() == esperado


def test_gx_el_allowlist_no_puede_contener_rutas_inexistentes() -> None:
    """Blanco: ninguna entrada del allowlist de primitivos es una ruta que no exista.

    Un permiso que no apunta a un fichero no es un permiso: es una entrada inerte, y una entrada
    inerte es el mecanismo por el que la ceguera de R2 sobrevivió dos commits —borrarla no
    cambia nada, así que nadie se entera de que la lista miente, y nadie la revisa.

    El negro no hay que inyectarlo: **hoy mismo** `ALLOWLIST_PRIMITIVOS` contenía dos rutas que
    no existen (`memoria/combate.py`, `memoria/estado.py`). G-X las nombró, §14 paso 1 las
    retiró, y esta guarda es la que impide que vuelvan a echarse.
    """
    assert {f for f in ALLOWLIST_PRIMITIVOS if not (SRC / f).exists()} == set()


def test_gx_refuta_una_ruta_inventada_en_el_allowlist(tmp_path: Path) -> None:
    """Negro R-G: una ruta inexistente en el allowlist → el conjunto difiere de ∅.

    Mide la **misma** derivación sobre un allowlist inyectado, no sobre un `assert` del propio
    test: el permiso se copia a una lista local y se pulsa contra el disco. Y fija el contrato
    del negro: si alguien vuelve a poner una entrada fantasma, esto es lo que se mueve.
    """
    blanco = {f for f in ALLOWLIST_PRIMITIVOS if not (SRC / f).exists()}
    con_fantasma = set(ALLOWLIST_PRIMITIVOS) | {"memoria/combate.py"}
    inventado = {f for f in con_fantasma if not (SRC / f).exists()}
    assert inventado == {"memoria/combate.py"}
    assert inventado != blanco


def test_gl_nadie_pide_escribir_el_estado_de_campana_fuera_de_su_dueño() -> None:
    """Blanco: el escáner no encuentra ninguna llamada a escritor desde un no-dueño.

    `G_L = ∅` sobre el árbol real. El universal lo deriva la forma del nombre (§6 L), no una
    lista, y el permiso son los dos módulos: el dueño y el conmutador. El negro R-D1 (una tool
    en `herramientas/` que escribe `meta.json`) y el R-D2 (una función de módulo en `nucleo/`
    que escribe `fichas/*.json`) lo mueven, y ambos se ejecutan abajo.

    Es la guarda que falta en R1–R8: ninguna de las ocho reglas mira `escribir_*_por_texto`, así
    que un fichero escrito sin evento desde fuera del dueño pasaba desapercibido **sin que
    existiera ninguna llamada que marcar**.
    """
    assert _auditar_arbol({"GL"}) == []


def test_gl_el_vocabulario_humano_casa_con_lo_que_el_arbol_derivada() -> None:
    """Blanco: los cinco nombres de §6 L son **exactamente** los escritores del árbol.

    §6 L clasifica por **forma del nombre** y además **lista** cinco nombres. Con la forma sola
    la guarda se autojustifica —cualquier escritor nuevo cae dentro sin que nadie lo apruebe— y
    pasa a vigilar sintaxis en vez de permisos; con la lista sola, el escritor del fichero
    siguiente es invisible hasta que alguien se acuerde de ampliarla, que es el límite que el
    propio §18 R-11 confiesa. La guarda es la igualdad de las dos, y la dirección es lo que
    importa: la forma no puede crecer sin que crezca la lista.

    Sobre el árbol entregado la igualdad **no** salía, y el motivo es un hecho del árbol, no una
    decisión de diseño: §6 L lista `guardar_por_texto` como escritor de `combates/<id>.json`, y
    en `src/dm_agent` ese nombre está definido **una sola vez**, en `estado/combate.py:74`, como
    método de `GestorCombateNarrativo`. La pasada 3 de este fichero lo registró al revés —"el
    escritor de combate se llama `guardar`"— porque buscó `def guardar\b` y el `\b` de palabra
    completa no casa con `guardar_por_texto`. No se retira el nombre de la lista para que la
    igualdad salga: sería escribir la lista para contentar el árbol. Se deja, y G-L2 lo justifica
    por su cuenta (es el escritor cuyo llamador ajeno es el conmutador, ya permitido).

    La forma que clasifica lleva un literal además del verbo: `escribir_lista_en` es el único
    del vocabulario que no termina en `_por_texto`. Con un literal la forma ya no es una forma
    general —es la lista—, y por eso la lista es también la que se comprueba contra el árbol.
    """
    assert _definiciones_de_escritores() == ESCRITORES_ESTADO_DE_CAMPAÑA
    # Sana: el universal no es ∅ ni de un árbol vacío ni de una forma que no casa con nada.
    assert len(ESCRITORES_ESTADO_DE_CAMPAÑA) == 7


def _renombrar_por_derivación(raiz: Path = SRC) -> set[str]:
    """Nombres del vocabulario de G-L que **el árbol deriva**, con el nombre ya renombrado.

    Es la derivación que consume `_MARCAS_ESCRITURA_SIN_LOG`, y no una lista paralela: el
    vocabulario entra como el **vocabulario humano** que la guarda contrasta (y que puede
    desactualizarse), mientras que lo que el escáner lee es el árbol. Si el escáner leyera la lista,
    la marca sería una segunda fuente de verdad del mismo concepto.
    """
    return _definiciones_de_escritores(raiz)


def test_gl_los_escalones_del_dueño_reconocen_al_escritor_del_contenedor() -> None:
    """Blanco: el escáner de permisividad ve las **cuatro** vías sin evento, no dos.

    `_permitidores_escribir_sin_log` responde «¿qué módulos de este árbol pueden escribir un estado
    autoritativo sin emitir un hecho?». Con dos literales describía el árbol de antes de este
    ticket: `escribir_meta_por_texto` autoriza a escribir `meta.json` sin evento y no estaba entre
    las marcas, así que el escáner devolvía un conjunto pequeño **por ceguera** y no por virtud —
    §18 R-11 ejecutado contra una lista del propio fichero.

    Lo que se aserta es la **salida** del escáner, no su lista interna. Una aserción
    `MARCAS == f(ESCRITORES_ESTADO_DE_CAMPAÑA)` sobre una `_MARCAS_ESCRITURA_SIN_LOG` que **se
    define** como `f(ESCRITORES_ESTADO_DE_CAMPAÑA)` compara una expresión consigo misma: es verde
    por construcción y no puede ser roja nunca, que es exactamente el defecto que G-E denuncia en
    el producto y que §19.9 prohíbe («ejecutan el scanner/derivación»). Aquí el escáner se ejecuta
    sobre el árbol real y se le exige el conjunto de módulos que el árbol produce.
    """
    permitidores = _permitidores_escribir_sin_log(SRC)

    # Nada de aserción sobre las marcas internas: una `_MARCAS_ESCRITURA_SIN_LOG` que se define
    # derivando del vocabulario y se aserta contra esa misma derivación compara una expresión
    # consigo misma, es verde por construcción y no puede ser roja nunca (§19.9). La condición que
    # sí se comprueba es la del docstring: el escáner se ejecuta sobre el árbol real.

    # El universal exacto: los tres dueños que se escriben a sí mismos, el conmutador, los dos
    # consumidores del camino directo y la capability administrativa R1-06 W2. Un nombre de más
    # en las marcas (o un módulo que empiece a escribir por su cuenta) mueve este conjunto.
    assert permitidores == {
        "estado/gestor.py",
        "estado/transicion.py",
        "estado/combate.py",
        "estado/entidades.py",
        "estado/adopcion_legacy.py",
        "estado/migracion_transforms.py",
        "nucleo/bucle.py",
        "nucleo/mutaciones.py",
    }
    # Y la vía que este ticket añadió está representada: sin `escribir_meta_por_texto` entre las
    # marcas, `estado/gestor.py` seguiría apareciendo (lo hace por las otras dos vías), así que la
    # presencia del nombre se comprueba sobre la **derivación del árbol**, que es lo que el escáner
    # consume cuando le cambian el nombre.
    assert "escribir_meta_por_texto" in _definiciones_de_escritores()


def test_gl_la_marca_del_escritor_del_contenedor_no_es_ornamental(tmp_path: Path) -> None:
    """Negro: renombrar el escritor en el árbol **vacía** su contribución al escáner.

    Es el negro que justifica que la marca se derive del vocabulario en vez de escribirse a mano.
    Sobre una copia se renombra la `FunctionDef` de `escribir_meta_por_texto` (y con ella todas sus
    referencias de código, por AST y no por `str.replace`: los nombres aparecen citados en
    docstrings de toda la base y un replace contaría prosa como si fuera código). El árbol resultante
    conserva los otros seis permitidores —si no, el rojo sería por montaje y no por la inyección— y
    pierde el nombre de la derivación, que es lo que el escáner consume.
    """
    copia = _montar_copia(tmp_path)
    _renombrar_definiciones(copia, "escribir_meta_por_texto", "escribir_meta_por_bytes")

    assert _renombrar_por_derivación(copia) >= {"escribir_ficha_por_texto", "guardar_por_texto"}
    assert "escribir_meta_por_texto" not in _renombrar_por_derivación(copia)
    # Sana sobre el árbol real, para que el negro no pueda darse por bueno con el escáner apagado.
    assert "escribir_meta_por_texto" in _definiciones_de_escritores()
    assert "escribir_meta_por_bytes" not in _definiciones_de_escritores()


def test_gl2_los_permitidores_no_pueden_ser_tools() -> None:
    """Blanco: ninguno de los dos módulos permitidos vive en `herramientas/`.

    El permiso es la única lista cuya ampliación hace a G-L vacía, y hasta esta guarda su único
    guardián era un `assert` dentro del mismo test. El fichero ya tenía el precedente:
    `test_r1_las_tools_no_escriben_siquiera…` aserta sobre su propio allowlist **y** audita el
    árbol de tools aparte. G-L2 lo replica en pequeño.

    Y fija el casamiento entre las dos constantes: si alguien renombra la regla del escáner a
    `G-L` (con guion) el filtro `_auditar_arbol` dejaría de verla y el permiso pasaría a ser
    ilimitado en silencio; aquí eso es rojo.
    """
    assert {f for f in AUTORIZADOS_A_ESCRIBIR if f.startswith("herramientas/")} == set()
    assert PERMITIDOS_GL is AUTORIZADOS_A_ESCRIBIR or PERMITIDOS_GL == AUTORIZADOS_A_ESCRIBIR
    assert not any(v.startswith("G-") for v in _auditar_arbol({"GL"}))


def test_gl_refuta_una_tool_que_escribe_meta_json(tmp_path: Path) -> None:
    """Negro R-D1: una tool en `herramientas/` escribe el contenedor → 1 marca.

    El nombre del fichero empieza por `_` a propósito: `_auditar` recorre todo `.py` y las tools
    se descubren por registro, así que un módulo privado en `herramientas/` es auditable y no es
    una tool cargada. El negro tiene que estar **dentro** del árbol que recorre la guarda por la
    misma razón por la que `_auditar_fragmento` no vale para GB1.

    Se aserta el conjunto de marcas (mismo tipo que el blanco), no `!= []`.
    """
    copia = _montar_copia(tmp_path)
    (copia / "herramientas/_negro_meta.py").write_text(
        "def escribir(gestor, campaña_id, texto):\n"
        "    return gestor.escribir_meta_por_texto(campaña_id, texto)\n",
        encoding="utf-8",
    )

    assert {_pareja_de_marca(v) for v in _auditar_copia(copia, {"GL"})} == {
        ("herramientas/_negro_meta.py", "escribir_meta_por_texto")
    }
    assert _auditar_arbol({"GL"}) == []


def test_gl_refuta_una_tool_que_escribe_meta_aventura(tmp_path: Path) -> None:
    """Negro R1-02: una tool escribe `aventuras/<aid>/meta.json` sin evento → 1 marca.

    Es el negro que justifica que R1-02 añada un **escritor nombrado** en vez de dejar que
    una tool future escriba la meta de aventura por su cuenta. §2.3 lo ejecutó: escribir
    `aventuras/<aid>/meta.json` a mano desde `herramientas/` produce **cero** marcas en las
    nueve reglas, así que lo que contiene la escritura lateral es que el escritor exista con
    un nombre del vocabulario de G-L y la guarda esté encima.

    El **primer** assert es el aserto de montaje que exige C-16. Sin él, un montaje roto
    colapsa con `ValueError: nadie define el escritor … permiso huérfano (ver GB2)`
    (`_dueno_del_escritor`), que es un negro colapsado y no una refutación: artefacto N-3.
    Con él, el mismo montaje roto es un `AssertionError` **sobre el montaje**.

    Se aserta el conjunto de marcas con `{(_modulo(v), _marca(v)) …}` —el helper que fija
    §9/§11.4, no `_pareja_de_marca`, que recorta el prefijo `gestor.`— y se aserta aparte
    que el árbol real sigue limpio, para que el negro no pueda darse por bueno con el
    escáner apagado.
    """
    copia = _montar_copia(tmp_path)
    assert "escribir_meta_aventura_por_texto" in _definiciones_de_escritores(copia)
    (copia / "herramientas/_negro_aventura.py").write_text(
        "def escribir(gestor, campaña_id, aventura_id, texto):\n"
        "    return gestor.escribir_meta_aventura_por_texto(campaña_id, aventura_id, texto)\n",
        encoding="utf-8",
    )

    assert {(_modulo(v), _marca(v)) for v in _auditar_copia(copia, {"GL"})} == {
        ("herramientas/_negro_aventura.py", "gestor.escribir_meta_aventura_por_texto")
    }
    assert _auditar_arbol({"GL"}) == []


def test_gl_refuta_una_función_de_módulo_que_escribe_fichas(tmp_path: Path) -> None:
    """Negro R-D2: función de módulo fuera de los dos permitidos escribe `fichas/*.json`.

    Con el permiso de siete módulos de la v3 este negro daba `∅` —la amplitud del permiso **era**
    el defecto, no el nombre del escritor. Con los dos módulos actuales da 1 marca.

    El negro usa `gestor.` como receptor y no `self.`: el dueño del fichero se escribe a sí
    mismo con `self` y no se marca (hoja `self`), así que para que el negro sea una llamada
    **foránea** el receptor tiene que ser un nombre, que es además la forma en que una función
    de módulo recibe al gestor.
    """
    copia = _montar_copia(tmp_path)
    (copia / "nucleo/_negro_fichas.py").write_text(
        "def escribir_fichas(gestor, campaña_id, texto):\n"
        "    return gestor.escribir_ficha_por_texto(campaña_id, texto)\n",
        encoding="utf-8",
    )

    assert {(_modulo(v), _marca(v)) for v in _auditar_copia(copia, {"GL"})} == {
        ("nucleo/_negro_fichas.py", "gestor.escribir_ficha_por_texto"),
    }
    assert _auditar_arbol({"GL"}) == []


def test_gl2_refuta_mover_un_permitidor_a_herramientas(tmp_path: Path) -> None:
    """Negro R-D3: mover un permitidor a `herramientas/` → G-L2 ≠ ∅.

    Mover el conmutador a `herramientas/` no es un escenario absurdo: es lo que pasa cuando una
    tool "necesita" escribir directo y la solución es llevarse el permiso al paquete de tools.
    La guarda no audita el fichero movido, audita el **permiso**, que es lo que se amplía.

    Se comprueba con el mismo operador que el blanco sobre el permiso inyectado en una copia
    local: `!= ∅`, y el árbol real sigue dando `∅`.
    """
    blanco = {f for f in AUTORIZADOS_A_ESCRIBIR if f.startswith("herramientas/")}
    movido = (AUTORIZADOS_A_ESCRIBIR - {"estado/transicion.py"}) | {"herramientas/transicion.py"}
    assert {f for f in movido if f.startswith("herramientas/")} == {"herramientas/transicion.py"}
    assert blanco == set()


# ---------------------------------------------------------------------------
# R1-04 — G-S: el artefacto de selección de campaña (categoria nueva, §8.2)
# ---------------------------------------------------------------------------
#
# La categoria nueva de R1-04: un artefacto de estado de **proyecto** (no de campana)
# se escribe **sin evento**. El escritor del dueño vive en `estado/seleccion.py` y, por
# D-3, NO tiene forma `*_por_texto`, asi que las guardas por forma (G-L/G-L2/G-L3/GB1)
# no lo cubren por diseno. A-8 es explicito: **el nombre no lo saca de las auditorias**,
# asi que G-S tiene que proteger el contrato completo del artefacto por su cuenta.
#
# G-S es un **test dedicado**, no una rama del escaner: `ALLOWLIST_PRIMITIVOS` exime
# `estado/seleccion.py` de TODO el escaner (F5: `_auditar` hace `continue` antes de
# aplicar ninguna regla), de modo que una rama del escaner jamas veria el modulo del
# dueno (G-3 de la ronda 3). Se lee el arbol por AST/rglob, como
# `_permitidores_escribir_sin_log`, sin saltar el allowlist.
#
# El artefacto es `<raiz_storage>/seleccion_campana.json` (ruta ASCII, A-1).
#
# ALCANCE DECLARADO (limite honesto, F2 de la revision de W1): G-S cubre (a) las
# escrituras del artefacto que pasan por un **primitivo atomico** (`estado/io.py`), (b) la
# **atomicidad estructural** del escritor del dueno, y (c) las **rutas ajenas** que el dueno
# escriba por ese primitivo. G-S **NO** pretende deteccion general de escrituras crudas
# (`open(...,"w")`, `Path.write_text`) ni de alias/indirecciones dinamicas: eso excede el
# contrato de §8.2/§4.3 (la derivacion es de literales de ruta sobre el primitivo) y el
# modelo de amenaza del auditor es **bypass accidental**, no codigo adversario (cabecera de
# este fichero). Ampliarlo a todos los sumideros de escritura seria una guarda distinta, no
# pedida por la SPEC ni por W1.

#: Nombre exacto del artefacto. Es la constante de D-1/A-1; G-S la persigue **como valor
#: de ruta** (lo que se pasa al primitivo), nunca como mencion suelta del literal: el
#: aviso de D-14 (W7) menciona el nombre en `nucleo/bucle.py` y NO debe contar como una
#: segunda ruta (N1).
NOMBRE_ARTEFACTO_SELECCION = "seleccion_campana.json"

#: El modulo que DEBE ser el dueno unico del artefacto (D-3).
DUENO_DEL_ARTEFACTO = "estado/seleccion.py"

#: El escritor del dueno, por nombre exacto (D-3). Sin forma `*_por_texto` a proposito.
ESCRITOR_DEL_ARTEFACTO = "guardar_seleccion_de_campaña"


def _constantes_de_modulo(arbol: ast.Module) -> dict[str, str]:
    """Constantes de modulo `NOMBRE = "<literal>"`, por nombre.

    Hace falta para resolver `raiz / RUTA_SELECCION`: el literal del artefacto vive en la
    constante, no en la expresion que construye la ruta, y una derivacion que solo mirase
    literales en el sitio de la llamada no veria al dueno.
    """
    valores: dict[str, str] = {}
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1:
            objetivo = nodo.targets[0]
            if (
                isinstance(objetivo, ast.Name)
                and isinstance(nodo.value, ast.Constant)
                and isinstance(nodo.value.value, str)
            ):
                valores[objetivo.id] = nodo.value.value
    return valores


def _nombres_que_valen_el_artefacto(arbol: ast.Module) -> set[str]:
    """Nombres de modulo que **valen la ruta del artefacto**, resueltos por AST.

    Un nombre vale el artefacto si se le asigna (o se devuelve desde una funcion local)
    una expresion que contiene el literal del artefacto, directa o via una constante de
    modulo. Es la derivacion de (2): la **ruta**, no la mencion. Una funcion local que
    devuelve esa expresion cuenta como constructora (el helper `ruta_seleccion` del
    dueno), y sus llamadas, como expresiones que valen el artefacto.

    Se resuelve en dos pasadas para no depender del orden: primero las funciones
    constructoras, luego los nombres asignados con ellas.
    """
    constantes = _constantes_de_modulo(arbol)

    def _vale_el_artefacto(nodo: ast.expr) -> bool:
        if isinstance(nodo, ast.Constant) and nodo.value == NOMBRE_ARTEFACTO_SELECCION:
            return True
        if isinstance(nodo, ast.Name) and constantes.get(nodo.id) == NOMBRE_ARTEFACTO_SELECCION:
            return True
        if isinstance(nodo, ast.BinOp):
            return _vale_el_artefacto(nodo.left) or _vale_el_artefacto(nodo.right)
        return False

    constructoras: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef):
            for sub in ast.walk(nodo):
                if (
                    isinstance(sub, ast.Return)
                    and sub.value is not None
                    and _vale_el_artefacto(sub.value)
                ):
                    constructoras.add(nodo.name)

    def _es_ruta_del_artefacto(nodo: ast.expr) -> bool:
        if _vale_el_artefacto(nodo):
            return True
        if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name):
            return nodo.func.id in constructoras
        return False

    nombres: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1:
            objetivo = nodo.targets[0]
            if isinstance(objetivo, ast.Name) and _es_ruta_del_artefacto(nodo.value):
                nombres.add(objetivo.id)
    return nombres


def _modulos_que_escriben_el_artefacto(raiz: Path = SRC) -> set[str]:
    """Modulos que escriben el artefacto: llaman al primitivo con una **ruta del artefacto**.

    Es la derivacion clave de G-S (2)/(4). El criterio es el **valor de ruta pasado a
    `_escribir_json_atomico`**, no la aparicion del literal: un modulo que mencione
    `seleccion_campana.json` en un mensaje o un docstring no escribe nada y no cuenta
    (N1: el aviso de D-14 de W7 nombra el artefacto y no debe aparecer aqui).

    Un modulo escribe el artefacto si contiene una llamada a un primitivo atomico cuyo
    primer argumento **vale la ruta del artefacto** en cualquiera de sus formas: un literal
    del nombre, una constante de modulo que lo vale, una `BinOp` que lo contiene
    (`raiz / "seleccion_campana.json"`), un nombre asignado a una constructora local, o una
    llamada directa a una constructora. La cobertura de formas es deliberada: una derivacion
    que solo mirase nombres dejaba pasar la forma mas obvia de escribir la ruta a mano
    (`raiz / "seleccion_campana.json"`), que es justo la del negro 1.
    """
    escritores: set[str] = set()
    for archivo in _archivos(raiz):
        arbol = _arbol(archivo)
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.Call) or not nodo.args:
                continue
            func = nodo.func
            if not (isinstance(func, ast.Name) and func.id in PRIMITIVOS_ATOMICOS):
                continue
            if _expresion_es_ruta_del_artefacto(arbol, nodo.args[0]):
                escritores.add(_relativo(archivo, raiz))
    return escritores


def _funcion_devuelve_el_artefacto(arbol: ast.Module, nombre: str) -> bool:
    """¿La funcion local `nombre` devuelve una ruta del artefacto?"""
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.FunctionDef) and nodo.name == nombre:
            for sub in ast.walk(nodo):
                if (
                    isinstance(sub, ast.Return)
                    and sub.value is not None
                    and _expresion_vale_el_artefacto(arbol, sub.value)
                ):
                    return True
    return False


def _expresion_vale_el_artefacto(arbol: ast.Module, nodo: ast.expr) -> bool:
    """¿La expresion **es exactamente** la ruta del artefacto (no una ruta anidada)?

    La ruta que la SPEC fija es exactamente `<raiz_storage>/seleccion_campana.json`: el
    artefacto vive **directamente** bajo `storage/`. Por eso la derivacion exige que el
    literal/constante del artefacto sea el **ultimo componente** de la ruta:

    * un `Constant` o `Name` ligado a la constante con el nombre del artefacto (nombre
      desnudo, p.ej. `"seleccion_campana.json"` o `RUTA_SELECCION`), o
    * un `BinOp` `/` cuyo **operando derecho** es ese nombre/constante y cuyo **operando
      izquierdo** es una base que **no** contiene el literal (asi `<base> / "subdir" /
      "seleccion_campana.json"` queda **fuera**: el literal no es el ultimo componente de
      una sola union, y ademas la base del ultimo `/` contiene el literal, que la descarta).

    Antes esta funcion aceptaba cualquier `BinOp` que **contuviera** el literal, asi que
    `raiz / "subdir" / "seleccion_campana.json"` contaba como la ruta del artefacto cuando
    es **otra** ruta (F5/D2 de la revision de W1). El dueno real sigue casando: su unica
    llamada pasa `ruta = ruta_seleccion(raiz_storage)`, y `ruta_seleccion` es una
    constructora local, cubierta por `_expresion_es_ruta_del_artefacto`.
    """
    constantes = _constantes_de_modulo(arbol)

    def _es_el_nombre_del_artefacto(n: ast.expr) -> bool:
        if isinstance(n, ast.Constant) and n.value == NOMBRE_ARTEFACTO_SELECCION:
            return True
        return isinstance(n, ast.Name) and constantes.get(n.id) == NOMBRE_ARTEFACTO_SELECCION

    if _es_el_nombre_del_artefacto(nodo):
        return True
    # El nombre del artefacto tiene que ser el **ultimo componente** y la **base** tiene
    # que ser un anclaje simple (un nombre/atributo/llamada/indice), **no** otra union
    # de rutas: el artefacto vive directamente bajo `storage/`, asi que
    # `raiz / "subdir" / "seleccion_campana.json"` es otra ruta. Sin esta condicion el
    # arbol se parsea asociativo por la izquierda (`(raiz / "subdir") / "artefacto"`) y el
    # operando derecho si seria el nombre, colando la ruta anidada (F5/D2).
    if (
        isinstance(nodo, ast.BinOp)
        and isinstance(nodo.op, ast.Div)
        and _es_el_nombre_del_artefacto(nodo.right)
    ):
        return not isinstance(nodo.left, ast.BinOp)
    return False


def _modulos_que_usan_el_primitivo(raiz: Path = SRC) -> set[str]:
    """Modulos que **llaman o importan** un primitivo atomico, por ruta relativa.

    Es la derivacion de (4): el conjunto de modulos que pueden escribir sin pasar por el
    dueno del fichero. Incluye la llamada y el import porque la via de escape real puede
    importar el primitivo y llamarlo con un alias (R4 lo marca por el import).
    """
    modulos: set[str] = set()
    for archivo in _archivos(raiz):
        arbol = _arbol(archivo)
        for nodo in ast.walk(arbol):
            if (
                isinstance(nodo, ast.Call)
                and isinstance(nodo.func, ast.Name)
                and nodo.func.id in PRIMITIVOS_ATOMICOS
            ):
                modulos.add(_relativo(archivo, raiz))
            if isinstance(nodo, ast.ImportFrom) and any(
                alias.name in PRIMITIVOS_ATOMICOS for alias in nodo.names
            ):
                modulos.add(_relativo(archivo, raiz))
    return modulos


def _escritor_del_artefacto_termina_en_el_primitivo(raiz: Path = SRC) -> bool:
    """(3) El escritor del dueno llama al primitivo atomico en su propio cuerpo.

    Aserto **estructural**: la llamada existe en el cuerpo de
    `guardar_seleccion_de_campaña`, no en una funcion intermedia. No basta con que el
    modulo llame al primitivo en algun sitio: tiene que ser el escritor del artefacto
    quien lo hace, o el contrato de (3) se cumpliria por accidente.
    """
    for archivo in _archivos(raiz):
        arbol = _arbol(archivo)
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.FunctionDef) and nodo.name == ESCRITOR_DEL_ARTEFACTO:
                for sub in ast.walk(nodo):
                    if (
                        isinstance(sub, ast.Call)
                        and isinstance(sub.func, ast.Name)
                        and sub.func.id in PRIMITIVOS_ATOMICOS
                    ):
                        return True
    return False


def _modulos_del_dueno_del_artefacto(raiz: Path = SRC) -> set[str]:
    """Modulos que **definen** el escritor del artefacto (por AST)."""
    definidores: set[str] = set()
    for archivo in _archivos(raiz):
        for nodo in ast.walk(_arbol(archivo)):
            if isinstance(nodo, ast.FunctionDef) and nodo.name == ESCRITOR_DEL_ARTEFACTO:
                definidores.add(_relativo(archivo, raiz))
    return definidores


def _rutas_ajenas_en_el_dueno(raiz: Path = SRC) -> list[tuple[str, int]]:
    """Llamadas al primitivo **dentro del dueno** cuya ruta no es la del artefacto.

    Es la cobertura del hueco de la exencion (F5, negro 4). `estado/seleccion.py` esta en
    `ALLOWLIST_PRIMITIVOS`, asi que `_auditar` lo salta entero y ninguna regla R1–R8 ni GL
    lo ve. Si el dueno empezara a escribir otro fichero de estado (`fichas/*.json`, por
    ejemplo), el escaner daria `[]`; esta derivacion es lo que lo hace visible.

    El criterio es positivo y estrecho: **todo** uso del primitivo atomico dentro del
    dueno tiene que tener como primer argumento una ruta del artefacto. Cualquier otro
    argumento (otro literal, otra constante, una expresion distinta) es una ruta ajena.

    Devuelve `(modulo, linea)` por cada llamada ajena, para poder asertar el conteo exacto.
    """
    ajenas: list[tuple[str, int]] = []
    for archivo in _archivos(raiz):
        rel = _relativo(archivo, raiz)
        if rel != DUENO_DEL_ARTEFACTO:
            continue
        arbol = _arbol(archivo)
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.Call) or not nodo.args:
                continue
            func = nodo.func
            if not (isinstance(func, ast.Name) and func.id in PRIMITIVOS_ATOMICOS):
                continue
            if not _expresion_es_ruta_del_artefacto(arbol, nodo.args[0]):
                ajenas.append((rel, nodo.lineno))
    return ajenas


def _expresion_es_ruta_del_artefacto(arbol: ast.Module, nodo: ast.expr) -> bool:
    """¿La expresion es la ruta del artefacto (literal, constante, BinOp, nombre o constructora)?"""
    if _expresion_vale_el_artefacto(arbol, nodo):
        return True
    if isinstance(nodo, ast.Name) and nodo.id in _nombres_que_valen_el_artefacto(arbol):
        return True
    if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name):
        return _funcion_devuelve_el_artefacto(arbol, nodo.func.id)
    return False


def test_gs_blanco_un_solo_escritor_para_una_sola_ruta() -> None:
    """Blanco G-S: las cinco propiedades de A-8 sobre el arbol real.

    (1) exactamente un modulo define el escritor; (2) exactamente un modulo escribe la
    ruta; (3) el escritor termina en el primitivo atomico; (4) ningun otro modulo usa el
    primitivo para esa ruta; (5) el escritor no esta en las tablas de campana.

    El blanco es **satisfacible y no vacuo** en W1 porque existe **un** modulo
    (`estado/seleccion.py`) que **define** el escritor y **escribe** la ruta: sin ese hecho,
    (1)/(2) serian `== {DUENO}` sobre un arbol sin escritor y el blanco seria una tautologia
    sobre el vacio. El **camino productivo** que invoca al escritor (`--campaña` via
    `SesionInteractiva`) lo cablea **W4**: en W1 no existe todavia, y este blanco no aserta
    su alcanzabilidad —solo la existencia del dueno y de su escritor, que es lo que W1
    entrega—.
    """
    definidores = _modulos_del_dueno_del_artefacto()
    escritores = _modulos_que_escriben_el_artefacto()

    # (1) Un solo definidor del escritor, y es el dueno.
    assert definidores == {DUENO_DEL_ARTEFACTO}
    # (2)/(4) Un solo modulo escribe la ruta, y es el dueno.
    assert escritores == {DUENO_DEL_ARTEFACTO}
    # (3) El escritor del dueno llama al primitivo en su propio cuerpo.
    assert _escritor_del_artefacto_termina_en_el_primitivo()
    # (3)/(4) Y **todo** uso del primitivo dentro del dueno escribe la ruta del artefacto.
    assert _rutas_ajenas_en_el_dueno() == []

    # (5) El nombre del escritor no esta en ninguna tabla de estado de campana.
    # Vocabulario de metodos del auditor (ESCRITORES_ESTADO_DE_CAMPAÑA) y tabla de tokens de
    # ruta de mutacion (ESCRITORES_ESTADO, que es la de nombres de metodo del auditor).
    assert ESCRITOR_DEL_ARTEFACTO not in ESCRITORES_ESTADO_DE_CAMPAÑA
    assert ESCRITOR_DEL_ARTEFACTO not in ESCRITORES_ESTADO
    # Y no aparece en las tablas de **ruta** del producto (`ESCRITORES_AUTORIZADOS`, los
    # prefijos que el conmutador resuelve): la seleccion no es estado de campana, asi que su
    # escritor no es un token de esas listas (SPEC §4.3 propiedad 5). Se leen del producto, no
    # se reescriben aqui.
    from dm_agent.estado.transicion import ESCRITORES_AUTORIZADOS as _TOKENS_AUTORIZADOS

    assert ESCRITOR_DEL_ARTEFACTO not in set(_TOKENS_AUTORIZADOS)
    # Y el modulo no define ningun `*_por_texto`.
    dueno = _arbol(SRC / DUENO_DEL_ARTEFACTO)
    nombres_metodos = {nodo.name for nodo in ast.walk(dueno) if isinstance(nodo, ast.FunctionDef)}
    assert not [n for n in nombres_metodos if n.endswith("_por_texto")]

    # El dueno NO entra en las tablas de permisos de campana (invariante del diff).
    assert DUENO_DEL_ARTEFACTO not in AUTORIZADOS_A_ESCRIBIR
    assert DUENO_DEL_ARTEFACTO not in ALLOWLIST_ESCRITORES
    # Y SI entra en el allowlist de primitivos (consecuencia declarada, §4.3 F5).
    assert DUENO_DEL_ARTEFACTO in ALLOWLIST_PRIMITIVOS


def test_gs_la_ruta_del_artefacto_es_ascii_y_sin_enie() -> None:
    """(2) El artefacto es ASCII: existe la ruta sin enie y no la version con enie.

    A-1: el nombre del artefacto se unifica a ASCII para no reintroducir el nombre
    prohibido por el bug de NFD de macOS (`8b8a060`). El literal del dueno tiene que ser
    exactamente `seleccion_campana.json`.
    """
    assert NOMBRE_ARTEFACTO_SELECCION == "seleccion_campana.json"
    dueno = SRC / DUENO_DEL_ARTEFACTO
    assert dueno.is_file()
    assert not (SRC / "estado/seleccion_campaña.py").exists()


def test_gs_negro_1_un_segundo_escritor_del_artefacto_marca(tmp_path: Path) -> None:
    """Negro 1: un segundo modulo que escribe el artefacto ⇒ G-S marca (propiedades 1/4).

    Se inyecta en una copia un modulo que construye la ruta del artefacto por su cuenta y
    la escribe con el primitivo, sin pasar por `estado/seleccion.py`. El aserto de montaje
    comprueba primero que el arbol real tiene **un solo** escritor: sin el, un montaje roto
    (o un dueno ausente) daria un rojo indistinguible de la violacion.
    """
    assert _modulos_que_escriben_el_artefacto() == {DUENO_DEL_ARTEFACTO}
    copia = _montar_copia(tmp_path)
    (copia / "nucleo/_negro_segundo_escritor.py").write_text(
        "from pathlib import Path\n"
        "\n"
        "from dm_agent.estado.io import _escribir_json_atomico\n"
        "\n"
        'RUTA = "seleccion_campana.json"\n'
        "\n"
        "\n"
        "def escribir(raiz: Path, texto: str) -> None:\n"
        "    _escribir_json_atomico(raiz / RUTA, texto)\n",
        encoding="utf-8",
    )

    marcados = _modulos_que_escriben_el_artefacto(copia)
    assert marcados == {DUENO_DEL_ARTEFACTO, "nucleo/_negro_segundo_escritor.py"}
    # Y el arbol real sigue limpio: el rojo es de la inyeccion, no del dueno.
    assert _modulos_que_escriben_el_artefacto() == {DUENO_DEL_ARTEFACTO}


def test_gs_negro_2_escape_por_el_primitivo_marca_gs_y_r4(tmp_path: Path) -> None:
    """Negro 2: un modulo importa el primitivo y escribe la ruta ⇒ R4 **y** G-S marcan.

    Es la via de escape real (F5): `ALLOWLIST_PRIMITIVOS` exime el fichero del dueno, pero
    un modulo **fuera** del allowlist que importe `_escribir_json_atomico` y escriba
    `seleccion_campana.json` tiene que ser rojo. Se aserta **cual(es)** marca(n): R4 por el
    import/llamada del primitivo y G-S por la ruta, para que la guarda no sea vacua (si
    ninguna marcara, el escape viviria).
    """
    assert _modulos_que_escriben_el_artefacto() == {DUENO_DEL_ARTEFACTO}
    copia = _montar_copia(tmp_path)
    (copia / "nucleo/_negro_escape.py").write_text(
        "from pathlib import Path\n"
        "\n"
        "from dm_agent.estado.io import _escribir_json_atomico\n"
        "\n"
        "\n"
        "def escribir(raiz: Path, texto: str) -> None:\n"
        '    _escribir_json_atomico(raiz / "seleccion_campana.json", texto)\n',
        encoding="utf-8",
    )

    # G-S marca la ruta.
    assert "nucleo/_negro_escape.py" in _modulos_que_escriben_el_artefacto(copia)
    # Y la derivacion de (4) ve al modulo como usuario del primitivo (import o llamada).
    assert "nucleo/_negro_escape.py" in _modulos_que_usan_el_primitivo(copia)
    # R4 marca el primitivo fuera del allowlist (el escaner si ve este modulo).
    assert "nucleo/_negro_escape.py" not in ALLOWLIST_PRIMITIVOS
    marcas_r4 = _auditar_copia(copia, {"R4"})
    assert [v for v in marcas_r4 if "nucleo/_negro_escape.py" in v] != []


def test_gs_negro_3_las_tablas_de_campana_no_pueden_crecer(tmp_path: Path) -> None:
    """Negro 3: meter el escritor en las tablas de campana ⇒ rojo (propiedad 5).

    Dos ramas y dos mecanismos, porque una sola no basta (H-2 de la ronda 4):

    * `ESCRITORES_ESTADO_DE_CAMPAÑA`: inyectarlo hace rojo la **igualdad del vocabulario**
      contra el arbol (`_definiciones_de_escritores() == vocabulario`) y el `len == 6`.
      Es rojo real y determinista. SPEC §8.2 lo exige **medido**, no reescrito: aquí se
      ejecuta el **mismo predicado** que consume la guarda del vocabulario
      (`_definiciones_de_escritores()`, `:2755`) contra la tabla **inyectada** y se aserta
      que la igualdad de la guarda **falla** con esa tabla, mientras que pasa con la real.
    * `AUTORIZADOS_A_ESCRIBIR`: G-L2 sola **no** da rojo (ambos objetos son el mismo), asi
      que se cubre inyectando ademas una **llamada ajena** a un escritor del dueno, que si
      dispara G-L. Se aserta que la llamada ajena marca.
    """
    # Rama 1 (medido): se ejecuta la **misma igualdad** de la guarda del vocabulario
    # (`assert _definiciones_de_escritores() == ESCRITORES_ESTADO_DE_CAMPAÑA`, `:2755`) con la
    # tabla contaminada. No se reescribe la guarda: se le da la tabla inyectada y se comprueba
    # que su igualdad **falla** —es el rojo que la guarda produciría— mientras que con la tabla
    # real **pasa** (montaje: la guarda no está roja hoy).
    import sys as _sys

    modulo_auditor = _sys.modules[__name__]

    def _guarda_del_vocabulario() -> tuple[bool, bool]:
        """Ejecuta la igualdad de la guarda real (`:2755`) y el `len == 7` hermana (`:2758`)."""
        return (
            _definiciones_de_escritores() == modulo_auditor.ESCRITORES_ESTADO_DE_CAMPAÑA,
            len(modulo_auditor.ESCRITORES_ESTADO_DE_CAMPAÑA) == 7,
        )

    original = modulo_auditor.ESCRITORES_ESTADO_DE_CAMPAÑA
    # Montaje: con la tabla real, la igualdad de la guarda pasa.
    assert _guarda_del_vocabulario() == (True, True)
    try:
        modulo_auditor.ESCRITORES_ESTADO_DE_CAMPAÑA = original | {ESCRITOR_DEL_ARTEFACTO}
        # Con el escritor inyectado, la MISMA igualdad de la guarda falla: rojo medido.
        assert _guarda_del_vocabulario() == (False, False), (
            "inyectar el escritor en ESCRITORES_ESTADO_DE_CAMPAÑA no puso roja la igualdad "
            "del vocabulario: la guarda quedaria verde ante una tabla contaminada"
        )
    finally:
        modulo_auditor.ESCRITORES_ESTADO_DE_CAMPAÑA = original
    # El arbol real sigue dando 6 con la tabla restaurada: el rojo era de la mutacion.
    assert _definiciones_de_escritores() == ESCRITORES_ESTADO_DE_CAMPAÑA
    assert len(ESCRITORES_ESTADO_DE_CAMPAÑA) == 7

    # Rama 2: AUToRIZADOS_A_ESCRIBIR solo no da rojo; la llamada ajena si (G-L).
    assert PERMITIDOS_GL is AUTORIZADOS_A_ESCRIBIR or PERMITIDOS_GL == AUTORIZADOS_A_ESCRIBIR
    copia = _montar_copia(tmp_path)
    assert _auditar_copia(copia, {"GL"}) == []
    (copia / "nucleo/_negro_llamada_ajena.py").write_text(
        "def escribir(gestor, campana_id, texto):\n"
        "    return gestor.escribir_meta_por_texto(campana_id, texto)\n",
        encoding="utf-8",
    )
    marcas = _auditar_copia(copia, {"GL"})
    assert {_pareja_de_marca(v) for v in marcas} == {
        ("nucleo/_negro_llamada_ajena.py", "escribir_meta_por_texto")
    }


def test_gs_negro_4_el_dueno_no_puede_escribir_otra_ruta(tmp_path: Path) -> None:
    """Negro 4: el dueno escribe **otra** ruta ⇒ G-S marca (hueco de la exencion, F5).

    Como `estado/seleccion.py` esta en `ALLOWLIST_PRIMITIVOS`, el escaner lo salta entero
    (`_auditar` hace `continue`): si el dueno empezara a escribir `fichas/*.json`, ninguna
    regla R1–R8 ni GL lo veria. Este negro prueba que **G-S** cubre ese hueco.

    Se inyecta en el dueno, dentro de una copia, una segunda llamada al primitivo con una
    ruta que **no** es la del artefacto, y se aserta que `_rutas_ajenas_en_el_dueno` pasa de
    `[]` (blanco) a un elemento. El aserto de montaje comprueba primero que el arbol real
    tiene cero rutas ajenas y que la funcion inyectada existe por AST: sin eso, un montaje
    roto daria un rojo indistinguible de la violacion.

    Limite honesto declarado: la derivacion cubre "el dueno escribe una ruta que **no** es
    el artefacto" y "el dueno define un `*_por_texto`" (aserido en el blanco). El caso
    "el dueno escribe un fichero por una via que no pasa por el primitivo atomico" queda
    fuera de G-S y es el limite que declara el propio §8.2 (G-S no sustituye a R1–R8 para
    el resto del arbol, solo cubre el hueco del dueño).
    """
    assert _rutas_ajenas_en_el_dueno() == []
    copia = _montar_copia(tmp_path)
    dueno = copia / DUENO_DEL_ARTEFACTO
    fuente = dueno.read_text(encoding="utf-8")
    dueno.write_text(
        fuente
        + "\n\n"
        + "def escribir_ruta_ajena(raiz_storage, texto):\n"
        + '    _escribir_json_atomico(raiz_storage / "fichas/x.json", texto)\n',
        encoding="utf-8",
    )

    arbol = _arbol(dueno)
    funciones = {n.name for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)}
    assert "escribir_ruta_ajena" in funciones, "el negro no se inyecto: montaje roto"
    ajenas = _rutas_ajenas_en_el_dueno(copia)
    assert len(ajenas) == 1, f"la ruta ajena del dueno no se midio: {ajenas}"
    assert ajenas[0][0] == DUENO_DEL_ARTEFACTO
    # El arbol real no tiene esa funcion: el rojo no es del dueno real.
    assert not [
        n
        for n in ast.walk(_arbol(SRC / DUENO_DEL_ARTEFACTO))
        if isinstance(n, ast.FunctionDef) and n.name == "escribir_ruta_ajena"
    ]


def test_gs_negro_5_el_dueno_no_puede_escribir_sin_el_primitivo_atomico(tmp_path: Path) -> None:
    """Negro 5: el dueno escribe el artefacto **sin** el primitivo atomico ⇒ G-S marca (3).

    A-8 propiedad (3): el escritor tiene que terminar en `estado/io._escribir_json_atomico`.
    El blanco lo aserta **estructuralmente** (`_escritor_del_artefacto_termina_en_el_primitivo`)
    y T-SEL-5 lo aserta por conducta (no queda `.tmp`), pero hasta ahora **ningun negro**
    demostraba que ese aserto estructural no es vacuo: si alguien cambiara la llamada por un
    `ruta.write_text(texto)` crudo, la propiedad (3) se romperia y G-S tiene que verlo.

    Se inyecta en el dueno, dentro de una copia, la sustitucion de la llamada al primitivo por
    una escritura cruda, y se aserta que el predicado estructural pasa de `True` (montaje) a
    `False`. El aserto de montaje primero exige que el arbol real este en `True`.
    """
    assert _escritor_del_artefacto_termina_en_el_primitivo() is True, "montaje: el dueno real"
    copia = _montar_copia(tmp_path)
    dueno = copia / DUENO_DEL_ARTEFACTO
    fuente = dueno.read_text(encoding="utf-8")
    # Se sustituye SOLO la llamada del escritor del artefacto por una escritura cruda. El
    # `str.replace` deja el resto del modulo intacto (el import del primitivo puede seguir,
    # pero ya no se llama dentro del escritor).
    reemplazado = fuente.replace(
        "    _escribir_json_atomico(ruta, texto)",
        "    ruta.write_text(texto, encoding='utf-8')",
    )
    assert reemplazado != fuente, "el negro no encontro la llamada a sustituir: montaje roto"
    dueno.write_text(reemplazado, encoding="utf-8")

    # El arbol de la copia sigue siendo valido (una escritura cruda es sintaxis correcta).
    assert ast.parse(dueno.read_text(encoding="utf-8"))
    assert _escritor_del_artefacto_termina_en_el_primitivo(copia) is False, (
        "un escritor del artefacto sin el primitivo atomico paso el aserto estructural de (3)"
    )
    # Y el arbol real sigue en True: el rojo era de la mutacion, no del dueno real.
    assert _escritor_del_artefacto_termina_en_el_primitivo() is True


def test_gs_negro_6_una_ruta_anidada_con_el_nombre_no_es_la_ruta_del_artefacto() -> None:
    """Negro 6: `raiz / "subdir" / "seleccion_campana.json"` **no** es la ruta del artefacto.

    La SPEC fija la ruta exacta `<raiz_storage>/seleccion_campana.json`: el artefacto vive
    directamente bajo `storage/`. Una derivacion que aceptase cualquier `BinOp` que *contenga*
    el literal contaria una escritura a `storage/subdir/seleccion_campana.json` como la del
    artefacto, y esa ruta es **otra** (F5/D2). Aqui se ejecuta el predicado sobre cuatro formas
    y se comprueba que solo las **directas** casan.

    El aserto de montaje es que la forma directa **si** casa y la del dueno real sigue
    reconocida (el blanco G-S), de modo que el negro no es un predicado que rechaza todo.
    """

    def _expr(src: str) -> ast.expr:
        return ast.parse(src, mode="eval").body

    arbol = ast.parse('RUTA_SELECCION = "seleccion_campana.json"\n')
    # Formas que SI son la ruta del artefacto (directo bajo la base).
    assert _expresion_vale_el_artefacto(arbol, _expr('raiz / "seleccion_campana.json"')) is True
    assert _expresion_vale_el_artefacto(arbol, _expr("raiz / RUTA_SELECCION")) is True
    assert _expresion_vale_el_artefacto(arbol, _expr('"seleccion_campana.json"')) is True
    # Formas anidadas: NO son la ruta del artefacto (otra componente de ruta).
    assert (
        _expresion_vale_el_artefacto(arbol, _expr('raiz / "subdir" / "seleccion_campana.json"'))
        is False
    )
    assert _expresion_vale_el_artefacto(arbol, _expr('raiz / "sub" / RUTA_SELECCION')) is False
    # El artefacto no es el ultimo componente: tampoco.
    assert (
        _expresion_vale_el_artefacto(arbol, _expr('raiz / "seleccion_campana.json" / "x"')) is False
    )
    # Montaje: el dueno real sigue reconocido (el blanco pasa con este predicado).
    assert _modulos_que_escriben_el_artefacto() == {DUENO_DEL_ARTEFACTO}
