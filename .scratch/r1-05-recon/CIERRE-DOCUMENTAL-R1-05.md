# CIERRE DOCUMENTAL — R1-05

> **Estado:** R1-05 SPEC CERRADA. Fase SPEC completada; PLAN **no** redactado en esta sesión.
> **Arquitectura:** C2-LITE permanece **CONGELADA** (D14 + D15 + D16 + D17 + D18 + D19 + D20).
> **Review final:** `.scratch/r1-05-recon/VERIFICACION-SOL-MICRO-CLOSURE-E-R1-05.md`
> — **0 Critical / 0 Moderate / 1 Minor documental no bloqueante** (corregido).

---

## 1. Autoridades tras el cierre

| documento | estado | rol |
|---|---|---|
| `doc/specs/2026-09-22-r1-05-kernel-normativo.md` | **APPROVED / CANONICAL** | **ÚNICA autoridad normativa de R1-05** |
| `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` (SPEC v9) | **HISTORICAL / NON-NORMATIVE** | rationale, evolución, decisiones intermedias, trazabilidad |

Reglas fijadas en los banners:

- el kernel es la única autoridad normativa; un PLAN o implementación **no** consulta la v9 para
  resolver una decisión semántica ausente;
- la v9 **no** se usa para completar huecos del kernel;
- en caso de discrepancia, **manda el kernel**;
- **prohibido** «sincronizar» ambos documentos.

## 2. Minor corregido

**Único Minor documental** (NK11.2 paso 5): la rama **sin `U`** etiquetaba el estado como
`COMMIT_PENDIENTE` (completar el append), pero sin `U` esa acción **no es ejecutable** (reconstruir
`C` está prohibido). Corrección de wording, sin cambio de semántica observable:

> antes: `… si len(E) < O + len(C) -> COMMIT_PENDIENTE (completar el append) o truncación ->
> RECOVERY_REQUIRED`
>
> después: `… si len(E) < O + len(C) -> truncación / registro incompleto en O -> FAIL CLOSED ->
> RECOVERY_REQUIRED (el COMMIT_PENDIENTE —completar el append del mismo commit_event persistido—
> sólo es recuperable con U presente: NK9.4; sin U la reconstrucción de C está prohibida)`

`COMMIT_PENDIENTE` sigue siendo el estado recuperable **con `U` presente** (NK9.4, donde `U` es
`CLASE-B`); la rama sin `U` cae a FAIL CLOSED / `RECOVERY_REQUIRED`, coherente con NK9.7 (línea
`3136`: `commit_event.id ∉ E` ∧ `U` ausente ⇒ inconsistente ⇒ `RECOVERY_REQUIRED`).

Sin cambios en `ConfirmedEventAnchor`, sin recovery nuevo, sin alterar NK9, sin cambio de
comportamiento observable.

## 3. Referencias del repo

`rg 'r1-05|R1-05|checkpoint-autosave|kernel-normativo' doc README.md AGENTS.md`:

- **ninguna** referencia tracked presenta la v9 como autoridad vigente;
- no existe índice/listado de SPEC de R1-05 que requiera enlace a la canónica;
- `docs/BACKLOG.md` (R1-05: «Checkpoint/autosave coherente», P0) no cita la SPEC — **no** se tocó;
- los documentos de producto (PLAN_FASES/BACKLOG/VISION/ARQUITECTURA) no se modificaron: solo se
  cerró la fase SPEC, **no** se marca R1-05 como IMPLEMENTADO.

Únicos cross-links son los de los dos propios documentos (kernel ↔ v9), ya correctos.

## 4. Conformance documental (A–I)

| check | resultado |
|---|---|
| A. kernel declara CANONICAL / APPROVED | ✔ |
| B. v9 declara HISTORICAL / NON-NORMATIVE | ✔ |
| C. v9 enlaza/nombra el kernel | ✔ |
| D. kernel identifica v9 como no normativa | ✔ |
| E. ninguna referencia tracked presenta v9 como autoridad | ✔ |
| F. único Minor corregido | ✔ |
| G. `ConfirmedEventAnchor` intacto | ✔ |
| H. 0 cambios de semántica | ✔ |
| I. 0 PLAN / 0 implementación | ✔ |

## 5. Validaciones mecánicas

- `git diff --check` → limpio (exit 0).
- `rg '^verificar_testigo\(c, U\)'` → **1** definición (única).
- Autoridades con **una sola** definición normativa: `atribuir_tail`,
  `frontier_objetivo_esperado`, `PUBLICAR_EFECTO_APLICADO`, `LLMToolBatch`, `ToolInvocationPlan`.
  El resto de apariciones son **referencias**, no definiciones.
- No hay gate de lint Markdown en el repo (`Makefile`/`ruff` cubren solo Python); sin cambios de
  código ⇒ no se ejecuta la suite Python.
- Higiene aplicada al añadir el kernel: eliminado 1 trailing space y la línea en blanco final
  (0 cambios de contenido).

## 6. Commits

| commit | tipo | contenido |
|---|---|---|
| `24ee988` | `docs:` | **SPEC canónica**: promoción del kernel + degradación v9 + Minor documental |
| `9e0e87a` | `test:` | **evidence**: cadena final de cierre (8 ficheros) |

`24ee988` — `docs: cierra especificación canónica R1-05` — es **documental, bisectable, sin código,
sin PLAN, sin archivos unrelated**: solo los 2 ficheros de SPEC.

## 7. Evidence policy adoptada

R1-04 **versionó** `.scratch/<ticket>/` (commit `89228a9`, 96 ficheros; `ff3b2cf` versionó la SPEC +
cadena de reviews). Siguiendo esa convención, R1-05 versiona en un **commit separado** únicamente la
**cadena final** necesaria para reproducir el cierre:

- `VERIFICACION-SOL-FINAL-PROPERTY-R1-05.md` + `ADJUDICACION-FINAL-PROPERTY-R1-05.md`;
- `VERIFICACION-SOL-CLOSURE-R1-05.md` (surge el único Critical N-1);
- `ADJUDICACION-E-COMMIT-ANCHOR-R1-05.md` + `SIMULACION-E-COMMIT-ANCHOR-R1-05.md` +
  `VERIFICACION-E-COMMIT-ANCHOR-R1-05.md` (corrección quirúrgica);
- `VERIFICACION-SOL-MICRO-CLOSURE-E-R1-05.md` (micro-closure final);
- `TRACEABILIDAD-KERNEL-R1-05.md` (trazabilidad).

**No** se versionaron las rondas intermedias ya superadas (D11–D20, reviews 1–8): quedan untracked.

## 8. Veredicto

- 0 Critical / 0 Moderate; 1 Minor documental **corregido**.
- C2-LITE **congelada**.
- **Próximo paso:** abrir sesión fresca y redactar el **PLAN R1-05** (no en esta sesión).
