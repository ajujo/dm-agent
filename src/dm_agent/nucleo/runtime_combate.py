"""Thin runtime autónomo de combate (DM-17).

Orquesta iniciativa automática visible, encadenamiento de turnos enemigos con
``elegir_accion_enemigo`` y cierre automático con XP y tesoro, siempre pasando
por el despachador de tools existente (cero estado paralelo, cero escrituras
directas).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from dm_agent.esquemas.aventura import AventuraEstado
from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.guion import Escena, GuionAventura, ObjetoEscena
from dm_agent.esquemas.guion_validacion import ErrorGuion
from dm_agent.estado.combate import ErrorCombateNoEncontrado, GestorCombateNarrativo
from dm_agent.estado.gestor import ErrorEstado, GestorEstado
from dm_agent.herramientas.equipo import catalogo_objetos_srd
from dm_agent.reglas.equipo import FuenteAtaque
from dm_agent.reglas.habilidades import modificador_atributo
from dm_agent.reglas.ia_enemiga import DecisionEnemigo, elegir_accion_enemigo
from dm_agent.reglas.progresion import ErrorReglasProgresion, evaluar_balance_encuentro

DespachadorTool = Callable[[str, dict[str, Any]], dict[str, Any]]

_ESTADOS_TERMINALES_ENEMIGO = frozenset({"derrotado", "huido", "inactivo"})
_XP_POR_TIER: dict[str, int] = {
    "facil": 100,
    "moderado": 150,
    "dificil": 200,
    "jefe": 300,
}


class ErrorRuntimeCombate(RuntimeError):
    """Fallo al despachar una tool de combate desde el runtime autónomo."""


@dataclass(frozen=True, slots=True)
class RecompensaCombate:
    """Recompensa a otorgar automáticamente al cerrar un combate con victoria."""

    xp: int = 0
    oro: int = 0
    objetos: tuple[dict[str, Any], ...] = ()
    motivo: str = "victoria en combate"


@dataclass(frozen=True, slots=True)
class PasoEnemigo:
    """Traza de la acción ejecutada automáticamente por un enemigo en su turno."""

    enemigo_id: str
    enemigo_nombre: str
    decision: DecisionEnemigo
    resultado_ataque: dict[str, Any] | None = None
    resumen: str = ""


@dataclass(frozen=True, slots=True)
class ResultadoInicioCombate:
    """Resultado de iniciar o asegurar iniciativa en un combate activo."""

    combate_id: str
    orden_iniciativa: tuple[dict[str, Any], ...]
    ronda: int
    pasos_enemigos: tuple[PasoEnemigo, ...] = ()
    turno_jugador: bool = True
    combate_terminado: bool = False
    resumen_visible: str = ""


@dataclass(frozen=True, slots=True)
class ResultadoAvanceCombate:
    """Resultado de encadenar turnos enemigos tras la acción del jugador."""

    combate_id: str
    pasos_enemigos: tuple[PasoEnemigo, ...] = ()
    turno_jugador: bool = False
    combate_terminado: bool = False
    resultado_combate: str | None = None
    xp_otorgada: int = 0
    oro_otorgado: int = 0
    objetos_otorgados: tuple[str, ...] = ()
    resumen_visible: str = ""


def _enemigo_fuera_de_combate(enemigo: EnemigoCombate) -> bool:
    return enemigo.hp_actual <= 0 or enemigo.estado.strip().lower() in _ESTADOS_TERMINALES_ENEMIGO


def _todos_enemigos_fuera_de_combate(combate: CombateNarrativo) -> bool:
    return bool(combate.enemigos) and all(_enemigo_fuera_de_combate(e) for e in combate.enemigos)


def _es_error_tool(datos: Mapping[str, Any]) -> str | None:
    if "error" in datos and datos["error"]:
        return str(datos["error"])
    errores = datos.get("errores")
    if isinstance(errores, list) and errores:
        return "; ".join(str(e) for e in errores)
    return None


def _formatear_iniciativa(combate: CombateNarrativo) -> str:
    if not combate.orden_iniciativa:
        return ""
    partes = [
        f"{idx}. {entrada.nombre} ({entrada.iniciativa})"
        for idx, entrada in enumerate(combate.orden_iniciativa, start=1)
    ]
    return f"Iniciativa (Ronda {combate.ronda}): " + " · ".join(partes)


def _formatear_ataque_enemigo(enemigo: EnemigoCombate, datos: Mapping[str, Any]) -> str:
    tirada = datos.get("tirada_d20", "?")
    total = datos.get("total_ataque", "?")
    ca = datos.get("ca_objetivo", "?")
    if datos.get("impacta"):
        dano = datos.get("dano", 0)
        hp_despues = datos.get("hp_despues", "?")
        marca = " (crítico)" if datos.get("critico") else ""
        return (
            f"{enemigo.nombre} ataca{marca} ({tirada} → total {total} vs CA {ca}): "
            f"impacta por {dano} de daño (HP restante: {hp_despues})."
        )
    marca = " (pifia)" if datos.get("pifia") else ""
    return f"{enemigo.nombre} ataca{marca} ({tirada} → total {total} vs CA {ca}): falla."


def _categoria_objeto_inventario(obj_escena: ObjetoEscena) -> str:
    if obj_escena.tipo == "consumible":
        return "consumible"
    if obj_escena.tipo == "tesoro":
        return "tesoro"
    return "utilidad"


def _construir_objeto_desde_escena(
    obj_id: str,
    objetos_escena: Mapping[str, ObjetoEscena],
) -> dict[str, Any] | None:
    slug = obj_id.rsplit(":", 1)[-1].strip().lower()
    catalogo = catalogo_objetos_srd()
    entrada_srd = catalogo.get(slug)
    obj_escena = objetos_escena.get(obj_id)

    if entrada_srd is not None:
        return {
            "id": obj_id,
            "nombre": entrada_srd.nombre if obj_escena is None else obj_escena.nombre,
            "cantidad": 1,
            "descripcion": obj_escena.descripcion if obj_escena else entrada_srd.descripcion,
            "categoria": entrada_srd.categoria,
            "dano": entrada_srd.dano,
            "tipo_dano": entrada_srd.tipo_dano,
            "propiedades": list(entrada_srd.propiedades),
            "ca_base": entrada_srd.ca_base,
            "tope_destreza": entrada_srd.tope_destreza,
            "bono_ca": entrada_srd.bono_ca,
            "valor_oro": entrada_srd.valor_oro,
            "catalogo_id": f"srd:objeto:{entrada_srd.id}",
        }
    if obj_escena is not None:
        return {
            "id": obj_escena.id,
            "nombre": obj_escena.nombre,
            "cantidad": 1,
            "descripcion": obj_escena.descripcion,
            "categoria": _categoria_objeto_inventario(obj_escena),
        }
    return None


class RuntimeCombate:
    """Orquestador autónomo de combate sobre tools y ``elegir_accion_enemigo``."""

    def __init__(
        self,
        *,
        campaña_id: str,
        gestor_estado: GestorEstado,
        gestor_combate: GestorCombateNarrativo,
        despachar_tool: DespachadorTool,
        fuentes_ataque_enemigos: Mapping[str, FuenteAtaque] | None = None,
        recompensas_por_combate: Mapping[str, RecompensaCombate] | None = None,
        recompensa_por_defecto: RecompensaCombate | None = None,
    ) -> None:
        self.campaña_id = campaña_id
        self.gestor_estado = gestor_estado
        self.gestor_combate = gestor_combate
        self.despachar_tool = despachar_tool
        self._fuentes_ataque = dict(fuentes_ataque_enemigos or {})
        self._recompensas_por_combate = dict(recompensas_por_combate or {})
        self._recompensa_por_defecto = recompensa_por_defecto

    def _llamar(self, nombre_api: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        datos = self.despachar_tool(nombre_api, argumentos)
        error = _es_error_tool(datos)
        if error is not None:
            raise ErrorRuntimeCombate(f"{nombre_api} falló: {error}")
        return datos

    def _cargar_combate(self, combate_id: str) -> CombateNarrativo:
        try:
            return self.gestor_combate.cargar(self.campaña_id, combate_id)
        except ErrorCombateNoEncontrado as exc:
            raise ErrorRuntimeCombate(f"combate no encontrado: {combate_id!r}") from exc

    def _cargar_ficha(self, personaje_id: str) -> Ficha:
        try:
            return self.gestor_estado.cargar_ficha(self.campaña_id, personaje_id)
        except ErrorEstado as exc:
            raise ErrorRuntimeCombate(
                f"no se pudo cargar la ficha {personaje_id!r}: {exc}"
            ) from exc

    def _guion_activo(self) -> GuionAventura | None:
        try:
            activas = [
                a
                for a in self.gestor_estado.listar_aventuras(self.campaña_id)
                if a.estado is AventuraEstado.ACTIVA
            ]
            if len(activas) != 1:
                return None
            return self.gestor_estado.cargar_guion(self.campaña_id, activas[0].id)
        except (ErrorEstado, ErrorGuion):
            return None

    def _fuente_ataque_para(self, enemigo: EnemigoCombate) -> FuenteAtaque:
        if enemigo.id in self._fuentes_ataque:
            return self._fuentes_ataque[enemigo.id]
        entrada = catalogo_objetos_srd().get("espada_corta")
        dano = (entrada.dano if entrada and entrada.dano else None) or "1d6"
        tipo_dano = (entrada.tipo_dano if entrada and entrada.tipo_dano else None) or "perforante"
        mod = 2 + (enemigo.mod_destreza if enemigo.mod_destreza is not None else 0)
        return FuenteAtaque(
            objeto_id=f"arma:{enemigo.id}",
            nombre=entrada.nombre if entrada is not None else "Ataque de arma",
            modificador_ataque=mod,
            dano=dano,
            tipo_dano=tipo_dano,
            atributo_usado="destreza",
            competente=True,
        )

    def _escena_para_recompensa(
        self, guion: GuionAventura, combate: CombateNarrativo
    ) -> Escena | None:
        escena_id = ""
        try:
            escena_id = self.gestor_estado.cargar_estado_partida(self.campaña_id).escena_actual
        except ErrorEstado:
            escena_id = ""
        if escena_id:
            for cap in guion.capitulos:
                for esc in cap.escenas:
                    if esc.id == escena_id and esc.tesoros:
                        return esc
        ids_enemigos = {e.id for e in combate.enemigos}
        encuentros_match = {enc.id for enc in guion.encuentros if set(enc.enemigos) & ids_enemigos}
        for cap in guion.capitulos:
            for esc in cap.escenas:
                if esc.encuentro_id in encuentros_match and esc.tesoros:
                    return esc
        return None

    def _derivar_recompensa(self, combate: CombateNarrativo, ficha: Ficha) -> RecompensaCombate:
        if combate.id in self._recompensas_por_combate:
            return self._recompensas_por_combate[combate.id]
        if self._recompensa_por_defecto is not None:
            return self._recompensa_por_defecto

        xp = 100 * max(1, len(combate.enemigos))
        try:
            res_balance = evaluar_balance_encuentro(
                ficha.nivel,
                ficha.hp_max,
                [{"hp_max": e.hp_max, "dano_turno": 4} for e in combate.enemigos],
            )
            tier = res_balance.get("tier_sugerido")
            if isinstance(tier, str) and tier in _XP_POR_TIER:
                xp = _XP_POR_TIER[tier] * int(ficha.nivel)
        except ErrorReglasProgresion:
            pass

        objetos: list[dict[str, Any]] = []
        guion = self._guion_activo()
        if guion is not None:
            escena = self._escena_para_recompensa(guion, combate)
            if escena is not None:
                objetos_escena = {o.id: o for o in escena.objetos}
                tesoros_por_id = {t.id: t for t in guion.tesoros}
                for tes_id in escena.tesoros:
                    tesoro = tesoros_por_id.get(tes_id)
                    if tesoro is None:
                        continue
                    for obj_id in tesoro.objetos:
                        construido = _construir_objeto_desde_escena(obj_id, objetos_escena)
                        if construido is not None:
                            objetos.append(construido)

        return RecompensaCombate(xp=xp, oro=0, objetos=tuple(objetos), motivo="victoria en combate")

    def _cerrar_victoria(
        self,
        combate: CombateNarrativo,
        ficha: Ficha,
        recompensa: RecompensaCombate | None,
        *,
        pasos_previos: Sequence[PasoEnemigo] = (),
    ) -> ResultadoAvanceCombate:
        self._llamar(
            "combate_terminar",
            {
                "campaña_id": self.campaña_id,
                "combate_id": combate.id,
                "resultado": "victoria",
                "motivo": "todos los enemigos fueron derrotados",
            },
        )
        rec = recompensa if recompensa is not None else self._derivar_recompensa(combate, ficha)
        if rec.xp > 0:
            self._llamar(
                "hp_xp_otorgar_xp",
                {
                    "campaña_id": self.campaña_id,
                    "personaje_id": ficha.id,
                    "cantidad": rec.xp,
                    "motivo": rec.motivo,
                },
            )
        if rec.oro > 0:
            self._llamar(
                "equipo_otorgar_oro",
                {
                    "campaña_id": self.campaña_id,
                    "personaje_id": ficha.id,
                    "cantidad": rec.oro,
                    "motivo": rec.motivo,
                },
            )
        objetos_nombres: list[str] = []
        for obj in rec.objetos:
            self._llamar(
                "inventario_anadir",
                {
                    "campaña_id": self.campaña_id,
                    "personaje_id": ficha.id,
                    "objeto": dict(obj),
                    "motivo": rec.motivo,
                },
            )
            objetos_nombres.append(str(obj.get("nombre") or obj.get("id")))

        lineas = [p.resumen for p in pasos_previos if p.resumen]
        lineas.append("Combate finalizado (victoria).")
        if rec.xp > 0:
            lineas.append(f"XP obtenida: +{rec.xp} XP.")
        if rec.oro > 0:
            lineas.append(f"Oro obtenido: +{rec.oro} mo.")
        if objetos_nombres:
            lineas.append("Tesoro obtenido: " + ", ".join(objetos_nombres) + ".")
        return ResultadoAvanceCombate(
            combate_id=combate.id,
            pasos_enemigos=tuple(pasos_previos),
            turno_jugador=False,
            combate_terminado=True,
            resultado_combate="victoria",
            xp_otorgada=rec.xp,
            oro_otorgado=rec.oro,
            objetos_otorgados=tuple(objetos_nombres),
            resumen_visible="\n".join(lineas),
        )

    def iniciar_encuentro(
        self,
        personaje_id: str,
        enemigos: Sequence[dict[str, Any]],
        *,
        descripcion_escena: str = "",
        sesion_id: str | None = None,
        semilla: int | None = None,
    ) -> ResultadoInicioCombate:
        """Inicia el combate vía tool, tira iniciativa visible y avanza si abre enemigo."""
        args: dict[str, Any] = {
            "campaña_id": self.campaña_id,
            "personaje_id": personaje_id,
            "descripcion_escena": descripcion_escena,
            "enemigos": [dict(e) for e in enemigos],
        }
        if sesion_id is not None:
            args["sesion_id"] = sesion_id
        datos = self._llamar("combate_iniciar", args)
        combate_id = str(datos["combate"]["id"])
        return self.asegurar_iniciativa(combate_id, semilla=semilla)

    def asegurar_iniciativa(
        self, combate_id: str, *, semilla: int | None = None
    ) -> ResultadoInicioCombate:
        """Tira iniciativa si aún no existe y ejecuta turnos enemigos iniciales si toca."""
        combate = self._cargar_combate(combate_id)
        ficha = self._cargar_ficha(combate.personaje_id)

        if not combate.orden_iniciativa:
            mod_des = modificador_atributo(int(ficha.atributos.destreza))
            if "alerta" in ficha.rasgos:
                mod_des += 3
            mod_des = max(-10, min(10, mod_des))
            args_ini: dict[str, Any] = {
                "campaña_id": self.campaña_id,
                "combate_id": combate.id,
                "personaje": {
                    "id": ficha.id,
                    "nombre": ficha.nombre,
                    "mod_destreza": mod_des,
                },
            }
            if semilla is not None:
                args_ini["semilla"] = semilla
            self._llamar("combate_tirar_iniciativa", args_ini)
            combate = self._cargar_combate(combate_id)

        linea_ini = _formatear_iniciativa(combate)
        orden = tuple(e.model_dump(mode="json") for e in combate.orden_iniciativa)
        if not combate.orden_iniciativa:
            return ResultadoInicioCombate(
                combate_id=combate.id,
                orden_iniciativa=orden,
                ronda=combate.ronda,
                turno_jugador=True,
                resumen_visible=linea_ini,
            )

        actual = combate.orden_iniciativa[
            combate.indice_turno_actual % len(combate.orden_iniciativa)
        ]
        if actual.es_personaje and not _todos_enemigos_fuera_de_combate(combate):
            resumen = f"{linea_ini}\nTurno de {ficha.nombre}." if linea_ini else ""
            return ResultadoInicioCombate(
                combate_id=combate.id,
                orden_iniciativa=orden,
                ronda=combate.ronda,
                turno_jugador=True,
                resumen_visible=resumen,
            )

        semilla_sig = None if semilla is None else semilla + 10
        avance = self.encadenar_turnos_enemigos(
            combate.id, avanzar_desde_jugador=False, semilla=semilla_sig
        )
        combate_final = self._cargar_combate(combate.id)
        partes = [p for p in (linea_ini, avance.resumen_visible) if p]
        return ResultadoInicioCombate(
            combate_id=combate.id,
            orden_iniciativa=tuple(
                e.model_dump(mode="json") for e in combate_final.orden_iniciativa
            ),
            ronda=combate_final.ronda,
            pasos_enemigos=avance.pasos_enemigos,
            turno_jugador=avance.turno_jugador,
            combate_terminado=avance.combate_terminado,
            resumen_visible="\n".join(partes),
        )

    def _ejecutar_turno_enemigo(
        self,
        combate: CombateNarrativo,
        ficha: Ficha,
        enemigo: EnemigoCombate,
        *,
        semilla: int | None = None,
    ) -> PasoEnemigo:
        fuente = self._fuente_ataque_para(enemigo)
        decision = elegir_accion_enemigo(combate, ficha, enemigo, fuente_ataque=fuente)
        if decision.accion == "atacar" and decision.objetivo_id is not None:
            args_atq: dict[str, Any] = {
                "campaña_id": self.campaña_id,
                "combate_id": combate.id,
                "enemigo_id": enemigo.id,
                "personaje_id": decision.objetivo_id,
                "modificador_ataque": (
                    decision.modificador_ataque if decision.modificador_ataque is not None else 2
                ),
                "dano": decision.dano or "1d6",
                "motivo": decision.motivo,
            }
            if decision.tipo_dano is not None:
                args_atq["tipo_dano"] = decision.tipo_dano
            if semilla is not None:
                args_atq["semilla"] = semilla
            res_atq = self._llamar("combate_atacar_personaje", args_atq)
            return PasoEnemigo(
                enemigo_id=enemigo.id,
                enemigo_nombre=enemigo.nombre,
                decision=decision,
                resultado_ataque=res_atq,
                resumen=_formatear_ataque_enemigo(enemigo, res_atq),
            )

        tipo_accion = {
            "acercarse": "movimiento",
            "retirarse": "retirada",
            "defender": "defensa",
        }.get(decision.accion, "accion")
        args_accion: dict[str, Any] = {
            "campaña_id": self.campaña_id,
            "combate_id": combate.id,
            "turno_participante_id": enemigo.id,
            "tipo": tipo_accion,
            "descripcion": decision.motivo,
            "consumida": True,
        }
        if decision.accion == "acercarse":
            args_accion["distancia"] = "corta"
        self._llamar("combate_registrar_accion_turno", args_accion)
        etiqueta = {
            "acercarse": "se acerca al alcance de combate",
            "retirarse": "intenta retirarse",
            "defender": "adopta postura defensiva",
        }.get(decision.accion, decision.accion)
        return PasoEnemigo(
            enemigo_id=enemigo.id,
            enemigo_nombre=enemigo.nombre,
            decision=decision,
            resultado_ataque=None,
            resumen=f"{enemigo.nombre} {etiqueta} ({decision.motivo}).",
        )

    def encadenar_turnos_enemigos(
        self,
        combate_id: str,
        *,
        avanzar_desde_jugador: bool = False,
        recompensa: RecompensaCombate | None = None,
        semilla: int | None = None,
    ) -> ResultadoAvanceCombate:
        """Encadena los turnos enemigos hasta devolver el control o cerrar el combate."""
        combate = self._cargar_combate(combate_id)
        ficha = self._cargar_ficha(combate.personaje_id)

        if combate.estado in ("terminado", "cancelado"):
            return ResultadoAvanceCombate(
                combate_id=combate.id,
                combate_terminado=True,
                resultado_combate=combate.estado,
            )

        if not combate.orden_iniciativa:
            inicio = self.asegurar_iniciativa(combate.id, semilla=semilla)
            return ResultadoAvanceCombate(
                combate_id=combate.id,
                pasos_enemigos=inicio.pasos_enemigos,
                turno_jugador=inicio.turno_jugador,
                combate_terminado=inicio.combate_terminado,
                resultado_combate="victoria" if inicio.combate_terminado else None,
                resumen_visible=inicio.resumen_visible,
            )

        if _todos_enemigos_fuera_de_combate(combate):
            return self._cerrar_victoria(combate, ficha, recompensa)

        if avanzar_desde_jugador:
            actual = combate.orden_iniciativa[
                combate.indice_turno_actual % len(combate.orden_iniciativa)
            ]
            if actual.es_personaje:
                self._llamar(
                    "combate_avanzar_turno",
                    {
                        "campaña_id": self.campaña_id,
                        "combate_id": combate.id,
                        "motivo": "fin del turno del jugador",
                    },
                )
                combate = self._cargar_combate(combate.id)
                if _todos_enemigos_fuera_de_combate(combate):
                    return self._cerrar_victoria(combate, ficha, recompensa)

        pasos: list[PasoEnemigo] = []
        max_iter = max(1, len(combate.orden_iniciativa) + 2)
        for paso_idx in range(max_iter):
            combate = self._cargar_combate(combate.id)
            ficha = self._cargar_ficha(combate.personaje_id)

            if _todos_enemigos_fuera_de_combate(combate):
                return self._cerrar_victoria(combate, ficha, recompensa, pasos_previos=pasos)

            if int(ficha.hp_actual) <= 0:
                lineas = [p.resumen for p in pasos if p.resumen]
                lineas.append(f"{ficha.nombre} ha caído a 0 HP.")
                return ResultadoAvanceCombate(
                    combate_id=combate.id,
                    pasos_enemigos=tuple(pasos),
                    turno_jugador=True,
                    combate_terminado=False,
                    resultado_combate="jugador_caido",
                    resumen_visible="\n".join(lineas),
                )

            entrada = combate.orden_iniciativa[
                combate.indice_turno_actual % len(combate.orden_iniciativa)
            ]
            if entrada.es_personaje:
                lineas = [p.resumen for p in pasos if p.resumen]
                lineas.append(f"Turno de {ficha.nombre} (Ronda {combate.ronda}).")
                return ResultadoAvanceCombate(
                    combate_id=combate.id,
                    pasos_enemigos=tuple(pasos),
                    turno_jugador=True,
                    combate_terminado=False,
                    resumen_visible="\n".join(lineas),
                )

            enemigo = next(
                (e for e in combate.enemigos if e.id == entrada.participante_id),
                None,
            )
            if enemigo is not None and not _enemigo_fuera_de_combate(enemigo):
                semilla_paso = None if semilla is None else semilla + paso_idx
                paso = self._ejecutar_turno_enemigo(combate, ficha, enemigo, semilla=semilla_paso)
                pasos.append(paso)

            self._llamar(
                "combate_avanzar_turno",
                {
                    "campaña_id": self.campaña_id,
                    "combate_id": combate.id,
                    "motivo": f"fin del turno de {entrada.participante_id}",
                },
            )

        lineas = [p.resumen for p in pasos if p.resumen]
        return ResultadoAvanceCombate(
            combate_id=combate.id,
            pasos_enemigos=tuple(pasos),
            turno_jugador=True,
            combate_terminado=False,
            resumen_visible="\n".join(lineas),
        )
