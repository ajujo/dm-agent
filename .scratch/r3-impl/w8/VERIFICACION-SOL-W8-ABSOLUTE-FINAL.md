# VERIFICACION-SOL-W8-ABSOLUTE-FINAL — Cierre final absoluto (F1+F2+F3 + camino durable)

- **Rol:** reviewer adversarial de cierre absoluto · **Modelo:** GPT-5.6 Sol (thinking high) · contexto fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit.
- **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.
- **Históricos preservados:** `VERIFICACION-SOL-W8.md` (13:57), `VERIFICACION-SOL-W8-CLOSURE.md` (14:51), `VERIFICACION-SOL-W8-FINAL-CLOSURE.md` (18:34). Sin ediciones retroactivas.

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| HEAD == BASE | ✅ |
| branch / staged | `r3-w8` / 0 ✅ |
| import | `.../dm-agent-r3-w8/src/dm_agent/__init__.py` ✅ |
| diff producto vs base | `nucleo/arranque.py`, `nucleo/mutaciones.py`, `nucleo/turno_durable.py`, nuevo `personaje/markdown.py` (+ tests) |
| W9 | no implementado |

## 1 — Modelo final de propietarios (corrige el modelo antiguo)

`AdaptadorTransicion.guardar_ficha` **NO** es universal. El modelo real:

| Seam | Owner | Cobertura |
|---|---|---|
| A — directo/no durable | `AdaptadorTransicion.guardar_ficha` → `_proyectar_ficha_md` | tools por registro/`/tool`/adaptador |
| B — arranque/reinicio | `arranque.reparar_proyeccion` → `reparar_proyecciones_ficha` | startup + recovery de `U` |
| C — turno durable en vivo | `TurnoDurable._commit` → `_proyectar_ficha_live` → `reparar_proyecciones_ficha` | **APPLY de dominio durable** (HP/inventario/ficha/crear) + recovery R0-03 en vivo |

La evidencia ya no sobreafirma: `CORRECCION-W8-F3.md` documenta el bypass durable.

## 2 — Grafo completo de escritura de `Ficha` (0 caminos sin cubrir)

| Writer / camino | Persistencia autoritativa | ¿Adapter? | ¿Coordinador/R0-03? | Seam |
|---|---|---|---|---|
| `MutadorFicha.ficha` (ficha/hp_xp/inventario/condiciones/combate/personaje) | `AdaptadorTransicion.guardar_ficha` | sí | vía `transicion.guardar_ficha` o `_directo_ficha` | A |
| `_directo_ficha` → `guardar_ficha_sin_conmutador` | `GestorEstado.guardar_ficha` | sí (el adapter lo llama) | no | A |
| **APPLY durable** `coordinador._ejecutar_transicion_dominio` | `GestorTransiciones.guardar_ficha` | **no** | sí | **C** |
| R0-03 `reparar` (arranque/reinicio) | `GestorTransiciones.reparar` | no | sí | **B** |
| R0-03 `reparar` (COMMIT en vivo) | `CoordinadorUnidad.reparar_r0_03` | no | sí | **C** |
| `bootstrap_clase_a` / `recuperar_bootstrap_clase_a` | `commit_unidad` (M, no `Ficha`) | — | sí | B (bucle `reparar_proyeccion`) |
| `reconciliacion.reconciliar_unidad_existente` | `commit_unidad` | — | sí | sin llamante productivo |
| `guardar_ficha_sin_conmutador` directo en `condiciones._persistir`/`inventario._persistir` | `GestorEstado.guardar_ficha` | no | no | **solo `_conmutador is None`** (tests; NK4.8 cablea siempre) |
| `escribir_ficha_por_texto` | interno de `gestor`/`transicion` | — | — | cubierto por su llamante |

**0 caminos productivos sin cobertura.** Seam muerto `arrancar()` confirmado sin llamantes.

## 3 — Verificación productiva real (`SesionInteractiva`/`TurnoDurable`)

