"""Tools de HP, XP y estado vital (F3.4, ampliada en F5.7).

`hp_xp.aplicar_daño`, `hp_xp.aplicar_curacion`, `hp_xp.otorgar_xp`,
`hp_xp.aplicar_descanso`, `hp_xp.tirar_salvacion_muerte`,
`hp_xp.estabilizar_personaje`, `hp_xp.consultar_estado_vital`.

Toda mecánica de daño/curación/XP debe pasar por estas tools (no por
`ficha.actualizar`, que es genérica/administrativa). Cada cambio exitoso:
carga la ficha con `GestorEstado`, modifica solo el campo permitido, revalida
con `Ficha` y la persiste **junto con** su `Evento` en una sola transición
(`GestorTransiciones.guardar_ficha`), que es lo que escribe `eventos.jsonl`.

Por qué el parámetro `transiciones` es opcional
-----------------------------------------------
Porque el conmutador es opcional por diseño (spec R0-03 §5): una campaña puede
montarse con `GestorEstado` a secas y las tools deben seguir escribiendo y
appendo. Lo que se pierde al no pasarlo es el pendiente, no la coherencia; la
regla vive en `nucleo/mutaciones.py`, no aquí.

Coherente con D17 (D&D 5.5 narrativo en solitario): lógica simple, compatible con
teatro de la mente. NO hay combate, iniciativa, muerte/salvaciones, condiciones
complejas, resistencia/vulnerabilidad ni subida de nivel automática.

PLAN ≠ APPLY (W9). Cada tool mutante separa su **cálculo puro** (`_calcular_*`,
sin escritura) de su **persistencia**. El cálculo se reutiliza tal cual por el
planificador puro (`planificar_*`): así el `PlanInvocacion` sella candidato,
eventos y resultado ANTES de cualquier APPLY, sin duplicar reglas ni escribir. El
RNG de `tirar_salvacion_muerte` se consume en el cálculo puro y queda sellado en
el evento/resultado (recovery no re-tira).
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from typing import Any

from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.dados import tirar
from dm_agent.herramientas.planificadores_dominio import plan_dominio, transicion_ficha
from dm_agent.nucleo.mutaciones import MutadorFicha
from dm_agent.personaje.catalogo import cargar_catalogo
from dm_agent.reglas.conjuros import restaurar_huecos_descanso
from dm_agent.reglas.habilidades import modificador_atributo

_ACTOR_DM = "dm"


def estado_vital(
    hp_actual: int,
    hp_max: int,
    salvaciones_exitos: int = 0,
    salvaciones_fallos: int = 0,
    estabilizado: bool = False,
) -> str:
    """Clasificación narrativa simple del estado vital (F5.7a).

    Para HP > 0: sano / herido / critico.
    Para HP = 0: caido, estable (3 exitos o estabilizado=True) o moribundo (3 fallos).
    """
    if hp_actual > 0:
        if hp_actual >= hp_max:
            return "sano"
        if hp_actual <= hp_max * 0.25:
            return "critico"
        return "herido"
    # HP == 0
    if salvaciones_fallos >= 3:
        return "moribundo"
    if estabilizado or salvaciones_exitos >= 3:
        return "estable"
    return "caido"


def _porcentaje_hp(hp_actual: int, hp_max: int) -> float:
    if hp_max <= 0:
        return 0.0
    return round(hp_actual / hp_max * 100, 1)


def _cantidad_positiva(args: dict[str, Any]) -> tuple[int | None, ResultadoHerramienta | None]:
    cantidad = args.get("cantidad")
    # bool es subclase de int: lo rechazamos explícitamente.
    if isinstance(cantidad, bool) or not isinstance(cantidad, int):
        return None, ResultadoHerramienta(ok=False, errores=["'cantidad' debe ser un entero"])
    if cantidad <= 0:
        return None, ResultadoHerramienta(ok=False, errores=["'cantidad' debe ser > 0"])
    return cantidad, None


def _cargar_ficha(
    gestor: GestorEstado, campaña_id: str | None, personaje_id: str | None
) -> tuple[Ficha | None, ResultadoHerramienta | None]:
    """Lectura PURA de la ficha candidata (sin escritura): base de todo cálculo."""
    if not campaña_id or not personaje_id:
        return None, ResultadoHerramienta(
            ok=False, errores=["faltan 'campaña_id' y/o 'personaje_id'"]
        )
    if not gestor.existe_campaña(campaña_id):
        return None, ResultadoHerramienta(ok=False, errores=[f"campaña no existe: {campaña_id!r}"])
    try:
        return gestor.cargar_ficha(campaña_id, personaje_id), None
    except ErrorEstadoNoEncontrado:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha no existe: {personaje_id!r}"])
    except ErrorEstado as e:
        return None, ResultadoHerramienta(ok=False, errores=[f"ficha inválida: {e}"])


class ToolAbortada(RuntimeError):
    """La transición abortó; el ejecutor del turno la muestra como tool-error.

    Vive aquí y no en `estado/transicion.py` para que las tools no dependan del tipo
    interno del conmutador: una tool que importa `TransicionInterrumpida` conoce el
    mecanismo de transición, y lo que le interesa es solo «no se comitó». El tipo del
    conmutador sigue accesible para quien repare (`estado/transicion.py`).
    """


# --------------------------------------------------------------------------- #
# Cálculos PUROS (PLAN): devuelven (resultado, candidato | None, eventos).
# No escriben nada y no llaman a ningún writer.
# --------------------------------------------------------------------------- #


def _calcular_aplicar_dano(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `hp_xp.aplicar_daño` (clamps + reset de salvaciones)."""
    cantidad, err = _cantidad_positiva(args)
    if err:
        return err, None, []
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None and cantidad is not None

    hp_antes = ficha.hp_actual
    hp_despues = max(0, hp_antes - cantidad)
    motivo = args.get("motivo")

    # Reset death saves when dropping to 0 HP (F5.7a)
    dump = ficha.model_dump()
    dump["hp_actual"] = hp_despues
    if hp_despues == 0:
        dump["salvaciones_muerte_exitos"] = 0
        dump["salvaciones_muerte_fallos"] = 0
        dump["estabilizado"] = False
    actualizada = Ficha.model_validate(dump)
    evento = crear_evento(
        "daño_aplicado",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=motivo,
        datos={
            "cantidad": cantidad,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "tipo_daño": args.get("tipo_daño"),
            "motivo": motivo,
        },
    )
    exitos = getattr(actualizada, "salvaciones_muerte_exitos", 0)
    fallos = getattr(actualizada, "salvaciones_muerte_fallos", 0)
    estabilizado = getattr(actualizada, "estabilizado", False)
    data: dict[str, Any] = {
        "personaje_id": ficha.id,
        "hp_antes": hp_antes,
        "hp_despues": hp_despues,
        "hp_max": actualizada.hp_max,
        "estado_vital": estado_vital(hp_despues, actualizada.hp_max, exitos, fallos, estabilizado),
    }
    if hp_despues == 0:
        data["salvaciones_muerte"] = {"exitos": exitos, "fallos": fallos}
    return ResultadoHerramienta(ok=True, datos=data), actualizada, [evento]


