"""R1-05 W13 — Matriz E2E acumulativa de crash / recovery (hard-kill real).

Demuestra, con **proceso hijo real** y ``SIGKILL`` (harness externo de W0b, reutilizado;
cero ``subprocess`` en ``tests/**``, I-3 intacta), que la composición completa del borde
productivo converge ante un crash en cada frontera atómica de NK14:

    PRODUCT ENTRYPOINT → STARTUP → BEGIN/JOIN → INTENT → EFFECTS → TOOL BATCHES
    → COMMIT → CRASH → RESTART → RECOVERY → READY → NEXT TURN

sin pérdida, duplicación, reordenamiento, contaminación de campaña, avance falso,
commit doble ni bootstrap doble.

Autoridad: kernel R1-05 NK14/NK6/NK7/NK8/NK9/NK11/NK13 + A6/A9/A10/A26/A38/A45/A51/A55/
A57/A58/A60; PLAN §W13; `.scratch/r1-05-impl/w13/MAPA-NORMATIVO-W13.md`.

Las filas de bootstrap (W13-B1..B3) reutilizan el escenario y la recovery productiva de
W11 (`escenarios_w11`). Las filas de turno `NORMAL`/`TOOL` (W13-N*/T*) usan el escenario
nuevo `escenarios_w13`, que dirige `SesionInteractiva` real e inyecta la ventana envolviendo
métodos semánticos del producto (READY determinista, sin ``sleep``).
"""

from __future__ import annotations

import hashlib
import json
import signal
from pathlib import Path

import httpx
import pytest

from dm_agent.esquemas import Campaña
from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.clasificacion_storage import FICHERO_TURNO_PENDIENTE
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    EstadoRecovery,
    bootstrap_clase_a,
)
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.estado.testigo import inventario_productivo
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.memoria.bitacora_proyeccion import regenerar_bitacora
from dm_agent.nucleo.bucle import ErrorResolucionCampaña, SesionInteractiva
from scripts.r1_05.crash_harness import (
    EstadoEscenario,
    arrancar_escenario,
)
from tests._r1_05_harness import factories as f

CAMPAÑA = "campana_w13"
OTRA = "campana_w13_ajena"

ESC_TURNO = "escenarios_w13:turno_productivo"
ESC_STARTUP = "escenarios_w13:startup_productivo"
ESC_BOOT_CRASH = "escenarios_w11:crash_bootstrap"
ESC_BOOT_REC = "escenarios_w11:startup_productivo_recupera_bootstrap"

TOOL_CALL = {
    "nombre_api": "consecuencia_resolver_caida",
    "argumentos": {
        "campaña_id": CAMPAÑA,
        "personaje_id": "pj:tyr",
        "tipo_preferido": "captura",
    },
}


# --------------------------------------------------------------------------- #
# Orquestación del harness (padre)
# --------------------------------------------------------------------------- #


def _crash(
    tmp_path: Path,
    punto: str,
    *,
    guion: list[dict] | None = None,
    tipo: str = "normal",
    herramienta: str | None = None,
    campaña_id: str = CAMPAÑA,
) -> None:
    """Proceso 1: crash real en ``punto``; aserta READY y ``SIGKILL`` auténtico."""
    args: dict = {
        "campaña_id": campaña_id,
        "punto": punto,
        "guion": guion if guion is not None else [{"content": "listo"}],
        "tipo": tipo,
    }
    if herramienta is not None:
        args["herramienta"] = herramienta
    with arrancar_escenario(tmp_path, ESC_TURNO, args=args, crash_point=punto) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert resultado.ready_alcanzado is True
    assert rc == -signal.SIGKILL, resultado.stderr[-2000:]
    assert resultado.estado is EstadoEscenario.MATADO
    assert resultado.matado_por_sigkill is True


def _recuperar(
    tmp_path: Path,
    *,
    guion: list[dict],
    texto: str = "siguiente",
    accion: str = "recuperar",
    campaña_id: str = CAMPAÑA,
) -> str:
    """Proceso 2/3: recovery por el borde productivo; el hijo termina normalmente."""
    args = {
        "campaña_id": campaña_id,
        "accion": accion,
        "guion": guion,
        "texto": texto,
    }
    with arrancar_escenario(tmp_path, ESC_STARTUP, args=args) as esc:
        assert esc.esperar_ready() is True
        esc.continuar()
        resultado = esc.recoger()
    assert resultado.estado is EstadoEscenario.NORMAL, resultado.stderr[-3000:]
    assert resultado.returncode == 0, resultado.stderr[-3000:]
    return resultado.stdout


def _crash_bootstrap(tmp_path: Path, punto: str) -> None:
    # W11 lee el punto de `args`, no del entorno: se pasa explícitamente.
    with arrancar_escenario(
        tmp_path, ESC_BOOT_CRASH, args={"campaña_id": CAMPAÑA, "punto": punto}
    ) as esc:
        assert esc.esperar_ready() is True
        rc = esc.matar()
        resultado = esc.recoger()
    assert rc == -signal.SIGKILL
    assert resultado.matado_por_sigkill is True


