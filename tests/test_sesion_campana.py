"""R1-04 §5.6.1 / D-13 — vínculo sesión↔campaña y desajuste de `--continuar` (W6).

W6 materializa la decisión cerrada **D-13**: el `.jsonl` de una sesión nueva empieza por un
**registro de apertura** (`{"tipo": "sesion", "campaña_id": <id>}`), escrito por `Sesion.crear`
**solo** cuando el fichero **no existía** y se le pasó una campaña. Con ese vínculo, el borde de
arranque (`continuar_ultima`) puede **comparar** la campaña de la sesión con la resuelta y **no
reinterpretar** una sesión bajo otra campaña (§5.6.1).

La semántica del desajuste está cerrada por la SPEC y no se inventa aquí:

* sesión **con** campaña ≠ campaña resuelta ⇒ `ErrorResolucionCampaña` accionable, **no** se abre;
* sesión **sin** registro de apertura (pre-R1-04) ⇒ **aviso por stderr** y se continúa;
* mismo id ⇒ continúa normal;
* registro de apertura **corrupto** (afirma ser de R1-04 sin `campaña_id` válido) ⇒ error, **no** se
  reinterpreta como histórica.

**Compatibilidad interna (R-PLAN-2).** `Sesion.crear` conserva `campaña_id: str | None = None`
**solo** como excepción de API interna para los callers históricos de test: un `None` **no** escribe
cabecera y **no** es un modo productivo. La guarda **T-CLI-14** cierra el hueco de que un camino
productivo nuevo naciera sin campaña, por AST (a) y por conducta (b).

Todos los casos usan `tmp_path`; **no se lanza ningún subproceso**. Los imports son a nivel de
módulo. La invariante «primera línea» y la no-mutación del desajuste se prueban de forma
**determinista y sin concurrencia**: se monta el estado con escrituras directas y se compara el
contenido byte a byte, en vez de reproducir una carrera con hilos (un test de carrera mal acotado
puede colgar pytest, y aquí no aporta poder de detección que estos asertos no den).
"""

from __future__ import annotations

import ast
import functools
import io
import json
import os
from contextlib import redirect_stderr
from pathlib import Path

import httpx
import pytest

import dm_agent.persistencia.sesion as modulo_sesion
from dm_agent import cli
from dm_agent.esquemas import Campaña
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.seleccion import ErrorResolucionCampaña, ruta_seleccion
from dm_agent.nucleo.bucle import SesionInteractiva, repl
from dm_agent.persistencia.sesion import ErrorSesionInvalida, Sesion

#: El `src/` auditado se deriva de `__file__`, no de una ruta absoluta al workspace: así la guarda
#: T-CLI-14 lee el árbol bajo prueba y no contamina con otra copia.
SRC = Path(__file__).resolve().parents[1] / "src" / "dm_agent"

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
    """Bootstrapea la campaña (M v2 + sesión inicial) para aislar el contrato T-CLI-9.

    Desde W11 el arranque bootstrapea una campaña fresh por campaña objetivo (F2): si el
    target no tuviera `M`, el constructor crearía su sesión inicial y `Sesion.ultima`
    dejaría de ver la sesión ajena que estos tests quieren comparar. Inicializar el
    target deja el escenario del desajuste intacto y sin bootstrap en el constructor.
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


def _lineas(ruta: Path) -> list[str]:
    return ruta.read_text(encoding="utf-8").splitlines()


# -- Creación: el vínculo nace con la sesión (D-13, «primera línea») ------------


def test_la_primera_linea_de_una_sesion_nueva_es_el_registro_de_apertura(tmp_path: Path) -> None:
    """D-13: la sesión nueva **empieza** por `{"tipo": "sesion", "campaña_id": <resuelto>}`.

    No es «una entrada posterior»: la asociación nace con la sesión. Se comprueba el orden y que el
    primer registro es el de apertura, y que es el **único** registro de apertura.
    """
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    ctx.nueva_sesion()
    assert ctx.sesion is not None

    lineas = _lineas(ctx.sesion.ruta)
    # Aserto de montaje: la sesión nueva tiene contenido.
    assert lineas, "la sesión nueva no tiene ninguna línea"
    primera = json.loads(lineas[0])
    assert primera["tipo"] == "sesion"
    assert primera["campaña_id"] == REGISTRADA
    # Y no aparece **solo** en una línea posterior: exactamente un registro de apertura.
    assert [json.loads(ln)["tipo"] for ln in lineas].count("sesion") == 1


def test_nueva_sesion_pasa_la_campana_resuelta_a_crear(tmp_path: Path, monkeypatch) -> None:
    """`nueva_sesion` transmite `self.campaña_id` a `Sesion.crear` (contrato §5.6.1/PLAN Step 3)."""
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    capturado: list[object] = []
    crear_real = Sesion.crear

    def _crear_espiado(dir_sesiones, id=None, campaña_id=None):
        capturado.append(campaña_id)
        return crear_real(dir_sesiones, id=id, campaña_id=campaña_id)

    monkeypatch.setattr("dm_agent.nucleo.bucle.Sesion.crear", _crear_espiado)

    ctx.nueva_sesion()

    assert capturado == [REGISTRADA]


def test_el_jsonl_contiene_campana_id_y_coincide_con_la_resuelta(tmp_path: Path) -> None:
    """El `campaña_id` del JSONL es **exactamente** el resuelto, no otro ni solo no nulo."""
    _registrar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    ctx = _arrancar(tmp_path, campaña=OTRA)

    ctx.nueva_sesion()
    assert ctx.sesion is not None

    assert json.loads(_lineas(ctx.sesion.ruta)[0])["campaña_id"] == OTRA


def test_continuar_ultima_delegando_en_nueva_sesion_escribe_la_cabecera(tmp_path: Path) -> None:
    """`continuar_ultima` sin sesión previa delega en `nueva_sesion` ⇒ también lleva cabecera."""
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    ctx.continuar_ultima()
    assert ctx.sesion is not None
    assert json.loads(_lineas(ctx.sesion.ruta)[0])["campaña_id"] == REGISTRADA


def test_un_fichero_existente_no_gana_una_segunda_cabecera(tmp_path: Path) -> None:
    """§5.6.1: si el fichero ya existe, `Sesion.crear` **no** reescribe ni añade otra cabecera."""
    sesiones = tmp_path / "sesiones"
    primera = Sesion.crear(sesiones, id="s1", campaña_id=REGISTRADA)
    contenido_antes = primera.ruta.read_text(encoding="utf-8")

    # Segunda llamada sobre el MISMO id/fichero: no debe añadir nada.
    Sesion.crear(sesiones, id="s1", campaña_id=OTRA)

    contenido_despues = primera.ruta.read_text(encoding="utf-8")
    assert contenido_despues == contenido_antes
    lineas = contenido_despues.splitlines()
    assert len(lineas) == 1
    assert json.loads(lineas[0])["campaña_id"] == REGISTRADA


def test_crear_sin_campana_no_escribe_cabecera_compatibilidad_interna(tmp_path: Path) -> None:
    """`campaña_id=None` (excepción de API interna) ⇒ **sin** cabecera: fichero vacío.

    Es la compatibilidad que mantiene verdes a los callers históricos (montaje de escenario). No es
    un modo productivo: el camino productivo (`nueva_sesion`) siempre pasa `self.campaña_id`.
    """
    sesiones = tmp_path / "sesiones"
    sesion = Sesion.crear(sesiones, id="historica")

    assert sesion.ruta.read_text(encoding="utf-8") == ""
    assert len(sesion) == 0


def test_el_lector_de_apertura_extrae_la_campana_y_none_si_no_existe(tmp_path: Path) -> None:
    """El helper de lectura devuelve la campaña del registro de apertura o `None` si no hay."""
    sesiones = tmp_path / "sesiones"
    con_campaña = Sesion.crear(sesiones, id="con", campaña_id=REGISTRADA)
    sin_campaña = Sesion.crear(sesiones, id="sin")

    assert con_campaña.campaña_de_apertura() == REGISTRADA
    assert sin_campaña.campaña_de_apertura() is None


def test_una_linea_corrupta_al_final_no_rompe_la_decision(tmp_path: Path) -> None:
    """El lector mira **solo la primera línea**: una cola corrupta no lo hace reventar.

    Si `campaña_de_apertura` recorriera el historial entero, una línea truncada al final (una caída
    a mitad de `_append`) levantaría `JSONDecodeError` en vez de decidir la campaña de la sesión.
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-colacorrupta.jsonl"
    ruta.write_text(
        json.dumps({"tipo": "sesion", "campaña_id": REGISTRADA}) + "\n{esto no es json\n",
        encoding="utf-8",
    )

    assert Sesion.cargar(ruta).campaña_de_apertura() == REGISTRADA