def _calcular_aplicar_curacion(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `hp_xp.aplicar_curacion` (clamp a `hp_max`, limpieza desde 0)."""
    cantidad, err = _cantidad_positiva(args)
    if err:
        return err, None, []
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None and cantidad is not None

    hp_antes = ficha.hp_actual
    hp_despues = min(ficha.hp_max, hp_antes + cantidad)
    curacion_aplicada = hp_despues - hp_antes
    motivo = args.get("motivo", "")
    fuente = args.get("fuente", "")

    # Estado vital antes
    exitos_antes = getattr(ficha, "salvaciones_muerte_exitos", 0)
    fallos_antes = getattr(ficha, "salvaciones_muerte_fallos", 0)
    estabilizado_antes = getattr(ficha, "estabilizado", False)
    ev_antes = estado_vital(hp_antes, ficha.hp_max, exitos_antes, fallos_antes, estabilizado_antes)

    # Personaje ya a máximo: aviso suave, SIN mutación ni evento.
    if hp_antes >= ficha.hp_max:
        return (
            ResultadoHerramienta(
                ok=True,
                datos={
                    "personaje_id": ficha.id,
                    "hp_antes": hp_antes,
                    "hp_despues": hp_antes,
                    "hp_max": ficha.hp_max,
                    "curacion_solicitada": cantidad,
                    "curacion_aplicada": 0,
                    "estado_vital_antes": ev_antes,
                    "estado_vital_despues": ev_antes,
                    "estabilizado": estabilizado_antes,
                    "salvaciones_muerte": {
                        "exitos": exitos_antes,
                        "fallos": fallos_antes,
                    },
                    "fuente": fuente,
                    "motivo": motivo,
                },
                avisos=[f"{ficha.id} ya está a HP máximo ({ficha.hp_max}), no se aplica curación."],
            ),
            None,
            [],
        )

    # Clear stabilization and death saves when healing from 0 HP (F5.8.1)
    if hp_antes == 0 and hp_despues > 0:
        dump = ficha.model_dump()
        dump["hp_actual"] = hp_despues
        dump["salvaciones_muerte_exitos"] = 0
        dump["salvaciones_muerte_fallos"] = 0
        dump["estabilizado"] = False
        actualizada = Ficha.model_validate(dump)
    else:
        dump = ficha.model_dump()
        dump["hp_actual"] = hp_despues
        actualizada = Ficha.model_validate(dump)

    evento = crear_evento(
        "curacion_aplicada",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=motivo,
        datos={
            "cantidad": cantidad,
            "curacion_aplicada": curacion_aplicada,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "fuente": fuente,
            "motivo": motivo,
        },
    )

    # Estado vital después: se lee de la ficha **candidata** (`actualizada`), que es la
    # que quedará en disco, para que el `hp_max` y los contadores que ve el jugador sean
    # los que se persisten.
    exitos_despues = getattr(actualizada, "salvaciones_muerte_exitos", 0)
    fallos_despues = getattr(actualizada, "salvaciones_muerte_fallos", 0)
    estabilizado_despues = getattr(actualizada, "estabilizado", False)
    ev_despues = estado_vital(
        hp_despues, actualizada.hp_max, exitos_despues, fallos_despues, estabilizado_despues
    )

    data: dict[str, Any] = {
        "personaje_id": ficha.id,
        "hp_antes": hp_antes,
        "hp_despues": hp_despues,
        "hp_max": actualizada.hp_max,
        "curacion_solicitada": cantidad,
        "curacion_aplicada": curacion_aplicada,
        "estado_vital_antes": ev_antes,
        "estado_vital_despues": ev_despues,
        "estabilizado": estabilizado_despues,
        "salvaciones_muerte": {
            "exitos": exitos_despues,
            "fallos": fallos_despues,
        },
        "fuente": fuente,
        "motivo": motivo,
    }
    return ResultadoHerramienta(ok=True, datos=data), actualizada, [evento]


def _calcular_otorgar_xp(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `hp_xp.otorgar_xp` (suma de XP, sin subida de nivel)."""
    cantidad, err = _cantidad_positiva(args)
    if err:
        return err, None, []
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None and cantidad is not None

    xp_antes = ficha.xp
    xp_despues = xp_antes + cantidad
    motivo = args.get("motivo")
    actualizada = Ficha.model_validate({**ficha.model_dump(), "xp": xp_despues})
    evento = crear_evento(
        "xp_otorgada",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=motivo,
        datos={
            "cantidad": cantidad,
            "xp_antes": xp_antes,
            "xp_despues": xp_despues,
            "motivo": motivo,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "personaje_id": ficha.id,
            "xp_antes": xp_antes,
            "xp_despues": xp_despues,
            # Informativo: la subida de nivel automática no existe todavía (F-futura).
            "subida_nivel_pendiente": None,
        },
    )
    return resultado, actualizada, [evento]


def _calcular_tirar_salvacion_muerte(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `hp_xp.tirar_salvacion_muerte`.

    El `d20` se tira **aquí** (una sola vez): el valor queda sellado en el evento y en
    el resultado, de modo que el APPLY/recovery reusa la tirada y nunca re-tira.
    """
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None

    if ficha.hp_actual > 0:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"{ficha.id} tiene HP > 0, no necesita salvación de muerte"]
            ),
            None,
            [],
        )

    exitos = getattr(ficha, "salvaciones_muerte_exitos", 0)
    fallos = getattr(ficha, "salvaciones_muerte_fallos", 0)
    estabilizado = getattr(ficha, "estabilizado", False)

    if estabilizado:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[f"{ficha.id} ya está estabilizado, no necesita salvación de muerte"],
            ),
            None,
            [],
        )
    if exitos >= 3 or fallos >= 3:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[f"{ficha.id} ya tiene resultado final (éxitos={exitos}, fallos={fallos})"],
            ),
            None,
            [],
        )

    # Tirar d20
    from dm_agent.herramientas.dados import tirar

    semilla = args.get("semilla")
    resultado_tirada = tirar("1d20", semilla=semilla)
    natural = resultado_tirada.dados[0]
    dado = resultado_tirada.total

    nuevos_exitos = exitos
    nuevos_fallos = fallos
    notas: list[str] = []

    if natural == 20:
        nuevos_exitos += 1
        notas.append("¡Natural 20! 1 éxito adicional.")
    elif natural == 1:
        nuevos_fallos += 2
        notas.append("¡Natural 1! 2 fallos adicionales.")
    elif dado >= 10:
        nuevos_exitos += 1
    else:
        nuevos_fallos += 1

    dump = ficha.model_dump()
    dump["salvaciones_muerte_exitos"] = nuevos_exitos
    dump["salvaciones_muerte_fallos"] = nuevos_fallos
    actualizada = Ficha.model_validate(dump)

    # El veredicto se decide con los contadores ya calculados y viaja **dentro
    # del evento**: el evento de la salvación informa del resultado, así que
    # `resultado` tiene que existir antes de comitar, no después de appender.
    if nuevos_exitos >= 3:
        resultado = "estabilizado"
        notas.append("¡El personaje se estabiliza!")
    elif nuevos_fallos >= 3:
        resultado = "moribundo"
        notas.append("El personaje está moribundo.")
    else:
        resultado = "en_progreso"

    evento = crear_evento(
        "salvacion_muerte_tirada",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        datos={
            "dado": natural,
            "exitos_antes": exitos,
            "fallos_antes": fallos,
            "exitos_despues": nuevos_exitos,
            "fallos_despues": nuevos_fallos,
            "resultado": resultado,
        },
    )

    ev_final = estado_vital(0, actualizada.hp_max, nuevos_exitos, nuevos_fallos)

    data: dict[str, Any] = {
        "personaje_id": ficha.id,
        "hp_actual": 0,
        "hp_max": actualizada.hp_max,
        "dado": natural,
        "salvaciones_muerte": {
            "exitos": nuevos_exitos,
            "fallos": nuevos_fallos,
        },
        "estado_vital": ev_final,
        "resultado": resultado,
    }
    if notas:
        data["notas"] = notas

    return ResultadoHerramienta(ok=True, datos=data), actualizada, [evento]


def _calcular_estabilizar(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `hp_xp.estabilizar_personaje`."""
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None

    if ficha.hp_actual > 0:
        return (
            ResultadoHerramienta(
                ok=False, errores=[f"{ficha.id} tiene HP > 0, no necesita estabilización"]
            ),
            None,
            [],
        )

    exitos = getattr(ficha, "salvaciones_muerte_exitos", 0)
    fallos = getattr(ficha, "salvaciones_muerte_fallos", 0)

    if fallos >= 3:
        return (
            ResultadoHerramienta(
                ok=False,
                errores=[f"{ficha.id} está moribundo (3 fallos). No se puede estabilizar."],
            ),
            None,
            [],
        )

    if exitos >= 3:
        return (
            ResultadoHerramienta(ok=False, errores=[f"{ficha.id} ya está estable."]),
            None,
            [],
        )

    dump = ficha.model_dump()
    dump["salvaciones_muerte_exitos"] = 0
    dump["salvaciones_muerte_fallos"] = 0
    dump["estabilizado"] = True
    actualizada = Ficha.model_validate(dump)
    motivo = args.get("motivo", "estabilización manual")
    evento = crear_evento(
        "personaje_estabilizado",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=motivo,
        datos={
            "exitos_antes": exitos,
            "fallos_antes": fallos,
            "motivo": motivo,
        },
    )
    resultado = ResultadoHerramienta(
        ok=True,
        datos={
            "personaje_id": ficha.id,
            "estado_vital": "estable",
            "exitos": 0,
            "fallos": 0,
            "motivo": motivo,
        },
    )
    return resultado, actualizada, [evento]


@lru_cache(maxsize=1)
def _dados_golpe_por_clase() -> dict[str, int]:
    catalogo = cargar_catalogo()
    mapa: dict[str, int] = {}
    for clase in catalogo.clases:
        mapa[clase.id.strip().lower()] = clase.dado_golpe
        mapa[clase.nombre.strip().lower()] = clase.dado_golpe
    return mapa


def _dado_golpe_de_ficha(ficha: Ficha) -> int:
    mapa = _dados_golpe_por_clase()
    if ficha.clase_id:
        clave = ficha.clase_id.strip().lower()
        if clave in mapa:
            return mapa[clave]
    return mapa.get(ficha.clase.strip().lower(), 8)


def _calcular_descanso(
    gestor: GestorEstado, args: dict[str, Any], *, nombre: str
) -> tuple[ResultadoHerramienta, Ficha | None, list[Evento]]:
    """Cálculo PURO de `hp_xp.aplicar_descanso`.

    `corto` preserva el comportamiento baseline sin mutación cuando `usar_dado_golpe=False`
    (salvo `recuperacion_arcana` si recupera huecos); con `usar_dado_golpe=True` cura
    `max(1, 1d<dado_golpe> + mod_CON)`. `largo` restaura HP al máximo, resetea salvaciones
    y restaura los huecos diarios de conjuro.
    """
    tipo = args.get("tipo")
    if tipo not in ("corto", "largo"):
        return (
            ResultadoHerramienta(ok=False, errores=["'tipo' debe ser 'corto' o 'largo'"]),
            None,
            [],
        )
    semilla = args.get("semilla")
    if semilla is not None and (isinstance(semilla, bool) or not isinstance(semilla, int)):
        return (
            ResultadoHerramienta(ok=False, errores=["'semilla' debe ser un entero"]),
            None,
            [],
        )
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, []
    assert ficha is not None

    lugar_seguro = bool(args.get("lugar_seguro", False))
    usar_dado_golpe = bool(args.get("usar_dado_golpe", False))
    motivo = args.get("motivo", "")

    hp_antes = ficha.hp_actual
    huecos_antes = ficha.huecos_conjuro_actual
    exitos_antes = getattr(ficha, "salvaciones_muerte_exitos", 0)
    fallos_antes = getattr(ficha, "salvaciones_muerte_fallos", 0)
    estabilizado_antes = getattr(ficha, "estabilizado", False)
    ev_antes = estado_vital(hp_antes, ficha.hp_max, exitos_antes, fallos_antes, estabilizado_antes)

    avisos: list[str] = []
    actualizada: Ficha | None = None

    if tipo == "corto":
        if usar_dado_golpe:
            dado = _dado_golpe_de_ficha(ficha)
            tirada = tirar(f"1d{dado}", semilla=semilla)
            mod_con = modificador_atributo(int(ficha.atributos.constitucion))
            curacion = max(1, tirada.total + mod_con)
            hp_despues = min(ficha.hp_max, hp_antes + curacion)
            curacion_aplicada = hp_despues - hp_antes
            dump = ficha.model_dump()
            dump["hp_actual"] = hp_despues
            if hp_antes == 0 and hp_despues > 0:
                dump["salvaciones_muerte_exitos"] = 0
                dump["salvaciones_muerte_fallos"] = 0
                dump["estabilizado"] = False
            actualizada = Ficha.model_validate(dump)
        else:
            hp_despues = hp_antes
            curacion_aplicada = 0
            avisos.append(
                "El descanso corto no recupera HP automáticamente en F5.8.2; "
                "los dados de golpe quedan pendientes."
            )

        base_huecos = actualizada if actualizada is not None else ficha
        con_huecos = restaurar_huecos_descanso(base_huecos, "corto")
        if con_huecos.huecos_conjuro_actual != base_huecos.huecos_conjuro_actual:
            actualizada = con_huecos

        huecos_despues = (
            actualizada.huecos_conjuro_actual if actualizada is not None else huecos_antes
        )
        exitos_despues = (
            getattr(actualizada, "salvaciones_muerte_exitos", exitos_antes)
            if actualizada is not None
            else exitos_antes
        )
        fallos_despues = (
            getattr(actualizada, "salvaciones_muerte_fallos", fallos_antes)
            if actualizada is not None
            else fallos_antes
        )
        estabilizado_despues = (
            getattr(actualizada, "estabilizado", estabilizado_antes)
            if actualizada is not None
            else estabilizado_antes
        )
        ev_despues = estado_vital(
            hp_despues, ficha.hp_max, exitos_despues, fallos_despues, estabilizado_despues
        )

    else:
        # Descanso largo: recupera HP al máximo y restaura huecos diarios
        hp_despues = ficha.hp_max
        curacion_aplicada = hp_despues - hp_antes

        dump = ficha.model_dump()
        dump["hp_actual"] = hp_despues
        dump["salvaciones_muerte_exitos"] = 0
        dump["salvaciones_muerte_fallos"] = 0
        dump["estabilizado"] = False
        actualizada = restaurar_huecos_descanso(Ficha.model_validate(dump), "largo")
        huecos_despues = actualizada.huecos_conjuro_actual

        exitos_despues = 0
        fallos_despues = 0
        estabilizado_despues = False
        ev_despues = estado_vital(hp_despues, ficha.hp_max)

        if not lugar_seguro:
            avisos.append(
                "El descanso largo se aplica sin refugio seguro; "
                "el personaje podría ser interrumpido."
            )

    evento_descanso = crear_evento(
        "descanso_aplicado",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=motivo,
        datos={
            "tipo": tipo,
            "lugar_seguro": lugar_seguro,
            "usar_dado_golpe": usar_dado_golpe,
            "hp_antes": hp_antes,
            "hp_despues": hp_despues,
            "curacion_aplicada": curacion_aplicada,
            "huecos_antes": huecos_antes,
            "huecos_despues": huecos_despues,
            "huecos_max": ficha.huecos_conjuro_max,
            "motivo": motivo,
        },
    )

    data: dict[str, Any] = {
        "personaje_id": ficha.id,
        "tipo": tipo,
        "hp_antes": hp_antes,
        "hp_despues": hp_despues,
        "hp_max": ficha.hp_max,
        "curacion_aplicada": curacion_aplicada,
        "huecos_antes": huecos_antes,
        "huecos_despues": huecos_despues,
        "huecos_max": ficha.huecos_conjuro_max,
        "estado_vital_antes": ev_antes,
        "estado_vital_despues": ev_despues,
        "estabilizado": estabilizado_despues,
        "salvaciones_muerte": {
            "exitos": exitos_despues,
            "fallos": fallos_despues,
        },
        "lugar_seguro": lugar_seguro,
        "motivo": motivo,
    }

    return ResultadoHerramienta(ok=True, datos=data, avisos=avisos), actualizada, [evento_descanso]


class _ToolHpXpBase:
    requiere: list[str] = []
    modifica: list[str] = []
    # Declarado en la base porque el contrato de `Herramienta` lo exige y el adaptador
    # lo lee: `self.nombre` es el valor que va al campo `tool` del pendiente. Cada
    # subclase lo redefine; sin la declaracion, mypy no puede comprobar desde la base
    # que el evento se etiqueta con la herramienta que lo produjo.
    nombre: str

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        self._mutar = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""

    def _cargar(
        self, campaña_id: str | None, personaje_id: str | None
    ) -> tuple[Ficha | None, ResultadoHerramienta | None]:
        return _cargar_ficha(self.gestor, campaña_id, personaje_id)

    def _registrar(self, campaña_id: str, evento: Evento) -> None:
        """Registra un evento que **no** muta estado (descanso corto).

        Va al conmutador si lo hay: un evento suelto también pasa por
        `transicion_pendiente.json`, así que un fallo a mitad deja algo que
        recuperar por `id` en lugar de un evento perdido.
        """
        self._mutar.registrar(campaña_id, evento)

    def _comitar(
        self,
        campaña_id: str,
        actualizada: Ficha,
        eventos: Sequence[Evento] | Evento,
    ) -> Ficha:
        """Estado + evento(s) en una sola transición; devuelve lo que quedó en disco.

        Acepta uno o varios eventos porque hay mutaciones que narran dos hechos a
        la vez (usar un consumible: se consume y se cura) y las dos escrituras del
        mismo candidato deben ser **una** transición, no dos seguidas.

        `TransicionInterrumpida` se traduce aquí a `ToolAbortada` y sube: el ejecutor
        del turno la convierte en `ok=False` [v3:F1]. No se captura en cada tool
        porque son seis familias con el mismo contrato, y una captura dispersa es una
        captura que se olvida: el `OSError` de un disco lleno seguiría subiendo por la
        otra mitad de los caminos.
        """
        lista = [eventos] if isinstance(eventos, Evento) else list(eventos)
        try:
            return self._mutar.ficha(campaña_id, actualizada, lista, tool=self.nombre)
        except TransicionInterrumpida as e:
            raise ToolAbortada(str(e)) from e

    def _persistir(
        self, args: dict[str, Any], actualizada: Ficha | None, eventos: list[Evento]
    ) -> None:
        """Aplica el efecto físico del cálculo puro (APPLY): estado y/o eventos.

        El cálculo puro no escribe: esta es la única frontera de escritura. Con
        candidato, estado + eventos van en **una** transición; sin candidato, el/los
        eventos van solos (`registrar_evento`).
        """
        if actualizada is not None:
            self._comitar(args["campaña_id"], actualizada, eventos)
        elif eventos:
            self._registrar(args["campaña_id"], eventos[0])


class _ToolAplicarDaño(_ToolHpXpBase):
    nombre = "hp_xp.aplicar_daño"
    descripcion = (
        "Aplica daño a un personaje: baja hp_actual (mínimo 0), guarda y registra evento. "
        "No aplica resistencia/vulnerabilidad ni salvaciones."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "cantidad": {"type": "integer", "description": "Puntos de daño (> 0)."},
            "tipo_daño": {"type": "string", "description": "Tipo de daño (opcional, narrativo)."},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "cantidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_aplicar_dano(
            self.gestor, args, nombre=self.nombre
        )
        self._persistir(args, actualizada, eventos)
        return resultado


class _ToolAplicarCuracion(_ToolHpXpBase):
    nombre = "hp_xp.aplicar_curacion"
    descripcion = (
        "Cura a un personaje: sube hp_actual (máximo hp_max), guarda y registra evento. "
        "Desde 0 HP: limpia estabilización y resetea salvaciones de muerte. "
        "No consume inventario (fuente es narrativa/declarativa)."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "cantidad": {"type": "integer", "description": "Puntos de curación (> 0)."},
            "fuente": {
                "type": "string",
                "description": "Fuente de curación (p. ej. 'poción de curación', 'magia').",
            },
            "motivo": {
                "type": "string",
                "description": "Motivo narrativo de la curación.",
            },
        },
        "required": ["campaña_id", "personaje_id", "cantidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_aplicar_curacion(
            self.gestor, args, nombre=self.nombre
        )
        self._persistir(args, actualizada, eventos)
        return resultado


class _ToolOtorgarXp(_ToolHpXpBase):
    nombre = "hp_xp.otorgar_xp"
    descripcion = (
        "Otorga XP a un personaje: suma a ficha.xp, guarda y registra evento. "
        "No calcula subida de nivel."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "cantidad": {"type": "integer", "description": "XP a otorgar (> 0)."},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "cantidad"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_otorgar_xp(
            self.gestor, args, nombre=self.nombre
        )
        self._persistir(args, actualizada, eventos)
        return resultado


class _ToolConsultarEstadoVital(_ToolHpXpBase):
    nombre = "hp_xp.consultar_estado_vital"
    descripcion = (
        "Consulta hp_actual/hp_max/porcentaje/estado_vital y salvaciones de muerte. "
        "No modifica ni registra evento."
    )
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        ficha, err = self._cargar(args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None
        exitos = getattr(ficha, "salvaciones_muerte_exitos", 0)
        fallos = getattr(ficha, "salvaciones_muerte_fallos", 0)
        estabilizado = getattr(ficha, "estabilizado", False)
        ev = estado_vital(ficha.hp_actual, ficha.hp_max, exitos, fallos, estabilizado)
        data: dict[str, Any] = {
            "personaje_id": ficha.id,
            "hp_actual": ficha.hp_actual,
            "hp_max": ficha.hp_max,
            "porcentaje_hp": _porcentaje_hp(ficha.hp_actual, ficha.hp_max),
            "estado_vital": ev,
            "puede_actuar_normalmente": ficha.hp_actual > 0,
        }
        if ficha.hp_actual == 0:
            data["requiere_salvaciones_muerte"] = not (exitos >= 3 or fallos >= 3 or estabilizado)
            data["salvaciones_muerte"] = {
                "exitos": exitos,
                "fallos": fallos,
            }
            data["estabilizado"] = estabilizado
        return ResultadoHerramienta(ok=True, datos=data)


class _ToolTirarSalvacionMuerte(_ToolHpXpBase):
    nombre = "hp_xp.tirar_salvacion_muerte"
    descripcion = (
        "Tira una salvación de muerte para un personaje con 0 HP. "
        "d20 ≥ 10 = éxito, ≤ 9 = fallo. Natural 20 = 1 éxito + recuperación. "
        "Natural 1 = 2 fallos. 3 éxitos = estable, 3 fallos = moribundo."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para reproducibilidad.",
            },
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_tirar_salvacion_muerte(
            self.gestor, args, nombre=self.nombre
        )
        self._persistir(args, actualizada, eventos)
        return resultado


class _ToolAplicarDescanso(_ToolHpXpBase):
    nombre = "hp_xp.aplicar_descanso"
    descripcion = (
        "Registra un descanso para un personaje. "
        "Descanso corto: no recupera HP (dados de golpe pendientes). "
        "Descanso largo: recupera HP al máximo, limpia estabilización y resetea salvaciones de muerte."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "tipo": {
                "type": "string",
                "enum": ["corto", "largo"],
                "description": "Tipo de descanso: 'corto' o 'largo'.",
            },
            "lugar_seguro": {
                "type": "boolean",
                "description": "True si hay refugio seguro. False por defecto.",
            },
            "usar_dado_golpe": {
                "type": "boolean",
                "description": (
                    "En descanso corto, gasta un dado de golpe para curar 1d<dado> + mod_CON."
                ),
            },
            "semilla": {
                "type": "integer",
                "description": "Semilla opcional para tirada determinista.",
            },
            "motivo": {
                "type": "string",
                "description": "Motivo narrativo del descanso.",
            },
        },
        "required": ["campaña_id", "personaje_id", "tipo"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_descanso(self.gestor, args, nombre=self.nombre)
        self._persistir(args, actualizada, eventos)
        return resultado


class _ToolEstabilizarPersonaje(_ToolHpXpBase):
    nombre = "hp_xp.estabilizar_personaje"
    descripcion = (
        "Estabiliza manualmente un personaje con 0 HP: reinicia contadores de "
        "salvación de muerte y establece estado a 'estable'. Requiere acción "
        "del DM (medicina, descanso, magia, etc.)."
    )
    modifica = ["ficha", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "motivo": {
                "type": "string",
                "description": "Motivo narrativo (medicina, magia, etc.).",
            },
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, actualizada, eventos = _calcular_estabilizar(
            self.gestor, args, nombre=self.nombre
        )
        self._persistir(args, actualizada, eventos)
        return resultado


# --------------------------------------------------------------------------- #
# Planificadores PUROS (W9): reutilizan el cálculo de arriba, no escriben.
# --------------------------------------------------------------------------- #


def _plan_hp_xp(
    gestor: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    calculo: tuple[ResultadoHerramienta, Ficha | None, list[Evento]],
    *,
    nombre: str,
) -> PlanInvocacion:
    """Ensambla el `PlanInvocacion` de una tool de ficha a partir de su cálculo puro."""
    resultado, actualizada, eventos = calculo
    if not resultado.ok:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    if actualizada is not None:
        dominio = transicion_ficha(
            inv.args_canonicos["campaña_id"],
            actualizada,
            tuple(eventos),
            nombre=nombre,
        )
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=True,
            datos=resultado.datos,
            errores=resultado.errores,
            dominios=(dominio,),
        )
    # `ok` sin mutación de estado: descanso corto (evento solo) o curación a tope (nada).
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=resultado.errores,
        eventos=tuple(eventos),
    )


def planificar_aplicar_dano(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `hp_xp.aplicar_daño`."""
    return _plan_hp_xp(
        gestor,
        ctx,
        inv,
        _calcular_aplicar_dano(gestor, inv.args_canonicos, nombre="hp_xp.aplicar_daño"),
        nombre="hp_xp.aplicar_daño",
    )


def planificar_aplicar_curacion(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `hp_xp.aplicar_curacion`."""
    return _plan_hp_xp(
        gestor,
        ctx,
        inv,
        _calcular_aplicar_curacion(gestor, inv.args_canonicos, nombre="hp_xp.aplicar_curacion"),
        nombre="hp_xp.aplicar_curacion",
    )


def planificar_otorgar_xp(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `hp_xp.otorgar_xp`."""
    return _plan_hp_xp(
        gestor,
        ctx,
        inv,
        _calcular_otorgar_xp(gestor, inv.args_canonicos, nombre="hp_xp.otorgar_xp"),
        nombre="hp_xp.otorgar_xp",
    )


def planificar_tirar_salvacion_muerte(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `hp_xp.tirar_salvacion_muerte` (sella la tirada)."""
    return _plan_hp_xp(
        gestor,
        ctx,
        inv,
        _calcular_tirar_salvacion_muerte(
            gestor, inv.args_canonicos, nombre="hp_xp.tirar_salvacion_muerte"
        ),
        nombre="hp_xp.tirar_salvacion_muerte",
    )


def planificar_estabilizar(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `hp_xp.estabilizar_personaje`."""
    return _plan_hp_xp(
        gestor,
        ctx,
        inv,
        _calcular_estabilizar(gestor, inv.args_canonicos, nombre="hp_xp.estabilizar_personaje"),
        nombre="hp_xp.estabilizar_personaje",
    )


def planificar_descanso(
    gestor: GestorEstado, ctx: ContextoPlanificacion, inv: Invocacion
) -> PlanInvocacion:
    """Planificador PURO de `hp_xp.aplicar_descanso` (corto: evento solo)."""
    return _plan_hp_xp(
        gestor,
        ctx,
        inv,
        _calcular_descanso(gestor, inv.args_canonicos, nombre="hp_xp.aplicar_descanso"),
        nombre="hp_xp.aplicar_descanso",
    )


def crear_planificador_aplicar_dano(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_aplicar_dano(gestor, ctx, inv)


def crear_planificador_aplicar_curacion(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_aplicar_curacion(gestor, ctx, inv)


def crear_planificador_otorgar_xp(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_otorgar_xp(gestor, ctx, inv)


def crear_planificador_tirar_salvacion_muerte(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_tirar_salvacion_muerte(gestor, ctx, inv)


def crear_planificador_estabilizar(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_estabilizar(gestor, ctx, inv)


def crear_planificador_descanso(gestor: GestorEstado) -> PlanificadorTool:
    return lambda ctx, inv: planificar_descanso(gestor, ctx, inv)


def crear_tools_hp_xp(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    transiciones: GestorTransiciones | None = None,
) -> list[Any]:
    """Crea las siete tools de HP/XP enlazadas a `GestorEstado` y al registro de eventos.

    `transiciones` es el conmutador opcional (ver el docstring del modulo y
    `nucleo/mutaciones.py`): pasado, cada mutacion es transaccional con su evento;
    omitido, la ficha y el log se escriben igual pero sin pendiente.
    """
    return [
        _ToolAplicarDaño(gestor, registro_eventos, transiciones),
        _ToolAplicarCuracion(gestor, registro_eventos, transiciones),
        _ToolOtorgarXp(gestor, registro_eventos, transiciones),
        _ToolConsultarEstadoVital(gestor, registro_eventos, transiciones),
        _ToolTirarSalvacionMuerte(gestor, registro_eventos, transiciones),
        _ToolEstabilizarPersonaje(gestor, registro_eventos, transiciones),
        _ToolAplicarDescanso(gestor, registro_eventos, transiciones),
    ]
