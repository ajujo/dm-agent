# PROPERTY-EQUIVALENCE-MAP-R2 — contabilidad de propiedades/asertos (M2/M3-01)

> **PLAN artifact.** No es un test, no modifica producto/tests/PLAN, no stagea, no commitea.
> Base `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798` (`main`); `CURRENT HEAD == PRODUCT BASE`.
> Cierra `M2/M3-01` (`.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2-CLOSURE.md`).
>
> Complementa, **no sustituye**, a `TEST-RETIREMENT-MAP-R2.md`: éste contabiliza `defs`
> (logística de retirada); éste contabiliza **propiedades/asertos** (equivalencia estricta).

---

## 0 — Método

- **Ámbito:** comportamiento de las 8 escenas legacy en las suites
  `tests/test_escena_transicionar_f5101.py` (68), `f5102.py` (38) y
  `tests/test_scene_durable_ownership.py` (6) = **112 defs**.
- Una **propiedad** es un invariante de comportamiento; un def con N asertos
  independientes puede aportar N propiedades (§20 del encargo). Asertos que fijan
  **el mismo** invariante con distinta entrada se agrupan en una propiedad (§21).
- **Clasificación** (encargo §1):
  - **A) WORLD/SCRIPT FACT** — contenido autorado (inmutable).
  - **B) DERIVED PRESENTATION** — proyección determinista de A.
  - **C) SYNTHETIC RUNTIME OUTPUT** — generado por el runtime (no verdad de mundo).
  - **D) RESOLUTION COMPATIBILITY** — resolución de destino.
- **Oráculo (encargo §32):** durante W3 se puede invocar `ESCENAS`, `normalizar_destino`,
  `_seleccionar_opciones_escena` como **oráculo test-only** mientras la autoridad productiva
  no ha cambiado. `guion_8_escenas_oracle.json` congela sus valores para W5. Nunca es
  verdad de producto.

---

## 1 — Tabla de propiedades

`of` = fichero de oráculo/fixture de entrada. `same force?` = ¿conserva la fuerza del aserto?
Acciones: KEEP / MIGRATE / REPLACE (RETIRE = 0). Ante `NO` se cita la autoridad.

