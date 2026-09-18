# W8 — Matriz de conformance R1-04: SPEC → implementación

Verificación **en árbol y tests** (no por lo que el PLAN diga que debía hacerse).
HEAD: `5ed3f1f`. Rango: `ba66634..5ed3f1f`. Fecha de la medición: W8.

Estados: **CONFORME** · **ERRATA DOCUMENTAL** (la SPEC prescribía un mecanismo que no
garantizaba su propio comportamiento observable; la implementación cumple el comportamiento y
se declara) · **NO CONFORME**.

Fuentes de evidencia: bancos `tests/test_{seleccion_esquema,seleccion_estado,campanas_enumeracion,campana_resolver,cli_campana,bucle_campana,sesion_campana,legacy_campana}.py`
y la guarda G-S en `tests/test_auditoria_rutas_mutacion.py`; gates en
`.scratch/r1-04/wave-8/verde-suite.txt` y `bancos-focales.txt`.

---

## Decisiones D-1 … D-14

| id | decisión | estado | evidencia (árbol / test) | wave / commit |
|---|---|---|---|---|
| **D-1** | Artefacto en `<raiz_storage>/seleccion_campana.json`; no es entidad `Campaña` | CONFORME | `estado/seleccion.py:RUTA_SELECCION` + `ruta_seleccion`; T-RES-2 (`test_t_res_2_el_selector_global_no_es_una_campaña`) | W1/W2 · `8b5cbe1`/`ae2b4be` |
| **D-2** | Escritura **sin evento** | CONFORME | `estado/seleccion.py` no importa `bus` ni `Evento` (grep); docstring declara D-2 | W1 · `8b5cbe1` |
| **D-3** | Escritor `guardar_seleccion_de_campaña`, sin forma `*_por_texto`; en `ALLOWLIST_PRIMITIVOS`; fuera de tablas de campaña | CONFORME | `estado/seleccion.py`; `test_gs_blanco_un_solo_escritor_para_una_sola_ruta` (aserción `not endswith("_por_texto")`, `in ALLOWLIST_PRIMITIVOS`, `not in ESCRITORES_ESTADO_DE_CAMPAÑA/ESCRITORES_ESTADO/ESCRITORES_AUTORIZADOS`) | W1 · `8b5cbe1` |
| **D-4** | Schema `{version_schema, campaña_id}`, `extra="forbid"`, gate estricto, **sin** `actualizado_en` | **ERRATA DOCUMENTAL** (gate: `field_validator` en lugar de `model_validator`) | `esquemas/seleccion_campana.py`; `test_no_existe_actualizado_en_ni_ningun_otro_campo`, `test_extra_forbid_rechaza_un_campo_desconocido`, `test_la_version_aborta_aunque_otro_campo_tambien_sea_invalido` | W0/W1 · `ae7f638`/`8b5cbe1` |
| **D-5** | Explícita/persistida inválida ⇒ error temprano, nunca fallback | CONFORME | `resolucion_campana.py` (pasos 1/2); `test_explicita_invalida_no_cae_a_persistida_valida`, `..._no_cae_a_legacy_valido`, `test_persistida_invalida_no_cae_a_legacy_valido`, `test_persistida_apunta_a_legacy/corrupta_es_error` | W3 · `3c24a7a` |
| **D-6** | Sin las tres fuentes ⇒ error accionable, no default cableado | CONFORME | `resolucion_campana.py` devuelve `(None,"ninguna")`; `bucle.py` lo convierte en `ErrorResolucionCampaña`; `test_ausencia_total_devuelve_ninguna`, `test_sin_campana_activa_no_se_inventa_un_default`, `test_la_ausencia_total_es_error_sin_default_campana_demo` | W3/W4 · `3c24a7a`/`849f281` |
| **D-7** | Guarda **G-S** con blanco (5 propiedades) y negros | CONFORME | `test_auditoria_rutas_mutacion.py`: `test_gs_blanco_*` + negros 1–6 (los dos extra endurecen ruta/atómico) | W1 · `8b5cbe1` |
| **D-8** | `--campaña` exige argumento; sin UX interactiva | CONFORME | `cli.py` `add_argument("--campaña", metavar="ID")` sin `nargs`; `test_t_cli_1_campana_sin_argumento_es_systemexit` | W4 · `849f281` |
| **D-9** | R1-04 no registra legacy ni repara `meta.json` | CONFORME | `campaña_activa_legacy` no escribe; `validar_registrada` no repara; `test_legacy_tolera_campana_no_registrada_y_no_persiste_nada`, `test_legacy_no_persiste_ni_muta_nada` | W3/W7 · `3c24a7a`/`5ed3f1f` |
| **D-10** | **Dos** clases de error de `ErrorEstado`; la CLI las captura | CONFORME | `estado/seleccion.py` (`ErrorSeleccionInvalida`, `ErrorResolucionCampaña`); `cli.py` captura ambas (no `Exception`); `test_sel_error_resolucion_es_de_la_familia_de_estado`, `test_t_cli_6*` | W1/W4 · `8b5cbe1`/`849f281` |
| **D-11** | Fallo de escritura ⇒ arranque falla | CONFORME | `bucle.py` envuelve `guardar_seleccion_de_campaña` en `try/except OSError` → `ErrorResolucionCampaña`; `test_t_cli_7_fallo_de_escritura_aborta_el_arranque`, `test_el_fallo_de_persistencia_no_alcanza_la_reparacion` | W4 · `849f281` |
| **D-12** | `--campaña` **persiste** tras resolver | CONFORME | `bucle.py` (vía explícita escribe); `test_t_cli_2_..._fija_el_id_y_persiste`, `test_t_cli_8_la_persistencia_sobrevive_al_segundo_arranque` | W4 · `849f281` |
| **D-13** | Vínculo sesión↔campaña en la **primera** línea del `.jsonl`, escrito por `Sesion.crear` solo al crear | CONFORME | `persistencia/sesion.py` (creación exclusiva con `O_CREAT\|O_EXCL`, cabecera escrita por el descriptor del ganador, `campaña_de_apertura`); `test_la_primera_linea_de_una_sesion_nueva_es_el_registro_de_apertura`, `test_un_fichero_existente_no_gana_una_segunda_cabecera`, guard T-CLI-14 | W6 · `eb30520` |
| **D-14** | Aviso legacy **siempre** por stderr (no `--debug`) | CONFORME | `bucle.py` (vía `legacy` → `print(..., file=sys.stderr)`); `test_legacy_ganador_avisa_por_stderr_con_los_cuatro_literales`, `test_el_aviso_aparece_con_y_sin_debug`, `test_el_aviso_va_a_stderr_y_no_a_stdout` | W7 · `5ed3f1f` |