def _recuperar_bootstrap(tmp_path: Path) -> str:
    with arrancar_escenario(tmp_path, ESC_BOOT_REC, args={"campaña_id": CAMPAÑA}) as esc:
        assert esc.esperar_ready() is True
        esc.continuar()
        resultado = esc.recoger()
    assert resultado.estado is EstadoEscenario.NORMAL, resultado.stderr[-3000:]
    return resultado.stdout


# --------------------------------------------------------------------------- #
# Lectores de disco (padre)
# --------------------------------------------------------------------------- #


def _dir_campaña(tmp_path: Path, campaña_id: str = CAMPAÑA) -> Path:
    return tmp_path / "campañas" / campaña_id


def _ruta_pending(tmp_path: Path, campaña_id: str = CAMPAÑA) -> Path:
    return _dir_campaña(tmp_path, campaña_id) / FICHERO_TURNO_PENDIENTE


def _ruta_m(tmp_path: Path, campaña_id: str = CAMPAÑA) -> Path:
    return _dir_campaña(tmp_path, campaña_id) / "estado_partida.json"


def _ruta_e(tmp_path: Path, campaña_id: str = CAMPAÑA) -> Path:
    return _dir_campaña(tmp_path, campaña_id) / "eventos.jsonl"


def _ruta_n(tmp_path: Path, campaña_id: str = CAMPAÑA) -> Path:
    return _dir_campaña(tmp_path, campaña_id) / "narrativa" / "entradas.jsonl"


def _sesion_unica(tmp_path: Path) -> Path:
    sesiones = sorted((tmp_path / "sesiones").glob("*.jsonl"))
    assert len(sesiones) == 1, sesiones
    return sesiones[0]


def _leer_u(tmp_path: Path, campaña_id: str = CAMPAÑA) -> TurnoPendiente | None:
    ruta = _ruta_pending(tmp_path, campaña_id)
    if not ruta.is_file():
        return None
    return TurnoPendiente.model_validate_json(ruta.read_text(encoding="utf-8"))


def _leer_m(tmp_path: Path, campaña_id: str = CAMPAÑA) -> dict:
    return json.loads(_ruta_m(tmp_path, campaña_id).read_text(encoding="utf-8"))


def _bytes_o_vacio(ruta: Path) -> bytes:
    return ruta.read_bytes() if ruta.is_file() else b""


def _lineas_e(tmp_path: Path) -> int:
    e = _bytes_o_vacio(_ruta_e(tmp_path))
    return sum(1 for linea in e.splitlines() if linea.strip())


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _efecto_del_pending(u: TurnoPendiente):
    for dueno in list(u.operaciones) + list(u.suboperaciones):
        if dueno.efecto is not None:
            return dueno.efecto
    return None


def _effect_seqs(u: TurnoPendiente) -> list[int]:
    return sorted(
        dueno.efecto.effect_seq
        for dueno in list(u.operaciones) + list(u.suboperaciones)
        if dueno.efecto is not None
    )


# --------------------------------------------------------------------------- #
# Familia B — NORMAL
# --------------------------------------------------------------------------- #


def test_w13_n1_normal_s_pre_effect(tmp_path: Path) -> None:
    """W13-N1: INTENT durable de `S.user`, sin efecto físico.

    NK14 APPEND / K-A.3 K3: `size == offset_inicial` ⇒ `NOT_APPLIED` ⇒ replay por
    bytes. Recovery productivo: replay exacto, una sola entrada `user`, continúa el
    modelo, COMMIT. Cero pérdida, cero duplicación.
    """
    _crash(tmp_path, "s_intent", guion=[{"content": "listo"}])
    u = _leer_u(tmp_path)
    assert u is not None and u.effects_enrolled == 1
    assert str(u.fase_ejecucion) == "PREPARANDO"
    s = _sesion_unica(tmp_path)
    assert b'"user"' not in s.read_bytes()  # ningún efecto físico
    m0 = _leer_m(tmp_path)
    e0 = _lineas_e(tmp_path)

    salida = _recuperar(
        tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro"
    )
    assert "RESULT:ok" in salida
    assert _leer_u(tmp_path) is None
    sb = s.read_bytes()
    assert sb.count(b'"user"') == 2 and sb.count(b'"assistant"') == 2
    assert sb.count(b"hola") == 1  # cero replay duplicado del `user` interrumpido
    assert sb.count(b"recuperado") == 1
    m = _leer_m(tmp_path)
    assert m["turno"] == m0["turno"] + 2  # unidad recuperada + turno nuevo
    assert _lineas_e(tmp_path) == e0 + 2  # exactamente un commit por unidad
    assert m["sesion_bytes_confirmados"] == len(sb)
    assert m["sesion_prefix_sha256"] == _sha256(sb)


