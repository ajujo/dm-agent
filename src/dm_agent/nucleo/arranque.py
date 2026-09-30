"""Arranque normativo R1-05 (W11): precedencia ÚNICA, reconciliación y proyección.

Este módulo es el **único owner** de la secuencia de arranque de una campaña. Extrae
literalmente la precedencia de NK11.2-bis:

```
1. REPARACIÓN R0-03            -> la ejecuta el llamador (conmutador R0-03, NK9.1)
2. VALIDACIÓN ESTRUCTURAL a EOF -> `validar_estructura_fisica`
3. PREFIJO CONFIRMADO          -> `verificar_prefijos_confirmados`
4. RECONCILIAR CREATE/targets  -> recovery (NK11.4-ter)
5. ATRIBUIR TAILS              -> recovery (atribuir_tail)
6. ADJUDICAR EFFECTS           -> recovery (RECOVER_EFFECT)
7. CONTINUAR fase / COMMIT     -> recovery
8. REPARAR PROYECCIÓN          -> `reparar_proyeccion` (W10 `regenerar_bitacora`)
9. FASE 0 de la petición nueva -> borde (NK11.1)
10. BEGIN                       -> borde (NK8.2)
```

Los escalones 4-7 son la recuperación de R1-05 ya implementada (W4-W9); este módulo **no**
duplica su semántica: `admitir_unidad` decide **clase** y **handoff**, y el llamador
ejecuta el recovery por las capas existentes. El escalón 8 **sí** se invoca aquí, y sólo
aquí, consumiendo `regenerar_bitacora` (W10).

Fronteras explícitas:

- W11 **no** migra storage legacy (R1-06): clase B ⇒ `DELEGADO_R1_06` / preservación.
- W11 **no** implementa los guards de producto de W12.
- La proyección `bitacora.md` **no** es entrada de recuperación (N29).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from dm_agent.esquemas.estado import EstadoPartida
from dm_agent.esquemas.unidad import TurnoPendiente
from dm_agent.estado.ancla_commit import verificar_commit_event_confirmado
from dm_agent.estado.clasificacion_storage import (
    FICHERO_ESTADO,
    FICHERO_EVENTOS,
    FICHERO_TRANSICION_PENDIENTE,
    FICHERO_TURNO_PENDIENTE,
    SUBDIR_CAMPAÑAS,
    SUBDIR_SESIONES,
    campaña_de_apertura,
    es_storage_nuevo_bootstrapeable,
)
from dm_agent.estado.fronteras import ResultadoPrefijo, verificar_prefijo_confirmado
from dm_agent.estado.validacion_estricta import (
    validar_eventos_estricto,
    validar_narrativa_estricta,
    validar_sesion_estricto,
)
from dm_agent.estado.validador_u import (
    ContextoValidacion,
    validar_U,
)
from dm_agent.memoria.bitacora_proyeccion import (
    ErrorProyeccionBitacora,
    bitacora_divergente,
    regenerar_bitacora,
)


class ErrorArranque(Exception):
    """Fallo de arranque/recovery tipado (NK11.9: fatal de arranque, cero escrituras).

    Conserva `__cause__` cuando traduce otra excepción; nunca convierte una corrupción o
    un estado indecidible en «campaña vacía» (NK11.2-bis, NK12.5).
    """


class EstadoAdmision(StrEnum):
    """Veredicto de `admitir_unidad` (NK11.2)."""

    ADMITIDO = "ADMITIDO"
    RECUPERAR = "RECUPERAR"
    BOOTSTRAP_REQUERIDO = "BOOTSTRAP_REQUERIDO"
    DELEGADO_R1_06 = "DELEGADO_R1_06"
    RECOVERY_REQUIRED = "RECOVERY_REQUIRED"


@dataclass(frozen=True)
class ResultadoAdmision:
    """Resultado de `admitir_unidad` (NK11.2).

    - `estado`: veredicto.
    - `motivo`: explicación accionable (vacío en `ADMITIDO`).
    - `clase_storage`: `"A"`/`"B"` cuando aplica (M ausente).
    - `tiene_unidad`: hay `turno_pendiente.json` presente.
    - `clase_u`: `CLASE_A`/`CLASE_B` cuando `estado == RECUPERAR`.
    """

    estado: EstadoAdmision
    motivo: str = ""
    clase_storage: str | None = None
    tiene_unidad: bool = False
    clase_u: str | None = None
    tipo_unidad: str | None = None


class EstadoArranque(StrEnum):
    """Salida explícita de `arrancar` (observabilidad determinista, HL §43)."""

    READY = "READY"
    RECOVERED = "RECOVERED"
    BOOTSTRAPPED = "BOOTSTRAPPED"


@dataclass(frozen=True)
class ResultadoArranque:
    """Resultado de `arrancar`."""

    estado: EstadoArranque
    admision: ResultadoAdmision
    recuperados: int = 0
    bitacora_regenerada: bool = False


# -- rutas y lectores ------------------------------------------------------- #


def ruta_campaña(raiz: Path | str, campaña_id: str) -> Path:
    """Directorio de la campaña."""
    return Path(raiz) / SUBDIR_CAMPAÑAS / campaña_id


def ruta_m(raiz: Path | str, campaña_id: str) -> Path:
    """Ruta de `estado_partida.json`."""
    return ruta_campaña(raiz, campaña_id) / FICHERO_ESTADO


def ruta_e(raiz: Path | str, campaña_id: str) -> Path:
    """Ruta de `eventos.jsonl`."""
    return ruta_campaña(raiz, campaña_id) / FICHERO_EVENTOS


def ruta_n(raiz: Path | str, campaña_id: str) -> Path:
    """Ruta de `narrativa/entradas.jsonl`."""
    return ruta_campaña(raiz, campaña_id) / "narrativa" / "entradas.jsonl"


def ruta_u(raiz: Path | str, campaña_id: str) -> Path:
    """Ruta de `turno_pendiente.json`."""
    return ruta_campaña(raiz, campaña_id) / FICHERO_TURNO_PENDIENTE


def ruta_s(raiz: Path | str, sesion_id: str) -> Path:
    """Ruta de `sesiones/<sid>.jsonl` (layout global real)."""
    return Path(raiz) / SUBDIR_SESIONES / f"{sesion_id}.jsonl"


def leer_m(raiz: Path | str, campaña_id: str) -> tuple[EstadoPartida | None, str]:
    """Lee `M`; devuelve `(None, "")` si está ausente y `(None, motivo)` si es ilegible."""
    ruta = ruta_m(raiz, campaña_id)
    if not ruta.is_file():
        return None, ""
    try:
        return EstadoPartida.model_validate_json(ruta.read_text(encoding="utf-8")), ""
    except (ValidationError, OSError, UnicodeDecodeError, ValueError) as exc:
        return None, f"M ilegible/inválido: {exc}"


def _leer_unidad_cruda(raiz: Path | str, campaña_id: str) -> TurnoPendiente | None:
    """Deserializa `U` si existe; `None` si no existe. Propaga error de schema."""
    ruta = ruta_u(raiz, campaña_id)
    if not ruta.is_file():
        return None
    return TurnoPendiente.model_validate_json(ruta.read_text(encoding="utf-8"))


# -- escalón 2: validación estructural a EOF (pregunta A) ------------------- #


def validar_estructura_fisica(
    raiz: Path | str, campaña_id: str, *, m: EstadoPartida | None
) -> tuple[bool, str]:
    """Escalón 2 de NK11.2-bis: integridad física a EOF (pregunta A de NK11.4-bis).

    Valida `E`, `N` y `S` (cuando `M` los confirma) **hasta EOF**, sin comparar con la
    frontera confirmada: un `EOF > frontera` es cola pendiente, no corrupción.

    - `E`: `validar_eventos_estricto` — `OK` o `VACIO` (ausente) son aceptables.
    - `N`: leído entero y validado con `frontera = EOF`.
    - `S`: si `M.sesion_id` existe, leído entero y validado con `frontera = EOF`;
      ausente ⇒ fail-closed.
    - El target **planificado** de una `CREATE_BACKED INTENT` puede estar ausente
      (NK11.4-ter): aquí no se exige.
    """
    ruta_eventos = ruta_e(raiz, campaña_id)
    res_e = validar_eventos_estricto(ruta_eventos, E_campaña=campaña_id)
    if res_e.veredicto not in ("OK", "VACIO"):
        return False, f"E estructuralmente roto: {res_e.veredicto} ({res_e.detalle})"

    ruta_narrativa = ruta_n(raiz, campaña_id)
    if ruta_narrativa.is_file():
        total_n = ruta_narrativa.read_bytes()
        res_n = validar_narrativa_estricta(
            ruta_narrativa, N_campaña=campaña_id, frontera=len(total_n)
        )
        if not res_n.ok:
            return False, f"N estructuralmente roto: {res_n.veredicto} ({res_n.detalle})"

    if m is not None and m.sesion_id is not None:
        ruta_sesion = ruta_s(raiz, m.sesion_id)
        if not ruta_sesion.is_file():
            return False, f"S autoritativa ausente: {ruta_sesion}"
        total_s = ruta_sesion.read_bytes()
        res_s = validar_sesion_estricto(ruta_sesion, S_campaña=campaña_id, frontera=len(total_s))
        if not res_s.ok:
            return False, f"S estructuralmente roto: {res_s.veredicto} ({res_s.detalle})"

    return True, ""


# -- escalón 3: prefijo confirmado y ancla de commit ------------------------ #


def _verificar_una_frontera(
    artifact: Path, byte_offset: int | None, prefix_sha256: str | None, nombre: str
) -> tuple[bool, str]:
    """Verifica un prefijo confirmado si el par offset/huella está presente (NK1.3)."""
    if byte_offset is None and prefix_sha256 is None:
        return True, ""
    if byte_offset is None or prefix_sha256 is None:
        # e-bis.1: offset sin huella (o al revés) ⇒ INVALID.
        return False, f"{nombre}: offset/huella de prefijo incoherentes (NK12.2 e-bis.1)"
    # `E`/`N` ausentes son streams vacíos legales (NK11.4): su frontera
    # confirmada sólo puede ser `0` con la huella del vacío. `S` no llega aquí
    # ausente (su ausencia la detecta el gate estructural).
    bytes_ = b"" if not artifact.is_file() else artifact.read_bytes()
    if verificar_prefijo_confirmado(bytes_, byte_offset, prefix_sha256) is not ResultadoPrefijo.OK:
        return False, f"{nombre}: prefijo confirmado sustituido/no casa (NK1.3, C-1/C-2)"
    return True, ""


def verificar_prefijos_confirmados(
    raiz: Path | str, campaña_id: str, *, m: EstadoPartida
) -> tuple[bool, str]:
    """Escalón 3 de NK11.2-bis: verifica los prefijos confirmados de `S`, `N` y `E`.

    Para `E` verifica además el **ancla de commit** canónica
    (`verificar_commit_event_confirmado`, NK1.3 r.1-bis): el commit event empieza
    exactamente en `M.eventos_byte_offset`, con `id == M.evento_confirmado_id` y
    `datos == M`. Sin esto, una sustitución de igual longitud del propio commit event
    pasaría desapercibida tras `unlink U`.
    """
    ok, motivo = _verificar_una_frontera(
        ruta_n(raiz, campaña_id),
        m.narrativa_bytes_confirmados,
        m.narrativa_prefix_sha256,
        "N",
    )
    if not ok:
        return False, motivo
    if m.sesion_id is not None:
        ok, motivo = _verificar_una_frontera(
            ruta_s(raiz, m.sesion_id),
            m.sesion_bytes_confirmados,
            m.sesion_prefix_sha256,
            "S",
        )
        if not ok:
            return False, motivo

    ruta_eventos = ruta_e(raiz, campaña_id)
    ok, motivo = _verificar_una_frontera(
        ruta_eventos,
        m.eventos_byte_offset,
        m.eventos_prefix_sha256,
        "E",
    )
    if not ok:
        return False, motivo
    if m.evento_confirmado_id is not None and m.eventos_byte_offset is not None:
        if not ruta_eventos.is_file():
            return False, "E ausente con ancla de commit confirmada"
        ancla = verificar_commit_event_confirmado(m, ruta_eventos.read_bytes())
        if not ancla.ok:
            return False, f"ancla de commit no canónica: {ancla.motivo} (NK1.3 r.1-bis)"
    return True, ""


# -- escalón 1/2/3: admisión ------------------------------------------------ #


def _campañas_de_sesion(raiz: Path | str, u: TurnoPendiente) -> dict[str, str | None]:
    """Mapa `sesion_id -> campaña de apertura` para el binding de identidad (NK12.2)."""
    ids = {u.sesion_predecesora_id, u.sesion_objetivo_id}
    salida: dict[str, str | None] = {}
    raiz_path = Path(raiz)
    for sid in ids:
        if sid:
            salida[sid] = campaña_de_apertura(raiz_path, sid)
    return salida


def verificar_prefijos_si_aplica(raiz: Path | str, campaña_id: str) -> tuple[bool, str]:
    """Escalón 3 (NK11.2-bis) en cualquier caller: verifica prefijos confirmados si hay `M`.

    Fachada **de la autoridad única** `verificar_prefijos_confirmados`, para que el recovery
    (`_recuperar_pendiente`) y la admisión compartan la misma comprobación sin duplicar
    semántica (NK11.2-bis escalón 3, C-1/C-2). Sin historia confirmada (`M` ausente) no hay
    prefijo que verificar: es legal (bootstrap fresh/parcial). `M` ilegible o de versión no
    soportada ⇒ fail-closed.

    Returns:
        `(True, "")` si no aplica o todos los prefijos casan; `(False, motivo)` si hay
        mismatch o `M` no es utilizable como ancla confirmada.
    """
    m, motivo_m = leer_m(raiz, campaña_id)
    if m is None:
        return (False, motivo_m) if motivo_m else (True, "")
    if m.version_schema != 2:
        return False, f"M version_schema={m.version_schema} no soportada (NK11.2)"
    return verificar_prefijos_confirmados(raiz, campaña_id, m=m)


def admitir_unidad(raiz: Path | str, campaña_id: str) -> ResultadoAdmision:
    """`admitir_unidad` (NK11.2): predicado exacto de admisión de arranque.

    El llamador **debe** haber ejecutado `reparar_transiciones(c)` (escalón 1, R0-03)
    antes: este predicado asume el `P` ya cerrado (escalón 8 exige su ausencia).

    Returns:
        `ResultadoAdmision`. No escribe nada.
    """
    raiz = Path(raiz)

    # Paso 0.b / 0.b-0: validación estructural y prefijos confirmados.
    m, motivo_m = leer_m(raiz, campaña_id)

    # Paso 1: ¿hay una `U`? Su validación es el predicado de recuperación.
    ruta_pendiente = ruta_u(raiz, campaña_id)
    if ruta_pendiente.exists():
        try:
            u = _leer_unidad_cruda(raiz, campaña_id)
        except (ValidationError, OSError, UnicodeDecodeError, ValueError) as exc:
            return ResultadoAdmision(
                EstadoAdmision.RECOVERY_REQUIRED,
                f"U ilegible/formato desconocido: {exc}",
                tiene_unidad=True,
            )
        assert u is not None
        if motivo_m:
            return ResultadoAdmision(EstadoAdmision.RECOVERY_REQUIRED, motivo_m, tiene_unidad=True)
        ok, motivo = validar_estructura_fisica(raiz, campaña_id, m=m)
        if not ok:
            return ResultadoAdmision(EstadoAdmision.RECOVERY_REQUIRED, motivo, tiene_unidad=True)
        # Escalón 3 ANTES de autorizar recovery (NK11.2-bis, C-1/C-2): una `U` presente
        # NO exime de validar la historia ya confirmada. Si `M` existe, sus prefijos de
        # S/N/E (y el ancla de commit de E) deben casar; mismatch de igual tamaño ⇒
        # fail-closed. Sin `M` (bootstrap fresh/parcial) no hay historia que validar.
        if m is not None:
            if m.version_schema != 2:
                return ResultadoAdmision(
                    EstadoAdmision.RECOVERY_REQUIRED,
                    f"M version_schema={m.version_schema} no soportada (NK11.2)",
                    tiene_unidad=True,
                )
            ok_prefix, motivo_prefix = verificar_prefijos_confirmados(raiz, campaña_id, m=m)
            if not ok_prefix:
                return ResultadoAdmision(
                    EstadoAdmision.RECOVERY_REQUIRED, motivo_prefix, tiene_unidad=True
                )
        ctx = ContextoValidacion(
            campaña_id=campaña_id, campañas_de_sesion=_campañas_de_sesion(raiz, u)
        )
        validacion = validar_U(ctx, u)
        if not validacion.ok:
            return ResultadoAdmision(
                EstadoAdmision.RECOVERY_REQUIRED,
                f"U INVALID: {'; '.join(validacion.motivos)}",
                tiene_unidad=True,
            )
        return ResultadoAdmision(
            EstadoAdmision.RECUPERAR,
            "U presente: recuperar antes de nueva petición (NK11.2 paso 2)",
            tiene_unidad=True,
            clase_u=validacion.clase,
            tipo_unidad=str(u.tipo_unidad),
        )

    # Paso 0.b sin U: validación estructural del storage relevante.
    ok_est, motivo_est = validar_estructura_fisica(raiz, campaña_id, m=m)
    if not ok_est:
        return ResultadoAdmision(EstadoAdmision.RECOVERY_REQUIRED, motivo_est)

    # Paso 3: `M`.
    if m is None:
        if motivo_m:
            return ResultadoAdmision(EstadoAdmision.RECOVERY_REQUIRED, motivo_m)
        if es_storage_nuevo_bootstrapeable(raiz, campaña_id):
            return ResultadoAdmision(
                EstadoAdmision.BOOTSTRAP_REQUERIDO,
                "M ausente y storage demostrablemente vacío (clase A)",
                clase_storage="A",
            )
        return ResultadoAdmision(
            EstadoAdmision.DELEGADO_R1_06,
            "M ausente con storage pre-existente (clase B): handoff R1-06, sin bootstrap",
            clase_storage="B",
        )
    if m.version_schema == 1:
        return ResultadoAdmision(
            EstadoAdmision.RECOVERY_REQUIRED,
            "M version_schema=1: migración + reconciliación (NK14.1, R1-06)",
        )
    if m.version_schema != 2:
        return ResultadoAdmision(
            EstadoAdmision.RECOVERY_REQUIRED, f"M version_schema={m.version_schema} no soportada"
        )

    # Paso 4/5: E estructural (hecho) + ancla de commit + prefijos.
    ok_prefix, motivo_prefix = verificar_prefijos_confirmados(raiz, campaña_id, m=m)
    if not ok_prefix:
        return ResultadoAdmision(EstadoAdmision.RECOVERY_REQUIRED, motivo_prefix)

    # Paso 6: sesión exacta.
    if m.sesion_id is None:
        return ResultadoAdmision(
            EstadoAdmision.RECOVERY_REQUIRED, "M.sesion_id es None (NK11.2 paso 6)"
        )
    if not ruta_s(raiz, m.sesion_id).is_file():
        return ResultadoAdmision(
            EstadoAdmision.RECOVERY_REQUIRED, f"S autoritativa ausente: {m.sesion_id}"
        )
    apertura = campaña_de_apertura(raiz, m.sesion_id)
    if apertura != m.campaña_id:
        return ResultadoAdmision(
            EstadoAdmision.RECOVERY_REQUIRED,
            f"campaña de apertura {apertura!r} != M.campaña_id {m.campaña_id!r}",
        )
    if m.sesion_bytes_confirmados is not None:
        res_s = validar_sesion_estricto(
            ruta_s(raiz, m.sesion_id),
            S_campaña=campaña_id,
            frontera=m.sesion_bytes_confirmados,
        )
        if res_s.veredicto not in ("OK", "BYTES_EXTRA"):
            return ResultadoAdmision(
                EstadoAdmision.RECOVERY_REQUIRED,
                f"S no válida: {res_s.veredicto} ({res_s.detalle})",
            )

    # Paso 7: narrativa exacta.
    if m.narrativa_bytes_confirmados is not None:
        res_n = validar_narrativa_estricta(
            ruta_n(raiz, campaña_id),
            N_campaña=campaña_id,
            frontera=m.narrativa_bytes_confirmados,
        )
        if res_n.veredicto not in ("OK", "BYTES_EXTRA", "VACIO"):
            return ResultadoAdmision(
                EstadoAdmision.RECOVERY_REQUIRED,
                f"N no válida: {res_n.veredicto} ({res_n.detalle})",
            )

    # Paso 8: identidades / P ausente.
    if (ruta_campaña(raiz, campaña_id) / FICHERO_TRANSICION_PENDIENTE).exists():
        return ResultadoAdmision(
            EstadoAdmision.RECOVERY_REQUIRED,
            "transicion_pendiente.json presente tras R0-03 (NK11.2 paso 8)",
        )

    return ResultadoAdmision(EstadoAdmision.ADMITIDO, "storage admitido (NK11.2)")


# -- escalón 8: proyección derivada ----------------------------------------- #


def reparar_proyeccion(raiz: Path | str, campaña_id: str) -> bool:
    """Escalón 8 de NK11.2-bis: regenera `bitacora.md` si falta o diverge (W10).

    Debe llamarse **después** de que la recuperación (escalones 1-7) haya convergido: si
    se mueve antes del recovery, la frontera narrativa confirmada puede ser obsoleta y la
    proyección quedaría derivada de un estado no reconciliado (sensibilidad S1).

    `N` es la fuente; `N` inválida ⇒ `ErrorArranque` (startup fail-closed, NK8.4bis.4).

    Returns:
        `True` si regeneró (faltaba o divergía), `False` si ya era `CURRENT` (0 write).
    """
    raiz = Path(raiz)
    try:
        divergente = bitacora_divergente(campaña_id, raiz_storage=raiz)
        if not divergente:
            return False
        regenerar_bitacora(campaña_id, raiz_storage=raiz)
    except ErrorProyeccionBitacora as exc:
        raise ErrorArranque(
            f"proyección bitacora.md no regenerable: {exc} (startup fail-closed, NK8.4bis)"
        ) from exc
    return True


# -- orquestador de la precedencia ------------------------------------------ #


def arrancar(
    raiz: Path | str,
    campaña_id: str,
    *,
    reparar_r0_03: Callable[[], Any],
    recuperar_unidad: Callable[[], int] | None = None,
    bootstrap: Callable[[], str] | None = None,
) -> ResultadoArranque:
    """Ejecuta la precedencia única de arranque (NK11.2-bis) sobre una campaña.

    Los escalones 1 (R0-03) y 4-7 (recovery) se delegan en las capas ya existentes vía
    callables, para no duplicar semántica. Los escalones 2-3-8 son de este módulo.

    Args:
        raiz: raíz de storage.
        campaña_id: campaña resuelta por el borde (R1-04).
        reparar_r0_03: escalón 1 (R0-03, idempotente).
        recuperar_unidad: escalones 4-7 para una `U` presente; devuelve efectos recuperados.
        bootstrap: escalón 4 para `CONTROL_BOOTSTRAP` clase A; devuelve el id de sesión.

    Raises:
        ErrorArranque: handoff R1-06 con bootstrap, recovery requerido, o proyección no
            regenerable. Fatal de arranque (NK11.9): cero entrada al REPL.
    """
    # Escalón 1: R0-03 SIEMPRE primero (NK9.1).
    reparar_r0_03()

    admision = admitir_unidad(raiz, campaña_id)

    if admision.estado is EstadoAdmision.BOOTSTRAP_REQUERIDO:
        if bootstrap is None:
            raise ErrorArranque("bootstrap requerido (clase A) sin ejecutor provisto (NK11.3)")
        bootstrap()
        # El bootstrap crea `M` y la sesión; la proyección de una campaña recién nacida
        # con `N` vacío se regenera en el escalón 8 (bootstrap del hueco legítimo).
        bitacora_regenerada = reparar_proyeccion(raiz, campaña_id)
        return ResultadoArranque(
            EstadoArranque.BOOTSTRAPPED, admision, bitacora_regenerada=bitacora_regenerada
        )

    if admision.estado is EstadoAdmision.DELEGADO_R1_06:
        # Preservación legacy (R1-06): no se repara ni se convierte nada.
        return ResultadoArranque(EstadoArranque.READY, admision)

    if admision.estado is EstadoAdmision.RECOVERY_REQUIRED:
        raise ErrorArranque(f"RECOVERY_REQUIRED en arranque: {admision.motivo}")

    recuperados = 0
    if admision.estado is EstadoAdmision.RECUPERAR:
        if recuperar_unidad is None:
            raise ErrorArranque(
                "U presente y sin ejecutor de recuperación provisto (NK11.2 paso 2)"
            )
        recuperados = int(recuperar_unidad())

    # Escalón 8: proyección SOLO después de la recuperación.
    bitacora_regenerada = reparar_proyeccion(raiz, campaña_id)
    estado = (
        EstadoArranque.RECOVERED
        if admision.estado is EstadoAdmision.RECUPERAR
        else EstadoArranque.READY
    )
    return ResultadoArranque(
        estado, admision, recuperados=recuperados, bitacora_regenerada=bitacora_regenerada
    )


__all__ = [
    "ErrorArranque",
    "EstadoAdmision",
    "EstadoArranque",
    "ResultadoAdmision",
    "ResultadoArranque",
    "admitir_unidad",
    "arrancar",
    "leer_m",
    "reparar_proyeccion",
    "ruta_campaña",
    "ruta_e",
    "ruta_m",
    "ruta_n",
    "ruta_s",
    "ruta_u",
    "validar_estructura_fisica",
    "verificar_prefijos_confirmados",
    "verificar_prefijos_si_aplica",
]
