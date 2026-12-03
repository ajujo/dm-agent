"""Tools deterministas de conjuros H3/H4 (DM-09).

`conjuros.listar` (solo lectura) y `conjuros.lanzar` (mutante, PLAN ≠ APPLY).

Separa el cálculo puro (`_calcular_lanzar_conjuro`) de la persistencia vía
`MutadorFicha` / `MutadorCombate` (`AdaptadorTransicion`) y expone
`planificar_lanzar_conjuro` / `crear_planificador_lanzar_conjuro` para R1-05.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from dm_agent.compendio import (
    ContextoVisibilidad,
    MontajeCapa,
    ResolutorCompendio,
    cargar_compendio,
)
from dm_agent.esquemas.catalogo import EntradaConjuro
from dm_agent.esquemas.combate import CombateNarrativo, EnemigoCombate
from dm_agent.esquemas.evento import Evento, crear_evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.esquemas.unidad import Invocacion
from dm_agent.estado.combate import ErrorCombateNoEncontrado, GestorCombateNarrativo
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import ErrorEstado, ErrorEstadoNoEncontrado, GestorEstado
from dm_agent.estado.planificacion import ContextoPlanificacion, PlanificadorTool, PlanInvocacion
from dm_agent.estado.transicion import GestorTransiciones, TransicionInterrumpida
from dm_agent.herramientas.base import ResultadoHerramienta
from dm_agent.herramientas.dados import tirar
from dm_agent.herramientas.planificadores_dominio import (
    plan_dominio,
    transicion_combate,
    transicion_ficha,
)
from dm_agent.nucleo.mutaciones import MutadorCombate, MutadorFicha
from dm_agent.reglas.conjuros import (
    ErrorReglasConjuros,
    atributo_lanzamiento,
    calcular_bono_ataque_conjuro,
    calcular_cd_conjuro,
    calcular_dano_conjuro,
    consumir_hueco_conjuro,
    nivel_max_conjuro,
    validar_lanzamiento,
)
from dm_agent.reglas.habilidades import modificador_atributo

_ACTOR_DM = "dm"
_CONDICIONES_RESTABLECIMIENTO = frozenset({"envenenado", "cegado", "paralizado", "sordo"})
RUTA_COMPENDIO_SRD: Path = Path(__file__).resolve().parents[3] / "compendio" / "srd"


class ToolAbortadaConjuros(RuntimeError):
    """La transición de conjuros abortó; el ejecutor la convierte en tool-error."""


@lru_cache(maxsize=4)
def _cargar_resolutor_srd(ruta_compendio: Path) -> ResolutorCompendio:
    return cargar_compendio([MontajeCapa("srd", ruta_compendio)])


def _catalogo_conjuros(ruta_compendio: Path | None = None) -> dict[str, EntradaConjuro]:
    ruta = ruta_compendio or RUTA_COMPENDIO_SRD
    resolutor = _cargar_resolutor_srd(ruta.resolve())
    entidades = resolutor.enumerar(namespace="srd", kind="conjuro", ctx=ContextoVisibilidad())
    resultado: dict[str, EntradaConjuro] = {}
    for entidad in entidades:
        if isinstance(entidad.contenido, EntradaConjuro):
            resultado[entidad.contenido.id] = entidad.contenido
    return resultado


def _id_local(valor: str) -> str:
    return valor.rsplit(":", 1)[-1].strip().lower()


def _cargar_ficha(
    gestor: GestorEstado, campaña_id: str | None, personaje_id: str | None
) -> tuple[Ficha | None, ResultadoHerramienta | None]:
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


def _cargar_combate(
    gestor_combate: GestorCombateNarrativo | None,
    campaña_id: str,
    combate_id: str | None,
) -> tuple[CombateNarrativo | None, ResultadoHerramienta | None]:
    if not combate_id:
        return None, None
    if gestor_combate is None:
        return None, ResultadoHerramienta(
            ok=False, errores=["gestor de combate no configurado para resolver 'combate_id'"]
        )
    try:
        return gestor_combate.cargar(campaña_id, combate_id), None
    except ErrorCombateNoEncontrado:
        return None, ResultadoHerramienta(ok=False, errores=[f"combate no existe: {combate_id!r}"])


def _seleccionar_objetivos(
    combate: CombateNarrativo,
    objetivo_id: str | None,
    *,
    area: bool = False,
) -> tuple[list[EnemigoCombate], ResultadoHerramienta | None]:
    activos = [e for e in combate.enemigos if e.estado == "activo" and e.hp_actual > 0]
    if objetivo_id:
        for enemigo in activos:
            if enemigo.id == objetivo_id:
                return [enemigo], None
        return [], ResultadoHerramienta(
            ok=False, errores=[f"objetivo activo no encontrado en combate: {objetivo_id!r}"]
        )
    if area:
        if not activos:
            return [], ResultadoHerramienta(
                ok=False, errores=["no hay enemigos activos en el combate"]
            )
        return activos, None
    if len(activos) == 1:
        return [activos[0]], None
    if not activos:
        return [], ResultadoHerramienta(ok=False, errores=["no hay enemigos activos en el combate"])
    return [], ResultadoHerramienta(
        ok=False, errores=["hay varios enemigos activos; especifica 'objetivo_id'"]
    )


def _aplicar_dano_enemigos(
    combate: CombateNarrativo,
    cambios: dict[str, tuple[int, str | None]],
) -> CombateNarrativo:
    """Devuelve un `CombateNarrativo` nuevo aplicando daño y condición opcional."""
    nuevos: list[EnemigoCombate] = []
    for enemigo in combate.enemigos:
        if enemigo.id not in cambios:
            nuevos.append(enemigo)
            continue
        dano, condicion = cambios[enemigo.id]
        hp_despues = max(0, enemigo.hp_actual - dano)
        tags = list(enemigo.tags)
        if condicion and condicion not in tags and hp_despues > 0:
            tags.append(condicion)
        estado = "derrotado" if hp_despues == 0 else enemigo.estado
        nuevos.append(
            enemigo.model_copy(update={"hp_actual": hp_despues, "estado": estado, "tags": tags})
        )
    return combate.model_copy(update={"enemigos": nuevos})


def _semilla_paso(semilla: int | None, offset: int) -> int | None:
    return None if semilla is None else semilla + offset


def _calcular_lanzar_conjuro(
    gestor: GestorEstado,
    args: dict[str, Any],
    *,
    nombre: str,
    gestor_combate: GestorCombateNarrativo | None = None,
    ruta_compendio: Path | None = None,
) -> tuple[ResultadoHerramienta, Ficha | None, CombateNarrativo | None, list[Evento]]:
    """Cálculo PURO de `conjuros.lanzar` (sin escrituras a disco)."""
    ficha, err = _cargar_ficha(gestor, args.get("campaña_id"), args.get("personaje_id"))
    if err:
        return err, None, None, []
    assert ficha is not None

    conjuro_raw = args.get("conjuro_id")
    if not isinstance(conjuro_raw, str) or not conjuro_raw.strip():
        return (
            ResultadoHerramienta(ok=False, errores=["'conjuro_id' debe ser un string no vacío"]),
            None,
            None,
            [],
        )
    conjuro_id = _id_local(conjuro_raw)
    catalogo = _catalogo_conjuros(ruta_compendio)
    conjuro = catalogo.get(conjuro_id)
    if conjuro is None:
        return (
            ResultadoHerramienta(ok=False, errores=[f"conjuro no existe en SRD: {conjuro_raw!r}"]),
            None,
            None,
            [],
        )

    valido, motivo_invalido = validar_lanzamiento(ficha, conjuro)
    if not valido:
        return ResultadoHerramienta(ok=False, errores=[motivo_invalido]), None, None, []

    campaña_id = str(args["campaña_id"])
    combate, err_combate = _cargar_combate(gestor_combate, campaña_id, args.get("combate_id"))
    if err_combate:
        return err_combate, None, None, []

    ficha_despues = consumir_hueco_conjuro(ficha, conjuro)
    ficha_mutada = conjuro.coste_huecos > 0
    combate_despues: CombateNarrativo | None = None

    semilla = args.get("semilla")
    if semilla is not None and (isinstance(semilla, bool) or not isinstance(semilla, int)):
        return (
            ResultadoHerramienta(ok=False, errores=["'semilla' debe ser un entero"]),
            None,
            None,
            [],
        )
    motivo = args.get("motivo") or ""
    objetivo_id = args.get("objetivo_id")
    ventaja = bool(args.get("ventaja", False))
    desventaja = bool(args.get("desventaja", False))
    mod_salvacion_arg = args.get("objetivo_salvacion_mod")

    datos: dict[str, Any] = {
        "personaje_id": ficha.id,
        "conjuro_id": conjuro.id,
        "conjuro_nombre": conjuro.nombre,
        "nivel_conjuro": conjuro.nivel,
        "tipo_resolucion": conjuro.tipo_resolucion,
        "huecos_antes": ficha.huecos_conjuro_actual,
        "huecos_despues": ficha_despues.huecos_conjuro_actual,
        "huecos_max": ficha_despues.huecos_conjuro_max,
    }

    tipo = conjuro.tipo_resolucion
    if tipo == "ataque_conjuro":
        bono = calcular_bono_ataque_conjuro(ficha)
        expr_d20 = (
            "2d20kh1"
            if (ventaja and not desventaja)
            else ("2d20kl1" if (desventaja and not ventaja) else "1d20")
        )
        tirada_ataque = tirar(expr_d20, semilla=semilla)
        total_ataque = tirada_ataque.total + bono
        critico = tirada_ataque.total == 20
        pifia = tirada_ataque.total == 1
        datos.update(
            {
                "bono_ataque_conjuro": bono,
                "tirada_ataque": tirada_ataque.total,
                "total_ataque": total_ataque,
                "critico": critico,
                "pifia": pifia,
            }
        )
        if combate is not None:
            objetivos, err_obj = _seleccionar_objetivos(combate, objetivo_id, area=False)
            if err_obj:
                return err_obj, None, None, []
            enemigo = objetivos[0]
            impacta = critico or (not pifia and total_ataque >= enemigo.ca)
            dano_total = 0
            if impacta:
                tirada_dano = calcular_dano_conjuro(
                    conjuro, ficha.nivel, semilla=_semilla_paso(semilla, 1)
                )
                dano_total = tirada_dano.total if tirada_dano else 0
                if critico:
                    extra = calcular_dano_conjuro(
                        conjuro, ficha.nivel, semilla=_semilla_paso(semilla, 2)
                    )
                    dano_total += extra.total if extra else 0
                condicion = conjuro.condicion_aplicada
                combate_despues = _aplicar_dano_enemigos(
                    combate, {enemigo.id: (dano_total, condicion)}
                )
            datos.update(
                {
                    "combate_id": combate.id,
                    "objetivo_id": enemigo.id,
                    "objetivo_ca": enemigo.ca,
                    "impacta": impacta,
                    "dano": dano_total,
                    "tipo_dano": conjuro.tipo_dano,
                }
            )
        else:
            tirada_dano = calcular_dano_conjuro(
                conjuro, ficha.nivel, semilla=_semilla_paso(semilla, 1)
            )
            datos["dano"] = tirada_dano.total if tirada_dano else 0
            datos["tipo_dano"] = conjuro.tipo_dano

    elif tipo == "impacto_auto":
        tirada_dano = calcular_dano_conjuro(conjuro, ficha.nivel, semilla=semilla)
        dano_total = tirada_dano.total if tirada_dano else 0
        datos.update({"impacta": True, "dano": dano_total, "tipo_dano": conjuro.tipo_dano})
        if combate is not None:
            objetivos, err_obj = _seleccionar_objetivos(combate, objetivo_id, area=False)
            if err_obj:
                return err_obj, None, None, []
            enemigo = objetivos[0]
            combate_despues = _aplicar_dano_enemigos(combate, {enemigo.id: (dano_total, None)})
            datos["combate_id"] = combate.id
            datos["objetivo_id"] = enemigo.id

    elif tipo == "salvacion":
        cd = calcular_cd_conjuro(ficha)
        datos["cd_conjuro"] = cd
        datos["atributo_salvacion"] = conjuro.atributo_salvacion
        es_area = conjuro.id in {"manos_ardientes", "bola_de_fuego", "espiritus_guardianes"}
        if combate is not None:
            objetivos, err_obj = _seleccionar_objetivos(combate, objetivo_id, area=es_area)
            if err_obj:
                return err_obj, None, None, []
            tirada_dano = calcular_dano_conjuro(conjuro, ficha.nivel, semilla=semilla)
            dano_base = tirada_dano.total if tirada_dano else 0
            cambios: dict[str, tuple[int, str | None]] = {}
            resultados_objetivos: list[dict[str, Any]] = []
            for idx, enemigo in enumerate(objetivos):
                if mod_salvacion_arg is not None:
                    mod_salv = int(mod_salvacion_arg)
                elif conjuro.atributo_salvacion == "destreza" and enemigo.mod_destreza is not None:
                    mod_salv = enemigo.mod_destreza
                else:
                    mod_salv = 0
                tirada_salv = tirar("1d20", semilla=_semilla_paso(semilla, idx + 1))
                total_salv = tirada_salv.total + mod_salv
                supera = total_salv >= cd
                if conjuro.dano:
                    dano_obj = (
                        (dano_base // 2 if conjuro.mitad_en_exito else 0) if supera else dano_base
                    )
                else:
                    dano_obj = 0
                condicion_obj = None if supera else conjuro.condicion_aplicada
                if dano_obj > 0 or condicion_obj is not None:
                    cambios[enemigo.id] = (dano_obj, condicion_obj)
                resultados_objetivos.append(
                    {
                        "objetivo_id": enemigo.id,
                        "tirada_salvacion": tirada_salv.total,
                        "total_salvacion": total_salv,
                        "supera": supera,
                        "dano": dano_obj,
                        "condicion_aplicada": condicion_obj,
                    }
                )
            if cambios:
                combate_despues = _aplicar_dano_enemigos(combate, cambios)
            datos["combate_id"] = combate.id
            datos["resultados_objetivos"] = resultados_objetivos
            datos["tipo_dano"] = conjuro.tipo_dano
        else:
            mod_salv = int(mod_salvacion_arg) if mod_salvacion_arg is not None else 0
            tirada_salv = tirar("1d20", semilla=semilla)
            total_salv = tirada_salv.total + mod_salv
            supera = total_salv >= cd
            tirada_dano = calcular_dano_conjuro(
                conjuro, ficha.nivel, semilla=_semilla_paso(semilla, 1)
            )
            dano_base = tirada_dano.total if tirada_dano else 0
            dano_final = (dano_base // 2 if conjuro.mitad_en_exito else 0) if supera else dano_base
            datos.update(
                {
                    "tirada_salvacion": tirada_salv.total,
                    "total_salvacion": total_salv,
                    "supera": supera,
                    "dano": dano_final,
                    "tipo_dano": conjuro.tipo_dano,
                }
            )

    elif tipo == "curacion":
        attr = atributo_lanzamiento(ficha.clase_id or ficha.clase)
        mod_lanz = modificador_atributo(int(getattr(ficha.atributos, attr))) if attr else 0
        expr = conjuro.curacion or "1d8"
        expr_dados = expr.split("+", 1)[0].strip()
        tirada_cura = tirar(expr_dados, semilla=semilla)
        curacion_solicitada = max(1, tirada_cura.total + mod_lanz)
        hp_antes = ficha_despues.hp_actual
        hp_despues = min(ficha_despues.hp_max, hp_antes + curacion_solicitada)
        actualizaciones: dict[str, Any] = {"hp_actual": hp_despues}
        if hp_antes == 0 and hp_despues > 0:
            actualizaciones.update(
                {
                    "salvaciones_muerte_exitos": 0,
                    "salvaciones_muerte_fallos": 0,
                    "estabilizado": False,
                }
            )
        ficha_despues = ficha_despues.model_copy(update=actualizaciones)
        ficha_mutada = True
        datos.update(
            {
                "hp_antes": hp_antes,
                "hp_despues": hp_despues,
                "curacion_aplicada": hp_despues - hp_antes,
            }
        )

    elif tipo == "curacion_condicion":
        condicion_objetivo = next(
            (c for c in ficha_despues.condiciones if c.lower() in _CONDICIONES_RESTABLECIMIENTO),
            None,
        )
        if condicion_objetivo is not None:
            nuevas = [c for c in ficha_despues.condiciones if c != condicion_objetivo]
            ficha_despues = ficha_despues.model_copy(update={"condiciones": nuevas})
            ficha_mutada = True
        datos["condicion_retirada"] = condicion_objetivo

    elif tipo == "buff":
        if conjuro.id == "armadura_de_mago":
            mod_des = modificador_atributo(int(ficha_despues.atributos.destreza))
            nueva_ca = max(ficha_despues.ca, 13 + mod_des)
            if nueva_ca != ficha_despues.ca:
                ficha_despues = ficha_despues.model_copy(update={"ca": nueva_ca})
                ficha_mutada = True
            datos["ca_despues"] = ficha_despues.ca
        datos["efecto"] = conjuro.descripcion

    else:  # utilidad
        datos["efecto"] = conjuro.descripcion

    evento = crear_evento(
        "conjuro_lanzado",
        actor=_ACTOR_DM,
        objetivo=ficha.id,
        tool=nombre,
        motivo=motivo,
        datos=datos,
    )
    ficha_candidata = ficha_despues if ficha_mutada else None
    return ResultadoHerramienta(ok=True, datos=datos), ficha_candidata, combate_despues, [evento]


class _ToolConjurosBase:
    requiere: list[str] = []
    modifica: list[str] = []
    nombre: str

    def __init__(
        self,
        gestor: GestorEstado,
        registro_eventos: RegistroEventosEstado,
        *,
        gestor_combate: GestorCombateNarrativo | None = None,
        transiciones: GestorTransiciones | None = None,
        ruta_compendio: Path | None = None,
    ) -> None:
        self.gestor = gestor
        self.eventos = registro_eventos
        self.gestor_combate = gestor_combate
        self.ruta_compendio = ruta_compendio
        self._conmutador = transiciones
        self._mutar_ficha = MutadorFicha(gestor, registro_eventos, transiciones=transiciones)

    def disponible(self, ctx: Any) -> tuple[bool, str]:
        return True, ""


class _ToolConjurosListar(_ToolConjurosBase):
    nombre = "conjuros.listar"
    descripcion = "Lista los conjuros conocidos del personaje, sus huecos diarios, CD y bono."
    modifica: list[str] = []
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "nivel": {"type": "integer", "minimum": 0, "maximum": 3},
        },
        "required": ["campaña_id", "personaje_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        ficha, err = _cargar_ficha(self.gestor, args.get("campaña_id"), args.get("personaje_id"))
        if err:
            return err
        assert ficha is not None

        nivel_filtro = args.get("nivel")
        if nivel_filtro is not None and (
            isinstance(nivel_filtro, bool) or not isinstance(nivel_filtro, int)
        ):
            return ResultadoHerramienta(ok=False, errores=["'nivel' debe ser un entero"])

        catalogo = _catalogo_conjuros(self.ruta_compendio)
        conjuros_lista: list[dict[str, Any]] = []
        for entrada in ficha.conjuros_conocidos:
            cid = _id_local(entrada)
            conjuro = catalogo.get(cid)
            if conjuro is None:
                if nivel_filtro is None:
                    conjuros_lista.append({"id": cid, "nombre": entrada, "en_compendio": False})
                continue
            if nivel_filtro is not None and conjuro.nivel != nivel_filtro:
                continue
            lanzable, motivo = validar_lanzamiento(ficha, conjuro)
            conjuros_lista.append(
                {
                    "id": conjuro.id,
                    "nombre": conjuro.nombre,
                    "nivel": conjuro.nivel,
                    "coste_huecos": conjuro.coste_huecos,
                    "tipo_resolucion": conjuro.tipo_resolucion,
                    "lanzable": lanzable,
                    "motivo_no_lanzable": motivo,
                    "descripcion": conjuro.descripcion,
                }
            )

        try:
            cd: int | None = calcular_cd_conjuro(ficha)
            bono: int | None = calcular_bono_ataque_conjuro(ficha)
        except ErrorReglasConjuros:
            cd = None
            bono = None

        max_nivel = nivel_max_conjuro(min(10, max(1, int(ficha.nivel))))
        return ResultadoHerramienta(
            ok=True,
            datos={
                "personaje_id": ficha.id,
                "clase": ficha.clase_id or ficha.clase,
                "huecos_actual": ficha.huecos_conjuro_actual,
                "huecos_max": ficha.huecos_conjuro_max,
                "nivel_max_conjuro": max_nivel,
                "cd_conjuro": cd,
                "bono_ataque_conjuro": bono,
                "conjuros": conjuros_lista,
            },
        )


class _ToolConjurosLanzar(_ToolConjurosBase):
    nombre = "conjuros.lanzar"
    descripcion = (
        "Lanza un conjuro conocido: valida nivel/huecos, consume hueco diario, "
        "resuelve ataque/salvación/curación/buff y actualiza ficha y/o combate."
    )
    modifica = ["ficha", "combate", "eventos"]
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "campaña_id": {"type": "string"},
            "personaje_id": {"type": "string"},
            "conjuro_id": {"type": "string"},
            "combate_id": {"type": "string"},
            "objetivo_id": {"type": "string"},
            "objetivo_salvacion_mod": {"type": "integer"},
            "ventaja": {"type": "boolean"},
            "desventaja": {"type": "boolean"},
            "semilla": {"type": "integer"},
            "motivo": {"type": "string"},
        },
        "required": ["campaña_id", "personaje_id", "conjuro_id"],
        "additionalProperties": False,
    }

    def ejecutar(self, ctx: Any, **args: Any) -> ResultadoHerramienta:
        resultado, ficha_cand, combate_cand, eventos = _calcular_lanzar_conjuro(
            self.gestor,
            args,
            nombre=self.nombre,
            gestor_combate=self.gestor_combate,
            ruta_compendio=self.ruta_compendio,
        )
        if not resultado.ok:
            return resultado
        campaña_id = str(args["campaña_id"])
        try:
            if ficha_cand is not None:
                self._mutar_ficha.ficha(campaña_id, ficha_cand, eventos, tool=self.nombre)
            if combate_cand is not None and self.gestor_combate is not None:
                mutar_combate = MutadorCombate(
                    self.gestor,
                    self.eventos,
                    combate_gestor=self.gestor_combate,
                    transiciones=self._conmutador,
                )
                eventos_combate = [] if ficha_cand is not None else eventos
                mutar_combate.combate(campaña_id, combate_cand, eventos_combate, tool=self.nombre)
            if ficha_cand is None and combate_cand is None and eventos:
                self._mutar_ficha.registrar(campaña_id, eventos[0])
        except TransicionInterrumpida as e:
            raise ToolAbortadaConjuros(str(e)) from e
        return resultado


def planificar_lanzar_conjuro(
    gestor: GestorEstado,
    ctx: ContextoPlanificacion,
    inv: Invocacion,
    *,
    gestor_combate: GestorCombateNarrativo | None = None,
    ruta_compendio: Path | None = None,
) -> PlanInvocacion:
    """Planificador PURO de `conjuros.lanzar` (R1-05)."""
    resultado, ficha_cand, combate_cand, eventos = _calcular_lanzar_conjuro(
        gestor,
        inv.args_canonicos,
        nombre="conjuros.lanzar",
        gestor_combate=gestor_combate,
        ruta_compendio=ruta_compendio,
    )
    if not resultado.ok:
        return plan_dominio(
            tool=inv.tool_name,
            args_canonicos=inv.args_canonicos,
            ctx=ctx,
            ok=False,
            datos={},
            errores=resultado.errores,
        )
    campaña_id = str(inv.args_canonicos["campaña_id"])
    dominios = []
    if ficha_cand is not None:
        dominios.append(
            transicion_ficha(
                campaña_id,
                ficha_cand,
                tuple(eventos),
                nombre="conjuros.lanzar",
                argumentos_normalizados=inv.args_canonicos,
            )
        )
    if combate_cand is not None:
        eventos_c = () if ficha_cand is not None else tuple(eventos)
        dominios.append(
            transicion_combate(
                campaña_id,
                combate_cand,
                eventos_c,
                nombre="conjuros.lanzar",
                argumentos_normalizados=inv.args_canonicos,
            )
        )
    eventos_sueltos = tuple(eventos) if not dominios else ()
    return plan_dominio(
        tool=inv.tool_name,
        args_canonicos=inv.args_canonicos,
        ctx=ctx,
        ok=True,
        datos=resultado.datos,
        errores=[],
        dominios=tuple(dominios),
        eventos=eventos_sueltos,
    )


def crear_planificador_lanzar_conjuro(
    gestor: GestorEstado, *, gestor_combate: GestorCombateNarrativo | None = None
) -> PlanificadorTool:
    return lambda ctx, inv: planificar_lanzar_conjuro(
        gestor, ctx, inv, gestor_combate=gestor_combate
    )


def crear_tools_conjuros(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    *,
    gestor_combate: GestorCombateNarrativo | None = None,
    transiciones: GestorTransiciones | None = None,
    ruta_compendio: Path | None = None,
) -> list[Any]:
    """Crea las tools de conjuros (`conjuros.listar`, `conjuros.lanzar`)."""
    return [
        _ToolConjurosListar(
            gestor,
            registro_eventos,
            gestor_combate=gestor_combate,
            transiciones=transiciones,
            ruta_compendio=ruta_compendio,
        ),
        _ToolConjurosLanzar(
            gestor,
            registro_eventos,
            gestor_combate=gestor_combate,
            transiciones=transiciones,
            ruta_compendio=ruta_compendio,
        ),
    ]