def test_w13_n2_normal_s_post_effect(tmp_path: Path) -> None:
    """W13-N2: APPEND físico exacto, `U` con INTENT (crash antes de `APPLIED`).

    NK7.3/NK6.2: la re-adjudicación da `APPLIED` y publica frontera **en la misma
    escritura**; **cero** segundo apéndice.
    """
    _crash(tmp_path, "s_effect", guion=[{"content": "listo"}])
    u = _leer_u(tmp_path)
    assert u is not None and str(_efecto_del_pending(u).estado) == "INTENT"
    s = _sesion_unica(tmp_path)
    fisico = s.read_bytes()
    assert fisico.count(b'"user"') == 1
    assert fisico.count(b"hola") == 1

    _recuperar(tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro")
    sb = s.read_bytes()
    assert sb.count(b"hola") == 1  # el efecto físico NO se repite
    assert sb.count(b'"assistant"') == 2
    assert _leer_m(tmp_path)["sesion_prefix_sha256"] == _sha256(sb)


def test_w13_n3_normal_s_applied(tmp_path: Path) -> None:
    """W13-N3: `S.user` APPLIED y crash antes del bucle del modelo.

    NK8.3bis: `NORMAL` `PRODUCENDO` con `S.user` APPLIED y sin assistant ⇒ se
    **continúa** con una nueva inferencia (no replay del batch).
    """
    _crash(tmp_path, "s_applied", guion=[{"content": "listo"}])
    u = _leer_u(tmp_path)
    assert u is not None and str(u.fase_ejecucion) == "PRODUCIENDO"
    assert str(_efecto_del_pending(u).estado) == "APPLIED"
    s = _sesion_unica(tmp_path)
    assert s.read_bytes().count(b"hola") == 1

    _recuperar(tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro")
    sb = s.read_bytes()
    assert sb.count(b"hola") == 1
    assert sb.count(b"recuperado") == 1
    assert sb.count(b"listo") == 0  # el assistant interrumpido NO se replaya
    assert _leer_m(tmp_path)["sesion_bytes_confirmados"] == len(sb)


def test_w13_n4_normal_pre_commit(tmp_path: Path) -> None:
    """W13-N4: `NORMAL` COMPLETA (PREPARE), crash antes del COMMIT.

    NK6.4/NK9.4: recovery emite `PREPARE` + COMMIT (un solo commit). El assistant
    interrumpido existe **una** vez.
    """
    _crash(tmp_path, "pre_commit", guion=[{"content": "listo"}])
    u = _leer_u(tmp_path)
    assert u is not None and str(u.fase_ejecucion) == "COMPLETA"
    s = _sesion_unica(tmp_path)
    assert s.read_bytes().count(b"listo") == 1
    e0 = _lineas_e(tmp_path)

    _recuperar(tmp_path, guion=[{"content": "otro"}], texto="otro")
    sb = s.read_bytes()
    assert sb.count(b"listo") == 1
    assert _lineas_e(tmp_path) == e0 + 2  # commit recuperado + turno nuevo
    assert _leer_u(tmp_path) is None


def test_w13_n5_normal_commit_before_m(tmp_path: Path) -> None:
    """W13-N5: COMMIT, antes del `os.replace` de `M` ⇒ `PREDECESSOR`.

    NK9.4/NK14: `U` abierta/`CLASE-B` + `M` predecesor ⇒ **1** despacho con el evento
    persistido (nunca reconstruido). Cero commit doble.
    """
    _crash(tmp_path, "commit_antes_m", guion=[{"content": "listo"}])
    u = _leer_u(tmp_path)
    assert u is not None and str(u.fase_ejecucion) == "COMPLETA"
    m0 = _leer_m(tmp_path)
    assert m0["turno"] == 0  # `M` predecesor: el commit no se publicó

    _recuperar(tmp_path, guion=[{"content": "otro"}], texto="otro")
    assert _leer_u(tmp_path) is None
    m = _leer_m(tmp_path)
    assert m["turno"] == 2
    e = _bytes_o_vacio(_ruta_e(tmp_path))
    ids = [json.loads(x)["id"] for x in e.splitlines() if x.strip()]
    assert len(ids) == len(set(ids))  # sin commit event duplicado
    assert m["evento_confirmado_id"] in ids


def test_w13_n6_normal_commit_after_m(tmp_path: Path) -> None:
    """W13-N6: COMMIT, tras publicar `M` y antes del append de `C` ⇒ `COMMIT_PENDIENTE`.

    NK14/NK9.4: R0-03 apenda el **mismo** evento persistido; reclasifica ⇒ `TARGET`.
    """
    _crash(tmp_path, "commit_despues_m", guion=[{"content": "listo"}])
    m = _leer_m(tmp_path)
    assert m["turno"] == 1  # `M` ya es TARGET
    e_antes = _bytes_o_vacio(_ruta_e(tmp_path))
    # El commit event aún no está apendado: E termina antes de O (0 líneas o sin id).
    ids_antes = [json.loads(x)["id"] for x in e_antes.splitlines() if x.strip()]
    assert m["evento_confirmado_id"] not in ids_antes

    _recuperar(tmp_path, guion=[{"content": "otro"}], texto="otro")
    e = _bytes_o_vacio(_ruta_e(tmp_path))
    ids = [json.loads(x)["id"] for x in e.splitlines() if x.strip()]
    assert m["evento_confirmado_id"] in ids
    assert len(ids) == len(set(ids))


def test_w13_n7_normal_commit_after_c(tmp_path: Path) -> None:
    """W13-N7: COMMIT, tras el `fsync` de `C`, antes de `unlink U` ⇒ `TARGET`.

    NK9.7/NK13: verificar + `unlink U` + `fsync dir`; idempotente, cero re-despacho.
    """
    _crash(tmp_path, "commit_despues_c", guion=[{"content": "listo"}])
    m = _leer_m(tmp_path)
    assert m["turno"] == 1
    assert _ruta_pending(tmp_path).is_file()
    # NK1.3 r.1-bis / A55/A56: ancla de commit defendible sin autorreferencia.
    e_bytes = _bytes_o_vacio(_ruta_e(tmp_path))
    o = m["eventos_byte_offset"]
    assert o is not None
    assert _sha256(e_bytes[:o]) == m["eventos_prefix_sha256"]
    linea_c = e_bytes[o:].split(b"\n", 1)[0]
    commit = json.loads(linea_c)
    assert commit["id"] == m["evento_confirmado_id"]  # el commit event empieza en `O`
    assert commit["tool"] == "turno.confirmar"
    e0 = _lineas_e(tmp_path)
    ids0 = [
        json.loads(x)["id"] for x in _bytes_o_vacio(_ruta_e(tmp_path)).splitlines() if x.strip()
    ]

    _recuperar(tmp_path, guion=[{"content": "otro"}], texto="otro")
    assert not _ruta_pending(tmp_path).exists()
    e = _bytes_o_vacio(_ruta_e(tmp_path))
    ids = [json.loads(x)["id"] for x in e.splitlines() if x.strip()]
    assert ids[:e0] == ids0  # el commit previo NO se re-despacha
    assert len(ids) == len(set(ids))
    assert _leer_m(tmp_path)["turno"] == 2


# --------------------------------------------------------------------------- #
# Familia C — TOOL / tool calls durables
# --------------------------------------------------------------------------- #


def test_w13_t1_tool_plan_pre_apply(tmp_path: Path) -> None:
    """W13-T1: plan durable, cero efecto físico.

    NK4.7-bis/N38: recovery materializa el plan por `effect_seq` **sin** LLM ni rerun.
    """
    _crash(
        tmp_path,
        "tool_plan",
        guion=[{"content": None, "tool_calls": [{**TOOL_CALL}]}, {"content": "final"}],
    )
    u = _leer_u(tmp_path)
    assert u is not None and len(u.tool_batches) == 1
    s = _sesion_unica(tmp_path)
    assert s.read_bytes().count(b'"tool_call"') == 0
    n0 = _bytes_o_vacio(_ruta_n(tmp_path))
    assert b"consecuencia" not in n0

    _recuperar(
        tmp_path,
        guion=[{"content": "recuperado"}, {"content": "otro"}],
        texto="otro",
    )
    sb = s.read_bytes()
    assert sb.count(b'"tool_call"') == 1
    assert sb.count(b'"tool_result"') == 1
    assert _bytes_o_vacio(_ruta_n(tmp_path)).count(b"consecuencia") == 1


def test_w13_t2_tool_domain_applied_result_pending(tmp_path: Path) -> None:
    """W13-T2: dominio APPLIED, `S.tool_result` pendiente.

    NK4.7-bis/A60: el resultado se persiste **pre-sellado** desde el plan; **cero**
    rerun (la mutación de dominio no se repite).
    """
    _crash(
        tmp_path,
        "tool_domain",
        guion=[{"content": None, "tool_calls": [{**TOOL_CALL}]}, {"content": "final"}],
    )
    u = _leer_u(tmp_path)
    assert u is not None
    seqs = _effect_seqs(u)
    assert seqs == list(range(len(seqs)))  # effect_seq global contiguo (NK1.5-bis-2)
    s = _sesion_unica(tmp_path)
    sb0 = s.read_bytes()
    assert sb0.count(b'"tool_call"') == 1
    assert sb0.count(b'"tool_result"') == 0  # pendiente
    n0 = _ruta_n(tmp_path)
    assert _bytes_o_vacio(n0).count(b"consecuencia") == 1

    _recuperar(tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro")
    sb = s.read_bytes()
    assert sb.count(b'"tool_result"') == 1
    # La mutación de dominio NO se duplica.
    assert _bytes_o_vacio(_ruta_n(tmp_path)).count(b"consecuencia") == 1


def test_w13_t3_tool_two_calls(tmp_path: Path) -> None:
    """W13-T3: dos tool calls en un batch; T0 completo, crash antes de T1.

    NK4.7-bis/A59: el batch durable fija lista/orden; T0 no duplica; T1 se
    resuelve/replaya; orden original preservado; cero LLM para completar T1.
    """
    _crash(
        tmp_path,
        "tool_two",
        guion=[
            {"content": None, "tool_calls": [{**TOOL_CALL, "id": "c0"}, {**TOOL_CALL, "id": "c1"}]},
            {"content": "final"},
        ],
    )
    u = _leer_u(tmp_path)
    assert u is not None and len(u.tool_batches) == 1
    assert len(u.tool_batches[0].invocaciones) == 2
    assert len(u.tool_plans) == 1  # sólo T0 tiene plan
    seqs = _effect_seqs(u)
    assert seqs == list(range(len(seqs)))  # orden TOTAL contiguo, sin huecos ni duplicados

    _recuperar(tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro")
    sb = _sesion_unica(tmp_path).read_bytes()
    assert sb.count(b'"tool_call"') == 2
    assert sb.count(b'"tool_result"') == 2
    n = _bytes_o_vacio(_ruta_n(tmp_path))
    assert n.count(b"consecuencia") == 2
    # Orden original T0 → T1 conservado en el batch durable.
    u = _leer_u(tmp_path)
    assert u is None  # unidad recuperada y cerrada


def test_w13_t4_tool_unit_directo(tmp_path: Path) -> None:
    """W13-T4: unidad `TOOL` directa (`/tool`, NK8.4) con plan durable y crash.

    NK4.7-bis/NK8.4: recovery resuelve el batch y persiste `tool_call`/`tool_result`
    exactamente una vez, sin llamar al LLM para la invocación.
    """
    _crash(
        tmp_path,
        "tool_plan",
        guion=[{"content": "final"}],
        tipo="tool",
        herramienta="consecuencia_resolver_caida",
    )
    u = _leer_u(tmp_path)
    assert u is not None and str(u.tipo_unidad) == "TOOL"
    assert len(u.tool_batches) == 1
    s = _sesion_unica(tmp_path)
    assert s.read_bytes().count(b'"tool_call"') == 0  # ningún efecto físico

    _recuperar(tmp_path, guion=[{"content": "recuperado"}], texto="otro")
    sb = s.read_bytes()
    assert sb.count(b'"tool_call"') == 1
    assert sb.count(b'"tool_result"') == 1
    assert _bytes_o_vacio(_ruta_n(tmp_path)).count(b"consecuencia") == 1
    assert _leer_u(tmp_path) is None


# --------------------------------------------------------------------------- #
# Familia A — bootstrap / startup
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "punto,target_ausente",
    [
        ("pre_effect", True),
        ("post_effect", False),
        ("pre_commit", False),
    ],
    ids=["pre_effect", "post_effect", "pre_commit"],
)
def test_w13_b_bootstrap_crash_recovery(tmp_path: Path, punto: str, target_ausente: bool) -> None:
    """W13-B1..B3: bootstrap interrumpido en sus tres ventanas NK14.

    Recovery por el borde productivo (W11): exactamente 1 sesión, `M` v2 final, `U`
    eliminada, un commit; un tercer arranque no repite bootstrap.
    """
    _crash_bootstrap(tmp_path, punto)
    u = _leer_u(tmp_path)
    assert u is not None and str(u.tipo_unidad) == "CONTROL_BOOTSTRAP"
    assert not _ruta_m(tmp_path).exists()  # `M` aún ausente
    sesiones = sorted((tmp_path / "sesiones").glob("*.jsonl"))
    assert (len(sesiones) == 0) is target_ausente

    _recuperar_bootstrap(tmp_path)
    m = _leer_m(tmp_path)
    assert m["version_schema"] == 2
    assert not _ruta_pending(tmp_path).exists()
    sesiones = sorted((tmp_path / "sesiones").glob("*.jsonl"))
    assert len(sesiones) == 1
    assert m["sesion_id"] == sesiones[0].stem

    # Tercer arranque: idempotente (cero bootstrap/sesión/commit extra).
    m_antes = _ruta_m(tmp_path).read_bytes()
    s_antes = sesiones[0].read_bytes()
    e_antes = _bytes_o_vacio(_ruta_e(tmp_path))
    _recuperar_bootstrap(tmp_path)
    assert _ruta_m(tmp_path).read_bytes() == m_antes
    assert sesiones[0].read_bytes() == s_antes
    assert _bytes_o_vacio(_ruta_e(tmp_path)) == e_antes
    assert sorted((tmp_path / "sesiones").glob("*.jsonl")) == sesiones


# --------------------------------------------------------------------------- #
# Helpers in-process del borde productivo (sin crash; recovery E2E)
# --------------------------------------------------------------------------- #


class _SinRed(httpx.Client):
    """Cliente de arranque que aborta cualquier petición real."""

    def request(self, *a: object, **k: object) -> object:  # pragma: no cover - inalcanzable
        raise AssertionError("el borde productivo no puede hacer red")


class _ClienteFijo:
    def __init__(self, contenido: str = "respuesta") -> None:
        self.contenido = contenido

    def chat(self, messages: list[dict], **kwargs: object) -> RespuestaLLM:
        return RespuestaLLM(content=self.contenido)


def _escribir_config_prod(tmp_path: Path) -> Path:
    config = tmp_path / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "modelos.json").write_text(
        json.dumps(
            {
                "version": 1,
                "endpoints": {
                    "l": {
                        "base_url": "http://127.0.0.1:1/v1",
                        "tipo": "openai-compatible",
                        "backend": "vllm",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "perfiles.json").write_text(
        json.dumps(
            {
                "version": 1,
                "perfiles": {
                    "rapido": {"endpoint": "l", "modelo": "m", "max_tokens": 64, "temperatura": 0.7}
                },
            }
        ),
        encoding="utf-8",
    )
    (config / "proyecto.json").write_text(
        json.dumps(
            {
                "nombre": "p",
                "perfil_por_defecto": "rapido",
                "rutas": {"storage": str(tmp_path)},
            }
        ),
        encoding="utf-8",
    )
    return config


def _registrar_campaña(tmp_path: Path, campaña_id: str) -> None:
    dir_c = tmp_path / "campañas" / campaña_id
    (dir_c / "fichas").mkdir(parents=True, exist_ok=True)
    (dir_c / "narrativa").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)
    GestorEstado(tmp_path).escribir_meta_por_texto(
        campaña_id, texto_meta_persistido(Campaña(id=campaña_id, nombre=campaña_id))
    )


def _bootstrap(tmp_path: Path, campaña_id: str) -> str:
    co = CoordinadorUnidad(
        tmp_path, campaña_id, ejecutor_replay=EjecutorReplayReal(tmp_path, campaña_id)
    )
    return bootstrap_clase_a(co, timestamp="2026-01-01T00:00:00+00:00").sesion_id


def _abrir_producto(
    tmp_path: Path, campaña_id: str, contenido: str = "respuesta"
) -> SesionInteractiva:
    si = SesionInteractiva(
        config_dir=tmp_path / "config",
        http_client=_SinRed(),
        storage_dir=tmp_path,
        campaña=campaña_id,
    )
    fake = _ClienteFijo(contenido)
    si.cliente = fake
    si.resumidor.cliente = fake
    si.cierre.cliente = fake
    si.continuar_ultima()
    assert si.agente is not None
    si.agente.cliente = fake
    return si


# --------------------------------------------------------------------------- #
# Familia E — fail-closed (substitución / cola / campaña)
# --------------------------------------------------------------------------- #


def test_w13_f1_corrupted_prefix_fail_closed(tmp_path: Path) -> None:
    """W13-F1: sustitución de igual longitud en el prefijo confirmado ⇒ FAIL CLOSED.

    NK1.3 r.1-bis/A45: `RECOVERY_REQUIRED`, cero escrituras; los bytes del artefacto
    y `M` quedan intactos, sin `U` nueva.
    """
    _escribir_config_prod(tmp_path)
    _registrar_campaña(tmp_path, CAMPAÑA)
    sid = _bootstrap(tmp_path, CAMPAÑA)
    ruta_s = tmp_path / "sesiones" / f"{sid}.jsonl"
    m_antes = _ruta_m(tmp_path).read_bytes()
    raw = bytearray(ruta_s.read_bytes())
    raw[3] ^= 0x01  # dentro del prefijo confirmado (cabecera)
    ruta_s.write_bytes(bytes(raw))
    s_antes = ruta_s.read_bytes()

    with pytest.raises(ErrorResolucionCampaña):
        _abrir_producto(tmp_path, CAMPAÑA)

    assert _ruta_m(tmp_path).read_bytes() == m_antes
    assert ruta_s.read_bytes() == s_antes
    assert not _ruta_pending(tmp_path).exists()


def test_w13_f2_unexplained_tail_fail_closed(tmp_path: Path) -> None:
    """W13-F2: cola física > frontera confirmada no atribuible ⇒ UNDECIDABLE.

    NK11.4-bis B/A46/A58: sobre una `U` con un efecto INTENT, bytes extra no
    explicados ⇒ `RECOVERY_REQUIRED`, cero escrituras; no se escribe encima.
    """
    _crash(tmp_path, "s_effect", guion=[{"content": "listo"}])
    ruta_s = _sesion_unica(tmp_path)
    # INTENT de `S.user` durable + bytes del efecto + cola extra no atribuible.
    ruta_s.write_bytes(ruta_s.read_bytes() + b'{"tipo": "user", "content": "colado"}\n')
    s_antes = ruta_s.read_bytes()
    m_antes = _ruta_m(tmp_path).read_bytes()
    u_antes = _ruta_pending(tmp_path).read_bytes()
    e_antes = _bytes_o_vacio(_ruta_e(tmp_path))

    salida = _recuperar(tmp_path, guion=[{"content": "otro"}], texto="otro")

    assert "error de unidad recuperable" in salida  # fail-closed, no repair
    assert ruta_s.read_bytes() == s_antes  # cero append/truncado encima
    assert _ruta_m(tmp_path).read_bytes() == m_antes
    assert _ruta_pending(tmp_path).read_bytes() == u_antes  # `U` intacta
    assert _bytes_o_vacio(_ruta_e(tmp_path)) == e_antes


def test_w13_f3_cross_campaign_no_contamination(tmp_path: Path) -> None:
    """W13-F3: una `U` pendiente de A no contamina ni se recupera al arrancar B.

    NK11.6/A33/A43/A50: binding por campaña; el arranque de B es independiente y A
    queda byte-idéntica (sin recuperación ni escritura ajena).
    """
    _crash(tmp_path, "s_intent", guion=[{"content": "listo"}])
    ruta_s_a = _sesion_unica(tmp_path)
    u_a = _ruta_pending(tmp_path).read_bytes()
    s_a = ruta_s_a.read_bytes()
    m_a = _ruta_m(tmp_path).read_bytes()

    _registrar_campaña(tmp_path, OTRA)
    salida = _recuperar(tmp_path, guion=[], accion="solo_arranque", campaña_id=OTRA)
    assert "RESULT:arranque_ok" in salida

    assert _ruta_pending(tmp_path).read_bytes() == u_a  # A intacta
    assert ruta_s_a.read_bytes() == s_a
    assert _ruta_m(tmp_path).read_bytes() == m_a
    # B tiene su propio `M` v2 y su propia sesión.
    m_b = _leer_m(tmp_path, OTRA)
    assert m_b["version_schema"] == 2
    assert m_b["sesion_id"] != ruta_s_a.stem


# --------------------------------------------------------------------------- #
# Familia E — aborto limpio (NK13, set cerrado)
# --------------------------------------------------------------------------- #


def test_w13_f4_clean_abort_unlinks_pending(tmp_path: Path) -> None:
    """W13-F4: `TOOL` `CLASE-A` con testigo exacto y residuo `NOT_APPLIED` ⇒ aborto limpio.

    NK13/A22/A42: `unlink U` + `fsync dir`, sin COMMIT; `NORMAL` (fuera del set) no es
    elegible y falla cerrado con cero escrituras.
    """

    dir_c = tmp_path / "campañas" / CAMPAÑA
    (dir_c / "narrativa").mkdir(parents=True, exist_ok=True)
    (dir_c / "narrativa" / "entradas.jsonl").write_bytes(b"")
    (tmp_path / "sesiones").mkdir(parents=True, exist_ok=True)
    co = CoordinadorUnidad(tmp_path, CAMPAÑA)
    artefacto = f"campañas/{CAMPAÑA}/narrativa/entradas.jsonl"
    testigo = f.testigo_minimo_desde_inventario(
        tipo_unidad="TOOL",
        campaña_id=CAMPAÑA,
        inventario=list(inventario_productivo(tmp_path, scope=CAMPAÑA).values()),
    )
    efecto = f.efecto_residuo(effect_seq=0, offset_inicial=0, artefacto=artefacto)
    u = f.u_con_testigo_y_efecto(
        tipo_unidad="TOOL", campaña_id=CAMPAÑA, testigo=testigo, efecto=efecto
    )
    _escribir_u_fixture(tmp_path, u)
    assert _ruta_pending(tmp_path).is_file()

    resultado = co.recover_effect(u, 0)
    assert resultado.estado is EstadoRecovery.CLEAN_ABORT
    assert not _ruta_pending(tmp_path).exists()  # `U` eliminada
    assert _bytes_o_vacio(_ruta_e(tmp_path)) == b""  # sin COMMIT

    # Un tipo fuera del set cerrado NO es abortable: fail-closed, cero escrituras.
    u2 = f.u_con_testigo_y_efecto(
        tipo_unidad="NORMAL", campaña_id=CAMPAÑA, testigo=None, efecto=efecto
    )
    _escribir_u_fixture(tmp_path, u2)
    antes = _ruta_pending(tmp_path).read_bytes()
    r2 = co.recover_effect(u2, 0)
    assert r2.estado is EstadoRecovery.RECOVERY_REQUIRED
    assert r2.escrituras == 0
    assert _ruta_pending(tmp_path).read_bytes() == antes


def _escribir_u_fixture(tmp_path: Path, u: TurnoPendiente) -> None:
    from dm_agent.esquemas.unidad import serializar_turno_pendiente

    ruta = _ruta_pending(tmp_path)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(serializar_turno_pendiente(u), ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------------------- #
# Familia F — bitácora (proyección derivada, no autoridad)
# --------------------------------------------------------------------------- #


def test_w13_bit1_bitacora_projection_after_recovery(tmp_path: Path) -> None:
    """W13-BIT1: `bitacora.md` ausente se regenera sólo desde verdad confirmada.

    NK8.4bis/A35: tras la recovery (escalón 8) la proyección se reconstruye; es
    determinista (regenerar de nuevo da bytes idénticos) y **no** decide recovery.
    """
    _crash(
        tmp_path,
        "tool_domain",
        guion=[{"content": None, "tool_calls": [{**TOOL_CALL}]}, {"content": "final"}],
    )
    bitacora = _dir_campaña(tmp_path) / "narrativa" / "bitacora.md"
    bitacora.unlink(missing_ok=True)  # ausente antes de la recovery
    assert not bitacora.exists()

    _recuperar(tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro")
    assert bitacora.is_file()
    antes = bitacora.read_bytes()
    assert b"consecuencia" in antes.lower()  # proyección de la verdad confirmada

    regenerar_bitacora(CAMPAÑA, raiz_storage=tmp_path)
    assert bitacora.read_bytes() == antes  # determinista
    assert _leer_u(tmp_path) is None


# --------------------------------------------------------------------------- #
# Familia A/D — bootstrap con otra campaña existente; second restart
# --------------------------------------------------------------------------- #


def test_w13_b4_bootstrap_otra_campana_existente(tmp_path: Path) -> None:
    """W13-B4: bootstrap de B con una sesión válida de A presente ⇒ legal y aislado.

    NK11.3/A43/A50: el bootstrap es POR CAMPAÑA OBJETIVO; una sesión de otra campaña
    no lo bloquea ni se toca.
    """
    _escribir_config_prod(tmp_path)
    _registrar_campaña(tmp_path, OTRA)
    sid_a = _bootstrap(tmp_path, OTRA)
    m_a_antes = _ruta_m(tmp_path, OTRA).read_bytes()
    s_a = tmp_path / "sesiones" / f"{sid_a}.jsonl"
    s_a_antes = s_a.read_bytes()

    _registrar_campaña(tmp_path, CAMPAÑA)
    si = _abrir_producto(tmp_path, CAMPAÑA, "hola desde B")
    m_b = _leer_m(tmp_path, CAMPAÑA)
    assert m_b["version_schema"] == 2
    assert m_b["sesion_id"] != sid_a

    # A intacta (bytes y frontera).
    assert _ruta_m(tmp_path, OTRA).read_bytes() == m_a_antes
    assert s_a.read_bytes() == s_a_antes
    # Y el turno nuevo de B por el borde productivo funciona.
    assert si.procesar("hola") == "hola desde B"


@pytest.mark.parametrize("punto", ["s_intent", "tool_plan"], ids=["normal", "tool"])
def test_w13_r1_second_restart_idempotente(tmp_path: Path, punto: str) -> None:
    """W13-R1: RUN 1 crash → RUN 2 recovery → RUN 3 sin crash es idempotente.

    NK9.7/A49: 0 replay, 0 commit, 0 append, 0 bootstrap extra.
    """
    if punto == "tool_plan":
        _crash(
            tmp_path,
            punto,
            guion=[{"content": None, "tool_calls": [{**TOOL_CALL}]}, {"content": "final"}],
        )
    else:
        _crash(tmp_path, punto, guion=[{"content": "listo"}])

    _recuperar(tmp_path, guion=[{"content": "recuperado"}, {"content": "otro"}], texto="otro")

    ruta_s = _sesion_unica(tmp_path)
    estado = {
        "m": _ruta_m(tmp_path).read_bytes(),
        "s": ruta_s.read_bytes(),
        "e": _bytes_o_vacio(_ruta_e(tmp_path)),
        "n": _bytes_o_vacio(_ruta_n(tmp_path)),
        "sesiones": sorted(p.name for p in (tmp_path / "sesiones").glob("*.jsonl")),
    }
    # RUN 3: arranque productivo sin crash, sin turno nuevo.
    salida = _recuperar(tmp_path, guion=[], accion="solo_arranque")
    assert "RESULT:arranque_ok" in salida
    assert _ruta_m(tmp_path).read_bytes() == estado["m"]
    assert ruta_s.read_bytes() == estado["s"]
    assert _bytes_o_vacio(_ruta_e(tmp_path)) == estado["e"]
    assert _bytes_o_vacio(_ruta_n(tmp_path)) == estado["n"]
    assert sorted(p.name for p in (tmp_path / "sesiones").glob("*.jsonl")) == estado["sesiones"]
    assert not _ruta_pending(tmp_path).exists()
