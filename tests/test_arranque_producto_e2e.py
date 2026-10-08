"""W11 — E2E del borde productivo REAL (`SesionInteractiva`), no de helpers.

Cierra F2 (bootstrap por campaña objetivo) y F3 del closure review: el arranque se
ejercita por el constructor productivo, atravesando `_arranque_normativo` → owner
`arranque.py` → READY → operación W9 normal; y el gate fatal de arranque bloquea el REPL.

Solo se simula el endpoint LLM (`_ClienteSecuencia`); el resto es producto real
(`SesionInteractiva`, `AgenteDM`, `TurnoDurable`, `RegistroHerramientas`,
`CoordinadorUnidad`, filesystem `tmp_path`). Sin stubs del owner de arranque ni del registro.

Autoridad: kernel NK11.2, NK11.2-bis, NK11.3, NK11.9; PLAN W11; F1/F2/F3 Sol closure review.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest

from dm_agent.esquemas import Campaña
from dm_agent.estado.coordinador import (
    CoordinadorUnidad,
    EjecutorReplayReal,
    Llamador,
    bootstrap_clase_a,
)
from dm_agent.estado.gestor import GestorEstado, texto_meta_persistido
from dm_agent.llm.cliente import RespuestaLLM
from dm_agent.nucleo.bucle import ErrorResolucionCampaña, SesionInteractiva
from dm_agent.persistencia.sesion import Sesion

CAMPAÑA = "campana_e2e_w11"
OTRA = "campana_ajena"
TS = "2026-01-01T00:00:00+00:00"
SUB_CA = "campañas"
SUB_SES = "sesiones"


class _EndpointExplosivo(httpx.Client):
    """Cualquier petición de red aborta: el arranque no debe llamar al modelo."""

    def request(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover - inalcanzable
        raise AssertionError("el arranque no puede hacer red")


class _ClienteSecuencia:
    def __init__(self, respuestas: list[RespuestaLLM]) -> None:
        self.respuestas = list(respuestas)
        self.llamadas = 0

    def chat(self, messages: list[dict[str, Any]], **kwargs: Any) -> RespuestaLLM:
        self.llamadas += 1
        return self.respuestas.pop(0)


def _escribir_config(tmp_path: Path) -> Path:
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


def _registrar(tmp_path: Path, campaña_id: str) -> None:
    """Campaña fresca (clase A) y registrada (meta.json): elegible para bootstrap."""
    dir_c = tmp_path / SUB_CA / campaña_id
    (dir_c / "fichas").mkdir(parents=True, exist_ok=True)
    (dir_c / "narrativa").mkdir(parents=True, exist_ok=True)
    GestorEstado(tmp_path).escribir_meta_por_texto(
        campaña_id, texto_meta_persistido(Campaña(id=campaña_id, nombre=campaña_id))
    )


def _coordinador(tmp_path: Path, campaña_id: str) -> CoordinadorUnidad:
    return CoordinadorUnidad(
        tmp_path, campaña_id, ejecutor_replay=EjecutorReplayReal(tmp_path, campaña_id)
    )


def _montar_si(
    tmp_path: Path, campaña_id: str, respuestas: list[RespuestaLLM]
) -> SesionInteractiva:
    si = SesionInteractiva(
        config_dir=_escribir_config(tmp_path),
        http_client=_EndpointExplosivo(),
        storage_dir=tmp_path,
        campaña=campaña_id,
    )
    fake = _ClienteSecuencia(respuestas)
    si.cliente = fake
    si.resumidor.cliente = fake
    si.cierre.cliente = fake
    si.continuar_ultima()
    assert si.agente is not None
    si.agente.cliente = fake
    return si


def _m(tmp_path: Path, campaña_id: str) -> Path:
    return tmp_path / SUB_CA / campaña_id / "estado_partida.json"


def _sesiones(tmp_path: Path) -> list[str]:
    d = tmp_path / SUB_SES
    return sorted(p.name for p in d.glob("*.jsonl")) if d.is_dir() else []


# -- F2: bootstrap por campaña objetivo ------------------------------------- #


def test_f2_bootstrap_otra_campana_con_sesion_no_bloquea(tmp_path: Path) -> None:
    """A tiene sesión; B es fresh target ⇒ B bootstrapea; A queda byte-idéntica."""
    _registrar(tmp_path, OTRA)
    bootstrap_clase_a(_coordinador(tmp_path, OTRA), timestamp=TS)
    a_m_antes = _m(tmp_path, OTRA).read_bytes()
    a_ses_antes = sorted(p.name for p in (tmp_path / SUB_SES).glob("*.jsonl"))

    _registrar(tmp_path, CAMPAÑA)
    si = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="hola desde B")])
    # B quedó bootstrapeada: M v2 con su propia sesión.
    m_b = json.loads(_m(tmp_path, CAMPAÑA).read_text(encoding="utf-8"))
    assert m_b["version_schema"] == 3
    assert m_b["sesion_id"] is not None
    assert _m(tmp_path, OTRA).read_bytes() == a_m_antes  # A intacta
    assert len(_sesiones(tmp_path)) == len(a_ses_antes) + 1

    # READY → operación W9 normal por el borde productivo.
    salida = si.procesar("hola")
    assert salida == "hola desde B"
    assert not (tmp_path / SUB_CA / CAMPAÑA / "turno_pendiente.json").exists()


def test_f2_campana_con_sesion_propia_no_rebootstrapea(tmp_path: Path) -> None:
    """B ya tiene su propio estado inicial ⇒ 0 segundo bootstrap; A es irrelevante."""
    _registrar(tmp_path, OTRA)
    bootstrap_clase_a(_coordinador(tmp_path, OTRA), timestamp=TS)
    _registrar(tmp_path, CAMPAÑA)
    bootstrap_clase_a(_coordinador(tmp_path, CAMPAÑA), timestamp=TS)
    b_m_antes = _m(tmp_path, CAMPAÑA).read_bytes()
    b_ses_antes = sorted(p.name for p in (tmp_path / SUB_SES).glob("*.jsonl"))

    si = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="ok")])
    assert si.campaña_id == CAMPAÑA
    assert _m(tmp_path, CAMPAÑA).read_bytes() == b_m_antes
    assert sorted(p.name for p in (tmp_path / SUB_SES).glob("*.jsonl")) == b_ses_antes


# -- F3: gate fatal de arranque --------------------------------------------- #


def test_f3_startup_recovery_required_bloquea_main_loop(tmp_path: Path) -> None:
    """RECOVERY_REQUIRED es fatal: no se construye REPL, 0 LLM, 0 escrituras nuevas."""
    _registrar(tmp_path, CAMPAÑA)
    bootstrap_clase_a(_coordinador(tmp_path, CAMPAÑA), timestamp=TS)
    ruta_m = _m(tmp_path, CAMPAÑA)
    crudo = json.loads(ruta_m.read_text(encoding="utf-8"))
    crudo["version_schema"] = 1
    ruta_m.write_text(json.dumps(crudo), encoding="utf-8")
    m_antes = ruta_m.read_bytes()
    u_antes = tmp_path / SUB_CA / CAMPAÑA / "turno_pendiente.json"
    assert not u_antes.exists()

    explosivo = _EndpointExplosivo()
    with pytest.raises(ErrorResolucionCampaña) as exc:
        SesionInteractiva(
            config_dir=_escribir_config(tmp_path),
            http_client=explosivo,
            storage_dir=tmp_path,
            campaña=CAMPAÑA,
        )
    assert "RECOVERY_REQUIRED" in str(exc.value)
    assert ruta_m.read_bytes() == m_antes  # sin migración/rewrite
    assert not u_antes.exists()  # sin nueva U


def test_f3_startup_bloqueado_por_prefijo_corrupto_con_u(tmp_path: Path) -> None:
    """F1 productivo: prefijo corrupto + U ⇒ el constructor productivo aborta; M/U intactos."""
    _registrar(tmp_path, CAMPAÑA)
    sesion_id = bootstrap_clase_a(_coordinador(tmp_path, CAMPAÑA), timestamp=TS).sesion_id
    co = _coordinador(tmp_path, CAMPAÑA)
    co.begin_unidad(
        "NORMAL",
        sesion_predecesora_id=sesion_id,
        sesion_objetivo_id=sesion_id,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(co.preparar_s_user("hola", timestamp=TS, session_id=sesion_id))

    ruta_m = _m(tmp_path, CAMPAÑA)
    ruta_u = tmp_path / SUB_CA / CAMPAÑA / "turno_pendiente.json"
    m_antes, u_antes = ruta_m.read_bytes(), ruta_u.read_bytes()
    frontera = int(json.loads(m_antes)["sesion_bytes_confirmados"])
    ruta_s = tmp_path / SUB_SES / f"{sesion_id}.jsonl"
    raw = bytearray(ruta_s.read_bytes())
    indice = bytes(raw[:frontera]).index(b"2026-01-01")
    raw[indice + 9] = ord("2")
    ruta_s.write_bytes(bytes(raw))

    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(
            config_dir=_escribir_config(tmp_path),
            http_client=_EndpointExplosivo(),
            storage_dir=tmp_path,
            campaña=CAMPAÑA,
        )
    assert ruta_m.read_bytes() == m_antes
    assert ruta_u.read_bytes() == u_antes
    assert ruta_u.exists()


# -- F3: recovery productivo del bootstrap interrumpido ----------------------- #


def _interrumpir_bootstrap(tmp_path: Path, campaña_id: str) -> str:
    """Estado del crash `post_effect`/`pre_commit`: `M` ausente, `U CONTROL_BOOTSTRAP`
    pendiente y la sesión física de la `CREATE_BACKED` ya creada (NK11.3).

    Es el estado exacto que dejaba el repro del finding F3: el bootstrap fue interrumpido
    tras el efecto físico y antes del commit.
    """
    sid = "sesion-" + uuid.uuid4().hex
    co = _coordinador(tmp_path, campaña_id)
    co.begin_unidad(
        "CONTROL_BOOTSTRAP",
        sesion_predecesora_id=None,
        sesion_objetivo_id=sid,
        llamador=Llamador.EXTERNO,
    )
    co.producir_efecto(
        co.preparar_create(ruta=f"sesiones/{sid}.jsonl", id_esperado=sid, timestamp=TS)
    )
    co.cerrar_ejecucion(co.leer_unidad())
    return sid


def test_f3_productivo_recupera_bootstrap_interrumpido(tmp_path: Path) -> None:
    """M ausente + U CONTROL_BOOTSTRAP pendiente ⇒ el arranque PRODUCTIVO recupera ANTES
    de READY: sin append de turno normal, sin segundo bootstrap, y el turno W9 funciona.

    Reproduce el finding F3 de la micro-closure (sesión 88→263 antes de recovery,
    INTEGRITY_ERROR posterior): aquí la sesión parcial debe quedar byte-idéntica hasta que
    el recovery bootstrap normativo converge, y solo entonces se acepta el turno.
    """
    _registrar(tmp_path, CAMPAÑA)
    sid = _interrumpir_bootstrap(tmp_path, CAMPAÑA)
    ruta_s = tmp_path / SUB_SES / f"{sid}.jsonl"
    ruta_m = _m(tmp_path, CAMPAÑA)
    ruta_u = tmp_path / SUB_CA / CAMPAÑA / "turno_pendiente.json"
    assert ruta_s.is_file() and not ruta_m.exists() and ruta_u.is_file()
    s_antes = ruta_s.read_bytes()

    # Constructor productivo real: el recovery del bootstrap corre DENTRO del arranque.
    si = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="hola")])
    m = json.loads(ruta_m.read_text(encoding="utf-8"))
    assert m["version_schema"] == 3
    assert m["sesion_id"] == sid
    assert not ruta_u.exists()
    assert _sesiones(tmp_path) == [f"{sid}.jsonl"]
    assert ruta_s.read_bytes() == s_antes  # 0 append de turno normal antes del recovery

    # Y solo entonces el turno W9 normal: commitea y avanza M.turno.
    assert si.procesar("hola") == "hola"
    m2 = json.loads(ruta_m.read_text(encoding="utf-8"))
    assert m2["turno"] == m["turno"] + 1
    assert not ruta_u.exists()


def test_f3_productivo_bootstrap_recovery_no_duplica_sesion(tmp_path: Path) -> None:
    """Tras recuperar el bootstrap, un segundo arranque no crea sesión ni bootstrap nuevos."""
    _registrar(tmp_path, CAMPAÑA)
    sid = _interrumpir_bootstrap(tmp_path, CAMPAÑA)
    _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="ok")])
    assert _sesiones(tmp_path) == [f"{sid}.jsonl"]
    m_antes = _m(tmp_path, CAMPAÑA).read_bytes()
    sesiones = _sesiones(tmp_path)

    si2 = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="otra")])
    assert si2.campaña_id == CAMPAÑA
    assert _m(tmp_path, CAMPAÑA).read_bytes() == m_antes
    assert _sesiones(tmp_path) == sesiones


@pytest.mark.parametrize("tipo", ["NORMAL", "TOOL", "CONTROL_CIERRE"])
def test_f3_u_no_bootstrap_sin_m_es_fail_closed(tmp_path: Path, tipo: str) -> None:
    """M ausente + U que NO es CONTROL_BOOTSTRAP ⇒ fatal de arranque, cero REPL y U intacta.

    La excepción de recovery sin `M` es **solo** para el bootstrap (NK11.3 O4); los demás
    tipos exigen `M` predecesor y se falla cerrado (no se usa el seam del bootstrap).
    """
    _registrar(tmp_path, CAMPAÑA)
    sesion = Sesion.crear(tmp_path / SUB_SES, campaña_id=CAMPAÑA)
    with (tmp_path / SUB_SES / f"{sesion.id}.jsonl").open("a", encoding="utf-8") as f:
        f.write('{"tipo": "user", "contenido": "x"}\n')
    co = _coordinador(tmp_path, CAMPAÑA)
    co.begin_unidad(
        tipo,
        sesion_predecesora_id=sesion.id,
        sesion_objetivo_id=sesion.id,
        llamador=Llamador.EXTERNO,
    )
    ruta_u = tmp_path / SUB_CA / CAMPAÑA / "turno_pendiente.json"
    u_antes = ruta_u.read_bytes()

    with pytest.raises(ErrorResolucionCampaña):
        SesionInteractiva(
            config_dir=_escribir_config(tmp_path),
            http_client=_EndpointExplosivo(),
            storage_dir=tmp_path,
            campaña=CAMPAÑA,
        )
    assert ruta_u.read_bytes() == u_antes
    assert not _m(tmp_path, CAMPAÑA).exists()


def test_f3_bootstrap_pendiente_de_otra_campana_no_se_recupera_como_objetivo(
    tmp_path: Path,
) -> None:
    """Un bootstrap pendiente de A no se recupera al arrancar B; B bootstrapea lo suyo."""
    _registrar(tmp_path, OTRA)
    sid_a = _interrumpir_bootstrap(tmp_path, OTRA)
    ruta_u_a = tmp_path / SUB_CA / OTRA / "turno_pendiente.json"
    ruta_s_a = tmp_path / SUB_SES / f"{sid_a}.jsonl"
    u_a_antes, s_a_antes = ruta_u_a.read_bytes(), ruta_s_a.read_bytes()

    _registrar(tmp_path, CAMPAÑA)
    si = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="ok")])
    assert si.campaña_id == CAMPAÑA
    # A intacta: no se recuperó ni se tocó su bootstrap.
    assert ruta_u_a.read_bytes() == u_a_antes
    assert ruta_s_a.read_bytes() == s_a_antes
    # B tiene su propio M v2 y su propia sesión.
    m_b = json.loads(_m(tmp_path, CAMPAÑA).read_text(encoding="utf-8"))
    assert m_b["version_schema"] == 3 and m_b["sesion_id"] != sid_a


# -- F3: E2E READY de arranque fresh + operación W9 ------------------------- #


def test_f3_fresh_bootstrap_then_w9_turn(tmp_path: Path) -> None:
    """Fresh → bootstrap por el constructor → READY → turno NORMAL W9 commitea."""
    _registrar(tmp_path, CAMPAÑA)
    si = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="listo")])
    m = json.loads(_m(tmp_path, CAMPAÑA).read_text(encoding="utf-8"))
    assert m["version_schema"] == 3
    salida = si.procesar("primer turno")
    assert salida == "listo"
    m2 = json.loads(_m(tmp_path, CAMPAÑA).read_text(encoding="utf-8"))
    assert m2["turno"] == m["turno"] + 1

    # Idempotente: un segundo arranque no re-bootstrapea ni duplica sesión.
    sesiones = _sesiones(tmp_path)
    m_antes = _m(tmp_path, CAMPAÑA).read_bytes()
    si2 = _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="otra")])
    assert si2.campaña_id == CAMPAÑA
    assert _sesiones(tmp_path) == sesiones
    assert _m(tmp_path, CAMPAÑA).read_bytes() == m_antes  # sin segundo bootstrap ni turno nuevo


# -- R3 W8 F2: el arranque PRODUCTIVO refresca la proyección Markdown de ficha - #


def _ficha_dict(pid: str = "pj_a", **overrides) -> dict:
    base = {
        "id": pid,
        "nombre": "Tyr",
        "clase": "Guerrero",
        "nivel": 1,
        "raza": "Humano",
        "trasfondo": "Soldado",
        "atributos": {
            "fuerza": 15,
            "destreza": 14,
            "constitucion": 13,
            "inteligencia": 8,
            "sabiduria": 10,
            "carisma": 12,
        },
        "hp_max": 11,
        "hp_actual": 11,
        "ca": 16,
        "bonificador_competencia": 2,
    }
    base.update(overrides)
    return base


def _registro_ficha(tmp_path: Path, campaña_id: str):
    """Registro mínimo con la tool `ficha.guardar` cableada al conmutador R0-03."""
    from dm_agent.estado.eventos import RegistroEventosEstado
    from dm_agent.estado.transicion import GestorTransiciones
    from dm_agent.herramientas.ficha import crear_tools_ficha
    from dm_agent.herramientas.registro import RegistroHerramientas

    gestor = GestorEstado(tmp_path)
    eventos = RegistroEventosEstado(tmp_path)
    transiciones = GestorTransiciones(gestor, eventos)
    gestor.transiciones = transiciones
    reg = RegistroHerramientas()
    reg.campaña_autoridad = campaña_id
    for tool in crear_tools_ficha(gestor, eventos, transiciones=transiciones):
        reg.registrar(tool)
    return reg, gestor, transiciones


def test_f2_productivo_recovery_refresca_ficha_md(tmp_path: Path) -> None:
    """Crash entre estado y evento ⇒ el arranque REAL (`SesionInteractiva`) repara R0-03
    y deja la proyección derivada igual al render de la `Ficha` autoritativa.

    No se llama `regenerar_ficha_md`: la repara el borde productivo (`_arranque_normativo`
    → `reparar_proyeccion`), probando empíricamente que el seam es alcanzable.
    """
    from dm_agent.estado.transicion import TransicionInterrumpida
    from dm_agent.personaje.markdown import (
        detectar_ficha_md_divergente,
        render_ficha_markdown,
        ruta_ficha_md,
    )

    _registrar(tmp_path, CAMPAÑA)
    bootstrap_clase_a(_coordinador(tmp_path, CAMPAÑA), timestamp=TS)
    reg, gestor, tr = _registro_ficha(tmp_path, CAMPAÑA)
    assert reg.dispatch("ficha.guardar", ctx=None, campaña_id=CAMPAÑA, ficha=_ficha_dict()).ok
    ruta = ruta_ficha_md(CAMPAÑA, "pj_a", raiz_storage=tmp_path)
    assert ruta.is_file()

    original = type(tr)._append_evento

    def revienta(self, camp, evento):
        raise TransicionInterrumpida("crash entre estado y evento")

    type(tr)._append_evento = revienta
    try:
        with pytest.raises(TransicionInterrumpida):
            reg.dispatch(
                "ficha.guardar", ctx=None, campaña_id=CAMPAÑA, ficha=_ficha_dict(hp_actual=3)
            )
    finally:
        type(tr)._append_evento = original

    assert gestor.cargar_ficha(CAMPAÑA, "pj_a").hp_actual == 3
    assert tr.ruta_pendiente(CAMPAÑA).is_file()

    # Arranque productivo REAL: R0-03 primero, luego la proyección derivada.
    _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="ok")])

    assert not tr.ruta_pendiente(CAMPAÑA).exists()
    assert ruta.read_text(encoding="utf-8") == render_ficha_markdown(
        gestor.cargar_ficha(CAMPAÑA, "pj_a")
    )
    assert detectar_ficha_md_divergente(CAMPAÑA, "pj_a", raiz_storage=tmp_path) is False


def test_f2_pendiente_no_resolvible_no_proyecta_md(tmp_path: Path) -> None:
    """Sensibilidad K: con una transición pendiente ilegible, R0-03 falla ANTES del paso 8.

    No se proyecta Markdown desde un estado sin reconciliar: si el arranque productivo
    aborta en el escalón 1, el `.md` no debe existir.
    """
    from dm_agent.esquemas.ficha import Ficha
    from dm_agent.estado.transicion import TransicionPendienteNoResolvible
    from dm_agent.personaje.markdown import ruta_ficha_md

    _registrar(tmp_path, CAMPAÑA)
    bootstrap_clase_a(_coordinador(tmp_path, CAMPAÑA), timestamp=TS)
    _reg, gestor, tr = _registro_ficha(tmp_path, CAMPAÑA)
    gestor.guardar_ficha(CAMPAÑA, Ficha(**_ficha_dict()))
    ruta = ruta_ficha_md(CAMPAÑA, "pj_a", raiz_storage=tmp_path)
    assert not ruta.exists()
    # Pendiente ilegible: R0-03 no puede resolverlo (fail-closed, sin escrituras).
    tr.ruta_pendiente(CAMPAÑA).write_text("{no es un pendiente}", encoding="utf-8")
    with pytest.raises(TransicionPendienteNoResolvible):
        _montar_si(tmp_path, CAMPAÑA, [RespuestaLLM(content="ok")])
    assert not ruta.exists()