# -- T-CLI-9: `--continuar` con campaña distinta ⇒ error, no abre ---------------


def test_t_cli_9_continuar_con_campana_distinta_es_error(tmp_path: Path) -> None:
    """T-CLI-9: sesión de campaña `OTRA` y arranque con `REGISTRADA` ⇒ `ErrorResolucionCampaña`.

    No se reinterpreta la sesión bajo otra campaña ni se abre. El mensaje es accionable (nombra las
    dos campañas y qué hacer).
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    Sesion.crear(tmp_path / "sesiones", id="s-otra", campaña_id=OTRA)

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        ctx.continuar_ultima()

    mensaje = str(excinfo.value)
    assert OTRA in mensaje
    assert REGISTRADA in mensaje
    # No hay reinterpretación silenciosa: la campaña del ctx sigue siendo la resuelta.
    assert ctx.campaña_id == REGISTRADA


def test_t_cli_9_el_desajuste_no_muta_el_jsonl_ni_crea_sesion(tmp_path: Path) -> None:
    """El desajuste **no** toca la sesión: bytes idénticos, sin sesión nueva, sin `sesion` en ctx."""
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    previa = Sesion.crear(tmp_path / "sesiones", id="s-previa", campaña_id=OTRA)
    previa.registrar_usuario("hola")
    bytes_antes = previa.ruta.read_bytes()
    ficheros_antes = sorted(p.name for p in (tmp_path / "sesiones").glob("*.jsonl"))

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    with pytest.raises(ErrorResolucionCampaña):
        ctx.continuar_ultima()

    assert previa.ruta.read_bytes() == bytes_antes
    assert sorted(p.name for p in (tmp_path / "sesiones").glob("*.jsonl")) == ficheros_antes
    assert ctx.sesion is None


def test_t_cli_9_mensaje_y_return_2_sin_traza_por_cli(tmp_path: Path, monkeypatch, capsys) -> None:
    """T-CLI-9 (C-15): el error del desajuste sale como mensaje + `return 2`, **sin** traza."""
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    _registrar(tmp_path, OTRA)
    Sesion.crear(tmp_path / "sesiones", id="s-otra", campaña_id=OTRA)
    config = _escribir_config(tmp_path, campaña_activa=REGISTRADA)
    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    codigo = cli.main(["--continuar"])

    capturado = capsys.readouterr()
    assert codigo == 2
    assert "No se pudo iniciar" in capturado.out
    assert "Traceback" not in capturado.out
    assert "Traceback" not in capturado.err


def test_un_registro_de_apertura_corrupto_no_se_reinterpreta_como_historico(
    tmp_path: Path,
) -> None:
    """Una sesión que **afirma** ser de R1-04 con `campaña_id` roto ⇒ error, no «histórica».

    `{"tipo": "sesion"}` sin un `campaña_id` válido no es una sesión pre-R1-04 (esa **no** trae
    registro de apertura): es una sesión de R1-04 con el vínculo corrupto. Tratarla como histórica
    (aviso y continuar) sería abrirla bajo otra campaña — la reinterpretación silenciosa que D-13
    prohíbe.
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True, exist_ok=True)
    (sesiones / "s-rota.jsonl").write_text('{"tipo": "sesion"}\n', encoding="utf-8")

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña):
        ctx.continuar_ultima()
    # No se abre: la sesión corrupta no queda como activa.
    assert ctx.sesion is None