| Caso | Resultado |
|---|---|
| **Turno durable limpio HP** (`hp_xp.aplicar_daño`, 12→7) | MD `7/20` == render(Ficha fresca); divergencia `False`; test permanente |
| **Turno durable limpio inventario** (`inventario.añadir`) | MD contiene `Antorcha`; byte-eq; divergencia `False` |
| **Turno durable limpio `personaje.crear`** | nueva Ficha `kaelen` + MD byte-eq; divergencia `False` |
| Adapter/directo (F1) | refresca (tests F1 verdes) |
| Startup/reinicio (F2) | MD current |
| Live recovery R0-03 en vivo | MD current |
| Segunda operación normal | sana; 0 pending; 0 eventos extra |
| Segundo commit sin pending | idempotente (0 cambios autoritativos por Markdown) |

## 4 — Timing, autoridad y fallo

| Punto | Veredicto |
|---|---|
| Orden en `_commit` | `reparar_r0_03` → `_proyectar_ficha_live` → `commit_unidad` |
| `Ficha` autoritativa antes de proyectar | **SÍ**: el APPLY durable ya escribió estado+evento por R0-03 (y `reparar_r0_03` cierra cualquier pendiente) |
| Candidato no confirmado proyectado | NO (se carga la `Ficha` de disco) |
| Fallo de `commit_unidad` tras proyectar | SOUND: el efecto de dominio APPLIED es autoritativo; R0-03 no revierte |
| Pendiente ilegible | `reparar_r0_03` falla antes de proyectar ⇒ 0 `.md` (test) |
| Fallo del writer de proyección | `ErrorTurnoDurable`, surfaced como `[error de unidad recuperable]`; `Ficha` intacta; sin rollback; retry converge a MD current |
| Traducción de error | solo `OSError` de `reparar_proyecciones_ficha`; errores R0-03 propagan antes |
| Fuga del coordinador | `estado/coordinador.py` **no** importa `personaje.markdown` ni `nucleo.arranque`; sin writer Markdown |
| Import edge nuevo | perezoso `nucleo/turno_durable.py` → `personaje/markdown.py`; sin ciclo; mypy verde |

## 5 — Invariantes

R0-03 (`estado/transicion.py`) **sin cambios** (diff vacío). R1 COMMIT sin cambios (no en diff).
`M.personaje_activo_id` única autoridad; Markdown sin autoridad; sin MD→Ficha. 0 eventos generados
por las proyecciones. Aislamiento por campaña (el seam en vivo usa `self.campaña_id`; primitiva
probada en F2). Ficha inválida no proyecta. Colisión no sobrescribe. Selección no toca Ficha/MD. W9 no implementado.

## 6 — Sensibilidad (todas RED, sin residuo)

| Grupo | Resultado |
|---|---|
| A CA recalculada / B inferencia ID / C no determinista / D escribe M / E conjuros | 3F / 1F / 16F / 6F / 1F |
| F/I normal (F/G/H/I) | 9F / 8F / 10F / 1F |
| J/M arranque (J/K/L/M) | 6F / 10F / 4F / 6F |
| N/Q live (N/O/P/Q) | 2F / 1F / 2F / 16F |
| **R** (proyecta solo si `recuperada`; quita camino limpio) | **2F** — fallan los dos turnos durables LIMPIOS (`test_f3_live_commit_recovery_repara_proyeccion_md`, `test_f3_live_commit_segunda_operacion_y_eventos`) |
| **S** (renderiza artefacto previo en camino limpio) | **2F** — los mismos tests limpios |

R y S quedan cubiertos por los propios tests del gap durable (no solo por F3 recovery).

## 7 — Corridas

W8 focal **37** · F3 producto **3** · W7 **24** · selector **111** · W6 **48** · W4 **50** ·
R1 recovery **101** · R2 **138** · auditorías **73** · **FULL 4096 passed**.
`ruff check` ✅ · `ruff format --check` ✅ 360 · `mypy` ✅ 113 · `check_perfil` ✅ · `check_linea_base` ✅. STAGED 0 · COMMIT NONE.