| id | propiedad | old nodeid(s) | old assertion/location | input | old source | old semantics | cl. | new source | new semantics | acción | replace nodeid | same force? | authority si NO |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P-01 | set exacto de 8 escenas (ids presentes, `len==8`, 8 miembros) | f5101::test_cinco_escenas, ::test_escenas_incluyen_{sotano,pasillo_humedo,tunel_estrecho,escalera_mohosa,cruce_iluminado}, f5102::test_ocho_escenas | `len(ESCENAS)==8`, `in` | fixture A | `ESCENAS` | 8 ids | A | `GuionAventura.capitulos[*].escenas` | mismos 8 ids | MIGRATE | mismo | YES | — |
| P-02 | cada escena tiene `nombre` no vacío | f5101::test_todas_escenas_tienen_nombre, f5102::test_{camara_sellada,pozo_seco,biblioteca_derruida}_existe (`len(nombre)>0`) | `len>0` | fixture A | `ESCENAS` | nombre presente | A | `Escena.titulo` | mismo valor | MIGRATE | mismo | YES | — |
| P-03 | cada escena tiene `descripcion` no vacía (y `>20` en las 3 nuevas) | f5101::test_todas_escenas_tienen_descripcion, f5102::test_{camara,pozo,biblioteca}_existe | `len>0` / `len>20` | fixture A | `ESCENAS` | descripción presente | A | `Escena.descripcion` | mismo texto | MIGRATE | mismo | YES | — |
| P-04 | `opciones_sugeridas` base (lista, `len>=2`) | f5101::test_todas_escenas_tienen_opciones, f5102::test_{camara,pozo,biblioteca}_existe | `len>=2` | fixture A | `ESCENAS["opciones"]` | 4 opciones c/u | A | `Escena.opciones_sugeridas` | mismo orden/texto/cardinalidad | MIGRATE | mismo | YES | — |
| P-05 | `riesgos` autorado (lista, `len>=1`) | f5101::test_todas_escenas_tienen_riesgos, ::test_pasillo_humedo, f5102::test_{camara,pozo,biblioteca}_existe | `len>=1` | fixture A | `ESCENAS["riesgos"]` | 1–2 riesgos c/u | A | `Escena.riesgos: list[str]` | mismo orden/texto/cardinalidad | MIGRATE | mismo | YES | — |
| P-06 | toda escena tiene `condiciones_de_acceso` (clave + lista) | f5102::test_todas_tienen_condiciones_de_acceso | `in`, `isinstance list` | fixture A | `ESCENAS` | lista (vacía o con 1) | A | `Escena.accesos[*].cerradura.requisito` | lista legacy proyectada | MIGRATE | mismo | YES | — |
| P-07 | toda escena tiene `efectos_de_entrada` (clave + dict) | f5102::test_todas_tienen_efectos_de_entrada | `in`, `isinstance dict` | fixture A | `ESCENAS` | `{}` o dict 2-claves | A | `Escena.efectos_de_entrada: EfectosEntrada` | `a_dict()` exacto | MIGRATE | mismo | YES | — |
| P-08 | las 3 escenas nuevas existen con sus campos | f5102::test_{camara_sellada,pozo_seco,biblioteca_derruida}_existe | `in ESCENAS`, id/nombre/desc/opciones/riesgos | fixture A | `ESCENAS` | 3 escenas | A | `capitulos[*].escenas` | mismas 3 | MIGRATE | mismo | YES | — |
| P-09 | destino conocido ⇒ `ok=True` + id normalizado + `datos.escena.id` | f5101::TestTransicionDestinosConocidos::{pasillo_humedo,tunel_estrecho,escalera_mohosa,cruce_iluminado,sotano} | `r.ok is True`, `datos["destino"]==id`, `escena["id"]==id` | fixture A | `ESCENAS`/`normalizar_destino` | destino resuelto | A/D | `resolver_destino` (§4.7.2) | mismo id | MIGRATE | mismo | YES | — |
| P-10 | `datos.escena.opciones` presente (`len>=2`) | f5101::test_pasillo_humedo | `len>=2` | fixture A | `_seleccionar_opciones_escena` | base rotada | C | `proyectar_escena_compatibilidad` (§4.7.1) | rotada md5 idéntica | MIGRATE | mismo | YES | — |
| P-11 | `datos.escena.estado == "activa"` | f5101::test_pasillo_humedo | `== "activa"` | fixture A | literal en `_calcular_transicionar` | string sintético | C | proyección derivada del puntero | `"activa"` exacto | MIGRATE | mismo | YES | — |
| P-12 | `ruta`/`origen`/`enfoque`/`cambia_escena` eco/validados | f5101::{test_con_ruta,test_con_origen,test_con_enfoque,test_cambia_escena_por_defecto} | `datos[...] ==` | fixture A | tool args | eco/validación | C | misma tool | mismo comportamiento | KEEP | — | YES | — |
| P-13 | `datos.ganchos` presente (`len>=1`, `== opciones[:3]`) | f5101::test_ganchos_incluidos | `in`, `len>=1` | fixture A | `opciones[:3]` | 3 ganchos | C | proyección | `opciones[:3]` | MIGRATE | mismo | YES | — |
| P-14 | la transición no cambia HP | f5101::test_no_cambia_hp, f5102::TestNoRegresionF5101::test_no_cambia_hp | `hp` ausente/`None` | fixture A | tool | sin mutación HP | C | misma tool | idem | KEEP | — | YES | — |
| P-15 | la transición no consume inventario | f5101::test_no_consumo_inventario, f5102::test_no_consumo_inventario | `inventario` ausente/`None` | fixture A | tool | sin mutación inv. | C | misma tool | idem | KEEP | — | YES | — |
| P-16 | la transición no inicia combate | f5101::test_no_inicia_combate, f5102::test_no_inicia_combate | `combate` ausente/`None` | fixture A | tool | sin combate | C | misma tool | idem | KEEP | — | YES | — |
| P-17 | la transición no aplica daño ni texto de daño | f5101::test_no_aplica_dano, ::test_no_texto_dano_en_escena, f5102::test_no_texto_dano_en_nuevas | `hp`/texto | fixture A | tool + prosa | sin daño | A/C | misma tool + `riesgos`/prosa | idem | KEEP | — | YES | — |
| P-18 | destino desconocido resuelto deterministamente | f5101::test_destino_desconocido_ok, ::test_destino_desconocido_escena_generica, ::test_normalizar_destino_desconocido, f5102::test_destino_desconocido_tiene_ambas_claves | `ok=True` + escena genérica + ambas claves | fixture A + señuelo | `_seleccionar_escena` genérica | **éxito sintético** | D | `resolver_destino` → `None` | `ok=False` determinista | **REPLACE** | `test_escena_estructurada.py::test_destino_desconocido_falla` | **NO** | DoD R2 (unknown falla) + review previo (4 propiedades, canonizaban el fallback) |
| P-19 | alias globales: puerta, luz, túnel, escalera, sótano | f5101::TestAliasDestino::{test_alias_puerta,test_alias_luz,test_alias_tunel,test_alias_escalera,test_alias_sotano} | `datos["destino"]==` id | fixture A | `ALIAS_DESTINO` global | mapeo context-free | D | `GuionAventura.aliases_destino` | mismo mapeo, context-free | MIGRATE | mismo | YES | — |
| P-20 | `normalizar_destino`: id exacto y alias | f5101::test_normalizar_destino_exacto, ::test_normalizar_destino_alias | `==` id | fixture A | `normalizar_destino` | id → id; alias → id | D | `resolver_destino` pasos (1)/(2) | idem | MIGRATE | mismo | YES | — |
| P-21 | la bitácora registra una entrada | f5101::test_registra_entrada | `registrar_entrada` llamado | fixture A | tool | append `N` | C | misma tool | idem | KEEP | — | YES | — |
| P-22 | tipo de entrada `transicion_escena` | f5101::test_tipo_transicion_escena | `tipo ==` | fixture A | tool | tipo | C | misma tool | idem | KEEP | — | YES | — |
| P-23 | `tags[1] == destino` | f5101::test_contiene_origen_y_destino | `tags[1]` | fixture A | tool | tag | C | misma tool | idem | KEEP | — | YES | — |
| P-24 | `camara_sellada` bloquea sin llave / permite con llave | f5102::test_camara_sellada_sin_llave, ::test_camara_sellada_con_llave | `ok is False` + error "llave"; `ok is True` | fixture A + Ficha | tool + `condiciones_de_acceso` | substring `llave` | A | `Cerradura.requisito = Requisito(OBJETO,"obj:llave")` | mismo `ok`/error | MIGRATE | mismo | YES | — |
| P-25 | `biblioteca_derruida` bloquea con `atado` / permite sin `atado` | f5102::test_biblioteca_derruida_con_atado, ::test_biblioteca_derruida_sin_atado | `ok is False`/`True` | fixture A + Ficha | tool + `condiciones_de_acceso` | `condicion in ficha.condiciones` | A | `Requisito(CONDICION,"atado")` | mismo `ok` | MIGRATE | mismo | YES | — |
| P-26 | `pozo_seco` sin condiciones bloqueantes | f5102::test_pozo_seco_sin_condiciones | `ok is True` | fixture A | tool | sin requisito | A | `accesos` sin requisito | idem | MIGRATE | mismo | YES | — |
| P-27 | `efectos_de_entrada` exactos de camara/pozo/biblioteca | f5102::test_{camara_sellada,pozo_seco,biblioteca_derruida}_efectos | `==` dict exacto | fixture A | `ESCENAS` | `{cambia_hp:False, requiere_llave:True}`, `{...,pierde_tiempo:True}`, `{...,revela_peligro:True}` | A | `EfectosEntrada.a_dict()` | mismo dict exacto | MIGRATE | mismo | YES | — |
| P-28 | `cambia_hp is False` cuando la clave existe | f5102::test_cambia_hp_siempre_false | `is False` | fixture A | `ESCENAS` | `False` | A | `EfectosEntrada.cambia_hp` | `False` | MIGRATE | mismo | YES | — |
| P-29 | las 5 escenas legacy tienen `efectos_de_entrada == {}` | f5102::test_escenas_existentes_efectos_vacios | `== {}` | fixture A | `ESCENAS` | vacío | A | `EfectosEntrada()` → `a_dict()=={}` | `{}` | MIGRATE | mismo | YES | — |
| P-30 | la narrativa menciona efectos si hay / los omite si vacíos | f5102::test_menciona_efectos_camara, ::test_no_menciona_efectos_si_vacios | `in` / `not in` | fixture A | tool | texto | C | proyección + narrativa | idem | MIGRATE | mismo | YES | — |
| P-31 | validación de entrada: falta campaña/personaje/destino; HP 0 bloquea | f5101::{test_sin_campaña_id,test_sin_personaje_id,test_sin_destino,test_hp_cero} | errores | — | tool | validación | C | misma tool | idem | KEEP | — | YES | — |
| P-32 | contrato de tool (clase/factory/nombre/desc/schema/disponible) | f5101::TestToolExiste (6) | existencia/atributos | — | tool | API | C | misma tool | idem | KEEP | — | YES | — |
| P-33 | prompt: sección transiciones + `escena_transicionar` | f5101::{test_contiene_seccion_transiciones,test_contiene_escena_transicionar}, f5102::{test_mantiene_seccion_transiciones,test_mantiene_escena_transicionar} | `in prompt` | — | `system_dm_minimo.md` | texto | C | prompt actualizado | mismo texto | MIGRATE | mismo | YES | — |
| P-34 | prompt: distingue fuerza/cruzo y me-acerco/entro | f5101::{test_distingue_fuerzo_cruzo,test_distingue_me_acerco_entro} | `in prompt` | — | prompt | texto | C | prompt | idem | MIGRATE | mismo | YES | — |
| P-35 | prompt: no iniciar combate + ofrecer opciones | f5101::{test_no_inicia_combate,test_ofrece_opciones}, f5102::{test_mantiene_no_inicies_combate,test_mantiene_ofrece_opciones} | `in prompt` | — | prompt | texto | C | prompt | idem | MIGRATE | mismo | YES | — |
| P-36 | prompt: condiciones_de_acceso + efectos_de_entrada | f5102::{test_contiene_condiciones_de_acceso,test_contiene_efectos_de_entrada} | `in prompt` | — | prompt | texto | C | prompt | idem | MIGRATE | mismo | YES | — |
| P-37 | prompt: ejemplos "cruzo la puerta" / "me acerco al túnel" | f5102::{test_mantiene_cruzo_la_puerta,test_mantiene_me_acerco_al_tunel} | `in prompt` | — | prompt | texto | C | prompt | idem | MIGRATE | mismo | YES | — |
| P-38 | selección expone `escena_transicionar` para frases de transición (f5101+f5102) | f5101::{test_cruzo_la_puerta,test_entro_en_el_tunel,test_subo_la_escalera,test_avanzo_hacia_la_luz,test_tomo_el_pasillo_izquierda,test_vuelvo_al_sotano}, f5102::{test_entro_en_la_camara_sellada,test_bajo_al_pozo_seco,test_reviso_la_biblioteca_derruida} | `in s` | — | `seleccion_tools` | keyword | C | misma selección | idem | KEEP | — | YES | — |
| P-39 | selección NO sobre-expone para frases no-transición | f5101::{test_no_rompe_fuerzo_la_puerta,test_no_rompe_me_acerco_en_silencio,test_no_rompe_busco_una_salida,test_no_rompe_escucho_atentamente,test_no_rompe_consumible_inventario,test_no_rompe_ataque,test_no_rompe_descanso}, f5102::{test_pregunta_por_el_pozo_no_expone_transicion,test_investigo_la_biblioteca_no_expone_transicion} | `not in s` | — | selección | keyword | C | misma | idem | KEEP | — | YES | — |
| P-40 | selección expone `exploracion_tirada_habilidad` / `exploracion_resolver_accion` | f5102::{test_busco_trampas_en_la_biblioteca,test_busco_salida_del_pozo} | `in s` | — | selección | keyword | C | misma | idem | KEEP | — | YES | — |
| P-41 | subop durable `APPEND_BACKED` inscrita | durable::test_escena_transicionar_inscribe_subop_semantica | subop | — | R1-05 | durable | C | R1-05 intacto | idem | KEEP | — | YES | — |
| P-42 | APPLIED conserva identidad + destino | durable::test_escena_applied_conserva_identidad_y_destino | campos | — | R1-05 | durable | C | R1-05 intacto | idem | KEEP | — | YES | — |
| P-43 | `escena_target` sólo avanza con APPLIED y toma mayor `effect_seq` | durable::{test_escena_target_solo_avanza_con_applied,test_escena_target_toma_la_de_mayor_effect_seq} | target | — | R1-05 | durable | C | R1-05 intacto (+`capitulo_target` M1) | idem | KEEP | — | YES | — |
| P-44 | COMMIT materializa `M.escena_actual` | durable::test_commit_materializa_m_escena_actual | M | — | R1-05 | durable | C | R1-05 + `capitulo_id` (W6) | idem + capítulo | KEEP | — | YES | — |
| P-45 | crash tras APPLY antes de COMMIT recupera `M.escena` | durable::test_crash_tras_apply_antes_de_commit_recovery_m_escena | recovery | — | R1-05 | durable | C | R1-05 + capítulo (W6) | idem | KEEP | — | YES | — |

