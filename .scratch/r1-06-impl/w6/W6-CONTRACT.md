# W6-CONTRACT — Retirada de fallbacks legacy (R1-06)

> **Extracción literal** del PLAN R1-06 congelado
> (`doc/plans/2026-10-01-r1-06-recuperacion-migracion-storage-legacy.md`, §8-W6:619-638, §7.2, §5.7),
> de `ADJUDICACION-R1-06.md` (D3, fallback disposition), `LEGACY-MATRIX-R1-06.md`,
> `TEST-GAP-R1-06.md`, `PLAN-FREEZE-R1-06.md`, y del cierre W4-A1=A. La autoridad de sesión se
> deriva de la spec R1-05 `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` §14.4
> (`:3856-3872`) y `doc/specs/2026-09-22-r1-05-kernel-normativo.md:102`.
> **No crea autoridad nueva.** Donde el prompt de wave y el PLAN difieran, **gana el PLAN** y la
> discrepancia se registra en §10.
>
> Base de implementación: `897119c191791570d122d4b61395ea8f81939e76`
> (R1-06 W5 CLOSED AND COMMITTED, `main`).

---

## 1. Objetivo W6 (literal, PLAN §8-W6:619-638)

- **ID:** W6.
- **Objetivo:** retirar FB-1/FB-2 (y disponer FB-3/FB-4) sólo tras demostrar que el path current
  cubre los legacy soportados.
- **Authority:** spec §4.2 `:300-301`, §14.4; `docs/ARQUITECTURA.md:66`; D3.
- **Entrada:** campañas registradas (W2) y reconciliadas (W3/W4).
- **Salida:** path current sin `mtime`/`Sesion.ultima` como autoridad; `campaña_activa` ignorado.
- **Owner modules:** `persistencia/sesion.py`, `nucleo/bucle.py`, `estado/resolucion_campana.py`,
  `config/proyecto.json` (valor, no borrado físico obligatorio).
- **New files:** ninguno.
- **Modified files:** los anteriores.
- **Invariantes:** `Sesion.ultima` fuera de todo camino de selección current; `campaña_activa` nunca
  autoridad de runtime; un selector S1 válido gana siempre (§5.3).
- **Algoritmo:** sustituir el fallback por `M.sesion_id`/selector; degradar `campaña_activa` a input
  sólo en migración.
- **Tests:** startup integration (sin mtime, sin legacy); sensitivity de `campaña_activa` (cambiarla
  no altera la selección current si hay S1).
- **Negative tests:** reintroducir `mtime`/legacy ⇒ rojo.
- **DoD:** disposición de cada fallback aplicada; arranque current sin heurística.
- **Dependencies:** W0-W5.
- **Non-goals:** no toca `M`/`U`; no borra datos.

### 1.1 Disposición adjudicada (ADJUDICACION-R1-06.md:119-124)

| fallback | disposición R1-06 | wave |
|---|---|---|
| **FB-1** `Sesion.ultima` (mtime) | **REMOVE** del path current; input legacy sólo en migrador | W6 |
| **FB-2** `campaña_activa` | **KEEP AS LEGACY INPUT ONLY**; ignorado por current | W2/W6 |
| FB-3 sesión sin cabecera | MOVE TO MIGRATOR (current exige `M.sesion_id`) | W3/W6 |
| FB-4 fronteras `null` | MOVE TO MIGRATOR | W3 |
| FB-7 bootstrap clase A | KEEP (current) | — |

---

## 2. Autoridad de sesión (R1-05 §14.4, literal)

> | situación | autoridad | `Sesion.ultima` (por `mtime`) |
> |---|---|---|
> | `M` v2 existe y valida | **`M.sesion_id`** | **no se consulta** |
> | `U` existe | **`U`** (`sesion_predecesora_id` / `sesion_objetivo_id`) | **no se consulta** |
> | `M` ausente (legado) | fallback histórico declarado, **sin autoridad de protocolo** | se consulta, declarado |
>
> **R1-05-99.** `continuar_ultima` cambia en su primera línea de decisión: si `U` existe ⇒
> `RECUPERAR_UNIDAD`; si `M` valida ⇒ se abre `M.sesion_id`; **sólo** si `M` está ausente se
> conserva el camino `Sesion.ultima`. **La retirada completa del fallback es R1-06.**