## 8 — Tabla final

| Punto | Veredicto |
|---|---|
| F1 NORMAL ADAPTER | CLOSED |
| F2 STARTUP | CLOSED |
| F3 LIVE RECOVERY | CLOSED |
| DURABLE CLEAN APPLY | CLOSED |
| DIRECT OWNER | AdaptadorTransicion.guardar_ficha → _proyectar_ficha_md |
| DURABLE OWNER | TurnoDurable._commit → _proyectar_ficha_live → reparar_proyecciones_ficha |
| STARTUP OWNER | arranque.reparar_proyeccion → reparar_proyecciones_ficha |
| FICHA WRITER COVERAGE | COMPLETE |
| RECOVERY SEAM COVERAGE | COMPLETE |
| FOURTH SEAM | NONE |
| CLEAN HP DURABLE TURN | MD CURRENT |
| CLEAN INVENTORY | MD CURRENT |
| CLEAN DURABLE CREATE | MD CURRENT |
| LIVE RECOVERY | MD CURRENT |
| STARTUP RECOVERY | MD CURRENT |
| PROJECTION TIMING | SOUND |
| FICHA AUTHORITY BEFORE PROJECTION | YES |
| COMMIT_UNIDAD FAILURE | SOUND |
| PENDING ILLEGIBLE | FAIL-CLOSED |
| PROJECTION FAILURE | FAIL-CLOSED (surfaced) |
| FAILURE RETRY | CONVERGES |
| EVENT COUNT | UNCHANGED (0 new) |
| R0-03 | UNCHANGED |
| R1 COMMIT | UNCHANGED |
| NEW JOURNAL / NEW EVENTS | NO / 0 |
| COORDINATOR DOMAIN LEAK | NO |
| IMPORT EDGE | SOUND |
| MD SECOND AUTHORITY / MD→FICHA | NO / ABSENT |
| ACTIVE AUTHORITY | M ONLY |
| CAMPAIGN ISOLATION | SOUND |
| W9 | NOT IMPLEMENTED |
| SENS N/O/P/Q | RED |
| SENS R/S | RED (clean durable) |
| J-M / F-I / A-E | RED |
| L1/L2 | TRACKED |
| W7 / W6 / R2 | NO REGRESSION / NO REGRESSION / CLOSED |
| W8 FOCAL / F3 PRODUCT / FULL | 37 / 3 / 4096 |
| QUALITY | GREEN |
| STAGED | 0 |

## 9 — Observaciones LOW (no bloquean)

- **LOW-1 (evidencia, no producto):** el informe de F3 declaraba *«CREATE LIVE RETRY: N/A»*.
  Es **inexacto**: `personaje.crear` **sí** tiene planificador y es una transición de dominio
  durable; verificado (crea `kaelen` con MD byte-eq). La cobertura existe; la afirmación del
  informe es la que está mal.
- **LOW-2 (nombre de test):** `test_f3_live_commit_recovery_repara_proyeccion_md` inyecta el fallo
  en `si.transiciones`, que el coordinador durable no usa; en la práctica ejercita el **camino
  durable limpio** (que es exactamente la causa raíz descubierta), no el caso «pendiente
  sobrevive hasta `_commit`». El producto cubre ambos; es una imprecisión de nombre/evidencia.

## 10 — Veredicto

**R3-W8 ABSOLUTE FINAL SOL CLOSURE — APPROVED.**

- **0 Critical · 0 Moderate.**
- F1, F2, F3 y el gap del APPLY durable limpio: **CLOSED**.
- Cobertura de escritores de `Ficha`: **COMPLETA** (0 caminos productivos sin seam).
- Tres seams (A/B/C) con un único primitive de proyección; R0-03/R1/M sin cambios; Markdown
  derivado, no autoritativo; sensibilidad load-bearing RED.
- Observaciones LOW-1/LOW-2 de evidencia; no afectan a la corrección del producto.

NO corrections made. Y PARA.
