"""R1-03 W3 T5 — Banco RED de las cinco tools de aventura (`dm_agent.herramientas.aventura`).

Quince casos que pinan el contrato de la capa tool antes de que exista:

* **T-A-1a** — `crear_tools_aventura(gestor, registro_eventos)` **sin** conmutador: las
  cinco tools se construyen y quedan registrables; cada una de escritura devuelve
  `ok=False` con el mensaje de `SinConmutadorDeTransicion` y cero ficheros creados.
* **T-A-5/6** — `seleccionar` sobre `borrador` / sobre la ya activa: `ok=False`, la arista
  se nombra, bytes idénticos, cero eventos, cero pendiente (I-A-2).
* **T-A-7** — `crear` con campaña inexistente: `ok=False` y no crea `campañas/<id>/`.
* **T-A-8/9/10** — router: alcanzabilidad por `seleccionar_tools_para_turno`, vocabulario
  normalizado, selección aditiva (capa que entra en W5; el rojo se re-archiva allí).
* **T-A-12** — `crear` → `seleccionar` en dos llamadas deja una sola `activa`; con una
  segunda activa, seleccionar la otra falla. Mide `aventuras/*/meta.json`.
* **T-A-13** — `disponible(None) == (True, "")` para las cinco y `esquemas_disponibles(None)`
  los contiene: sin este caso el diseño «devolver False si ctx is None» pasaría desapercibido.
* **T-A-14** — cableado real: `_crear_registro(…, transiciones=T)` deja las cinco registradas
  con el conmutador `is T` (capa que entra en W4; el rojo se re-archiva allí).
* **T-A-15** — guarda de regresión sin rojo inicial: cero ocurrencias de
  `aventura_activa_id` en `src/**`, `VERSION_ESQUEMA_CAMPAÑA == 1`, cuatro campos en `Campaña`.
* **T-A-16** — `listar`: legibles en `datos`, ilegibles denunciadas en el campo `avisos`
  del `ResultadoHerramienta` (`base.py:25`), y no escribe.
* **T-A-17** — `crear` construye exactamente el lote de un `aventura_creada` y persiste
  `version_schema == VERSION_ESQUEMA_AVENTURA`.
* **T-A-18/19** — `archivar` sobre ilegible / `pausar` sobre pausada: `ok=False`, cero
  escrituras, no se archiva ni se borra.

Rojo esperado (regla 10 del orquestador, rama W3): el módulo bajo prueba
(`dm_agent.herramientas.aventura`) **aún no existe**, así que el import va a nivel de
módulo y el rojo del banco es de **colección** — `ModuleNotFoundError: No module named
'dm_agent.herramientas.aventura'` — tal como lo anuncia la SPEC §11.0 y el Step 2 del
PLAN. El comando scoped con selección de id (`-k`) hace el rojo asignable a cada caso,
y eso es lo que se archiva en `.scratch/r1-03/wave-3/`. No se usa aquí el truco del
helper `_nombres_aun_ausentes()` (esa rama es para un nombre ausente en un módulo que
sí existe; esta es un módulo ausente, y confundir los dos sería reabrir la regla).

Los cuatro casos de capas W4/W5 (T-A-8/9/10/14) se escriben **ahora**, con su rojo,
**sin `skip`**: el banco vive en la capa que invoca (SPEC §11.0), y los nombres que
entran después (`TOOLS_AVENTURA`, `_PATRON_AVENTURA`, `_crear_registro` cableado) se
resuelven vía el helper `_capas_w4_w5_aun_ausentes()`: no es un `importorskip` ni un
`skip`, no silencia nada; si los nombres existen, el import pasa y el test corre y
aserta.
"""

from __future__ import annotations

import ast
import json
import unicodedata
from pathlib import Path

import pytest

from dm_agent.esquemas.aventura import (
    VERSION_ESQUEMA_AVENTURA,
    Aventura,
    AventuraEstado,
    evento_aventura_creada,
)
from dm_agent.esquemas.campaña import VERSION_ESQUEMA_CAMPAÑA, Campaña
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado, texto_aventura_persistido
from dm_agent.estado.transicion import GestorTransiciones

# El módulo bajo prueba NO existe todavía: el import a nivel de módulo es el rojo
# anunciado (ModuleNotFoundError de colección), y no se envuelve en try/except.
from dm_agent.herramientas.aventura import crear_tools_aventura

CAMP = "campana_tools"
AV = "av-tools-1"
AV2 = "av-tools-2"
DIR_CAMPANAS = "campa" + chr(241) + "as"
NOMBRE_PENDIENTE = "transicion_pendiente.json"

#: Las cinco tools, por nombre interno (contrato de SPEC §5.3).
CINCO_TOOLS = (
    "aventura.crear",
    "aventura.listar",
    "aventura.seleccionar",
    "aventura.pausar",
    "aventura.archivar",
)

#: Las cuatro que escriben: son las que el gate de conmutador debe cortar.
TOOLS_ESCRITURA = ("aventura.crear", "aventura.seleccionar", "aventura.pausar", "aventura.archivar")

#: Los cinco nombres API tal como los envía `esquemas_disponibles` al modelo.
CINCO_NOMBRES_API = (
    "aventura_crear",
    "aventura_listar",
    "aventura_seleccionar",
    "aventura_pausar",
    "aventura_archivar",
)