---

## Criterios de aceptación C-1 … C-20

| id | criterio | estado | evidencia (test / gate) | wave |
|---|---|---|---|---|
| **C-1** | `config/proyecto.json` no se modifica en runtime | CONFORME | `test_t_cli_2` (bytes de `proyecto.json` antes/después); gate `git diff ba66634..HEAD -- config/proyecto.json` **vacío** (`.scratch/r1-04/wave-8/c9-diff.txt`) | W4/W8 |
| **C-2** | `Campaña` v1, 4 campos | CONFORME | `test_campaña_esquema.py` **sin cambios** y verde; `c2-ast-src.txt` (W0) | W0 |
| **C-3** | Artefacto en `storage/seleccion_campana.json`, **no** en `campañas/` | CONFORME | `test_t_res_2_el_selector_global_no_es_una_campaña`; G-S (ruta exacta) | W2 |
| **C-4** | Explícita/persistida inválida ⇒ error, nunca fallback | CONFORME | T-RES-3/4 (`test_explicita_inexistente_es_error`, `test_persistida_apunta_a_legacy_es_error`, etc.) + los dos CORE | W3 |
| **C-5** | Dos familias de estados con salidas distinguibles | CONFORME | `test_sel_1..4` (+3b/3c/4b/4c/4d) lectura; `test_explicita_*`/`test_persistida_*` resolución; `test_t_cli_7` escritura (D-11) | W0/W1/W3/W4 |
| **C-6** | `--campaña` exige argumento | CONFORME | `test_t_cli_1_campana_sin_argumento_es_systemexit` | W4 |
| **C-7** | `self.campaña_id` estable durante la sesión (I-R1-04-1) | CONFORME | `test_t_cli_5_la_campana_resuelta_no_cambia_tras_nueva_y_continuar`, `..._el_id_no_cambia_tras_los_comandos_del_repl`, `..._la_linea_legacy_del_default_ya_no_existe`, `..._hay_una_sola_asignacion_productiva_a_campana_id` | W5 |
| **C-8** | Un solo escritor, sin hueco de exención | CONFORME | G-S blanco + negros 1/2/4 (`test_gs_negro_1...`, `..._2_escape_por_el_primitivo...`, `..._4_el_dueno_no_puede_escribir_otra_ruta`) | W1 |
| **C-9** | Cero cambios en `transicion.py`/`campana.py`/`config/validacion.py` | CONFORME | `git diff --stat ba66634..HEAD` vacío con las **rutas reales** (`c9-diff.txt`) | W8 |
| **C-10** | Legacy tolerante a no registradas; no crea selección ni registra | CONFORME | `test_legacy_tolera_campana_no_registrada_y_no_persiste_nada` (resolver); `test_legacy_no_persiste_ni_muta_nada` + aserto de ausencia de `seleccion_campana.json`/`meta.json` (W7) | W3/W7 |
| **C-11** | Errores nombran el ticket (R1-05/R1-06) | CONFORME | asertos de subcadena `"migración (R1-06)"`, `"R1-05"` en `test_campana_resolver.py:178,220,271,645` | W3 |
| **C-12** | Suite completa verde en el HEAD de la rama | CONFORME | `python -m pytest -q` → **2031 passed** (`verde-suite.txt`) | todas/W8 |
| **C-13** | §5.7 declarado y testeado | CONFORME | `test_explicita_legacy_es_error_y_no_arranca` (T-RES-8, subcadenas) + `test_legacy_con_campana_registrada_gana`/`test_legacy_tolera_...` | W3 |
| **C-14** | `--campaña` persiste y sobrevive entre arranques | CONFORME | `test_t_cli_8_la_persistencia_sobrevive_al_segundo_arranque` | W4 |
| **C-15** | Error de arranque = mensaje + `return 2`, no traza | CONFORME | `test_t_cli_6_campana_inexistente_devuelve_2_sin_traza`, `test_t_cli_6b_artefacto_no_json_devuelve_2_sin_traza`, `test_t_cli_9_mensaje_y_return_2_sin_traza_por_cli`; borde `nueva_sesion` cubierto por W8c (`test_n1_nueva_sesion_ante_colision_no_escapa_como_traza_por_cli`, stdout **y** stderr); `test_una_excepcion_inesperada_no_queda_absorbida` (no `except Exception`) | W4/W6/**W8c** |
| **C-16** | Ruta ASCII y campo `campaña_id` | CONFORME | `test_t_cli_13_la_ruta_persistida_es_ascii`; `test_no_existe_actualizado_en_ni_ningun_otro_campo` (`campaña_id`); `test_gs_la_ruta_del_artefacto_es_ascii_y_sin_enie` | W0/W1/W4 |
| **C-17** | `--continuar` distinto ⇒ error; ningún camino productivo sin campaña | CONFORME | `test_t_cli_9_*` (3), `test_t_cli_10_*` (2, aviso y no cabecera), `test_t_cli_11_continuar_con_la_misma_campana_es_normal`, T-CLI-14 (AST + conducta) | W6 |
| **C-18** | Aviso legacy siempre por stderr | CONFORME | `test_el_aviso_va_a_stderr_y_no_a_stdout`, `test_el_aviso_aparece_con_y_sin_debug`, `test_el_aviso_legacy_sale_tambien_con_nueva_y_continuar` | W7 |
| **C-19** | Solo `--campaña` (sin alias `--campana`) | CONFORME | `test_t_cli_1b_no_existe_el_alias_ascii_campana`; `cli.py` sin `--campana` | W4 |
| **C-20** | G-S cubre las cinco propiedades de A-8 | CONFORME | G-S blanco (5 asertos) + negros 1–6 (los cuatro exigidos + 2 de endurecimiento) | W1 |

---

## Cláusulas con atención especial (punto 2 del encargo)

### Selección
- `storage/seleccion_campana.json` (D-1), schema estricto `extra="forbid"` + gate (D-4),
  writer único `guardar_seleccion_de_campaña` (D-3) que termina en `_escribir_json_atomico`
  (atómico), G-S lo protege, ausencia ⇒ `None`, inválido ⇒ `ErrorSeleccionInvalida`,
  `version_schema` nombra migración, `campaña_id` nombre simple, **ningún timestamp**.
  **CONFORME** (con la errata documental D-4 sobre el tipo de validador).

### Enumeración
- registrada (con `meta.json` legible) / legacy (sin `meta.json`, fuera) / ilegible (`list[Path]`);
  selector global fuera del universo (T-RES-2); read-only (`test_la_enumeracion_no_muta_el_disco`);
  orden determinista (`sorted`, `test_varias_registradas_se_devuelven_ordenadas`). **CONFORME**.

### Resolución
- explícita > persistida > legacy (`test_precedencia_*`); inválido ≠ ausente; fuente superior
  inválida **NO** hace fallback (`test_explicita_invalida_no_cae_*`); sin fuentes ⇒ `via="ninguna"`;
  resolver **puro** (`test_el_resolver_no_escribe_en_ninguna_via`); **sin** default `campana_demo`
  (`test_sin_campana_activa_no_se_inventa_un_default`). **CONFORME**.

### CLI / arranque
- `--campaña` requiere argumento; **no** `--campana`; persistencia **solo** vía explícita
  (`test_la_via_persistida_no_reescribe_el_artefacto`, `test_la_via_legacy_no_persiste_el_artefacto`);
  persistir **después** de resolver (`test_el_orden_es_resolver_luego_persistir_luego_reparar`);
  fallo de persistencia **aborta** (D-11); errores esperados `return 2` sin traceback;
  excepciones inesperadas **no** absorbidas. **CONFORME**.

### Estabilidad
- `campaña_id` estable toda la sesión; `--nueva`/`--continuar` ortogonales
  (`test_campana_es_ortogonal_a_nueva_y_continuar`, `test_t_cli_4_*`); resolución una sola vez
  (`test_t_cli_5_el_resolver_corre_exactamente_una_vez_por_arranque`). **CONFORME**.

### Sesión ↔ campaña
- primera línea física del JSONL; `campaña_id` exacta; T-CLI-14; **exactamente un caller productivo**
  de `Sesion.crear` (`bucle.py:nueva_sesion`) que pasa `campaña_id=self.campaña_id`; mismatch al
  continuar falla **sin mutar** (`test_t_cli_9_el_desajuste_no_muta_el_jsonl_ni_crea_sesion`);
  compatibilidad pre-R1-04 exacta (sesión sin cabecera ⇒ aviso y continúa); cabecera corrupta **no**
  se degrada a histórica (`test_un_registro_de_apertura_corrupto_no_se_reinterpreta_como_historico`,
  `..._truncada...`, `..._no_json...`); exclusividad de creación con `O_CREAT|O_EXCL` —que es
  **creador único**, no publicación atómica: el fichero es observable vacío entre `os.open` y el
  primer `os.write`; lo que sí garantiza el contrato es que **cuando `crear` retorna con éxito la
  primera línea ya es la cabecera** (el ganador escribe por el descriptor exclusivo antes de
  cerrarlo, y el perdedor espera línea completa)—; short writes (`_escribir_todo`,
  `test_una_escritura_corta_no_deja_cabecera_truncada`); lectura solo de la primera línea completa.
  **CONFORME**.

### Legacy
- warning solo `via="legacy"`; siempre stderr; no persistencia; no registro; no `meta.json`; no
  mutación de `proyecto.json`; diagnóstico R1-06 cuando la campaña no está registrada; warning W7
  **distinto** del warning W6 de sesión histórica
  (`test_el_aviso_legacy_no_se_confunde_con_el_de_sesion_historica_de_w6`). **CONFORME**.

---

## Antecedentes de proceso (no son no-conformidades)

- **W0/W1** — `model_validator → field_validator` para garantizar que `version_schema` inválida
  mencione migración **incluso con otros campos inválidos**. Registrado como **errata documental**
  de D-4 (el comportamiento observable que la SPEC pedía se cumple; el mecanismo prescrito no lo
  garantizaba). Test: `test_la_version_aborta_aunque_otro_campo_tambien_sea_invalido`.
- **W6** — primer run descartado por deadlock del test de concurrencia y snapshot incompleto
  (run huérfano `8d0f5009`). La W6 válida no usa hilos. Evidencia forense en
  `.scratch/r1-04/wave-6/recovery-orphan-run/`. No es no-conformidad del producto final.

## Veredicto de la matriz

**0 NO CONFORME · 1 ERRATA DOCUMENTAL (D-4, comportamiento observable cumplido) · 33 CONFORME.**

**Estado final (post-W8c, HEAD `13abfba`):** N1 y N2 **resueltos** por la micro-wave W8c; G1 queda
como **deuda/handoff aceptada** (superficie productiva/API de R1-04 sin consumidor interactivo; UX
diferido a R9; sin caller artificial). **Conformance adversarial (Sol): 4 rondas, veredicto final
CONFORMS / SHIP — 0 Critical / 0 Moderate / 0 blockers.** Suite final `2035 passed`.

---

## Disposición de los hallazgos del conformance review adversarial (rondas 1–2)

Reproducidos **personalmente** contra el árbol antes de disponer (no por el informe del reviewer).
Ronda 1 = Sol (GPT-5.6), ronda 2 = fallback deepseek (el modelo Sol agotó su cuota; se declara).

| id | hallazgo | reproducción | clasificación | disposición |
|---|---|---|---|---|
| **G1** | `listar_campañas`/`campañas_ilegibles` existen pero **ningún código productivo las consume**; SPEC §5.1 (+§0.3.3) y PLAN Task 3 (N8) prometían que el resolver las use para el mensaje accionable | AST sobre `src/`: `product_calls = []`; `grep -rn` solo encuentra definiciones/docstrings; el docstring de producto (`gestor.py:563-564`) **afirma** un consumidor que no existe | **producto**; su contrato medible (T-RES-1/T-RES-2) **sí** está cubierto; **no** viola ningún C-1..C-20 (C-3 solo exige que el artefacto no aparezca; SPEC §5.5, la cláusula **normativa** de mensajes, se cumple). Severidad **Minor** (impacto) | **DEUDA/HANDOFF ACEPTADA** (decisión del autor): la enumeración es una **superficie productiva/API de R1-04** aunque todavía no tenga consumidor interactivo; **no se añade un caller artificial**; su consumo/UX queda **diferido** a la fase correspondiente (R9). Registrado en `docs/esquemas/seleccion_campana.md` y en el cierre de SPEC/PLAN. **No se toca producto por G1.** |
| **N1** (ronda 2) | `ErrorSesionInvalida` puede escapar como **traza** por el borde `nueva_sesion` (colisión de id con un `.jsonl` de primera línea incompleta); `cli.py` no la captura | reproducido **end-to-end** real (`cli.main → SesionInteractiva → nueva_sesion → Sesion.crear → ErrorSesionInvalida`) en `.scratch/r1-04/wave-8c/red-n1.txt` | **producto**; borde de **C-15** («nunca como traza») | **CORREGIDO en W8c** (micro-wave autorizada): `nueva_sesion` traduce a `ErrorResolucionCampaña` (`raise … from e`), `cli.py` presenta mensaje + `return 2`. Tests N1 (E2E + frontera + sensibilidad de stderr + regresión `continuar_ultima`) en `tests/test_sesion_campana.py`; mutaciones en `.scratch/r1-04/wave-8c/mutaciones.txt`. **C-15 completo (incluye el borde antes sin cubrir).** |
| **N2** (ronda 2) | El docstring de `Sesion.crear` (`sesion.py:196-197`) conservaba la sobreafirmación que G3 corrigió («cuando el fichero es observable ya tiene su primera línea») | lectura directa; el fichero es observable vacío entre `os.open` y el primer `os.write` | **documentación dentro de producto** | **CORREGIDO en W8c**: docstring reformulado a «cuando `crear` retorna con éxito la primera línea ya es la cabecera». **Cero cambio funcional** (diff solo de docstring). |
| **G2** | `version_schema` acepta coerción (`"1"`, `True`, `1.0` → 1), contra «modelo pydantic estricto» (SPEC §4.6) | reproducido: los tres se **aceptan** | **falsa alarma (a nivel de no-conformidad)** | §4.6 glosa «estricto» con `extra="forbid"` y define la fila de error como `version_schema ≠ 1`; `Campaña` (R1-01) y `Aventura` (R1-02) —los dos precedentes que la SPEC ordena replicar— se comportan **idéntico**. El comportamiento replica el precedente byte a byte; no hay estado de lectura incumplido. Se registra como observación de redacción de la SPEC, **no** como no-conformidad. |
| **G3** | La matriz afirmaba «atomicidad `O_EXCL`» | reproducido: el fichero es observable **vacío** entre `os.open` y el primer `os.write` | **documentación (W8)** | **CORREGIDO** en esta matriz: `O_CREAT\\|O_EXCL` es *exclusividad de creación*, no publicación atómica; la garantía real es que *al retornar `crear` con éxito la primera línea ya es la cabecera*. |
| **G4** | `w8-diff.patch` solo contenía el diff **tracked**; omitía el doc nuevo y la evidencia W8 (untracked) | `grep "^diff --git"` del patch: 7 headers, ninguno `docs/esquemas/seleccion_campana.md` | **evidencia (W8)** | **CORREGIDO**: se regenera `w8-diff.patch` con `git add -N` (intent-to-add) para incluir los ficheros nuevos, y se añade `w8-manifest.txt` con la lista exacta de paths. |

G1 (divergencia SPEC §5.1/§0.3.3 ↔ producto) es el **único** hallazgo material que queda de
**producto**, y queda **DETENIDO y reportado** como deuda/handoff (no se crea un consumidor
artificial). N1 (borde de C-15) y N2 (docstring) quedaron **CORREGIDOS en W8c**: N1 con traducción en
el borde `nueva_sesion` + tests; N2 con reformulación del docstring, sin cambio funcional. G2 es falsa
alarma con precedente. G3 y G4 eran errores de W8 y quedaron corregidos.

**Nota de estado:** W8c es una micro-wave correctiva sin commitear; esta matriz refleja el estado
final tras W8c (C-15 completo). El veredicto de conformidad C-*/D-* sigue **CONFORME** (ya lo era;
W8c cierra el borde antes no cubierto de C-15 y no introduce ningún C-* nuevo).
