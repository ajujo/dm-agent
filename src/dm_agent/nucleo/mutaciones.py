"""Cableado de las mutaciones de estado a `GestorTransiciones` (R0-03).

Las herramientas de F3–F5 escribian asi:

    self.gestor.guardar_ficha(campaña_id, actualizada)      # 1. estado
    self.eventos.registrar(campaña_id, crear_evento(...))   # 2. auditoría

Dos escrituras seguidas: si el proceso cae entre ellas, el estado cambio y la
auditoria no lo sabe —o se registro un `daño_aplicado` de una ficha que sigue con
el HP viejo. `GestorTransiciones` (`estado/transicion.py`) es el conmutador que
convierte eso en una operacion conmutable con pendiente; este modulo es **la unica
forma** en que las tools lo invocan, y centraliza la politica para que las seis
bases de herramientas distintas (`ficha`, `hp_xp`, `inventario`, `condiciones`,
`entidades`, `combate`) no implementen cada una su propia version.

Por que el conmutador es opcional
---------------------------------
`transiciones=None` es un estado soportado, no un error: decenas de fixtures
construyen `GestorEstado` y tools sueltas sin levantar un bucle, y escribir una
campaña no puede depender de que exista un conmutador. Sin conmutador se aplica el
mismo contrato (escribir el estado, appender con dedupe por `id`, en ese orden)
pero sin `transicion_pendiente.json`.

Que se pierde exactamente al no cablearlo, para no confundirlo con «no pasa nada»:
se pierde el **pendiente**, y con el la capacidad de recuperarse de una caida entre
los dos pasos. La coherencia en condiciones normales es identica. Por eso el camino
directo no avisa ni se queja: avisar en cada escritura de una fixture seria ruido,
y callar en produccion seria mentira. Quien decide si hay conmutador es quien
construye el objeto (`nucleo/bucle.py` cablea; un test no), no cada llamada.

Por que vive en `nucleo/` y no en `herramientas/`
------------------------------------------------
Porque lo consumen las dos mitades del sistema: `herramientas/*` (las tools) y
`nucleo/bucle.py` (el bucle, que construye el conmutador y lo reparte). Si viviera
en `herramientas/`, el cableado de estado del bucle dependeria de `herramientas/`;
asi el flujo va en un solo sentido y `bucle.py` es el unico sitio que decide si hay
conmutador.

Un detalle del camino con conmutador que no es evidente: los `id` de evento se fijan
**antes** de escribir el estado (los construye la tool, antes de llamar aqui), no al
apendar. `guardar_combate` huella el candidato y guarda los eventos dentro del
pendiente; si el `id` se generara despues, cada reintento tras un append interrumpido
escribiria un `id` nuevo, el dedupe por `id` no lo reconoceria y `eventos.jsonl`
acumularia el mismo hecho dos veces (I-5).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, cast

from dm_agent.esquemas.aventura import Aventura, AventuraEstado
from dm_agent.esquemas.combate import CombateNarrativo
from dm_agent.esquemas.entidades import EntidadBase
from dm_agent.esquemas.evento import Evento
from dm_agent.esquemas.ficha import Ficha
from dm_agent.estado.combate import GestorCombateNarrativo
from dm_agent.estado.entidades import proyector_de_entidades
from dm_agent.estado.eventos import RegistroEventosEstado
from dm_agent.estado.gestor import GestorEstado
from dm_agent.estado.transicion import (
    _RUTA_REL_ENTIDAD,
    METODO_DE_ENTIDAD,
    GestorTransiciones,
    GuardarEntidad,
    TransicionInterrumpida,
)
from dm_agent.memoria.entidades import GestorEntidadesNarrativas

__all__ = [
    "AdaptadorTransicion",
    "MutadorAventura",
    "MutadorCombate",
    "MutadorEntidad",
    "MutadorFicha",
    "SinConmutadorDeTransicion",
    "SinRegistroDeEventos",
    "guardar_ficha_sin_conmutador",
    "transiciones_de_bucle",
]


def _sin_log_mensaje(sustantivo: str, objeto_id: str, campaña_id: str) -> str:
    """Un solo mensaje para los sitios que detectan la misma falta de log.

    El sustantivo es "la ficha", "el combate", "la entidad" o "el evento": lo que
    cambia entre los sitios es a que mutacion se le niega auditorio, no la razon.
    Reescribir el parrafo en cada `raise` es lo que produce cuatro textos que dicen
    casi lo mismo y se van separando sin que nadie decida separarlos.
    """
    return (
        f"no se puede mutar {sustantivo} {objeto_id!r} de la campana {campaña_id!r}: "
        "no hay registro de eventos donde registrar el hecho. Escribir el estado sin "
        "evento violaria I-2 (toda mutacion de estado se audita); usa "
        "`GestorTransiciones` si hay log, o el escritor directo de `GestorEstado` "
        "para preparar escenario sin auditar."
    )


class SinRegistroDeEventos(TransicionInterrumpida):
    """Hay mutación de estado pero no hay dónde registrar su hecho.

    Deriva de `TransicionInterrumpida` porque llega al llamador exactamente igual:
    tool-error (`ok=False`) con cero escrituras, nunca crash. La diferencia es de
    lectura: "sin conmutador" es una condicion normal del adaptador, "sin log" es una
    configuracion incompleta, y confundir las dos es lo que permitio escribir fichas
    sin auditar.
    """


class SinConmutadorDeTransicion(TransicionInterrumpida):
    """La familia de aventura no tiene camino directo: sin conmutador no hay escritura.

    Hermana exacta de `SinRegistroDeEventos` (mismo modulo, mismo padre): ambas son
    subtipos de `TransicionInterrumpida` y ambas las lanza el adaptador antes de tocar
    disco, como tool-error (`ok=False`) con cero escrituras. La diferencia es la cosa que
    falta: ahi no hay donde registrar el hecho; aqui no existe ningun camino por el que la
    aventura pueda escribirse sin pendiente, porque el unico escritor de
    `aventuras/<aid>/meta.json` esta fuera de `AUTORIZADOS_A_ESCRIBIR` para `nucleo/`
    y `herramientas/`. El gate que la lanza (`MutadorAventura._gate_conmutador`) es
    adicional al heredado: una tool puede tener registro de eventos y no tener conmutador,
    y en ese hueco `_directo_ficha` tiene camino mientras la aventura no lo tiene.
    """


#: La `ruta_rel` que el conmutador huella por tipo de entidad. Se reutiliza su propia
#: tabla (`_RUTA_REL_ENTIDAD`) en vez de recomponer el camino: la clave es la de
#: dominio (`pnj`), el valor ya incluye su prefijo `entidades/`, y el nombre del
#: método del gestor (`guardar_pnj`) está en `METODO_DE_ENTIDAD`, que es la tabla del
#: dueño del fichero. Ninguna de las dos cadenas se escribe a mano aqui, así que el
#: adaptador no puede declarar un fichero distinto del que el conmutador acepta.
RUTA_ENTIDAD: dict[GuardarEntidad, str] = dict(_RUTA_REL_ENTIDAD)


def guardar_ficha_sin_conmutador(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado | None,
    campaña_id: str,
    ficha: Ficha,
    eventos: Sequence[Evento],
) -> Ficha:
    """El camino directo de una mutación de ficha: escribir estado y apendar sus hechos.

    Vive como funcion de modulo, y no como metodo privado de una tool, por dos
    motivos:

    1. **Un solo punto de escritura.** Doce herramientas necesitaban el mismo
       "escribe la ficha y apenda con dedupe por `id`". Copiado en cada una, la
       politica de I-2 (y su dedupe) divergiria entre tools sin que nadie lo note;
       centralizado, `tests/test_auditoria_rutas_mutacion.py` puede exigir que
       ninguna tool de `herramientas/**` escriba `fichas/*.json` por su cuenta. Con
       el metodo en la tool, esa regla no tiene a quien mirar.
    2. **Es el camino directo del adaptador**, no un atajo. Llama a
       `GestorEstado.guardar_ficha` (con su snapshot pre-sobrescritura) y despues
       apenda con el mismo dedupe por `id` que aplica la reparacion, que es
       exactamente lo que hacian estas tools antes de R0-03.

    Sin `registro_eventos` **no escribe**: levanta `SinRegistroDeEventos` antes de
    tocar disco. Ahi es donde R0-03 cierra de verdad, y no por rigor decorativo: la
    version inicial de este primitivo escribia la ficha y ningun hecho cuando el
    llamador no traia log, con lo que I-2 —la invariante que todo el ticket viene a
    asegurar— quedaba abierta detras del allowlist de la auditoria. El allowlist
    autoriza un modulo, no una condicion, así que un `grep` nunca habria visto ese
    agujero; solo lo ve quien pregunta que pasa cuando no hay donde escribir.

    El coste es real y hay que decirlo: deja de funcionar la fixture que monta
    escenario con una tool mutante y sin `RegistroEventosEstado`. Esa fixture estaba
    comprobando una escritura que en produccion no ocurre asi, y `GestorEstado` ya
    tiene via sin eventos para montar escenario (`transiciones.guardar_estado`, o
    `escribir_ficha_por_texto`), que es la que hay que usar para preparar y reservar
    la tool para lo que mide.

    Es el unico sitio fuera de `estado/transicion.py` autorizado a escribir un
    estado autoritativo, y por eso `ALLOWLIST_ESCRITORES` lo cubre bajo
    `nucleo/mutaciones.py`.
    """
    if registro_eventos is None:
        raise SinRegistroDeEventos(_sin_log_mensaje("la ficha", ficha.id, campaña_id))
    # `GestorEstado.guardar_ficha`: la superficie publica del dueño del fichero
    # (snapshot pre-sobrescritura, `crear_campaña_si_no_existe`, y delegacion en el
    # conmutador si alguien lo cableo en el gestor). **Una** escritura.
    #
    # La nota esta aqui porque el error se cometio y hay que poder leer por que estaba
    # mal. La version anterior llamaba **ademas** a `escribir_ficha_por_texto`, con el
    # argumento de que un spy puesto en `guardar_ficha` tenia que seguir viendo la
    # escritura. Falso: `guardar_ficha` termina en `escribir_ficha_por_texto`, así que
    # el spy ya la veia y la segunda linea escribia el mismo fichero dos veces. Con
    # `snapshots=True` eso corrompia el respaldo de `AGENTS.md` §16 —el segundo
    # snapshot se tomaba del fichero recien sobrescrito, así que el "backup" mas
    # reciente contenia el estado POST-mutacion y restaurarlo desacia la mutacion—, y
    # costaba dos escrituras atomicas y dos `fsync` por mutacion.
    #
    # La reentrancia de elegir el metodo publico esta acotada: esta via solo se
    # alcanza con `transiciones=None`, y `nucleo/bucle.py` pasa el mismo conmutador al
    # adaptador y al gestor, así que en produccion nunca hay un gestor cableado y un
    # adaptador descableado a la vez.
    gestor.guardar_ficha(campaña_id, ficha)
    for evento in eventos:
        # Un unico `afirmar_evento` para las tres vias del adaptador (ficha, combate,
        # entidad). Antes la via de ficha usaba `_apendar`, que deduplica con
        # `contiene_id` y continua en silencio, mientras el primitivo usaba
        # `afirmar_evento`, que levanta `EventoDivergente`: dos politicas de auditoria
        # en el mismo modulo, una de las cuales perdia un evento sin avisar.
        RegistroEventosEstado.afirmar_evento(registro_eventos, campaña_id, evento)
    return gestor.cargar_ficha(campaña_id, ficha.id)


class AdaptadorTransicion:
    """Cómo escribe una tool: con conmutador si lo hay, con su writer si no.

    Tres operaciones, una por tipo de estado autoritativo (`Ficha`,
    `CombateNarrativo`, entidad narrativa) más el evento sin mutación. Cada una
    devuelve lo mismo que devolvía el `guardar`/`registrar` al que sustituye, para
    que los cuerpos de las tools no cambien más que el nombre del método.
    """

    def __init__(
        self,
        gestor: GestorEstado | GestorCombateNarrativo,
        registro_eventos: RegistroEventosEstado | None,
        *,
        combate_gestor: GestorCombateNarrativo | None = None,
        entidades_gestor: GestorEntidadesNarrativas | None = None,
        transiciones: GestorTransiciones | None = None,
    ) -> None:
        """Primer argumento: el gestor de **fichas**, y `combate_gestor` el de combates.

        Aceptado como union y no tipado solo `GestorEstado` porque once de las doce
        tools de combate no tienen `GestorEstado` que pasar: su unico gestor es el de
        `combates/*.json`. El parametro no se usa en ese caso (el camino directo de una
        mutacion de combate escribe por `combate_gestor`), y `MutadorCombate` lo
        declara en su propio `__init__` con la union para que el error de pasar el
        gestor equivocado se vea donde se comete, no dentro de `_directo_ficha`.
        `registro_eventos` es opcional porque `registrar_evento` y las vias directas
        lo toleran; el conmutador, en cambio, lo exige siempre.
        """
        self.gestor = gestor
        self.registro_eventos = registro_eventos
        self._combate_gestor = combate_gestor
        self._entidades_gestor = entidades_gestor
        self._transiciones = transiciones

    # -- gate de I-2 ------------------------------------------------------------

    def _gate_log(self, sustantivo: str, objeto_id: str, campaña_id: str) -> None:
        """Sin `RegistroEventosEstado` no hay mutacion que comitar.

        Un solo `raise` para los tres metodos publicos del adaptador y para
        `registrar_evento`. No es pulcritud: con el mensaje copiado en cada sitio,
        anadir un cuarto tipo de estado significaba escribir un quinto parrafo, y los
        cuatro que habia ya habian empezado a divergir (dos terminaban en "(I-2)", el
        de la ficha no).

        El gate vive en el adaptador y no en los `_directo_*` porque en el camino de
        entidades es demasiado tarde: el escritor interno de
        `GestorEntidadesNarrativas` escribe el fichero antes de que nadie mire el log.
        """
        if self.registro_eventos is not None:
            return
        raise SinRegistroDeEventos(_sin_log_mensaje(sustantivo, objeto_id, campaña_id))

    # -- resolución del conmutador --------------------------------------------

    @property
    def transiciones(self) -> GestorTransiciones | None:
        """Conmutador en uso, o `None` si no hay ninguno (camino directo).

        NO se construye uno cuando el llamador no pasó ninguno. Las dos reasons:

        * `GestorTransiciones` exige un `RegistroEventosEstado`, y el adaptador puede
          tenerlo a `None` (una fixture que levanta herramientas sueltas). Crear un
          registro propio para la misma raiz sería abrir un segundo `eventos.jsonl`
          sobre la campana, con hechos cayendo a un fichero que `reparar` no lee.
        * Un conmutador improvisado por el adaptador escribiría
          `transicion_pendiente.json` en rutas que nadie espera: quien decide si hay
          transición es quien cablea el bucle, no cada llamada.

        Sin conmutador se aplica el mismo contrato (escribir estado, appender con
        dedupe por `id`, en ese orden) pero sin pendiente: se pierde la recuperación
        ante caida entre los dos pasos, no la coherencia en condiciones normales.

        Lo que el llamador tiene que saber: `transiciones is None` es tambien la
        senal de que el evento se escribe **sin pendiente**, y hay tools
        (`condiciones.*`) que eligen su propia ruta de escritura segun eso. Por eso el
        conmutador jamas se fabrica aqui en silencio: si lo fuera, esas tools
        creeriaan estar en el camino cableado y escribirian por el suyo, dejando dos
        escrituras del mismo fichero en la misma llamada.
        """
        return self._transiciones

    @property
    def usa_conmutador(self) -> bool:
        return self.transiciones is not None

    # -- estados --------------------------------------------------------------

    def guardar_ficha(
        self,
        campaña_id: str,
        ficha: Ficha,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Ficha:
        """Comita una ficha y sus eventos; devuelve la ficha persistida."""
        lista = list(eventos)
        # Se comprueba el log **antes** de elegir via, no dentro del camino directo:
        # el conmutador exige su registro en el constructor, así que la unica via que
        # puede llegar a escribir sin donde auditar es la directa. Fallar aqui es
        # cero escrituras; fallar dentro de `_directo_ficha` seria igual, pero el
        # mensaje diria "no hay registro" en un sitio donde quien lee no espera
        # encontrar la decision.
        if self.transiciones is None:
            self._gate_log("la ficha", ficha.id, campaña_id)
        transicion = self.transiciones
        if transicion is not None:
            guardada = transicion.guardar_ficha(campaña_id, ficha, lista, tool=tool)
        else:
            guardada = self._directo_ficha(campaña_id, ficha, lista)
        self._proyectar_ficha_md(campaña_id, guardada)
        return guardada

    def _proyectar_ficha_md(self, campaña_id: str, ficha: Ficha) -> None:
        """Regenera la proyección Markdown derivada tras comitear la `Ficha` (R3 W8).

        Dueño ÚNICO de la proyección: todas las tools que mutan una `Ficha`
        (`ficha.*`, `hp_xp.*`, `inventario.*`, `condiciones.*`, `personaje.crear`,
        combate) pasan por este adaptador. La `Ficha` sigue siendo la autoridad; la
        proyección es derivada y regenerable (no forma parte de la huella/evento/COMMIT
        de R0-03).

        Un fallo al proyectar **no** revierte la `Ficha` ya comiteada (queda divergente y
        se puede regenerar con `regenerar_ficha_md`), pero no se silencia: el flujo
        productivo no debe devolver éxito con documentación ausente/desactualizada.
        """
        from dm_agent.personaje.markdown import regenerar_ficha_md

        gestor = cast(GestorEstado, self.gestor)
        regenerar_ficha_md(campaña_id, ficha.id, raiz_storage=gestor.raiz)

    def guardar_combate(
        self,
        campaña_id: str,
        combate: CombateNarrativo,
        eventos: Sequence[Evento],
        *,
        referencia: dict[str, Any] | None = None,
        tool: str | None = None,
    ) -> CombateNarrativo:
        """Comita un combate, su puntero `activo.json` (si procede) y sus eventos."""
        lista = list(eventos)
        # Tambien el combate: doce tools mutantes de `combate.py`, y el mismo gate.
        self._gate_log("el combate", combate.id, campaña_id)
        transicion = self.transiciones
        if transicion is None:
            return self._directo_combate(campaña_id, combate, lista, referencia)
        return transicion.guardar_combate(
            campaña_id, combate, lista, referencia=referencia, tool=tool
        )

    def guardar_entidad(
        self,
        campaña_id: str,
        tipo_entidad: GuardarEntidad,
        entidad: EntidadBase,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> EntidadBase:
        """Comita una entidad narrativa (PNJ, lugar, pista, objetivo, frente).

        `tipo_entidad` es el nombre del método del gestor (`guardar_pnj`, …): es lo que
        el pendiente persiste y lo que usa el conmutador para elegir fichero y esquema.
        El tipo de entidad (`pnj`, `lugar`, …) se deriva de la misma tabla y es lo que
        usa el camino directo. Son dos vocabularios para la misma cosa, y mantenerlos
        unívocos es lo que impide que un `Lugar` acabe escrito en `pistas.json`.

        Devuelve la entidad escrita, que es la misma que devuelve
        `GestorEntidadesNarrativas.guardar_*`: las tools siguen mostrando
        `entidad.model_dump()`.
        """
        lista = list(eventos)
        # Mismo gate que la via de ficha: sin log no hay mutación, y el gate va en el
        # metodo publico para que lo vean también las tools de entidades. Sin esto,
        # `_directo_entidad` escribía `pnj.json` y `_apendar` se saltaba el evento, con
        # `ok=True` devuelto a la LLM.
        self._gate_log("la entidad", entidad.id, campaña_id)
        transicion = self.transiciones
        if transicion is None:
            return self._directo_entidad(campaña_id, tipo_entidad, entidad, lista)
        return transicion.guardar_entidad(
            campaña_id,
            tipo_entidad,
            RUTA_ENTIDAD[tipo_entidad],
            lista,
            entidad,
            tool=tool,
        )

    def registrar_evento(self, campaña_id: str, evento: Evento) -> None:
        """Registra un evento que no muta estado (descanso, ataque fallido).

        Un evento suelto también pasa por el conmutador cuando lo hay: deja pendiente
        y es recuperable por `id`. Sin conmutador se apenda con el mismo dedupe por
        `id`, que es lo que ya hacía la tool antes de R0-03; sin registro de eventos
        no hay dónde escribir el hecho y no se escribe ninguno, porque aquí
        no hay estado que escribir y por tanto ninguna escritura de respaldo que
        conserve el comportamiento anterior: silenciar el evento sería perderlo.
        """
        # Sin conmutador se apenda con el mismo dedupe por `id` que aplica la
        # reparación. `registrar_evento` sustituye a un `self.eventos.registrar(...)`
        # que las tools ya hacían sin transición alguna (un ataque que no impacta, un
        # descanso corto), asi que el camino directo no es un parche: es el
        # comportamiento que hay que conservar. El evento se escribe y se deduplica; lo
        # único que no existe es el pendiente.
        if self.transiciones is None:
            self._apendar(campaña_id, [evento])
            return
        self.transiciones.registrar_evento(campaña_id, evento)

    # -- camino directo (sin conmutador) --------------------------------------

    def _directo_ficha(self, campaña_id: str, ficha: Ficha, eventos: Sequence[Evento]) -> Ficha:
        # Angostado aqui y no en el constructor: la base admite el gestor de combates
        # porque las once tools que solo mutan combates no tienen otro que pasar, pero
        # **esta** via escribe `fichas/*.json` y necesita a su dueno. Tipar el
        # constructor como `GestorEstado` habria obligado a esas once tools a inventar
        # un gestor que jamas usa, lo cual es peor que un cast en el unico punto de
        # uso real.
        gestor = cast(GestorEstado, self.gestor)
        return guardar_ficha_sin_conmutador(
            gestor, self.registro_eventos, campaña_id, ficha, eventos
        )

    def _directo_combate(
        self,
        campaña_id: str,
        combate: CombateNarrativo,
        eventos: Sequence[Evento],
        referencia: dict[str, Any] | None,
    ) -> CombateNarrativo:
        gestor = self._gestor_combate()
        gestor.guardar(combate)
        self._referencia_directa(campaña_id, referencia, gestor)
        self._apendar(campaña_id, eventos)
        return gestor.cargar(campaña_id, combate.id)

    def _directo_entidad(
        self,
        campaña_id: str,
        tipo_entidad: GuardarEntidad,
        entidad: EntidadBase,
        eventos: Sequence[Evento],
    ) -> EntidadBase:
        # Se escribe por el escritor del gestor (mismo metodo, mismos argumentos y
        # mismo valor devuelto que el `getattr` que sustituye) y se appenda despues: el
        # orden es el del conmutador, estado primero y auditoria despues, para que el
        # camino sin transicion no sea un camino con el log por delante.
        guardada = proyector_de_entidades(
            self._gestor_entidades(),
            METODO_DE_ENTIDAD[tipo_entidad],
            entidad,
            campaña_id,
        )
        self._apendar(campaña_id, eventos)
        return guardada

    def _referencia_directa(
        self,
        campaña_id: str,
        referencia: dict[str, Any] | None,
        gestor: GestorCombateNarrativo,
    ) -> None:
        """Puntero `activo.json` en el camino directo, con las mismas condiciones.

        `limpiar` sigue condicionada a que el activo **sea** este combate: sin esa
        condición una transición abortada borraría el combate activo de otra, y el
        comportamiento tiene que ser idéntico al del conmutador (`_escribir_referencia`).
        """
        if not referencia:
            return
        # `referencia` llega del codigo de la tool, no de disco, asi que sus claves se
        # validan aqui en vez de `get` y rezar: un `marcar` sin `combate_id` escribirla
        # `null` y dejaria la campana con un puntero que no apunta a ningun combate.
        if not referencia:
            return
        accion = referencia.get("accion")
        combate_id = referencia.get("combate_id")
        if accion == "marcar":
            if not isinstance(combate_id, str):
                raise TransicionInterrumpida("'marcar' requiere un 'combate_id' de texto")
            gestor.marcar_activo_por_id(campaña_id, combate_id)
            return
        if accion == "limpiar":
            if not isinstance(combate_id, str):
                raise TransicionInterrumpida("'limpiar' requiere un 'combate_id' de texto")
            if gestor.combate_activo_id(campaña_id) == combate_id:
                gestor.limpiar_activo(campaña_id)
            return
        raise TransicionInterrumpida(f"acción de referencia desconocida: {accion!r}")

    def _apendar(self, campaña_id: str, eventos: Sequence[Evento]) -> None:
        """Apenda los hechos con la unica politica de dedupe que tiene el modulo.

        Delega en `afirmar_evento`, la misma primitiva que usan el camino directo de la
        ficha y la reparacion del conmutador. Antes deduplicaba con `contiene_id` +
        `continue`, que es una politica distinta y peor: un `id` que ya existe en el log
        con **otro** payload se saltaba en silencio, así que un retry con el evento mal
        reconstruido dejaba el hecho viejo mandando sobre el estado nuevo.
        `afirmar_evento` hace lo que se queria decir y ademas denuncia la divergencia
        (`EventoDivergente`) en lugar de tragarsela.

        Sin `registro_eventos` no hay donde escribir, y ahora eso es un error en lugar
        de un `return`: la unica via que llegaba aqui sin log era el camino directo de
        la ficha, que ya rechaza escribir antes de tocar disco
        (`SinRegistroDeEventos`). Las otras dos llamadas (combate y entidad) no pueden
        alcanzar el caso: sus constructores reciben el registro del cableado.
        """
        if self.registro_eventos is None:
            # No hay sustantivo que nombrar: `_apendar` sabe la campana, no que objeto
            # se mutó. Es el ultimo gate del modulo, el que pilla lo que un llamador
            # nuevo se olvide de comprobar antes de escribir.
            raise SinRegistroDeEventos(
                f"no hay registro de eventos para auditar la mutación de la campana "
                f"{campaña_id!r}; el camino directo no escribe estado sin hechos"
            )
        for evento in eventos:
            RegistroEventosEstado.afirmar_evento(self.registro_eventos, campaña_id, evento)

    def _gestor_combate(self) -> GestorCombateNarrativo:
        if self._combate_gestor is None:
            raise TransicionInterrumpida(
                "el camino directo de combate necesita el GestorCombateNarrativo "
                "en el adaptador (cableado del bucle)"
            )
        return self._combate_gestor

    def _gestor_entidades(self) -> GestorEntidadesNarrativas:
        if self._entidades_gestor is None:
            raise TransicionInterrumpida(
                "el camino directo de entidades necesita el GestorEntidadesNarrativas "
                "en el adaptador (cableado del bucle)"
            )
        return self._entidades_gestor


class MutadorFicha(AdaptadorTransicion):
    """Adaptador de las tools que mutan una `Ficha`.

    Reduce la llamada a lo que la tool sabe de sí misma: la ficha y sus eventos.
    El `tool=` del pendiente se rellena con el nombre de la herramienta que invoca
    (`self.nombre` de la tool), porque el conmutador no puede saber qué herramienta
    escribió: un pendiente que diga `ficha.guardar` tras un `hp_xp.aplicar_daño` no
    está diciendo qué pasó.

    `registrar` es la vía de la tool que **no** muta estado (un descanso corto, un
    ataque fallido): sigue yendo por el conmutador, porque un evento suelto también
    deja pendiente y es recuperable por `id`.
    """

    def ficha(
        self,
        campaña_id: str,
        ficha: Ficha,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Ficha:
        # El gate se delega en `guardar_ficha`, no se repite aqui. `MutadorFicha.ficha`
        # es un alias de una linea sobre el metodo de la base, y un gate duplicado en el
        # alias seria un cuarto sitio que mantener alineado con los otros tres.
        self._gate_log("la ficha", ficha.id, campaña_id)
        return self.guardar_ficha(campaña_id, ficha, eventos, tool=tool)

    def registrar(self, campaña_id: str, evento: Evento) -> None:
        self.registrar_evento(campaña_id, evento)


class MutadorCombate(AdaptadorTransicion):
    """Adaptador de las tools que mutan un `CombateNarrativo`.

    La referencia (`activo.json`) es un argumento explícito y no un efecto lateral:
    `{"accion": "marcar"|"limpiar", "combate_id": ...}`. Es parte de lo que la tool
    decide (`iniciar_combate` marca, `terminar` limpia), y el conmutador la aplica
    antes de appendar y la replaya condicionado en la reparación. Omitirla significa
    «esta mutación no toca el puntero», no «limpiarlo».

    No redefine `__init__`: la base ya acepta que el primer argumento sea el gestor de
    `combates/*.json`, que es el unico que tienen once de las doce tools de la familia.
    Se lo pasa igual a `MutadorCombate` por simetría con `MutadorFicha`; que aqui no se
    use está documentado en `_directo_combate`.
    """

    def combate(
        self,
        campaña_id: str,
        combate: CombateNarrativo,
        eventos: Sequence[Evento],
        *,
        referencia: dict[str, Any] | None = None,
        tool: str | None = None,
    ) -> CombateNarrativo:
        return self.guardar_combate(campaña_id, combate, eventos, referencia=referencia, tool=tool)


class MutadorEntidad(AdaptadorTransicion):
    """Adaptador de las tools que mutan una entidad narrativa.

    El `tipo_entidad` es el nombre del método del gestor (`guardar_pnj`, …) y
    coincide con el `_metodo_guardar` que ya declaraba la tool, así que el cambio
    en la tool es solo de dónde escribe, no de qué escribe.
    """

    def entidad(
        self,
        campaña_id: str,
        tipo_entidad: GuardarEntidad,
        entidad: EntidadBase,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> EntidadBase:
        return self.guardar_entidad(campaña_id, tipo_entidad, entidad, eventos, tool=tool)


class MutadorAventura(AdaptadorTransicion):
    """Adaptador de las tools que crean o conmutan una `Aventura`.

    A diferencia de las otras tres familias, este adaptador NO tiene camino directo:
    el unico escritor de `aventuras/<aid>/meta.json` es
    `GestorEstado.escribir_meta_aventura_por_texto`, y llamarlo desde `nucleo/` no esta
    en `AUTORIZADOS_A_ESCRIBIR`. Sin conmutador no hay escritura posible, y eso se
    comprueba aqui, en el unico sitio que todas las rutas de la familia atraviesan:
    el gate corre antes de delegar, nunca dentro de una via de escritura.

    No redefine `__init__`: la base ya acepta `gestor`, `registro_eventos` y
    `transiciones` (keyword-only), y fabricar un conmutador en silencio esta prohibido
    por la property `transiciones`. La firma de `aventura()` no admite un `Aventura` del
    llamador (espejo de `cambiar_estado_aventura`, ADR-0009 D-1): asi es imposible llegar
    a un estado escribiendo un modelo entero. Tanto esta clase como
    `SinConmutadorDeTransicion` entran en `__all__`: son la superficie publica que
    `herramientas/aventura.py` consume desde el paso siguiente.
    """

    def _gate_conmutador(self, sustantivo: str, objeto_id: str, campaña_id: str) -> None:
        """Sin conmutador no hay mutacion de aventura: cero escrituras.

        Adicional al `_gate_log` heredado (que mira `registro_eventos`) y no lo
        sustituye: el gate de la base deja pasar una fixture con log pero sin cablear, que es
        exactamente el caso donde la aventura no tiene camino directo. Un solo `raise` para
        las tres vias del adaptador, como el de la base.
        """
        if self.transiciones is not None:
            return
        raise SinConmutadorDeTransicion(
            f"no se puede mutar {sustantivo} {objeto_id!r} de la campana {campaña_id!r}: "
            "no hay conmutador de transiciones cableado, y la aventura no tiene camino "
            "directo (su escritor crudo no es alcanzable desde nucleo/ ni herramientas/). "
            "Cero escrituras; cablea `GestorTransiciones` en el bucle."
        )

    def aventura(
        self,
        campaña_id: str,
        aventura_id: str,
        estado_nuevo: AventuraEstado,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Aventura:
        """Conmuta el `estado` de una aventura; delega íntegra en el conmutador.

        No construye un `Aventura`, no hace `model_copy` y no toca `GestorEstado`: la
        unicidad, la guarda de arista y el ≥1 evento los decide
        `GestorTransiciones.cambiar_estado_aventura`, que es la unica autoridad del ciclo.
        Devuelve la aventura releida por el conmutador (mismo tipo que
        `cambiar_estado_aventura`), así que la anotacion de retorno es la firma
        canónica del SPEC §5.1; lo que queda fuera de esta firma es un `Aventura`
        inyectado por el llamador, y eso lo pinan los parámetros, no el retorno.
        """
        self._gate_conmutador("la aventura", aventura_id, campaña_id)
        # El gate ya acoto a `transiciones is not None`; en la familia de aventura
        # ese es el unico camino (no hay `_directo_aventura`), así que tras el gate
        # el local no puede ser `None`: se estrecha con `cast`, el mismo idiom que
        # usa `_directo_ficha` para el gestor.
        transicion = cast(GestorTransiciones, self.transiciones)
        return transicion.cambiar_estado_aventura(
            campaña_id, aventura_id, estado_nuevo, eventos, tool=tool
        )

    def crear(
        self,
        aventura: Aventura,
        eventos: Sequence[Evento],
        *,
        tool: str | None = None,
    ) -> Aventura:
        """Crea una aventura por transición; delega íntegra en el conmutador."""
        self._gate_conmutador("la aventura", aventura.id, aventura.campaña_id)
        # Mismo estrechamiento que `aventura`: tras el gate no hay otro camino.
        transicion = cast(GestorTransiciones, self.transiciones)
        return transicion.guardar_aventura(aventura, eventos, tool=tool)

    def registrar(self, campaña_id: str, evento: Evento) -> None:
        """La vía del evento sin mutación, espejo de `MutadorFicha.registrar`.

        Un evento suelto no muta la aventura, asi que el gate de conmutador no lo
        corta: sigue yendo por el conmutador cuando lo hay (deja pendiente y es recuperable
        por `id`) y se apenda directo si no, con el mismo dedupe que la base.
        """
        self.registrar_evento(campaña_id, evento)


def transiciones_de_bucle(
    gestor: GestorEstado,
    registro_eventos: RegistroEventosEstado,
    *,
    combate_gestor: GestorCombateNarrativo | None = None,
    entidades_gestor: GestorEntidadesNarrativas | None = None,
) -> GestorTransiciones:
    """Conmutador de una campaña, cableado como escritor autorizado del gestor.

    Llamado una vez por sesión (`nucleo/bucle.py`). Devuelve el **mismo** objeto
    que después resuelven los adaptadores de las tools: si se crearan dos, dos
    instancias compartirían ruta de pendiente pero no su estado interno, y el paso
    0 no vería el pendiente que abrió la otra.
    """
    transiciones = GestorTransiciones(
        gestor,
        registro_eventos,
        combate_gestor=combate_gestor,
        entidades_gestor=entidades_gestor,
    )
    gestor.cablear(transiciones)
    return transiciones