def test_una_primera_linea_truncada_no_se_reinterpreta_como_historica(tmp_path: Path) -> None:
    """F1: una primera línea **no íntegra** (prefijo de una escritura corta) ⇒ error, no histórica.

    Reproduce el defecto medido: `campaña_de_apertura` clasificaba una primera línea no parseable
    como `None` (pre-R1-04) y el borde continuaba **bajo otra campaña** — la reinterpretación
    silenciosa que D-13/§5.6.1 prohíben. Una línea sin salto de línea final es un prefijo, no un
    registro: se denuncia.
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-truncada.jsonl"
    ruta.write_text('{"tipo": "sesion", "campa', encoding="utf-8")

    lectura = Sesion.cargar(ruta)
    with pytest.raises(ErrorSesionInvalida):
        lectura.campaña_de_apertura()


def test_una_primera_linea_no_json_completa_no_se_reinterpreta_como_historica(
    tmp_path: Path,
) -> None:
    """F1: una primera línea **completa** que no es JSON ⇒ error, no histórica.

    Un `.jsonl` escribe un registro JSON por línea: una línea íntegra que no parsea es corrupción.
    Clasificarla como pre-R1-04 la abriría bajo otra campaña. Se prueba también la variante JSON que
    no es objeto (una lista).
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    no_json = sesiones / "s-nojson.jsonl"
    no_json.write_text("esto no es json\n", encoding="utf-8")
    lista = sesiones / "s-lista.jsonl"
    lista.write_text("[1, 2, 3]\n", encoding="utf-8")

    with pytest.raises(ErrorSesionInvalida):
        Sesion.cargar(no_json).campaña_de_apertura()
    with pytest.raises(ErrorSesionInvalida):
        Sesion.cargar(lista).campaña_de_apertura()


def test_una_primera_linea_no_terminada_en_espacios_no_se_reinterpreta_como_historica(
    tmp_path: Path,
) -> None:
    """F1 (ronda 3): una primera línea **no terminada** en espacios ⇒ error, no histórica.

    Reproduce el defecto residual: la clasificación «en blanco» se evaluaba **antes** que la
    completitud, así que un prefijo de solo espacios **sin** `\\n` se colaba como `None`
    (pre-R1-04) y el borde continuaba bajo otra campaña. La completitud manda: sin `\\n` final es un
    prefijo corrupto. Se prueba con espacios, con espacios+tabulador y con un `\\r` suelto —este
    último **también** es una línea no terminada, porque `_append` escribe `\\n` y leer en modo texto
    traducía el `\\r` a `\\n` haciéndolo parecer completo.
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    para_espacios = sesiones / "s-espacios.jsonl"
    para_espacios.write_bytes(b"   ")
    para_tab = sesiones / "s-tab.jsonl"
    para_tab.write_bytes(b"  \t ")
    para_cr = sesiones / "s-cr.jsonl"
    para_cr.write_bytes(b"\r")

    with pytest.raises(ErrorSesionInvalida):
        Sesion.cargar(para_espacios).campaña_de_apertura()
    with pytest.raises(ErrorSesionInvalida):
        Sesion.cargar(para_tab).campaña_de_apertura()
    with pytest.raises(ErrorSesionInvalida):
        Sesion.cargar(para_cr).campaña_de_apertura()


def test_una_primera_linea_no_utf8_no_filtra_excepcion_cruda(tmp_path: Path) -> None:
    """F1 (ronda 3): una primera línea que no decodifica como UTF-8 ⇒ `ErrorSesionInvalida`.

    Un `.jsonl` se escribe en UTF-8: una primera línea con bytes no decodificables es corrupción y
    tiene que salir como el error del dominio, **no** como el `UnicodeDecodeError` crudo que
    escapaba. Se prueba con la línea terminada en `\\n` (completa) para aislar la decodificación de
    la completitud.
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-no-utf8.jsonl"
    ruta.write_bytes(b"\xff\xfe\n")

    with pytest.raises(ErrorSesionInvalida):
        Sesion.cargar(ruta).campaña_de_apertura()


def test_un_fichero_vacio_sigue_siendo_historico_y_una_linea_en_blanco_completa_tambien(
    tmp_path: Path,
) -> None:
    """Contraste (no vacuidad): un fichero **vacío** y una línea en blanco **completa** ⇒ `None`.

    La corrección no puede endurecerse hasta convertir en corrupción lo que es una sesión pre-R1-04
    legítima: un fichero sin ninguna línea física y una línea terminada en `\\n` con solo espacios
    siguen clasificándose como históricas (`None`), que es el estado del que avisa el borde.
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    vacio = sesiones / "s-vacio.jsonl"
    vacio.write_bytes(b"")
    blanco = sesiones / "s-blanco.jsonl"
    blanco.write_bytes(b"   \n")

    assert Sesion.cargar(vacio).campaña_de_apertura() is None
    assert Sesion.cargar(blanco).campaña_de_apertura() is None


def test_una_cabecera_truncada_no_se_continua_ni_muta_el_fichero(tmp_path: Path) -> None:
    """F1 (borde): continuar sobre una sesión con cabecera truncada **falla sin mutar** el fichero.

    El error de lectura se traduce a `ErrorResolucionCampaña` en el borde (mensaje + `return 2` por
    la CLI, sin traza), y la sesión **no** se abre ni se toca: bytes idénticos y `ctx.sesion` None.
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True, exist_ok=True)
    ruta = sesiones / "s-cortada.jsonl"
    ruta.write_bytes(b'{"tipo": "sesion", "campa')
    bytes_antes = ruta.read_bytes()

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    with pytest.raises(ErrorResolucionCampaña):
        ctx.continuar_ultima()

    assert ruta.read_bytes() == bytes_antes
    assert ctx.sesion is None


def test_una_cabecera_integra_si_se_interpreta_contraste(tmp_path: Path) -> None:
    """Contraste (no vacuidad): una primera línea **íntegra** de apertura sí devuelve su campaña.

    Sin este contraste, un lector que denunciara **toda** primera línea daría verde a los negros de
    F1 por ceguera. Aquí la línea completa y válida se interpreta correctamente.
    """
    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-integra.jsonl"
    ruta.write_text(
        json.dumps({"tipo": "sesion", "campaña_id": REGISTRADA}) + "\n",
        encoding="utf-8",
    )

    assert Sesion.cargar(ruta).campaña_de_apertura() == REGISTRADA


# -- T-CLI-10: sesión histórica sin registro de apertura ⇒ aviso y continúa ----


