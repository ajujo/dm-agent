# VERIFICACION-SOL-W8-FINAL-CLOSURE — Cierre final de F2

- **Rol:** reviewer adversarial de cierre final · **Modelo:** GPT-5.6 Sol (thinking high) · contexto fresco, sin fallback.
- **Modo:** CLOSURE REVIEW ONLY. 0 ediciones de producto/tests/plan, 0 correcciones, 0 staging, 0 commit. Único artefacto: este fichero.
- **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · `~/Lab/Workspace/dm-agent-r3-w8` · rama `r3-w8`.
- **Cronología histórica preservada:** (1) `VERIFICACION-SOL-W8.md` = REJECT 0C/1M F1; (2) `VERIFICACION-SOL-W8-CLOSURE.md` = REJECT 0C/1M F2, F1 normal CLOSED; (3) este cierre.

---

## 0 — Preflight

| Comprobación | Resultado |
|---|---|
| HEAD | `443ecf8b27ddd65bb1800194526d4375c86b12ba` (== base) ✅ |
| branch | `r3-w8` ✅ |
| staged / commit | 0 / ninguno ✅ |
| import | `.../dm-agent-r3-w8/src/dm_agent/__init__.py` ✅ |
| diff producto | solo `nucleo/arranque.py` y `nucleo/mutaciones.py` ✅ |
| históricos | `VERIFICACION-SOL-W8.md` (13:57) y `VERIFICACION-SOL-W8-CLOSURE.md` (14:51) byte-intactos ✅ |

## 1 — Corrección F2: SOUND en su ámbito declarado

`arranque.reparar_proyeccion` (escalón 8) repara ahora `bitacora.md` (W10, intacto) **y**
`fichas_md/` vía `personaje.markdown.reparar_proyecciones_ficha`. Orden correcto
R0-03 → admisión/reconciliación → proyección. Sin journal/evento/autoridad nuevos; R0-03 sin
cambios; sin escritura cruda en `arranque`. Sensibilidad J/K/L/M RED; F/G/H/I RED. Focal 37,
full 4093, calidad GREEN. **El hueco de arranque/reinicio (F2 tal como se reportó) está cerrado.**

## 2 — Call graph real

```
NORMAL:   AdaptadorTransicion.guardar_ficha → _proyectar_ficha_md   (proyecta)
STARTUP:  bucle._arranque_normativo → _reparar_arranque (R0-03 reparar)
                                    → reparar_proyeccion (paso 8)     (proyecta)  :526/:541
U-RECOV:  turno_durable._recuperar_pendiente → reparar_r0_03 → _commit
             → _proyectar_tras_recovery → reparar_proyeccion         (proyecta)  :772
RECONCIL: reconciliar_arranque → reconciliar (reparar_r0_03) → [bucle paso 8] (proyecta)
COMMIT:   CoordinadorUnidad.commit_unidad → paso 1 reparar_r0_03()    (NO proyecta)  ← F3
DEAD:     arranque.arrancar()  (sin llamantes productivos)
```

## 3 — Cobertura de entrypoints

| Entrypoint productivo | ¿Completa R0-03 de `Ficha`? | ¿Pasa por paso 8 antes de uso? |
|---|---|---|
| `SesionInteractiva.__init__` → `_arranque_normativo` (arranque) | sí (paso 1) | **SÍ** (`reparar_proyeccion`) |
| `TurnoDurable._recuperar_pendiente` (recovery de `U`) | sí | **SÍ** (`_proyectar_tras_recovery`) |
| `reconciliar_arranque` (legacy) | sí | **SÍ** (bucle, tras READY) |
| `arrancar()` | (sin llamantes) | n/a (dead, no bloqueante) |
| **`CoordinadorUnidad.commit_unidad` paso 1 (turno normal)** | **sí** | **NO** ← **F3** |

## 4 — F3 · MODERATE · La recuperación R0-03 en el COMMIT en vivo no regenera la proyección

**Autoridad.** Prompt de cierre §5/§6; R3-04 («Persistidos y disponibles al DM»); patrón del
propio diseño: `nucleo/agente.py` documenta que un fallo de append deja el
`transicion_pendiente.json` «para que el paso 0 de la siguiente llamada (o el arranque) recupere
el evento».

