# PLAN-CORRECTION-R3 — Resolución de los findings Sol F-1…F-11

- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- **Revisión origen:** `.scratch/r3-plan/VERIFICACION-SOL-PLAN-R3.md` (0 Critical / 8 Moderate /
  3 Low). **No se edita** ese fichero.
- **Modo:** PLAN CORRECTION ONLY. 0 producto, 0 tests, 0 catálogo materializado, 0 staging,
  0 commit.
- **Adjudicaciones congeladas:** R3-A1=A, R3-A2=A, R3-A3=A, R3-A4=A, R3-A5=A, R3-A6=source-backed.

## Tabla de resolución

| Finding | Sev. | Corrección aplicada | Evidencia/dónde |
|---|---|---|---|
| **F-1** IDs vs display | MOD | IDs canónicos; display derivado; validación canónica **compartida** en `ficha.guardar`/`ficha.actualizar`/`personaje.crear` (`personaje/identidad.py::validar_identidad_canonica`); mismatch falla; legacy solo sin ID; sin auto-migración de Tyr | Plan W3 Task 5; Decisión 3; tests mismatch (guardar y actualizar) |
| **F-2** `competencias` | MOD | **Eliminada** de R3; `Ficha` no la declara; B-1 pasa íntegra a R4-01; Rogue sin proficiency operativa | Plan W3 Task 5 Step 2; G14; `BUG-BOUNDARY-R3-R4.md` |
| **F-3** selección activa | MOD | `personaje.seleccionar` por COMMIT/coordinador; `derivar_ejes_vivos` con `personaje_seleccionado` de máxima precedencia; validación same-campaign; recovery/idempotencia R1-05 | Plan W7; `ACTIVE-CHARACTER-CONTRACT-R3.md` |
| **F-4** auditoría familias | MOD | Plan permite añadir `crear_tools_personaje` a `FAMILIAS_MUTANTES` (W6); I-A-8 sigue para tablas de permisos | Plan regla 6; W6 Task 9 |
| **F-5** read planners | MOD | `personaje.catalogo/proponer/validar/obtener_activo` a `TOOLS_LECTURA` + `planificadores_lectura`; pureza | Plan W5 Task 8; F-5.1 rename activo→obtener_activo |
| **F-6** metadata fuente | MOD | `Catalogo.fuente` **única**; entradas no duplican; test valida catálogo y conjunto exacto | Plan W1 Task 2; W2 Task 4 |
| **F-7** `personaje_id` | MOD | Algoritmo determinista (slug NFKD→ASCII, colisión tipada, sin mtime/random); sobrescribir fuera del flujo | Plan §"Algoritmo de personaje_id"; W4 Task 6 |
| **F-8** CA | MOD (blocking) | CA derivada de fuente: `ca_base_equipo + min(mod_destreza, tope_destreza) + escudo` (o `10+mod_destreza`); datos del paquete SRD; R4-04 generaliza | Plan §"Tabla de valores iniciales"; W4 Task 7 |
| **F-9** G13 | LOW | G13 reetiquetado: no-bump por presencia/ausencia; **sin** test de gate inexistente | Plan G1-G14; `TEST-MAP-R3.md` |
| **F-10** procedencia DSL | LOW | `ProcedenciaValor {fuente, metodo}`; sin `dict componentes` | Plan W3 Task 5 Step 2 |
| **F-11** W5 grande | LOW | Repartición en **10 waves** (W0–W9): lectura (W5), creación (W6), selección (W7), Markdown (W8), conformance (W9) | Plan "Mapa de waves" |

## Resolución de las adjudicaciones

- **R3-A1:** IDs canónicos; display proyección; validación compartida; legacy sin ID.
- **R3-A2:** v1 sin bump; sin gate nuevo.
- **R3-A3:** competencias fuera de R3; B-1 = R4-01.
- **R3-A4:** selección real vía COMMIT/coordinador.
- **R3-A5:** caster = identidad de clase, sin conjuros.
- **R3-A6:** hp/prof/CA source-backed; CA corregida.

## Auto-check del prompt

| Pregunta | Respuesta |
|---|---|
| F-1 closed? IDs autoridad única; mismatch falla | Sí |
| F-2 closed? no `competencias` en R3 | Sí |
| F-3 closed? N>1 selección por COMMIT | Sí |
| F-4 closed? auditoría de familia actualizada | Sí |
| F-5 closed? read planners completos | Sí |
| F-6 closed? fuente solo a nivel catálogo | Sí |
| F-7 closed? id determinista | Sí |
| F-8 closed? CA source-backed | Sí |
| G9 closed? 2 fichas → selección → reinicio | Sí (W7) |
| G11 closed? caster identidad sin hechizos | Sí |
| G13 corrected? | Sí |
| G14 corrected? | Sí |
| R3/R4 clean? | Sí |
| No direct M writer? | Sí |
| 0 producto / 0 tests / 0 staged | Sí |

## Ficheros tocados por esta corrección (solo planificación)

- `doc/plans/2026-10-06-r3-generador-personajes-asistido.md` (reescrito)
- `.scratch/r3-plan/PLAN-VERIFICATION-R3.md`
- `.scratch/r3-plan/TEST-MAP-R3.md`
- `.scratch/r3-plan/RISK-MAP-R3.md`
- `.scratch/r3-plan/BUG-BOUNDARY-R3-R4.md`
- `.scratch/r3-plan/PLAN-CORRECTION-R3.md` (nuevo)
- `.scratch/r3-plan/ACTIVE-CHARACTER-CONTRACT-R3.md` (nuevo)

No editado: `VERIFICACION-SOL-PLAN-R3.md`.