def test_t_cli_10_continuar_sesion_historica_avisa_por_stderr_y_continua(tmp_path: Path) -> None:
    """T-CLI-10: sesión pre-R1-04 (sin cabecera) ⇒ **aviso por stderr** y se continúa.

    Abortar todas las sesiones históricas rompería el presente real (§1.3); la SPEC fija aviso, no
    error.
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    historica = Sesion.crear(tmp_path / "sesiones", id="s-historica")
    historica.registrar_usuario("turno viejo")

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    err = io.StringIO()
    with redirect_stderr(err):
        mensaje = ctx.continuar_ultima()

    assert ctx.sesion is not None
    assert ctx.sesion.id == "s-historica"
    assert "Continuando sesión" in mensaje
    assert err.getvalue() != ""


def test_t_cli_10_la_sesion_historica_no_gana_cabecera_al_continuar(tmp_path: Path) -> None:
    """El aviso **no** escribe una cabecera a mitad: el `.jsonl` histórico queda igual."""
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    historica = Sesion.crear(tmp_path / "sesiones", id="s-historica")
    historica.registrar_usuario("turno viejo")
    bytes_antes = historica.ruta.read_bytes()

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    with redirect_stderr(io.StringIO()):
        ctx.continuar_ultima()

    assert historica.ruta.read_bytes() == bytes_antes


# -- T-CLI-11: mismo `campaña_id` ⇒ continúa normal -----------------------------


def test_t_cli_11_continuar_con_la_misma_campana_es_normal(tmp_path: Path) -> None:
    """T-CLI-11: sesión de la misma campaña ⇒ continúa **sin** error y **sin** aviso."""
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    Sesion.crear(tmp_path / "sesiones", id="s-misma", campaña_id=REGISTRADA)

    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    err = io.StringIO()
    with redirect_stderr(err):
        mensaje = ctx.continuar_ultima()

    assert ctx.sesion is not None
    assert ctx.sesion.id == "s-misma"
    assert "Continuando sesión" in mensaje
    assert err.getvalue() == ""


def test_el_comando_continuar_del_repl_no_reinterpreta_la_campana(tmp_path: Path) -> None:
    """El comando `/continuar` del REPL muestra la sesión sin producir error ni cambiar campaña."""
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    Sesion.crear(tmp_path / "sesiones", id="s-misma", campaña_id=REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    ctx.continuar_ultima()

    entradas = iter(["/continuar", "/salir"])
    salidas: list[str] = []
    codigo = repl(ctx, leer=lambda _p="": next(entradas), escribir=salidas.append)

    assert codigo == 0
    assert ctx.campaña_id == REGISTRADA
    assert any("Sesión activa" in s for s in salidas)


# -- T-CLI-14: guarda de que ningún camino productivo crea sesión sin campaña ---


def _nombres_importados_de_sesion(arbol: ast.Module) -> set[str]:
    """Nombres con los que un módulo tiene ligada la clase `Sesion` (alias incluidos).

    Liga el **nombre importado**, no el literal: `from ... import Sesion as S` hace que el llamado
    sea `S.crear(...)`, y una derivación que solo buscara `Sesion.crear` lo dejaría pasar. También
    cubre el alias **de módulo** (`import dm_agent.persistencia.sesion as m` ⇒ `m.Sesion.crear`).
    """
    nombres: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            for alias in nodo.names:
                if alias.name == "Sesion":
                    nombres.add(alias.asname or alias.name)
        elif isinstance(nodo, ast.Import):
            for alias in nodo.names:
                if alias.name in ("dm_agent.persistencia.sesion", "persistencia.sesion"):
                    nombres.add(alias.asname or alias.name.rsplit(".", 1)[-1])
    return nombres


def _llamadas_a_crear(arbol: ast.Module, nombres: set[str]) -> list[ast.Call]:
    """Llamadas `Sesion.crear(...)` / `<alias>.crear(...)` / `<modulo>.Sesion.crear(...)`.

    Cubre las tres formas: clase importada (con o sin alias) y clase alcanzada por alias de módulo.
    """
    llamadas: list[ast.Call] = []
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        func = nodo.func
        if not isinstance(func, ast.Attribute) or func.attr != "crear":
            continue
        receptor = func.value
        # Forma `Sesion.crear` / `S.crear`.
        if isinstance(receptor, ast.Name) and receptor.id in nombres:
            llamadas.append(nodo)
            continue
        # Forma `m.Sesion.crear` (alias de módulo).
        if (
            isinstance(receptor, ast.Attribute)
            and receptor.attr == "Sesion"
            and isinstance(receptor.value, ast.Name)
            and receptor.value.id in nombres
        ):
            llamadas.append(nodo)
    return llamadas


def _llamadas_productivas_a_crear() -> dict[str, list[ast.Call]]:
    """Módulos de `src/` que llaman a `Sesion.crear`, con sus llamadas, por AST.

    Se recorre todo `src/` (el mismo árbol que audita la guarda) y se devuelven **todas** las
    llamadas de cada módulo, no solo la primera: es lo que permite exigir «exactamente una» y
    validar cada una. Se salta `__pycache__`.
    """
    por_modulo: dict[str, list[ast.Call]] = {}
    for archivo in sorted(SRC.rglob("*.py")):
        if "__pycache__" in archivo.parts:
            continue
        arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
        nombres = _nombres_importados_de_sesion(arbol)
        llamadas = _llamadas_a_crear(arbol, nombres)
        if llamadas:
            por_modulo[str(archivo.relative_to(SRC))] = llamadas
    return por_modulo


def test_t_cli_14_a_ningun_caller_productivo_crea_sesion_sin_campana() -> None:
    """T-CLI-14(a): por AST, **todas** las llamadas productivas a `Sesion.crear` pasan `campaña_id`.

    Se recorren todos los módulos de `src/`: solo `nucleo/bucle.py` puede llamar a `Sesion.crear`, y
    **exactamente una** llamada existe (añadir una segunda crearía un camino productivo nuevo). Esa
    única llamada pasa `campaña_id=self.campaña_id`. La derivación liga el **nombre importado** de
    `Sesion` (alias de clase y de módulo) para que un alias no escape.

    Validar **todas** las llamadas —y no solo la primera— es lo que impide que una llamada adicional
    sin `campaña_id` pase inadvertida: un `[0]` a secas dejaría ese hueco abierto.
    """
    llamadas_por_modulo = _llamadas_productivas_a_crear()

    # Aserto de montaje: la derivación **sí** ve la llamada productiva; un dict vacío sería ceguera.
    assert "nucleo/bucle.py" in llamadas_por_modulo, (
        f"la derivación no vio la llamada productiva de Sesion.crear: {llamadas_por_modulo!r}"
    )
    # Y es el ÚNICO módulo productivo que llama.
    assert set(llamadas_por_modulo) == {"nucleo/bucle.py"}
    # Y llama **exactamente una vez**: una segunda llamada sería un camino productivo nuevo.
    llamadas = llamadas_por_modulo["nucleo/bucle.py"]
    assert len(llamadas) == 1, (
        f"`nucleo/bucle.py` debe tener exactamente una llamada a Sesion.crear y tiene "
        f"{len(llamadas)}"
    )

    # Y **todas** las llamadas pasan `campaña_id=self.campaña_id` (con una sola, es esa).
    for llamada in llamadas:
        kwargs = {kw.arg: kw.value for kw in llamada.keywords}
        assert "campaña_id" in kwargs, "una llamada productiva no pasa campaña_id"
        valor = kwargs["campaña_id"]
        assert isinstance(valor, ast.Attribute)
        assert isinstance(valor.value, ast.Name)
        assert valor.value.id == "self"
        assert valor.attr == "campaña_id"


def test_t_cli_14_a_una_segunda_llamada_sin_campana_en_bucle_marca() -> None:
    """F3 (negro): una **segunda** llamada en `nucleo/bucle.py` sin `campaña_id` ⇒ rojo.

    Bajo el aserto anterior (solo `llamadas[0]`), una llamada adicional sin `campaña_id` pasaba
    inadvertida. Aquí se construye un fragmento con **dos** llamadas —una correcta y otra sin
    `campaña_id`— con la misma forma que la derivación consume, y se comprueba que exigir
    «exactamente una» **y** validar todas la pondría roja.
    """
    fuente = (
        "from dm_agent.persistencia.sesion import Sesion\n"
        "def nueva(self):\n"
        "    return Sesion.crear(self.dir_sesiones, campaña_id=self.campaña_id)\n"
        "def colada(self):\n"
        "    return Sesion.crear(self.dir_sesiones)\n"
    )
    arbol = ast.parse(fuente)
    nombres = _nombres_importados_de_sesion(arbol)
    llamadas = _llamadas_a_crear(arbol, nombres)

    assert len(llamadas) == 2, "el montaje debía tener dos llamadas"
    # El aserto de «exactamente una» ya la marca.
    assert len(llamadas) != 1
    # Y validar **todas** encuentra la que no pasa campaña_id.
    sin_campana = [ll for ll in llamadas if "campaña_id" not in {kw.arg for kw in ll.keywords}]
    assert len(sin_campana) == 1, "la segunda llamada (sin campaña_id) debía detectarse"


def test_t_cli_14_b_la_sesion_productiva_lleva_la_campana_resuelta(tmp_path: Path) -> None:
    """T-CLI-14(b): conductista — `nueva_sesion()` produce un `.jsonl` con la campaña resuelta.

    La primera línea tiene `campaña_id` **igual** a `self.campaña_id`, no solo no nulo.
    """
    _registrar(tmp_path, REGISTRADA)
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)

    ctx.nueva_sesion()
    assert ctx.sesion is not None

    registro = json.loads(_lineas(ctx.sesion.ruta)[0])
    assert registro["tipo"] == "sesion"
    assert registro["campaña_id"] == ctx.campaña_id
    assert registro["campaña_id"] == REGISTRADA


def test_t_cli_14_a_el_alias_de_clase_no_escapa_a_la_derivacion() -> None:
    """T-CLI-14(a): `from ... import Sesion as S` + `S.crear(...)` sin campaña **no** escapa."""
    fuente = (
        "from dm_agent.persistencia.sesion import Sesion as S\n"
        "def f(dir_s):\n"
        "    return S.crear(dir_s)\n"
    )
    arbol = ast.parse(fuente)
    nombres = _nombres_importados_de_sesion(arbol)
    assert nombres == {"S"}
    llamadas = _llamadas_a_crear(arbol, nombres)
    assert len(llamadas) == 1
    kwargs = {kw.arg for kw in llamadas[0].keywords}
    assert "campaña_id" not in kwargs


def test_t_cli_14_a_el_alias_de_modulo_no_escapa_a_la_derivacion() -> None:
    """T-CLI-14(a): `import dm_agent.persistencia.sesion as m` + `m.Sesion.crear(...)` no escapa."""
    fuente = (
        "import dm_agent.persistencia.sesion as m\n"
        "def f(dir_s):\n"
        "    return m.Sesion.crear(dir_s)\n"
    )
    arbol = ast.parse(fuente)
    nombres = _nombres_importados_de_sesion(arbol)
    assert nombres == {"m"}
    llamadas = _llamadas_a_crear(arbol, nombres)
    assert len(llamadas) == 1
    kwargs = {kw.arg for kw in llamadas[0].keywords}
    assert "campaña_id" not in kwargs


# -- Escritura completa de la cabecera (os.write puede escribir corto) ----------


def test_una_escritura_corta_no_deja_cabecera_truncada(tmp_path: Path, monkeypatch) -> None:
    """`os.write` que escribe **pocos** bytes por llamada no trunca la cabecera.

    Se parchea `os.write` para escribir como mucho **un byte** por llamada (la escritura corta
    patológica); la cabecera tiene que quedar **completa** y en la primera línea. Bajo un código que
    ignorase el retorno de `os.write`, solo se escribiría el primer byte y el fichero quedaría con un
    prefijo de cabecera sin salto de línea.
    """

    real_write = os.write

    def _write_corto(fd: int, datos) -> int:
        return real_write(fd, bytes(datos)[:1])

    monkeypatch.setattr(modulo_sesion.os, "write", _write_corto)

    sesion = Sesion.crear(tmp_path / "sesiones", id="s-corta", campaña_id=REGISTRADA)

    lineas = _lineas(sesion.ruta)
    assert lineas, "la cabecera no se escribió entera"
    registro = json.loads(lineas[0])
    assert registro["tipo"] == "sesion"
    assert registro["campaña_id"] == REGISTRADA
    assert sesion.campaña_de_apertura() == REGISTRADA


def test_una_escritura_interrumpida_se_reintenta(tmp_path: Path, monkeypatch) -> None:
    """`InterruptedError` (una señal a mitad de escritura) se reintenta; la cabecera queda entera."""

    real_write = os.write
    estado = {"interrumpido": False}

    def _write_con_senal(fd: int, datos) -> int:
        if not estado["interrumpido"]:
            estado["interrumpido"] = True
            raise InterruptedError
        return real_write(fd, bytes(datos))

    monkeypatch.setattr(modulo_sesion.os, "write", _write_con_senal)

    sesion = Sesion.crear(tmp_path / "sesiones", id="s-senal", campaña_id=REGISTRADA)

    assert estado["interrumpido"] is True, "el doble no llegó a interrumpir: montaje roto"
    assert json.loads(_lineas(sesion.ruta)[0])["campaña_id"] == REGISTRADA


def test_una_escritura_que_no_progresa_denuncia(tmp_path: Path, monkeypatch) -> None:
    """`os.write` que devuelve `0` (sin progreso) **denuncia** con `OSError`, no gira sin fin.

    Es el techo contra un bucle infinito: un descriptor que nunca acepta bytes no debe colgar la
    creación. Se comprueba que el error se levanta y no se cuelga.
    """

    def _write_cero(fd: int, datos) -> int:
        return 0

    monkeypatch.setattr(modulo_sesion.os, "write", _write_cero)

    with pytest.raises(OSError):
        Sesion.crear(tmp_path / "sesiones", id="s-cero", campaña_id=REGISTRADA)


def test_una_escritura_parcial_luego_cero_no_deja_pasar_la_continuacion(
    tmp_path: Path, monkeypatch
) -> None:
    """F1: una escritura **parcial** seguida de un `os.write` que devuelve `0` denuncia.

    Reproduce la secuencia patológica: `os.write` escribe un **prefijo** de la cabecera y luego no
    progresa. El bucle de escritura completa tiene que **denunciar** (`OSError`) en vez de publicar
    una cabecera a medias. Después, continuar sobre ese fichero truncado **falla**
    (`ErrorResolucionCampaña`) y **no** muta el contenido: la cabecera a medias no se reinterpreta
    como sesión pre-R1-04 ni se parchea.
    """

    real_write = os.write
    estado = {"escrito": False}

    # Campaña CURRENT (M v2) antes de simular la escritura parcial: el gate W4 no admite
    # un storage clase B sin `M`; la sesión truncada debe ser la última para que `continuar_ultima`
    # la lea.
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)

    def _write_parcial_luego_cero(fd: int, datos) -> int:
        if not estado["escrito"]:
            estado["escrito"] = True
            # Solo el primer tercio del prefijo: cabecera incompleta en disco.
            parcial = bytes(datos)
            return real_write(fd, parcial[: max(1, len(parcial) // 3)])
        return 0

    monkeypatch.setattr(modulo_sesion.os, "write", _write_parcial_luego_cero)

    with pytest.raises(OSError):
        Sesion.crear(tmp_path / "sesiones", id="s-parcial", campaña_id=REGISTRADA)

    # El fichero quedó con un prefijo de cabecera (sin salto de línea final).
    ruta = tmp_path / "sesiones" / "s-parcial.jsonl"
    assert ruta.exists(), "el doble no llegó a escribir el prefijo: montaje roto"
    assert not ruta.read_bytes().endswith(b"\n"), "el montaje debía dejar una cabecera truncada"
    bytes_antes = ruta.read_bytes()

    # Y continuar sobre esa cabecera truncada falla sin mutar el fichero.
    ctx = _arrancar(tmp_path, campaña=REGISTRADA)
    with pytest.raises(ErrorResolucionCampaña):
        ctx.continuar_ultima()
    assert ruta.read_bytes() == bytes_antes
    assert ctx.sesion is None


def test_esperar_cabecera_rechaza_una_primera_linea_incompleta(tmp_path: Path, monkeypatch) -> None:
    """`_esperar_cabecera` NO acepta un prefijo sin salto de línea (cabecera truncada).

    Un fichero con una cabecera truncada es el estado que una escritura corta dejaría: no cuenta como
    «lista». Al no haber línea completa, agota la espera (techo reducido en el test) y denuncia.
    """

    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-truncada.jsonl"
    ruta.write_text('{"tipo": "sesion", "campaña_id": "A"', encoding="utf-8")

    monkeypatch.setattr(modulo_sesion, "_ESPERA_CABECERA", 0.05)

    assert modulo_sesion._primera_linea_completa(ruta) is None
    with pytest.raises(ErrorSesionInvalida):
        modulo_sesion._esperar_cabecera(ruta)


def test_esperar_cabecera_acepta_una_primera_linea_completa(tmp_path: Path) -> None:
    """Contraste: una primera línea **completa** sí se acepta como lista (no es vacuidad)."""

    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-ok.jsonl"
    ruta.write_text('{"tipo": "sesion", "campaña_id": "A"}' + "\n", encoding="utf-8")

    assert modulo_sesion._primera_linea_completa(ruta) is not None
    modulo_sesion._esperar_cabecera(ruta)  # no debe lanzar


def test_crear_perdedor_espera_y_denuncia_sobre_un_fichero_incompleto(
    tmp_path: Path, monkeypatch
) -> None:
    """F2: a través de la **API pública** `Sesion.crear`, el perdedor espera y **denuncia**.

    Un fichero ya existente (la exclusiva del ganador lo creó) **incompleto** y sin cabecera entera:
    `crear` con el mismo id pierde `O_EXCL` y tiene que **esperar** la primera línea completa; al no
    llegar, denuncia con `ErrorSesionInvalida`. Prueba que la rama `except FileExistsError` de `crear`
    realmente **invoca** el mecanismo de espera: si se borrara esa llamada, este test sería rojo
    (devolvería una sesión vacía en silencio).

    Determinista y acotado: el techo de espera se reduce por `monkeypatch`; **sin hilos ni sleeps de
    sincronización** (la espera acotada vive en el producto).
    """

    monkeypatch.setattr(modulo_sesion, "_ESPERA_CABECERA", 0.05)

    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-incompleta.jsonl"
    # Estado que dejaría un ganador que murió tras crear el fichero pero antes de escribir la
    # cabecera (o una escritura corta): fichero presente, primera línea no íntegra.
    ruta.write_bytes(b'{"tipo": "sesion", "campa')
    bytes_antes = ruta.read_bytes()

    with pytest.raises(ErrorSesionInvalida):
        Sesion.crear(sesiones, id="s-incompleta", campaña_id=REGISTRADA)

    # No muta: el perdedor no escribe ni parchea el fichero ajeno.
    assert ruta.read_bytes() == bytes_antes


def test_crear_perdedor_ve_la_cabecera_completa_y_devuelve_la_sesion(
    tmp_path: Path, monkeypatch
) -> None:
    """F2 (contraste): si la cabecera **llega a completarse**, `crear` retorna la sesión normal.

    Se simula la secuencia «incompleto → completo» de forma determinista: un primer sondeo ve el
    fichero truncado y un espía completa la primera línea antes del siguiente sondeo. `crear` (el
    perdedor) tiene que **no** denunciar y devolver la `Sesion`, sin escribir nada más.
    """

    sesiones = tmp_path / "sesiones"
    sesiones.mkdir(parents=True)
    ruta = sesiones / "s-completa.jsonl"
    ruta.write_bytes(b'{"tipo": "sesion", "campa')

    real_primera = modulo_sesion._primera_linea_completa
    estado = {"completado": False}

    def _primera_con_completado(r: Path):
        primera = real_primera(r)
        if primera is None and not estado["completado"]:
            # El ganador «termina» la cabecera: el siguiente sondeo ya la verá íntegra.
            estado["completado"] = True
            r.write_text(
                json.dumps({"tipo": "sesion", "campaña_id": REGISTRADA}) + "\n",
                encoding="utf-8",
            )
        return primera

    monkeypatch.setattr(modulo_sesion, "_primera_linea_completa", _primera_con_completado)
    monkeypatch.setattr(modulo_sesion, "_ESPERA_CABECERA", 0.5)

    sesion = Sesion.crear(sesiones, id="s-completa", campaña_id=REGISTRADA)

    assert estado["completado"] is True, "el doble no llegó a completar la cabecera: montaje roto"
    assert sesion.campaña_de_apertura() == REGISTRADA


def test_crear_ganador_escribe_la_cabecera_antes_de_cerrar_el_descriptor(
    tmp_path: Path, monkeypatch
) -> None:
    """Al retornar `crear` de un fichero **nuevo**, la primera línea ya está **completa**.

    Es la garantía de «primera línea» sin depender de una carrera de hilos: se comprueba el estado
    observable en cuanto `crear` devuelve (el fichero nunca se publica en su forma final sin su
    cabecera). Se mide con un espía de `os.close` que, en el momento de cerrar el descriptor
    exclusivo del ganador, exige que la primera línea ya esté escrita.
    """

    real_close = os.close
    visto: dict[str, object] = {}

    def _close_espiado(fd: int) -> None:
        # Al cerrar el descriptor del ganador, la cabecera ya debe estar en disco.
        if "primera" not in visto:
            for p in (tmp_path / "sesiones").glob("*.jsonl"):
                visto["primera"] = modulo_sesion._primera_linea_completa(p)
        real_close(fd)

    monkeypatch.setattr(modulo_sesion.os, "close", _close_espiado)

    sesion = Sesion.crear(tmp_path / "sesiones", id="s-pub", campaña_id=REGISTRADA)

    assert visto.get("primera") is not None, (
        "la cabecera aún no estaba completa cuando se cerró el descriptor del ganador"
    )
    assert json.loads(_lineas(sesion.ruta)[0])["campaña_id"] == REGISTRADA


# -- W8c / N1: el borde de creación no puede dejar escapar `ErrorSesionInvalida` ------


def _sembrar_colision_de_apertura(storage: Path, monkeypatch, sid: str) -> Path:
    """Precrea el `.jsonl` `sid` con **primera línea incompleta** y fija ese id por defecto.

    El escenario es determinista y **no** depende del reloj: se aplica `monkeypatch` a la función de módulo `_id_por_defecto`
    para que devuelva siempre `sid`, y se precrea el fichero homónimo con una cabecera **sin `\\n`**
    (el rastro que deja un creador que murió tras `os.open` antes de escribir su cabecera completa).
    `Sesion.crear` lo detecta, espera la cabecera y agota el techo ⇒ `ErrorSesionInvalida`.

    Args:
        storage: Raíz de storage aislada del test.
        monkeypatch: Fixture de pytest.
        sid: Id de sesión que se hará colisionar.

    Returns:
        La ruta del `.jsonl` sembrado.
    """
    dir_sesiones = storage / "sesiones"
    dir_sesiones.mkdir(parents=True, exist_ok=True)
    ruta = dir_sesiones / f"{sid}.jsonl"
    # Cabecera **incompleta**: sin el `\n` final, un prefijo de una escritura corta o de una
    # muerte entre `os.open` y el contenido. Nunca se interpreta como sesión histórica.
    ruta.write_bytes(b'{"tipo": "sesion", "campa')
    # `_id_por_defecto` es una función de módulo, no un método: se fija ahí para que el id sea el
    # del fichero sembrado, sin depender del reloj (ni del segundo en que corre el test).
    monkeypatch.setattr(modulo_sesion, "_id_por_defecto", lambda: sid)
    # El techo real (1.0 s) no cambia la clasificación, solo el tiempo: se acorta por determinismo.
    monkeypatch.setattr(modulo_sesion, "_ESPERA_CABECERA", 0.05)
    return ruta


def test_n1_nueva_sesion_ante_colision_no_escapa_como_traza_por_cli(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    """N1 (C-15): un `.jsonl` homónimo con cabecera incompleta ⇒ `cli.main` da 2 y **sin** traza.

    Camino **real** (end-to-end): `cli.main([])` → `SesionInteractiva` → `nueva_sesion()` →
    `Sesion.crear()` → `ErrorSesionInvalida`. Antes de W8c, `ErrorSesionInvalida` **no** está en la
    tupla del `except` de `cli.py` y no es subclase de las que sí están, así que escapaba de
    `cli.main` como traceback. Tras W8c, el borde `nueva_sesion` la traduce a
    `ErrorResolucionCampaña`, que `cli.main` presenta como mensaje + `return 2`.

    El escenario es determinista: el id se fija por `monkeypatch` y el fichero se siembra; **no**
    depende del segundo del reloj. Se comprueba `stderr` **además** de `stdout`, porque un traceback
    de Python va por `stderr` y mirar solo `stdout` no lo detectaría.
    """
    _registrar(tmp_path, REGISTRADA)
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": REGISTRADA}), encoding="utf-8"
    )
    _sembrar_colision_de_apertura(tmp_path, monkeypatch, sid="sesion-fija-n1")
    config = _escribir_config(tmp_path, campaña_activa=None)
    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=tmp_path
    )
    monkeypatch.setattr(cli, "SesionInteractiva", parcial)
    monkeypatch.setattr(cli, "repl", lambda ctx: 0)

    # El aserto central: `ErrorSesionInvalida` **no** puede salir de `cli.main`. Si escapa, el
    # propio `cli.main` propagará la excepción y este `try` la hará visible como fallo del test.
    try:
        codigo = cli.main([])  # `--nueva` por defecto
    except ErrorSesionInvalida as e:  # pragma: no cover - solo ocurre antes del fix (RED)
        raise AssertionError(
            f"N1: cli.main dejó escapar ErrorSesionInvalida sin traducir: {e}"
        ) from e

    capturado = capsys.readouterr()
    assert codigo == 2
    assert "No se pudo iniciar" in capturado.out
    assert "Traceback" not in capturado.out
    assert "Traceback" not in capturado.err


def test_n1_si_escapara_la_excepcion_iria_a_stderr(tmp_path: Path, monkeypatch, capsys) -> None:
    """Sensibilidad: justifica por qué el test end-to-end debe mirar `stderr`, no solo `stdout`.

    Un traceback de Python va por `stderr`. Si una regresión futura volviera a dejar escapar
    `ErrorSesionInvalida` de `cli.main`, el intérprete imprimiría la traza por `stderr` y `stdout`
    quedaría sin «Traceback». Un banco que solo asertara `"Traceback" not in out` sería **ciego** a
    esa regresión. Este test fija la premisa: la marca «Traceback» aparece en `stderr` y **no** en
    `stdout`, de modo que el aserto principal (que mira los dos) es el que la detecta.

    Es determinista y no toca el repo: reproduce el rastro que dejaría el intérprete con
    `traceback.print_exc(file=stderr)`, que es exactamente donde Python escribe una excepción no
    capturada.
    """
    import sys as _sys
    import traceback as _tb

    try:
        raise ErrorSesionInvalida("cabecera incompleta (reproducción de un escape)")
    except ErrorSesionInvalida:
        _tb.print_exc(file=_sys.stderr)

    capturado = capsys.readouterr()
    assert "Traceback" in capturado.err  # la traza va a `stderr`
    assert "Traceback" not in capturado.out  # …y **no** a `stdout`


def test_n1_nueva_sesion_traduce_error_sesion_invalida_a_error_resolucion(
    tmp_path: Path, monkeypatch
) -> None:
    """Frontera/unidad: `nueva_sesion()` traduce `ErrorSesionInvalida` a `ErrorResolucionCampaña`.

    Espejo del borde ya existente en `continuar_ultima`: la persistencia lanza su error, el borde de
    `SesionInteractiva` lo **traduce** y `cli.py` lo presenta. Comprueba además que:

    * el mensaje conserva contexto para diagnóstico (nombra la sesión);
    * **no** se deja una `Sesion` válida abierta;
    * **no** hay una segunda tentativa silenciosa (no se crea un segundo `.jsonl`);
    * el `raise ... from exc` conserva el encadenamiento (`__cause__`).
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": REGISTRADA}), encoding="utf-8"
    )
    ruta = _sembrar_colision_de_apertura(tmp_path, monkeypatch, sid="sesion-fija-frontera")
    ctx = _arrancar(tmp_path, campaña=None)
    ficheros_antes = sorted(p.name for p in (tmp_path / "sesiones").glob("*.jsonl"))

    with pytest.raises(ErrorResolucionCampaña) as excinfo:
        ctx.nueva_sesion()

    mensaje = str(excinfo.value)
    assert "sesion-fija-frontera" in mensaje  # contexto de diagnóstico
    # Traducción, no un error crudo de persistencia: el encadenamiento se conserva.
    assert isinstance(excinfo.value.__cause__, ErrorSesionInvalida)
    # No se dejó una `Sesion` válida apuntando al fichero incompleto…
    assert ctx.sesion is None
    # …y no hubo segunda tentativa silenciosa: el conjunto de `.jsonl` no cambió.
    assert sorted(p.name for p in (tmp_path / "sesiones").glob("*.jsonl")) == ficheros_antes
    # El fichero sembrado sigue donde estaba (no se reinterpreta ni se reescribe).
    assert ruta.exists() and ruta.read_bytes() == b'{"tipo": "sesion", "campa'