**Entrypoint productivo.** `CoordinadorUnidad.commit_unidad` (paso 1: `reparar_r0_03()`), invocado
en cada turno (`TurnoDurable._commit` → `commit_unidad`). Las tools de `Ficha`/`hp_xp`/`inventario`/
`condiciones` están registradas en el borde productivo (`bucle._crear_registro`).

**Ruta de recuperación.**
1. En un turno vivo, el LLM llama p. ej. `hp_xp.aplicar_daño`. `AdaptadorTransicion.guardar_ficha`
   → `GestorTransiciones.guardar_ficha`: escribe el estado autoritativo y falla en el append
   (`OSError`). El hook `_proyectar_ficha_md` **no** corre.
2. `AgenteDM._ejecutar_tool_call` captura el `Exception` («el bucle no puede morir por una tool»):
   la sesión **sobrevive** y `transicion_pendiente.json` queda vivo (comportamiento soportado y
   probado: `tests/test_transicion_tools.py::test_fallo_de_apend_deja_el_pendiente_y_lo_recupera_la_siguiente_tool`).
3. El turno termina y `commit_unidad` ejecuta `reparar_r0_03()` → `GestorTransiciones.reparar`
   completa la transición (apenda el evento, limpia el pendiente) **sin** `reparar_proyeccion`.
4. El commit continúa; la campaña queda usable con el `.md` **obsoleto**.

**Estado autoritativo / Markdown.** `Ficha` = nueva (autoritativa); `transicion_pendiente.json` =
resuelto; `Markdown` = **obsoleto**; `detectar_ficha_md_divergente` = `True`. Esperado: proyección
regenerada desde la `Ficha` recuperada antes de dar la campaña por usable.

**Reproducción real (`PYTHONPATH=src`).**

```
tool capturada por el bucle: TransicionInterrumpida
pendiente vivo: True | Ficha en disco hp: 3 | MD stale: True
tras reparar_r0_03 (commit_unidad paso 1):
  pendiente: False | Ficha hp: 3
  MD byte-eq: False | divergente: True
  MD sigue mostrando HP viejo: True
```

**Impacto.** Tras un fallo de E/S en vivo durante una mutación de `Ficha` (que el bucle captura a
propósito), el COMMIT recupera el hecho por R0-03 pero deja la documentación derivada obsoleta; la
campaña sigue usable sin que ninguna ruta productiva regenere el `.md` hasta el próximo reinicio
(paso 8) o la siguiente mutación de `Ficha`. Es la misma clase que F2, en un seam R0-03 distinto
(`commit_unidad` paso 1) que la corrección no cubrió.

**Corrección mínima (no implementada).** Tras el `reparar_r0_03()` del COMMIT, si la reparación no
fue `ausente`, invocar el owner existente de proyección (`arranque.reparar_proyeccion`, ya
alcanzable) —o, como mínimo, `personaje.markdown.reparar_proyecciones_ficha`— para regenerar
`fichas_md/` desde la autoridad ya reparada. Sin journal/evento/autoridad nuevos y sin tocar la
semántica de R0-03.

## 5 — Resto de verificación

| Punto | Resultado |
|---|---|
| Dead `arrancar()` | sin llamantes productivos; no bloqueante *per se* |
| Orden | R0-03 → SS. AA. → proyección (correcto en los seams que sí llegan a paso 8) |
| Premature repair (K) | no; 0 `.md` con pendiente ilegible |
| Crash F2 startup | recuperado; MD == render(Ficha fresca); divergencia `False` |
| OLD/MISSING/current/tamper MD | refresca / genera / idempotente / restaura (tests F2) |
| Aislamiento por campaña | SOUND |
| Ficha inválida | no se proyecta, no rompe arranque |
| Fallo de proyección | `ErrorArranque` fail-closed; `Ficha` íntegra |
| Second startup | idempotente |
| Create retry | 1 `Ficha` / 1 evento / 1 `.md` |
| Update/HP recovery (arranque) | MD current |
| R0-03 | sin cambios semánticos |
| Journal/eventos de proyección | 0 |
| Escritura cruda en `arranque` | 0 |
| R1 W11 guard | verde |
| Colisión / campaña ajena / selección | sin regresión |
| Autoridad activa / H2 / R4 | M only / 4+4+4 / 0 |
| W9 | no implementado |

