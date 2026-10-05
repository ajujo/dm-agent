"""R1-04 §6.1 / D-14 / A-5 — aviso de deprecación del fallback legacy `campaña_activa` (W7).

W7 cierra la compatibilidad transitoria: cuando el resolver gana por la vía **`"legacy"`** (paso 3,
`campaña_activa` de `config/proyecto.json`), el **borde de arranque** (`SesionInteractiva.__init__`)
emite **siempre** un aviso fijo por **stderr**, no condicionado a `--debug` (decisión de autor A-5 /
D-14). El resolver (W3) sigue **puro**: no imprime; el borde lo emite desde el `resultado.via` que ya
tiene, sin releer la selección (§6.1).

El aviso es **texto fijo** y contiene, como mínimo, los literales `campaña_activa`, `transitoria`,
`no crea` y `seleccion_campana.json` (§6.1). Es accionable: dice que `campaña_activa` es
compatibilidad temporal y orienta a `--campaña`.

**No debe aparecer** el aviso cuando gana `"explicita"`, `"persistida"` o `"ninguna"`, ni cuando una
fuente de mayor precedencia es inválida (eso **falla** en el resolver: no hay fallback, §5.3).

**Distinción con W6.** W6 emite otro aviso distinto —una sesión histórica pre-R1-04 **sin** registro
de apertura al continuar (`continuar_ultima`)—. Son causas diferentes: el de W7 es sobre la
**resolución de la campaña** (arranque, `__init__`); el de W6 es sobre el **vínculo sesión↔campaña**
al continuar. Este banco comprueba que no se confunden.

Todos los casos usan `tmp_path` como `storage_dir`/`config_dir` con la config mínima que
`SesionInteractiva` exige (patrón de `tests/test_cli_campana.py`) y un `http_client` sin red.
**No se lanza ningún subproceso.**
"""

from __future__ import annotations

import functools
import json
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

import httpx
import pytest

from dm_agent import cli
from dm_agent.esquemas import Campaña
from dm_agent.esquemas.seleccion_campana import CampañaSeleccionada
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.seleccion import (
    ErrorResolucionCampaña,
    guardar_seleccion_de_campaña,
    ruta_seleccion,
)
from dm_agent.nucleo.bucle import SesionInteractiva
from dm_agent.persistencia.sesion import Sesion

REGISTRADA = "campana_registrada"
LEGACY = "campana_heredada"

#: Marcador estable del aviso de W7. Se usa para contar emisiones sin depender de todo el texto.
MARCADOR_AVISO_LEGACY = "campaña_activa"

#: Los cuatro literales exigidos por §6.1/PLAN Step 1 (aserto de subcadena).
LITERALES_EXIGIDOS = ("campaña_activa", "transitoria", "no crea", "seleccion_campana.json")


class _SinRed(httpx.Client):
    """Transporte que hace visible cualquier intento de hablar con el LLM."""

    def request(self, *args, **kwargs):  # pragma: no cover - debe ser inalcanzable
        raise AssertionError("el arranque no puede hacer red")


def _escribir_config(tmp_path: Path, *, campaña_activa: str | None = LEGACY) -> Path:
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


def _montar_legacy(storage: Path, campaña_id: str) -> None:
    """Campaña **legacy**: directorio sin `meta.json` (responsabilidad de R1-06)."""
    (storage / "campañas" / campaña_id / "fichas").mkdir(parents=True, exist_ok=True)