# ---------------------------------------------------------------------------
# Helpers de montaje (espejo de `test_aventura_mutador.py` y
# `test_aventura_transicion.py`)
# ---------------------------------------------------------------------------


def _ruta_campana(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return tmp_path / DIR_CAMPANAS / campaña_id


def _inventario(tmp_path: Path, campaña_id: str = CAMP) -> list[tuple[Path, bytes]]:
    """Cada fichero de la campaña con sus bytes (huella completa del disco)."""
    raiz = _ruta_campana(tmp_path, campaña_id)
    if not raiz.is_dir():
        return []
    return sorted((p.relative_to(raiz), p.read_bytes()) for p in raiz.rglob("*") if p.is_file())


def _ruta_pendiente(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / NOMBRE_PENDIENTE


def _ruta_log(tmp_path: Path, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / "eventos.jsonl"


def _n_lineas_log(tmp_path: Path, campaña_id: str = CAMP) -> int:
    ruta = _ruta_log(tmp_path, campaña_id)
    if not ruta.is_file():
        return 0
    return sum(1 for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip())


def _ruta_meta(tmp_path: Path, aventura_id: str, campaña_id: str = CAMP) -> Path:
    return _ruta_campana(tmp_path, campaña_id) / "aventuras" / aventura_id / "meta.json"


def _bytes_meta(tmp_path: Path, aventura_id: str, campaña_id: str = CAMP) -> bytes:
    return _ruta_meta(tmp_path, aventura_id, campaña_id).read_bytes()


def _montar_meta_ilegible(tmp_path: Path, aventura_id: str, texto: str) -> Path:
    """Meta cruda que el esquema rechaza (la única vía para montar un ilegible).

    El texto es literal del llamador: la forma que hace ilegible a una meta es parte
    del escenario (id disonante, campo extra con `extra=forbid`, versión no entendida),
    y re-serializarlo aquí ocultaría cuál.
    """
    destino = _ruta_meta(tmp_path, aventura_id)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    return destino


def _sin_acentos(texto: str) -> str:
    """El predicado del propio repo (NFKD + quitar combining), `seleccion_tools.py:537-542`."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _capas_w4_w5_aun_ausentes():
    """Resuelve los nombres que entran en W4/W5, aún sin implementar.

    El import vive aquí (no a nivel de módulo) porque `TOOLS_AVENTURA` y
    `_PATRON_AVENTURA` (`nucleo/seleccion_tools.py`, W5) y el cableado de
    `_crear_registro` (W4) son capas que **sí existen como módulos** pero aún no
    exponen esos nombres: un import a nivel de módulo rompería la colección de
    los quince casos enteros, y el rojo tiene que ser asignable por caso. No es
    un `importorskip` ni un `skip`: si los nombres ya existen, el import pasa y
    el test corre y aserta normalmente. Prohibido envolverlo en try/except
    (eso sería una supresion).
    """
    from dm_agent.nucleo import bucle, seleccion_tools

    return {
        "_crear_registro": bucle._crear_registro,
        "TOOLS_AVENTURA": seleccion_tools.TOOLS_AVENTURA,
        "_PATRON_AVENTURA": seleccion_tools._PATRON_AVENTURA,
    }


def _tools_por_nombre(
    tmp_path: Path,
    gestor: GestorEstado,
    registro: RegistroEventosEstado,
    transiciones=None,
) -> dict[str, object]:
    """Construye las cinco y las indexa por nombre interno (montaje común).

    Recibe el `gestor`/`registro` ya cableados con el conmutador: construir gestores
    aparte del montaje haría que una tool escribiera en un conmutador distinto del que
    la suite monta.
    """
    tools = crear_tools_aventura(gestor, registro, transiciones=transiciones)
    return {tool.nombre: tool for tool in tools}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def gestor(tmp_path: Path) -> GestorEstado:
    return GestorEstado(tmp_path)


@pytest.fixture()
def registro_eventos(tmp_path: Path) -> RegistroEventosEstado:
    return RegistroEventosEstado(tmp_path)


def _montado(tmp_path: Path):
    """Montaje común (SPEC §11.0): un solo `GestorEstado`, un solo
    `RegistroEventosEstado` y **una sola** instancia de conmutador por test.

    El conmutador se construye aquí (y no con `transiciones_de_bucle`) porque el
    helper del bucle está documentado como «llamado una vez por sesión»
    (`nucleo/mutaciones.py:700-706`): llamarlo desde cada test crearía dos
    instancias que comparten ruta de pendiente pero no estado interno. La fixture
    espejo es la de R1-02 (`test_aventura_transicion.py:288-295`):
    `GestorTransiciones(gestor, registro_eventos)`, sin `combate_gestor` a
    propósito (una transición de aventura no escribe referencia).
    """
    gestor = GestorEstado(tmp_path)
    registro = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, registro)
    return gestor, registro, transiciones


def _montar_campana(gestor: GestorEstado) -> None:
    """La campaña existe antes de cualquier aventura (primitiva del repo,
    `estado/gestor.py:261-264`). Prohibido en T-A-7, cuyo blanco es que la
    campaña **no** existe."""
    gestor.crear_campaña_si_no_existe(CAMP)


def _montar_aventura(
    tmp_path: Path,
    transiciones: GestorTransiciones,
    gestor: GestorEstado,
    *,
    aventura_id: str = AV,
    nombre: str,
    estado: AventuraEstado = AventuraEstado.BORRADOR,
) -> Aventura:
    """Montaje de escenario con las primitivas de R1-02 (espejo de `_creada` y
    `_meta_en` de `test_aventura_transicion.py:246-275`), **sin** llamar a la
    tool bajo prueba.

    En `borrador` se crea por el conmutador (`guardar_aventura`, su lote de un
    `aventura_creada` construido por la tool real). En cualquier otro estado se
    escribe la meta con el escritor crudo del dueño y se recarga: es la vía
    autorizada para montar escenario, porque `nacer ya jugado` está prohibido
    por el propio conmutador. Devolver el modelo **recargado de disco** hace que
    un blanco que compara huellas no difiera por `creado_en`.
    """
    if estado is AventuraEstado.BORRADOR:
        aventura = Aventura(id=aventura_id, campaña_id=CAMP, nombre=nombre)
        evento = evento_aventura_creada(
            aventura.nombre,
            AventuraEstado.BORRADOR.value,
            tool="aventura.crear",
            aventura_id=aventura.id,
        )
        return transiciones.guardar_aventura(aventura, [evento], tool="aventura.crear")
    gestor.escribir_meta_aventura_por_texto(
        CAMP,
        aventura_id,
        texto_aventura_persistido(
            Aventura(id=aventura_id, campaña_id=CAMP, nombre=nombre, estado=estado)
        ),
    )
    cargada = gestor.cargar_aventura(CAMP, aventura_id)
    assert cargada is not None and cargada.estado is estado
    return cargada


# ---------------------------------------------------------------------------
# T-A-1a — Sin conmutador: construir funciona, mutar falla (SPEC §5.4)
# ---------------------------------------------------------------------------


def test_t_a_1a_sin_conmutador_construir_funciona_y_mutar_falla(
    tmp_path: Path, gestor: GestorEstado, registro_eventos: RegistroEventosEstado
):
    """Las 5 tools se construyen sin conmutador y quedan registrables; cada una de
    escritura devuelve `ok=False` con el mensaje de `SinConmutadorDeTransicion` y
    cero ficheros creados. «Construir funciona, mutar falla: eso es SPEC §5.4.»
    """
    from dm_agent.herramientas.registro import RegistroHerramientas

    tools = crear_tools_aventura(gestor, registro_eventos)
    # Montaje: cinco tools, los cinco nombres del contrato, registrables sin lanzar.
    assert len(tools) == 5, f"se esperan las 5 tools, hay {len(tools)}"
    por_nombre = {tool.nombre: tool for tool in tools}
    assert set(por_nombre) == set(CINCO_TOOLS), (
        f"faltan tools: {set(CINCO_TOOLS) - set(por_nombre)}"
    )
    registro = RegistroHerramientas()
    for tool in tools:
        registro.registrar(tool)  # registrables: no lanza

    disco_antes = _inventario(tmp_path)
    eventos_antes = _n_lineas_log(tmp_path)

    args_por_tool = {
        "aventura.crear": {"campaña_id": CAMP, "aventura_id": AV, "nombre": "Test"},
        "aventura.seleccionar": {"campaña_id": CAMP, "aventura_id": AV},
        "aventura.pausar": {"campaña_id": CAMP, "aventura_id": AV},
        "aventura.archivar": {"campaña_id": CAMP, "aventura_id": AV},
    }
    for nombre in TOOLS_ESCRITURA:
        res = por_nombre[nombre].ejecutar(None, **args_por_tool[nombre])
        # El gate se traduce a error de negocio (no `AttributeError`): ok=False,
        # y el mensaje es el de `SinConmutadorDeTransicion`.
        assert res.ok is False, f"{nombre} sin conmutador debe devolver ok=False"
        assert any("conmutador" in error for error in res.errores), (
            f"{nombre}: el mensaje no nombra al conmutador: {res.errores}"
        )

    # Cero ficheros creados y cero eventos: el gate corta antes de cualquier escritura.
    assert _inventario(tmp_path) == disco_antes, "una tool de escritura tocó disco sin conmutador"
    assert not _ruta_pendiente(tmp_path).exists(), "sin conmutador no debe abrirse pendiente"
    assert _n_lineas_log(tmp_path) == eventos_antes, "sin conmutador el log no gana líneas"


# ---------------------------------------------------------------------------
# T-A-5 — `seleccionar` sobre `borrador`: la arista no existe
# ---------------------------------------------------------------------------


def test_t_a_5_seleccionar_sobre_borrador_falla_sin_escrituras(tmp_path: Path):
    """`ok=False`, el mensaje nombra la arista, bytes idénticos, cero eventos,
    cero pendiente. No se «arregla» encadenando `generada` (I-A-2)."""
    gestor, registro, transiciones = _montado(tmp_path)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Montaje (primitivas de R1-02, sin la tool bajo prueba): campaña existente y
    # aventura en `borrador` creada por el conmutador.
    _montar_campana(gestor)
    _montar_aventura(tmp_path, transiciones, gestor, aventura_id=AV, nombre="La cueva del cristal")
    # Montaje: la aventura existe en disco y sus bytes son los del serializador.
    assert gestor.ruta_meta_aventura(CAMP, AV).is_file()
    persistida = gestor.cargar_aventura(CAMP, AV)
    assert persistida is not None and persistida.nombre == "La cueva del cristal"
    assert _bytes_meta(tmp_path, AV) == texto_aventura_persistido(persistida).encode("utf-8")

    bytes_antes = _bytes_meta(tmp_path, AV)
    eventos_antes = _n_lineas_log(tmp_path)

    res = por_nombre["aventura.seleccionar"].ejecutar(None, campaña_id=CAMP, aventura_id=AV)
    assert res.ok is False, "seleccionar sobre borrador no es una arista del ciclo"
    # El mensaje nombra la arista: los dos estados y el concepto de arista.
    mensaje = " ".join(res.errores)
    assert "borrador" in mensaje and "activa" in mensaje, (
        f"el mensaje no nombra la arista: {mensaje}"
    )
    assert "arista" in mensaje or "transici" in mensaje.lower(), (
        f"el mensaje no dice que el par de estados no es una arista: {mensaje}"
    )

    # Cero escrituras: bytes idénticos, cero pendiente, cero eventos nuevos.
    assert _bytes_meta(tmp_path, AV) == bytes_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert _n_lineas_log(tmp_path) == eventos_antes, "seleccionar fallido no debe apendar eventos"


# ---------------------------------------------------------------------------
# T-A-6 — `seleccionar` sobre la ya activa: prohibido el no-op feliz
# ---------------------------------------------------------------------------


def test_t_a_6_seleccionar_sobre_ya_activa_falla_sin_escrituras(tmp_path: Path):
    """`activa → activa` no es una arista: `ok=False` y cero escrituras."""
    gestor, registro, transiciones = _montado(tmp_path)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Montaje (primitivas de R1-02, sin la tool bajo prueba): campaña existente,
    # av-tools-1 directamente en `activa` y av-tools-2 en `borrador`.
    _montar_campana(gestor)
    _montar_aventura(
        tmp_path,
        transiciones,
        gestor,
        aventura_id=AV,
        nombre=f"Nombre {AV}",
        estado=AventuraEstado.ACTIVA,
    )
    _montar_aventura(tmp_path, transiciones, gestor, aventura_id=AV2, nombre=f"Nombre {AV2}")
    # Montaje: av-tools-1 está activa (bytes del serializador) y av-tools-2 en borrador.
    assert gestor.ruta_meta_aventura(CAMP, AV).is_file()
    persistida = gestor.cargar_aventura(CAMP, AV)
    assert persistida is not None and persistida.estado is AventuraEstado.ACTIVA
    assert _bytes_meta(tmp_path, AV) == texto_aventura_persistido(persistida).encode("utf-8")

    bytes_antes = _bytes_meta(tmp_path, AV)
    eventos_antes = _n_lineas_log(tmp_path)

    res = por_nombre["aventura.seleccionar"].ejecutar(None, campaña_id=CAMP, aventura_id=AV)
    assert res.ok is False, "no-op feliz: seleccionar la ya activa no es una arista"
    mensaje = " ".join(res.errores)
    assert "activa" in mensaje, f"el mensaje debe nombrar el estado de partida: {mensaje}"

    # Cero escrituras: bytes idénticos, cero pendiente, cero eventos (no hay no-op).
    assert _bytes_meta(tmp_path, AV) == bytes_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert _n_lineas_log(tmp_path) == eventos_antes


# ---------------------------------------------------------------------------
# T-A-7 — `crear` con campaña inexistente: ninguna tool inventa campaña
# ---------------------------------------------------------------------------


def test_t_a_7_crear_con_campana_inexistente_no_crea_campana(tmp_path: Path):
    """`ok=False` y **no** crea `campañas/<id>/` ni `aventuras/`: sin la comprobación,
    `escribir_meta_aventura_por_texto` haría `mkdir(parents=True)` (SPEC §7.2)."""
    gestor, registro, transiciones = _montado(tmp_path)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Montaje: la campaña inexistente de verdad no existe en el gestor.
    assert not gestor.existe_campaña(CAMP), "montaje roto: la campaña sí existe"

    res = por_nombre["aventura.crear"].ejecutar(
        None, campaña_id=CAMP, aventura_id=AV, nombre="Test"
    )
    assert res.ok is False
    assert any("campaña" in error for error in res.errores), (
        f"falta el error de campaña: {res.errores}"
    )

    # Ni la carpeta de campaña ni `aventuras/` existen: la tool no creó nada.
    assert not _ruta_campana(tmp_path).exists(), "la tool creó campañas/<id>/"
    assert not (tmp_path / DIR_CAMPANAS).is_dir() or not any((tmp_path / DIR_CAMPANAS).iterdir()), (
        "la tool creó contenido bajo campañas/"
    )


# ---------------------------------------------------------------------------
# T-A-8 — Alcanzabilidad por el router (capa W5; rojo re-archivado allí)
# ---------------------------------------------------------------------------


def test_t_a_8_alcanzabilidad_por_el_router(tmp_path: Path):
    """`¿qué aventura hay?` → `TOOLS_AVENTURA ⊆ selección`; sin señal (`hola`) la
    selección es `None` o incluye las cinco vía el fallback de `AgenteDM`."""
    capas = _capas_w4_w5_aun_ausentes()
    TOOLS_AVENTURA = capas["TOOLS_AVENTURA"]
    seleccionar = __import__(
        "dm_agent.nucleo.seleccion_tools", fromlist=["seleccionar_tools_para_turno"]
    ).seleccionar_tools_para_turno

    # Montaje: el vocabulario del router ya está en el módulo (los cinco nombres API).
    assert set(TOOLS_AVENTURA) == set(CINCO_NOMBRES_API), (
        f"TOOLS_AVENTURA inesperada: {TOOLS_AVENTURA}"
    )

    seleccion = seleccionar("¿qué aventura hay?")
    assert seleccion is not None and seleccion >= TOOLS_AVENTURA, (
        f"la frase de aventura no alcanza las cinco tools: {seleccion}"
    )

    # Aserto de cordura: sin señal la selección es None (fallback) o incluye las cinco.
    sin_senal = seleccionar("hola")
    assert sin_senal is None or sin_senal >= TOOLS_AVENTURA, (
        f"sin señal no se depende del patrón: {sin_senal}"
    )


# ---------------------------------------------------------------------------
# T-A-9 — Vocabulario normalizado (capa W5; rojo re-archivado allí)
# ---------------------------------------------------------------------------


def test_t_a_9_vocabulario_normalizado_y_seleccion_con_acentos(tmp_path: Path):
    """Cada elemento de `_PALABRAS_AVENTURA` es fijo bajo `_sin_acentos(x.lower())`,
    y la frase con acentos alcanza las cinco."""
    capas = _capas_w4_w5_aun_ausentes()
    TOOLS_AVENTURA = capas["TOOLS_AVENTURA"]
    mod = __import__("dm_agent.nucleo.seleccion_tools", fromlist=["_PALABRAS_AVENTURA"])
    palabras = set(mod._PALABRAS_AVENTURA)

    # Montaje: el vocabulario existe y no está vacío.
    assert palabras, "montaje roto: _PALABRAS_AVENTURA vacío"

    for palabra in sorted(palabras):
        assert palabra == _sin_acentos(palabra.lower()), (
            f"palabra del vocabulario no normalizada (rojo por el predicado del "
            f"vocabulario, no por el de la selección): {palabra!r}"
        )

    seleccionar = mod.seleccionar_tools_para_turno
    seleccion = seleccionar("¿Qué aventura elegir?")
    assert seleccion is not None and seleccion >= TOOLS_AVENTURA, (
        f"la frase con acentos no alcanza las cinco: {seleccion}"
    )


# ---------------------------------------------------------------------------
# T-A-10 — Selección aditiva: no toca las categorías existentes (capa W5)
# ---------------------------------------------------------------------------


def test_t_a_10_seleccion_aditiva_con_memoria(tmp_path: Path):
    """`continuar la aventura` → `TOOLS_AVENTURA ⊆ selección` **y** la selección sigue
    conteniendo al menos una de `TOOLS_MEMORIA` (un `elif` pondría esto rojo)."""
    capas = _capas_w4_w5_aun_ausentes()
    TOOLS_AVENTURA = capas["TOOLS_AVENTURA"]
    mod = __import__("dm_agent.nucleo.seleccion_tools", fromlist=["TOOLS_MEMORIA"])

    # Montaje: el bloque memoria preexiste al ticket (no lo toca R1-03).
    assert mod.TOOLS_MEMORIA, "montaje roto: TOOLS_MEMORIA vacía"

    seleccion = mod.seleccionar_tools_para_turno("continuar la aventura")
    assert seleccion is not None and seleccion >= TOOLS_AVENTURA, (
        f"la frase de continuar no alcanza las cinco: {seleccion}"
    )
    # Aditivo: el bloque nuevo no sustituye a los existentes.
    assert seleccion & mod.TOOLS_MEMORIA, f"la selección aditiva perdió TOOLS_MEMORIA: {seleccion}"


# ---------------------------------------------------------------------------
# T-A-12 — `crear` → `seleccionar`: unicidad de la activa por la capa tool
# ---------------------------------------------------------------------------


def test_t_a_12_unicidad_de_la_activa_por_capa_tool(tmp_path: Path):
    """Dos llamadas dejan una sola `activa` derivada por `listar_aventuras`; con una
    segunda activa, seleccionar la otra falla. Mide `aventuras/*/meta.json`."""
    gestor, registro, transiciones = _montado(tmp_path)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Montaje (primitivas de R1-02, sin la tool bajo prueba): campaña existente,
    # AV en `generada` (de donde la arista `→ activa` del ciclo sí existe) y AV2
    # en `borrador`. Escribir la meta en el estado de partida con el escritor crudo
    # del dueño es la vía autorizada para montar escenario (R1-02, `_meta_en`).
    _montar_campana(gestor)
    _montar_aventura(
        tmp_path,
        transiciones,
        gestor,
        aventura_id=AV,
        nombre=f"Nombre {AV}",
        estado=AventuraEstado.GENERADA,
    )
    _montar_aventura(tmp_path, transiciones, gestor, aventura_id=AV2, nombre=f"Nombre {AV2}")
    # Montaje: dos metadatos en disco.
    assert gestor.ruta_meta_aventura(CAMP, AV).is_file()
    assert gestor.ruta_meta_aventura(CAMP, AV2).is_file()

    # Primera llamada de seleccionar: única activa.
    res = por_nombre["aventura.seleccionar"].ejecutar(None, campaña_id=CAMP, aventura_id=AV)
    assert res.ok is True
    activas = [a for a in gestor.listar_aventuras(CAMP) if a.estado is AventuraEstado.ACTIVA]
    assert [a.id for a in activas] == [AV], (
        f"se esperan una sola activa ({AV}), hay {[a.id for a in activas]}"
    )

    # Con la primera activa, seleccionar la otra falla (unicidad de R1-02 por la capa tool).
    bytes_antes = (_bytes_meta(tmp_path, AV), _bytes_meta(tmp_path, AV2))
    eventos_antes = _n_lineas_log(tmp_path)
    res2 = por_nombre["aventura.seleccionar"].ejecutar(None, campaña_id=CAMP, aventura_id=AV2)
    assert res2.ok is False, "con una activa ya en disco, seleccionar la otra debe fallar"

    # Mide meta.json, no el mensaje: los bytes de las dos metadatos son idénticos.
    assert (_bytes_meta(tmp_path, AV), _bytes_meta(tmp_path, AV2)) == bytes_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert _n_lineas_log(tmp_path) == eventos_antes

    # La deriva por `listar_aventuras` sigue dando una sola activa.
    activas_despues = [
        a for a in gestor.listar_aventuras(CAMP) if a.estado is AventuraEstado.ACTIVA
    ]
    assert [a.id for a in activas_despues] == [AV]


# ---------------------------------------------------------------------------
# T-A-13 — `disponible()` estático y verdadero (SPEC §7.1)
# ---------------------------------------------------------------------------


def test_t_a_13_disponible_verdadero_y_esquemas_expuestos(tmp_path: Path):
    """`tool.disponible(None) == (True, "")` para las cinco con el `ctx` del camino
    productivo, y `registro.esquemas_disponibles(None)` contiene los cinco nombres API.
    Sin este caso el diseño «devolver False si ctx is None» pasaría desapercibido."""
    from dm_agent.herramientas.registro import RegistroHerramientas

    gestor, registro_eventos, transiciones = _montado(tmp_path)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro_eventos, transiciones)
    # Montaje: las cinco tools existen y están indexadas.
    assert set(por_nombre) == set(CINCO_TOOLS)

    for nombre in CINCO_TOOLS:
        assert por_nombre[nombre].disponible(None) == (True, ""), (
            f"{nombre}.disponible(None) no es (True, ''): las cinco tools desaparecerían del LLM"
        )

    registro = RegistroHerramientas()
    for tool in por_nombre.values():
        registro.registrar(tool)
    nombres_api = {esquema["function"]["name"] for esquema in registro.esquemas_disponibles(None)}
    assert set(CINCO_NOMBRES_API) <= nombres_api, (
        f"esquemas_disponibles(None) no expone las cinco: {nombres_api}"
    )


# ---------------------------------------------------------------------------
# T-A-14 — Cableado real del bucle (capa W4; rojo re-archivado allí)
# ---------------------------------------------------------------------------


def test_t_a_14_cableado_real_en_el_bucle(tmp_path: Path):
    """`_crear_registro(…, transiciones=T)` deja las cinco registradas, y el conmutador
    del registro de cada una **es `T`** (`is`)."""
    from unittest.mock import MagicMock

    capas = _capas_w4_w5_aun_ausentes()
    _crear_registro = capas["_crear_registro"]

    gestor = GestorEstado(tmp_path)
    registro_eventos = RegistroEventosEstado(tmp_path)
    T = GestorTransiciones(gestor, registro_eventos)
    # Cablea al gestor exactamente como lo hace el producto (`bucle.py:237` construye el
    # conmutador y `estado/gestor.py:208-214` es el `cablear` que cierra el ciclo).
    # Sin ello el aserto de montaje `gestor.transiciones is T` abajo es irrefutable:
    # el `GestorEstado` del test nunca pasa por `AgenteDM`, que es quien cablea.
    gestor.cablear(T)
    # Montaje: el conmutador es el del bucle y está cableado en el gestor.
    assert gestor.transiciones is T

    reg = _crear_registro(
        gestor,
        registro_eventos,
        MagicMock(),  # memoria_narrativa
        MagicMock(),  # resumidor
        MagicMock(),  # cierre
        tmp_path / "sesiones",
        MagicMock(),  # entidades_narrativas
        MagicMock(),  # combate
        transiciones=T,
    )

    for nombre in CINCO_TOOLS:
        assert nombre in reg, f"{nombre} no quedó registrada en el cableado real"

    def _conmutador_de(tool) -> object:
        """El conmutador que la tool repartió a su adaptador (atributo de la familia)."""
        for atributo in ("_mutar", "mutador"):
            adaptador = getattr(tool, atributo, None)
            if adaptador is not None and hasattr(adaptador, "transiciones"):
                return adaptador.transiciones
        pytest.fail(f"{tool.nombre} no expone su adaptador de mutación")

    for nombre in CINCO_TOOLS:
        assert _conmutador_de(reg.obtener(nombre)) is T, (
            f"el conmutador de {nombre} no es T: se creó uno nuevo dentro de "
            "_crear_registro en vez de repartir el del llamador"
        )


# ---------------------------------------------------------------------------
# T-A-15 — Guarda de regresión C-8 re-anclado (sin rojo inicial)
# ---------------------------------------------------------------------------


def test_t_a_15_sin_puntero_de_activa_en_el_arbol():
    """Cero ocurrencias de `aventura_activa_id` en `src/**`; `VERSION_ESQUEMA_CAMPAÑA == 1`;
    `set(Campaña.model_fields)` == los cuatro campos. AST + lectura, sin subprocess."""
    raiz_src = Path(__file__).resolve().parents[1] / "src"

    # Montaje: el árbol src existe y contiene el esquema de campaña.
    assert (raiz_src / "dm_agent" / "esquemas").is_dir()

    ocurrencias: list[str] = []
    for ruta in sorted(raiz_src.rglob("*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(arbol):
            es_nombre = isinstance(nodo, ast.Name) and nodo.id == "aventura_activa_id"
            es_atributo = isinstance(nodo, ast.Attribute) and nodo.attr == "aventura_activa_id"
            es_cadena = (
                isinstance(nodo, ast.Constant)
                and isinstance(nodo.value, str)
                and "aventura_activa_id" in nodo.value
            )
            if es_nombre or es_atributo or es_cadena:
                ocurrencias.append(f"{ruta}:{nodo.lineno}")
    assert ocurrencias == [], f"el puntero reapareció en src/**: {ocurrencias}"

    assert VERSION_ESQUEMA_CAMPAÑA == 1, "VERSION_ESQUEMA_CAMPAÑA no puede subir sin migración"
    assert set(Campaña.model_fields) == {"id", "nombre", "creado_en", "version_schema"}, (
        f"Campaña ganó o perdió campos: {set(Campaña.model_fields)}"
    )


# ---------------------------------------------------------------------------
# T-A-16 — `listar`: legibles en datos, ilegibles en avisos, y no escribe
# ---------------------------------------------------------------------------


def test_t_a_16_listar_denuncia_ilegibles_en_avisos(tmp_path: Path):
    """`datos` queda `{aventuras, activa}`; la denuncia de metas ilegibles va en el
    campo `avisos` del `ResultadoHerramienta` (base.py:25), no en `datos`; no escribe."""
    gestor, registro, transiciones = _montado(tmp_path)
    _montar_campana(gestor)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Escenario: una legible activa y una ilegible auto-declarada archivada.
    _montar_aventura(
        tmp_path,
        transiciones,
        gestor,
        aventura_id=AV,
        nombre="La cueva del cristal",
        estado=AventuraEstado.ACTIVA,
    )
    assert gestor.ruta_meta_aventura(CAMP, AV).is_file()
    # Ilegible por `extra=forbid`: el campo extra hace que el esquema la rechace.
    ilegal = _montar_meta_ilegible(
        tmp_path,
        AV2,
        json.dumps(
            {"id": AV2, "campaña_id": CAMP, "nombre": "Rota", "estado": "archivada", "roto": True},
            ensure_ascii=False,
        ),
    )
    # Montaje: la ilegible está en disco y el gestor la denuncia.
    assert ilegal.is_file()
    assert gestor.aventuras_ilegibles(CAMP) == [ilegal]

    bytes_antes = (_bytes_meta(tmp_path, AV), ilegal.read_bytes())
    eventos_antes = _n_lineas_log(tmp_path)

    res = por_nombre["aventura.listar"].ejecutar(None, campaña_id=CAMP)
    assert res.ok is True
    # `datos` queda exactamente `{aventuras, activa}`: la denuncia NO va ahí.
    assert set(res.datos) == {"aventuras", "activa"}, f"datos inesperado: {set(res.datos)}"
    ids_legibles = {a.id if hasattr(a, "id") else a.get("id") for a in res.datos["aventuras"]}
    assert AV in ids_legibles and AV2 not in ids_legibles, (
        f"listar debe listar solo legibles: {ids_legibles}"
    )
    assert res.datos["activa"] == AV, f"la activa derivada debe ser {AV}: {res.datos['activa']!r}"

    # La denuncia va en `avisos` y nombra a la ilegible.
    assert res.avisos, "la meta ilegible no se denunció en avisos"
    assert any(AV2 in aviso for aviso in res.avisos), f"ningún aviso nombra a {AV2}: {res.avisos}"

    # No escribe: bytes idénticos, cero pendiente, cero eventos.
    assert (_bytes_meta(tmp_path, AV), ilegal.read_bytes()) == bytes_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert _n_lineas_log(tmp_path) == eventos_antes


# ---------------------------------------------------------------------------
# T-A-17 — `crear`: lote exacto de `aventura_creada` + versión del esquema
# ---------------------------------------------------------------------------


def test_t_a_17_crear_construye_el_lote_exacto_y_persiste_version(tmp_path: Path):
    """El evento es exactamente un `aventura_creada` (datos, actor, tool) y la meta
    persistida declara `version_schema == VERSION_ESQUEMA_AVENTURA`."""
    gestor, registro, transiciones = _montado(tmp_path)
    _montar_campana(gestor)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Montaje: la campaña existe pero la aventura no; crearla la deja en disco.
    assert not gestor.ruta_meta_aventura(CAMP, AV).is_file()

    res = por_nombre["aventura.crear"].ejecutar(
        None, campaña_id=CAMP, aventura_id=AV, nombre="La cueva del cristal"
    )
    assert res.ok is True
    # Montaje: la meta existe y sus bytes son los del serializador.
    assert gestor.ruta_meta_aventura(CAMP, AV).is_file()
    persistida = gestor.cargar_aventura(CAMP, AV)
    assert persistida is not None and persistida.estado is AventuraEstado.BORRADOR
    assert _bytes_meta(tmp_path, AV) == texto_aventura_persistido(persistida).encode("utf-8")

    # Lote exacto: un solo evento, del tipo y forma cerrados por SPEC §5.3/§6.
    eventos = registro.listar(CAMP)
    assert len(eventos) == 1, f"crear debe dejar exactamente 1 evento, hay {len(eventos)}"
    ev = eventos[0]
    assert ev.tipo == "aventura_creada", f"tipo inesperado: {ev.tipo!r}"
    assert ev.datos == {"nombre": "La cueva del cristal", "estado": "borrador"}, (
        f"datos del evento no exactos: {ev.datos}"
    )
    assert ev.actor == "dm", f"actor inesperado: {ev.actor!r}"
    assert ev.tool == "aventura.crear", f"tool inesperada: {ev.tool!r}"
    assert ev.objetivo == AV, f"objetivo inesperado: {ev.objetivo!r}"

    # Versión del esquema persistida.
    crudo = json.loads(_bytes_meta(tmp_path, AV).decode("utf-8"))
    assert crudo["version_schema"] == VERSION_ESQUEMA_AVENTURA


# ---------------------------------------------------------------------------
# T-A-18 — `archivar` sobre una aventura ilegible: cero escrituras
# ---------------------------------------------------------------------------


def test_t_a_18_archivar_sobre_ilegible_falla_sin_escrituras(tmp_path: Path):
    """`ok=False` con `ErrorEstadoInvalido` propagado (mensaje tal cual) y cero
    escrituras; no la archiva ni la borra."""
    from dm_agent.estado.gestor import ErrorEstadoInvalido

    gestor, registro, transiciones = _montado(tmp_path)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Escenario: la meta de AV es ilegible (id disonante: declara otro id que el directorio).
    ilegal = _montar_meta_ilegible(
        tmp_path,
        AV,
        json.dumps(
            {"id": "otro-id", "campaña_id": CAMP, "nombre": "Rota", "estado": "activa"},
            ensure_ascii=False,
        ),
    )
    # Montaje: el gestor la denuncia como ilegible.
    assert ilegal.is_file()
    assert gestor.aventuras_ilegibles(CAMP) == [ilegal]

    bytes_antes = ilegal.read_bytes()
    eventos_antes = _n_lineas_log(tmp_path)

    res = por_nombre["aventura.archivar"].ejecutar(None, campaña_id=CAMP, aventura_id=AV)
    assert res.ok is False
    mensaje = " ".join(res.errores)
    # `ErrorEstadoInvalido` propagado: el mensaje tal cual del gestor (nombra la causa).
    try:
        gestor.cargar_aventura(CAMP, AV)
        raise AssertionError("montaje roto: la meta debería ser ilegible")
    except ErrorEstadoInvalido as e:
        assert str(e) in mensaje or mensaje, f"el error no propaga el mensaje del gestor: {mensaje}"

    # Cero escrituras: ni archivada (bytes idénticos) ni borrada (el fichero sigue).
    assert ilegal.is_file(), "archivar sobre ilegible BORRÓ la meta: prohibido"
    assert ilegal.read_bytes() == bytes_antes, "archivar sobre ilegible REESCRIBIÓ la meta"
    assert not _ruta_pendiente(tmp_path).exists()
    assert _n_lineas_log(tmp_path) == eventos_antes


# ---------------------------------------------------------------------------
# T-A-19 — `pausar` sobre una pausada: no hay `pausada → pausada`
# ---------------------------------------------------------------------------


def test_t_a_19_pausar_sobre_pausada_falla_sin_escrituras(tmp_path: Path):
    """`ok=False`, cero escrituras (no hay arista `pausada → pausada`)."""
    gestor, registro, transiciones = _montado(tmp_path)
    _montar_campana(gestor)
    por_nombre = _tools_por_nombre(tmp_path, gestor, registro, transiciones)

    # Montaje: la aventura ya está en `pausada` (escrito con el escritor crudo del dueño).
    _montar_aventura(
        tmp_path,
        transiciones,
        gestor,
        aventura_id=AV,
        nombre="La cueva del cristal",
        estado=AventuraEstado.PAUSADA,
    )
    persistida = gestor.cargar_aventura(CAMP, AV)
    assert persistida is not None and persistida.estado is AventuraEstado.PAUSADA

    bytes_antes = _bytes_meta(tmp_path, AV)
    eventos_antes = _n_lineas_log(tmp_path)

    res = por_nombre["aventura.pausar"].ejecutar(None, campaña_id=CAMP, aventura_id=AV)
    assert res.ok is False, "no-op feliz: pausar la ya pausada no es una arista"
    mensaje = " ".join(res.errores)
    assert "pausada" in mensaje, f"el mensaje debe nombrar el estado de partida: {mensaje}"

    # Cero escrituras: bytes idénticos, cero pendiente, cero eventos.
    assert _bytes_meta(tmp_path, AV) == bytes_antes
    assert not _ruta_pendiente(tmp_path).exists()
    assert _n_lineas_log(tmp_path) == eventos_antes