## 6 — Corridas

| Suite | Resultado |
|---|---|
| W8 focal | **37 passed** |
| W7 | **24 passed** |
| Selector | **111 passed** |
| W6 | **48 passed** |
| W4 | **50 passed** |
| R1 recovery | **101 passed** |
| R2 | **138 passed** |
| Auditorías | **73 passed** |
| **Full** | **4093 passed** |
| `ruff check` / `format --check` | ✅ / ✅ 360 |
| `mypy` / `check_perfil` / `check_linea_base` | ✅ 113 / ✅ / ✅ |
| Sens F/G/H/I | 9F / 8F / 10F / 1F |
| Sens J/K/L/M | 6F / 10F / 4F / 6F |

## 7 — Tabla final

| Punto | Veredicto |
|---|---|
| BASE | PASS |
| HISTORICAL REVIEWS | PRESERVED |
| F1 NORMAL | CLOSED |
| **F2** | **OPEN (parcial: queda F3 en el COMMIT en vivo)** |
| NORMAL OWNER | AdaptadorTransicion.guardar_ficha |
| RECOVERY OWNER (arranque/U) | `arranque.reparar_proyeccion` → `reparar_proyecciones_ficha` |
| RECOVERY OWNER REACHABLE (arranque/U) | YES |
| **PRODUCT ENTRYPOINT COVERAGE** | **GAP (commit_unidad paso 1)** |
| DEAD `arrancar()` | NON-BLOCKING |
| ORDER (seams cubiertos) | R0-03 → SAFE AUTHORITY → PROJECTION |
| PREMATURE REPAIR | NO |
| CRASH F2 (startup) | RECOVERED |
| MD AFTER RECOVERY (startup) | == RENDER(FRESH FICHA) |
| DIVERGENCE (startup) | FALSE |
| OLD / MISSING MD | REFRESHED / GENERATED |
| CAMPAIGN ISOLATION | SOUND |
| INVALID FICHA | SAFE |
| PROJECTION FAILURE | FAIL-CLOSED |
| SECOND STARTUP | IDEMPOTENT |
| CREATE RETRY | 1 FICHA / 1 EVENT / 1 CURRENT MD |
| UPDATE / HP RECOVERY (startup) | CURRENT MD |
| R0-03 | UNCHANGED |
| NEW JOURNAL / EVENTS | NO / 0 |
| NORMAL HOOK | PRESERVED |
| ACTIVE AUTHORITY | M ONLY |
| W9 | NOT IMPLEMENTED |
| SENS J/K/L/M | RED |
| F/G/H/I | RED |
| L1/L2 | TRACKED |
| W7 / W6 | NO REGRESSION |
| R2 | CLOSED |
| FOCAL / FULL | 37 / 4093 |
| QUALITY | GREEN |
| STAGED | 0 |

## 8 — Veredicto

**R3-W8 FINAL SOL CLOSURE — REJECT.**

- **0 Critical · 1 Moderate (F3).**
- F2 queda **parcialmente cerrado**: el hueco de **arranque/reinicio** está corregido y verificado
  (paso 8 en `bucle`/`turno_durable`, con recuperación de `Ficha` desde autoridad fresca).
- **F3 (MODERATE):** `CoordinadorUnidad.commit_unidad` (paso 1, `reparar_r0_03`) es un seam R0-03
  productivo alcanzable en un turno normal (fallo de E/S de tool capturado por el bucle) que
  completa una mutación de `Ficha` **sin** pasar por `arranque.reparar_proyeccion`, dejando el
  `.md` obsoleto con la campaña usable. Reproducido empíricamente.
- **Corrección mínima:** tras el `reparar_r0_03()` del COMMIT no-`ausente`, regenerar `fichas_md/`
  con el owner existente, sin journal/evento/autoridad nuevos ni cambios de semántica R0-03.

1 finding (F3). NO corrections made. Y PARA.
