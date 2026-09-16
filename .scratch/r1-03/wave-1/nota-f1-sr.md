# Wave 1 — disposition del hallazgo F1 del spec-reviewer

Hallazgo (SR, lectura de código, sin ejecución): "regla 5 del plan — T-A-11 no abre con aserto
de montaje; su primera asercion es la igualdad de vocabulario".

Disposition: **not applicable / no se aplica fix**.

Motivo (anclado, no opinión):
- La regla 5 del plan dice literalmente: "Cada negro abre con aserto de montaje (C-12 heredado de
  C-16). Un negro que colapsa a `assert True` no cuenta como refutación." Su funcion es impedir
  refutaciones vacias, y el SPEC §14 C-12 la ancla a un unico experimento concreto: "rojo
  demostrado en el plan: desmontar el `tmp_path` del banco -> `AssertionError` **sobre el
  montaje**". O sea: el aserto de montaje existe donde hay montaje de disco que desmontar.
- T-A-11 no monta disco: son dos llamadas a dos funciones puras de `esquemas/`. No hay
  `tmp_path`, ni fixtures, ni estado que pueda colapsar a `assert True`. El primer aserto de
  T-A-11 (`tipos_producidos == {TIPO_..., TIPO_...}`) es un `==` de conjuntos que **falla** si
  aparece un tercer tipo o si un constructor cambia de tipo, asi que no es una refutacion
  colapsada: es exactamente lo que T-A-11 pide ("vocabulario por derivacion").
- Anadir `assert isinstance(creada, Evento)` al principio de T-A-11 para cumplir la letra de la
  regla seria un aserto que no puede fallar (el constructor tiene return typeado a `Evento` y
  pasa por `crear_evento`, que construye un `Evento`). AGENTS.md §15 prohibe "crear archivos
  vacios decorativos" y la politica de tests del repo no admite asertos decorativos.

T-A-20 si lleva sus asertos de tipo (`isinstance(creada, Evento)` / `isinstance(cambio, Evento)`)
delante de los asertos de `id`, y ahi tienen dientes: son la unica guarda de que el constructor
devuelva el `Evento` de pydantic y no el dataclass homonimo de `nucleo.eventos`.

El resto del SR: 16/16-clausulas-MET + F1; diff limitado a las tres rutas del task; cero
modificaciones en `estado/`, `nucleo/`, `herramientas/`, `scripts/`, `skills/`, `storage/`, y
cero ediciones en los dos bancos de auditoria (I-A-8 / regla 8).

Verificacion del orquestador antes de aceptar la wave (ejecutada, no delegada):
- `git show --stat HEAD` -> exactamente 3 ficheros, +173/-2.
- `git status --porcelain --untracked-files=no` -> vacio tras el commit.
- `find storage -type f -exec sha256sum {} \;` identica a la huella pre-wave (49 lineas, `diff`
  rc=0) -> C-8 intacto tras W1.
- `python scripts/check_linea_base.py` -> rc=0 sin re-anclar (I-A-7).
- `grep -rn "aventura_activa_id" src/` -> 0 ocurrencias.
- lectura del diff de `esquemas/aventura.py`: `datos` hard-coded de dos claves; `actor=_ACTOR_DM`
  sin parametrizar; `objetivo=aventura_id` (el id no entra en `datos`); `tool=tool`;
  valores por `str()` (regla 10); construccion via `crear_evento`; import
  `dm_agent.esquemas.evento` -> sin ciclo (evento.py no importa aventura.py).