W6 = eliminar la última rama (M ausente ⇒ `Sesion.ultima`). La rama `U` ya la ejecuta
`_arranque_normativo` en el constructor **antes** de que se pueda llamar a `continuar_ultima`; no se
duplica.

---

## 3. FALLBACK-MAP (path → callsite → clasificación → acción W6)

| ID | lectura | path:line | callsite runtime | clasificación | owner | acción W6 |
|---|---|---|---|---|---|---|
| **FB-2** | `proyecto["campaña_activa"]` en resolución de target | `estado/resolucion_campana.py:230-234` (paso 3) | `resolver_campaña` ← `bucle.SesionInteractiva.__init__:305` | fallback de **selección runtime** | R1-04 → W6 | **RETIRAR** el paso 3 del resolver. Sin explícita ni persistida ⇒ `(None, "ninguna")` ⇒ error accionable. |
| **FB-2-helper** | `campaña_activa_legacy(...)` | `estado/resolucion_campana.py:122-180` | sólo el paso 3 | helper tolerante legacy | R1-04 → W6 | **DEMOTE/RETIRAR** como autoridad runtime; no lo llama el resolver. Se conserva (si se conserva) sólo como helper histórico, sin caller productivo. |
| **FB-2-borde** | aviso legacy por stderr + diagnóstico "no registrada" | `nucleo/bucle.py:336-374` | constructor | aviso de la vía legacy | R1-04 → W6 | **RETIRAR** el bloque de aviso: la vía legacy ya no existe en runtime. |
| **FB-2-migración** | `campaña_activa` como dato observado | `estado/migracion_deteccion.py:313-327,440` (`DiagnosticoStorage.campaña_activa_legacy`) | `diagnosticar_storage(campaña_activa=...)` | input **sólo migración** (diagnóstico read-only) | W1 | **CONSERVAR** (no es autoridad; no elige target). |
| **FB-1** | `Sesion.ultima(dir_sesiones)` (mtime) | `persistencia/sesion.py:456-466` | `bucle.continuar_ultima:680` | fallback de **continuación runtime** | R1-05 → W6 | **RETIRAR** de `continuar_ultima`: usar `M.sesion_id`. |
| **FB-1-borde** | apertura de `M.sesion_id` + binding campaña | `nucleo/bucle.py:664-708` | `continuar_ultima` | autoridad de sesión current | R1-05/W6 | **MANTENER** binding; sustituir la fuente `ultima` por la sesión de `M.sesion_id`. |
| no-fallback | `Sesion.ultima` en tests/helpers | `tests/test_sesion_campana.py`, `tests/test_sesion_jsonl.py` | tests | cobertura del método de persistencia | W6 | revisar blast radius; el método puede conservarse como API de persistencia **sin caller de selección** o retirarse; **nunca** como autoridad. |

Referencias textuales que **no** se borran a lo bruto: `migracion_deteccion.campaña_activa_legacy`
(evidencia L6 de migración), comentarios históricos, `config/proyecto.json` (valor), fixtures/tests
históricos que se reescriben a la semántica post-W6.

---

## 4. Reglas de comportamiento exactas

### 4.1 Runtime precedence (post-W6)

```
1. --campaña <id> explícita  → validar_registrada; inválida ⇒ ErrorResolucionCampaña (sin fallback)
2. selección persistida S1   → validar_registrada; inválida/ilegible ⇒ error (sin fallback)
3. (sin ninguna de las dos)  → (None, "ninguna") ⇒ error accionable
```

- **No existe** un paso 3 legacy. `campaña_activa` no participa.
- `ViaResolucion` deja de incluir `"legacy"`. Vocabulario cerrado resultante:
  `Literal["explicita", "persistida", "ninguna"]`.
- `--campaña` válida **persiste** la selección (R1-04 §5.4.1, sin cambios).
- El resolver sigue siendo **puro/read-only**: no imprime, no escribe `config/proyecto.json`, no
  crea selector.

### 4.2 Error de no-selección (runtime)

Mensaje accionable que orienta a `--campaña <id>` / selector. **No** sugiere editar
`config/proyecto.json` (el valor legacy ya no es autoridad). **No** usa `campana_demo` ni ningún
default. Debe conservar el espíritu del texto actual de bucle.py:305-312.

### 4.3 Continuación de sesión (post-W6)

`SesionInteractiva.continuar_ultima`:

1. Leer `M` de `self.campaña_id` con `arranque.leer_m`. En un arranque admitido `M` está
   presente y es válido (gate W4/W5 ya corrió en el constructor).
2. **Autoridad = `M.sesion_id`** (R1-05 §14.4). Abrir `dir_sesiones/<M.sesion_id>.jsonl`.
   - `M.sesion_id is None` ⇒ **fail-closed accionable** (sin sesión autoritativa); **no** se cae a
     `Sesion.ultima` ni se inventa otra sesión.
   - Fichero inexistente (dangling) ⇒ **fail-closed accionable** (`ErrorResolucionCampaña`); **no**
     se busca "otra sesión que cuadre".
3. Comprobar binding de campaña vía `campaña_de_apertura` (sin cambios en la semántica):
   - misma campaña ⇒ continúa;
   - campaña distinta ⇒ `ErrorResolucionCampaña` (R1-04 §5.6.1);
   - sin registro de apertura (pre-R1-04/histórica) ⇒ aviso por stderr y continúa (**es** la sesión
     autoritativa por `M.sesion_id`; no se inventa binding);
   - cabecera corrupta ⇒ `ErrorResolucionCampaña`.
4. **No** se delega en `nueva_sesion` por ausencia de sesión previa cuando el usuario pidió
   `--continuar`: sin `M.sesion_id` es fail-closed. (`--nueva` / arranque por defecto siguen creando
   sesión nueva; no usan `Sesion.ultima`.)

### 4.4 `--nueva` / arranque por defecto

No consultan `Sesion.ultima`. El target de campaña viene de `--campaña` o del selector (4.1).

### 4.5 Migración (admin) — precedencia separada

```
1. migrar-storage --campaña <id>   → target explícito, cualquier L3 (registrada o no)
2. migrar-storage --todas          → enumeración read-only de L3 (enumerar_legacy)
3. campaña_activa                  → sólo evidencia/diagnóstico (DiagnosticoStorage.campaña_activa_legacy)
```

- Un target explícito de migración **nunca** se redirige por `campaña_activa`.
- `campaña_activa` como input migratorio **no** valida identidad, backup, journal ni evidencia W3.
- La accesibilidad admin a L3 no depende del resolver runtime.

### 4.6 W4-A1=A y storage gate (FROZEN)

- `admitir_unidad` / `reconciliar_arranque` **read-only**; `MIGRATION_REQUIRED` sigue **blocking**.
- W6 **no** convierte "no hay fallback" en "usar clase B directamente". Un target sin `M` current
  sigue fail-closed accionable.
- El orden `U` → storage admission → selección → sesión no cambia.

### 4.7 Config byte-stability

- `config/proyecto.json` **no** se toca: `campaña_activa` no se borra ni se reescribe.
- Startup con `campaña_activa` presente deja los bytes del config idénticos.

### 4.8 Cero escrituras en runtime

`resolver_campaña`, el borde de arranque y `continuar_ultima` no escriben `meta.json`/`M`/journal/
selector/sesión por el mero hecho de resolver o fallar. Sólo `--campaña` válida persiste el selector
(comportamiento R1-04 preexistente).

### 4.9 Real storage probe (read-only)

Sobre `storage/` real (49 ficheros, 4× L3, 0 journals, 0 meta, 0 M, 0 selector) y
`config/proyecto.json` (`campaña_activa="campana_demo"`): el resolver post-W6 **no** devuelve
`campana_demo` por vía legacy. Las 4 L3 siguen siendo alcanzables por el admin (conceptual/read-only),
sin ejecutar migración mutadora.

---

## 5. Tabla de autoridad

### 5.1 Antes → después

| operación | authority ANTES | authority DESPUÉS W6 |
|---|---|---|
| fresh startup target | explícita > selector > `campaña_activa` | explícita > selector > **error** |
| `--campaña` explícita | explícita (validada) | explícita (validada) — sin cambios |
| selector persistido | S1 | S1 — sin cambios |
| `--nueva` | target resuelto | target resuelto — sin cambios |
| `--continuar` (sesión) | `M.sesion_id` si M; si no `Sesion.ultima` (mtime) | `M.sesion_id` **siempre**; sin M/None/dangling ⇒ fail-closed |
| identidad de campaña de sesión | binding por registro de apertura | binding por registro de apertura — sin cambios |
| migration target | `--campaña`/`--todas` | `--campaña`/`--todas` — sin cambios |
| migration input legacy | `campaña_activa` (diagnóstico) | `campaña_activa` (diagnóstico) — sin cambios |

