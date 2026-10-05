"""R1-04 §7 / §6.3 / I-R1-04-1 — la campaña resuelta es estable durante toda la sesión (W5).

W5 es una wave de **verificación**: el producto lo dejó W4 (el resolver asigna `self.campaña_id`
una sola vez en `__init__` y retira el default `campana_demo`). Aquí se fija por tests el contrato
que W4 dejó, y se demuestra que es **sensible**: si alguien reasignara `self.campaña_id`, volviera a
resolver después del arranque o reintrodujera `campana_demo`, este banco se pone rojo.

Tres contratos y una guarda de regresión:

* **T-CLI-5 / I-R1-04-1 — estabilidad.** `self.campaña_id` se asigna **una sola vez** en el arranque
  y **nunca** se reasigna. El aserto es conductista (una lectura tras arrancar == la del arranque,
  y no cambia tras `nueva_sesion`/`continuar_ultima`/`_construir_agente` ni tras los comandos del
  REPL) **y** estructural (la línea legacy `self.campaña_id = self.proyecto.get(...)` ya no existe
  en `bucle.py`).
* **T-CLI-4 — ortogonalidad.** `--nueva`/`--continuar` **no** alteran la campaña resuelta: crean o
  retoman la **sesión**, no cambian de campaña. También se cubren los comandos `/nueva` y
  `/continuar`, que despachan a esos métodos.
* **T-CLI-3 — guarda de regresión.** `main([])` sigue arrancando sin `--campaña` y sin persistida
  (con `campaña_activa` en config y `storage_dir` temporal). Verde pre- y post-W4: **no** es un rojo
  y no se vende como tal.
* **Sin default.** Ningún camino de W5 puede acabar usando `campana_demo` como fallback implícito.

**Alcance del aserto estructural (N5 de la ronda 5):** es sobre la **línea legacy** de `bucle.py`,
no un barrido del árbol; `tests/test_cli.py:651` (preexistente) hace `sesion_interactiva.campaña_id = …`
por `object.__new__` y el plan **no** lo debilita.

**No se adelanta W6/D-13:** no se prueba el vínculo sesión↔campaña en la primera línea del JSONL, ni
el desajuste de `--continuar` con campaña distinta, ni se toca `Sesion.crear`.

Todos los casos usan `tmp_path` como `storage_dir`/`config_dir` con la config mínima que
`SesionInteractiva` exige (patrón de `tests/test_cli_campana.py` / `test_transicion_tools.py`) y un
`http_client` sin red. **No se lanza ningún subproceso.**
"""

from __future__ import annotations

import ast
import functools
import json
from pathlib import Path

import httpx
import pytest

from dm_agent import cli
from dm_agent.esquemas import Campaña
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.resolucion_campana import ResultadoResolucion
from dm_agent.estado.seleccion import ErrorResolucionCampaña, cargar_seleccion_de_campaña
from dm_agent.nucleo import bucle
from dm_agent.nucleo.bucle import SesionInteractiva, repl

#: El `src/` auditado se deriva de `__file__` (patrón `test_auditoria_rutas_mutacion.py:48`), no de
#: una ruta absoluta al workspace: así el rojo honesto de W5 se puede producir sobre una copia del
#: árbol revertida a pre-W4 en `/tmp`, sin que el banco lea el árbol post-W4 del workspace.
SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"
BUCLE = SRC / "nucleo" / "bucle.py"

REGISTRADA = "campana_registrada"
OTRA = "campana_otra"


class _SinRed(httpx.Client):
    """Transporte que hace visible cualquier intento de hablar con el LLM."""

    def request(self, *args, **kwargs):  # pragma: no cover - debe ser inalcanzable
        raise AssertionError("el arranque no puede hacer red")