def _inicializar(storage: Path, campaña_id: str) -> None:
    """Bootstrapea la campaña (M v2 + sesión inicial) para dejarla CURRENT (admitida).

    W4-A1=A: una campaña registrada sin `M` y con historia ya no pasa el gate de admisión
    (clase B). Los tests cuyo contrato es el **aviso de sesión histórica** (W6) necesitan
    una campaña current para llegar al borde; se bootstrapea antes de sembrar la sesión.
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
            campaña_activa=kwargs.pop("campaña_activa", LEGACY),  # type: ignore[arg-type]
        ),
        http_client=_SinRed(),
        storage_dir=tmp_path,
        **kwargs,  # type: ignore[arg-type]
    )


def _arrancar_capturando(tmp_path: Path, **kwargs: object) -> tuple[SesionInteractiva | None, str]:
    """Construye el borde capturando stderr (construcción a nivel de objeto, sin CLI).

    Devuelve `(ctx, stderr)`. Se usa `redirect_stderr` porque aquí se construye el objeto
    directamente, no se pasa por `cli.main` (donde `capsys` capturaría igual).

    R1-06 W4 (W4-A1=A): una campaña legacy sin `M` (clase B) ya **no** se admite. El aviso
    de resolución legacy se emite y después el gate falla cerrado. Se captura el fatal y se
    devuelve `None` como `ctx`, para que el test asierte aviso + no admisión.
    """
    err = StringIO()
    try:
        with redirect_stderr(err):
            ctx: SesionInteractiva | None = _arrancar(tmp_path, **kwargs)
    except ErrorResolucionCampaña:
        return None, err.getvalue()
    return ctx, err.getvalue()


def _ocurre(marcador: str, flujo: str) -> int:
    """Número de ocurrencias de `marcador` en `flujo` (para el aserto «una sola vez»)."""
    return flujo.count(marcador)


# -- 1. legacy ganador: arranca, avisa por stderr, exactamente una vez --------------


def test_legacy_ganador_avisa_por_stderr_con_los_cuatro_literales(tmp_path: Path) -> None:
    """T-CLI-12: con solo `campaña_activa` (paso 3), el arranque avisa por stderr con los 4 literales.

    Es el caso central de W7: la campaña se resuelve por la vía legacy y el usuario **debe** saber
    que su configuración está en la vía vieja (§6.1). El aserto es de subcadena (el texto es fijo y
    los tests no debe asertar paráfrasis, §6.1).
    """
    _montar_legacy(tmp_path, LEGACY)

    ctx, err = _arrancar_capturando(tmp_path, campaña_activa=LEGACY)

    assert ctx is None, "W4-A1=A: la clase B sin M no entra en gameplay"
    for literal in LITERALES_EXIGIDOS:
        assert literal in err, f"el aviso no contiene el literal exigido {literal!r}: {err!r}"


def test_legacy_no_registrada_avisa_del_diagnostico_de_registro(tmp_path: Path) -> None:
    """F1 (SPEC §6.1 + §5.7): una legacy **sin `meta.json`** añade el diagnóstico de registro.

    El paso 3 «avisa si la campaña no está registrada, pero no aborta». Como **todas** las campañas
    reales de `storage/` son legacy sin `meta.json`, recomendar `--campaña` sin decir que será
    **rechazada** hasta registrarla (R1-06) mandaría al usuario a un callejón. Se aserta el
    diagnóstico por subcadena (texto fijo, no paráfrasis) y que el arranque **continúa**.
    """
    _montar_legacy(tmp_path, LEGACY)

    ctx, err = _arrancar_capturando(tmp_path, campaña_activa=LEGACY)

    assert ctx is None, "W4-A1=A: la resolución legacy no admite un storage clase B sin M"
    assert "no está registrada" in err, f"falta el diagnóstico de no registrada: {err!r}"
    assert "R1-06" in err, f"el diagnóstico debe citar la migración (R1-06): {err!r}"
    # El aviso base sigue presente junto al diagnóstico (no lo sustituye).
    for literal in LITERALES_EXIGIDOS:
        assert literal in err, f"el diagnóstico no debe borrar el literal {literal!r}: {err!r}"


def test_legacy_registrada_no_avisa_del_diagnostico_de_registro(tmp_path: Path) -> None:
    """F1 (contraste): una legacy **registrada** que gana por el paso 3 **no** añade el diagnóstico.

    Una campaña con `meta.json` válido no está «sin registrar»: el diagnóstico de R1-06 sería falso y
    confundiría. Se monta una campaña registrada como `campaña_activa` (sin `--campaña` ni selección
    persistida, así que gana el paso 3) y se comprueba que sale el aviso base pero **no** el
    diagnóstico de registro.
    """
    _registrar(tmp_path, REGISTRADA)

    ctx, err = _arrancar_capturando(tmp_path, campaña_activa=REGISTRADA)

    assert ctx.campaña_id == REGISTRADA
    assert MARCADOR_AVISO_LEGACY in err, f"el aviso base debe salir por la vía legacy: {err!r}"
    assert "no está registrada" not in err, (
        f"una legacy registrada no debe llevar el diagnóstico de R1-06: {err!r}"
    )


def test_legacy_avisa_exactamente_una_vez_por_arranque(tmp_path: Path) -> None:
    """El aviso se emite **una sola vez** por arranque (una llamada en la construcción).

    Se cuenta la aparición del marcador en stderr: dos emisiones (p. ej. si se imprimiera también
    en otro camino) serían un ruido que el usuario no debe recibir.
    """
    _montar_legacy(tmp_path, LEGACY)

    _ctx, err = _arrancar_capturando(tmp_path, campaña_activa=LEGACY)

    assert _ocurre(MARCADOR_AVISO_LEGACY, err) == 1, f"se esperaba una sola emisión: {err!r}"


def test_legacy_el_aviso_orienta_a_campana(tmp_path: Path) -> None:
    """El aviso es **accionable**: nombra `--campaña` como el mecanismo actual."""
    _montar_legacy(tmp_path, LEGACY)

    _ctx, err = _arrancar_capturando(tmp_path, campaña_activa=LEGACY)

    assert "--campaña" in err or "campaña <id>" in err, (
        f"el aviso no orienta a `--campaña`: {err!r}"
    )


# -- 2/3. explícita y persistida válidas: NO aviso legacy --------------------------


def test_explicita_valida_no_avisa_legacy(tmp_path: Path) -> None:
    """La vía `"explicita"` **no** emite el aviso legacy (aunque `campaña_activa` exista)."""
    _registrar(tmp_path, REGISTRADA)
    _montar_legacy(tmp_path, LEGACY)

    ctx, err = _arrancar_capturando(tmp_path, campaña=REGISTRADA, campaña_activa=LEGACY)

    assert ctx.campaña_id == REGISTRADA
    assert MARCADOR_AVISO_LEGACY not in err, f"no debía avisar en vía explícita: {err!r}"


def test_persistida_valida_no_avisa_legacy(tmp_path: Path) -> None:
    """La vía `"persistida"` **no** emite el aviso legacy (aunque `campaña_activa` exista).

    Se persiste una selección válida (paso 2 gana) con `campaña_activa` apuntando a una legacy: el
    aviso no debe aparecer porque la fuente que ganó no es el paso 3.
    """
    _registrar(tmp_path, REGISTRADA)
    _montar_legacy(tmp_path, LEGACY)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=REGISTRADA))

    ctx, err = _arrancar_capturando(tmp_path, campaña_activa=LEGACY)

    assert ctx.campaña_id == REGISTRADA
    assert MARCADOR_AVISO_LEGACY not in err, f"no debía avisar en vía persistida: {err!r}"


# -- 4/5/6. inválida/ausencia: error y SIN aviso legacy (no hay fallback) ----------


def test_explicita_invalida_no_cae_a_legacy_ni_avisa(tmp_path: Path) -> None:
    """Explícita inválida + legacy disponible ⇒ **error**, sin aviso legacy (no hay fallback, §5.3).

    Prueba que no hubo fallback: si lo hubiera, la resolución habría ganado por legacy y el aviso
    habría aparecido. El error sale en la construcción y **no** se emite el aviso del paso 3.
    """
    _montar_legacy(tmp_path, LEGACY)

    err = StringIO()
    with pytest.raises(ErrorResolucionCampaña), redirect_stderr(err):
        _arrancar(tmp_path, campaña="no_existe", campaña_activa=LEGACY)

    assert MARCADOR_AVISO_LEGACY not in err.getvalue(), (
        f"no debía avisar legacy tras una explícita inválida: {err.getvalue()!r}"
    )


def test_persistida_invalida_no_cae_a_legacy_ni_avisa(tmp_path: Path) -> None:
    """Persistida que apunta a legacy + legacy disponible ⇒ error, sin aviso legacy (§5.3)."""
    _montar_legacy(tmp_path, LEGACY)
    guardar_seleccion_de_campaña(tmp_path, CampañaSeleccionada(campaña_id=LEGACY))

    err = StringIO()
    with pytest.raises(ErrorResolucionCampaña), redirect_stderr(err):
        _arrancar(tmp_path, campaña_activa=LEGACY)

    assert MARCADOR_AVISO_LEGACY not in err.getvalue(), (
        f"no debía avisar legacy tras una persistida inválida: {err.getvalue()!r}"
    )


def test_ausencia_total_no_avisa_legacy(tmp_path: Path) -> None:
    """Sin explícita, sin persistida, sin `campaña_activa` ⇒ error, sin aviso legacy (D-6)."""
    err = StringIO()
    with pytest.raises(ErrorResolucionCampaña), redirect_stderr(err):
        _arrancar(tmp_path, campaña_activa=None)

    assert MARCADOR_AVISO_LEGACY not in err.getvalue(), (
        f"no debía avisar legacy en ausencia total: {err.getvalue()!r}"
    )


# -- 7. legacy no persiste ni muta nada (C-10) --------------------------------------


def test_legacy_no_persiste_ni_muta_nada(tmp_path: Path) -> None:
    """C-10: la vía legacy arranca **sin** crear `seleccion_campana.json` ni tocar `proyecto.json`/`meta.json`.

    El fallback no «promueve» el legacy a persistido, no registra la campaña y no repara nada
    (§6.1). Se comprueba por bytes: `config/proyecto.json` idéntico, sin artefacto de selección y la
    campaña sigue sin `meta.json`.
    """
    _montar_legacy(tmp_path, LEGACY)
    config = _escribir_config(tmp_path, campaña_activa=LEGACY)
    proyecto_antes = (config / "proyecto.json").read_bytes()
    meta = tmp_path / "campañas" / LEGACY / "meta.json"

    # W4-A1=A: la vía legacy resuelve el target pero NO lo admite (clase B sin `M`).
    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(config_dir=config, http_client=_SinRed(), storage_dir=tmp_path)

    assert not ruta_seleccion(tmp_path).exists(), "la vía legacy creó seleccion_campana.json"
    assert not meta.exists(), "la vía legacy creó/registró meta.json"
    assert (config / "proyecto.json").read_bytes() == proyecto_antes, (
        "la vía legacy modificó config/proyecto.json"
    )


# -- 8. el aviso va a stderr, no a stdout ------------------------------------------


def test_el_aviso_va_a_stderr_y_no_a_stdout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """D-14: el aviso va **siempre** por stderr; stdout queda limpio de él.

    Se construye por `cli.main` (con `SesionInteractiva` inyectada sobre `tmp_path`) para capturar
    ambos flujos con `capsys` en el camino productivo real.
    """
    _montar_legacy(tmp_path, LEGACY)
    config = _escribir_config(tmp_path, campaña_activa=LEGACY)
    parcial = functools.partial(
        SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=tmp_path
    )
    _monkeypatch_instalar(parcial)

    try:
        codigo = cli.main([])
    finally:
        _monkeypatch_restaurar()

    capturado = capsys.readouterr()
    assert codigo == 2, "W4-A1=A: la clase B sin M no arranca (fatal accionable, sin REPL)"
    assert MARCADOR_AVISO_LEGACY in capturado.err, (
        f"el aviso debía estar en stderr: {(capturado.err or '')[:200]!r}"
    )
    assert MARCADOR_AVISO_LEGACY not in capturado.out, (
        f"el aviso no debe ir a stdout: {(capturado.out or '')[:200]!r}"
    )


# -- 10. --debug y sin --debug: el aviso aparece igual (D-14) ----------------------


def test_el_aviso_aparece_con_y_sin_debug(tmp_path: Path) -> None:
    """D-14: el aviso **no** se condiciona a `--debug`; el texto es **idéntico** en los dos casos.

    `debug` no influye en la resolución de la campaña, así que el aviso del paso 3 debe ser **igual**
    con y sin él. Se usa el **mismo** `campaña_activa` (mismo id) en dos directorios aislados para que
    las dos capturas sean comparables, y se aserta la **igualdad** del texto completo (no solo la
    presencia del marcador): si `--debug` añadiera o quitara texto al aviso, la igualdad fallaría.
    """
    sub_con_debug = tmp_path / "con_debug"
    sub_con_debug.mkdir()
    _montar_legacy(sub_con_debug, LEGACY)
    _, err_con_debug = _arrancar_capturando(sub_con_debug, campaña_activa=LEGACY, debug=True)

    sub_sin_debug = tmp_path / "sin_debug"
    sub_sin_debug.mkdir()
    _montar_legacy(sub_sin_debug, LEGACY)
    _, err_sin_debug = _arrancar_capturando(sub_sin_debug, campaña_activa=LEGACY, debug=False)

    assert MARCADOR_AVISO_LEGACY in err_con_debug, f"sin aviso con --debug: {err_con_debug!r}"
    assert err_con_debug == err_sin_debug, (
        f"el aviso debe ser idéntico con y sin `--debug`: {err_con_debug!r} != {err_sin_debug!r}"
    )


# -- 9. distinción con el aviso de W6 (sesión histórica pre-R1-04) -----------------


def test_el_aviso_legacy_no_se_confunde_con_el_de_sesion_historica_de_w6(
    tmp_path: Path,
) -> None:
    """W7 (resolución legacy) y W6 (sesión histórica sin vínculo) son causas **distintas**.

    Construir el borde en vía legacy **no** emite el aviso de W6 (que solo sale al **continuar** una
    sesión pre-R1-04). Y continuar una sesión histórica con una campaña **resuelta por explícita** no
    emite el aviso de W7. Se comprueba que ninguno de los dos se dispara por la causa del otro.
    """
    # (a) construcción legacy: aviso de W7 sí, aviso de W6 no; y el gate no admite clase B.
    _montar_legacy(tmp_path, LEGACY)
    ctx, err = _arrancar_capturando(tmp_path, campaña_activa=LEGACY)
    assert ctx is None, "W4-A1=A: la clase B sin M no entra en gameplay"
    assert MARCADOR_AVISO_LEGACY in err
    assert "no registra campaña" not in err, "el aviso de W6 no debe salir en la construcción"

    # (b) continuar una sesión histórica con campaña resuelta por **explícita** (vía no-legacy):
    #     sale el aviso de W6, pero **no** el de W7. La campaña debe ser CURRENT (con M) para
    #     que el gate la admita; el aviso de sesión histórica vive en `continuar_ultima`.
    _registrar(tmp_path, REGISTRADA)
    _inicializar(tmp_path, REGISTRADA)
    historica = Sesion.crear(tmp_path / "sesiones", id="s-historica")
    historica.registrar_usuario("turno viejo")
    ctx2 = _arrancar(tmp_path, campaña=REGISTRADA, campaña_activa=LEGACY)
    err2 = StringIO()
    with redirect_stderr(err2):
        ctx2.continuar_ultima()

    assert "no registra campaña" in err2.getvalue(), "W6 debía avisar de la sesión histórica"
    assert MARCADOR_AVISO_LEGACY not in err2.getvalue(), (
        "el aviso de W7 (resolución legacy) no debe salir con una campaña resuelta por explícita"
    )


# -- 11. la resolución es al arrancar, independiente del despacho --nueva/--continuar --


def test_el_aviso_legacy_sale_tambien_con_nueva_y_continuar(tmp_path: Path) -> None:
    """La resolución de campaña ocurre en `__init__`: el aviso sale igual con `--nueva`/`--continuar`.

    El aviso es sobre la **campaña resuelta** (arranque), no sobre el despacho de sesión. Se ejercita
    el camino productivo `cli.main(["--continuar"])` y `cli.main(["--nueva"])` con config legacy y se
    comprueba que el aviso aparece en los dos.
    """
    for flag in (["--nueva"], ["--continuar"]):
        sub = tmp_path / flag[0].lstrip("-")
        sub.mkdir()
        _montar_legacy(sub, LEGACY)
        config = _escribir_config(sub, campaña_activa=LEGACY)
        parcial = functools.partial(
            SesionInteractiva, config_dir=config, http_client=_SinRed(), storage_dir=sub
        )
        err = StringIO()
        _monkeypatch_instalar(parcial)
        try:
            with redirect_stderr(err):
                codigo = cli.main(flag)
        finally:
            _monkeypatch_restaurar()
        assert codigo == 2, f"`{flag[0]}` debía fallar cerrado (W4-A1=A): rc={codigo}"
        assert MARCADOR_AVISO_LEGACY in err.getvalue(), (
            f"el aviso legacy debía salir con `{flag[0]}`: {err.getvalue()!r}"
        )


# -- utilidades de inyección de `cli.SesionInteractiva` sin `monkeypatch` ----------


_CLI_SESION_ORIGINAL: object = cli.SesionInteractiva


#: `cli.repl` de reserva: `cli.main` lo invoca tras el despacho; sin sustituirlo, la REPL real
#: lee de stdin y el test se cuelga o revienta bajo `capsys`. Se inyecta un no-op como en
#: `tests/test_cli_campana.py`.
_CLI_REPL_ORIGINAL: object = cli.repl


def _monkeypatch_instalar(parcial: functools.partial) -> None:
    """Sustituye `cli.SesionInteractiva` y `cli.repl` por dobles con los dirs del test."""
    cli.SesionInteractiva = parcial  # type: ignore[assignment]
    cli.repl = lambda _ctx: 0  # type: ignore[assignment]


def _monkeypatch_restaurar() -> None:
    cli.SesionInteractiva = _CLI_SESION_ORIGINAL  # type: ignore[assignment]
    cli.repl = _CLI_REPL_ORIGINAL  # type: ignore[assignment]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