---

## 2 — Cobertura de los 112 defs

Cada def de las tres suites mapea a ≥1 propiedad. Índice (rango → propiedades):

| defs | suite | propiedades |
|---|---|---|
| 1–6 | f5101 | P-32 |
| 7 | f5101 | P-09, P-02, P-03, P-10, P-05, P-11 |
| 8–11 | f5101 | P-09, P-02 |
| 12–15 | f5101 | P-12 |
| 16 | f5101 | P-13 |
| 17–18 | f5101 | P-18 |
| 19–23 | f5101 | P-19 |
| 24–25 | f5101 | P-20 |
| 26 | f5101 | P-18 |
| 27 | f5101 | P-21 |
| 28 | f5101 | P-22 |
| 29 | f5101 | P-23 |
| 30–34 | f5101 | P-14, P-15, P-16, P-17 |
| 35–38 | f5101 | P-31 |
| 39–40 | f5101 | P-33 |
| 41–44 | f5101 | P-34, P-35 |
| 45–50 | f5101 | P-38 |
| 51–57 | f5101 | P-39 |
| 58 | f5101 | P-01 |
| 59 | f5101 | P-02 |
| 60 | f5101 | P-03 |
| 61 | f5101 | P-04 |
| 62 | f5101 | P-05 |
| 63 | f5101 | P-01 |
| 64–68 | f5101 | P-01 |
| 69–71 | f5102 | P-08, P-02, P-03, P-04, P-05 |
| 72 | f5102 | P-01 |
| 73 | f5102 | P-06 |
| 74 | f5102 | P-07 |
| 75–76 | f5102 | P-24 |
| 77–78 | f5102 | P-25 |
| 79 | f5102 | P-26 |
| 80 | f5102 | P-18 |
| 81–83 | f5102 | P-27 |
| 84 | f5102 | P-28 |
| 85 | f5102 | P-29 |
| 86–87 | f5102 | P-30 |
| 88–91 | f5102 | P-14, P-15, P-16, P-17 |
| 92–94 | f5102 | P-38 |
| 95–96 | f5102 | P-39 |
| 97–98 | f5102 | P-40 |
| 99–100 | f5102 | P-36 |
| 101–102 | f5102 | P-33 |
| 103–104 | f5102 | P-37 |
| 105–106 | f5102 | P-35 |
| 107 | durable | P-41 |
| 108 | durable | P-42 |
| 109–110 | durable | P-43 |
| 111 | durable | P-44 |
| 112 | durable | P-45 |