### 5.2 Runtime (cerrada)

```
--campaña  >  selector persistido  >  ERROR
```

No hay cuarta fuente. Reactivar `campaña_activa` en runtime ⇒ violación (sensitivity §6.1).

---

## 6. Tests y sensibilidades

### 6.1 Nuevo focal `tests/test_retiro_fallbacks_r1_06.py` (naming del repo)

Cubrir como mínimo:

1. runtime ignora `campaña_activa` (sin explícita ni selector ⇒ error; aun con la campaña existente
   y registrada).
2. selector persistido gana a `campaña_activa`.
3. explícita gana a todo.
4. ausencia total ⇒ error accionable (sin default, sin `campana_demo`).
5. explícita inválida ⇒ error, sin fallback a `campaña_activa`.
6. selector inválido ⇒ error, sin fallback a `campaña_activa`.
7. migración explícita alcanza una L3 no registrada.
8. `campaña_activa` como input migratorio: se surfacea en el diagnóstico **sin** persistir ni
   seleccionar runtime.
9. el input migratorio no sobreescribe un target admin explícito.
10. `Sesion.ultima` ignorada como autoridad: con dos sesiones y `M.sesion_id` apuntando a la **más
    antigua**, `continuar_ultima` abre la de `M` (no la más reciente por mtime).
11. `M.sesion_id` funcionando (autoridad current).
12. `M.sesion_id` dangling ⇒ fail-closed, sin fallback.
13. `M.sesion_id` de otra campaña (binding) ⇒ fail-closed.
14. `--nueva` con selección moderna.
15. `--continuar` con autoridad moderna.
16. cero escrituras de migración en runtime no-selección.
17. config `proyecto.json` byte-estable tras arrancar/fallar con `campaña_activa`.

### 6.2 Sensibilidades (temporales, restauradas)

- **S-FB2:** reintroducir `campaña_activa` como tercera fuente runtime ⇒ RED.
- **S-FB1:** reintroducir `Sesion.ultima` como fallback de continuación ⇒ RED.
- **S-MIG-REACH:** hacer que admin migración dependa del resolver runtime post-W6 ⇒ RED (L3
  inalcanzable).
- **S-MIG-PREC:** permitir que `campaña_activa` A sobreescriba el target admin explícito B ⇒ RED.

### 6.3 Guards

- Sin nuevos writers físicos (§67). Si se toca `arranque.py`/guards, sólo lo imprescindible; sin
  allowlists amplias.
- Guard existente de writer único de `meta.json`/journal intacto.

---

## 7. DoD W6

- FB-1 retirada del path current; FB-2 ignorado en runtime y conservado sólo como input migratorio.
- `Sesion.ultima` fuera de todo camino de selección/continuación current.
- Runtime sin heurística y sin default.
- Admin sigue alcanzando L3 por identidad explícita.
- W4-A1=A preservado; W5 intacto; F4 LOW no corregido.
- Gates verdes; full ≥ 3586 (recuento real registrado).

---

## 8. Non-goals

- No toca `M`/`U`; no borra datos; no migra `config/proyecto.json`.
- No introduce un segundo coordinador de gameplay.
- No final conformance ni E2E matrix (W7).
- No resuelve el PLAN RISK L3 (no inventa los 13 campos de `M`).
- No corrige F4 (W5, LOW tracked).

---

## 9. HARD STOP check

| condición | ¿dispara? |
|---|---|
| W6 exige inventar campos `M` | **NO** |
| W6 reabre W4-A1 | **NO** (admisión intacta) |
| W6 cambia semántica del journal W5 | **NO** |
| W6 elimina acceso admin a legacy | **NO** (admin explícito intacto) |
| W6 exige `Sesion.ultima`/`campaña_activa` como autoridad | **NO** |
| W6 muta campañas reales | **NO** (probe read-only) |

**Sin HARD STOP.** Procede implementación W6.

---

## 10. Discrepancias

| # | observación | resolución |
|---|---|---|
| D-1 | El prompt contiene una tabla/plantilla de salida extensa | Se sigue; el PLAN manda en semántica. |
| D-2 | Naming del test focal | Se deriva del repo: `tests/test_retiro_fallbacks_r1_06.py` (el prompt usa "por ejemplo"). |