def _escribir_config(tmp_path: Path, *, campaña_activa: str | None = REGISTRADA) -> Path:
    """Config mínima válida bajo `tmp_path/config`; `storage` apunta a `tmp_path`."""
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "local_prueba": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {
                        "endpoint": "local_prueba",
                        "modelo": "modelo-prueba",
                        "max_tokens": 256,
                        "temperatura": 0.7,
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    proyecto: dict[str, object] = {
        "nombre": "prueba",
        "perfil_por_defecto": "rapido",
        "rutas": {"storage": str(tmp_path)},
    }
    if campaña_activa is not None:
        proyecto["campaña_activa"] = campaña_activa
    (config / "proyecto.json").write_text(
        json.dumps(proyecto, ensure_ascii=False), encoding="utf-8"
    )
    return config


def _registrar(storage: Path, campaña_id: str) -> None:
    """Monta una campaña **registrada**: `meta.json` válido por el escritor del dueño."""
    gestor = GestorEstado(storage)
    campaña = Campaña(id=campaña_id, nombre=f"Campaña {campaña_id}")
    gestor.escribir_meta_por_texto(campaña_id, texto_meta_persistido(campaña))


def _inicializar(storage: Path, campaña_id: str) -> None:
    """Bootstrapea la campaña (M v2 + sesión inicial) para dejarla CURRENT (admitida).

    W4-A1=A: una campaña registrada sin `M` (clase B) ya no pasa el gate de admisión. Los
    contratos de estabilidad de campaña/sesión necesitan una campaña current.
    """
    from dm_agent.estado.coordinador import (
        CoordinadorUnidad,
        EjecutorReplayReal,
        bootstrap_clase_a,
    )

    co = CoordinadorUnidad(
        storage, campaña_id, ejecutor_replay=EjecutorReplayReal(storage, campaña_id)
    )
    bootstrap_clase_a(co, timestamp="2026-01-01T00:00:00+00:00")


def _arrancar(tmp_path: Path, **kwargs: object) -> SesionInteractiva:
    """Construye `SesionInteractiva` con dirs inyectados; sin red, sin config del repo."""
    return SesionInteractiva(
        config_dir=_escribir_config(
            tmp_path,
            campaña_activa=kwargs.pop("campaña_activa", REGISTRADA),  # type: ignore[arg-type]
        ),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        **kwargs,  # type: ignore[arg-type]
    )


def _asignaciones_a_campana_id(arbol: ast.Module) -> list[int]:
    """Líneas donde se **asigna** `self.campaña_id` (no donde se lee).

    Se recorren los `Assign`/`AnnAssign` cuyo objetivo es un `Attribute` `self.campaña_id`. Un
    simple `self.campaña_id` leído (p. ej. dentro de una llamada) no es un `Attribute` como
    **objetivo** de asignación, así que no aparece: el conteo mide escrituras, no menciones.
    """
    lineas: list[int] = []
    for nodo in ast.walk(arbol):
        objetivos: list[ast.expr] = []
        if isinstance(nodo, ast.Assign):
            objetivos = list(nodo.targets)
        elif isinstance(nodo, ast.AnnAssign):
            objetivos = [nodo.target] if nodo.value is not None else []
        elif isinstance(nodo, ast.AugAssign):
            objetivos = [nodo.target]
        if any(_es_self_campana_id(objetivo) for objetivo in objetivos):
            lineas.append(nodo.lineno)
    return sorted(lineas)


def _es_self_campana_id(nodo: ast.expr) -> bool:
    return (
        isinstance(nodo, ast.Attribute)
        and nodo.attr == "campaña_id"
        and isinstance(nodo.value, ast.Name)
        and nodo.value.id == "self"
    )


# -- T-CLI-5 / I-R1-04-1: estabilidad de `self.campaña_id` ---------------------


def test_t_cli_5_la_campana_resuelta_no_cambia_tras_nueva_y_continuar(tmp_path: Path) -> None:
    """T-CLI-5 (I-R1-04-1): `self.campaña_id` se lee igual antes y después de crear/retomar sesión.

    Se resuelve `REGISTRADA` por `--campaña`, se lee el id, y se ejercita la secuencia que crea o
    retoma sesión: `nueva_sesion` y `continuar_ultima`. El id tiene que ser el mismo en las tres
    lecturas. Si un consumidor reasignara `self.campaña_id` desde config/legacy, esta prueba se
    pondría roja.
    """
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    al_arrancar = ctx.campaña_id
    assert al_arrancar == REGISTRADA

    ctx.nueva_sesion()
    tras_nueva = ctx.campaña_id
    ctx.continuar_ultima()
    tras_continuar = ctx.campaña_id

    assert tras_nueva == al_arrancar
    assert tras_continuar == al_arrancar


def test_t_cli_5_la_campana_no_cambia_al_construir_el_agente(tmp_path: Path) -> None:
    """T-CLI-5: `_construir_agente` **consume** `self.campaña_id`; no lo reasigna.

    `_construir_agente` pasa `campaña_id=self.campaña_id` a `AgenteDM`. Se comprueba que la lectura
    del contexto antes y después es la misma, y además que el agente recibió ese mismo id (el
    consumidor ve el id resuelto, no otro).
    """
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    ctx.nueva_sesion()

    assert ctx.campaña_id == REGISTRADA
    assert ctx.agente is not None
    assert ctx.agente.campaña_id == REGISTRADA


def test_t_cli_5_el_id_no_cambia_tras_los_comandos_del_repl(tmp_path: Path) -> None:
    """T-CLI-5: `/nueva` y `/continuar` (comandos del REPL) tampoco cambian la campaña.

    Los comandos despachan a `nueva_sesion`/`info_sesion`; se ejecutan por `repl` con `leer`/`escribir`
    inyectados (sin subproceso) y se comprueba que la campaña resuelta sobrevive a la secuencia.
    """
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    entradas = iter(["/nueva", "/continuar", "/salir"])
    salidas: list[str] = []

    def _leer(_prompt: str = "") -> str:
        return next(entradas)

    codigo = repl(ctx, leer=_leer, escribir=salidas.append)

    assert codigo == 0
    assert ctx.campaña_id == REGISTRADA
    # Aserto de montaje: los comandos se despacharon (hubo una sesión nueva y un `info_sesion`).
    assert any("Sesión nueva" in s for s in salidas)
    assert any("Sesión activa" in s for s in salidas)


def test_t_cli_5_la_linea_legacy_del_default_ya_no_existe() -> None:
    """T-CLI-5 (estructural, §6.3): `self.campaña_id = self.proyecto.get(...)` ya no está.

    Es el aserto que no depende del happy path: la línea legacy que cableaba el default
    `campana_demo` desde `proyecto.json` **desaparece** de `bucle.py`. Se busca por AST el
    `Assign` cuyo valor es `self.proyecto.get(...)` sobre la clave `campaña_activa`, de modo que
    reformatear o mover la línea no lo esconde.
    """
    arbol = ast.parse(BUCLE.read_text(encoding="utf-8"), filename=str(BUCLE))

    legacy: list[int] = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Assign):
            continue
        if not any(_es_self_campana_id(t) for t in nodo.targets):
            continue
        valor = nodo.value
        if (
            isinstance(valor, ast.Call)
            and isinstance(valor.func, ast.Attribute)
            and valor.func.attr == "get"
            and isinstance(valor.func.value, ast.Attribute)
            and valor.func.value.attr == "proyecto"
        ):
            legacy.append(nodo.lineno)

    assert legacy == [], f"la línea legacy del default sigue en bucle.py: líneas {legacy}"