Un def con varios asertos (p. ej. `f5101::test_pasillo_humedo`) aporta varias propiedades; no
se cuenta como una sola.

---

## 3 — Contabilidad P_before / P_after

- `P_before` = **45** propiedades únicas (P-01…P-45) bajo las tres suites.
- `P_after` = **45** propiedades planificadas (todas con representación estructurada o
  proyección determinista).
- `P_before - P_after` = **∅**.
- **Pérdida de propiedad inexplicada = 0.**
- Cambios de semántica **declarados por autoridad** (no pérdida): **1** — `P-18`
  (`unknown destino`), redefinido por DoD R2 (`ok=True`+escena genérica → `ok=False`
  determinista). Es una redefinición de la propiedad, que persiste; no una desaparición.
- Propiedades retiradas sin reemplazo: **0**.

Representación por clase:
- A (WORLD/SCRIPT FACT): P-01…P-08, P-17 (parte autorada), P-24…P-29 — todas con campo
  explícito (`riesgos`, `opciones_sugeridas`, `efectos_de_entrada`, `Cerradura`).
- B (DERIVED PRESENTATION): P-06, P-07, P-10, P-13, P-27, P-29 (proyecciones deterministas).
- C (SYNTHETIC RUNTIME OUTPUT): P-11, P-14…P-16, P-21…P-23, P-30…P-37, P-40…P-45.
- D (RESOLUTION COMPATIBILITY): P-09, P-18, P-19, P-20.

---

## 4 — Correspondencia con `TEST-RETIREMENT-MAP-R2.md`

- Defs: **112** (KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0).
- Propiedades: **45** (P_before = P_after = 45; 0 pérdida inexplicada).
- El único REPLACE con cambio de semántica es `P-18`; el resto de MIGRATE conserva la fuerza
  del aserto (representación nueva, mismo valor).