def test_n1_no_cambia_la_semantica_de_continuar_ultima(tmp_path: Path, monkeypatch) -> None:
    """Regresión: la traducción de W8c es en `nueva_sesion`, **no** altera `continuar_ultima`.

    Una sesión histórica (primera línea completa sin registro `sesion`) se sigue continuando con
    aviso por `stderr`, y una sesión con campaña distinta sigue levantando el desajuste. La
    traducción de W8c vive en `nueva_sesion` y **no** debe tocar este camino.
    """
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    ruta_seleccion(tmp_path).write_text(
        json.dumps({"version_schema": 1, "campaña_id": REGISTRADA}), encoding="utf-8"
    )
    # Sesión histórica legítima: primera línea completa de un registro `user` (pre-R1-04).
    dir_sesiones = tmp_path / "sesiones"
    dir_sesiones.mkdir(parents=True, exist_ok=True)
    (dir_sesiones / "hist.jsonl").write_text(
        json.dumps({"tipo": "user", "texto": "hola"}) + "\n", encoding="utf-8"
    )
    ctx = _arrancar(tmp_path, campaña=None)
    assert ctx.campaña_id == REGISTRADA  # el resolver no cambia con W8c

    buf = io.StringIO()
    with redirect_stderr(buf):
        resultado = ctx.continuar_ultima()

    # Continúa (aviso, no error) y el fichero **no** gana cabecera: la semántica queda intacta.
    assert resultado.startswith("Continuando sesión:")
    assert "no registra campaña" in buf.getvalue()
    assert _lineas(dir_sesiones / "hist.jsonl") == [json.dumps({"tipo": "user", "texto": "hola"})]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