def test_t_cli_5_hay_una_sola_asignacion_productiva_a_campana_id() -> None:
    """T-CLI-5 (estructural): `bucle.py` asigna `self.campaña_id` **una sola vez**.

    I-R1-04-1 es «una asignación y cero reasignaciones». Contar solo los `Assign`/`AnnAssign` cuyo
    **objetivo** es `self.campaña_id` mide escrituras, no lecturas: los 18 consumidores leen
    (`self.campaña_id` dentro de una llamada o un f-string) y no aparecen. Si alguien añadiera una
    segunda asignación —en `nueva_sesion`, en un comando del REPL, donde sea—, el conteo subiría.
    """
    arbol = ast.parse(BUCLE.read_text(encoding="utf-8"), filename=str(BUCLE))

    asignaciones = _asignaciones_a_campana_id(arbol)

    # Aserto de montaje: el aserto no es vacuo porque el fichero **sí** asigna `self.campaña_id`
    # (la línea del resolver). Un `[]` sería un fichero sin la asignación, no una virtud.
    assert len(asignaciones) == 1, (
        f"se esperaba exactamente una asignación a self.campaña_id y hay {len(asignaciones)}: "
        f"líneas {asignaciones}"
    )


def test_t_cli_5_el_resolver_corre_exactamente_una_vez_por_arranque(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-CLI-5 (corrección F1): el resolver se invoca **exactamente una vez** en todo el arranque.

    Las pruebas anteriores leen `ctx.campaña_id`, pero un consumidor que **volviera a resolver**
    después del arranque y usara el id re-resuelto (p. ej. guardándolo en otro atributo, o
    pasándolo a `_construir_agente`) dejaría `self.campaña_id` intacto y pasaría todas: el id leído
    sería el del arranque aunque la sesión/el agente operaran con otro. Aquí se cuenta el número de
    llamadas al resolver con un espía sobre el símbolo que usa `bucle` y se exige **una sola**.

    Se ejercita el ciclo de vida completo: construcción (1 llamada esperada) → `nueva_sesion` →
    `continuar_ultima` → comandos `/nueva` y `/continuar` del REPL. Cualquier resolución adicional
    posterior haría subir el contador. El aserto de montaje fija que la construcción **sí** resolvió
    (contador ≥ 1), para que un espía que no intercepte nada no dé un verde vacuo.
    """
    _registrar(tmp_path, REGISTRADA)

    llamadas: list[str | None] = []
    resolver_real = bucle.resolver_campaña

    def _resolver_espiado(*args: object, **kwargs: object):
        resultado = resolver_real(*args, **kwargs)  # type: ignore[arg-type]
        llamadas.append(getattr(resultado, "campaña_id", None))
        return resultado

    monkeypatch.setattr(bucle, "resolver_campaña", _resolver_espiado)

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    # Aserto de montaje: el arranque resolvió (el espía interceptó la llamada de `__init__`).
    assert llamadas == [REGISTRADA], f"el arranque no resolvió como se esperaba: {llamadas!r}"

    ctx.nueva_sesion()
    ctx.continuar_ultima()
    entradas = iter(["/nueva", "/continuar", "/salir"])
    repl(ctx, leer=lambda _p="": next(entradas), escribir=lambda _s: None)

    # Ni crear/retomar sesión ni los comandos del REPL vuelven a resolver.
    assert llamadas == [REGISTRADA], (
        f"el resolver corrió más de una vez ({len(llamadas)} llamadas): {llamadas!r}"
    )
    assert ctx.campaña_id == REGISTRADA


def test_t_cli_5_el_agente_recibe_el_id_del_arranque_no_una_reresolucion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-CLI-5 (corrección F1, 2ª ronda): un consumidor que **re-resuelva** recibiría `OTRA`.

    Complementa al contador de llamadas desde el lado conductista, y discrimina de verdad: se
    sustituye `bucle.resolver_campaña` **después** de construir el contexto por un doble que
    devuelve `OTRA` (vía `persistida`), de modo que cualquier resolución adicional posterior
    observaría `OTRA`. Se exige que los consumidores —`ctx.campaña_id` y el `AgenteDM` construido
    por `nueva_sesion`— sigan usando `REGISTRADA`. Una re-resolución real (p. ej. dentro de
    `_construir_agente`) leería `OTRA` y pondría **esta** prueba roja.

    Por qué **no** basta con reescribir `proyecto.json` (intento anterior, vacuo): `ctx.proyecto`
    ya está cargado en memoria y no cambia, y el arranque explícito ya **persistió**
    `seleccion_campana.json`, cuyo paso 2 antecede a la config; aun re-resolviendo, el id seguiría
    siendo `REGISTRADA` y el verde sería indiferente a la mutación. El doble de este test sí cambia
    el **resultado** de una resolución adicional, así que la mutación no puede pasar desapercibida.
    """
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    config = _escribir_config(tmp_path, campaña_activa=REGISTRADA)
    ctx = SesionInteractiva(
        config_dir=config, http_client=_SinRed(), storage_dir=tmp_path, campaña=REGISTRADA
    )
    assert ctx.campaña_id == REGISTRADA

    # Aserto de montaje: el artefacto persistido existe (paso 2), de modo que una re-resolución
    # «normal» seguiría dando REGISTRADA; el doble se salta esa precedencia a propósito para que
    # una segunda resolución sea observable como OTRA.
    assert cargar_seleccion_de_campaña(tmp_path) is not None

    def _resolver_doble(*args: object, **kwargs: object) -> ResultadoResolucion:
        return ResultadoResolucion(OTRA, "persistida")

    monkeypatch.setattr(bucle, "resolver_campaña", _resolver_doble)

    ctx.nueva_sesion()

    assert ctx.campaña_id == REGISTRADA
    assert ctx.agente is not None
    assert ctx.agente.campaña_id == REGISTRADA


# -- T-CLI-4: ortogonalidad con `--nueva` / `--continuar` ------------------------


def test_t_cli_4_campana_explicita_mas_nueva_mantiene_la_campana_resuelta(tmp_path: Path) -> None:
    """T-CLI-4: `--campaña X --nueva` resuelve `X` y crea la sesión **bajo** `X`, sin cambiarla.

    `--nueva` es ortogonal a la selección de campaña (§1.3): crea la **sesión**, no elige campaña.
    Se comprueba que la campaña resuelta sigue siendo `X` y que la sesión creada vive en el storage
    del proyecto de `X` (no hay una segunda semántica de selección en `--nueva`).
    """
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    mensaje = ctx.nueva_sesion()

    assert ctx.campaña_id == REGISTRADA
    assert ctx.sesion is not None
    assert ctx.sesion.ruta.parent == ctx.dir_sesiones
    assert "Sesión nueva" in mensaje


def test_t_cli_4_continuar_no_cambia_la_campana_resuelta(tmp_path: Path) -> None:
    """T-CLI-4: `--continuar` retoma la última sesión sin tocar la campaña resuelta.

    Se crea una sesión con `nueva_sesion`, se arranca de nuevo con `--campaña X` y se llama a
    `continuar_ultima`: la campaña tiene que seguir siendo `X` y la sesión retomada la anterior.
    """
    _registrar(tmp_path, REGISTRADA)
    ctx_previo = _arrancar(tmp_path, campaña=REGISTRADA)
    ctx_previo.nueva_sesion()
    assert ctx_previo.sesion is not None
    sesion_previa = ctx_previo.sesion.id

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    mensaje = ctx.continuar_ultima()

    assert ctx.campaña_id == REGISTRADA
    assert ctx.sesion is not None
    assert ctx.sesion.id == sesion_previa
    assert "Continuando sesión" in mensaje


def test_t_cli_4_la_campana_resuelta_por_config_no_la_mueve_nueva_sesion(tmp_path: Path) -> None:
    """T-CLI-4: sin `--campaña`, la campaña resuelta por config (paso 3) tampoco la mueve `--nueva`.

    El id lo decide el resolver en el arranque (aquí por la vía legacy de `campaña_activa`);
    crear una sesión después no lo re-resuelve ni lo cambia. La campaña es CURRENT (con `M`)
    para que W4 la admita: la resolución legacy no basta (W4-A1=A).
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña_activa=REGISTRADA)

    assert ctx.campaña_id == REGISTRADA
    ctx.nueva_sesion()

    assert ctx.campaña_id == REGISTRADA


# -- Sin default: `campana_demo` no reaparece por ningún camino ------------------


def test_sin_fuentes_no_hay_default_campana_demo(tmp_path: Path) -> None:
    """La ausencia total de fuentes es **error**, no un `campana_demo` cableado (D-6, §6.3).

    Si el arranque cayera a un default, funcionaría «por casualidad» con una campaña fantasma. El
    aserto nombra el literal prohibido para que el fallo, si reapareciera, sea explícito.
    """
    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        _arrancar(tmp_path, campaña_activa=None)

    assert "campana_demo" not in str(excinfo.value)


def test_una_campana_real_llamada_campana_demo_no_se_usa_sin_ser_resuelta(tmp_path: Path) -> None:
    """Aunque exista una campaña **llamada** `campana_demo`, no se usa salvo que se resuelva.

    Es el contraste del default retirado: el nombre `campana_demo` no tiene ningún poder por sí
    mismo. Con la campaña `campana_demo` registrada pero sin `--campaña` (y con `campaña_activa`
    apuntando a otra), la campaña resuelta es la de config, **no** `campana_demo`.
    """
    _registrar(tmp_path, "campana_demo")
    _registrar(tmp_path, OTRA)

    ctx = _arrancar(tmp_path, campaña_activa=OTRA)

    assert ctx.campaña_id == OTRA
    assert ctx.campaña_id != "campana_demo"


def test_una_campana_real_llamada_campana_demo_se_usa_si_se_selecciona(tmp_path: Path) -> None:
    """Contraste inverso: `--campaña campana_demo` **sí** la usa; no es una palabra reservada.

    El nombre no está prohibido: es solo que no tiene un rol implícito. Seleccionada explícitamente,
    se resuelve como cualquier otra campaña registrada.
    """
    _registrar(tmp_path, "campana_demo")

    ctx = _arrancar(tmp_path, campaña="campana_demo")

    assert ctx.campaña_id == "campana_demo"


# -- T-CLI-3: guarda de regresión de `main([])` ---------------------------------


def test_t_cli_3_main_arranca_sin_campana_ni_persistida(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-CLI-3 (guarda de regresión): `main([])` sigue arrancando sin `--campaña` ni persistida.

    Verde pre- y post-W4 por construcción: la campaña sale del paso 3 (`campaña_activa` en config).
    **No** es un rojo de W5 y no se vende como tal. Se sustituye `cli.SesionInteractiva` por un
    parcial con los dirs del test (mismo patrón que `tests/test_cli_campana.py`) y `cli.repl` por un
    no-op, de modo que se ejercita el camino productivo de `main` (parser + `try` + despacho) sin
    subproceso.
    """
    _registrar(tmp_path, REGISTRADA)
    config = _escribir_config(tmp_path, campaña_activa=REGISTRADA)
    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    codigo = cli.main([])

    assert codigo == 0
    # Sin `--campaña` no se persiste el artefacto: la vía es la legacy (paso 3), que no escribe.
    assert cargar_seleccion_de_campaña(tmp_path) is None


def test_t_cli_3_main_resuelve_la_campana_de_config_y_la_fija(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T-CLI-3 ampliado: `main([])` fija la campaña de config en el `ctx` que construye.

    El `main` no expone el `ctx`, así que se intercepta el objeto construido capturando el parcial
    de `SesionInteractiva`. Se comprueba que la campaña resuelta sin flag es la de `campaña_activa`.
    """
    _registrar(tmp_path, REGISTRADA)
    config = _escribir_config(tmp_path, campaña_activa=REGISTRADA)
    capturado: list[SesionInteractiva] = []

    def _factory(**kwargs: object) -> SesionInteractiva:
        ctx = SesionInteractiva(
            config_dir=config, http_client=_SinRed(), storage_dir=tmp_path, **kwargs
        )
        capturado.append(ctx)
        return ctx

    monkeypatch.setattr(cli, "SesionInteractiva", _factory)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    assert cli.main([]) == 0
    assert len(capturado) == 1
    # Aserto de montaje: se construyó el objeto y se le fijó la campaña de config.
    assert capturado[0].campaña_id == REGISTRADA


def _capturar_ctx_de_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, campaña_activa: str
) -> list[SesionInteractiva]:
    """Ejecuta el camino real de `cli.main` capturando el `ctx` construido.

    Sustituye `cli.SesionInteractiva` por una factory que **reenvía los kwargs del camino
    productivo** (incluido `campaña=`) al constructor real con los dirs del test, y `cli.repl` por
    un no-op. Devuelve la lista donde la factory apila los objetos construidos.
    """
    config = _escribir_config(tmp_path, campaña_activa=campaña_activa)
    capturado: list[SesionInteractiva] = []

    def _factory(**kwargs: object) -> SesionInteractiva:
        ctx = SesionInteractiva(
            config_dir=config, http_client=_SinRed(), storage_dir=tmp_path, **kwargs
        )
        capturado.append(ctx)
        return ctx

    monkeypatch.setattr(cli, "SesionInteractiva", _factory)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)
    return capturado


def test_t_cli_4_main_campana_mas_nueva_gana_a_la_config(tmp_path: Path, monkeypatch) -> None:
    """T-CLI-4 (corrección F2): `cli.main(["--campaña", X, "--nueva"])` conserva X aunque la
    config apunte a OTRA campaña.

    Las pruebas directas daban a la fuente explícita y a la de config el **mismo** id, así que una
    mutación del camino de `main`/`--nueva` que re-seleccionara la campaña desde config (`OTRA`)
    pasaba inadvertida. Aquí la config apunta a `OTRA` distinto de la explícita `REGISTRADA`: si
    `main` o `--nueva` re-seleccionara desde config, el `ctx` capturado tendría `OTRA` y la prueba
    sería roja. No aserta nada sobre la sesión/JSONL (eso es W6/D-13).
    """
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    capturado = _capturar_ctx_de_main(tmp_path, monkeypatch, campaña_activa=OTRA)

    codigo = cli.main(["--campaña", REGISTRADA, "--nueva"])

    assert codigo == 0
    assert len(capturado) == 1
    # Aserto de montaje: la fuente de config era OTRA (la explícita tiene que ganarle).
    assert capturado[0].proyecto.get("campaña_activa") == OTRA
    assert capturado[0].campaña_id == REGISTRADA


def test_t_cli_4_main_campana_mas_continuar_gana_a_la_config(tmp_path: Path, monkeypatch) -> None:
    """T-CLI-4 (corrección F2): `cli.main(["--campaña", X, "--continuar"])` conserva X aunque la
    config apunte a OTRA campaña.

    Espejo del anterior por la rama `--continuar`: la campaña resuelta al arrancar es la explícita
    y retomar la última sesión no la re-selecciona desde config. Se crea una sesión previa para que
    `continuar_ultima` tome la rama de sesión existente; no se aserta nada sobre el JSONL ni sobre
    el vínculo sesión↔campaña (W6/D-13).
    """
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    ctx_previo = _arrancar(tmp_path, campaña=REGISTRADA)
    ctx_previo.nueva_sesion()

    capturado = _capturar_ctx_de_main(tmp_path, monkeypatch, campaña_activa=OTRA)

    codigo = cli.main(["--campaña", REGISTRADA, "--continuar"])

    assert codigo == 0
    assert len(capturado) == 1
    assert capturado[0].proyecto.get("campaña_activa") == OTRA
    assert capturado[0].campaña_id == REGISTRADA


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
